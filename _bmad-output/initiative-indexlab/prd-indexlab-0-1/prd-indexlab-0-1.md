---
title: "IndexLab 0.1 PRD"
template: prd
version: 1.5.1
status: final
created: 2026-12-24
updated: 2026-12-30
sources:
  - _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/brief-indexlab-2026-09-25.md
  - _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/addendum.md
  - indexlab-bmad-context/docs/
---

# IndexLab 0.1 PRD

## Table of Contents

- [Problem and users](#problem-and-users): who 0.1 is for and what it costs them today
- [OKRs](#okrs): what reviewers must accept, in three bands
- [Scope and non-goals](#scope-and-non-goals): in 0.1, later, never
- [Invariants](#invariants): what no report may ever do
- [Shared nouns and seams](#shared-nouns-and-seams): common vocabulary and outside systems
- [Journeys](#journeys): the paper, from index to review
- [Capabilities Matrix](#capabilities-matrix): capabilities, epics and OKRs
- [Epic map](#epic-map): three epics, in build order
- [Deferred decisions and risks](#deferred-decisions-and-risks): open questions with owners

## Problem and users

This PRD is for the people who design and build IndexLab 0.1. It builds on the [product brief](../brief-indexlab-2026-09-25/brief-indexlab-2026-09-25.md) and its [survey of datasets and baselines](../brief-indexlab-2026-09-25/addendum.md).

A researcher who builds a new index has to defend how they tested it: why these datasets, why these baselines, why this cost measure. Each one assembles that answer by hand, from scattered datasets, 1-D benchmark suites that have not changed since 2022, and timings that depend on the machine.

IndexLab 0.1 gives researchers working on learned and classical one-dimensional indexes a standard way to do it: one plugin interface, one experiment, one reproducible comparison. Early contributors are the second group of users.

One person builds 0.1, with no fixed release date.

Not users of 0.1: researchers working on updatable indexes, industrial vector search teams, and application engineers choosing an index.

## OKRs

Paper reviewers judge 0.1.

**Objective: a reviewer accepts a comparison made with IndexLab.**

| ID | Measure | Today | Passable | Good | Excellent | How it is measured | Epics |
|---|---|---|---|---|---|---|---|
| OKR-1 | **Outside reproduction:** people outside the project who reproduce a report from the documentation alone | 0 | 1 | 3 | A conference artifact evaluation confirms it | Each person logs the run and every question they had to ask. Read before release. | E01, E02, E03 |
| OKR-2 | **Choices that hold up in review:** a published comparison repeated on IndexLab, then papers that use it | None | IndexLab repeats the index comparison of one published paper on one-dimensional indexes, and every difference from the paper is explained | In a paper by the author that uses IndexLab, no reviewer objection to datasets, baselines or cost measure is left unanswered | A paper from another group uses IndexLab | The repeated comparison, then the reviews. Passable is read before release, the rest when reviews arrive. | E01, E02, E03 |
| OKR-3 | **Time to a first report:** from installation to a report, for a native index that already works | Unknown | 1 day | 2 hours | 30 minutes | Timed with the people from OKR-1. Read before release. | E01, E03 |
| OKR-4 | **Faithful PGM-index:** lookup time of the instrumented version, counters off, against the original | Unknown | Within 10x | Within 2x | Within 1.2x | Same machine, same SOSD datasets. Read when E02 ends. | E02 |

Counter-metric for OKR-2: reviewer objections to IndexLab itself, as an unknown tool.

## Scope and non-goals

**In 0.1**

- The plugin interface for indexes written in a native language, with counters and a correctness oracle behind it. Its design leaves room for traces, Python indexes and metric indexes.
- Static, read-only workloads: point lookups and range queries.
- Four SOSD datasets (`books`, `fb`, `osm` and `wiki`), each at 200 million 64-bit keys, plus synthetic generators published with their seeds.
- Baselines: binary search, B+tree, PGM-index (instrumented and original) and RMI (original, wall-clock time only).
- The reproducible report and comparison table.

**Later**

- Release 0.2: indexes written in Python, and a minimal Explorer that replays one trace at a time on small datasets. The paper journey does not depend on either.
- The metric family, including the M-tree and the Slim-tree. It is the next family.
- The multidimensional family, then the approximate vector family, and comparison across families.
- A public gallery of reproducible reports, with counters per dataset and no overall position. It starts when other people have reports to show.
- The larger SOSD datasets, up to 800 million keys. They do not fit the 16 GB machine that 0.1 is designed for.
- Inserts, deletes and updates.
- Side-by-side comparison, a browser playground and exports in the Explorer.
- Multi-metric indexing, database adapters and persistence.

**Never**

- A public ranking by wall-clock time.
- A database.

## Invariants

- **INV-1 — No numbers for wrong answers:** IF an index returns an answer that differs from the ground truth, THEN the report shall withhold every performance number of that index on that dataset.
- **INV-2 — Clean timing:** The harness shall measure wall-clock time only with counters and trace off.
- **INV-3 — Repeatable counters:** IF two runs of the same experiment give different counters, THEN the report shall withhold the counters and name the difference.
- **INV-4 — Known origin:** The report shall state the version of every dataset, index and baseline behind each number.
- **INV-5 — Failures stay visible:** IF an index returns a wrong answer, THEN the report shall mark that index as failed on that dataset, with one failing query as an example. The rest of the report stands.

## Shared nouns and seams

| Noun | What it is | Main states |
|---|---|---|
| Index | A structure under test, reached through the plugin interface | Built, passed, failed |
| Baseline | An index that IndexLab ships or wraps for comparison | Same as Index |
| Dataset | A versioned, checksummed set of keys | Available, verified |
| Query set | Fixed lookups and ranges for one dataset, with their ground truth | Fixed |
| Experiment | The chosen indexes, datasets, query sets and seeds | Defined, run |
| Counter | A count of work that does not depend on hardware, such as comparisons or node accesses | Repeatable, withheld |
| Report | The comparison an experiment produces, with the origin of every number | Complete, or with failed indexes marked |

```mermaid
erDiagram
  EXPERIMENT }o--|{ INDEX : compares
  EXPERIMENT }o--|{ DATASET : uses
  DATASET ||--|{ QUERY_SET : has
  EXPERIMENT ||--|{ REPORT : produces
  REPORT ||--|{ COUNTER : contains
```

Seams with systems outside IndexLab:

| Seam | What crosses | Who owns the other side |
|---|---|---|
| SOSD data on Harvard Dataverse | Key files | The SOSD authors |
| PGM-index and RMI repositories | Original source code | Their authors |
| The researcher's index | Code behind the plugin interface | The researcher |

## Journeys

**UJ-1 — The paper.** A researcher has a new one-dimensional index that already works, written in a native language.

| Step | What the researcher does | Epic |
|---|---|---|
| 1 | Installs IndexLab and implements the plugin interface for their index | E01 |
| 2 | Runs the index against binary search and a B+tree, and fixes any wrong answer the oracle finds | E01 |
| 3 | Adds the learned baselines, PGM-index and RMI | E02 |
| 4 | Runs the full experiment on the four SOSD datasets and gets the report | E03 |
| 5 | Attaches the report to the paper, and a reviewer reproduces it | E03 |

## Capabilities Matrix

| ID | Capability | Owning Epics | OKRs Moved |
|---|---|---|---|
| CAP-1 | **Plug in an index** | E01 | OKR-3 |
| CAP-2 | **Standard setups:** datasets, query sets and seeded generators | E01, E03 | OKR-1, OKR-2 |
| CAP-3 | **Trusted measurement:** oracle, counters and clean timing | E01 | OKR-2 |
| CAP-4 | **Baselines** | E01, E02 | OKR-2, OKR-4 |
| CAP-5 | **Reproducible report** | E01, E03 | OKR-1, OKR-2, OKR-3 |

## Epic map

The split and the order are confirmed. E01 comes first, because every other epic builds on the plugin interface it defines.

### E01: First trusted comparison

Owns CAP-1 and CAP-3, and starts CAP-2, CAP-4 and CAP-5. A native index runs against binary search and a B+tree on one SOSD dataset, and the author gets a plain table with counters and time. Done when a deliberately broken index is caught and marked as failed. Moves OKR-1, OKR-2 and OKR-3. Needs nothing from another epic.

### E02: Learned baselines

Completes CAP-4. PGM-index (original and instrumented) and RMI join the comparison. Done when the instrumented PGM-index gives the same answers as the original and meets the Passable band of OKR-4. Moves OKR-1, OKR-2 and OKR-4. Needs the plugin interface from E01.

### E03: A report a reviewer can reproduce

Completes CAP-2 and CAP-5: the four SOSD datasets, the seeded generators and a report that records versions, seeds and environment. Done when one person outside the project reproduces a report from the documentation alone. Moves OKR-1, OKR-2 and OKR-3. Needs E01 and E02.

IndexLab 0.1 ships when E03 is done and every OKR meets its Passable band.

### After 0.1

These two go to release 0.2. They get their own requirements and OKRs then.

- **Indexes written in Python.** Done when the same algorithm, written in Python and in a native language, gives identical counters. Still to decide: how the report treats wall-clock time for Python indexes, and which reduced datasets they run on, because the full SOSD sets are probably too slow.
- **Explorer.** Done when a search in an instrumented baseline can be followed from start to result.

## Deferred decisions and risks

| ID | Question | Settled by | Needed by |
|---|---|---|---|
| OQ-4 | **SOSD licensing:** under which terms are the datasets published? DataCite lists them as CC0, and the Dataverse page still has to confirm it. IndexLab reuses none of SOSD's code, which is GPL-3.0. | The author | Before E01 ships a dataset |
| OQ-5 | **The paper to repeat:** which published comparison of one-dimensional indexes does OKR-2 use? It has to be read-only and share datasets and baselines with 0.1. | The author | Before E03 starts |
| OQ-6 | **Smaller set for reviewers:** 0.1 is designed for a machine with 16 GB of memory. Is a smaller set also offered for a quick reproduction? | E03 | When E03 starts |

The [0.1 architecture](../arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md) settled two questions:

- **Identical counters across machines (OQ-2):** 0.1 promises them on Linux x86-64. Each report carries a fingerprint that another machine can check.
- **Core language (OQ-3):** C++20. An index can use any native language that exports the C interface.

A [short trial](../../../trials/pgm/README.md) settled a third on 2026-12-30:

- **Cost of an instrumented PGM-index (OQ-1):** little work. The instrumented version inherits from the original and writes only the search again, with counters, in about 20 lines.

| Risk | What is being done |
|---|---|
| One person builds everything, with no date, and 0.1 never ships. | 0.1 stops at three epics, and each one ends in something the author can use. |
| Reviewers do not trust an unknown tool. | Original PGM-index and RMI code, OKR-4, INV-4, and a counter-metric on these objections. |
| The interface defined in E01 does not fit traces, Python or the metric family, and has to be redone. | The [architecture](../arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md#design-paradigm-and-boundaries) checked it on paper against a trace, a Python index and an M-tree. E01 confirms it in code. |
| Without the Explorer, 0.1 convinces reviewers but attracts few newcomers. | Accepted. The Explorer goes to 0.2. |
