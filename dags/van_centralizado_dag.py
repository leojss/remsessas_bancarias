"""
DAG do Apache Airflow para Orquestração do Pipeline de ETL
Este arquivo deve ser colocado na pasta de dags do Airflow (ex: airflow/dags/).
"""
import sys
import logging
from pathlib import Path
from datetime import datetime, timedelta

# Importação dinâmica para garantir que o Airflow encontre o código do projeto
# Adiciona o diretório pai da pasta dags (raiz do projeto) ao path do Python
dag_path = Path(__file__).resolve()
project_root = dag_path.parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

try:
    from airflow import DAG
    from airflow.operators.python import PythonOperator
except ImportError:
    # Fallback caso o script seja analisado fora do ambiente do Airflow
    DAG = None
    PythonOperator = None

logger = logging.getLogger("airflow.task")

def execute_etl_pipeline(**context):
    """
    Função executora encapsulada no PythonOperator.
    Recupera informações de contexto do Airflow e as passa para o pipeline.
    """
    from src.pipeline import run_etl

    # Recupera o Run ID e data lógica do Airflow para auditoria de metadados
    airflow_run_id = context.get("run_id", "manual_airflow_run")
    logical_date = context.get("logical_date") or context.get("execution_date")
    
    logger.info(f"Iniciando task de ETL via Airflow. Run ID: {airflow_run_id}, Data Lógica: {logical_date}")
    
    # Caminho opcional do arquivo de configuração (se necessário forçar caminhos absolutos)
    # Por padrão, o pipeline buscará em 'config/settings.yaml' relativo à raiz do projeto
    config_file_path = project_root / "config" / "settings.yaml"
    
    # Executa o pipeline de ETL
    result = run_etl(airflow_run_id=airflow_run_id, config_path=str(config_file_path))
    
    if result["status"] == "FAILED" or result["status"] == "CRITICAL_ERROR":
        raise Exception(f"Pipeline de ETL falhou: {result.get('error_message', 'Erros na validação de origem')}")
        
    logger.info(f"Pipeline executado com sucesso. Arquivos processados: {result['total_success']} com sucesso, {result['total_failed']} falhas.")
    return result

# Configurações padrão da DAG
default_args = {
    "owner": "data_engineering",
    "depends_on_past": False,
    "start_date": datetime(2026, 6, 1),
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

# Definição da DAG (apenas se o Airflow estiver instalado no ambiente)
if DAG is not None:
    with DAG(
        "etl_van_centralizado_remessas",
        default_args=default_args,
        description="Pipeline de ETL para busca, renomeação e movimentação de arquivos de remessa bancária (.rem/.REM)",
        schedule_interval=timedelta(hours=1), # Executa a cada 1 hora para processar novos arquivos da VAN
        catchup=False,
        max_active_runs=1, # Evita concorrência na movimentação física dos arquivos
        tags=["van", "remessa", "cobranca", "pagamento"],
    ) as dag:

        task_processar_remessas = PythonOperator(
            task_id="processar_remessas_bancarias",
            python_callable=execute_etl_pipeline,
            provide_context=True,
        )
else:
    logger.warning("Módulos do Airflow não encontrados. Arquivo de DAG carregado em modo de visualização estática.")
