---
title: "IndexLab 0.1 Architecture Spine"
template: arch-spine
version: 1.0.0
status: final
created: 2026-12-24
updated: 2026-12-24
sources:
  - _bmad-output/initiative-indexlab/initiative-indexlab.md
  - _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md
  - _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/brief-indexlab-2026-09-25.md
  - _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/addendum.md
  - indexlab-bmad-context/docs/
---


# IndexLab 0.1 Architecture Spine

## Table of Contents

- [Context and inherited invariants](#context-and-inherited-invariants): what the PRD already fixes
- [Design paradigm and boundaries](#design-paradigm-and-boundaries): parts, dependencies, interface check
- [Invariants and decisions](#invariants-and-decisions): AD-1 to AD-14
- [Consistency conventions](#consistency-conventions): names, formats, origin
- [Stack](#stack): pinned versions
- [Structural seed and operations](#structural-seed-and-operations): environments, folders, entities
- [Contract index](#contract-index): contracts shared by epics
- [Capability map](#capability-map): capabilities to code and decisions
- [Explicitly deferred decisions](#explicitly-deferred-decisions): what waits, and for whom
- [Open questions](#open-questions): what still needs an answer

## Context and inherited invariants

This spine covers the three epics of release 0.1. It serves the [IndexLab initiative](../initiative-indexlab.md) and the [0.1 PRD](../prd-indexlab-0-1/prd-indexlab-0-1.md). The repository holds no code yet, so there are no conventions to ratify and no parent architecture to inherit from.

**OKR bounds that decisions must clear**

| OKR | Passable | Good |
|---|---|---|
| Outside reproduction (OKR-1) | 1 person | 3 people |
| Choices that hold up in review (OKR-2) | One published comparison repeated, differences explained | No reviewer objection left unanswered |
| Time to a first report (OKR-3) | 1 day | 2 hours |
| Faithful PGM-index (OKR-4) | Within 10x of the original | Within 2x |

**Inherited invariants**, defined in the [PRD](../prd-indexlab-0-1/prd-indexlab-0-1.md#invariants): no numbers for wrong answers (INV-1), clean timing (INV-2), repeatable counters (INV-3), known origin (INV-4), failures stay visible (INV-5).

**Shared nouns** come from the [PRD](../prd-indexlab-0-1/prd-indexlab-0-1.md#shared-nouns-and-seams): Index, Baseline, Dataset, Query set, Experiment, Counter, Report.

**Facts from the baseline repositories**, read on 2026-12-24:

- PGM-index is a header-only C++ library. With OpenMP on, its builder splits the keys by core count (up to 20 chunks), so the segments can differ between machines.
- RMI is a compiler written in Rust. It reads one dataset and generates C/C++ source for that dataset.

## Design paradigm and boundaries

IndexLab is a **pipeline of files around an isolated measurement process**. Python prepares and presents. C++ measures. They meet only at files on disk.

```mermaid
flowchart LR
  CLI[Python package and CLI] --> DS[Dataset store]
  CLI --> BLD[Native build]
  DS -->|RMI training| BLD
  BLD --> PLG[Index plugins, .so]
  CLI -->|one process per run| RUN[C++ runner]
  DS -->|mapped read-only| RUN
  PLG -->|C ABI| RUN
  RUN --> RES[Result files, JSON]
  RES --> REP[Report]
```

| Part | Owns | Must not |
|---|---|---|
| Python package | Experiment definition, dataset download, builds, process control, report | Measure time or compute a counter |
| C++ runner | Loading, timing, oracle check, result files | Know any index by name, or download anything |
| Plugin SDK (C++ headers) | ABI, counters, final search in a window | Depend on the runner |
| Index plugins | Their structure and lookup code | Start threads, time themselves, or read any file except the parameters their own build produced |

A plugin depends on the SDK only. The runner depends on the ABI only.

**The interface checked on paper**, as the PRD's risk table asks before E01 fixes it:

| Future case | What it needs | How the interface takes it |
|---|---|---|
| Trace (0.2) | Ordered events per query | A third build variant next to timed and counted (AD-7), which calls an event callback the runner supplies |
| Python index (0.2) | The same path without native code from the author | An adapter library exports the ABI and calls Python once per batch |
| M-tree (metric family) | Opaque objects, a distance function, answers that are sets of object IDs | A second function table for its family (AD-11). The runner supplies the distance function, so it counts the calls itself. |

## Invariants and decisions

### AD-1 — C++20 core

- **Binds:** all
- **Prevents:** Epics that write native code in different languages and put a foreign-function boundary inside a baseline.
- **Rule:** The core, the in-house baselines and the plugin SDK are written in C++20. Rust is used only to run the original RMI compiler.
- **Why:** PGM-index is header-only C++ and RMI generates C/C++, so both originals compile without a translation layer that a reviewer could question.

### AD-2 — Batch C ABI for plugins

- **Binds:** all
- **Prevents:** Baselines and researcher indexes that reach the runner by different routes, and a dispatch cost inside every timed lookup.
- **Rule:** Every index, baselines included, is a shared library that exports one small, versioned C ABI. The runner passes a batch of queries per call, and the plugin runs the loop over the batch. A C++ header in the SDK generates the ABI from an index class. The runner rejects a plugin whose ABI version it does not support.
- **Why:** The indirect call is paid once per batch. An index written in another native language can join by exporting the same ABI.

### AD-3 — Counters promised on Linux x86-64

- **Binds:** all
- **Prevents:** Counters that pass the two-run check (INV-3) on one machine and differ on another.
- **Rule:** IndexLab 0.1 supports Linux x86-64 only, and promises equal counters between machines on that platform. Every baseline builds its structure on one thread, RMI training included, and the original PGM-index is compiled without OpenMP. All C and C++ code is compiled with `-ffp-contract=off` and without `-ffast-math`.
- **Why:** The PGM-index builder depends on core count and on `long double`, whose format changes between architectures.

### AD-4 — Answers are positions

- **Binds:** all
- **Prevents:** Indexes that disagree on duplicate keys, and learned indexes that stop at an approximate position while the B+tree does the full search.
- **Rule:** A point lookup returns the position of the first key greater than or equal to the query in the sorted key array, or the array length when there is none. A range query for keys from `a` to `b`, both included, returns the first matching position and the position after the last match. The final search inside a predicted window is part of the lookup, so the runner times it and the plugin counts it.
- **Why:** The `wiki` dataset has duplicate keys, so "found" is not enough for the oracle.

### AD-5 — Measurement in its own process

- **Binds:** all
- **Prevents:** A crashing plugin that destroys the whole report, and a Python runtime inside a timed process.
- **Rule:** The runner measures one index configuration on one dataset per process, and writes one result file. WHEN a runner ends without a result file, the Python package writes one with the outcome. The Python package combines the files of all processes for one index configuration and dataset into one outcome, and builds the report from result files only. Release 0.1 has no in-process Python bindings.
- **Why:** It keeps the rest of the report standing when one index fails (INV-5).

### AD-6 — Everything measured is built from pinned source

- **Binds:** all
- **Prevents:** A baseline compiled with other flags than the researcher's index.
- **Rule:** `indexlab build` compiles every baseline and every C or C++ index on the user's machine, with one compiler and one set of flags: `-O3 -march=x86-64-v3 -ffp-contract=off`. An index in another language brings its own build command, and the report prints its compiler and flags. RMI is trained and compiled per dataset and model configuration, after the dataset is verified. A failed build step ends in an outcome from AD-9. Third-party source is pinned by commit. A container image with a pinned toolchain gives reviewers the same build.
- **Why:** It answers the reviewer's question about unequal builds. The fixed `x86-64-v3` target, instead of `native`, keeps reports from different machines comparable. The cost is that the user needs a C++ compiler, and Rust for RMI.

### AD-7 — Timed and counted variants

- **Binds:** all
- **Prevents:** Counter code inside a timed lookup (INV-2).
- **Rule:** The SDK compiles each instrumented index twice from the same source: a timed variant with no counter code, and a counted variant. An index without counters exports only the timed variant. The Python package starts a separate process for each variant. The runner never takes a time from a counted run. The oracle checks both variants, outside the timed interval. IF either variant gives a wrong answer, THEN the report withholds all numbers of that index configuration on that dataset (INV-1). One wrong answer in any query set is enough.

### AD-8 — Counter meaning

- **Binds:** all
- **Prevents:** Two baselines that count different things under one name.
- **Rule:** `key_comparisons` counts each comparison between a query key and a stored key. A stored key is any key held in the dataset array or in the index, including separators and segment keys. Every counted index reports `key_comparisons`. `node_accesses` counts each visit to a node. An index that reports it states what a node is and its size in bytes, and the report prints that statement. Any other counter carries the index name as a prefix. Counters are unsigned 64-bit totals per query set. Counted code uses the search routines of the SDK, never `std::lower_bound` or similar.
- **Why:** The number of comparisons in a standard-library search is up to the library version.

### AD-9 — One set of outcomes

- **Binds:** all
- **Prevents:** A crash, a wrong answer and a lack of memory that look the same in the report.
- **Rule:** Each pair of index configuration and dataset ends in one outcome: `passed`, `wrong_answer` (with one failing query), `crashed`, `timed_out`, `build_failed` or `not_run` (with a reason, such as too little memory or a key the index cannot hold). Only `passed` carries performance numbers. The report shows every pair, whatever its outcome.

### AD-10 — Fingerprint for other machines

- **Binds:** E01, E03
- **Prevents:** A promise of equal counters that nobody can check.
- **Rule:** The Python package runs the counted variant in two separate processes. IF the two runs differ, THEN the report withholds the counters and names the difference (INV-3). The report also carries one fingerprint per pair of index configuration and dataset, and one over all of them. A fingerprint is a SHA-256 over the experiment, the dataset checksum, the source versions, the answers and the counters, with times and environment left out. `indexlab verify` runs the experiment again and compares the pairs that both runs completed. IF a pair differs, THEN it names that pair. It lists the other pairs as not compared.
- **Why:** Two runs on one machine cannot show a difference between machines.

### AD-11 — ABI with one table per family

- **Binds:** E01, E02
- **Prevents:** An interface that assumes sorted integer keys and has to be redone for metric indexes.
- **Rule:** The ABI has a common part (version, name, parameters, create, destroy, size in bytes, last error, counters) and one function table per index family. Release 0.1 defines only the table for one-dimensional indexes, with keys as unsigned 64-bit integers. The runner owns the sorted key array and lends it to the plugin read-only for the plugin's lifetime. The plugin returns error codes, and no C++ exception crosses the ABI.

### AD-12 — Datasets and query sets are fixed files

- **Binds:** E01, E03
- **Prevents:** Two reports with the same dataset name and different keys or queries.
- **Rule:** A catalog in the repository lists each dataset with its version, source, SHA-256 and how it was derived. IndexLab refuses a file whose checksum differs. A query set is a versioned file with its seed and its ground truth, which IndexLab computes with code no index uses. Synthetic generators are IndexLab's own C++ code with a fixed random number algorithm, and their output is also checked against a published checksum. The standard point lookups use only keys that exist in the dataset. IndexLab reuses no SOSD code, because that code is GPL-3.0.
- **Why:** Library generators can change their output between versions. SOSD also draws from existing keys by default, which keeps results closer to published papers. SOSD skips keys with more than 100 matches, and the E01 design does the same for queries on `wiki`. The dataset keeps those keys.

### AD-13 — Release 0.1 fits a 16 GB machine

- **Binds:** all
- **Prevents:** Baselines that only run on a server, while the author works on a laptop.
- **Rule:** The standard experiment uses the four SOSD datasets at 200 million 64-bit keys: `books`, `fb`, `osm` and `wiki`. Each process has a memory limit of 40 bytes per key, with a minimum of 1 GB. That is 8 GB at 200 million keys. The peak of a process, index construction included, stays under that limit. The Python package requires that much available memory before each run and before each build that reads the dataset, warns the user before the first measurement, and records `not_run` when there is less. Larger datasets are allowed, but not promised. IndexLab hosts the reduced `books` and `osm` files, which keep every fourth key of the 800-million-key originals, once their CC0 terms are confirmed.
- **Why:** The keys alone take 1.6 GB at 200 million and 6.4 GB at 800 million. The author runs the full experiments on a laptop with 15 GB.

### AD-14 — How time is measured

- **Binds:** all
- **Prevents:** A plugin that looks faster because it overlaps queries, and times that depend on which epic wrote the loop.
- **Rule:** The runner times whole batches on one pinned core, after one warm-up pass, and repeats each measurement. The report gives the median time per lookup and the spread. Inside a batch, the plugin finishes one query before it starts the next, with no interleaving and no prefetch across queries. The SDK's generated loop does this. The report states that rule, and that the time is for independent queries.

## Consistency conventions

| Concern | Convention |
|---|---|
| Names | Python and C++ functions, files, counters and JSON fields in `snake_case`; C++ types in `PascalCase`; ABI symbols with the prefix `indexlab_` |
| Index identity | Index name, implementation (`indexlab` or `original`), version and parameters. Two parameter values are two rows in the report. |
| Experiment files | TOML |
| Results | JSON, UTF-8, with a `schema_version` field; times in integer nanoseconds, dates in ISO 8601 UTC |
| Key files | SOSD layout: a 64-bit little-endian count, then the keys |
| Seeds | Written in the experiment file or the catalog, never taken from the clock |
| Origin | Each result file carries the versions of the dataset, query set, index, compiler, flags and IndexLab (INV-4), plus the processor, memory and frequency governor |
| Logs | To standard error. Standard output is for what the user asked for. |
| Network | Only `indexlab data` and the build step fetch anything. Measuring works offline. No telemetry. |

## Stack

Versions chosen on 2026-12-24. E01 tests which older versions also work.

| Name | Version |
|---|---|
| C++ | C++20 |
| GCC, in the reference container | 16.2.0 |
| Clang, second compiler in CI | 23.1.6 |
| CMake | 4.5.1 |
| Ninja | 1.13.2 |
| nlohmann/json | 3.12.0 |
| doctest | 2.5.3 |
| Python | 3.12 or later |
| Click | 8.5.1 |
| Pydantic | 2.14.4 |
| pytest | 9.2.0 |
| Hatchling | 1.33.0 |
| PGM-index, original | commit `c6fcf3d` (Apache-2.0) |
| RMI, original | commit `6f03e69` (MIT), with a `Cargo.lock` kept by IndexLab because upstream has none |
| Rust, for RMI only | 1.99.1, not yet tested with this RMI commit |

## Structural seed and operations

IndexLab is a tool people install, not a service. Its own code is licensed under Apache-2.0. There is nothing to host and no running cost.

| Environment | Purpose |
|---|---|
| User's machine | `pip install`, then `indexlab build`. The Python package ships native code as source. |
| Reference container | The pinned toolchain, for reviewers |
| CI | Both compilers, on small datasets. It compares counters with golden values kept in the repository, so every change is checked on a second machine. It also checks that a deliberately broken index and a crashing index are marked as failed. |

Before a release, the author runs the full experiment and reads the four OKRs. The PGM-index comparison (OKR-4) is an ordinary experiment, so it needs no separate tool.

```text
python/indexlab/     CLI, experiment, datasets, build, run, report
include/indexlab/    plugin SDK: ABI, index class, counters, search
native/runner/       measurement process and oracle
native/generators/   synthetic datasets and query sets
baselines/           binary_search, btree, pgm, pgm_original, rmi_original
third_party/         pinned PGM-index and RMI source
schemas/             experiment and result formats
catalog/             datasets, query sets, checksums
examples/            a minimal plugin, a broken plugin
tests/  docs/
```

```mermaid
erDiagram
  EXPERIMENT ||--|{ RESULT : produces
  RESULT }o--|| INDEX_CONFIGURATION : measures
  RESULT }o--|| QUERY_SET : answers
  INDEX ||--|{ INDEX_CONFIGURATION : "is run as"
  DATASET ||--|{ QUERY_SET : has
  REPORT ||--|{ RESULT : presents
```

## Contract index

| Contract | Status | Owning epic | Canonical path |
|---|---|---|---|
| Plugin ABI, version 1 | Designed in [contract.yaml](../tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml) | E01 | `include/indexlab/abi.h` |
| Experiment format | Designed in [contract.yaml](../tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml) | E01, extended by E03 | `schemas/` |
| Result format | Designed in [contract.yaml](../tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml) | E01, extended by E03 | `schemas/` |
| Dataset catalog | Designed in [contract.yaml](../tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml) | E01, completed by E03 | `catalog/` |
| Fingerprint definition | Designed in [contract.yaml](../tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml) | E01, exposed by E03 | `docs/` |
| Query set file | Designed in [contract.yaml](../tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml) | E01 | `native/generators/` |
| Run summary | Designed in [contract.yaml](../tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml) | E01, extended by E03 | `schemas/` |

## Capability map

| Capability | Epic | Lives in | Governed by |
|---|---|---|---|
| Plug in an index (CAP-1) | E01 | `include/indexlab/`, `examples/` | AD-1, AD-2, AD-4, AD-11 |
| Standard setups (CAP-2) | E01, E03 | `catalog/`, `native/generators/` | AD-12, AD-13 |
| Trusted measurement (CAP-3) | E01 | `native/runner/` | AD-3, AD-5, AD-7, AD-8, AD-9, AD-10, AD-14 |
| Baselines (CAP-4) | E01, E02 | `baselines/`, `third_party/` | AD-1, AD-3, AD-6, AD-7, AD-8 |
| Reproducible report (CAP-5) | E01, E03 | `python/indexlab/` | AD-5, AD-9, AD-10 |

## Explicitly deferred decisions

| Decision | Owner | Revisit when |
|---|---|---|
| Number of repeats and timeout | E01 | First stable timings on the author's machine |
| PGM-index error bounds and RMI models to compare | E02 | The paper to repeat (OQ-5 in the PRD) is chosen, or E02 starts |
| What the PGM-index and RMI adapters do when the predicted window misses the answer, as duplicates in `wiki` may cause. Any extra search is timed and counted. | E02 | First oracle run on `wiki` |
| Report formats beyond JSON and a plain table | E03 | E03 starts |
| A smaller dataset for quick reproduction (OQ-6 in the PRD) | E03 | E03 starts |
| A second query set with absent keys. RMI may fail on it, and the report would have to explain that. | After 0.1 | A reviewer or the paper to repeat needs it |
| Latency of dependent queries | After 0.1 | A reviewer or the paper to repeat needs it |
| ARM and macOS | After 0.1 | A user asks, or someone cannot reproduce for this reason |
| In-process Python bindings and the trace format | Release 0.2 | 0.2 is planned |

## Open questions

- **Dataset terms:** DataCite lists the SOSD deposit as CC0. The Dataverse page itself still has to be read (OQ-4 in the PRD). SOSD's own download script takes the 800-million-key files from Dropbox, not Dataverse. The author, before E01 ships a dataset.
- **RMI on a current compiler:** does the pinned commit build with Rust 1.99.1, and does its training stay under 8 GB? E02, as its first task.
