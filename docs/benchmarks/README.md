# Benchmark artifacts

These files preserve historical run data.
Their timestamps, query populations, code, and timing protocols can differ.
A filename such as `current` does not establish freshness.
The retrieval guide labels the dated [challenge results](../retrieval-modes.md#historical-challenge-results).

The [September 29 note](2026-09-29-trace-overhaul.md) describes later experiments.
Existing historical JSON remains readable, including the retired `reranked` mode.
Reports without manifests cannot enter the current regression comparator.

Current fixture gates use [core-adaptive.json](../../tools/eval/baselines/core-adaptive.json) and [stress-adaptive.json](../../tools/eval/baselines/stress-adaptive.json).
Those baselines preserve observed November 4 runs and contain explicit historical provenance migration notes.
The [evaluation guide](../evaluation.md) defines the input, metric, and promotion contracts.
The [November 4 verification report](2026-11-04-agentic-refactor.md) records refactor coverage, historical replays, and environmental limits.

```bash
just eval
just stress
```

Use fresh manifest-bearing reports for new experiments.
Keep private query text and paths outside committed artifacts.
Cross-host quality comparisons use `--quality-only`.
A performance claim also requires a suitable timing experiment and evidence about load and measurement noise.

## Historical benchmark results

The June 13, 2026 reports compare four modes on 17 queries with `all-MiniLM-L6-v2`.
Top-1 and Top-5 measure how often the expected path appeared first or in the first five results. MRR is mean reciprocal rank.
They describe those historical runs, including their original timing protocol.
Use these small fixture results for historical context only. They cannot establish performance on a larger corpus.

| Mode and source | Top-1 | Top-5 | MRR | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| [bm25](eval_bm25.json) | 88.2% | 94.1% | 0.912 | 0.16 | 2.64 |
| [semantic](eval_semantic.json) | 88.2% | 100.0% | 0.941 | 6.71 | 7.14 |
| [hybrid](eval_hybrid.json) | 88.2% | 100.0% | 0.941 | 7.10 | 10.87 |
| [adaptive](eval_adaptive.json) | 88.2% | 100.0% | 0.941 | 7.20 | 10.56 |
