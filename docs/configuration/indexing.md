# Indexing configuration

The indexing request configuration tells SIESTA **which log** to build or extend, **how to read**
its files or stream, and **how far apart** two events may be to form an indexed pair. It is defined
by `IndexConfig` in
[`siesta/modules/indexing/config.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/modules/indexing/config.py),
and is the body of `POST /indexing/run` (or the file given with `--indexing_config`).

## Keys

| Key | Default | Description |
|---|---|---|
| `log_name` | `"example_log"` | Name of the log in storage. |
| `storage_namespace` | `"siesta"` | Storage namespace (S3 bucket). |
| `field_mappings` | see [below](#field-mappings) | Per-format mapping from SIESTA's event fields to source columns. |
| `lookback` | `"7d"` | How far back new events are paired with earlier ones. See [Lookback](#lookback). |
| `enable_streaming` | `false` | Start a Kafka streaming collector instead of indexing uploaded files. |
| `kafka_topic` | `"example_log"` | Topic consumed in streaming mode; created if missing. |
| `kafka_starting_offsets` | `"earliest"` | Where the **first** streaming run of a log starts: `earliest` also indexes the events already in the topic, `latest` only new ones. Later runs resume from their checkpoint. |
| `clear_existing` | `false` | Streaming only: first delete everything stored for the log. For files, set it on the [upload](../usage/indexing.md#start-over) instead; a batch run refuses it. |
| `log_path` | `"../datasets/test.xes"` | Command line only: a local file (CSV, XES or JSON) to index. Without `log_path`, `indexing` indexes the uploaded files of the log. |
| `trace_level_fields` | `["trace_id"]` | Event fields read at trace level (relevant to XES). |
| `timestamp_fields` | `["start_timestamp"]` | Event fields parsed as timestamps and stored as Unix epoch seconds. |
| `composite_separator` | `"::"` | Separator used when a field is mapped to several source columns. |

## Field mappings

SIESTA's internal event has the fields `activity`, `trace_id`, `position`, `start_timestamp` and an
`attributes` map. `field_mappings` has one entry per input format (`csv`, `xes`, `json`), and each
entry maps these fields to names in the source.

```json title="Built-in default"
"field_mappings": {
  "xes": {
    "activity": "concept:name",
    "trace_id": "concept:name",
    "position": null,
    "start_timestamp": "time:timestamp",
    "attributes": ["*"]
  },
  "csv": {
    "activity": "activity",
    "trace_id": "trace_id",
    "position": "position",
    "start_timestamp": "timestamp",
    "attributes": ["resource", "cost"]
  },
  "json": {
    "activity": "activity",
    "trace_id": "caseID",
    "position": "position",
    "start_timestamp": "Timestamp"
  }
}
```

The format of a file is chosen from its extension (`.csv`, `.xes`, `.json`); the `json` entry is
also used for the events arriving from Kafka.

!!! important "`field_mappings` is replaced, not merged"
    A request is merged with the defaults **at the top level only**. If you send `field_mappings`,
    it replaces the whole default block, so include the entry for every format you index.

Mapping rules:

- **Single column.** `"activity": "event_name"` reads the field from one column or attribute.
- **Composite column.** `"trace_id": ["order_id", "region"]` joins the values of several columns
  with `composite_separator` (`"A-17::EU"`), for a case identified by a combination of columns.
  For timestamp and integer fields only the first column is used, with a warning.
- **Computed field.** `null` (or leaving the field out) means it is not read from the source.
  `position` is always (re)computed, see [Positions and ordering](#positions-and-ordering).
- **Attributes.** `"attributes": ["resource", "cost"]` keeps those unmapped columns in the event's
  `attributes` map; `["*"]` keeps every unmapped column; leaving the key out keeps none. Attributes
  are stored as strings and can be used in
  [pattern constraints](../usage/pattern-language.md#attribute-constraints).
- Keys other than the event fields and `attributes` are rejected.

For XES, the trace ID is read from the `<trace>` element (because `trace_id` is listed in
`trace_level_fields`) and the other fields from each `<event>`. A JSON file is an array of events,
or has one event per line.

### Example: a CSV with a composite case ID

```text
order_id,region,step,ts,clerk
A-17,EU,Create,2025-03-01 09:12:00,ann
A-17,EU,Approve,2025-03-01 10:40:00,bob
```

```json
{
  "log_name": "orders",
  "composite_separator": "::",
  "field_mappings": {
    "csv": {
      "trace_id": ["order_id", "region"],
      "activity": "step",
      "start_timestamp": "ts",
      "attributes": ["clerk"]
    }
  }
}
```

## Positions and ordering

Every event gets a 0-based `position` inside its trace:

- Within a file, events are ordered per trace by the timestamp column (or, without one, by the
  mapped `position` column, or by row order), with the original row order breaking ties.
- When new events of an existing trace arrive later, their positions continue after the last stored
  position of that trace (kept in `trace_metadata_table`).

## Timestamps

Fields listed in `timestamp_fields` are converted to integer **Unix epoch seconds**. CSV and JSON
values are cast with Spark's timestamp parser (ISO-8601-like strings such as `2025-06-27T03:42:35`
or `2025-06-27 03:42:35`). XES values are cut to their first 19 characters
(`yyyy-MM-ddTHH:mm:ss`), so sub-second precision and time-zone offsets are dropped.

## Lookback

`lookback` bounds how far apart the two events of an indexed pair may be:

| Format | Meaning | Examples |
|---|---|---|
| `<n>d`, `<n>h`, `<n>m`, `<n>s`, combined | Maximum **time** difference | `"7d"`, `"30d"`, `"12h"`, `"1d12h"`, `"0.5s"` |
| `<n>i` | Maximum **position** difference | `"50i"` |

Pairs whose events are further apart are not indexed, so patterns whose consecutive events are
further apart than the lookback cannot be detected. A larger lookback indexes more pairs (more
storage, slower indexing) but supports longer-range patterns.

## Streaming

```json
{
  "log_name": "orders_stream",
  "enable_streaming": true,
  "kafka_topic": "orders",
  "field_mappings": {
    "json": {"trace_id": "order_id", "activity": "event", "start_timestamp": "time"}
  }
}
```

See [Indexing event logs → Streaming](../usage/indexing.md#streaming-ingestion-from-kafka).
