"""Prints a summary as plain text. The summary file is its only input."""

from indexlab.models import FailingQuery, Pair, PairQuerySetResult, Summary

# What the runner writes before each pass. No answer can be this large.
_NOT_WRITTEN = 2**64 - 1

_NOTES = [
    "Queries are independent: an index finishes one query before it starts the next.",
    "A range time covers finding both ends of the range. It covers no scan of the keys between them.",
    "Times are per query, over the measured passes. Counters are averages per query, from separate runs.",
    "Peak memory is that of the whole process, including the keys and the query sets.",
]


_LEAVES_NOTE = (
    "The leaves of btree store no position per key. A lookup computes it from the position of "
    "the first key of the leaf."
)


def notes(summary: Summary) -> list[str]:
    """What a reader must know to compare the numbers fairly."""
    nodes = []
    for pair in summary.pairs:
        counted = any("node_accesses" in (r.counters or {}) for r in pair.results or [])
        if pair.node and (counted or pair.counters_withheld):
            name = " ".join([pair.index.name, *_params(pair)])
            nodes.append(f"Node of {name}: {pair.node.description}, {pair.node.bytes:,} bytes.")
    own = {(pair.index.implementation, pair.index.name) for pair in summary.pairs}
    leaves = [_LEAVES_NOTE] if ("indexlab", "btree") in own else []
    return [*dict.fromkeys(nodes), *leaves, *_NOTES]


def render(summary: Summary) -> str:
    lines = [f"Experiment {summary.experiment.name}"]
    for dataset in dict.fromkeys(pair.dataset for pair in summary.pairs):
        pairs = [pair for pair in summary.pairs if pair.dataset == dataset]
        lines += ["", *_dataset(pairs, own_builds(summary))]
    if summary.fingerprint:
        covered = sum(pair.fingerprint is not None for pair in summary.pairs)
        lines += [
            "",
            f"Fingerprint of {covered} of {len(summary.pairs)} results of the experiment:",
        ]
        lines += [summary.fingerprint]
    lines += ["", *notes(summary)]
    return "\n".join(lines) + "\n"


def own_builds(summary: Summary) -> set[str]:
    """The indexes that IndexLab did not compile itself."""
    return {index.name for index in summary.experiment.index if index.build_command}


def _dataset(pairs: list[Pair], built_by_author: set[str]) -> list[str]:
    origin = pairs[0].origin
    query_sets = ", ".join(f"{q.name} version {q.version}" for q in origin.query_sets)
    lines = [
        f"Dataset:    {origin.dataset.name} version {origin.dataset.version}",
        f"Query sets: {query_sets}",
        f"IndexLab:   {origin.indexlab_version}",
    ]
    for pair in pairs:
        if pair.index.name not in built_by_author:
            lines += [f"Compiler:   {pair.origin.compiler}"]
            lines += [f"Flags:      {pair.origin.compiler_flags}"]
            break
    stated = {p.index.name: p.origin for p in pairs if p.index.name in built_by_author}
    for name, own in stated.items():
        lines += [f"{name} has its own build: {own.compiler}, flags {own.compiler_flags}"]
    lines += ["", "Query results"]
    passed = [pair for pair in pairs if pair.outcome == "passed"]
    rows = [["query set", "index", "version", "params", "outcome"]]
    rows[0] += ["median ns", "min ns", "max ns", "key_comparisons", "details"]
    # Grouped by query set, so the rows a reader compares are next to each other.
    for position in range(len(origin.query_sets)):
        for pair in passed:
            result = pair.results[position]
            times = [result.median_pass_ns, result.min_pass_ns, result.max_pass_ns]
            rows.append(
                [
                    result.query_set,
                    *_identity(pair),
                    pair.outcome,
                    *(f"{time / result.count:.1f}" for time in times),
                    *describe_counters(pair, result),
                ]
            )
    for pair in pairs:
        if pair.outcome != "passed":
            details = describe_failure(pair)
            rows.append(["-", *_identity(pair), pair.outcome, "-", "-", "-", "-", details])
    lines += _align(rows, numeric=range(5, 9))

    if passed:
        rows = [["index", "version", "params", "size bytes", "build ms", "peak memory MB"]]
        for pair in passed:
            size = f"{pair.size_in_bytes:,}"
            build = f"{pair.build_ns / 1e6:.3f}"
            rows.append([*_identity(pair), size, build, f"{pair.peak_rss_bytes / 1e6:.1f}"])
        lines += ["", "Cost of each index", *_align(rows, numeric=range(3, 6))]
    return lines


def _identity(pair: Pair) -> list[str]:
    return [pair.index.name, pair.index.version or "-", " ".join(_params(pair)) or "-"]


def _params(pair: Pair) -> list[str]:
    return [f"{name}={value}" for name, value in pair.index.params.items()]


def describe_counters(pair: Pair, result: PairQuerySetResult) -> list[str]:
    """The cells `key_comparisons` and `details`."""
    if pair.counters_withheld:
        differences = [
            f"{d.counter} {d.first} and {d.second}"
            for d in pair.counters_withheld
            if d.query_set == result.query_set
        ]
        if not differences:
            return ["withheld", "counters differ in another query set"]
        return ["withheld", "totals of the two counted runs differ: " + ", ".join(differences)]
    if result.counters is None:
        return ["-", "no counters"]
    counters = dict(result.counters)
    comparisons = counters.pop("key_comparisons", None)
    others = [f"{name}={_average(total, result.count)}" for name, total in counters.items()]
    shown = "-" if comparisons is None else _average(comparisons, result.count)
    return [shown, " ".join(others)]


def _average(total: int, count: int) -> str:
    whole, rest = divmod(total, count)
    return str(whole) if rest == 0 else f"{total / count:.3f}"


def describe_failure(pair: Pair) -> str:
    """One line on why a pair has no numbers."""
    if pair.failing_query:
        return _wrong_answer(pair.failing_query)
    return " ".join(pair.reason.split())


def _wrong_answer(failing: FailingQuery) -> str:
    query = f"key {failing.query[0]}"
    if len(failing.query) == 2:
        query = f"keys {failing.query[0]} to {failing.query[1]}"
    return (
        f"{failing.query_set} query {failing.query_index} ({query}): "
        f"expected {_answer(failing.expected)}, got {_answer(failing.actual)}"
    )


def _answer(words: list[int]) -> str:
    if all(word == _NOT_WRITTEN for word in words):
        return f"{_NOT_WRITTEN} (also the mark of an unwritten answer)"
    return f"position {words[0]}" if len(words) == 1 else f"positions {words[0]} to {words[1]}"


def _align(rows: list[list[str]], numeric: range) -> list[str]:
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
    lines = []
    for row in rows:
        cells = [
            cell.rjust(width) if column in numeric else cell.ljust(width)
            for column, (cell, width) in enumerate(zip(row, widths, strict=True))
        ]
        lines.append("  ".join(cells).rstrip())
    lines.insert(1, "  ".join("-" * width for width in widths))
    return lines
