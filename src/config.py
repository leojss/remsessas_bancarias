"""
Módulo de Configuração
Carrega as configurações do arquivo YAML e gerencia variáveis de ambiente.
"""
import os
import sys
import yaml
from pathlib import Path
from dotenv import load_dotenv

# Carrega variáveis de ambiente do arquivo .env, se existir
load_dotenv()

class Config:
    def __init__(self, config_path: str = None):
        if config_path is None:
            # Assume que está rodando a partir da raiz do projeto ou src/
            project_root = Path(__file__).resolve().parent.parent
            config_path = project_root / "config" / "settings.yaml"
        else:
            config_path = Path(config_path)

        if not config_path.exists():
            raise FileNotFoundError(f"Arquivo de configuração não encontrado em: {config_path}")

        with open(config_path, "r", encoding="utf-8") as f:
            self._settings = yaml.safe_load(f)

        # Definir caminhos base
        self.base_dir = Path(self._settings.get("base_dir", "")).resolve()

        # Configurar caminhos das fontes de entrada
        sources_cfg = self._settings.get("sources", {})
        self.sources_principais = [self.base_dir / folder for folder in sources_cfg.get("fontes_principais", [])]
        self.sources_parciais_root = self.base_dir / sources_cfg.get("fontes_parciais", "Fontes_Parciais")

        # Configurar caminhos dos destinos
        dest_cfg = self._settings.get("destinations", {})
        self.destino_fontes = self.base_dir / dest_cfg.get("destino_fontes", "Destino_Fontes")
        self.destino_fontes_parciais = self.base_dir / dest_cfg.get("destino_fontes_parciais", "Destino_Fontes_Parciais")

        # Regras de Negócio
        rules_cfg = self._settings.get("rules", {})
        self.file_extensions = tuple(rules_cfg.get("file_extensions", [".rem", ".REM"]))
        self.random_name_length = int(rules_cfg.get("random_name_length", 8))
        self.preserve_subfolders_parciais = bool(rules_cfg.get("preserve_subfolders_parciais", True))
        self.preserve_subfolders_fontes = bool(rules_cfg.get("preserve_subfolders_fontes", False))

        # Supabase
        supabase_cfg = self._settings.get("supabase", {})
        self.supabase_table = supabase_cfg.get("table_name", "van_processed_files")
        self.supabase_url = os.getenv(supabase_cfg.get("url_env_var", "SUPABASE_URL"))
        self.supabase_key = os.getenv(supabase_cfg.get("key_env_var", "SUPABASE_KEY"))
        self.allow_local_fallback = bool(supabase_cfg.get("allow_local_fallback", True))

        # SQLite (usado para desenvolvimento/teste local)
        sqlite_cfg = self._settings.get("sqlite", {})
        project_root = Path(__file__).resolve().parent.parent
        self.sqlite_path = project_root / sqlite_cfg.get("db_path", "metadata/metadata.db")
        self.sqlite_table = sqlite_cfg.get("table_name", "processed_files")

        # Logs
        log_cfg = self._settings.get("logging", {})
        self.log_dir = project_root / log_cfg.get("log_dir", "logs")
        self.log_file = self.log_dir / log_cfg.get("log_file", "etl_process.log")
        self.log_level = log_cfg.get("log_level", "INFO").upper()

        # Garante que os diretórios necessários existem
        self.log_dir.mkdir(parents=True, exist_ok=True)
        if self.allow_local_fallback:
            self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    def validate(self):
        """Valida se as pastas de origem existem e se as credenciais do Supabase estão configuradas."""
        errors = []
        for src in self.sources_principais:
            if not src.exists():
                errors.append(f"Diretório de origem não existe: {src}")
        if not self.sources_parciais_root.exists():
            errors.append(f"Diretório de origem parcial não existe: {self.sources_parciais_root}")
        
        # Valida credenciais do Supabase
        if not self.supabase_url or not self.supabase_key:
            if not self.allow_local_fallback:
                errors.append("Credenciais do Supabase (URL/KEY) não configuradas nas variáveis de ambiente e fallback local desativado.")

        return len(errors) == 0, errors

    def __repr__(self):
        return (f"Config(base_dir={self.base_dir}, "
                f"sources_principais={len(self.sources_principais)}, "
                f"sources_parciais_root={self.sources_parciais_root}, "
                f"supabase_configured={bool(self.supabase_url and self.supabase_key)}, "
                f"local_fallback_allowed={self.allow_local_fallback})")
