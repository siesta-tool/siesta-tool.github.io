# Querying

The querying module (`Querying`, CLI name `executor`) answers three kinds of questions about an
indexed log:

| Query | Endpoint | Answers | Reads |
|---|---|---|---|
| [Statistics](#statistics) | `POST /querying/statistics` | How often, and how far apart, do the pattern's activity pairs occur? | `count_table` |
| [Detection](#detection) | `POST /querying/detection` | Which traces contain the pattern, and where? | `pairs_index`, `metadata_table` |
| [Exploration](#exploration) | `POST /querying/exploration` | Which activity most likely continues the pattern? | `count_table`, then detection |

Patterns are written in the [pattern language](pattern-language.md).

## Query configuration

| Key | Default | Description |
|---|---|---|
| `log_name` | `"example_log"` | Indexed log to query. |
| `storage_namespace` | `"siesta"` | Its namespace. |
| `method` | `"statistics"` | CLI only: `statistics`, `detection` or `exploration`. Over the API it is set by the endpoint. |
| `query.pattern` | `""` | The pattern. Required. |
| `query.explore_mode` | `"accurate"` | Exploration only: `accurate`, `fast` or `hybrid`. |
| `query.explore_k` | `10` | Exploration only: number of candidates evaluated accurately in `hybrid` mode (`0` = fast only). |
| `support_threshold` | `0.0` | Minimum support for a result to be returned (see each query type). |

=== "API body"

    ```json
    {
      "log_name": "groundtruth",
      "storage_namespace": "siesta",
      "query": {"pattern": "D A* A"},
      "support_threshold": 0.0
    }
    ```

=== "CLI file"

    ```json title="config/query.config.json"
    {
      "log_name": "groundtruth",
      "storage_namespace": "siesta",
      "method": "detection",
      "query": {"pattern": "D A* A"}
    }
    ```

    ```bash
    python3 main.py --config config/siesta.config.json executor --query_config config/query.config.json
    ```

    The result is logged as `Query result: {...}`.

The examples below use the sample log `datasets/groundtruth.csv` indexed as `groundtruth` (see the
[Quickstart](../getting-started/quickstart.md)); its 5 traces are

```text
1: D A D C
2: B B D A A D A D B
3: C E A E A
4: D B E C D D A C D
5: B A C C B B
```

## Statistics

The pattern is turned into its set of ordered activity pairs (the same pairs used for
[pruning](pattern-language.md#how-patterns-are-evaluated)), and the row of each pair is returned from
the count table.

```json
{"log_name": "groundtruth", "query": {"pattern": "D A* A"}}
```

```json
{
  "code": 200,
  "time": 0.01,
  "D,A": {"total_duration": 2.64, "total_completions": 4, "min_duration": 0.18,
          "max_duration": 1.62, "sum_squared_duration": 3.0384},
  "A,A": {"total_duration": 2.04, "total_completions": 3, "min_duration": 0.42,
          "max_duration": 1.14, "sum_squared_duration": 1.7064}
}
```

| Field | Meaning |
|---|---|
| `total_completions` | Number of indexed occurrences of the pair (pairs are formed with skip-till-next-match, see [Architecture](../concepts/architecture.md#the-indices)). |
| `total_duration`, `min_duration`, `max_duration` | Sum, minimum and maximum of the pair durations. |
| `sum_squared_duration` | Sum of squared durations, so the variance can be derived as `sum_squared/n − (total/n)²`. |

!!! warning "Duration unit"
    In the current release a pair's duration is computed as
    `(target_timestamp − source_timestamp) / 1000` while timestamps are stored in seconds, so the
    duration columns are in **thousands of seconds**: `0.54` above is 540 s (9 minutes). See
    [Known issues](../concepts/assumptions.md#known-issues-in-the-current-release).

`support_threshold` is accepted but not applied by the statistics query.

## Detection

Returns the traces that match the pattern, with the positions of the first match in each trace.

```json
{"log_name": "groundtruth", "query": {"pattern": "D A* A"}}
```

```json
{
  "code": 200,
  "total": 3,
  "detected": [
    {"trace_id": "1", "support": 0.4, "positions": [0, 1]},
    {"trace_id": "2", "support": 0.4, "positions": [2, 3]},
    {"trace_id": "4", "support": 0.4, "positions": [0, 6]}
  ],
  "time": 0.85
}
```

| Field | Meaning |
|---|---|
| `total` | Number of returned traces. |
| `detected[].trace_id` | Matching trace. |
| `detected[].positions` | Positions (0-based, in the trace) of the events of the first match. |
| `detected[].support` | As computed by the current release: number of matched positions divided by the number of traces in the log (here `2 / 5`). |
| `time` | Seconds spent in the detection. |

Traces 3 and 5 contain no `D`, so they are pruned by the pairs index before the CEP engine runs.
Only traces with at least one match are returned; the order of `detected` is not guaranteed.

More patterns on the same log:

| Pattern | Detected traces → positions |
|---|---|
| `A B` | `2 → [3, 8]`, `5 → [1, 4]` |
| `D !C A` | `1 → [0, 1]`, `2 → [2, 3]`, `4 → [4, 6]` |
| `B (C \|\| E)` | `4 → [1, 2]`, `5 → [0, 2]` |

## Exploration

Given a pattern, exploration ranks the activities that can follow it. The candidate continuations are
the targets of count-table rows whose source is the **last activity** of the pattern.

| Mode | How candidates are scored | `support` is |
|---|---|---|
| `accurate` (default) | Runs a detection for `<pattern> <candidate>` for every candidate. | Fraction of traces that match. |
| `fast` | Uses only the count table: `min(total_completions(last, candidate), upper bound)`, where the upper bound is the smallest `total_completions` among the consecutive pairs of the pattern. | A count (an estimate), not a fraction. |
| `hybrid` | Ranks candidates with `fast`, then runs `accurate` on the top `explore_k`. With `explore_k = 0` it returns the `fast` result. | Fraction of traces. |

```json
{"log_name": "groundtruth", "query": {"pattern": "D", "explore_mode": "accurate"}}
```

```json
{
  "code": 200,
  "explored": [
    {"next_activity": "A", "support": 0.6},
    {"next_activity": "D", "support": 0.6},
    {"next_activity": "B", "support": 0.4},
    {"next_activity": "C", "support": 0.4},
    {"next_activity": "E", "support": 0.2}
  ],
  "time": 2.1
}
```

For the prefix `D A`, accurate exploration on the same log gives `D: 0.6`, `C: 0.4`, `A: 0.2`,
`B: 0.2`, `E: 0.0`. Results with `support < support_threshold` are dropped.

!!! note "Example values"
    Trace ids, positions, counts and supports on this page were computed with SIESTA's own pair
    extraction and pattern-matching code on `groundtruth.csv`; `time` values are illustrative.

## Errors

An invalid configuration (for example a missing `query.pattern`) returns
`{"code": 400, "error": "Invalid query configuration: ..."}`. A syntax error in the pattern is
raised by the parser with the offending position, e.g.
`Expected 'LABEL', got 'MINUS' ('-') at position 5`.
