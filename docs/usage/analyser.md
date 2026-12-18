# Process analysis

The analyser module (`Analyser`, CLI name `analyser`) runs process-mining analyses directly on the
indexed sequence table, with Spark doing the heavy lifting. Every analysis is one endpoint
`POST /analyser/<method>`; on the command line the same name goes into the `method` key of the
analyser configuration.

| Method | Purpose | Config schema |
|---|---|---|
| `directly_follows` | Directly-follows pairs with support and duration statistics | [DirectlyFollows](#directly_follows) |
| `loop_detection` | Self-loops, non-self-loops and repeated patterns | [LoopDetection](#loop_detection) |
| `durations` | Duration statistics per activity or per group | [Durations](#durations) |
| `bottlenecks` | Common activity pairs that take unusually long | [Bottlenecks](#bottlenecks) |
| `attribute_deviations` | Anomalous attribute values (5-step pipeline) | [AttributeDeviations](#attribute_deviations) |
| `temporal_deviations` | Duration-based rules that discriminate groups of traces | [TemporalDeviations](#temporal_deviations) |
| `ngrams` | Compare n-gram frequencies between two trace groups | [Comparison](#group-comparison-ngrams-rare_rules-targeted_rules) |
| `rare_rules` | Directly-follows rules that are rare overall but appear in target traces | [Comparison](#group-comparison-ngrams-rare_rules-targeted_rules) |
| `targeted_rules` | Directly-follows rules characteristic of a target group | [Comparison](#group-comparison-ngrams-rare_rules-targeted_rules) |
| `dfg_model` | Directly-follows graph model | [ProcessModel](#process-models-dfg_model-bpmn-petri_net) |
| `bpmn` | BPMN model (pm4py Inductive Miner on a Spark-computed DFG) | [ProcessModel](#process-models-dfg_model-bpmn-petri_net) |
| `petri_net` | Petri net (pm4py Inductive Miner on a Spark-computed DFG) | [ProcessModel](#process-models-dfg_model-bpmn-petri_net) |

All schemas share `log_name` (required), `storage_namespace` (default `"siesta"`), `output_path`
and, except the comparison methods, `min_timestamp`: an ISO-8601 lower bound on event timestamps
(e.g. `"2024-01-15T10:30:45.123Z"`). The log must already be indexed, otherwise the request fails
with `Log '<name>' does not exist in storage. Run indexing first.`

!!! tip "Interactive schemas"
    Swagger, at `http://<host>:8000/docs`, lists every field of every analyser endpoint with an
    example request.

## Responses and files

Every method runs as a [task](tasks.md) and writes its result to `output/results/<pid>/`, where
it stays as long as the task is kept. `output_path` only names that file (its directory part is
ignored); by default it is named after the log.

| Method returns | Over the API | On the command line |
|---|---|---|
| a table (`directly_follows`, `durations`, `bottlenecks`, `temporal_deviations`, `ngrams`, `rare_rules`, `targeted_rules`) | `{"code": 200, "data": [rows]}`, or the CSV file with `"return_csv": true` | the CSV file |
| a JSON document (`loop_detection`, `attribute_deviations` with `output_format: "json"`) | the JSON body | a `.json` file |
| a file (`attribute_deviations` as `csv`/`html`, `dfg_model`, `bpmn`, `petri_net`) | the file itself, with a matching media type | the file |

On the command line, the file is also copied to `<output_path>_<timestamp>.<ext>`, which is never
deleted. Use `curl -o <file>` to save file responses.

## `directly_follows`

| Key | Default | Description |
|---|---|---|
| `end_time` | `null` | Attribute holding the event end time. If set, duration = `end_time − start`; otherwise duration = next start − start (transition time). |
| `support_threshold` | `null` | Keep pairs with support ≥ threshold (`null` = all). |
| `filter_out` | `false` | Keep pairs with support ≤ threshold instead. |
| `include_traces` | `false` | Add a `trace_ids` column. |
| `return_csv` | `false` | Return a CSV file instead of JSON. |

Support is the fraction of traces in which `A` is directly followed by `B`; durations are in seconds.

```json
{"log_name": "groundtruth", "support_threshold": 0.2}
```

## `loop_detection`

Finds **self-loops** (`A A`), **non-self-loops** (minimal cycles `A … A` without `A` in the body)
and **repeated patterns** (contiguous blocks of 2..`max_pattern_length` activities recurring at
least twice, non-overlapping, in a group; only maximal patterns are reported). The response has
`self_loops`, `non_self_loops` and `repeated_patterns` arrays.

| Key | Default | Description |
|---|---|---|
| `grouping_key` | `null` | Attribute key(s) to group events by; `null` = trace. |
| `grouping_value` | `null` | Restrict to groups with these key value(s). |
| `support_threshold`, `filter_out` | `null`, `false` | Support filter (fraction of groups). |
| `top_k` | `null` | Keep the k most supported loops. |
| `trace_based` | `false` | Add the trace ids per loop (only when grouping by trace). |
| `max_pattern_length` | `8` | Longest repeated block, or `"auto"` = clamp(round(avg group length / 2), 2, 8). |
| `include_repeats` | `true` | Search for repeated patterns. |
| `with_time_stats` | `true` | Occurrence count, events and time consumed per pattern (absolute and as a share of the group). |
| `with_distribution` | `false` | Also the spread (min/p10/…/max/stddev) of per-trace time consumed. |

```json title="config/analyser.config.json (CLI)"
{
  "log_name": "groundtruth",
  "storage_namespace": "siesta",
  "method": "loop_detection",
  "support_threshold": null,
  "top_k": null,
  "trace_based": false,
  "output_path": "output/groundtruth"
}
```

```json title="Response (abridged)"
{"code": 200, "total_groups": 5, "grouping_key": "trace_id",
 "self_loops": [
   {"pattern": "B", "support": 0.4, "group_count": 2, "avg_occurrences": 1.0,
    "avg_events_consumed": 2.0, "avg_time_consumed_sec": 240.0, "avg_time_consumed_human": "4.0m", ...},
   ...],
 "non_self_loops": [...], "repeated_patterns": [...]}
```

## `durations`

| Key | Default | Description |
|---|---|---|
| `duration_mode` | `"activity"` | `activity`: avg/min/max per activity type; `group`: total duration per group instance (e.g. per trace). |
| `end_time` | `null` | End-time attribute. Without it, activity mode uses transition time and group mode uses last start − first start. |
| `grouping_key`, `grouping_value` | `null` | Group definition (default: trace). |
| `per_group` | `false` | Activity mode: one row per (group, activity). |
| `return_csv` | `false` | Return CSV instead of JSON. |

## `bottlenecks`

A pair is flagged `is_bottleneck` when (1) its support (fraction of groups containing it) is at least
`support_threshold`, and (2) its average duration exceeds `mean + sigma_multiplier · stddev`
computed over the pairs that passed (1). The response includes the computed
`bottleneck_cutoff_sec`.

| Key | Default | Description |
|---|---|---|
| `end_time` | `null` | End-time attribute (otherwise transition time). |
| `grouping_key`, `grouping_value` | `null` | What counts as "adjacent" events (default: trace). |
| `support_threshold` | `0.0` | Minimum support for a pair to be kept. |
| `sigma_multiplier` | `3.0` | Standard deviations above the mean for `is_bottleneck`. |
| `zscore_threshold` | `3.5` | Robust (MAD) z-score for an independent anomaly flag. |
| `order_by` | `"impact_score"` | `impact_score`, `avg_duration_sec` or `median_duration_sec`. |
| `top_k` | `null` | Keep the first k pairs by `order_by`. |
| `return_csv` | `false` | Return CSV instead of JSON. |

```json
{"log_name": "orders", "top_k": 2}
```

On the [Quickstart](../getting-started/quickstart.md) log this ranks `packed → shipped`
(`avg_duration_sec` 151200, `avg_duration_human` "1.8d") before `paid → shipped` (82500, "22.9h").
Each row also has median, minimum and maximum durations, `occurrence_count`, `support`, `zscore`,
`impact_score`, `flagged`, `bottleneck_cutoff_sec` and `is_bottleneck`.

## `attribute_deviations`

Flags anomalous attribute values in five steps (all enabled by default):

0. value frequency — globally rare values, or values unusually frequent within one trace;
1. activity × attribute — anomalous values within an activity type (surprise score for categorical,
   MAD z-score for numeric attributes);
2. the same, conditioned on the relative position in the trace (`n_buckets` buckets);
3. the same, conditioned on the `ngram_n` activities ending at the event;
4. rare value transitions within a trace (categorical attributes).

| Key | Default | Description |
|---|---|---|
| `steps` | `[0, 1, 2, 3, 4]` | Steps to run. |
| `excluded_attributes` | `null` | Attributes to skip (timestamp-like keys are skipped automatically). |
| `surprise_threshold` | `4.0` | Threshold for categorical attributes (−log₂ score; 4.0 ≈ support ≤ 6.25 %). |
| `zscore_threshold` | `3.5` | Threshold for numeric attributes (robust z-score). |
| `ngram_n` | `2` | N-gram length for step 3. |
| `min_group_size` | `5` | Minimum observations to score a group in steps 3–4. |
| `n_buckets` | `5` | Position buckets for step 2. |
| `support_threshold`, `filter_out` | `null`, `false` | Filter by the inter-trace support of the flagged value. |
| `on_rare` | `null` | If set (0–1), first mine ordered constraints and analyse only traces violating a constraint with support ≥ `on_rare`. |
| `output_format` | `"json"` | `json`, `csv` or `html`. |

## `temporal_deviations`

Finds duration thresholds on activity pairs that discriminate between groups of traces — for example
that applications where a manual review and a credit reassessment happen within five minutes of each
other are more often rejected.

| Key | Default | Description |
|---|---|---|
| `separating_key` | `"activity"` | Column or attribute used to label traces. |
| `separating_groups` | `[]` | Group definitions, e.g. `[["rejected"]]`: traces with a listed value (label 1) vs. all others (label 0). |
| `activity_pairs` | `null` | Explicit `[source, target]` pairs; `null` = the `max_auto_pairs` most frequent pairs. |
| `max_auto_pairs` | `50` | Cap on auto-derived pairs. |
| `min_group_size` | `5` | Minimum `count_1 + count_0` to keep a result. |
| `top_k_per_pair` | `null` | Keep the k best thresholds per pair (by absolute balance). |
| `return_csv` | `false` | Return CSV instead of JSON. |

## Group comparison: `ngrams`, `rare_rules`, `targeted_rules`

Traces are split into two groups with `separating_key` / `separating_groups` (e.g.
`[["fail", "error"]]` puts traces having one of these values in one group and all other traces in
the other), and the groups are compared.

| Key | Default | Description |
|---|---|---|
| `separating_key` | `"activity"` | Column or attribute used to label traces. |
| `separating_groups` | `[]` | Group definitions. |
| `method_params` | `{"n": 2}` | `ngrams`: `n` (gram length), `vis` (HTML network). `targeted_rules`: `target_label` (default 1), `filtering_support` (default 1). |
| `support_threshold` | `0.0` | `ngrams`: minimum support; `rare_rules`: global-support ceiling that defines "rare" (example 0.1); `targeted_rules`: minimum fraction of target-group traces a rule must cover (example 0.8). |

```json title="config/compare.config.json"
{
  "log_name": "example_log",
  "storage_namespace": "siesta",
  "separating_groups": [["fail_1", "fail_2"]]
}
```

## Process models: `dfg_model`, `bpmn`, `petri_net`

The directly-follows graph is computed with a distributed Spark aggregation (no full-log
materialisation); `bpmn` and `petri_net` feed it to pm4py's Inductive Miner.

| Key | Default | Description |
|---|---|---|
| `end_time` | `null` | End-time attribute; if set, average activity durations annotate the visualisation. |
| `noise_threshold` | `0.0` | Fraction of infrequent DFG paths pruned before discovery. |
| `output_format` | `"model"` | `model` (native file: `.xml` for DFG, `.bpmn`, `.pnml`), `png` (process map), or `html` (interactive graph). |

```bash
curl -X POST http://localhost:8000/analyser/bpmn \
  -H 'Content-Type: application/json' \
  -d '{"log_name": "groundtruth", "output_format": "png"}' --output groundtruth-bpmn.png
```
