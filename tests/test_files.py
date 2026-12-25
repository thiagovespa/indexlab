"""The formats, the small dataset, the guide and the package."""

import json
import re
import struct
import subprocess
import sys
import zipfile
from collections import Counter

import charts
import jsonschema
import pytest
import write_generated_files
from conftest import COMPILER, REPOSITORY
from indexlab.build import build_generator, find_compiler, find_source, source_sha256
from indexlab.datasets import file_sha256, generate_query_set, load_catalog
from indexlab.errors import IndexlabError
from indexlab.measure import combine
from indexlab.models import PUBLISHED, Experiment, IndexEntry, ProcessResult, Summary, load_toml
from indexlab.table import render
from pydantic import ValidationError

SMALL = REPOSITORY / "catalog" / "small_65536"
LARGEST = 2**64 - 1


def words(name: str, skip: int) -> tuple[int, ...]:
    data = (SMALL / name).read_bytes()[skip:]
    return struct.unpack(f"<{len(data) // 8}Q", data)


# The small dataset


def test_small_dataset_has_the_promised_keys():
    count, *keys = words("keys.bin", 0)
    assert count == len(keys) == 65_536
    assert keys == sorted(keys)
    copies = Counter(keys)
    assert copies[0] >= 1 and copies[LARGEST] >= 1
    assert any(2 <= n <= 100 for n in copies.values())
    assert max(copies.values()) > 100


def test_query_sets_hold_the_ground_truth():
    keys = words("keys.bin", 8)
    copies = Counter(keys)
    first = {key: position for position, key in reversed(list(enumerate(keys)))}

    points = words("point_20k.bin", 56)
    assert points[20_000:] == tuple(first[key] for key in points[:20_000])
    assert all(copies[key] <= 100 for key in points[:20_000])

    ranges = words("range_10k.bin", 56)
    lows, highs = ranges[0:20_000:2], ranges[1:20_000:2]
    assert ranges[20_000::2] == tuple(first[low] for low in lows)
    assert ranges[20_001::2] == tuple(first[high] + copies[high] for high in highs)
    assert all(copies[low] <= 100 and copies[high] <= 100 for low, high in zip(lows, highs))
    assert all(keys[first[low] + 99] == high for low, high in zip(lows, highs))
    assert highs.count(LARGEST) == 6  # used in the golden counters


def test_generating_again_gives_the_checksums_of_the_catalog(home, tmp_path, monkeypatch):
    monkeypatch.setenv("INDEXLAB_HOME", str(home))
    generator = build_generator(find_compiler(COMPILER))
    keys = tmp_path / "keys.bin"
    seed = str(write_generated_files.SMALL_DATASET_SEED)
    subprocess.run([generator, "small-dataset", seed, keys], check=True)
    catalog = load_catalog()
    assert file_sha256(keys) == catalog.dataset[0].sha256
    assert seed in catalog.dataset[0].derivation
    assert [entry.name for entry in catalog.query_set] == ["point_20k", "range_10k"]
    for entry in catalog.query_set:
        out = tmp_path / entry.name
        generate_query_set(generator, entry, keys, out)
        assert file_sha256(out) == entry.sha256 == file_sha256(SMALL / f"{entry.name}.bin")


def test_native_code(tmp_path):
    """Reference values of the random number generators, SHA-256 and the SDK."""
    from indexlab.build import COMPILER_FLAGS

    program = tmp_path / "native_tests"
    native = REPOSITORY / "native"
    sources = [native / "tests" / "native_tests.cpp", native / "generators" / "generate.cpp"]
    includes = [f"-I{REPOSITORY / 'include'}", "-isystem", REPOSITORY / "third_party"]
    warnings = ["-Wall", "-Wextra", "-Werror"]
    command = [COMPILER, *COMPILER_FLAGS.split(), *warnings, *includes, *sources, "-o", program]
    subprocess.run(command, check=True)
    result = subprocess.run([program], check=False, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


# Results


def process_result(variant: str, **changes) -> dict:
    sha256 = "0" * 64
    file = {"name": "small_65536", "version": "1", "sha256": sha256}
    query_set = {"name": "point", "count": 10, "answers_sha256": sha256}
    if variant == "timed":
        query_set["pass_ns"] = [400, 100, 500, 200, 300]
    else:
        query_set["counters"] = {"key_comparisons": 25}
    result = {
        "schema_version": 1,
        "variant": variant,
        "outcome": "passed",
        "index": {
            "name": "demo",
            "implementation": "original",
            "version": "1",
            "source_sha256": sha256,
            "params": {"b": "2"},
        },
        "size_in_bytes": 1234,
        "peak_rss_bytes": 5_000_000,
        "cpu": 1,
        "warmup_passes": 1,
        "query_sets": [query_set],
        "origin": {
            "indexlab_version": "0",
            "dataset": file,
            "query_sets": [file | {"name": "point"}],
            "compiler": "c++ 1",
            "compiler_flags": "-O3",
            "environment": {
                "cpu_model": "x",
                "memory_bytes": 1,
                "governor": "x",
                "transparent_huge_pages": "x",
                "kernel": "x",
            },
            "started_at": "2026-12-24T00:00:00Z",
        },
    }
    if variant == "timed":
        result["build_ns"] = 1_500_000
    return {k: v for k, v in (result | changes).items() if v is not None}


def test_time_per_query_matches_a_hand_calculation():
    results = {name: ProcessResult(**process_result(name[:7])) for name in ("counted", "counted2")}
    results["timed"] = ProcessResult(**process_result("timed"))
    pair = combine("small_65536", results)
    experiment = load_toml(Experiment, REPOSITORY / "examples" / "experiment.toml")
    table = render(Summary(experiment=experiment, pairs=[pair]))
    [row] = [line.split() for line in table.splitlines() if line.startswith("point ")]
    # 10 queries per pass: 300, 100 and 500 ns become 30, 10 and 50 ns. 25 / 10 = 2.5.
    assert row == ["point", "demo", "1", "b=2", "passed", "30.0", "10.0", "50.0", "2.500"]
    assert "demo   1        b=2          1,234     1.500             5.0" in table


FAILING = {"query_set": "point", "query_index": 0, "query": [1], "expected": [2], "actual": [3]}
WRONG = {"outcome": "wrong_answer", "failing_query": FAILING}
NO_NUMBERS = {"size_in_bytes": None, "build_ns": None, "peak_rss_bytes": None, "query_sets": None}


@pytest.mark.parametrize(
    ("changes", "valid"),
    [
        ({}, True),
        (WRONG | NO_NUMBERS, True),
        ({"outcome": "crashed", "reason": "signal 11"} | NO_NUMBERS, True),
        (WRONG, False),
        (WRONG | NO_NUMBERS | {"size_in_bytes": 1}, False),
        (WRONG | NO_NUMBERS | {"build_ns": 1}, False),
        (NO_NUMBERS, False),
        ({"failing_query": FAILING}, False),
        ({"outcome": "wrong_answer"} | NO_NUMBERS, False),
        ({"outcome": "crashed"} | NO_NUMBERS, False),
        ({"schema_version": 2}, False),
    ],
)
def test_only_passed_results_carry_numbers(changes, valid):
    document = process_result("timed", **changes)
    schema = json.loads((REPOSITORY / "schemas" / "process_result.schema.json").read_text())
    assert jsonschema.Draft202012Validator(schema).is_valid(document) == valid
    if valid:
        ProcessResult.model_validate(document)
    else:
        with pytest.raises(ValidationError):
            ProcessResult.model_validate(document)


@pytest.mark.parametrize("name", PUBLISHED)
def test_published_schemas_are_up_to_date(name):
    published = (REPOSITORY / "schemas" / f"{name}.schema.json").read_text()
    assert published == write_generated_files.schema_text(name)


# Experiments

VALID = (REPOSITORY / "examples" / "experiment.toml").read_text()


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("schema_version = 1", "schema_version = true"),
        ("schema_version = 1", "schema_version = 1.0"),
        ("schema_version = 1", 'schema_version = "1"'),
        ("schema_version = 1", "schema_version = 2"),
        ("schema_version = 1", "schema_version = 1\nunknown = 1"),
        ('name = "first_comparison"', 'name = "../escape"'),
        ('name = "first_comparison"', 'name = "x"\n[run]\nrepeats = 0'),
        ('name = "first_comparison"', 'name = "x"\n[run]\nrepeats = "5"'),
        ('name = "my_index"', 'name = "binary_search"'),
        ('name = "my_index"', 'name = "my_index"\nparams = [{ a = true }]'),
        ('name = "my_index"', 'name = "my_index"\nparams = [{ a = 1.5 }]'),
        ('name = "my_index"', 'name = "my_index"\nparams = []'),
        ('sources = ["my_index.cpp"]', "sources = []"),
    ],
)
def test_invalid_experiments_are_refused(tmp_path, old, new):
    path = tmp_path / "experiment.toml"
    path.write_text(VALID)
    load_toml(Experiment, path)
    assert old in VALID
    path.write_text(VALID.replace(old, new, 1))
    with pytest.raises(IndexlabError, match="is not valid"):
        load_toml(Experiment, path)


def test_source_checksum_follows_the_contract(tmp_path):
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "x.h").write_text("abc")
    (tmp_path / "a.cpp").write_text("")
    empty = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    abc = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    listed = tmp_path / "expected"
    listed.write_text(f"{empty} a.cpp\n{abc} b/x.h\n")
    files = [tmp_path / "b" / "x.h", tmp_path / "a.cpp"]
    assert source_sha256(files, tmp_path) == file_sha256(listed)


def test_checksum_covers_linked_header_folders(tmp_path):
    (tmp_path / "x.cpp").write_text("")
    (tmp_path / "include").mkdir()
    (tmp_path / "ext").mkdir()
    (tmp_path / "include" / "lib").symlink_to("../ext")
    (tmp_path / "ext" / "loop").symlink_to("../include")
    entry = IndexEntry(name="x", sources=["x.cpp"], include_dirs=["include"])
    checksums = set()
    for text in ("one", "two"):
        (tmp_path / "ext" / "s.h").write_text(text)
        checksums.add(find_source(entry, tmp_path).sha256)
    assert len(checksums) == 2


# The guide and the package


def test_guide_holds_the_example_files():
    guide = (REPOSITORY / "docs" / "author-guide.md").read_text()
    blocks = re.findall(r"^```(\w+)\n(.*?)^```$", guide, re.MULTILINE | re.DOTALL)
    sources = [body for language, body in blocks if language == "cpp" and "REGISTER" in body]
    assert sources == [
        (REPOSITORY / "examples" / f"{name}.cpp").read_text()
        for name in ("my_index", "broken_index")
    ]
    first, second = [body for language, body in blocks if language == "toml"][:2]
    assert first + "\n" + second == VALID


def test_guide_states_the_oldest_versions_of_ci():
    ci = (REPOSITORY / ".github" / "workflows" / "ci.yml").read_text()
    guide = (REPOSITORY / "docs" / "author-guide.md").read_text()

    def oldest(pattern: str) -> str:
        found = re.findall(pattern, ci)
        return min(found, key=lambda version: [int(part) for part in version.split(".")])

    gcc, clang = oldest(r"compiler: g\+\+-(\d+)"), oldest(r"compiler: clang\+\+-(\d+)")
    python = oldest(r'python: "([\d.]+)"')
    assert (
        f"The oldest versions it tests are GCC {gcc}, Clang {clang} and Python {python}." in guide
    )
    assert f"- Python {python} or later" in guide
    assert f'requires-python = ">={python}"' in (REPOSITORY / "pyproject.toml").read_text()


def test_package_holds_every_file_a_run_needs(tmp_path):
    command = [sys.executable, "-m", "hatchling", "build", "-t", "wheel", "-d", str(tmp_path)]
    subprocess.run(command, cwd=REPOSITORY, check=True, capture_output=True)
    [wheel] = tmp_path.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        prefix = "indexlab/resources/"
        shipped = {n.removeprefix(prefix) for n in archive.namelist() if n.startswith(prefix)}
        for name in ("keys.bin", "point_20k.bin", "range_10k.bin", "golden_counters.toml"):
            path = f"catalog/small_65536/{name}"
            assert archive.read(prefix + path) == (REPOSITORY / path).read_bytes()
    needed = set()
    for folder in ("baselines", "catalog", "include", "native", "schemas", "third_party/nlohmann"):
        for path in (REPOSITORY / folder).rglob("*"):
            relative = path.relative_to(REPOSITORY).as_posix()
            if path.is_file() and not relative.startswith("native/tests/"):
                needed.add(relative)
    assert shipped == needed


def test_charts_show_the_numbers_of_the_summary():
    results = {name: ProcessResult(**process_result(name[:7])) for name in ("counted", "counted2")}
    results["timed"] = ProcessResult(**process_result("timed"))
    passed = combine("small_65536", results)
    failed = combine(
        "small_65536", {"x": ProcessResult(**process_result("counted", **WRONG | NO_NUMBERS))}
    )
    failed.index.name = "<script>"
    experiment = load_toml(Experiment, REPOSITORY / "examples" / "experiment.toml")
    html = charts.page(Summary(experiment=experiment, pairs=[passed, failed]))
    assert "30.0 ns median\n10.0 ns fastest pass\n50.0 ns slowest pass" in html
    assert 'class="bar" style="width:60.00%"' in html  # 30 of 50 ns
    assert "2.500 comparisons" in html
    assert "&lt;script&gt; b=2: wrong_answer" in html and html.count("<script>") == 1
