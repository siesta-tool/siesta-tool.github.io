# Adding a storage backend

All reads and writes of SIESTA's tables go through a `StorageManager`
([`siesta/core/interfaces.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/core/interfaces.py)).
The shipped implementation is `S3Manager`
([`siesta/storage/S3/S3Manager.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/storage/S3/S3Manager.py)),
which stores Delta Lake and Parquet tables on S3/MinIO and uses boto3 for buckets, uploads, the
batch queue and the indexing journal. A new backend (for example Cassandra, PostgreSQL or a local
filesystem) implements the same interface.

## Steps

1. **Implement the class** in `siesta/storage/<Backend>/<Backend>Manager.py`, extending
   `StorageManager`, and put its dependencies in `siesta/storage/<Backend>/requirements.txt`.
2. **Register it** in `StorageManagerFactory._registry`
   ([`siesta/core/storageFactory.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/core/storageFactory.py)):

    ```python
    _registry: Dict[str, type] = {
        "s3": S3Manager,
        "mybackend": MyBackendManager,
    }
    ```

    or at run time with `StorageManagerFactory.register_storage_manager("mybackend", MyBackendManager)`.

3. **Add its table paths** to `MetaData`
   ([`siesta/model/StorageModel.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/model/StorageModel.py)).
   Its `*_path` properties return S3 locations when `storage_type == "s3"` and an empty string
   otherwise; extend them (or compute locations inside your manager) for the new backend.
4. **Select it** with `"storage_type": "mybackend"` in the
   [system configuration](../configuration/system.md). The factory instantiates the class with no
   arguments after the Spark session has been created. `storage_type` applies at the `storage`
   level, so it can also be [changed at runtime](../configuration/runtime.md).

## Methods to implement

| Group | Methods |
|---|---|
| Setup | `initialize_spark`, `initialize_db(config)` (create the tables of a log; honour `clear_existing`), `ensure_namespace` |
| Streaming | `initialize_streaming_collector`, `get_steaming_collector_path`, `get_checkpoint_location` |
| Administration | `list_namespaces`, `list_logs`, `log_exists`, `delete_log`, `delete_namespace`, `list_tables`, `read_table` |
| Uploads | `upload_file`, `upload_file_object` (return a URI Spark can read) |
| Batch queue | `add_pending_batch`, `list_pending_batches` (in indexing order, with `batch`, `path`, `uploaded_at`), `remove_pending_batch(..., delete_file)` |
| Uploaded files | `list_batches` (every uploaded file of a log, indexed or not, with `batch`, `path`, `uploaded_at`, `size`), `download_batch(metadata, batch, local_path)`; used by [generation](../usage/generation.md) |
| Indexing journal | `begin_indexing_step`, `end_indexing_step`, `rollback_indexing_step`, `get_indexing_step_state` |
| Metadata | `read_metadata_table`, `write_metadata_table`, `read_trace_metadata_table`, `write_trace_metadata_table` |
| Sequence and activity index | `read_sequence_table(metadata, filter_out)`, `write_sequence_table`, `read_activity_index`, `write_activity_index(..., batch_id)` |
| Pairs | `read_pairs_index`, `write_pairs_index`, `read_last_checked_table`, `write_last_checked_table`, `read_count_table`, `write_count_table` |
| Mining state | `read_*_constraints` and `write_*_constraints` for the positional, existential, ordered, unordered and negation categories, `read_all_activity_pairs`, `write_all_activity_pairs` |

The docstrings in `interfaces.py` define the expected semantics. The most important ones:

- `write_sequence_table` skips events that are already stored (same trace, activity and position),
  so a batch can be written again after a failure.
- `write_count_table` and `write_last_checked_table` **merge** the new rows with the stored ones;
  rows of traces or pairs that are not in the new data must be preserved.
- `write_activity_index(..., batch_id)` skips a streaming micro-batch that has already been written.
- `begin_indexing_step` records the state of the tables a step will write, durably, and first
  undoes an earlier run of the same step that was begun but not ended; it returns `False` if the
  last run already completed the same batch. `rollback_indexing_step` restores that state.
- `read_sequence_table(..., filter_out="mined")` returns only the events after
  `metadata.last_mined_timestamp`.
- `log_exists` is true only for a log that has been indexed or is being streamed, not for one with
  uploaded files only.

Tables are exchanged as Spark DataFrames with the schemas listed in
[Storage and files](../concepts/storage.md#schemas); the helper
`StorageManager._complete_schema(df, schema)` adds missing columns as nulls and orders them.

!!! tip "Start from S3Manager"
    Mirroring `S3Manager`'s full set of public methods, and running the test suite against your
    backend, is the safest starting point; the crash-recovery and cancellation tests exercise the
    indexing journal.
