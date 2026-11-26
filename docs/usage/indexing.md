# Indexing event logs

The indexing module (`Indexing`, CLI name `indexer`) reads events, assigns positions and maintains
the tables every other module reads. Configuration keys are listed in
[Indexing configuration](../configuration/indexing.md).

## What indexing builds

For each batch, `begin_builders()` in `siesta/modules/index/main.py` runs:

1. **Sequence table** — parse the events, assign positions (continuing existing traces), and
   upsert them into `sequence_table`; per-trace maximum positions go to `trace_metadata_table`.
2. **Activity index** — append the events, keyed by activity, to `activity_index`.
3. **Pair extraction** — for every trace touched by the batch, compute the activity pairs of the new
   events under the [lookback](../configuration/indexing.md#lookback), using the
   `last_checked_table` to avoid re-emitting pairs that were already indexed.
4. **Pairs index** — append the new pairs to `pairs_index` (partitioned by source activity).
5. **Count table** — compute per-pair statistics from the pairs of this batch and write them to
   `count_table` (see [known issues](../concepts/assumptions.md#known-issues-in-the-current-release)
   for incremental batches).
6. **Metadata** — update trace/event counts and timestamps in `metadata_table`.

See [Architecture](../concepts/architecture.md#the-indices) for how pairs are formed and
[Storage layout](../concepts/storage.md) for the table schemas.

## Batch indexing

=== "API"

    ```bash
    curl -X POST http://localhost:8000/indexing/run \
      -F 'index_config={"log_name": "orders", "storage_namespace": "siesta", "lookback": "30d",
                        "field_mappings": {"csv": {"trace_id": "case_id", "activity": "activity",
                                                   "start_timestamp": "timestamp",
                                                   "attributes": ["*"]}}}' \
      -F "log_file=@orders.csv"
    ```

    Response:

    ```json
    {"code": 200, "message": "Indexing: Batch processing completed.", "time": "12.3"}
    ```

    `time` is the wall-clock duration in seconds. A missing file with streaming disabled returns
    `{"code": 400, ...}`.

=== "CLI"

    ```json title="orders.index.json"
    {
      "log_name": "orders",
      "log_path": "datasets/orders.csv",
      "storage_namespace": "siesta",
      "lookback": "30d",
      "field_mappings": {
        "csv": {"trace_id": "case_id", "activity": "activity",
                "start_timestamp": "timestamp", "attributes": ["*"]}
      }
    }
    ```

    ```bash
    python3 main.py --config config/siesta.config.json indexer --index_config orders.index.json
    ```

Supported batch formats are **CSV** (`.csv`) and **XES** (`.xes`), chosen by file extension.

## Incremental indexing

Indexing is incremental by design: running the indexer again with the same `log_name` and
`storage_namespace` adds the new events to the existing tables.

- Events of **new traces** start at position 0.
- Events of **existing traces** continue after the trace's last stored position, and pairs are formed
  between old and new events within the lookback.
- To rebuild a log from scratch, set `"clear_existing": true`.

!!! tip "Batches should be in time order"
    Positions of new events are appended after the stored ones, so a batch should contain events that
    happened after those already indexed for the same traces.

## Streaming ingestion from Kafka

With `"enable_streaming": true` the indexer runs as a set of Spark Structured Streaming queries:

1. A **collector** subscribes to `kafka_topic` (starting at the latest offset), parses each message
   value as JSON using the `json` field mapping, and writes the events as JSON files to
   `s3a://<namespace>/<log_name>/<raw_events_dir>/` every 10 seconds.
2. A second stream reads those files and, per micro-batch, performs the same steps as batch
   indexing (sequence table, activity index, pairs, counts).

=== "API"

    ```bash
    curl -X POST http://localhost:8000/indexing/run \
      -F 'index_config={"log_name": "orders", "storage_namespace": "siesta",
                        "enable_streaming": true, "kafka_topic": "orders",
                        "field_mappings": {"json": {"trace_id": "case", "activity": "activity",
                                                    "start_timestamp": "timestamp"}}}'
    ```

    The call returns once the streams are started:
    `{"code": 200, "message": "Indexing: Streaming collector initialized."}`.

=== "CLI"

    ```bash
    python3 main.py --config config/siesta.docker.config.json indexer --index_config orders.stream.json
    ```

    The process keeps running until interrupted (Ctrl+C).

Each Kafka message is one event, for example:

```json
{"case": "A-17", "activity": "Approve", "timestamp": "2025-03-01T10:40:00"}
```

The repository's `tests/kafka_producer.py` sends events from a file or generates sample events, and
`tests/kafka_consumer.py` prints what arrives on a topic. Streaming needs the Kafka broker of the
[Docker Compose stack](../getting-started/installation.md#option-b-docker-compose-stack); the
all-in-one image does not include Kafka.
