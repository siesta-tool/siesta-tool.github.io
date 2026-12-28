# Generating synthetic logs

The generation module (`Generation`, CLI name `generation`) writes **synthetic event logs**. It
learns them from a **reference** log, or builds them from a **specification** of activities,
structure and attributes. You control the size of the log (traces, variants, activities, trace
lengths), its timestamps and its attributes.

The generated file is stored as an **uploaded file of a new log**. You can download it, or index it
like any other upload (or at once, with `index`). Synthetic logs are useful for testing SIESTA at a
chosen scale, for sharing a log without its real activity names (`anonymize`), and for benchmarks
with known structure.

| Method & route | Description |
|---|---|
| `POST /generation/run` | Generates a log and stores it as an uploaded file of `log_name`. |
| `GET /generation/download` | Downloads an uploaded file of a log, such as a generated one: query `log_name`, `storage_namespace`, `batch` (the latest file if omitted). |

Both run as [tasks](tasks.md).

## Learn from a log

Learn from the indexed log `orders` and write 1000 new traces to `orders_synthetic`, indexed at
once:

```bash
curl -X POST http://localhost:8000/generation/run \
  -H "Content-Type: application/json" \
  -d '{
    "log_name": "orders_synthetic",
    "reference": {"log_name": "orders"},
    "num_traces": 1000,
    "seed": 42,
    "index": true
  }'

curl "http://localhost:8000/generation/download?log_name=orders_synthetic" -o orders_synthetic.csv
```

The reference can also be a log whose files were **uploaded but never indexed**. Set
`"source": "uploaded"` and give `field_mappings`, as for indexing:

```json
{
  "log_name": "sample_synthetic",
  "reference": {"log_name": "sample", "source": "uploaded", "field_mappings": {"csv": {
    "trace_id": "case", "activity": "event", "start_timestamp": "time", "attributes": ["*"]}}},
  "engine": "process_tree",
  "num_traces": 1000,
  "include_reference": true,
  "timestamps": {"mode": "range", "min_duration": 60, "max_duration": 7200}
}
```

Only aggregates of the reference are collected by Spark: activity k-grams, the directly-follows
graph, the most frequent variants, time quantiles per pair of activities, and the distribution of
each attribute. The events themselves are never collected.

## Generate from a specification

Without a reference, give a `specification`. You can give a process tree in pm4py notation, or
let SIESTA draw a random one:

```json
{
  "log_name": "claims_synthetic",
  "specification": {
    "process_tree": "->('register', X('check basic', 'check full'), +('assess', 'notify'), X('pay', 'reject'))"
  },
  "num_traces": 2000,
  "constraints": [{"template": "not_coexistence", "source": "pay", "target": "reject"}],
  "attributes": [
    {"name": "channel", "level": "trace", "values": ["web", "phone", "branch"], "weights": [6, 3, 1]},
    {"name": "resource", "cardinality": 12, "per_activity_cardinality": 3, "distribution": "zipf"},
    {"name": "amount", "type": "numeric", "level": "trace", "distribution": "lognormal",
     "mean": 900, "std": 600, "min": 10, "max": 20000, "decimals": 2}
  ],
  "timestamps": {"mode": "range", "min_duration": 300, "max_duration": 172800,
                 "start_time": "2026-01-01T08:00:00Z", "end_time": "2026-03-31T18:00:00Z"},
  "output_format": "xes"
}
```

In the tree, `->` is a sequence, `X` an exclusive choice, `+` parallel (interleaved), `O` an
inclusive choice, `*` a loop and `tau` a silent step.
A random tree uses `activities`, or `num_activities` names `activity_1`, `activity_2`, ...
(default 10). Its shape comes from `structure`, which holds the relative weights of `sequence`,
`choice`, `parallel`, `loop` and `inclusive` blocks, the probability `silent` that a choice or
loop can be skipped, and `loop_probability`:

```json
{
  "log_name": "random_synthetic",
  "specification": {"structure": {"loop": 0.2, "parallel": 0.1}},
  "num_activities": 15,
  "num_traces": 10000,
  "num_variants": 50,
  "variant_distribution": "zipf",
  "min_trace_length": 3,
  "max_trace_length": 30,
  "timestamps": {"mode": "normalized", "trace_duration": 86400}
}
```

## Settings

Give exactly one of `reference` and `specification`. Swagger lists every key with its default.

### Output

| Key | Default | Meaning |
|---|---|---|
| `log_name`, `storage_namespace` | –, `siesta` | The new log. It must not exist, and must differ from the reference. |
| `overwrite` | `false` | Delete the log first if it exists. |
| `output_format` | `csv` | `csv`, `xes` or `json` (JSON Lines). |
| `index` | `false` | Index the file at once. Otherwise it waits like an uploaded file. |
| `seed` | random | Seed of the run. The response returns it; repeat it to generate the same log. |
| `anonymize` | `false` | Reference only: replace activity names and categorical values with neutral ones. |
| `trace_id_prefix` | `syn_` | Prefix of the new trace ids, so they cannot clash with reference traces. |
| `evaluate` | `true` | Reference only: compare the new traces with the reference (see [The response](#the-response)). |
| `output_path` | – | Command line only: also copy the file to this prefix. |

### Reference

| Key | Default | Meaning |
|---|---|---|
| `log_name`, `storage_namespace` | –, `siesta` | The log to learn from. |
| `source` | `auto` | `indexed` reads the sequence table, `uploaded` parses the uploaded files, `auto` uses the sequence table if the log is indexed. |
| `batches` | all | `uploaded` only: the uploaded files to read. |
| `field_mappings`, `composite_separator` | indexing defaults, `::` | `uploaded` only: the column mapping, as in an [indexing request](../configuration/indexing.md). |
| `sampling_ratio` | `1.0` | Share of the reference traces, drawn at random, to learn from. |
| `max_traces` | – | Upper bound on the sampled reference traces. |

### Control flow

| Key | Default | Meaning |
|---|---|---|
| `engine` | `auto` | `markov`: a k-order Markov chain over activities, learnt from the reference. `process_tree`: the playout of a stochastic process tree, discovered from the reference with the Inductive Miner or taken from the specification. `variants`: resampling of the reference variants by frequency. `auto` is `markov` with a reference and `process_tree` without. |
| `markov_order` | `2` | Number of preceding activities a Markov step depends on (1 to 6). |
| `noise_threshold` | `0.0` | `process_tree` with a reference: share of infrequent directly-follows paths ignored when discovering the tree. |

With `process_tree`, the probabilities of choices and loops are estimated from activity
frequencies (reference) or drawn at random (specification).

### Size

| Key | Default | Meaning |
|---|---|---|
| `num_traces` | `1000` | Traces to generate (at most 5,000,000). |
| `include_reference` | `false` | Also write the sampled reference traces to the new log. |
| `count_reference` | `false` | With `include_reference`, `num_traces` includes the reference traces. |
| `num_variants` | – | Exact number of distinct activity sequences among the new traces. |
| `variant_distribution`, `variant_skew` | `model`, `1.0` | With `num_variants`: how often each variant occurs (`model`, `uniform` or `zipf`). |
| `num_activities` | – | With a reference: keep only its most frequent activities. Without: the number of generated activities. |
| `min_trace_length`, `max_trace_length` | – | Bounds on the number of events in a trace. |
| `constraints` | `[]` | Declare constraints that every new trace satisfies: `{"template", "source", "target", "n"}`, with the template names of the [mining module](mining.md). |
| `max_attempts` | `100` | Traces drawn per accepted trace before the constraints, lengths or variants are reported as unsatisfiable. |

Traces are drawn by rejection: a trace is kept only if it meets the length bounds and the
constraints. With `num_variants`, SIESTA first collects exactly that many distinct traces and then
spreads the traces over them. Settings that cannot be met exactly are reported in `warnings`.

The unary templates are `init`, `end`, `existence`, `absence` and `exactly` (with `n`). The binary
ones are `responded_existence`, `response`, `precedence`, `succession`, `alternate_response`,
`alternate_precedence`, `chain_response`, `chain_precedence`, `chain_succession`, `coexistence`,
`not_coexistence`, `choice`, `exclusive_choice`, `not_succession` and `not_chain_succession`.

### Timestamps

All under `timestamps`:

| Key | Default | Meaning |
|---|---|---|
| `mode` | `auto` | Time between consecutive events of a trace. `empirical`: learnt per pair of activities (reference only). `range`: within [`min_duration`, `max_duration`] seconds; a reference's durations are rescaled on a log scale. `normalized`: learnt or ranged, then scaled so that each trace lasts `trace_duration`. `fixed`: always `step`. `auto` is `empirical` with a reference and `range` without. |
| `arrival` | `auto` | Time between trace starts: `empirical` (reference only), `uniform`, or `poisson` with `mean_interarrival` seconds (default 3600). `auto` is `empirical` with a reference and `poisson` without. |
| `start_time`, `end_time` | reference's start, or today (UTC) | ISO 8601. Trace starts are spread over this interval. A time without an offset is UTC. |

### Attributes

With a reference, the learnt attributes are kept, with their distributions per activity.
`keep_attributes` selects some of them. Each entry of `attributes` overrides the learnt attribute
of the same name (only the keys it sets), or defines a new one:

| Key | Meaning |
|---|---|
| `name`, `level` | Attribute name; `trace` level gives one value per trace, repeated on its events. |
| `type` | `categorical` or `numeric`. |
| `values`, `weights` | Categorical values and their relative frequencies. |
| `cardinality` | Number of distinct values. Without `values`, the values are `<name>_1`, `<name>_2`, ... For a learnt attribute, its most frequent values are kept. |
| `distribution`, `skew` | Categorical `uniform` or `zipf`; numeric `uniform`, `normal` or `lognormal`. |
| `min`, `max`, `mean`, `std`, `decimals` | Numeric range and shape. A learnt attribute is rescaled into `min`-`max`. |
| `per_activity_cardinality` | Event attributes: each activity uses only a random subset of this many values. |
| `activities` | Event attributes: only events of these activities get the attribute. |
| `null_ratio` | Share of events (or traces) without a value. |

## The response

An abridged example:

```json
{
  "code": 200,
  "message": "...",
  "log_name": "orders_synthetic",
  "batch": "...",
  "engine": "markov",
  "seed": 42,
  "traces": 1000, "new_traces": 1000, "reference_traces": 0,
  "events": 3480, "variants": 7, "activities": 5,
  "attributes": {"channel": 2},
  "first_timestamp": "2025-01-01T09:00:00Z", "last_timestamp": "2025-03-14T11:22:05Z",
  "evaluation": {
    "activity_jsd": 0.004, "directly_follows_jsd": 0.011,
    "trace_length_ks": 0.03, "duration_ks": 0.05,
    "variant_novelty": 0.12, "variant_coverage": 1.0
  },
  "warnings": [],
  "indexed": true,
  "index_config": {"log_name": "orders_synthetic", "storage_namespace": "siesta",
                   "field_mappings": {"csv": {"...": "..."}}},
  "time": 14.2
}
```

- `batch` names the stored file, for `/generation/download` and `/indexing/batches`.
- `index_config` is the request for `/indexing/run` that indexes the file, if `index` was not set.
- `process_tree` holds the tree that generated the traces (`process_tree` engine; omitted for an
  anonymised log).
- `evaluation` compares the new traces with the reference:

| Measure | Meaning |
|---|---|
| `activity_jsd` | Jensen-Shannon divergence of activity frequencies (0 identical, 1 disjoint). |
| `directly_follows_jsd` | The same for directly-follows pairs. |
| `trace_length_ks` | Kolmogorov-Smirnov statistic of trace lengths. |
| `duration_ks` | Kolmogorov-Smirnov statistic of the times between consecutive events. |
| `variant_novelty` | Share of new traces whose variant does not occur in the reference. |
| `variant_coverage` | Share of reference variants that occur among the new traces. |

## Command line

```bash
python main.py generation --config config/siesta.config.json \
  --generation_config config/generation.config.json
```

The sample [`config/generation.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/generation.config.json)
learns 100 traces from the bundled `groundtruth` log (index it first) and indexes them as
`groundtruth_synthetic`.

!!! note "Size"
    The profile is learnt with Spark, but the new traces are drawn and written by the SIESTA
    process. A large `num_traces` therefore needs driver memory (`spark_driver_memory`) in
    proportion to the generated events.
