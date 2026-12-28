# Indexing event logs

The indexing module (`Indexing`, CLI name `indexing`) reads events, assigns positions and maintains
the tables every other module reads. Its request keys are listed in
[Indexing configuration](../configuration/indexing.md).

## Upload, then run

Indexing a file takes two requests:

1. **`POST /indexing/upload`** stores a file as a *batch* of a log. It does not change the log's
   indexes, and can be called at any time, also while the log is being indexed.
2. **`POST /indexing/run`** indexes every batch that is waiting for the log, **oldest first**.

=== "API"

    ```bash
    curl -X POST http://localhost:8000/indexing/upload \
      -F log_name=orders -F log_file=@orders.csv

    curl -X POST http://localhost:8000/indexing/run -H "Content-Type: application/json" -d '{
      "log_name": "orders",
      "lookback": "30d",
      "field_mappings": {"csv": {"trace_id": "order_id", "activity": "event",
                                 "start_timestamp": "time", "attributes": ["*"]}}
    }'
    ```

    ```json
    {"code": 200, "message": "Indexing: Batch processing completed.",
     "batches": ["1766072400000000000_orders.csv"], "time": "12.3"}
    ```

    `time` is the wall-clock duration in seconds. A run with no waiting batch returns
    `{"code": 400, ...}`.

=== "CLI"

    ```json title="orders.index.json"
    {
      "log_name": "orders",
      "log_path": "datasets/orders.csv",
      "lookback": "30d",
      "field_mappings": {
        "csv": {"trace_id": "order_id", "activity": "event",
                "start_timestamp": "time", "attributes": ["*"]}
      }
    }
    ```

    ```bash
    python main.py indexing --config config/siesta.config.json --indexing_config orders.index.json
    ```

    With `log_path`, the file is indexed directly. Without it, `indexing` indexes the batches
    uploaded through the API.

| Upload form field | Default | Description |
|---|---|---|
| `log_file` | – | CSV, XES or JSON file. JSON is an array of events, or one event per line. **Required.** |
| `log_name` | `"example_log"` | Name of the log. |
| `storage_namespace` | `"siesta"` | Storage namespace. |
| `clear_existing` | `false` | First delete everything stored for the log, see [Start over](#start-over). |

The response names the stored batch (`<upload time>_<file name>`), as used by the endpoints below.

## Adding events later

Indexing is incremental: to add events, upload a file that contains **only the new ones**, with the
same `log_name`, and run indexing again.

- Events of **new traces** start at position 0.
- Events of **existing traces** continue after the trace's last stored position, and pairs are
  formed between old and new events within the [lookback](../configuration/indexing.md#lookback).

!!! tip "Batches should be in time order"
    Positions of new events are appended after the stored ones, so a batch should contain events
    that happened after those already indexed for the same traces. Uploading the same events again
    stores them twice.

### Start over

To rebuild a log from scratch, upload with `-F clear_existing=true`. This first deletes everything
stored for the log: its indexes, mined constraints and all earlier files, also those not indexed
yet. A run request refuses `clear_existing` for files, because it would delete the uploaded files
as well.

## Each file all or nothing

A file is indexed **completely or not at all**. Before writing, an indexing step records the
version of each table it will change in an *indexing journal* in storage. If indexing fails, is
[cancelled](tasks.md#cancelling) or SIESTA is stopped halfway, the tables are restored to those
versions, at once or at the start of the next run: just run indexing again. A file that fails keeps
waiting, together with the files after it; the files indexed before it stay indexed.

| Method & route | Parameters | Description |
|---|---|---|
| `GET /indexing/batches` | query: `log_name`, `storage_namespace` | The files that are waiting, in the order they will be indexed, with their upload time. Answers directly, without a task. |
| `DELETE /indexing/delete_batch` | query: `batch`, `log_name`, `storage_namespace` | Removes a waiting file, e.g. one that cannot be parsed. Any partial indexing of it is undone first. |

```bash
curl "http://localhost:8000/indexing/batches?log_name=orders"
curl -X DELETE "http://localhost:8000/indexing/delete_batch?log_name=orders&batch=1766072400000000000_orders.csv"
```

## What indexing builds

For each file, the indexer:

1. **Sequence table**: parses the events, assigns positions (continuing existing traces) and adds
   them to `sequence_table`; per-trace maximum positions go to `trace_metadata_table`.
2. **Activity index**: appends the events, keyed by activity, to `activity_index`.
3. **Pair extraction**: for every trace touched by the file, computes the activity pairs of the new
   events under the lookback, using `last_checked_table` to avoid emitting pairs that were already
   indexed.
4. **Pairs index**: appends the new pairs to `pairs_index` (partitioned by source activity).
5. **Count table**: merges per-pair counts and duration statistics into `count_table`.
6. **Metadata**: updates trace, event and pair counts and timestamps in `metadata_table`.

See [Architecture](../concepts/architecture.md#the-indexes) for how pairs are formed and
[Storage and files](../concepts/storage.md) for the table schemas.

## Streaming ingestion from Kafka

With `"enable_streaming": true` the indexer runs as Spark Structured Streaming queries instead of
reading files:

1. A **collector** subscribes to `kafka_topic` (creating it if missing), parses each message value
   as a JSON event with the `json` field mapping, and writes the events to
   `s3a://<namespace>/<log_name>/<raw_events_dir>/` every 10 seconds.
2. Three more streaming queries read those files and, per micro-batch, update the sequence table,
   the activity index, and the pair, count and last-checked tables, like a file run.

The first run of a log starts at `kafka_starting_offsets` (`earliest` by default, so events already
in the topic are indexed too). Later runs resume where the last one stopped, also after a crash.
Events can be queried after about half a minute.

=== "API"

    Docker Compose includes a broker, which is not started by default:

    ```bash
    docker compose up -d --build kafka
    ```

    Start streaming by setting `enable_streaming`; events are JSON objects, one per message:

    ```bash
    curl -X POST http://localhost:8000/indexing/run -H "Content-Type: application/json" -d '{
      "log_name": "orders_stream",
      "enable_streaming": true,
      "kafka_topic": "orders",
      "field_mappings": {"json": {"trace_id": "order_id", "activity": "event", "start_timestamp": "time"}}
    }'

    echo '{"order_id": "o1", "event": "placed", "time": "2025-01-01T09:00:00"}
    {"order_id": "o1", "event": "paid", "time": "2025-01-01T09:05:00"}' |
      docker compose exec -T kafka kafka-console-producer.sh --bootstrap-server kafka:9093 --topic orders
    ```

    The request returns once the streams are started:
    `{"code": 200, "message": "Indexing: Streaming collector initialized."}`, or `503` if Kafka
    cannot be reached.

=== "CLI"

    ```bash
    python main.py indexing --config config/siesta.config.json --indexing_config orders.stream.json
    ```

    The process keeps running until interrupted (Ctrl+C).

Containers reach the Compose broker at `kafka:9093`, programs on the host at `localhost:9092`
(`kafka_bootstrap_servers` in the [system configuration](../configuration/system.md#streaming)).
The repository's `tests/kafka_producer.py` sends events from a file or generates sample events, and
`tests/kafka_consumer.py` prints what arrives on a topic. The all-in-one image does not include
Kafka.

!!! note "Streams and files"
    While a log is streamed, file runs and uploads with `clear_existing` for it are refused. A
    stream runs until SIESTA stops, or until a forced Spark restart
    (`POST /system/restart?component=spark&force=true`) stops it; starting it again resumes where
    it stopped. If a stream was interrupted in the middle of a micro-batch, start it again to
    finish that batch before indexing a file, or upload a file with `clear_existing` to start over.
    `clear_existing` in a streaming request deletes everything stored for the log first.
