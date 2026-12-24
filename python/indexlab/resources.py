"""Finds the files that ship with IndexLab: native sources, baselines, catalog, schemas."""

from pathlib import Path

_PACKAGE = Path(__file__).resolve().parent


def root() -> Path:
    """The `resources` folder of an installed package, or the repository itself."""
    installed = _PACKAGE / "resources"
    return installed if installed.is_dir() else _PACKAGE.parents[1]
