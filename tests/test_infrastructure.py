import logging
from pathlib import Path

import pytest

from autorecon.core.exceptions import (
    AuthorizationError,
    AutoReconError,
    ConfigurationError,
    ExternalToolError,
    ReportGenerationError,
    ScanTimeoutError,
    ScopeViolationError,
    StorageError,
    TargetValidationError,
)
from autorecon.core.logger import configure_logging, get_scan_logger
from autorecon.utils.file_manager import (
    create_scan_directory,
    ensure_writable_directory,
    resolve_child,
)


def test_application_and_assessment_logs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    logs = tmp_path / "logs"
    root = configure_logging(logs, "DEBUG")
    root = configure_logging(logs, "DEBUG")
    scan = get_scan_logger(logs, "scan_42")
    try:
        scan.debug("Assessment message")
        root.warning("Application message")
        output = capsys.readouterr().err
        assert output.count("Assessment message") == 1
        assert "DEBUG autorecon.scan.scan_42" in output
        assert "WARNING autorecon Application message" in output
        main_log = (logs / "autorecon.log").read_text(encoding="utf-8")
        scan_log = (logs / "scan_42" / "scan.log").read_text(encoding="utf-8")
        assert "Application message" in main_log and "Assessment message" in main_log
        assert "Assessment message" in scan_log and "Application message" not in scan_log
    finally:
        for logger in (root, scan):
            for handler in list(logger.handlers):
                logger.removeHandler(handler)
                handler.close()
        root.setLevel(logging.NOTSET)
        root.propagate = True


def test_exception_hierarchy() -> None:
    for error in (
        ConfigurationError,
        TargetValidationError,
        AuthorizationError,
        ScopeViolationError,
        ExternalToolError,
        ScanTimeoutError,
        StorageError,
        ReportGenerationError,
    ):
        assert isinstance(error("problem"), AutoReconError)
    assert issubclass(ScopeViolationError, AuthorizationError)


def test_create_unique_result_directories(tmp_path: Path) -> None:
    root = tmp_path / "results"
    first = create_scan_directory(root)
    second = create_scan_directory(root)
    assert first != second
    assert first.is_dir() and second.is_dir()
    assert first.parent == second.parent == root.resolve()
    assert first.name.startswith("scan_")


def test_confined_paths_and_invalid_directories(tmp_path: Path) -> None:
    root = tmp_path / "results"
    assert resolve_child(root, Path("a/b")) == root.resolve() / "a" / "b"
    for outside in (Path("../escape"), tmp_path / "escape"):
        with pytest.raises(StorageError):
            resolve_child(root, outside)
    root.write_text("file", encoding="utf-8")
    with pytest.raises(StorageError):
        ensure_writable_directory(root)
