# IndexLab

IndexLab measures indexes over sorted keys. You write an index as a small C++ class, list it in an experiment file and run one command. You get a table that compares it with binary search and a B+tree.

IndexLab checks every answer against the ground truth. An index that gives one wrong answer gets no numbers, only the query that failed. Counters come from separate runs, so they never slow the timed one.

Start with the [author guide](docs/author-guide.md). IndexLab 0.1 runs on Linux x86-64 only.

IndexLab is licensed under [Apache-2.0](LICENSE).
