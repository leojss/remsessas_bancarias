"""
Módulo Extrator (Extract)
Faz o escaneamento das pastas de origem, coleta arquivos .rem/.REM e extrai seus metadados.
"""
import os
import hashlib
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Generator

logger = logging.getLogger(__name__)

def calculate_sha256(file_path: Path) -> str:
    """Calcula o hash SHA-256 de um arquivo para fins de auditoria e unicidade."""
    sha256_hash = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(8192), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        logger.error(f"Erro ao calcular hash de {file_path}: {e}")
        return ""

class Extractor:
    def __init__(self, config):
        self.config = config

    def extract_metadata(self, file_path: Path, source_category: str, relative_subfolder: Path) -> Dict[str, Any]:
        """Extrai os metadados de um arquivo específico."""
        try:
            stat_info = file_path.stat()
            file_size = stat_info.st_size
            file_ctime = datetime.fromtimestamp(stat_info.st_ctime).isoformat()
            file_mtime = datetime.fromtimestamp(stat_info.st_mtime).isoformat()
            file_hash = calculate_sha256(file_path)

            return {
                "original_name": file_path.name,
                "original_path": str(file_path.resolve()).replace("\\", "/"),
                "original_dir": str(file_path.parent.resolve()).replace("\\", "/"),
                "file_size_bytes": file_size,
                "file_hash": file_hash,
                "file_ctime": file_ctime,
                "file_mtime": file_mtime,
                "source_category": source_category,
                "relative_subfolder": str(relative_subfolder).replace("\\", "/"),
                "status": "PENDING",
                "error_message": None
            }
        except Exception as e:
            logger.error(f"Erro ao extrair metadados do arquivo {file_path}: {e}", exc_info=True)
            return {
                "original_name": file_path.name,
                "original_path": str(file_path.resolve()).replace("\\", "/"),
                "original_dir": str(file_path.parent.resolve()).replace("\\", "/"),
                "file_size_bytes": 0,
                "file_hash": "",
                "file_ctime": None,
                "file_mtime": None,
                "source_category": source_category,
                "relative_subfolder": str(relative_subfolder).replace("\\", "/"),
                "status": "FAILED",
                "error_message": f"Erro na extração: {str(e)}"
            }

    def scan_files(self) -> Generator[Dict[str, Any], None, None]:
        """
        Escaneia as pastas Fonte_1, Fonte_2, Fonte_3 e Fontes_Parciais.
        Retorna um gerador contendo os metadados de cada arquivo encontrado.
        """
        # 1. Escanear Fontes Principais (Fonte_1, Fonte_2, Fonte_3)
        for src_dir in self.config.sources_principais:
            if not src_dir.exists():
                logger.warning(f"Diretório principal de origem {src_dir} não existe.")
                continue

            logger.info(f"Escaneando diretório principal: {src_dir}")
            # Lista arquivos na raiz deste diretório (Fontes Principais são rasas, mas podemos escanear recursivo se configurado)
            # Vamos escanear a pasta inteira
            for entry in src_dir.iterdir():
                if entry.is_file() and entry.suffix in self.config.file_extensions:
                    # Sem subpastas adicionais relativas a src_dir
                    yield self.extract_metadata(entry, "fontes_principais", Path(""))

        # 2. Escanear Fontes Parciais (com subpastas)
        src_parciais_root = self.config.sources_parciais_root
        if src_parciais_root.exists():
            logger.info(f"Escaneando diretório de fontes parciais: {src_parciais_root}")
            for root, dirs, files in os.walk(src_parciais_root):
                root_path = Path(root)
                for file in files:
                    file_path = root_path / file
                    if file_path.suffix in self.config.file_extensions:
                        # Calcula a subpasta relativa a src_parciais_root
                        relative_subfolder = root_path.relative_to(src_parciais_root)
                        yield self.extract_metadata(file_path, "fontes_parciais", relative_subfolder)
        else:
            logger.warning(f"Diretório de fontes parciais {src_parciais_root} não existe.")
