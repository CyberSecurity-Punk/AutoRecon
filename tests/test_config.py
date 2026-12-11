from pathlib import Path

import pytest

from autorecon.config import Settings, load_settings
from autorecon.core.exceptions import ConfigurationError


def test_default_yaml_matches_installed_defaults() -> None:
    path = Path(__file__).resolve().parents[1] / "config" / "default.yaml"
    assert load_settings(path, environ={}) == Settings()


def test_installed_defaults_without_local_yaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert load_settings(environ={}) == Settings()


def test_config_precedence(tmp_path: Path) -> None:
    source = tmp_path / "app.yaml"
    source.write_text(
        "max_workers: 3\nlog_level: WARNING\nresults_dir: evidence\n", encoding="utf-8"
    )
    env = {"AUTORECON_CONFIG": str(source), "AUTORECON_MAX_WORKERS": "5"}
    settings = load_settings(environ=env, overrides={"log_level": "debug"})
    assert settings.max_workers == 5
    assert settings.log_level == "DEBUG"
    assert settings.results_dir == Path("evidence")
    assert load_settings(source, environ=env, overrides={"max_workers": 6}).max_workers == 6


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("max_workers: 0", "max_workers"),
        ("default_timeout: .inf", "default_timeout"),
        ("requests_per_second: true", "requests_per_second"),
        ("results_dir: ' '", "results_dir"),
        ("max_workers: 2\nper_host_concurrency: 3", "per_host_concurrency"),
        ("evidence_workers: 9", "evidence_workers"),
        ("evidence_queue_size: 65", "evidence_queue_size"),
        ("evidence_record_bytes: true", "evidence_record_bytes"),
        ("evidence_batch_records: 10001", "evidence_batch_records"),
        ("api_token: secret", "unknown setting"),
        ("[incomplete", "invalid YAML"),
        ("- items", "mapping"),
    ],
)
def test_invalid_settings(tmp_path: Path, content: str, message: str) -> None:
    source = tmp_path / "invalid.yaml"
    source.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigurationError, match=message):
        load_settings(source, environ={})


def test_validation_error_omits_environment_value() -> None:
    with pytest.raises(ConfigurationError, match="log_level") as exc:
        load_settings(environ={"AUTORECON_LOG_LEVEL": "sensitive-value"})
    assert "sensitive-value" not in str(exc.value)


def test_selected_config_must_exist(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        load_settings(tmp_path / "missing.yaml", environ={})
