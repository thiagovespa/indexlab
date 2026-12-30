---
type: initiative
title: "IndexLab"
sources: [_bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/brief-indexlab-2026-09-25.md, _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md]
companions: [_bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/addendum.md, _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md]
okrs: [OKR-1, OKR-2, OKR-3, OKR-4]
risk: high
---

# IndexLab

## Description

IndexLab is an open-source Python package and CLI with a C++ core. An index builder implements one plugin interface, runs their index against the standard setup for its family, and gets back a reproducible report and a comparison table against canonical baselines. Release 0.1 covers one-dimensional indexes. The metric family comes next and includes the M-tree and the Slim-tree.

## Outcome

Index builders can defend a new index's competitiveness with a reproducible comparison against the baselines their field expects.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Children |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | **Outside reproduction:** people outside the project who reproduce a report from the documentation alone | 0 | 1 | 3 | A conference artifact evaluation confirms it | Each person logs the run and every question they had to ask. Read before release. | E01, E02, E03 |
| OKR-2 | **Choices that hold up in review:** a published comparison repeated on IndexLab, then papers that use it | None | IndexLab repeats the index comparison of one published paper on one-dimensional indexes, and every difference from the paper is explained | In a paper by the author that uses IndexLab, no reviewer objection to datasets, baselines or cost measure is left unanswered | A paper from another group uses IndexLab | The repeated comparison, then the reviews. Passable is read before release, the rest when reviews arrive. | E01, E02, E03 |
| OKR-3 | **Time to a first report:** from installation to a report, for a native index that already works | Unknown | 1 day | 2 hours | 30 minutes | Timed with the people from OKR-1. Read before release. | E01, E03 |
| OKR-4 | **Faithful PGM-index:** lookup time of the instrumented version, counters off, against the original | Unknown | Within 10x | Within 2x | Within 1.2x | Same machine, same SOSD datasets. Read when E02 ends. | E02 |

Counter-metric for OKR-2: reviewer objections to IndexLab itself, as an unknown tool.

## Capabilities

| ID | Capability | Owning Children | OKRs Moved |
| --- | --- | --- | --- |
| CAP-1 | **Plug in an index** | E01 | OKR-3 |
| CAP-2 | **Standard setups:** datasets, query sets and seeded generators | E01, E03 | OKR-1, OKR-2 |
| CAP-3 | **Trusted measurement:** oracle, counters and clean timing | E01 | OKR-2 |
| CAP-4 | **Baselines** | E01, E02 | OKR-2, OKR-4 |
| CAP-5 | **Reproducible report** | E01, E03 | OKR-1, OKR-2, OKR-3 |

## Invariants

- **INV-1 — No numbers for wrong answers:** IF an index returns an answer that differs from the ground truth, THEN the report shall withhold every performance number of that index on that dataset.
- **INV-2 — Clean timing:** The harness shall measure wall-clock time only with counters and trace off.
- **INV-3 — Repeatable counters:** IF two runs of the same experiment give different counters, THEN the report shall withhold the counters and name the difference.
- **INV-4 — Known origin:** The report shall state the version of every dataset, index and baseline behind each number.
- **INV-5 — Failures stay visible:** IF an index returns a wrong answer, THEN the report shall mark that index as failed on that dataset, with one failing query as an example. The rest of the report stands.

## Done when

- A new one-dimensional index, added through the plugin interface, produces a report that compares it with the baselines on the canonical datasets (SOSD).
- The counters are identical when the same experiment runs on different machines (RMI is exempt, because 0.1 compares it on wall-clock time only).
- The correctness oracle confirms every answer.
- Someone outside the project can reproduce the report using only the documentation.
- Release 0.1 ships when E03 is done and OKR-1 to OKR-4 each meet their Passable band.

## Boundaries

- Non-goal, release 0.2: indexes written in Python, and the Explorer.
- Non-goal, later: the metric, multidimensional and approximate vector families, comparison across families, and a public gallery of reports.
- Non-goal, later: inserts, deletes and updates; SOSD datasets above 200 million keys; multi-metric indexing, database adapters and persistence.
- Non-goal, later: side-by-side comparison, a browser playground and exports in the Explorer.
- Non-goal, ever: a public ranking by wall-clock time, or a database.
- Platform limit: Linux x86-64 on a 16 GB machine.
- Touch point: SOSD data on Harvard Dataverse — key files (SOSD's own script takes the 800-million-key files from Dropbox); owner: E01 for the first dataset, E03 for the rest.
- Touch point: PGM-index and RMI repositories — original source, pinned by commit; owner: E02.
- Touch point: the researcher's index — code behind the plugin interface; owner: E01.

## References

- prd — _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, release 0.1
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, release 0.1
- brief — _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/brief-indexlab-2026-09-25.md
- companion — _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/addendum.md, dataset and baseline survey

## Notes

- Decision: 2026-12-24, the three epics, their names and order are adopted from the PRD's epic map.
- Decision: 2026-12-24, E01 ships the `wiki` dataset. Its duplicate keys settle decisions in E01 and E02, and it needs no reduced file hosted by IndexLab.
- Decision: 2026-12-24, OKR-4 is read on `wiki` to close E02, and on all four SOSD datasets before the release.
- Decision: 2026-12-24, E01 owns range queries and CI, with a small dataset of its own. E03 owns the repeated published comparison, the reference container and the hosting of the reduced `books` and `osm` files.
- Decision: 2026-12-24, IndexLab is described as a Python package and CLI, because 0.1 has no in-process Python bindings.
- Decision (2026-12-30): OQ-1 is answered. An instrumented PGM-index is little work, because it inherits from the original. Details in epic-learned-baselines.
- Open question: OQ-4, does the Dataverse page confirm the CC0 terms that DataCite lists for SOSD? Owner: the author, before E01 ships a dataset.
- Open question: OQ-5, which published comparison does OKR-2 repeat? Owner: the author, before E03 starts.
- Open question: OQ-6, is a smaller dataset also offered for a quick reproduction? Owner: E03, when it starts.
- Open question: Does the pinned RMI commit build with Rust 1.99.1, and does its training stay under 8 GB? Owner: E02, as its first task.
