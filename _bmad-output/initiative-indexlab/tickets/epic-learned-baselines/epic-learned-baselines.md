---
type: epic
title: "Learned baselines"
parent: "initiative-indexlab"
covers: [CAP-4]
okrs: [OKR-1, OKR-2, OKR-4]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
sources: [_bmad-output/initiative-indexlab/initiative-indexlab.md, _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md]
companions: [_bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md]
after: [epic-first-trusted-comparison]
refined: false
risk: high
---

# Learned baselines

## Description

PGM-index (original and instrumented) and RMI (original, wall-clock time only) join the comparison. This epic completes CAP-4. It builds on the plugin interface, the runner and the `wiki` dataset from E01.

## Outcome

An index author compares their index with the learned baselines that reviewers expect, and the instrumented PGM-index is shown to be faithful to the original.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | **Outside reproduction:** people outside the project who reproduce a report from the documentation alone | 0 | 1 | 3 | A conference artifact evaluation confirms it | Each person logs the run and every question they had to ask. Read before release. | Not sliced yet |
| OKR-2 | **Choices that hold up in review:** a published comparison repeated on IndexLab, then papers that use it | None | IndexLab repeats the index comparison of one published paper on one-dimensional indexes, and every difference from the paper is explained | In a paper by the author that uses IndexLab, no reviewer objection to datasets, baselines or cost measure is left unanswered | A paper from another group uses IndexLab | The repeated comparison, then the reviews. Passable is read before release, the rest when reviews arrive. | Not sliced yet |
| OKR-4 | **Faithful PGM-index:** lookup time of the instrumented version, counters off, against the original | Unknown | Within 10x | Within 2x | Within 1.2x | Same machine, same SOSD datasets. Read when E02 ends. | Not sliced yet |

## Invariants

- **INV-1 — No numbers for wrong answers:** IF an index returns an answer that differs from the ground truth, THEN the report shall withhold every performance number of that index on that dataset.
- **INV-2 — Clean timing:** The harness shall measure wall-clock time only with counters and trace off.
- **INV-3 — Repeatable counters:** IF two runs of the same experiment give different counters, THEN the report shall withhold the counters and name the difference.
- **INV-4 — Known origin:** The report shall state the version of every dataset, index and baseline behind each number.
- **INV-5 — Failures stay visible:** IF an index returns a wrong answer, THEN the report shall mark that index as failed on that dataset, with one failing query as an example. The rest of the report stands.

## Done when

- The instrumented PGM-index gives the same answers as the original.
- On `wiki`, the lookup time of the instrumented PGM-index, counters off, is within 10x of the original (OKR-4 Passable).
- PGM-index and RMI appear in the comparison table, and RMI carries wall-clock time only.
- The oracle confirms every answer of the three implementations on `wiki` (INV-1).

## Boundaries

- Non-goal: counters for RMI.
- Non-goal: OKR-4 on `books`, `fb` and `osm`; owner: epic-reproducible-report, before the release.
- Touch point: PGM-index and RMI repositories — original source, pinned by commit; owner: this epic.
- Touch point: plugin interface, runner and `indexlab build` — extended by these baselines; owner: epic-first-trusted-comparison.

## References

- parent — _bmad-output/initiative-indexlab/initiative-indexlab.md, section Capabilities
- prd — _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, section Epic map, E02
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, section Capability map

## Notes

- Decision (2026-12-30, the author): OQ-1 is answered. An instrumented PGM-index is little work: about 20 lines for the search and about 100 for the adapters. Trial: `trials/pgm/README.md`.
- Decision (2026-12-30, the author): the instrumented PGM-index inherits from the original and reuses its builder and segments. Only the search is written again, with counters. This counts as the instrumented version of IndexLab that the brief describes.
- Decision (2026-12-30, the author): in the comparison, the original PGM-index searches its predicted window with `std::lower_bound`, as its documentation shows. The instrumented version uses the search of the SDK (AD-8), so OKR-4 includes the difference between the two routines.
- Finding (trial): the window of the original can miss the answer. With 200 million evenly spaced keys and epsilon 16, 29% of the windows missed. The original also refuses the largest 64-bit key, which `small_65536` holds.
- Open question: Does the pinned RMI commit build with Rust 1.99.1, and does its training stay under 8 GB? Owner: this epic, as its first task.
- Open question: Which PGM-index error bounds and RMI models are compared? Owner: this epic; the paper chosen in OQ-5 informs it.
- Open question: What do the adapters do when the predicted window misses the answer? Owner: this epic, at the first oracle run on `wiki`.
