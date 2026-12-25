"""The `indexlab` command. Standard output is the table, and the rest goes to standard error."""

from pathlib import Path

import click

from indexlab import __version__
from indexlab.errors import IndexlabError
from indexlab.measure import build_experiment, run_experiment
from indexlab.store import fetch_dataset, import_dataset
from indexlab.table import render

_experiment = click.argument("experiment", type=click.Path(path_type=Path))


def _progress(message: str) -> None:
    click.echo(message, err=True)


class _Group(click.Group):
    def invoke(self, ctx):
        try:
            return super().invoke(ctx)
        except IndexlabError as error:
            raise click.ClickException(str(error)) from error
        except BrokenPipeError:
            raise
        except OSError as error:  # for example a folder without write access
            raise click.ClickException(str(error)) from error


@click.group(cls=_Group)
@click.version_option(__version__, prog_name="indexlab")
def main() -> None:
    """Measure indexes over sorted keys, and check every answer they give."""


@main.command()
@_experiment
def build(experiment: Path) -> None:
    """Compile the runner and every index of EXPERIMENT."""
    indexes = build_experiment(experiment, _progress).indexes
    failed = [index.source.name for index in indexes if index.failure]
    if failed:
        raise IndexlabError(f"these indexes do not build: {', '.join(failed)}")


@main.command()
@_experiment
def run(experiment: Path) -> None:
    """Build what is missing, measure EXPERIMENT and print the table.

    An index that fails is a result, not an error: the exit code is 0.
    """
    summary, folder = run_experiment(experiment, _progress)
    click.echo(render(summary), nl=False)
    click.echo(f"Results: {folder}", err=True)


@main.group()
def data() -> None:
    """Get the datasets that do not ship with IndexLab."""


@data.command()
@click.argument("dataset")
def fetch(dataset: str) -> None:
    """Download DATASET, check it and generate its query sets."""
    click.echo(f"Stored: {fetch_dataset(dataset, _progress)}", err=True)


@data.command("import")
@click.argument("dataset")
@click.argument("file", type=click.Path(path_type=Path))
def import_(dataset: str, file: Path) -> None:
    """Store DATASET from FILE, which you downloaded yourself. FILE stays as it is."""
    click.echo(f"Stored: {import_dataset(dataset, file, _progress)}", err=True)
