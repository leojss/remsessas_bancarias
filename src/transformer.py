"""
Módulo Transformador (Transform)
Responsável por gerar os nomes randômicos alfanuméricos e classificar as remessas (cobrança/pagamento).
"""
import secrets
import string
import logging
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)

def generate_random_alphanumeric(length: int = 8) -> str:
    """Gera uma string alfanumérica aleatória do tamanho especificado."""
    # Combina letras maiúsculas, minúsculas e dígitos
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))

def classify_remittance(file_path: Path) -> str:
    """
    Classifica o tipo de remessa (cobrança ou pagamento) baseado no nome e conteúdo do arquivo.
    Retorna 'cobranca', 'pagamento' ou 'desconhecido'.
    """
    name_lower = file_path.name.lower()

    # 1. Verificação por palavra-chave no nome do arquivo (mais rápido e comum)
    if any(k in name_lower for k in ["cobranca", "cobr", "cob", "recebimento", "rec"]):
        return "cobranca"
    if any(k in name_lower for k in ["pagamento", "pag", "fornecedor", "salario", "tributo", "trib"]):
        return "pagamento"

    # 2. Verificação de cabeçalho CNAB (fallback se o nome for genérico)
    try:
        with open(file_path, "r", encoding="latin1", errors="ignore") as f:
            first_line = f.readline()
            if not first_line:
                return "desconhecido"

            first_line_clean = first_line.rstrip("\r\n")
            len_first = len(first_line_clean)

            if len_first == 240:
                # CNAB 240 - O Header de Lote (segunda linha) possui o Tipo de Serviço e Operação
                second_line = f.readline()
                if second_line:
                    second_line_clean = second_line.rstrip("\r\n")
                    if len(second_line_clean) == 240:
                        # Posição 9 (0-indexed 8): Tipo de Operação (C=Crédito, D=Débito, R=Recebimento)
                        op_type = second_line_clean[8]
                        # Posição 10-11 (0-indexed 9:11): Tipo de Serviço (01=Cobrança, 20=Fornecedores, 30=Salários)
                        srv_type = second_line_clean[9:11]

                        if op_type == "R" or srv_type == "01":
                            return "cobranca"
                        elif op_type in ("C", "D") or srv_type in ("20", "30", "32", "98"):
                            return "pagamento"

            elif len_first == 400:
                # CNAB 400 - O Header de Arquivo (primeira linha) possui o Código do Serviço
                # Posição 10-11 (0-indexed 9:11): Código do Serviço (01=Cobrança)
                srv_type = first_line_clean[9:11]
                if srv_type == "01":
                    return "cobranca"
                elif srv_type in ("02", "03", "04", "08"):
                    # Códigos de pagamento variam por banco, mas geralmente 02+ indica outros serviços
                    return "pagamento"
    except Exception as e:
        logger.warning(f"Não foi possível analisar o conteúdo CNAB do arquivo {file_path}: {e}")

    return "desconhecido"

class Transformer:
    def __init__(self, config):
        self.config = config

    def get_destination_path(self, metadata: Dict[str, Any], new_name: str) -> Path:
        """
        Calcula o caminho completo de destino para o arquivo com base na configuração.
        """
        category = metadata["source_category"]
        relative_subfolder = Path(metadata["relative_subfolder"])

        if category == "fontes_principais":
            dest_root = self.config.destino_fontes
            preserve = self.config.preserve_subfolders_fontes
        else:
            dest_root = self.config.destino_fontes_parciais
            preserve = self.config.preserve_subfolders_parciais

        # Calcula o diretório de destino
        if preserve and relative_subfolder != Path(""):
            dest_dir = dest_root / relative_subfolder
        else:
            dest_dir = dest_root

        return dest_dir / new_name

    def transform(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Aplica as transformações ao arquivo: gera o novo nome e classifica o tipo de remessa.
        Atualiza o dicionário de metadados.
        """
        if metadata["status"] == "FAILED":
            return metadata

        try:
            original_path = Path(metadata["original_path"])
            
            # 1. Classificação do tipo de remessa
            remittance_type = classify_remittance(original_path)
            
            # 2. Geração do novo nome único de 8 caracteres alfanuméricos preservando a extensão
            extension = original_path.suffix
            
            # Repete até obter um nome que não colida no destino
            attempts = 0
            while True:
                random_name = generate_random_alphanumeric(self.config.random_name_length)
                new_filename = f"{random_name}{extension}"
                dest_path = self.get_destination_path(metadata, new_filename)
                
                # Se não houver colisão de arquivo ou após 100 tentativas, prossegue
                if not dest_path.exists() or attempts > 100:
                    break
                attempts += 1

            metadata["remittance_type"] = remittance_type
            metadata["new_name"] = new_filename
            metadata["destination_path"] = str(dest_path.resolve()).replace("\\", "/")
            metadata["destination_dir"] = str(dest_path.parent.resolve()).replace("\\", "/")
            metadata["status"] = "TRANSFORMED"
            
            logger.info(f"Arquivo transformado: {metadata['original_name']} -> {new_filename} ({remittance_type})")
            
        except Exception as e:
            logger.error(f"Erro na transformação dos metadados de {metadata.get('original_name')}: {e}", exc_info=True)
            metadata["status"] = "FAILED"
            metadata["error_message"] = f"Erro na transformação: {str(e)}"

        return metadata
