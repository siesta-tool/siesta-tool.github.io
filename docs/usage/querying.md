# Querying

The querying module (`Querying`, CLI name `querying`) answers three kinds of questions about an
indexed log:

| Query | Endpoint | Answers | Reads |
|---|---|---|---|
| [Statistics](#statistics) | `POST /querying/statistics` | How often, and how far apart, do the pattern's activity pairs occur? | `count_table` |
| [Detection](#detection) | `POST /querying/detection` | Which traces contain the pattern, and where? | `pairs_index`, `metadata_table` |
| [Exploration](#exploration) | `POST /querying/exploration` | Which activity most likely continues the pattern? | `count_table`, then detection |

Patterns are written in the [pattern language](pattern-language.md). The examples use the
[example log](index.md#the-example-log) `groundtruth`.

## Query configuration

| Key | Default | Description |
|---|---|---|
| `log_name` | `"example_log"` | Indexed log to query. |
| `storage_namespace` | `"siesta"` | Its namespace. |
| `query.pattern` | `""` | The pattern. Required. |
| `query.explore_mode` | `"accurate"` | Exploration only: `accurate`, `fast` or `hybrid`. |
| `query.explore_k` | `10` | Exploration only: candidates evaluated exactly in `hybrid` mode (`0` = fast only). |
| `support_threshold` | `0.0` | Minimum support of a result (see each query type). |
| `method` | `"statistics"` | Command line only: `statistics`, `detection` or `exploration`. Over the API the endpoint decides. |

=== "API body"

    ```json
    {
      "log_name": "groundtruth",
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
    python main.py querying --config config/siesta.config.json --querying_config config/query.config.json
    ```

    The result is logged as `Query result: {...}` and kept with the run's [task](tasks.md).

## Detection

Returns the traces that match the pattern, with the positions of the events of the first match in
each trace.

```json
{"log_name": "groundtruth", "query": {"pattern": "D A* A"}}
```

```json
{
  "code": 200,
  "total": 3,
  "support": 0.6,
  "detected": [
    {"trace_id": "1", "support": 0.6, "positions": [0, 1]},
    {"trace_id": "2", "support": 0.6, "positions": [2, 3]},
    {"trace_id": "4", "support": 0.6, "positions": [0, 6]}
  ],
  "time": 0.85
}
```

| Field | Meaning |
|---|---|
| `total` | Number of returned traces. |
| `support` | Fraction of the log's traces that match the pattern (here 3 of 5). Repeated in each entry of `detected`. |
| `detected[].trace_id` | A matching trace. |
| `detected[].positions` | Positions (0-based) of the events of the first match, one per matched event; each iteration of a Kleene element is listed. |
| `time` | Seconds spent in the detection. |

`support_threshold` applies to the pattern as a whole: if `support` is below it, `detected` is
empty (here, with `0.7`, the response is `{"total": 0, "support": 0.6, "detected": []}`). Traces 3
and 5 contain no `D`, so they are pruned by the pairs index before the CEP engine runs. The order
of `detected` is not guaranteed.

More patterns on the same log:

| Pattern | Detected traces → positions | `support` |
|---|---|---|
| `A B` | `2 → [3, 8]`, `5 → [1, 4]` | 0.4 |
| `D !C A` | `1 → [0, 1]`, `2 → [2, 3]`, `4 → [4, 6]` | 0.6 |
| `B (C \|\| E)` | `4 → [1, 2]`, `5 → [0, 2]` | 0.4 |
| `A+ D` | `1 → [1, 2]`, `2 → [3, 4, 5]`, `4 → [6, 8]` | 0.6 |

## Statistics

The pattern is turned into its set of ordered activity pairs (the same pairs used for
[pruning](pattern-language.md#how-patterns-are-evaluated)), and the row of each pair is returned
from the count table.

```json
{"log_name": "groundtruth", "query": {"pattern": "D A* A"}}
```

```json
{
  "code": 200,
  "time": 0.01,
  "D,A": {"total_duration": 2640.0, "total_completions": 4, "min_duration": 180.0,
          "max_duration": 1620.0, "sum_squared_duration": 3038400.0},
  "A,A": {"total_duration": 2040.0, "total_completions": 3, "min_duration": 420.0,
          "max_duration": 1140.0, "sum_squared_duration": 1706400.0}
}
```

| Field | Meaning |
|---|---|
| `total_completions` | Number of indexed occurrences of the pair (pairs are formed with skip-till-next-match, see [Architecture](../concepts/architecture.md#the-indexes)). |
| `total_duration`, `min_duration`, `max_duration` | Sum, minimum and maximum of the pair durations, in **seconds**. |
| `sum_squared_duration` | Sum of squared durations, so the variance can be derived as `sum_squared/n − (total/n)²`. |

Here `D → A` occurs 4 times, on average 660 s (11 minutes) apart. The statistics query does not
apply `support_threshold`.

## Exploration

Given a pattern, exploration ranks the activities that can follow it. The candidates are the
targets of the count-table rows whose source is the **last activity** of the pattern.

| Mode | How candidates are scored | `support` is |
|---|---|---|
| `accurate` (default) | Runs a detection of `<pattern> <candidate>` for every candidate. | The fraction of traces that match. |
| `fast` | Uses only the count table: `min(total_completions(last, candidate), bound) / traces`, where `bound` caps the traces that can match the pattern by its rarest required pair. | An upper bound on the fraction; the exact one is never higher. |
| `hybrid` | Ranks candidates with `fast`, then runs `accurate` on the top `explore_k`. With `explore_k = 0` it returns the `fast` result. | The fraction of traces that match. |

=== "accurate"

    ```json
    {"log_name": "groundtruth", "query": {"pattern": "D", "explore_mode": "accurate"}}
    ```

    ```json
    {"code": 200, "explored": [
      {"next_activity": "D", "support": 0.6}, {"next_activity": "A", "support": 0.6},
      {"next_activity": "B", "support": 0.4}, {"next_activity": "C", "support": 0.4},
      {"next_activity": "E", "support": 0.2}], "time": 2.1}
    ```

=== "fast"

    ```json
    {"log_name": "groundtruth", "query": {"pattern": "D", "explore_mode": "fast"}}
    ```

    ```json
    {"code": 200, "explored": [
      {"next_activity": "D", "support": 1.0}, {"next_activity": "A", "support": 0.8},
      {"next_activity": "C", "support": 0.6}, {"next_activity": "B", "support": 0.4},
      {"next_activity": "E", "support": 0.2}], "time": 0.2}
    ```

=== "hybrid"

    ```json
    {"log_name": "groundtruth", "query": {"pattern": "D", "explore_mode": "hybrid", "explore_k": 2}}
    ```

    ```json
    {"code": 200, "explored": [
      {"next_activity": "D", "support": 0.6}, {"next_activity": "A", "support": 0.6}], "time": 0.9}
    ```

For the prefix `D A`, accurate exploration gives `D: 0.6`, `C: 0.4`, `A: 0.2`, `B: 0.2`, `E: 0.0`.
Results with `support < support_threshold` are dropped. The cost of accurate exploration grows with
the number of distinct successors of the last activity; `hybrid` bounds it.

## Errors

An invalid configuration returns `{"code": 400, "message": "Invalid query configuration: ..."}`. A
syntax error in the pattern names the offending position, e.g.
`Expected 'LABEL', got 'MINUS' ('-') at position 5`, and the task is recorded as `failed`.
