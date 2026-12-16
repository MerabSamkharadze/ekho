from importlib.metadata import version

import pytest
import truststore
from typer.testing import CliRunner

from ekho import cli

runner = CliRunner()


def test_help_describes_the_tool() -> None:
    result = runner.invoke(cli.app, ["--help"])

    assert result.exit_code == 0
    assert "Georgian-language audio" in result.output


def test_version_prints_the_installed_version() -> None:
    result = runner.invoke(cli.app, ["--version"])

    assert result.exit_code == 0
    assert result.output.strip() == f"ekho {version('ekho')}"


def test_main_trusts_the_os_certificate_store_before_anything_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(truststore, "inject_into_ssl", lambda: calls.append("truststore"))
    monkeypatch.setattr(cli, "app", lambda: calls.append("app"))

    cli.main()

    assert calls == ["truststore", "app"]
