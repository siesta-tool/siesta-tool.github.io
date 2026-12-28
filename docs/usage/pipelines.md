# Pipelines and the watchdog

A **pipeline** chains SIESTA's methods into one graph that runs as a single [task](tasks.md). The
pipelines module (`Pipelines`, CLI name `pipelines`) stores pipelines, validates them and runs
them. Its **watchdog** starts them without a request: on a schedule, when new events are indexed,
or when another pipeline finishes. Conditions in a pipeline raise **alerts**, which can go to a
webhook or a Kafka topic.

Use it to keep an eye on a log that keeps growing, for example: mine the new traces every hour,
check for bottlenecks, and post an alert when one appears.

## A pipeline at a glance

A pipeline is a directed acyclic graph of **nodes**. Each node applies one operator from a fixed
catalog:

| Category | Operators | Does |
|---|---|---|
| Source | `source.log` | Names an indexed log. Every method takes its `log` from a source. |
| Query | `query.detection`, `query.exploration`, `query.statistics` | The [querying](querying.md) endpoints. |
| Mining | `mining.run` | Incremental [Declare mining](mining.md), as `/mining/run`. |
| Analyser | `analyser.<method>`: all twelve [analyser](analyser.md) methods | The analyses, group comparisons and model discovery. |
| Condition | `condition.threshold`, `condition.change` | Check a result and raise an alert. |
| Sink | `sink.result`, `sink.webhook`, `sink.kafka` | Name results of the run, or send them elsewhere. |

Every method works on the **stored log**, as its endpoint does, and computes exactly what its
endpoint computes. Nodes are connected by **edges**, of three kinds:

| Edge | Written as | Means |
|---|---|---|
| data | `{"from": "bn.table", "to": "slow.input"}` | A result goes into an input of another node, e.g. a condition or a sink. |
| binding | `{"from": "bn.table", "to": "td.param:activity_pairs", "bind": {...}}` | A result sets a parameter of a later node. |
| after | `{"from": "a", "to": "b", "kind": "after"}` | `b` starts only after `a` has finished; nothing is passed. |

Nodes that do not depend on each other run in parallel.

## An example

This pipeline mines the `orders` log, finds rare rules with the mined constraints, and tests the
slowest transitions for temporal deviations. It posts an alert to a webhook when there are
bottlenecks. It runs every hour, and when 100 new events have been indexed:

```json title="watch.json"
{
  "name": "Orders watch",
  "triggers": [
    {"id": "hourly", "type": "schedule", "cron": "0 * * * *"},
    {"id": "new_events", "type": "data", "log_name": "orders", "min_new_events": 100, "debounce_seconds": 60}
  ],
  "nodes": [
    {"id": "src",  "operator": "source.log", "params": {"log_name": "orders"}},
    {"id": "mine", "operator": "mining.run", "params": {"categories": ["ordered"]}},
    {"id": "rare", "operator": "analyser.rare_rules", "params": {"support_threshold": 0.05}},
    {"id": "bn",   "operator": "analyser.bottlenecks"},
    {"id": "td",   "operator": "analyser.temporal_deviations",
     "params": {"separating_key": "channel", "separating_groups": [["web"]]}},
    {"id": "slow", "operator": "condition.threshold",
     "params": {"metric": {"agg": "count", "where": [{"column": "is_bottleneck", "op": "eq", "value": true}]},
                "op": ">=", "value": 1, "severity": "warning", "message": "{value} bottleneck(s) in orders"}},
    {"id": "hook", "operator": "sink.webhook", "params": {"url": "https://example.org/hooks/siesta"}},
    {"id": "keep", "operator": "sink.result", "params": {"name": "insights"}}
  ],
  "edges": [
    {"from": "src.log", "to": "mine.log"}, {"from": "src.log", "to": "rare.log"},
    {"from": "src.log", "to": "bn.log"},   {"from": "src.log", "to": "td.log"},
    {"from": "mine.constraints", "to": "rare.constraints"},
    {"from": "bn.table", "to": "td.param:activity_pairs",
     "bind": {"as": "pairs", "columns": ["source", "target"], "order_by": "impact_score", "limit": 10}},
    {"from": "bn.table", "to": "slow.input"}, {"from": "slow.alert", "to": "hook.input"},
    {"from": "rare.table", "to": "keep.input"}, {"from": "td.table", "to": "keep.input"}
  ]
}
```

```mermaid
flowchart LR
    src[src<br/>source.log] --> mine[mine<br/>mining.run]
    src --> rare[rare<br/>rare_rules]
    src --> bn[bn<br/>bottlenecks]
    src --> td[td<br/>temporal_deviations]
    mine -- constraints --> rare
    bn -. "binding: activity_pairs" .-> td
    bn --> slow{slow<br/>threshold}
    slow -- alert --> hook[/hook<br/>webhook/]
    rare --> keep[/keep<br/>result/]
    td --> keep
```

```bash
curl -X POST http://localhost:8000/pipelines/validate -H "Content-Type: application/json" -d @watch.json
curl -X POST http://localhost:8000/pipelines/create   -H "Content-Type: application/json" -d @watch.json
curl -X POST http://localhost:8000/pipelines/run      -H "Content-Type: application/json" -d '{"pipeline_id": "<id>"}'
```

`create` returns the pipeline with its `id` and `version`. From then on, the watchdog starts it on
its triggers. `run` starts it at once, as a task, and returns the state of every node when it ends.

## Endpoints

| Method & route | Parameters | Description |
|---|---|---|
| `GET /pipelines/operators` | – | The catalog: each operator's inputs, outputs, parameters (as JSON Schema) and the parameters that can be bound. |
| `POST /pipelines/validate` | JSON definition; query `pipeline_id` (optional) | Checks a definition without storing it. |
| `POST /pipelines/create` | JSON definition | Stores a pipeline. |
| `PUT /pipelines/update` | JSON definition; query `pipeline_id`, `version` | Replaces a pipeline. Refused with 409 if it changed since `version` (from `inspect`). |
| `POST /pipelines/set_enabled` | query `pipeline_id`, `enabled` | Turns the triggers of a pipeline on or off. |
| `DELETE /pipelines/delete` | query `pipeline_id` | Deletes a pipeline. |
| `GET /pipelines/list` | – | Stored pipelines. |
| `GET /pipelines/inspect` | query `pipeline_id` | One stored pipeline. |
| `POST /pipelines/run` | JSON `{"pipeline_id": ...}` or `{"spec": {...}}` | Runs a stored pipeline, or a definition as is, as one task. |
| `GET /pipelines/runs` | query `pipeline_id` (optional) | Past runs. |
| `GET /pipelines/run_status` | query `pid` | The state of each node of a run, live. |
| `GET /pipelines/output` | query `pid`, `node`, `port`, `file`, `as_json` | One output of one node of a run (CSV, PNG, HTML, JSON or model file). |
| `GET /pipelines/alerts` | query `pipeline_id`, `state` (`open`, `acknowledged`), `since` | Alerts raised by conditions. |
| `POST /pipelines/acknowledge_alert` | query `alert_id` | Closes an alert. |
| `GET /pipelines/watchdog` | – | Whether the watchdog runs, in which process, and when each trigger fires next. |

Only `run` is a task; the other endpoints answer directly. `run` is cancelled like any task, with
`/tasks/cancel`, and its progress is also in its [task log](tasks.md#task-logs).

## The definition

| Key | Default | Meaning |
|---|---|---|
| `name`, `description` | – | Shown in lists and alerts. |
| `enabled` | `true` | Whether the watchdog starts the pipeline on its triggers. |
| `concurrency` | `skip` | When a trigger fires while a run is active: `skip` it, or `queue` one run. |
| `max_parallel` | `4` | Nodes run at once (1 to 32). The system setting `pipeline_max_parallel_nodes` also caps it. |
| `triggers` | `[]` | See [Triggers](#triggers). |
| `nodes` | `[]` | At most 50. Each has `id`, `operator`, `params`, and optionally `label`, `on_error`, `on_empty_binding`. |
| `edges` | `[]` | `from`, `to`, and `kind` or `bind`. |
| `ui` | `{}` | Stored as given, also on each node: layout data for a visual editor. |

A node's `params` are the keys of the matching endpoint's request, except `log_name` and
`storage_namespace`, which come from its `log` input. `GET /pipelines/operators` gives each
operator's parameters as JSON Schema.

### Validation

`validate` reports each problem with the node, edge, trigger or parameter it concerns, as `errors`
and `warnings`. Its `plan` groups the nodes into stages; the nodes of a stage run in parallel.
`create`, `update` and `run` apply the same checks and refuse an invalid definition (`create` and
`update` with HTTP 400, the problems in `details`). Only sound pipelines are accepted, for example:

- the graph has no cycles, and pipeline triggers do not form one either;
- there is a `source.log`, and every method gets a log;
- each input takes a result of the right type (`log`, `table`, `json`, `traces`, `constraints`,
  `model` or `alerts`);
- a bound parameter can be bound, and accepts the shape it gets;
- `rare.constraints` comes from a mining step of the same log that mines the `ordered` category;
- a log is mined by at most one node.

Warnings point out pipelines that are valid but probably not meant that way: no sink or condition,
a parameter that is both set and bound, a data trigger on a log the pipeline does not analyse.

### Bindings

A binding turns a result into a parameter value. The rows of a table are filtered (`where`),
ordered (`order_by`, `descending`), cut (`limit`), and `columns` selects the columns. `as` then
gives the shape:

| `as` | Gives | Example parameter |
|---|---|---|
| `list` | The values of one column, without duplicates. | `excluded_attributes`, `separating_groups` |
| `pairs` | Two columns as `[[a, b], ...]`. | `activity_pairs` of `temporal_deviations` |
| `value` | One value: `agg` (`first`, `count`, `sum`, `avg`, `min`, `max`) of one column, or the value at `path` of a JSON result. | `support_threshold`, `top_k` |
| `rows` | The rows, as objects. | – |
| `format` | A string from `template`, with `{value}` or `{values}` (joined by `separator`). | `query.pattern` |
| `trace_group` | The traces of a detection, as the target group of a comparison. | `separating_groups` of `ngrams`, `rare_rules` |

If a binding gives no value, the node is skipped (`"on_empty_binding": "skip"`, the default), or
runs with its static or default value (`"use_default"`).

### Conditions and alerts

A condition checks its input and **fires** when the check holds. It has two outputs: `alert`, the
alert it raised, and `pass`, its input, produced only when it fired. Nodes after an output that was
not produced are skipped, so a condition can gate a branch, e.g. call a webhook only when a
bottleneck appears.

- `condition.threshold` compares a `metric` with `value` using `op` (`>`, `>=`, `<`, `<=`, `==`,
  `!=`). The metric is `agg` of `column` over the rows that match `where` (`count` counts them), the
  value at `path` of a JSON result, or the number of traces.
- `condition.change` compares its input with the same node's input in the last successful run. In
  `rows` mode it fires on rows that appear or disappear (`key_columns`, `fire_on`: `new`, `removed`
  or `any`), e.g. a new bottleneck pair. In `metric` mode it fires on a relative change of at least
  `delta_pct` percent (`direction`: `increase`, `decrease` or `any`).

Both take `severity` (`info`, `warning`, `critical`), a `message` with placeholders such as
`{value}`, and `sample_rows`, the rows of the input copied into the alert. A threshold alerts when
the condition starts to hold (`"notify": "on_change"`, the default) or on every run
(`"every_run"`).

While an alert is open, a new alert of the same node increases its `occurrences` instead of
creating another one. Acknowledging closes it; the next one is new. The latest `alert_history`
alerts are kept.

### Sinks

| Sink | Does |
|---|---|
| `sink.result` | Names its inputs as result files of the run, listed in the run's `outputs` (`name`). |
| `sink.webhook` | POSTs `{pipeline, run, node, items: [{from, type, data, truncated}]}` to `url`, with `headers`, `max_rows` per table, `timeout_seconds` and `retries`. With `only_if_nonempty` (default), it is not called when every input is empty. |
| `sink.kafka` | Publishes one JSON message per table row, per alert and per JSON result to `topic` (`bootstrap_servers` defaults to the system's `kafka_bootstrap_servers`; `key_column`, `max_rows`). |

Every output of every node is stored with the run anyway, and can be fetched with
`/pipelines/output`; sinks are only needed to name results or deliver them. `webhook_allowed_hosts`
in the system configuration limits the hosts a webhook may call.

## Triggers

| Type | Keys | Fires |
|---|---|---|
| `schedule` | `cron` (five fields, UTC) or `interval_seconds` (at least 10) | On the schedule. A run missed while SIESTA was stopped fires once, not once per missed occurrence. |
| `data` | `log_name`, `storage_namespace`, `min_new_events` (default 1), `debounce_seconds` (default 0) | When at least `min_new_events` events have been indexed into the log since it last fired, and none for `debounce_seconds`. The events present when the trigger is first seen do not count. |
| `pipeline` | `pipeline_id`, `on` (`completed`, `failed`, `alerted`; default `["completed"]`) | When a run of the other pipeline ends in one of those states. |

Indexing in the same process notifies a data trigger at once. Events indexed by another SIESTA
process (e.g. a command-line run) are noticed by reading the log's metadata every
`watchdog_poll_seconds`.

## How a run works

- **One task.** A run counts as one task against `max_concurrent_tasks`. Inside it, a node starts
  as soon as all its predecessors have finished, on up to `max_parallel` worker threads. Cancelling
  the task cancels the Spark jobs of every node.
- **Skipped nodes.** A node is skipped if an input it needs is missing (its producer failed, was
  skipped, or did not produce that output) or if a binding gives no value.
- **Failures.** A failed node fails the run (`"on_error": "fail_run"`, the default) and the nodes
  not yet started are skipped. With `"continue"`, only the nodes that depend on it are skipped.
- **Mining stays incremental.** `mining.run` mines only the traces that received events since the
  last mining of the log, like `/mining/run`. Rule steps fed with its `constraints` read the stored
  constraints instead of mining the log again.
- **Progress.** `run_status` shows the state of each node (`pending`, `running`, `completed`,
  `failed`, `skipped`, `cancelled`) with its duration, error or reason for skipping, the values set
  by bindings, and a summary of each output. The run's files are in `output/results/<pid>/`.
- **State.** What conditions saw is committed only when a run succeeds, so `on_change` and
  `condition.change` compare with the last successful run.

## The watchdog

The watchdog runs in the API process only, never on the command line. If several SIESTA processes
share the output folder, only one of them, the leader, starts runs; the others take over if it
stops. `GET /pipelines/watchdog` shows the leader and when each trigger fires next.

Pipeline definitions, their state between runs and alerts are kept in `output/pipelines/`, so they
survive a restart.

| Setting | Default | Meaning |
|---|---|---|
| `pipelines_watchdog_enabled` | `true` | Whether the watchdog starts pipelines on their triggers. |
| `pipeline_max_parallel_nodes` | `4` | Upper bound on the nodes of one run that run at once. |
| `alert_history` | `1000` | Alerts kept. |
| `watchdog_poll_seconds` | `30` | How often the metadata of logs with data triggers is read. |
| `webhook_allowed_hosts` | `[]` | Hosts that webhooks may call; empty allows any. |

All of them apply `live`, see [Changing settings at runtime](../configuration/runtime.md).

## Command line

```bash
python main.py pipelines --config config/siesta.config.json --pipelines_config watch.json
```

This runs the definition once, as a task, and logs the state of each node. A file with only
`{"pipeline_id": "<id>"}` runs that stored pipeline instead.

!!! tip "A visual editor"
    The [web UI](../getting-started/ui.md) has a drag-and-drop pipeline editor, with live
    validation, try-outs and run tracing. It is built on `GET /pipelines/operators` and the `ui`
    field of nodes; other editors can be built the same way.
