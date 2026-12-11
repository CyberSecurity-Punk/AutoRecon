import logging
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from typer.testing import CliRunner

from autorecon import __version__
from autorecon.cli import app
from autorecon.core.exceptions import ExternalToolError
from autorecon.core.scope import DomainRule, ScopeRules
from autorecon.integrations.tool_checker import ToolResult
from autorecon.storage.scope_review import RevisionReason, ScopeReview

runner = CliRunner()


@pytest.fixture(autouse=True)
def isolated_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)
    for name in os.environ:
        if name.startswith("AUTORECON_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("COLUMNS", "100")
    yield
    logger = logging.getLogger("autorecon")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(logging.NOTSET)
    logger.propagate = True


@pytest.fixture
def blocked_target_activity(monkeypatch: pytest.MonkeyPatch) -> Mock:
    activity = Mock(side_effect=AssertionError("offline command attempted network or process I/O"))
    for name in (
        "socket.getaddrinfo",
        "socket.gethostbyname",
        "socket.create_connection",
        "socket.socket.connect",
        "socket.socket.connect_ex",
        "subprocess.run",
        "subprocess.Popen",
    ):
        monkeypatch.setattr(name, activity)
    return activity


def test_startup_shows_banner_and_initializes_local_directories(tmp_path: Path) -> None:
    result = runner.invoke(app)
    assert result.exit_code == 0, result.output
    assert r"/ \  _" in result.output
    assert f"AutoRecon {__version__}" in result.output
    assert "Python " in result.output
    assert "Configuration loaded successfully." in result.output
    assert "Environment initialized." in result.output
    assert "Commands" in result.output
    assert "\x1b[" not in result.output
    assert (tmp_path / "logs" / "autorecon.log").is_file()
    assert (tmp_path / "results").is_dir()


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["--version"], f"AutoRecon {__version__}"),
        (["version"], f"AutoRecon {__version__}"),
        (["scan", "--help"], "--dry-run"),
        (["config", "--help"], "validate"),
    ],
)
def test_version_and_help_do_not_load_settings(
    args: list[str], expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AUTORECON_CONFIG", "missing.yaml")
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert expected in result.output


def test_help_lists_all_commands() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0, result.output
    for command in (
        "scan",
        "subdomains",
        "hosts",
        "ports",
        "directories",
        "tools",
        "config",
        "history",
        "report",
        "version",
    ):
        assert command in result.output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["scan", "--target", "example.com"], "Preflight passed"),
        (["subdomains", "--target", "example.com"], "Subdomain enumeration is unavailable"),
        (["hosts", "--target", "2001:db8::1"], "Live-host detection is unavailable"),
        (["ports", "--target", "192.0.2.0/24"], "Port scanning is unavailable"),
        (["directories", "--target", "http://[::1]:3000"], "Directory discovery is unavailable"),
        (["history"], "Scan history is unavailable"),
        (
            ["report", "--scan-id", "scan_42", "--format", "JSON"],
            "Report generation (json) is unavailable",
        ),
    ],
)
def test_reserved_commands_report_unavailable(args: list[str], message: str) -> None:
    result = runner.invoke(app, args)
    assert result.exit_code == 3, result.output
    assert message in result.stderr


@pytest.mark.parametrize(
    ("target", "exit_code", "message"),
    [
        ("example.test", 3, "Port scanning is unavailable"),
        ("192.0.2.1", 3, "Port scanning is unavailable"),
        ("2001:db8::/32", 3, "Port scanning is unavailable"),
        ("192.0.2.1/24", 2, "Invalid --target"),
    ],
)
def test_ports_preflight_has_no_network_process_or_file_activity(
    target: str, exit_code: int, message: str, tmp_path: Path, blocked_target_activity: Mock
) -> None:
    result = runner.invoke(app, ["ports", "--target", target])

    assert result.exit_code == exit_code, result.output
    assert message in result.stderr
    blocked_target_activity.assert_not_called()
    assert list(tmp_path.iterdir()) == []


def test_ports_dry_run_checks_pinned_scope_without_writing(
    tmp_path: Path, blocked_target_activity: Mock
) -> None:
    database = tmp_path / "scope.sqlite3"
    review = ScopeReview(database)
    operator = uuid4()
    expires_at = datetime.now(UTC) + timedelta(days=1)
    scope = review.approve(
        operator,
        ScopeRules(
            domains=(DomainRule(name="example.test", include_subdomains=True),),
            networks=("192.0.2.0/24", "2001:db8::/32"),
            excluded_networks=("192.0.2.128/25",),
        ),
        acknowledged=True,
        expires_at=expires_at,
    )
    original = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    revised = review.revise(
        scope.scope_id,
        operator,
        ScopeRules(networks=("198.51.100.0/24",)),
        previous_revision=1,
        acknowledged=True,
        expires_at=expires_at,
        reason=RevisionReason.SCOPE_CHANGED,
    )
    later = review.open_assessment(
        scope.scope_id, operator, revision=revised.revision, acknowledged=True
    )
    before = database.read_bytes()
    args = ["ports", "--scope-db", str(database), "--dry-run"]

    for assessment, target, code, message in (
        (original, "service.example.test", 0, "pinned revision 1"),
        (original, "192.0.2.0/25", 0, "pinned revision 1"),
        (original, "192.0.2.0/24", 1, "outside the approved assessment scope"),
        (original, "2001:db8::1", 0, "pinned revision 1"),
        (original, "198.51.100.1", 1, "outside the approved assessment scope"),
        (later, "198.51.100.1", 0, "pinned revision 2"),
    ):
        result = runner.invoke(
            app, [*args, "--assessment-id", str(assessment), "--target", target, "--authorized"]
        )
        assert result.exit_code == code, result.output
        assert message in result.output

    missing_ack = runner.invoke(
        app, [*args, "--assessment-id", str(original), "--target", "service.example.test"]
    )
    assert missing_ack.exit_code == 2, missing_ack.output
    assert "Dry run requires --authorized" in missing_ack.output
    assert database.read_bytes() == before
    assert list(tmp_path.iterdir()) == [database]
    blocked_target_activity.assert_not_called()


def test_ports_dry_run_rejects_expired_and_unknown_assessments(
    tmp_path: Path, blocked_target_activity: Mock
) -> None:
    database = tmp_path / "scope.sqlite3"
    now = datetime.now(UTC)
    review = ScopeReview(database, clock=lambda: now - timedelta(days=2))
    operator = uuid4()
    scope = review.approve(
        operator,
        ScopeRules(networks=("192.0.2.0/24",)),
        acknowledged=True,
        expires_at=now - timedelta(days=1),
    )
    expired = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    before = database.read_bytes()
    args = [
        "ports",
        "--scope-db",
        str(database),
        "--target",
        "192.0.2.1",
        "--authorized",
        "--dry-run",
    ]

    for assessment in (expired, uuid4()):
        result = runner.invoke(app, [*args, "--assessment-id", str(assessment)])
        assert result.exit_code == 1, result.output
        assert "Authorization or scope validation failed." in result.output

    assert database.read_bytes() == before
    blocked_target_activity.assert_not_called()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["scan"], "--target"),
        (["scan", "--target", " "], "requires a non-empty value"),
        (["scan", "--target", "192.0.2.1/24"], "Invalid --target"),
        (["scan", "--target", "example.com", "--workers", "0"], "--workers"),
        (["scan", "--target", "example.com", "--timeout", "0"], "default_timeout"),
        (["scan", "--target", "example.com", "--timeout", "nan"], "default_timeout"),
        (["scan", "--target", "example.com", "--output", ""], "results_dir"),
        (["subdomains", "--target", "192.0.2.1"], "Invalid --target"),
        (["hosts", "--target", "999.999.1.1"], "Invalid --target"),
        (["ports", "--target", "192.0.2.0/33"], "Invalid --target"),
        (["directories", "--target", "ftp://example.com"], "HTTP or HTTPS URL"),
        (["directories", "--target", "https://user:password@example.com"], "without credentials"),
        (["directories", "--target", "https://example.com:99999"], "Invalid --target"),
        (["report"], "--scan-id"),
        (["report", "--scan-id", "../other"], "--scan-id must start"),
        (["report", "--scan-id", "scan_42", "--format", "pdf"], "pdf"),
        (["config", "validate", "--config", ""], "--config requires"),
        (["config", "validate", "--config", "missing.yml"], "was not found"),
        (["--config", "missing.yml", "hosts", "--target", "example.com"], "was not found"),
        (["config", "validate", "--config", ".env"], "Choose a local .yaml"),
        (
            ["config", "validate", "--config", "//example.invalid/share/config.yaml"],
            "Choose a readable local configuration file",
        ),
    ],
)
def test_invalid_arguments_have_usage_exit_code(args: list[str], message: str) -> None:
    result = runner.invoke(app, args)
    assert result.exit_code == 2, result.output
    assert message in result.stderr
    assert "user:password" not in result.output


def test_validate_rejects_non_files_and_invalid_output_paths(tmp_path: Path) -> None:
    (tmp_path / "folder.yaml").mkdir()
    config = runner.invoke(app, ["config", "validate", "--config", "folder.yaml"])
    assert config.exit_code == 2
    assert "regular file" in config.stderr

    file_path = tmp_path / "ordinary-file"
    file_path.write_text("data", encoding="utf-8")
    output = runner.invoke(
        app,
        ["scan", "--dry-run", "--target", "example.com", "--output", str(file_path / "results")],
    )
    assert output.exit_code == 2
    assert "Invalid results directory" in output.stderr


def test_configuration_precedence_and_redaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "custom.yaml"
    content = "max_workers: 6\ndefault_timeout: 25\nresults_dir: private-output\n"
    source.write_text(content, encoding="utf-8")
    monkeypatch.setenv("AUTORECON_CONFIG", str(source))
    monkeypatch.setenv("AUTORECON_DEFAULT_TIMEOUT", "30")
    monkeypatch.setenv("AUTORECON_APP_NAME", "private-environment-value")
    monkeypatch.setenv("AUTORECON_API_KEY", "secret-token")
    result = runner.invoke(app, ["--timeout", "35", "config", "show", "--workers", "7"])
    assert result.exit_code == 0, result.output
    assert "max_workers" in result.output and "7" in result.output
    assert "default_timeout" in result.output and "35.0" in result.output
    assert "[redacted]" in result.output
    for value in ("private-environment-value", "private-output", "secret-token"):
        assert value not in result.output
    assert source.read_text(encoding="utf-8") == content


def test_config_validate_writes_no_output(tmp_path: Path) -> None:
    result = runner.invoke(app, ["config", "validate", "--output", "new-results"])
    assert result.exit_code == 0, result.output
    assert "Configuration is valid" in result.output
    assert list(tmp_path.iterdir()) == []


def test_dry_run_is_offline_and_preserves_files(
    tmp_path: Path, blocked_target_activity: Mock
) -> None:
    source = tmp_path / "custom.yml"
    original = "max_workers: 6\ndefault_timeout: 8\n"
    source.write_text(original, encoding="utf-8")
    result = runner.invoke(
        app,
        [
            "--config",
            "ignored.yml",
            "--timeout",
            "11",
            "scan",
            "--target",
            "example.com",
            "--config",
            "custom.yml",
            "--dry-run",
            "--output-dir",
            "new-results",
            "--workers",
            "9",
            "--timeout",
            "2.5",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Dry run passed" in result.output
    assert "Maximum workers: 9" in result.output
    assert "Timeout: 2.5s" in result.output
    blocked_target_activity.assert_not_called()
    assert list(tmp_path.iterdir()) == [source]
    assert source.read_text(encoding="utf-8") == original


def test_integrates_local_tool_checker(monkeypatch: pytest.MonkeyPatch) -> None:
    checker = Mock(
        return_value=[
            ToolResult("Subfinder", "Missing"),
            ToolResult("ProjectDiscovery HTTPX", "Available", "v1.7.0"),
            ToolResult("Nmap", "Check failed"),
        ]
    )
    monkeypatch.setattr("autorecon.commands.tools.check_tools", checker)
    result = runner.invoke(app, ["tools", "--timeout", "2"])
    assert result.exit_code == 0, result.output
    checker.assert_called_once_with(2)
    for label in ("ProjectDiscovery HTTPX", "v1.7.0", "Absent", "Present", "Python httpx package"):
        assert label in result.output


@pytest.mark.parametrize(
    "error", [RuntimeError("private value"), ExternalToolError("private value")]
)
def test_debug_diagnostics_do_not_echo_exception_values(
    error: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_: float) -> None:
        raise error

    monkeypatch.setattr("autorecon.commands.tools.check_tools", fail)
    normal = runner.invoke(app, ["tools"])
    debug = runner.invoke(app, ["--debug", "tools"])
    assert normal.exit_code == debug.exit_code == 1
    assert "Diagnostic:" not in normal.stderr
    assert f"Diagnostic: {type(error).__name__}" in debug.stderr
    for result in (normal, debug):
        assert "Traceback" not in result.output
        assert "private value" not in result.output
