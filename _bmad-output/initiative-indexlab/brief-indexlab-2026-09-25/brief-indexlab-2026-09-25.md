---
type: brief
title: "Product Brief: IndexLab (working name)"
status: draft
created: 2026-09-25
updated: 2026-09-25
---

# Product Brief: IndexLab (working name)

> Skeleton. Sections are filled as the discovery conversation progresses.
> Structure is provisional and will be adapted to the product, not to a template.

## Executive Summary

_pending_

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

**Baselines are a deliberate mix.** Where the authors publish maintained code (PGM-index, RMI), IndexLab wraps the original, so the reference timing and results come from the authors' own implementation. Where counters and traces have to be measured from inside, or no usable original exists (B+tree, binary search), IndexLab ships its own instrumented implementation. Each in-house implementation is checked against the original where there is one: identical answers and performance of the same order of magnitude. The report states which version every baseline used.

**The Explorer** plays that trace back visually: a query moving through the structure, step by step. It is there for understanding. Researchers use it to see what their index is actually doing, starting with simple structures, and newcomers use it to learn how index structures work.

**One framework, families added in order:** one-dimensional first (the simplest to build, and its benchmark tools have stopped being maintained), then metric, then multidimensional, then approximate vector. Because every family shares the same counters and report format, a later release can compare an index from one family against another on the same data.

A citable "standard setup" that a reviewer accepts on sight is the long-term aim. It depends on community adoption, so 0.1 does not claim it.

## What Makes This Different

**VIBE measures the machine. IndexLab measures the algorithm.**

The vector benchmarks that are still maintained (VIBE, big-ann-benchmarks, VectorDBBench) work like a race track. Finished, published systems run inside Docker and are ranked by recall and QPS. IndexLab works like a dyno. It takes an index that is still being designed, measures it with counters that do not depend on the machine, and shows where its work goes. The two sit side by side; IndexLab does not compete with them.

Other tools are near this space, and none covers it:

- **Metric-space libraries** such as NMSLIB and hnswlib are no longer maintained. The Arboretum/GBDI work, home of the Slim-tree, has no public code presence.
- **USearch** supports user-defined metrics and arbitrary objects. It is a production HNSW engine, not a framework for comparing index families.
- **Index visualizers** such as hnsw-visualizer show that people want to watch an index work, but each covers a single structure.
- **Observability** in vector databases stops at the client call. Nothing traces what happens inside the index.

None of these offers, for several index families at once, a curated setup, hardware-independent counters, a correctness oracle and a trace behind one plugin interface.

**What keeps the difference once parts are copied:** being "first" is fragile, because an active benchmark could add hardware-independent counters. IndexLab bets on two things that are harder to copy:

- **Several families behind one abstraction.** A project focused on a single family has no reason to build this.
- **The Explorer.** Benchmarks are not built to teach, and the Explorer brings in students and newcomers who later become users and contributors.

## Who This Serves

**Index builders** are people who invent and validate new index structures. They work in two places, with the same job:

- **Academic researchers** who must defend their experimental choices to reviewers.
- **Industrial R&D teams** at companies that build search and database engines, such as FAISS, ScaNN, Qdrant, Zilliz, Weaviate, Unum and Redis.

**The audience of 0.1 is narrower than the project's.** Release 0.1 covers one-dimensional indexes, so its first users are researchers working on learned and classical 1-D indexes, whose benchmark tools are no longer maintained, along with early contributors. The industrial vector R&D teams are served once the approximate vector family arrives.

**Students and newcomers** come in through the Explorer, which helps grow the community and its credibility. Application engineers choosing an index are not a target audience: the race-track benchmarks already serve them.

## Who This Serves

_pending_

## Success Criteria

**0.1 works when** a new one-dimensional index, added through the plugin interface, produces a report that compares it with the baselines on the canonical datasets (SOSD), and:

- the counters are identical when the same experiment runs on different machines;
- the correctness oracle confirms every answer;
- someone outside the project can reproduce the report using only the documentation.

**Success within a year of 0.1:**

- **First milestone:** a paper of the author's own uses IndexLab for its experiments.
- **Real signal:** at least one paper from another group uses IndexLab for its experiments.

**Warning sign:** the shared abstraction is failing if 0.1 cannot produce this comparison, or can only produce it by working around the plugin interface. That is the point to rethink before adding the next family.

## Scope

_pending_

## Vision

_pending_
