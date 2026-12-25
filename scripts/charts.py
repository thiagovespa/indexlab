"""Turns the summary of a run into one HTML page of charts.

Usage: python scripts/charts.py runs/<run>/summary.json [OUT]

The page needs no network and no other file. OUT is `charts.html` next to the
summary by default.
"""

import sys
from html import escape
from pathlib import Path

from indexlab.models import Pair, PairQuerySetResult, Summary
from indexlab.table import describe_counters, describe_failure, notes, own_builds

STYLE = """
body { background: var(--background, light-dark(#fff, #191919)); margin: 0;
  color: var(--foreground, light-dark(#191919, #efefef));
  font: 14px/1.45 var(--font-sans, system-ui, sans-serif); }
.quiet { color: var(--muted-foreground, light-dark(#666, #9c9c9c)); }
h1 { font-size: 18px; margin: 0; } h2 { font-size: 15px; margin: 28px 0 0; }
h3 { font-size: 13px; margin: 0 0 6px; } p { margin: 4px 0; overflow-wrap: anywhere; }
.panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
  gap: 22px 36px; margin-top: 12px; }
.row { display: grid; grid-template-columns: minmax(90px, 32%) 1fr; gap: 10px;
  align-items: center; min-height: 32px; border-radius: 4px; }
.row:hover .bar, .row:focus-visible .bar { filter: brightness(1.12); }
.name { overflow-wrap: anywhere; line-height: 1.2; }
.plot { position: relative; height: 32px; margin-right: 64px;
  border-left: 1px solid var(--border, light-dark(#c2c2c2, #474747)); }
.bar { position: absolute; left: 0; top: 8px; height: 16px; border-radius: 0 4px 4px 0;
  background: var(--chart-1, light-dark(#257de0, #338ced)); }
.spread { position: absolute; top: 12px; height: 8px; box-sizing: border-box;
  border: solid currentColor; border-width: 0 1.5px; }
.spread::after { content: ""; position: absolute; inset: 3px 0 auto; height: 1.5px;
  background: currentColor; }
.value { position: absolute; top: 6px; padding-left: 8px; font-weight: 600; white-space: nowrap; }
.failed { margin-top: 14px; } .failed b::before { content: "\\2715\\00a0"; color:
  var(--destructive, light-dark(#dc3c3d, #dc3c3d)); }
.scroll { overflow-x: auto; margin-top: 10px; } table { border-collapse: collapse; }
th, td { text-align: right; padding: 5px 14px 5px 0; white-space: nowrap;
  font-variant-numeric: tabular-nums; border-bottom: 1px solid
  var(--border, light-dark(#e7e7e7, #303030)); }
th { font-weight: 500; } .text { text-align: left; }
summary { cursor: pointer; margin-top: 24px; }
#tip { position: fixed; pointer-events: none; padding: 6px 10px; white-space: pre-line;
  background: var(--popover, light-dark(#fff, #262626));
  color: var(--popover-foreground, light-dark(#191919, #efefef));
  border: 1px solid var(--border, light-dark(#c2c2c2, #474747)); border-radius: 6px; }
"""

SCRIPT = """
const tip = document.getElementById('tip');
const show = (row, x, y) => {
  tip.textContent = row.dataset.tip;
  tip.hidden = false;
  tip.style.left = Math.max(0, Math.min(x + 14, innerWidth - tip.offsetWidth - 4)) + 'px';
  tip.style.top = Math.max(0, Math.min(y + 14, innerHeight - tip.offsetHeight - 4)) + 'px';
};
for (const row of document.querySelectorAll('[data-tip]')) {
  row.onpointermove = (event) => show(row, event.clientX, event.clientY);
  row.onfocus = () => { const box = row.getBoundingClientRect(); show(row, box.left, box.bottom); };
  row.onpointerleave = row.onblur = () => { tip.hidden = true; };
}
"""


def page(summary: Summary) -> str:
    title = f"Experiment {summary.experiment.name}"
    body = [f"<h1>{escape(title)}</h1>"]
    for dataset in dict.fromkeys(pair.dataset for pair in summary.pairs):
        body += _dataset(
            [pair for pair in summary.pairs if pair.dataset == dataset], own_builds(summary)
        )
    body += ["<h2>Notes</h2>", *(f'<p class="quiet">{escape(note)}</p>' for note in notes(summary))]
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width">'
        '<meta name="color-scheme" content="light dark">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head>\n<body>\n"
        + "\n".join(body)
        + f'\n<div id="tip" role="status" hidden></div>\n<script>{SCRIPT}</script>\n</body></html>\n'
    )


def _dataset(pairs: list[Pair], built_by_author: set[str]) -> list[str]:
    origin = pairs[0].origin
    passed = [pair for pair in pairs if pair.outcome == "passed"]
    about = f"{origin.dataset.name} version {origin.dataset.version}"
    compilers = {
        f"{p.index.name}: {p.origin.compiler}"
        if p.index.name in built_by_author
        else p.origin.compiler
        for p in pairs
    }
    about = " · ".join([about, *sorted(compilers)])
    lines = [f'<p class="quiet">{escape(about)}</p>']
    # One scale for every query set, so the panels of a measure can be compared.
    results = [result for pair in passed for result in pair.results]
    slowest = max((r.max_pass_ns / r.count for r in results), default=0)
    most = max((c for r in results if (c := _comparisons(r)) is not None), default=0)

    lines += ["<h2>Time per query</h2>"]
    note = "Median in nanoseconds. The thin line runs from the fastest to the slowest pass."
    lines += [f'<p class="quiet">{note} Shorter is better.</p>']
    lines += _panels(passed, lambda pair, result: _time_row(pair, result, slowest))
    lines += ["<h2>Key comparisons per query</h2>"]
    lines += ['<p class="quiet">The same on every machine. Shorter is better.</p>']
    lines += _panels(passed, lambda pair, result: _comparison_row(pair, result, most))
    for pair in pairs:
        if pair.outcome != "passed":
            details = describe_failure(pair)
            text = f"<b>{escape(_name(pair))}: {pair.outcome}</b><br>{escape(details)}"
            lines.append(f'<p class="failed">{text}<br><span class="quiet">No numbers.</span></p>')
    if passed:
        lines += ["<h2>Cost of each index</h2>", _costs(passed)]
        lines += ["<details><summary>All query results as a table</summary>"]
        lines += [_results(passed), "</details>"]
    return lines


def _panels(pairs: list[Pair], row) -> list[str]:
    lines = ['<div class="panels">']
    for position, result in enumerate(pairs[0].results if pairs else []):
        lines.append(f"<section><h3>{escape(result.query_set)} ({result.count:,} queries)</h3>")
        lines += [row(pair, pair.results[position]) for pair in pairs]
        lines.append("</section>")
    return [*lines, "</div>"]


def _time_row(pair: Pair, result: PairQuerySetResult, largest: float) -> str:
    median, low, high = (
        ns / result.count for ns in (result.median_pass_ns, result.min_pass_ns, result.max_pass_ns)
    )
    tip = f"{median:.1f} ns median\n{low:.1f} ns fastest pass\n{high:.1f} ns slowest pass"
    return _row(pair, tip, f"{median:.1f}", median, largest, (low, high))


def _comparison_row(pair: Pair, result: PairQuerySetResult, largest: float) -> str:
    comparisons = _comparisons(result)
    if comparisons is None:
        shown, details = describe_counters(pair, result)
        return _row(pair, details or "no counters", shown, 0, 1)
    return _row(pair, f"{comparisons:,.3f} comparisons", f"{comparisons:.1f}", comparisons, largest)


def _row(pair, tip: str, label: str, value: float, largest: float, spread=None) -> str:
    def percent(part: float) -> str:
        return f"{100 * part / largest if largest else 0:.2f}%"

    name = escape(_name(pair))
    marks = f'<span class="bar" style="width:{percent(value)}"></span>'
    if spread:
        low, high = spread
        marks += f'<span class="spread" style="left:{percent(low)};width:{percent(high - low)}">'
        marks += "</span>"
    end = percent(spread[1] if spread else value)
    marks += f'<span class="value" style="left:{end}">{escape(label)}</span>'
    return (
        f'<div class="row" tabindex="0" data-tip="{name}\n{escape(tip)}">'
        f'<span class="name">{name}</span><span class="plot">{marks}</span></div>'
    )


def _costs(pairs: list[Pair]) -> str:
    rows = [
        [
            _name(p),
            f"{p.size_in_bytes:,}",
            f"{p.build_ns / 1e6:.3f}",
            f"{p.peak_rss_bytes / 1e6:.1f}",
        ]
        for p in pairs
    ]
    return _table(["index", "size bytes", "build ms", "peak memory MB"], rows, text=(0,))


def _results(pairs: list[Pair]) -> str:
    rows = []
    for position in range(len(pairs[0].results)):
        for pair in pairs:
            r = pair.results[position]
            times = [r.median_pass_ns, r.min_pass_ns, r.max_pass_ns]
            row = [r.query_set, _name(pair), *(f"{ns / r.count:.1f}" for ns in times)]
            rows.append([*row, *describe_counters(pair, r)])
    head = ["query set", "index", "median ns", "min ns", "max ns", "key_comparisons", "details"]
    return _table(head, rows, text=(0, 1, 6))


def _table(head: list[str], rows: list[list[str]], text: tuple[int, ...]) -> str:
    def line(tag: str, cells: list[str]) -> str:
        return "".join(
            f"<{tag}{' class=text' if column in text else ''}>{escape(cell)}</{tag}>"
            for column, cell in enumerate(cells)
        )

    body = "\n".join(f"<tr>{line('td', row)}</tr>" for row in rows)
    return f'<div class="scroll"><table><tr>{line("th", head)}</tr>\n{body}</table></div>'


def _name(pair: Pair) -> str:
    return " ".join([pair.index.name, *(f"{k}={v}" for k, v in pair.index.params.items())])


def _comparisons(result: PairQuerySetResult) -> float | None:
    total = (result.counters or {}).get("key_comparisons")
    return None if total is None else total / result.count


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    source = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) == 3 else source.with_name("charts.html")
    out.write_text(page(Summary.model_validate_json(source.read_bytes())), "utf-8")
    print(out)


if __name__ == "__main__":
    main()
