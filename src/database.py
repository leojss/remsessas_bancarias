"""
Módulo de Banco de Dados e Integração (Supabase & SQLite)
Gerencia o registro de metadados das remessas processadas no Supabase e no SQLite local (caso ativo/fallback).
"""
import sqlite3
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self, config):
        self.config = config
        self.sqlite_conn = None
        self.supabase_client = None

        # Inicializa o SQLite apenas se o fallback local estiver ativo ou se o banco estiver configurado
        if self.config.allow_local_fallback:
            self._init_sqlite()

        # Inicializa o Supabase
        self._init_supabase()

    def _init_sqlite(self):
        """Inicializa a conexão local e cria a tabela se não existir."""
        try:
            self.sqlite_conn = sqlite3.connect(self.config.sqlite_path, check_same_thread=False)
            self._create_sqlite_table()
            logger.info(f"SQLite local de fallback inicializado em: {self.config.sqlite_path}")
        except Exception as e:
            logger.error(f"Erro ao inicializar SQLite local: {e}", exc_info=True)
            if not self.config.allow_local_fallback:
                raise

    def _create_sqlite_table(self):
        """Cria a tabela local no SQLite para auditoria offline/simulação."""
        query = f"""
        CREATE TABLE IF NOT EXISTS {self.config.sqlite_table} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_name TEXT,
            original_path TEXT,
            original_dir TEXT,
            file_size_bytes INTEGER,
            file_hash TEXT,
            file_ctime TEXT,
            file_mtime TEXT,
            remittance_type TEXT,
            new_name TEXT,
            destination_path TEXT,
            destination_dir TEXT,
            processed_at TEXT,
            airflow_run_id TEXT,
            status TEXT,
            error_message TEXT
        );
        """
        with self.sqlite_conn:
            self.sqlite_conn.execute(query)

    def _init_supabase(self):
        """Inicializa o cliente do Supabase."""
        if not self.config.supabase_url or not self.config.supabase_key:
            logger.warning(
                "Credenciais do Supabase não configuradas nas variáveis de ambiente. "
                "Os dados serão salvos localmente no SQLite."
            )
            return

        try:
            from supabase import create_client
            self.supabase_client = create_client(self.config.supabase_url, self.config.supabase_key)
            logger.info("Conexão com o Supabase estabelecida com sucesso.")
        except Exception as e:
            logger.error(f"Erro ao inicializar cliente Supabase: {e}", exc_info=True)
            if not self.config.allow_local_fallback:
                raise

    def log_to_sqlite(self, data: Dict[str, Any]) -> Optional[int]:
        """Salva os metadados no SQLite local."""
        if not self.sqlite_conn:
            return None

        query = f"""
        INSERT INTO {self.config.sqlite_table} (
            original_name, original_path, original_dir, file_size_bytes, file_hash,
            file_ctime, file_mtime, remittance_type, new_name, destination_path,
            destination_dir, processed_at, airflow_run_id, status, error_message
        ) VALUES (
            :original_name, :original_path, :original_dir, :file_size_bytes, :file_hash,
            :file_ctime, :file_mtime, :remittance_type, :new_name, :destination_path,
            :destination_dir, :processed_at, :airflow_run_id, :status, :error_message
        )
        """
        try:
            cursor = self.sqlite_conn.cursor()
            cursor.execute(query, data)
            self.sqlite_conn.commit()
            return cursor.lastrowid
        except Exception as e:
            logger.error(f"Falha ao salvar metadados no SQLite: {e}", exc_info=True)
            return None

    def log_to_supabase(self, data: Dict[str, Any]) -> bool:
        """Salva os metadados no Supabase na nuvem."""
        if not self.supabase_client:
            return False

        # Filtra os campos para enviar apenas os que existem na tabela do Supabase
        allowed_keys = {
            "original_name", "original_path", "original_dir", "file_size_bytes", "file_hash",
            "file_ctime", "file_mtime", "remittance_type", "new_name", "destination_path",
            "destination_dir", "processed_at", "airflow_run_id", "status", "error_message"
        }
        supabase_data = {k: v for k, v in data.items() if k in allowed_keys}

        try:
            self.supabase_client.table(self.config.supabase_table).insert(supabase_data).execute()
            logger.info(f"Metadados enviados ao Supabase com sucesso: {data.get('original_name')}")
            return True
        except Exception as e:
            logger.error(f"Falha ao enviar metadados ao Supabase: {e}", exc_info=True)
            if not self.config.allow_local_fallback:
                raise e
            return False

    def log_file_process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Registra os metadados no SQLite e/ou Supabase.
        """
        if 'processed_at' not in data or not data['processed_at']:
            data['processed_at'] = datetime.now().isoformat()

        # Grava localmente se a conexão estiver aberta
        if self.sqlite_conn:
            sqlite_id = self.log_to_sqlite(data)
            data['sqlite_id'] = sqlite_id

        # Grava no Supabase se configurado
        if self.supabase_client:
            supabase_success = self.log_to_supabase(data)
            data['supabase_logged'] = supabase_success
        else:
            data['supabase_logged'] = False

        return data

    def close(self):
        """Fecha conexão local."""
        if self.sqlite_conn:
            try:
                self.sqlite_conn.close()
                logger.info("Conexão SQLite fechada.")
            except Exception as e:
                logger.error(f"Erro ao fechar conexão SQLite: {e}")
