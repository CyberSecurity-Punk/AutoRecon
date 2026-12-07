"""Configure application and per-assessment logging."""

import logging
from pathlib import Path

from autorecon.config import LogLevel
from autorecon.core.exceptions import StorageError
from autorecon.utils.file_manager import ensure_writable_directory, resolve_child

_FORMAT = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")


def configure_logging(logs_dir: Path, level: LogLevel = "INFO") -> logging.Logger:
    """Configure the AutoRecon logger without changing the process root logger."""
    directory = ensure_writable_directory(logs_dir)
    file_handler = _open_log(directory, Path("autorecon.log"))
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(_FORMAT)

    logger = logging.getLogger("autorecon")
    logger.setLevel(level)
    logger.propagate = False
    _replace_handlers(logger, (file_handler, console_handler))
    return logger


def get_scan_logger(logs_dir: Path, scan_id: str) -> logging.Logger:
    """Route assessment messages to their own file and the application logger."""
    relative = Path(scan_id)
    if len(relative.parts) != 1 or not scan_id.replace("_", "").replace("-", "").isalnum():
        raise StorageError("Invalid assessment identifier.")
    directory = ensure_writable_directory(resolve_child(logs_dir, relative))
    logger = logging.getLogger(f"autorecon.scan.{scan_id}")
    _replace_handlers(logger, (_open_log(directory, Path("scan.log")),))
    return logger


def _open_log(directory: Path, filename: Path) -> logging.FileHandler:
    try:
        handler = logging.FileHandler(resolve_child(directory, filename), encoding="utf-8")
    except OSError as exc:
        raise StorageError("Could not open the application log file.") from exc
    handler.setFormatter(_FORMAT)
    return handler


def _replace_handlers(logger: logging.Logger, handlers: tuple[logging.Handler, ...]) -> None:
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    for handler in handlers:
        logger.addHandler(handler)
