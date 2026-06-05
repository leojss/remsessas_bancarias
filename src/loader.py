"""
Módulo Carregador (Load)
Move os arquivos de remessa para a pasta destino correspondente e persiste os metadados.
"""
import shutil
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

logger = logging.getLogger(__name__)

class Loader:
    def __init__(self, config, db_manager):
        self.config = config
        self.db_manager = db_manager
        # Caminho para arquivo de log estruturado JSONL diário
        today_str = datetime.now().strftime("%Y-%m-%d")
        self.jsonl_log_path = self.config.log_dir / f"metadata_run_{today_str}.jsonl"

    def _write_jsonl_log(self, data: Dict[str, Any]):
        """Grava uma linha de log estruturada em JSONL para auditoria rápida em arquivo."""
        try:
            with open(self.jsonl_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"Erro ao gravar log JSONL em {self.jsonl_log_path}: {e}")

    def load(self, metadata: Dict[str, Any], airflow_run_id: str = None) -> Dict[str, Any]:
        """
        Move o arquivo fisicamente para o destino e persiste as informações de metadados no banco.
        """
        if metadata["status"] == "FAILED":
            # Persiste falha mesmo se não moveu o arquivo para registro histórico de erros
            metadata["processed_at"] = datetime.now().isoformat()
            metadata["airflow_run_id"] = airflow_run_id
            self.db_manager.log_file_process(metadata)
            self._write_jsonl_log(metadata)
            return metadata

        orig_path = Path(metadata["original_path"])
        dest_path = Path(metadata["destination_path"])

        try:
            # 1. Garante que a pasta destino existe
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            # 2. Move o arquivo fisicamente (shutil.move lida com movimentações inter-discos se necessário)
            logger.info(f"Movendo {orig_path} para {dest_path}")
            shutil.move(str(orig_path), str(dest_path))

            # 3. Atualiza os metadados de sucesso
            metadata["status"] = "SUCCESS"
            metadata["processed_at"] = datetime.now().isoformat()
            metadata["airflow_run_id"] = airflow_run_id

        except Exception as e:
            logger.error(f"Erro ao mover arquivo {orig_path} para {dest_path}: {e}", exc_info=True)
            metadata["status"] = "FAILED"
            metadata["error_message"] = f"Erro na movimentação: {str(e)}"
            metadata["processed_at"] = datetime.now().isoformat()
            metadata["airflow_run_id"] = airflow_run_id

        # 4. Registra no banco de dados (Supabase + SQLite fallback)
        self.db_manager.log_file_process(metadata)

        # 5. Registra nos logs estruturados locais
        self._write_jsonl_log(metadata)

        return metadata
