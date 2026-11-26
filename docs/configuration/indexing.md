# Indexing configuration

The indexing task configuration (`index_config`) tells SIESTA **which log** to build or extend, **how
to read** the source file or stream, and **how far apart** two events may be to form an indexed pair.
It is defined by `IndexConfig` in `siesta/modules/index/main.py`.

## Keys

| Key | Default | Description |
|---|---|---|
| `log_name` | `"example_log"` | Name of the log in storage. |
| `log_path` | `"../datasets/test.xes"` | CLI only: path of the log file. A local file is uploaded to storage first; otherwise the path is assumed to be in storage already (e.g. `s3a://...`). Over the API the uploaded file is used instead. |
| `storage_namespace` | `"siesta"` | Storage namespace (S3 bucket). |
| `clear_existing` | `false` | Delete all stored tables of this log before indexing, i.e. rebuild from scratch. |
| `enable_streaming` | `false` | Start a Kafka streaming collector instead of batch processing. |
| `kafka_topic` | `"example_log"` | Kafka topic consumed in streaming mode. |
| `lookback` | `"7d"` | Maximum distance between the two events of an indexed pair. See [Lookback](#lookback). |
| `field_mappings` | see below | Per-format mapping from SIESTA's event fields to source columns/attributes. |
| `trace_level_fields` | `["trace_id"]` | Event fields that are read at trace level (relevant to XES). |
| `timestamp_fields` | `["start_timestamp"]` | Event fields parsed as timestamps and stored as Unix epoch seconds. |
| `composite_separator` | `"::"` | Separator used when a field is mapped to several source columns. |

!!! warning "`overwrite_data` in older examples"
    Some older example files use `"overwrite_data"`. The key the current code reads is
    `clear_existing`.

## Field mappings

SIESTA's internal event has the fields `activity`, `trace_id`, `position`, `start_timestamp` and an
`attributes` map. `field_mappings` has one entry per input format (`xes`, `csv`, `json`), and each
entry maps these fields to names in the source.

```json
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

The block above is the built-in default. The format is chosen from the file extension for batch
files (`.xes` or `.csv`); the `json` entry is used for events arriving from Kafka.

!!! important "`field_mappings` is replaced, not merged"
    The task configuration is merged with the defaults **at the top level only**. If you send
    `field_mappings`, it replaces the whole default block, so include the entry for the format you
    are indexing.

Mapping rules:

- **Single column.** `"activity": "event_name"` reads the field from one column/attribute.
- **Composite column.** `"trace_id": ["order_id", "region"]` joins the values of several columns with
  `composite_separator` (`"A-17::EU"`). This is useful when a case is identified by a combination
  of columns. For timestamp and integer fields only the first column is used, with a warning.
- **Computed field.** `null` (or omitting the field) means the field is not read from the source.
  `position` is always (re)computed, see [Positions and ordering](#positions-and-ordering).
- **Attributes.** `"attributes": ["resource", "cost"]` stores those unmapped columns in the event's
  `attributes` map; `["*"]` stores every unmapped column; omitting the key stores none. Attributes
  are stored as strings and can be used in [pattern constraints](../usage/pattern-language.md#attribute-constraints).
- Keys other than the event fields and `attributes` are rejected with
  `Incompatible field mappings given in Config`.

For XES, the trace id is read from the `<trace>` element (because `trace_id` is listed in
`trace_level_fields`) and the other fields from each `<event>`.

### Example: a CSV with a composite case id

```text
order_id,region,step,ts,clerk
A-17,EU,Create,2025-03-01 09:12:00,ann
A-17,EU,Approve,2025-03-01 10:40:00,bob
```

```json
{
  "log_name": "orders",
  "storage_namespace": "siesta",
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

- In a batch, events are ordered per trace by the timestamp column (or, if there is no timestamp,
  by the mapped `position` column, or by row order), with the original row order breaking ties.
- When new events of an existing trace arrive later, their positions continue after the last stored
  position of that trace (kept in the `trace_metadata_table`).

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
  "log_name": "orders",
  "storage_namespace": "siesta",
  "enable_streaming": true,
  "kafka_topic": "orders",
  "field_mappings": {
    "json": {"trace_id": "case", "activity": "activity", "start_timestamp": "timestamp"}
  }
}
```

See [Indexing event logs → Streaming](../usage/indexing.md#streaming-ingestion-from-kafka).
