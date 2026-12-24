---
title: "First Trusted Comparison Technical Design"
template: arch-epic
version: 1.1.0
status: final
created: 2026-12-24
updated: 2026-12-24
sources:
  - _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/epic-first-trusted-comparison.md
  - _bmad-output/initiative-indexlab/initiative-indexlab.md
  - _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md
  - _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md
---

# First Trusted Comparison Technical Design

## Table of Contents

- [Context and inherited spine](#context-and-inherited-spine): what binds this epic
- [Codebase grounding](#codebase-grounding): machine facts and prototype results
- [Story seam contracts](#story-seam-contracts): plugin class, experiment, commands, contract.yaml
- [Data schema and migrations](#data-schema-and-migrations): files, folders, query sets
- [Component and state flows](#component-and-state-flows): run sequence and outcomes
- [Invariants and decisions](#invariants-and-decisions): AD-15 to AD-25
- [Stack](#stack): added versions
- [Spine impact and deferred](#spine-impact-and-deferred): parent changes, work left to stories
- [Open questions](#open-questions): what blocks the first run

## Context and inherited spine

This document designs the [First trusted comparison epic](../epic-first-trusted-comparison.md) under the [0.1 architecture spine](../../../arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md). The epic owns the plugin interface (CAP-1) and trusted measurement (CAP-3). It starts standard setups (CAP-2), baselines (CAP-4) and the report (CAP-5). It moves OKR-1, OKR-2 and OKR-3, and all five invariants (INV-1 to INV-5) bind it.

All spine decisions, AD-1 to AD-14, bind this epic. Local decisions start at AD-15.

## Codebase grounding

The repository holds no product code on 2026-12-24. The spine's folder layout is the starting point.

Checked on the author's machine on 2026-12-24:

| Fact | Consequence |
|---|---|
| Intel i5-1135G7, 4 cores, with AVX2 | It can run the `x86-64-v3` target |
| 15 GB of memory, 3.2 GB available at the time | The check in AD-13 asks for 8 GB on `wiki` and 1 GB on the 65,536-key dataset, so only `wiki` needs memory freed |
| CMake 4.3.6, older than the spine's version | IndexLab installs its own CMake from PyPI |
| Frequency governor is `powersave` | Affects how stable the timings are |

SOSD's download script fetches `wiki_ts_200M_uint64` from Dataverse as a zstd file and checks the MD5 of the decompressed file. IndexLab therefore needs a zstd decoder.

A throwaway prototype of the ABI, the SDK header, binary search and the B+tree ran on the same machine, with GCC 16.2.1 and Clang 23.1.6:

| Check | Result |
|---|---|
| ABI header | Compiles as C11 and C++20 |
| Answers on 65,536 keys with duplicates and the largest key | Correct for point and range queries, with both compilers |
| Mistyped parameter name | Rejected by the SDK |
| Index class without counters | Builds and answers correctly |
| Counters per point lookup on 65,536 keys | Equal with both compilers: 17 comparisons for binary search, 19.933 comparisons and 4 nodes for the B+tree |
| B+tree size at 20 million keys, 256-byte nodes | 182 MB, so about 1.82 GB at 200 million |
| Time of the same binary search on 65,536 keys | About 28 ns with GCC and 108 ns with Clang, on an unpinned core |

The last row is why AD-23 forbids comparing times across compilers. Nothing has run on `wiki` or at 200 million keys yet.

## Story seam contracts

The canonical design of every shared contract is [contract.yaml](contract.yaml): the ABI header, the SDK, the file formats and the fingerprint. This section shows what each one is for.

| Contract | Written by | Read by |
|---|---|---|
| Plugin ABI, version 1 | SDK macro, or an author by hand | Runner |
| Experiment, TOML | Researcher | Python package |
| Job, JSON | Python package | Runner |
| Process result, JSON | Runner, or the Python package when the runner leaves none | Python package |
| Summary, JSON | Python package | Table, and later the report of E03 |
| Catalog, TOML | IndexLab maintainers | Python package |
| Query set file, binary | Generator | Runner |

**What an author writes**

```cpp
#include <indexlab/plugin.h>

template <class Counters>
class MyIndex {
 public:
  MyIndex(std::span<const uint64_t> keys, const indexlab::Params& params);
  uint64_t lower_bound(uint64_t key, Counters& counters) const;
  uint64_t size_in_bytes() const;
};

INDEXLAB_REGISTER(MyIndex, "my_index", "1.0.0")
```

| Optional member | Effect |
|---|---|
| `range(low, high, counters)` | Replaces the default range query, which calls `lower_bound(low)` and `lower_bound(high + 1)`. When `high` is the largest 64-bit value, the end is the key count and there is no second call. |
| `node_info()` | States what a node is and its size, and turns on `node_accesses` |
| `counter_names` | Declares extra counters, raised with `counters.add(slot)`. The SDK adds the index name as prefix. |

A class without counters is not a template. The author registers it with `INDEXLAB_REGISTER_UNCOUNTED` and sets `counters = false` in the experiment, so the Python package starts no counted process. The SDK rejects a parameter name the class did not read. The author throws `indexlab::InvalidParam` or `indexlab::UnsupportedKeys`, and the SDK turns each exception into a status code.

**SDK search:** `indexlab::lower_bound(keys, count, query, counters)` is the one search routine for binary search, the B+tree and later the window search of learned indexes. For `n` keys it always makes `ceil(log2 n) + 1` comparisons, and none when `n` is 0.

**An experiment**

```toml
schema_version = 1
name = "first_comparison"

[[dataset]]
name = "wiki_ts_200M_uint64"
version = "1"
query_sets = [{ name = "point_10m", version = "1" }, { name = "range_1m", version = "1" }]

[[index]]
name = "binary_search"

[[index]]
name = "btree"
params = [{ node_bytes = 256 }, { node_bytes = 4096 }]

[[index]]
name = "my_index"
sources = ["my_index.cpp"]
```

**Commands of this epic**

| Command | Does |
|---|---|
| `indexlab data fetch <dataset>` | Downloads, decompresses and verifies a dataset, then generates its query sets |
| `indexlab data import <dataset> <file>` | Does the same from a file the user downloaded |
| `indexlab build <experiment>` | Compiles the runner and both variants of each index |
| `indexlab run <experiment>` | Builds what is missing, measures, writes the summary and prints the table |

## Data schema and migrations

IndexLab keeps files, not a database, and there is no earlier data to migrate.

| Location | Holds |
|---|---|
| `$INDEXLAB_HOME`, default `~/.local/share/indexlab/` | Verified datasets, query sets and compiled plugins |
| `runs/<experiment>-<UTC time>/` in the working directory | Copy of the experiment, job files, process results, logs and `summary.json` |
| `catalog/` in the package | Dataset and query set entries |

- A download goes to a temporary name. IndexLab renames the file only after its checksum matches, so an interrupted download is never used.
- A run folder is never overwritten.
- A new optional field keeps `schema_version`. A removed, renamed or reinterpreted field raises it. A reader refuses a version it does not know.

**Standard query sets for `wiki`**

| Query set | Count | Drawn as |
|---|---|---|
| `point_10m` | 10,000,000 | A key drawn at random from the distinct keys |
| `range_1m` | 1,000,000 | From a key drawn the same way to the key 99 positions after its first match |

The generator uses xoshiro256** seeded through SplitMix64, and maps a draw `x` to position `(x * m) >> 64`. For points `m` is the key count, and for ranges it is the key count minus 99, so every range fits. It draws again when the position is not the first match of its key, which makes every distinct key equally likely. It also draws again when the key, or the high end of a range, occurs more than 100 times (AD-17). The drawn position is the ground truth of a point query and the start of a range. The generator walks from the high end to its last match to find the end, so it needs no search.

## Component and state flows

```mermaid
sequenceDiagram
  participant P as Python package
  participant R as Runner process
  participant X as Plugin
  P->>P: verify checksums, warn about pairs that lack memory (AD-13), build
  P->>P: check available memory again
  P->>R: job file
  R->>R: map keys, load query sets, pin core, limit memory
  R->>X: create(keys, params)
  loop each query set: warm-up, then measured passes
    R->>R: fill the output with a sentinel
    R->>X: whole query set in one call
    X-->>R: positions
    R->>R: stop the clock, then compare with the ground truth
  end
  R->>X: destroy
  R->>P: process result, renamed into place, then exit 0
  P->>P: combine into one outcome
```

For each pair of index configuration and dataset, the Python package runs one process at a time: counted, counted again, then timed. It stops at the first process that does not pass, and that outcome becomes the outcome of the pair. An index without counters has only the timed process. A counted process makes one pass.

| What happens | Outcome | Reason |
|---|---|---|
| Compilation fails, or the plugin does not load, or its ABI version, variant or name is not the expected one | `build_failed` | Compiler log, or the load error |
| Less memory available than AD-13 requires | `not_run` | `low_memory` |
| Dataset or query set missing, or its checksum differs | `not_run` | `dataset_unavailable` or `query_set_unavailable` |
| `create` rejects a parameter, rejects the keys, or runs out of memory | `not_run` | `invalid_param`, `unsupported_keys` or `out_of_memory` |
| The plugin returns any other error | `crashed` | `last_error` text |
| An answer differs from the ground truth | `wrong_answer` | None. The result carries the first failing query. |
| The runner ends with any exit code but 0, even after it wrote a result, or ends with 0 and leaves no valid result | `crashed` | Signal, exit code or `no result`. After a SIGKILL that IndexLab did not send: `killed, possibly by the system for lack of memory`. |
| The process passes its timeout, and the Python package kills it | `timed_out` | The limit |
| Both counted runs pass but their counters differ | `passed` | Counters withheld, with each difference named (INV-3). Time stays. |

## Invariants and decisions

### AD-15 — Range queries measure location only

- **Binds:** range query sets, the runner, the report
- **Prevents:** One index that scans the matching keys while another only finds the two ends.
- **Rule:** A range query ends when the plugin has written the two positions defined in AD-4. No index scans the matching keys. The report states that a range time covers the location of both ends and no scan.
- **Why:** It follows AD-4 and needs no payload array in memory. The cost is that the report does not show the scan speed of B+tree leaves.

### AD-16 — B+tree with its own leaves

- **Binds:** the B+tree baseline
- **Prevents:** A baseline that a reviewer can reject as a set of separators over the dataset array.
- **Rule:** The B+tree copies every key into its own leaf nodes. A lookup ends in a leaf and does not read the runner's key array.
- **Why:** This is the textbook structure. The copied keys take at least 1.6 GB at 200 million keys, next to 1.6 GB for the runner's array, inside the 8 GB limit of AD-13.

### AD-17 — Queries skip keys with more than 100 matches

- **Binds:** the `wiki` query sets, the catalog
- **Prevents:** Query sets that differ from published SOSD comparisons without a stated reason.
- **Rule:** The query generator draws from the distinct keys. It skips a query whose key, or range end, occurs more than 100 times in the dataset. The dataset keeps those keys. The catalog records the limit for each query set.
- **Why:** SOSD's generator also draws from distinct keys and applies the same limit.

### AD-18 — One call per pass

- **Binds:** the ABI, the runner, the SDK loop
- **Prevents:** A batch size that becomes one more parameter to defend.
- **Rule:** The runner passes the whole query set in one call, and reads the clock once before and once after that call. A pass writes one position per query into an output array the runner allocated.
- **Why:** The dispatch cost is paid once per pass, and a Python index in 0.2 also gets one call.

### AD-19 — The oracle checks every pass

- **Binds:** the runner
- **Prevents:** A plugin that skips a query and passes on the answers of the previous pass.
- **Rule:** Before each pass, the runner fills the output array with the largest 64-bit value. After each pass, warm-up included, the runner compares every answer with the ground truth. Both steps happen outside the timed interval.

### AD-20 — B+tree layout

- **Binds:** the B+tree baseline
- **Prevents:** Two B+tree builds with different counters.
- **Rule:** The B+tree is bulk-loaded on one thread. The builder fills each level from left to right, and only the last node of a level may be partly full. `node_bytes` is a power of two from 64 to 65,536, with 256 as the default. A leaf holds its key count, the position of its first key, and its keys. An inner node holds its key count, its separators and one pointer per child. A separator is the largest key of the child to its left. The lookup uses the SDK search in every node. The standard experiment runs 256 and 4,096 bytes as two rows.
- **Why:** At 256 bytes a leaf holds 30 keys and an inner node has 16 children. Two rows answer the objection that the node size was chosen to lose. The leaves do not store one position per key, and the report says so.

### AD-21 — Defaults for repeats and time

- **Binds:** the runner, the experiment format
- **Prevents:** Reports that use different repeats without saying so.
- **Rule:** In a timed process, each query set gets one warm-up pass and 5 measured passes. The table shows the median, the minimum and the maximum time per query. Each process has a timeout of 30 minutes. The summary records all of these values. The author revisits them after the first stable run at 200 million keys.

### AD-22 — Datasets can be imported by hand

- **Binds:** dataset download, E03
- **Prevents:** A user who cannot start because Dataverse refuses automated requests.
- **Rule:** `indexlab data import` accepts a file from disk, and applies the same checksum as `indexlab data fetch`. WHEN a download is refused, `indexlab data fetch` prints the page to open and the import command.
- **Why:** Dataverse refused an automated request while this document was written.

### AD-23 — Times compare within one compiler

- **Binds:** the summary, the table
- **Prevents:** A compiler difference that reads as an index difference.
- **Rule:** One run uses one compiler for every C and C++ index: `compiler` in the experiment, or `c++` on the PATH. An index with its own build command states its compiler and flags. The table prints the compiler and its flags. IndexLab does not combine times from two runs.
- **Why:** The prototype's binary search took almost four times longer with Clang than with GCC, with the same counters.

### AD-24 — CI dataset and golden values

- **Binds:** CI, E02
- **Prevents:** A change to counters that nobody notices.
- **Rule:** The repository holds a dataset of 65,536 keys, with its query sets and golden counters. It includes key 0, the largest 64-bit key, a key with 2 to 100 matches and a key with more than 100. One range query ends at the largest key. CI builds with GCC and Clang, and both must match the same golden values. CI also runs one plugin that gives a wrong answer and one that crashes, and checks the outcome of each. CI never compares times.
- **Why:** Binary search must report exactly 17 comparisons per lookup here, which a person can check by hand.

### AD-25 — Memory limit inside the runner

- **Binds:** the runner, E02
- **Prevents:** A large index that the system kills, and that the report then shows as a crash.
- **Rule:** Before `create`, the runner sets `RLIMIT_DATA` to the memory limit of AD-13 minus the size of the key file. An allocation above the limit fails, the plugin returns `INDEXLAB_ERR_OUT_OF_MEMORY`, and the outcome is `not_run`.
- **Why:** Linux grants more memory than it has, so without a limit the allocation succeeds and the process dies later.

## Stack

This epic uses the versions of the [spine](../../../arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md#stack) and adds these, read from PyPI on 2026-12-24:

| Name | Version | Use |
|---|---|---|
| cmake, Python package | 4.5.1 | Installs CMake with IndexLab, so the user does not need the system one |
| ninja, Python package | 1.13.2 | Same, for Ninja |
| backports.zstd | 1.9.0, only below Python 3.14 | Decompresses SOSD files. Python 3.14 has zstd in its standard library. |

IndexLab installs CMake and Ninja from PyPI. The user then needs only a C++20 compiler, which helps the time to a first report (OKR-3).

## Spine impact and deferred

**Spine changes, applied on 2026-12-24**

| Where | Change |
|---|---|
| Stack | CMake from 4.5.2 to 4.5.1, the newest version on PyPI |
| Contract index | The five contracts owned by E01 go from "To design" to "Designed", with a link to `contract.yaml` |
| Contract index | Two new rows: query set file and run summary |
| AD-12 | Record that queries skip keys with more than 100 matches (AD-17) |
| AD-13 | Memory limit of 40 bytes per key with a minimum of 1 GB, instead of a fixed 8 GB, and a warning before the first measurement |
| Explicitly deferred decisions | The rows on ABI signatures and B+tree layout are gone. The row on repeats and timeout stays until the first stable run. |

**Epic ticket:** the open questions on `wiki` duplicates and on signatures, fields, batch size, node layout, repeats and timeout are answered here, and the ticket records them.

**Left to the stories:** wording of messages, layout of the plain table, module structure inside each folder, and how compiled plugins are cached. The researcher's own index is recorded as `original`.

## Open questions

- **Dataset terms (OQ-4):** does the Dataverse page confirm CC0 for SOSD? Dataverse refused an automated request on 2026-12-24, so the author has to read the page in a browser before this epic ships `wiki`.
- **Memory on the author's machine:** can the author free 8 GB before a run? Only 3.2 GB was available on 2026-12-24. The author, before the first run on `wiki`.
