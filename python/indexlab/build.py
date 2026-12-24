"""Compiles the runner and the indexes on the user's machine, all in the same way."""

import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import cmake
import ninja

from indexlab import resources
from indexlab.datasets import file_sha256
from indexlab.errors import IndexlabError
from indexlab.models import IndexEntry

# One set of flags for the runner, every baseline and every C++ index (AD-6).
COMPILER_FLAGS = "-std=c++20 -O3 -march=x86-64-v3 -ffp-contract=off -fPIC"

_SOURCE_SUFFIXES = {".cc", ".cpp", ".cxx"}


@dataclass(frozen=True)
class Compiler:
    path: str
    version: str  # the first line of `--version`


@dataclass(frozen=True)
class IndexSource:
    """Where the code of an index is, and how a report identifies it."""

    name: str
    implementation: Literal["indexlab", "original"]
    sources: list[Path]
    include_dirs: list[Path]
    sha256: str


@dataclass(frozen=True)
class BuiltPlugin:
    timed: Path
    counted: Path
    log: Path


def home() -> Path:
    configured = os.environ.get("INDEXLAB_HOME")
    return Path(configured or "~/.local/share/indexlab").expanduser().absolute()


def find_compiler(name: str | None) -> Compiler:
    path = shutil.which(name or "c++")
    if path is None:
        raise IndexlabError(f"no C++ compiler named '{name or 'c++'}' on the PATH")
    result = subprocess.run([path, "--version"], check=False, capture_output=True, text=True)
    if result.returncode != 0 or not result.stdout:
        raise IndexlabError(f"{path} --version failed, so it is not a usable C++ compiler")
    return Compiler(os.path.abspath(path), result.stdout.splitlines()[0])


def baselines() -> list[str]:
    folder = resources.root() / "baselines"
    return sorted(manifest.parent.name for manifest in folder.glob("*/manifest.toml"))


def find_source(entry: IndexEntry, experiment_folder: Path) -> IndexSource:
    if entry.build_command or entry.compiler or entry.compiler_flags or not entry.counters:
        raise IndexlabError(
            f"index {entry.name}: this version of IndexLab does not support build_command, "
            "compiler, compiler_flags or counters = false"
        )
    if entry.sources is None:
        return _baseline_source(entry)

    sources = [experiment_folder / source for source in entry.sources]
    include_dirs = [experiment_folder / folder for folder in entry.include_dirs]
    for source in sources:
        if not source.is_file():
            raise IndexlabError(f"index {entry.name}: no source file {source}")
        if source.suffix not in _SOURCE_SUFFIXES:
            raise IndexlabError(
                f"index {entry.name}: {source.name} is not a C++ source file "
                f"({', '.join(sorted(_SOURCE_SUFFIXES))})"
            )
    for folder in include_dirs:
        if not folder.is_dir():
            raise IndexlabError(f"index {entry.name}: no include directory {folder}")
        if experiment_folder.resolve().is_relative_to(folder.resolve()):
            # The results of each run would count as sources, and change the checksum.
            raise IndexlabError(
                f"index {entry.name}: include directory {folder} contains the experiment. "
                "Put the headers in a folder of their own"
            )
    files = sources + [path for folder in include_dirs for path in _files_under(folder)]
    sha256 = source_sha256(files, experiment_folder)
    return IndexSource(entry.name, "original", sources, include_dirs, sha256)


def source_sha256(files: list[Path], base: Path) -> str:
    """SHA-256 over one line per file: its checksum and its path relative to `base`."""
    by_path = {Path(os.path.relpath(file, base)).as_posix(): file for file in files}
    lines = "".join(f"{file_sha256(by_path[path])} {path}\n" for path in sorted(by_path))
    return hashlib.sha256(lines.encode()).hexdigest()


def build_runner(compiler: Compiler) -> Path:
    root = resources.root()
    inputs = [root / "include", root / "native", root / "third_party" / "nlohmann"]
    folder = _build("native", root / "native", compiler, ["runner"], inputs, {})
    return folder / "runner"


def build_generator(compiler: Compiler) -> Path:
    root = resources.root()
    inputs = [root / "include", root / "native", root / "third_party" / "nlohmann"]
    folder = _build("native", root / "native", compiler, ["generator"], inputs, {})
    return folder / "generator"


def build_plugin(
    source: IndexSource, compiler: Compiler, copy_to: Path | None = None
) -> BuiltPlugin:
    """Builds both variants. A run copies them, so that a later build cannot replace them."""
    root = resources.root()
    project = root / "native" / "plugin"
    options = {
        "INDEXLAB_SDK": str(root / "include"),
        "INDEXLAB_SOURCES": ";".join(str(path.absolute()) for path in source.sources),
        "INDEXLAB_INCLUDE_DIRS": ";".join(str(path.absolute()) for path in source.include_dirs),
    }
    inputs = [root / "include", project, *source.sources, *source.include_dirs]
    folder = _build(source.name, project, compiler, ["timed", "counted"], inputs, options, copy_to)
    libraries = copy_to or folder
    return BuiltPlugin(libraries / "timed.so", libraries / "counted.so", folder / "build.log")


def _baseline_source(entry: IndexEntry) -> IndexSource:
    if entry.name not in baselines():
        raise IndexlabError(
            f"index {entry.name} has no sources, and is not a baseline of IndexLab "
            f"({', '.join(baselines())})"
        )
    if entry.include_dirs:
        raise IndexlabError(f"index {entry.name}: include_dirs needs sources")
    folder = resources.root() / "baselines" / entry.name
    manifest = tomllib.loads((folder / "manifest.toml").read_text("utf-8"))
    sources = [folder / source for source in manifest["sources"]]
    sha256 = source_sha256(_files_under(folder), folder)
    return IndexSource(entry.name, "indexlab", sources, [], sha256)


def _files_under(folder: Path, above: tuple[Path, ...] = ()) -> list[Path]:
    """Every file, also behind links to folders. A link to a folder above it ends there."""
    real = folder.resolve()
    if real in above:
        return []
    files = []
    for path in folder.iterdir():
        if path.is_dir():
            files += _files_under(path, (*above, real))
        elif path.is_file():
            files.append(path)
    return files


def _build(
    name: str,
    project: Path,
    compiler: Compiler,
    targets: list[str],
    inputs: list[Path],
    options: dict[str, str],
    copy_to: Path | None = None,
) -> Path:
    """Builds in a folder named after everything that shapes the result.

    Ninja still runs every time: it notices a changed header that `inputs` misses.
    """
    cmake_program = Path(cmake.CMAKE_BIN_DIR) / "cmake"
    ninja_program = Path(ninja.BIN_DIR) / "ninja"
    files = [f for i in inputs for f in (_files_under(i) if i.is_dir() else [i])]
    identity = [str(project), str(cmake_program), compiler.path, compiler.version, COMPILER_FLAGS]
    identity += [json.dumps(options, sort_keys=True), source_sha256(files, Path("/"))]
    key = hashlib.sha256("\n".join(identity).encode()).hexdigest()[:16]
    folder = home() / "build" / f"{name}-{key}"
    folder.mkdir(parents=True, exist_ok=True)

    configure = [str(cmake_program), "-S", str(project), "-B", str(folder), "-G", "Ninja"]
    options = options | {
        "CMAKE_MAKE_PROGRAM": str(ninja_program),
        "CMAKE_CXX_COMPILER": compiler.path,
        "CMAKE_CXX_FLAGS": COMPILER_FLAGS,
        "CMAKE_BUILD_TYPE": "",
    }
    configure += [f"-D{option}={value}" for option, value in options.items()]
    compile_ = [str(cmake_program), "--build", str(folder), "--verbose", "--target", *targets]

    # Flags from the environment would reach the compiler without reaching the table.
    environment = {
        variable: value
        for variable, value in os.environ.items()
        if variable not in ("CXXFLAGS", "LDFLAGS") and not variable.startswith("CMAKE_")
    }
    log_path = folder / "build.log"
    with (folder / "lock").open("w") as lock, log_path.open("a", encoding="utf-8") as log:
        fcntl.flock(lock, fcntl.LOCK_EX)
        commands = [compile_] if (folder / "build.ninja").exists() else [configure, compile_]
        for command in commands:
            result = subprocess.run(
                command, env=environment, stdout=log, stderr=subprocess.STDOUT, check=False
            )
            if result.returncode != 0:
                log.flush()
                tail = log_path.read_text("utf-8", "replace").splitlines()[-40:]
                raise IndexlabError(
                    "\n".join([f"{name} does not build:", *tail, f"Log: {log_path}"])
                )
        if copy_to:  # while the lock keeps other builds away
            copy_to.mkdir(parents=True)
            for target in targets:
                shutil.copy(folder / f"{target}.so", copy_to)
    return folder
