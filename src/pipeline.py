"""
Script de Orquestração do Pipeline de ETL - VAN Centralizada
Coordena os passos de Extração, Transformação e Carga.
"""
import sys
import logging
from pathlib import Path
from typing import Dict, Any, Optional

# Adiciona a pasta pai do script ao path do Python para permitir importações locais
sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.config import Config
from src.database import DatabaseManager
from src.extractor import Extractor
from src.transformer import Transformer
from src.loader import Loader

def setup_logging(config: Config):
    """Configura o sistema de logs baseado nos parâmetros de configuração."""
    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(config.log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout)
        ]
    )

def run_etl(airflow_run_id: Optional[str] = None, config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Função principal de execução do pipeline ETL.
    Pode ser chamada diretamente por um script local ou por um operador do Airflow.
    """
    # 1. Inicializar configurações
    config = Config(config_path)
    
    # 2. Configurar logs
    setup_logging(config)
    logger = logging.getLogger("etl_pipeline")
    logger.info("=" * 60)
    logger.info("Iniciando Pipeline de ETL de Remessas Bancárias - VAN Centralizada")
    if airflow_run_id:
        logger.info(f"Executado via Airflow. Run ID: {airflow_run_id}")
    logger.info("=" * 60)

    # 3. Validar caminhos de origem
    valid, errors = config.validate()
    if not valid:
        for err in errors:
            logger.error(err)
        logger.error("Falha na validação de diretórios de entrada. Abortando execução.")
        return {"status": "FAILED", "errors": errors, "processed_count": 0}

    # 4. Inicializar componentes
    db_manager = DatabaseManager(config)
    extractor = Extractor(config)
    transformer = Transformer(config)
    loader = Loader(config, db_manager)

    summary = {
        "status": "SUCCESS",
        "total_extracted": 0,
        "total_success": 0,
        "total_failed": 0,
        "files_processed": []
    }

    try:
        # 5. Loop do ETL por arquivo encontrado
        for raw_metadata in extractor.scan_files():
            summary["total_extracted"] += 1
            filename = raw_metadata["original_name"]
            logger.info(f"Processando arquivo [{summary['total_extracted']}]: {filename}")

            # ETAPA: Transform
            transformed_metadata = transformer.transform(raw_metadata)

            # ETAPA: Load
            final_metadata = loader.load(transformed_metadata, airflow_run_id=airflow_run_id)

            # Contabilizar resultados
            if final_metadata["status"] == "SUCCESS":
                summary["total_success"] += 1
                logger.info(f"Sucesso: {filename} -> {final_metadata['new_name']}")
            else:
                summary["total_failed"] += 1
                logger.error(f"Falha: {filename}. Erro: {final_metadata.get('error_message')}")

            summary["files_processed"].append({
                "original_name": final_metadata["original_name"],
                "new_name": final_metadata.get("new_name"),
                "type": final_metadata.get("remittance_type"),
                "status": final_metadata["status"]
            })

        logger.info("=" * 60)
        logger.info("Resumo da Execução:")
        logger.info(f"  Total Extraído: {summary['total_extracted']}")
        logger.info(f"  Sucesso:        {summary['total_success']}")
        logger.info(f"  Falhas:         {summary['total_failed']}")
        logger.info("=" * 60)

    except Exception as e:
        logger.critical(f"Erro crítico durante a execução do pipeline: {e}", exc_info=True)
        summary["status"] = "CRITICAL_ERROR"
        summary["error_message"] = str(e)
    finally:
        # Fechar conexão com banco
        db_manager.close()

    return summary

if __name__ == "__main__":
    # Permite execução manual via terminal
    run_etl()
