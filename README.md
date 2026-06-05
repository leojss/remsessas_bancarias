# Pipeline de ETL - Processamento de Remessas Bancárias (VAN Centralizada)

Este projeto implementa uma solução de **ETL (Extract, Transform, Load)** desenvolvida em Python para automatizar a busca, classificação, renomeação randômica e movimentação de arquivos de remessas bancárias (`.rem` / `.REM`). O pipeline é pronto para ser orquestrado via Apache Airflow e persiste o histórico de metadados diretamente no **Supabase**.

---

## 🛠️ Arquitetura do Projeto

O projeto segue a estrutura padrão de engenharia de dados modular:

```
PROJETO_VAN_CENTRALIZADO/
├── config/
│   └── settings.yaml          # Parametrizações do ETL, regras de negócio e logs
├── dags/
│   └── van_centralizado_dag.py # DAG pronta para orquestração no Apache Airflow
├── database/
│   └── create_supabase_table.sql # Script SQL para criar a tabela no Supabase
├── logs/                      # Pasta gerada automaticamente para arquivos de logs (.log)
├── src/
│   ├── __init__.py
│   ├── config.py              # Leitura de configurações e variáveis de ambiente
│   ├── database.py            # Gravação em nuvem no Supabase (produção)
│   ├── extractor.py           # Varredura (Extract) de diretórios e extração de metadados
│   ├── transformer.py         # Renomeação de 8 caracteres alfanuméricos e classificação CNAB (Transform)
│   ├── loader.py              # Movimentação física e persistência de registros (Load)
│   └── pipeline.py            # Script orquestrador do fluxo completo (CLI / Airflow hook)
├── requirements.txt           # Dependências do Python (sem pacotes de desenvolvimento/teste)
└── README.md                  # Manual de documentação do projeto
```

---

## 🎯 Regras de Negócio e Funcionalidades

1. **Varredura Inteligente**:
   - Varrer de forma direta as pastas `Fonte_1`, `Fonte_2` e `Fonte_3`.
   - Varrer de forma recursiva (preservando subpastas) a pasta `Fontes_Parciais`.
2. **Renomeação Aleatória (Segurança)**:
   - Os arquivos são renomeados para uma string criptograficamente segura de **8 caracteres alfanuméricos** (ex: `a7D9xK2m.rem`), garantindo que não existam colisões com arquivos já existentes na pasta de destino.
3. **Classificação Avançada (Cobrança vs Pagamento)**:
   - **Nível 1 (Nome)**: Busca no nome do arquivo palavras-chave como `cob`, `pag`, etc.
   - **Nível 2 (Estrutura CNAB)**: Se o nome for genérico, o pipeline abre o arquivo e analisa os registros CNAB 240 (Header de Lote - Posições 9 e 10-11) ou CNAB 400 (Header de Arquivo - Posições 10-11) para identificar se a remessa é de Cobrança ou de Pagamento.
4. **Persistência em Supabase (Exclusivo)**:
   - Todos os metadados de auditoria são enviados em tempo real para a sua tabela do Supabase. A ausência de chaves de acesso ou erros na comunicação com a nuvem causarão a falha intencional do pipeline para alertar o orquestrador (Airflow).

---

## 🚀 Instalação e Configuração

### 1. Dependências do Python

Instale as dependências executando o comando:
```bash
pip install -r requirements.txt
```

### 2. Configurando o Supabase

1. No painel do seu projeto no **Supabase**, acesse o **SQL Editor** e execute o script contido em:
   👉 [create_supabase_table.sql](file:///c:/Users/LeonardoSilva/Documents/PROJETO_VAN_CENTRALIZADO/database/create_supabase_table.sql)

2. Crie um arquivo `.env` na raiz do projeto contendo as suas credenciais do Supabase:
   ```env
   SUPABASE_URL=https://seu-projeto-id.supabase.co
   SUPABASE_KEY=sua-chave-api-service-role-ou-anon
   ```

---

## 💻 Como Executar

### Executando o Pipeline de ETL localmente
Execute o orquestrador para processar todos os arquivos da VAN:
```bash
python src/pipeline.py
```
*Após o término, todos os arquivos processados terão sido movidos para as pastas `Destino_Fontes` e `Destino_Fontes_Parciais`, e os metadados estarão gravados no Supabase.*

---

## 🌬️ Orquestração no Apache Airflow

A DAG configurada no arquivo `dags/van_centralizado_dag.py` está pronta para uso em produção:
1. Copie o arquivo [van_centralizado_dag.py](file:///c:/Users/LeonardoSilva/Documents/PROJETO_VAN_CENTRALIZADO/dags/van_centralizado_dag.py) para o diretório de DAGs do seu servidor Airflow.
2. A DAG executa de forma **horária** (`schedule_interval='@hourly'`), garantindo o processamento contínuo da VAN Centralizada.
3. Possui a propriedade `max_active_runs=1` habilitada para evitar conflitos concorrentes na movimentação dos arquivos.
4. Passa o `run_id` oficial do Airflow para registro na coluna correspondente do banco de dados (Supabase), garantindo rastreabilidade total (Audit Trail) de qual execução do Airflow processou cada arquivo.
