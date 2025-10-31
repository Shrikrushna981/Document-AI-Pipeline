from pathlib import Path
import logging
import os
from logging.handlers import TimedRotatingFileHandler
from dotenv import load_dotenv
import sys
import copy  # added import

load_dotenv()

log_dir = os.getenv("LOGS_DIRECTORY", "logs")
Path(log_dir).mkdir(parents=True, exist_ok=True)

def setup_logger(logger, log_filename):
    """Set up a logger with both file and console handlers for Google Cloud Logging."""
    global log_dir
    logger.handlers = []  # Clear any existing handlers
    
    # File handler for local log files
    log_file_path = f"{log_dir}/{log_filename}.log"
    file_handler = TimedRotatingFileHandler(log_file_path, when="midnight", interval=1, backupCount=30)
    file_handler.setLevel(logging.DEBUG)  # capture full detail in files
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
    logger.addHandler(file_handler)
    
    # Console handler: force all console output to INFO and prefix ERROR messages
    class ConsoleInfoHandler(logging.StreamHandler):
        """Emit a copied record, force level to INFO and prefix ERROR messages."""
        def emit(self, record):
            try:
                rec = copy.copy(record)
            except Exception:
                rec = record
            # Capture original severity
            orig_level = getattr(rec, "levelno", logging.INFO)
            try:
                orig_msg = rec.getMessage()
            except Exception:
                orig_msg = str(getattr(rec, "msg", ""))
            if orig_level >= logging.ERROR:
                rec.msg = f"ERROR: {orig_msg}"
            else:
                rec.msg = orig_msg
            rec.args = ()
            rec.levelno = logging.INFO
            rec.levelname = "INFO"
            super(ConsoleInfoHandler, self).emit(rec)

    console_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    console_handler = ConsoleInfoHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)  # accept all records, handler will normalize to INFO
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
def log_with_txn(txn_id: str, stage: str, message: str, level: str = "INFO", logger_name: str = "main"):
    """
    Centralized logging function with transaction ID and stage for easy tracing
    
    Args:
        txn_id: Transaction ID
        stage: Processing stage
        message: Log message
        level: Log level (INFO, ERROR, WARNING, DEBUG)
        logger_name: Name of the logger to use
    """
    logger = logging.getLogger(logger_name)
    log_message = f"{{txn_id: {txn_id}}} {{stage: {stage}}} {message}"
    
    if level.upper() == "ERROR":
        logger.error(log_message)
    elif level.upper() == "WARNING":
        logger.warning(log_message)
    elif level.upper() == "DEBUG":
        logger.debug(log_message)
    else:
        logger.info(log_message)

def log_error(txn_id: str, stage: str, error: Exception, logger_name: str = "main"):
    """
    Centralized error logging function
    
    Args:
        txn_id: Transaction ID
        stage: Processing stage
        error: Exception object
        logger_name: Name of the logger to use
    """
    log_with_txn(txn_id, stage, f"Error: {str(error)}", "ERROR", logger_name)

def log_start(txn_id: str, stage: str, message: str = "Starting", logger_name: str = "main"):
    """
    Log the start of a processing stage
    
    Args:
        txn_id: Transaction ID
        stage: Processing stage
        message: Start message
        logger_name: Name of the logger to use
    """
    log_with_txn(txn_id, stage, f"{message}", "INFO", logger_name)

def log_success(txn_id: str, stage: str, message: str = "Completed successfully", logger_name: str = "main"):
    """
    Log successful completion of a processing stage
    
    Args:
        txn_id: Transaction ID
        stage: Processing stage
        message: Success message
        logger_name: Name of the logger to use
    """
    log_with_txn(txn_id, stage, f"{message}", "INFO", logger_name)

def log_failure(txn_id: str, stage: str, message: str = "Failed", logger_name: str = "main"):
    """
    Log failure of a processing stage
    
    Args:
        txn_id: Transaction ID
        stage: Processing stage
        message: Failure message
        logger_name: Name of the logger to use
    """
    log_with_txn(txn_id, stage, f"{message}", "ERROR", logger_name)

# Set up loggers for different components
loggers = [
    "main",
    "orchestrator",
    "preprocessing", 
    "ocr",
    "entity_extraction",
    "post_processing",
    "response_builder",
    "db_logger",
    "config",
    # Service loggers that use __name__
    "services.ocr",
    "services.entity_extraction",
    "services.preprocessing",
    "services.response_builder",
    "services.orchestrator",
    "services.post_processing",
    "services.db_logger"
]

for logger_name in loggers:
    logger = logging.getLogger(logger_name)
    setup_logger(logger, logger_name)

# Create logger instances for easy import
main_logger = logging.getLogger("main")
orchestrator_logger = logging.getLogger("orchestrator")
preprocessing_logger = logging.getLogger("preprocessing")
ocr_logger = logging.getLogger("ocr")
entity_extraction_logger = logging.getLogger("entity_extraction")
post_processing_logger = logging.getLogger("post_processing")
response_builder_logger = logging.getLogger("response_builder")
db_logger = logging.getLogger("db_logger")
config_logger = logging.getLogger("config")

# Service loggers
services_ocr_logger = logging.getLogger("services.ocr")
services_entity_extraction_logger = logging.getLogger("services.entity_extraction")
services_preprocessing_logger = logging.getLogger("services.preprocessing")
services_response_builder_logger = logging.getLogger("services.response_builder")
services_orchestrator_logger = logging.getLogger("services.orchestrator")
services_post_processing_logger = logging.getLogger("services.post_processing")
services_db_logger = logging.getLogger("services.db_logger")

# Ensure all loggers are properly configured
def ensure_loggers_configured():
    """Ensure all loggers are properly configured with both file and console handlers."""
    for logger_name in loggers:
        logger = logging.getLogger(logger_name)
        # Check if logger already has handlers
        if not logger.handlers:
            setup_logger(logger, logger_name.split('.')[-1])  # Use last part of name for file

# Call this function to ensure loggers are set up
ensure_loggers_configured()

# Configure root logger to only handle unhandled logs
def configure_root_logger():
    """Configure root logger to ensure all logs are captured by Google Cloud Logging."""
    root_logger = logging.getLogger()
    
    # Clear existing handlers
    root_logger.handlers = []
    
    # Set root logger level to INFO but don't add handlers
    # This prevents unhandled logs from being lost while avoiding conflicts
    root_logger.setLevel(logging.INFO)

# Configure root logger
configure_root_logger()
