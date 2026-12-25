"""Runs the real command. INDEXLAB_TEST_COMPILER chooses the compiler (default c++)."""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[1]
INDEXES = REPOSITORY / "tests" / "indexes"
COMPILER = os.environ.get("INDEXLAB_TEST_COMPILER", "c++")

EXPERIMENT = """\
schema_version = 1
name = "test"

[run]
compiler = "{compiler}"

[[dataset]]
name = "small_65536"
version = "1"
query_sets = [{{ name = "point_20k", version = "1" }}, {{ name = "range_10k", version = "1" }}]
"""


def pytest_collection_modifyitems(items):
    """Tests that read the same long run go to one worker, so that it runs once."""
    for item in items:
        for fixture in ("mixed", "examples", "baselines"):
            if fixture in item.fixturenames:
                item.add_marker(pytest.mark.xdist_group(fixture))


@dataclass
class Run:
    stdout: str
    stderr: str
    code: int
    folder: Path | None

    @property
    def summary(self) -> dict:
        return json.loads((self.folder / "summary.json").read_text())

    def pair(self, name: str) -> dict:
        [pair] = [p for p in self.summary["pairs"] if p["index"]["name"] == name]
        return pair

    def process(self, name: str, step: str) -> dict:
        [path] = (self.folder / "results").glob(f"*_{name}_{step}.json")
        return json.loads(path.read_text())

    def rows(self, *cells: str) -> list[list[str]]:
        """Table rows that hold every given cell."""
        rows = [line.split() for line in self.stdout.splitlines()]
        return [row for row in rows if all(cell in row for cell in cells)]


@pytest.fixture(scope="session")
def home(tmp_path_factory, worker_id) -> Path:
    """Compiled code, shared by the workers of pytest-xdist. IndexLab locks each build."""
    base = tmp_path_factory.getbasetemp()
    return (base if worker_id == "master" else base.parent) / "home"


@pytest.fixture(scope="session")
def command(home):
    def run(*arguments: str, cwd: Path, **environment: str) -> Run:
        before = set((cwd / "runs").glob("*"))
        program = Path(sys.executable).with_name("indexlab")
        result = subprocess.run(
            [program, *arguments],
            cwd=cwd,
            env=os.environ | {"INDEXLAB_HOME": str(home)} | environment,
            capture_output=True,
            text=True,
            check=False,
        )
        created = set((cwd / "runs").glob("*")) - before
        folder = created.pop() if created else None
        return Run(result.stdout, result.stderr, result.returncode, folder)

    return run


@pytest.fixture(scope="session")
def run_indexes(command, tmp_path_factory):
    """Runs an experiment with the given [[index]] entries, in a folder of its own."""

    def run(*entries: str, compiler: str = COMPILER, **environment: str) -> Run:
        folder = tmp_path_factory.mktemp("author")
        shutil.copytree(INDEXES, folder, dirs_exist_ok=True)
        for source in (REPOSITORY / "examples").glob("*.cpp"):
            shutil.copy(source, folder)
        text = EXPERIMENT.format(compiler=compiler)
        text += "".join(f"\n[[index]]\n{entry}\n" for entry in entries)
        (folder / "experiment.toml").write_text(text)
        return command("run", "experiment.toml", cwd=folder, **environment)

    return run


def index(name: str, extra: str = "") -> str:
    return f'name = "{name}"\nsources = ["{name}.cpp"]\n{extra}'


@pytest.fixture(scope="session")
def examples(command, tmp_path_factory) -> Run:
    """The example experiment, copied out of the repository."""
    folder = tmp_path_factory.mktemp("examples")
    shutil.copytree(REPOSITORY / "examples", folder, dirs_exist_ok=True)
    text = (folder / "experiment.toml").read_text()
    (folder / "experiment.toml").write_text(
        text.replace("\n[[dataset]]", f'\n[run]\ncompiler = "{COMPILER}"\n\n[[dataset]]', 1)
    )
    result = command("run", "experiment.toml", cwd=folder)
    assert result.code == 0, result.stderr
    return result
