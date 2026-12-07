import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from autorecon.integrations.tool_checker import check_tools


def test_missing_tools_do_not_start_processes() -> None:
    with (
        patch("autorecon.integrations.tool_checker.shutil.which", return_value=None),
        patch("autorecon.integrations.tool_checker.subprocess.run") as run,
    ):
        assert [tool.status for tool in check_tools()] == ["Missing"] * 3
        run.assert_not_called()


def test_tool_lookup_ignores_implicit_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "autorecon.integrations.tool_checker.os.get_exec_path",
        lambda: [
            "",
            "relative-bin",
            str(tmp_path),
        ],
    )
    with patch("autorecon.integrations.tool_checker.shutil.which", return_value=None) as which:
        assert [tool.status for tool in check_tools()] == ["Missing"] * 3
    names = ["subfinder", "httpx", "nmap"]
    assert [call.args[0] for call in which.call_args_list] == [
        str(tmp_path / name) for name in names
    ]


def test_versions_are_checked_with_fixed_arguments(tmp_path: Path) -> None:
    executable = tmp_path / "tool.exe"
    executable.touch()
    responses = [
        subprocess.CompletedProcess([], 0, "", "[INF] Current Version: v2.9.0"),
        subprocess.CompletedProcess([], 0, "", "[INF] Current Version: v1.7.0"),
        subprocess.CompletedProcess([], 0, "Nmap version 7.95 ( example )", ""),
    ]
    with (
        patch("autorecon.integrations.tool_checker.shutil.which", return_value=str(executable)),
        patch("autorecon.integrations.tool_checker.subprocess.run", side_effect=responses) as run,
    ):
        results = check_tools(timeout=2)
    assert [result.status for result in results] == ["Available"] * 3
    assert [result.version for result in results] == ["v2.9.0", "v1.7.0", "7.95"]
    assert run.call_args_list[1].args[0] == [str(executable.resolve()), "-version", "-duc", "-nc"]
    assert run.call_args_list[2].args[0] == [str(executable.resolve()), "--version"]
    assert all(
        call.kwargs["timeout"] == 2 and call.kwargs["stdin"] == subprocess.DEVNULL
        for call in run.call_args_list
    )


@pytest.mark.parametrize(
    ("response", "status"),
    [
        (subprocess.CompletedProcess([], 0, "Python HTTPX 0.28.1", ""), "Unrecognized"),
        (subprocess.TimeoutExpired([], 1), "Timed out"),
        (subprocess.CalledProcessError(2, []), "Check failed"),
    ],
)
def test_httpx_reports_unrecognized_versions_and_failures(
    tmp_path: Path, response: subprocess.CompletedProcess[str] | Exception, status: str
) -> None:
    executable = tmp_path / "httpx.exe"
    executable.touch()
    with (
        patch(
            "autorecon.integrations.tool_checker.shutil.which",
            side_effect=lambda name: str(executable) if Path(name).name == "httpx" else None,
        ),
        patch("autorecon.integrations.tool_checker.subprocess.run", side_effect=[response]),
    ):
        result = check_tools()[1]
    assert result.status == status
    assert result.version is None
