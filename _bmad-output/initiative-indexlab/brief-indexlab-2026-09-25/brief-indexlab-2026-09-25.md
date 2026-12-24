---
type: brief
title: "Product Brief: IndexLab (working name)"
status: final
created: 2026-09-25
updated: 2026-12-24
---

# Product Brief: IndexLab (working name)

## Executive Summary

Researchers who build a new index structure have to defend how they tested it: why these datasets, why these baselines, why this cost measure. Today each of them assembles that answer by hand from scattered datasets, dormant benchmark suites and timings that depend on the machine.

IndexLab is an open-source library with Python bindings that gives them a standard way to do it. They implement one plugin interface, run their index against the setup for its family, and get a reproducible report that compares it with canonical baselines. Counters that do not depend on hardware show where the work goes, a correctness oracle checks every answer, and from release 0.2 a trace can be played back step by step in the Explorer. Active vector benchmarks rank finished systems by speed; IndexLab examines an index that is still being designed.

Release 0.1 proves this for one-dimensional, read-only indexes on the SOSD datasets, with binary search, B+tree, PGM-index and RMI as baselines. Metric, multidimensional and approximate vector indexes follow in that order. The long-term goal is to compare index families with each other on the same data, with the same counters.

## The Problem

A researcher who builds a new index structure has to show that it is competitive. Running the experiments is not the hard part. Defending them is. The reviewer asks *why these datasets, why these baselines, why this cost measure?*, and the answer has to be ready before the question arrives.

Today each researcher builds that answer by hand, paper after paper:

- **The dataset canon is scattered.** The datasets reviewers expect do exist (SOSD for learned 1-D indexes, the SISAP library for metric spaces, OSM/TIGER for spatial, SIFT/GIST/Deep1B for vectors). They live across Dataverse, Zenodo, project sites and mirrors, without versioned, checksummed bundles that ship fixed query sets and ground truth.
- **The harnesses are dead or missing.** The 1-D suites (SOSD, GRE) have not changed since 2022. Metric-space and spatial indexes have no maintained suite at all. Vector search has living benchmarks (VIBE, big-ann-benchmarks), but they rank finished systems by wall-clock throughput, not an index still being designed.
- **Synthetic data is rarely reproducible.** Uniform, normal and lognormal generators are conventions, and they are seldom published with their seeds.
- **Each family measures cost differently**: node accesses, distance computations, nanoseconds per lookup, recall against QPS. Comparing across families, such as an exact metric index against an approximate vector index on the same data, has no common ground.
- **Wall-clock results depend on the machine.** Hardware, load, compiler flags and caches all shift timing, so numbers from different papers, or from different runs, are hard to compare and easy to question. When a new index loses, a throughput number also does not show where the work went.

As a result, every index builder rebuilds the same scaffolding, and the defence of their choices is only as strong as what they happened to assemble that time.

## The Solution

IndexLab is an open-source library with Python bindings. The core language is an architecture decision. An index builder implements one plugin interface and runs their index against the standard setup for its family.

**What they get back:** a reproducible report and a comparison table against canonical baselines. Four elements, shared by every index family, make that report hold up:

- **Curated setups**: versioned, checksummed datasets with fixed query sets and ground truth, drawn from the canon each field already uses, plus synthetic generators published with their seeds.
- **Hardware-independent counters** (node accesses, comparisons, distance computations) reported alongside wall-clock time. Anyone who reruns the experiment gets the same counts on any machine.
- **A correctness oracle** checks every answer against ground truth, so a performance number is never reported for an index that returns wrong results.
- **A trace** of each operation, recorded through the same plugin interface.

**Baselines are a deliberate mix.** Where the authors publish open-source code (PGM-index, RMI), IndexLab wraps the original, so the reference timing and results come from the authors' own implementation. Where counters and traces have to be measured from inside, or no usable original exists (B+tree, binary search), IndexLab ships its own instrumented implementation. Each in-house implementation is checked against the original where there is one: identical answers and performance of the same order of magnitude. PGM-index gets both in 0.1: the original for timing and results, and an instrumented version for counters. The report states which version every baseline used.

**The Explorer** plays that trace back visually: a query moving through the structure, step by step. It is there for understanding. Researchers use it to see what their index is actually doing, starting with simple structures, and newcomers use it to learn how index structures work.

**One framework, families added in order:** one-dimensional first (the simplest to build, and its benchmark tools have stopped being maintained), then metric, then multidimensional, then approximate vector. Because every family shares the same counters and report format, a later release can compare an index from one family against another on the same data.

**The metric family includes the M-tree and the Slim-tree.** Both index arbitrary objects through a distance function, without needing vectors. They test whether the shared abstraction holds beyond one-dimensional keys: their nodes have covering radii that can overlap, and their cost shows up in distance computations and node accesses.

## What Makes This Different

**VIBE measures the machine. IndexLab measures the algorithm.**

The vector benchmarks that are still maintained (VIBE, big-ann-benchmarks, VectorDBBench) work like a race track. They run finished, published systems and rank them by recall and QPS. IndexLab works like a dyno. It takes an index that is still being designed, measures it with counters that do not depend on the machine, and shows where its work goes. The two sit side by side; IndexLab does not compete with them.

Other tools are near this space, and none covers it:

- **Similarity-search libraries.** NMSLIB covers non-metric and metric spaces, but its last release is from 2021. hnswlib is active and focused on HNSW. Arboretum, the GBDI library that is home to the Slim-tree, survives as public mirrors. All of them provide indexes, not a setup for comparing them.
- **USearch** supports user-defined metrics and arbitrary objects. It is a production HNSW engine, not a framework for comparing index families.
- **Index visualizers** such as hnsw-visualizer show that people want to watch an index work, but each covers a single structure.
- **Observability** in vector databases stops at the client call. Nothing traces what happens inside the index.

None of these offers, for several index families at once, a curated setup, hardware-independent counters, a correctness oracle and a trace behind one plugin interface.

**What keeps the difference once parts are copied:** being "first" is fragile, because other benchmarks can add hardware-independent counters. ann-benchmarks already has a metric for distance computations. IndexLab bets on two things that are harder to copy:

- **Several families behind one abstraction.** A project focused on a single family has no reason to build this.
- **The Explorer.** Benchmarks are not built to teach, and the Explorer brings in students and newcomers who later become users and contributors.

## Who This Serves

**Index builders** are people who invent and validate new index structures. They work in two places, with the same job:

- **Academic researchers** who must defend their experimental choices to reviewers.
- **Industrial R&D teams** at companies that build search and database engines, such as FAISS, ScaNN, Qdrant, Zilliz, Weaviate, Unum and Redis.

**The audience of 0.1 is narrower than the project's.** Release 0.1 covers one-dimensional indexes, so its first users are researchers working on learned and classical 1-D indexes, whose benchmark tools are no longer maintained, along with early contributors. The industrial vector R&D teams are served once the approximate vector family arrives.

**Students and newcomers** come in through the Explorer, which helps grow the community and its credibility. Application engineers choosing an index are not a target audience: the race-track benchmarks already serve them.

## Success Criteria

**0.1 works when** a new one-dimensional index, added through the plugin interface, produces a report that compares it with the baselines on the canonical datasets (SOSD), and:

- the counters are identical when the same experiment runs on different machines (RMI is exempt, because 0.1 compares it on wall-clock time only);
- the correctness oracle confirms every answer;
- someone outside the project can reproduce the report using only the documentation.

**Success within a year of 0.1:**

- **First milestone:** a paper of the author's own uses IndexLab for its experiments.
- **Real signal:** at least one paper from another group uses IndexLab for its experiments.

**Warning sign:** the shared abstraction is failing if 0.1 cannot produce this comparison, or can only produce it by working around the plugin interface. That is the point to rethink before adding the next family.

## Scope

Release 0.1 proves the whole path for one family: plug in a one-dimensional index, run it, and get a comparison that holds up.

**In 0.1**

- The plugin interface for indexes written in a native language, with counters and a correctness oracle behind it. Its design leaves room for traces and for Python indexes.
- Static, read-only workloads: point lookups and range queries.
- The SOSD datasets, plus synthetic generators published with their seeds.
- The reproducible report and comparison table.
- Four baselines:

| Baseline | Implementation | Counters | Wall-clock time |
|---|---|---|---|
| Binary search | IndexLab | Yes | Yes |
| B+tree | IndexLab | Yes | Yes |
| PGM-index | IndexLab (instrumented) and the authors' original | Yes, from the instrumented version | Yes, from the original |
| RMI | The authors' original | No | Yes |

**Not in 0.1**

- Indexes written in Python and a minimal Explorer, one trace at a time on small datasets. Both are planned for 0.2, because the first paper does not depend on them.
- Inserts, deletes and updates. Researchers working on updatable indexes, such as ALEX and LIPP, are not served yet.
- Metric indexes (including the M-tree and the Slim-tree, planned for the next family), multidimensional and approximate vector indexes, and any comparison across families.
- Side-by-side comparison, a browser playground and exports in the Explorer, which come after 0.2.
- Multi-metric indexing, adapters for Redis or other databases, and persistence.
- A public gallery of reproducible reports, planned for later. A public ranking by wall-clock time is ruled out for good.
- Any claim to be the standard setup reviewers accept on sight. That depends on community adoption.

## Vision

IndexLab becomes the place where index families meet. A researcher runs an exact metric index and an approximate vector index on the same data, with the same counters and the same correctness check, and sees where each one does its work. Our [survey of datasets and suites](addendum.md) found none that does this today.

Two things follow if that works:

- **A setup reviewers recognize.** As more papers use the same datasets, baselines and counters, "why these?" is answered by pointing to the standard setup.
- **Indexes readers can inspect.** A new index is published with its trace, and readers open it in the Explorer to watch the structure work instead of relying on pseudocode alone.

Each new family tests the shared abstraction again. The comparison across families is worth making only if the counters mean the same thing in each of them.
