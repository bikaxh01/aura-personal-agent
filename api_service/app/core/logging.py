import sys

from loguru import logger

from app.core.config import Settings

CONSOLE_LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level:<8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)
FILE_LOG_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | "
    "{name}:{function}:{line} | {message}"
)
LOG_FILE_NAME = "aura_{time:YYYY-MM-DD}.log"
LOG_RETENTION = "30 days"


def configure_logging(settings: Settings) -> None:
    """Configure Loguru console and date-based file logging."""
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.log_level,
        format=CONSOLE_LOG_FORMAT,
        colorize=True,
        backtrace=settings.debug,
    )
    logger.add(
        str(settings.log_dir / LOG_FILE_NAME),
        level=settings.log_level,
        format=FILE_LOG_FORMAT,
        rotation="00:00",
        retention=LOG_RETENTION,
        encoding="utf-8",
        backtrace=settings.debug,
    )
