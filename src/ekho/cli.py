"""The ``ekho`` command line."""

from importlib.metadata import version
from typing import Annotated

import truststore
import typer

app = typer.Typer(name="ekho", no_args_is_help=True, add_completion=False)


def _show_version(requested: bool) -> None:
    if requested:
        typer.echo(f"ekho {version('ekho')}")
        raise typer.Exit


@app.callback()
def _root(
    _version: Annotated[
        bool,
        typer.Option(
            "--version", callback=_show_version, is_eager=True, help="Show the version and exit."
        ),
    ] = False,
) -> None:
    """Find who and what is mentioned in Georgian-language audio."""


def main() -> None:
    """Run the ``ekho`` console script."""
    # Verify HTTPS against the operating system's certificate store: on networks that
    # inspect TLS, that store holds the inspecting CA, which certifi's bundle lacks.
    truststore.inject_into_ssl()
    app()
