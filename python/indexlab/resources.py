"""Finds the files of IndexLab: those that ship with it, and those it keeps for the user."""

import os
from pathlib import Path

_PACKAGE = Path(__file__).resolve().parent


def home() -> Path:
    """Holds datasets and compiled code."""
    configured = os.environ.get("INDEXLAB_HOME")
    return Path(configured or "~/.local/share/indexlab").expanduser().absolute()


def root() -> Path:
    """Native sources, baselines, catalog and schemas: the `resources` folder of an installed package, or the repository itself."""
    installed = _PACKAGE / "resources"
    return installed if installed.is_dir() else _PACKAGE.parents[1]
