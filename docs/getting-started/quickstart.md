# Quickstart

This walkthrough indexes a small order log and asks questions about it. It assumes the API is
reachable at `http://localhost:8000`, as after any [installation option](installation.md).

## 1. Write a log

Any log works whose events have a **trace ID**, an **activity** and a **timestamp**. Here each
order is a trace:

```bash
cat > orders.csv <<'CSV'
order_id,event,time,channel
o1,placed,2025-01-01T09:00:00,web
o1,paid,2025-01-01T09:05:00,web
o1,shipped,2025-01-02T08:00:00,web
o2,placed,2025-01-01T10:00:00,app
o2,cancelled,2025-01-01T10:30:00,app
o3,placed,2025-01-01T11:00:00,web
o3,paid,2025-01-01T11:02:00,web
o3,packed,2025-01-01T15:00:00,web
o3,shipped,2025-01-03T09:00:00,web
CSV
```

## 2. Index it

Indexing has two steps. **Upload** stores the file as a batch of the log `orders`:

```bash
curl -X POST http://localhost:8000/indexing/upload -F log_name=orders -F log_file=@orders.csv
```

```json
{"code": 200, "message": "Indexing: File stored. Run indexing to add it to the log.", "batch": "1766072400000000000_orders.csv"}
```

**Run** indexes every batch that is waiting. Its configuration names the log and maps your columns
to SIESTA's fields:

```bash
cat > index.json <<'JSON'
{
  "log_name": "orders",
  "field_mappings": {
    "csv": {
      "trace_id": "order_id",
      "activity": "event",
      "start_timestamp": "time",
      "attributes": ["channel"]
    }
  }
}
JSON

curl -X POST http://localhost:8000/indexing/run \
  -H "Content-Type: application/json" -d @index.json
```

```json
{"code": 200, "message": "Indexing: Batch processing completed.", "batches": ["1766072400000000000_orders.csv"], "time": "8.4"}
```

SIESTA has now built the sequence table, the activity and pair indexes and the count table of
`orders` (see [Storage and files](../concepts/storage.md)). Every other request reads these tables,
not the file.

## 3. Query a pattern

Which orders were paid and then shipped **without being packed in between**?

```bash
curl -X POST http://localhost:8000/querying/detection \
  -H "Content-Type: application/json" \
  -d '{"log_name": "orders", "query": {"pattern": "paid !packed shipped"}}'
```

```json
{
  "code": 200,
  "total": 1,
  "support": 0.3333333333333333,
  "detected": [{"trace_id": "o1", "support": 0.3333333333333333, "positions": [1, 2]}],
  "time": 0.9
}
```

The answer is `o1`, with the positions of the matching events (counted from 0). `support` is the
fraction of traces that match, here 1 of 3; with `"support_threshold": 0.5` this pattern would
return no traces. Some more patterns on the same log:

| Pattern | Matches traces where | Here |
|---|---|---|
| `placed shipped` | `shipped` comes after `placed`, with anything in between | `o1`, `o3` |
| `placed paid packed* shipped` | `packed` may occur any number of times, or not at all (`+` one or more) | `o1`, `o3` |
| `placed (cancelled \|\| shipped)` | either activity follows | `o1`, `o2`, `o3` |
| `paid !packed shipped` | `packed` does not occur between the two | `o1` |
| `placed[channel="web"] shipped` | the `placed` event has that attribute value | `o1`, `o3` |
| `placed[position=$1] shipped[position=$1+2]` | `shipped` is exactly two positions after `placed` | `o1` |

The full syntax is in the [pattern language](../usage/pattern-language.md) reference; statistics
and exploration queries are described in [Querying](../usage/querying.md).

## 4. Mine constraints

```bash
curl -X POST http://localhost:8000/mining/run \
  -H "Content-Type: application/json" \
  -d '{
    "log_name": "orders",
    "categories": ["ordered"],
    "support_threshold": 0.6,
    "confidence_threshold": 0.9
  }'
```

Among the rules it returns is `response(paid, shipped)`: every paid order is later shipped.

```json
{"code": 200, "time": 21.7, "mined": [
  {"category": "ordered", "template": "response", "source": "paid", "target": "shipped", "occurrences": "",
   "support": "0.6666666666666666", "confidence": "1.0", "interest": "1.5"},
  ...
]}
```

See [Mining Declare constraints](../usage/mining.md) for the templates and metrics.

## 5. Analyse and model

```bash
# The two slowest transitions
curl -X POST http://localhost:8000/analyser/bottlenecks \
  -H "Content-Type: application/json" \
  -d '{"log_name": "orders", "top_k": 2}'

# A process model as an image ("model" returns the BPMN file, "html" an interactive graph)
curl -X POST http://localhost:8000/analyser/bpmn \
  -H "Content-Type: application/json" \
  -d '{"log_name": "orders", "output_format": "png"}' -o orders.png
```

The bottleneck analysis ranks `packed → shipped` (1.8 days) before `paid → shipped` (22.9 hours).
All analyses are listed in [Process analysis](../usage/analyser.md).

## 6. Follow and cancel requests

Almost every request runs as a **task**. Its pid is in the `X-Siesta-PID` header, which arrives at
once; the result follows on the same connection. The task does not need that connection: if it
breaks, the work continues and the result can be retrieved later.

```bash
# -i shows the header. Press Ctrl+C before the result arrives
curl -i -X POST http://localhost:8000/mining/run \
  -H "Content-Type: application/json" -d '{"log_name": "orders"}'

curl "http://localhost:8000/tasks/list"                     # all tasks: pid, endpoint, parameters, state
curl "http://localhost:8000/tasks/inspect?pid=<pid>"        # one of them
curl "http://localhost:8000/tasks/retrieve?pid=<pid>"       # its result; add &wait=true to wait for it
curl "http://localhost:8000/tasks/logs?pid=<pid>"           # what it has logged so far
curl -X POST "http://localhost:8000/tasks/cancel?pid=<pid>"
```

!!! warning "Check `code`, not the HTTP status"
    Because the header is sent before the outcome is known, the HTTP status of a task's own
    response is always 200. To see whether it failed, check `code` in the body or `state` in
    `/tasks/inspect`. See [Tasks](../usage/tasks.md).

## 7. Add events later

To add events, upload a file that contains **only the new ones** with the same `log_name`, and run
indexing again. A run indexes every file uploaded since the last one, oldest first, and new events
of existing traces continue after their stored ones.

!!! note
    Uploading the same events again stores them twice. To start over, upload with
    `-F clear_existing=true`, which first deletes everything stored for the log.

## 8. The same from the command line

Each module also runs as a one-off job. The module name comes first, then its configuration file:

```bash
python main.py indexing --config config/siesta.config.json --indexing_config config/index.config.json
python main.py querying --config config/siesta.config.json --querying_config config/query.config.json
```

The sample files index and query the bundled log `datasets/groundtruth.csv`, which the
[Usage](../usage/index.md) pages use for their examples. These runs are recorded as tasks too:
`python main.py tasks --config config/siesta.config.json --list` shows them next to those of the API.

## Next steps

- **Generate a synthetic log** from `orders`, e.g. to test at a larger scale:

    ```bash
    curl -X POST http://localhost:8000/generation/run -H "Content-Type: application/json" \
      -d '{"log_name": "orders_synthetic", "reference": {"log_name": "orders"}, "num_traces": 1000, "index": true}'
    ```

    See [Generating synthetic logs](../usage/generation.md).

- **Automate**: chain mining, queries and analyses into a [pipeline](../usage/pipelines.md) that
  runs on a schedule or when new events arrive, and alerts a webhook when a condition holds.
- **Use the browser**: the [web UI](ui.md) does all of the above, and has a visual pipeline editor.
