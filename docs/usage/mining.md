# Mining Declare constraints

The mining module (`Mining`, CLI name `miner`) discovers
[Declare](https://doi.org/10.1007/978-3-031-08848-3_4)-style declarative constraints from an
indexed log. Mining is **incremental**: each run processes the events added since the previous
run and combines them with the per-trace results kept in storage under `declare_constraints/`.
The approach is described in the [BPM 2024 and Process Science 2025 papers](../research/publications.md).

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
| `support_threshold` | `0.0` | Keep constraints whose support (fraction of traces satisfying them) is at least this. |
| `confidence_threshold` | `0.0` | Keep constraints whose confidence is at least this (constraints without a confidence pass). |
| `interest_threshold` | `0.0` | Keep constraints whose interest is at least this (constraints without an interest pass). |
| `include_trace_lists` | `false` | Add a `trace_ids` column (pipe-separated) listing the satisfying traces. |
| `force_recompute` | `false` | Re-mine all traces, ignoring the previous mining state. |
| `branching_type` | `"none"` | `none`, `target` (branch over targets sharing a source) or `source` (branch over sources sharing a target). |
| `branching_policy` | `"or"` | How the trace sets of merged constraints are combined: `and`, `or`, `xor`. |
| `branching_bound` | `0` | Maximum number of activities in a branched set; `0` = stop when support would drop below the threshold. |
| `branching_approach` | `"auto"` | Greedy merge direction: `bottomup`, `topdown`, or `auto` (top-down for OR, bottom-up for AND/XOR). |
| `output_path` | `"output/example_log"` | Prefix of the result CSV. If left at the default, `output/<log_name>` is used. A timestamp and `.csv` are appended. |

`grouping` and `window_size` appear in some examples but are not used by the current miner.

## Metrics

For each constraint SIESTA reports:

- **support** — satisfying traces / all traces;
- **confidence** — for ordered constraints `#traces(a,b) / #traces(a)`; for unordered ones the
  geometric mean of both directed confidences, `#traces(a,b) / sqrt(#traces(a) · #traces(b))`;
  for negations the same formulas applied to the negated events; empty for positional and
  existential constraints;
- **interest** — support divided by the support expected under independence
  (`P(a) · P(b)`, or `1 − P(a) · P(b)` for negations); empty for positional and existential
  constraints.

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
      -d '{"log_name": "groundtruth", "categories": ["ordered", "existential"],
           "support_threshold": 0.6, "include_trace_lists": true}'
    ```

    The response is streamed as JSON:

    ```json
    {"code": 200, "time": 14.2, "mined": [
      {"category": "...", "template": "...", "source": "...", "target": "...",
       "occurrences": "...", "support": "...", "confidence": "...", "interest": "...",
       "trace_ids": "..."},
      ...
    ]}
    ```

=== "CLI"

    ```json title="config/mining.config.json"
    {
      "log_name": "groundtruth",
      "storage_namespace": "siesta",
      "categories": ["*"],
      "support_threshold": 0.6,
      "force_recompute": true
    }
    ```

    ```bash
    python3 main.py --config config/siesta.config.json miner --mining_config config/mining.config.json
    ```

Both write the same rows to `output/<log_name>_<timestamp>.csv` on the machine running the driver.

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

The metadata table stores `last_mined_timestamp`, the largest event timestamp seen by the previous
run. A new run reads only the events with a later `start_timestamp`, updates the constraints of the
traces they belong to, combines them with the stored per-trace constraints, and overwrites
`declare_constraints/`. Use
`force_recompute: true` to rebuild everything (for example after changing the indexed data with
`clear_existing`).
