# Mining Declare constraints

The mining module (`Mining`, CLI name `mining`) discovers
[Declare](https://doi.org/10.1007/978-3-031-08848-3_4)-style declarative constraints, the rules
that traces follow ("every *paid* is followed by *shipped*"), from an indexed log. Mining is
**incremental**: each run mines only the traces that changed since the previous run and combines
them with the per-trace results kept in storage under `declare_constraints/`. The approach is
described in the [BPM 2024 and Process Science 2025 papers](../research/publications.md).

## Templates

| Category | Templates | Parameters |
|---|---|---|
| `positional` | `init`, `end` | activity |
| `existential` | `existence`, `absence`, `exactly` | activity, `occurrences` (n) |
| `ordered` | `response`, `precedence`, `succession`, `alternate_response`, `alternate_precedence`, `chain_response`, `chain_precedence`, `chain_succession`, `not_succession`, `not_chain_succession` | source, target |
| `unordered` | `coexistence`, `choice`, `exclusive_choice` | source, target |
| `negation` | `not_coexistence` | source, target |

## Mining configuration

| Key | Default | Description |
|---|---|---|
| `log_name` | `"example_log"` | Indexed log. **Required.** |
| `storage_namespace` | `"siesta"` | Its namespace. |
| `categories` | `["*"]` | Categories to mine: any of `positional`, `existential`, `ordered`, `unordered`, `negation`, or `*` for all. |
| `support_threshold` | `0.0` | Keep constraints whose support is at least this (0 to 1). |
| `confidence_threshold` | `0.0` | Keep constraints whose confidence is at least this (constraints without a confidence pass). |
| `interest_threshold` | `0.0` | Keep constraints whose interest is at least this (constraints without an interest pass). |
| `include_trace_lists` | `false` | Add a `trace_ids` column (pipe-separated) listing the satisfying traces. |
| `force_recompute` | `false` | Mine all traces again, ignoring the previous mining state. |
| `branching_type` | `"none"` | `none`, `target` (branch over targets sharing a source) or `source` (branch over sources sharing a target). |
| `branching_policy` | `"or"` | How the trace sets of merged constraints are combined: `and`, `or`, `xor`. |
| `branching_bound` | `0` | Maximum number of activities in a branched set; `0` = stop when support would drop below the threshold. |
| `branching_approach` | `"auto"` | Greedy merge direction: `bottomup`, `topdown`, or `auto` (top-down for OR, bottom-up for AND/XOR). |
| `output_path` | log name | Base name of the result CSV (see [Output files](index.md#output-files)). |

The branching options are case-insensitive. `grouping` and `window_size` are accepted but not used
by the current miner.

## Metrics

For each constraint SIESTA reports:

- **support**: satisfying traces / all traces;
- **confidence**: for ordered, positional and existential constraints `#traces(satisfying) /
  #traces(source)`, i.e. among the traces that contain the (source) activity; for unordered ones
  the geometric mean of both directed confidences, `#traces(a,b) / sqrt(#traces(a) · #traces(b))`;
  for negations the same formulas applied to the negated events;
- **interest**: support divided by the support expected under independence (`P(a) · P(b)`, or
  `1 − P(a) · P(b)` for negations); empty for positional and existential constraints.

Branched constraints report support only.

## Branched constraints

With `branching_type` set, singular constraints that share a fixed activity are merged greedily into
one constraint whose other side is a set of activities, written `A|B|C`. For example, with
`branching_type: "target"` and `branching_policy: "or"`, `response(a, b)` and `response(a, c)` may be
merged into `response(a, b|c)`: every `a` is eventually followed by `b` or `c`. Pair categories are
branched over the selected side, existential constraints over the activity, positional ones only
under OR/XOR, and negations never. Merged singular constraints are replaced by their branched
constraint. The technique is described in the BPM 2025 Forum paper on
[branched declarative constraints](../research/publications.md).

## Running it

=== "API"

    ```bash
    curl -X POST http://localhost:8000/mining/run \
      -H 'Content-Type: application/json' \
      -d '{"log_name": "orders", "categories": ["ordered"],
           "support_threshold": 0.6, "confidence_threshold": 0.9}'
    ```

    The response is streamed as JSON while the result CSV is read:

    ```json
    {"code": 200, "time": 21.7, "mined": [
      {"category": "ordered", "template": "response", "source": "paid", "target": "shipped",
       "occurrences": "", "support": "0.6666666666666666", "confidence": "1.0", "interest": "1.5"},
      {"category": "ordered", "template": "precedence", "source": "paid", "target": "shipped",
       "occurrences": "", "support": "0.6666666666666666", "confidence": "1.0", "interest": "1.5"},
      ...
    ]}
    ```

    The CSV stays in `output/results/<pid>/<log_name>.csv` with the [task](tasks.md).

=== "CLI"

    ```json title="config/mining.config.json"
    {
      "log_name": "groundtruth",
      "storage_namespace": "siesta",
      "force_recompute": true,
      "output_path": "output/groundtruth_constraints"
    }
    ```

    ```bash
    python main.py mining --config config/siesta.config.json --mining_config config/mining.config.json
    ```

    The result CSV is kept with the run's task and, with `output_path`, also copied to
    `<output_path>_<timestamp>.csv`.

## Output columns

| Column | Content |
|---|---|
| `category` | `positional`, `existential`, `ordered`, `unordered` or `negation`. |
| `template` | Template name (see [Templates](#templates)). |
| `source` | Activation activity (or the single activity for unary templates); a branched side is written `A\|B\|C`. |
| `target` | Target activity; empty for unary templates. |
| `occurrences` | `n` for existential templates; empty otherwise. |
| `support`, `confidence`, `interest` | See [Metrics](#metrics). |
| `trace_ids` | Only with `include_trace_lists`: pipe-separated satisfying traces. |

All values are returned as strings.

## Incremental behaviour

The metadata table stores `last_mined_timestamp`, the latest event timestamp of the traces mined by
the previous run. A new run finds the traces that received events after it, mines **all events** of
those traces again (the constraints of a trace depend on all of its events), keeps the stored
constraints of the other traces, and rewrites `declare_constraints/`.

Runs on the same log wait for each other. While a run updates the stored constraints, the watermark
is cleared, so a run that fails, is [cancelled](tasks.md#cancelling) or is killed makes the next run
mine every trace again. Use `force_recompute: true` to rebuild everything on purpose.
