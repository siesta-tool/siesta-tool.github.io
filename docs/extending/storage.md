# Adding a storage backend

All reads and writes of SIESTA's tables go through a `StorageManager` (`siesta/core/interfaces.py`).
The shipped implementation is `S3Manager` (`siesta/storage/S3/S3Manager.py`), which stores Delta Lake
and Parquet tables on S3/MinIO. A new backend (for example Cassandra, PostgreSQL or a local
filesystem) implements the same interface.

## Steps

1. **Implement the class** in `siesta/storage/<Backend>/<Backend>Manager.py`, extending
   `StorageManager`, and put its dependencies in `siesta/storage/<Backend>/requirements.txt`.
2. **Register it** in `StorageManagerFactory._registry` (`siesta/core/storageFactory.py`):

    ```python
    _registry: Dict[str, type] = {
        "s3": S3Manager,
        "mybackend": MyBackendManager,
    }
    ```

    or at run time with `StorageManagerFactory.register_storage_manager("mybackend", MyBackendManager)`.

3. **Select it** with `"storage_type": "mybackend"` in the
   [system configuration](../configuration/system.md). The factory instantiates the class with no
   arguments after the Spark session has been created.
4. **Table locations.** `MetaData` (`siesta/model/StorageModel.py`) resolves table locations through
   `*_path` properties that currently return S3 paths only when `storage_type == "s3"`. Extend these
   properties (or compute locations inside your manager) for the new backend.

## Methods to implement

| Group | Methods |
|---|---|
| Spark and initialisation | `initialize_spark`, `initialize_db(preprocess_config)` (create tables; honour `clear_existing`) |
| Streaming | `initialize_streaming_collector`, `get_steaming_collector_path`, `get_checkpoint_location` |
| Administration | `list_namespaces`, `list_logs`, `log_exists`, `delete_log`, `delete_namespace`, `list_tables`, `read_table` |
| Uploads | `upload_file`, `upload_file_object` (return a URI Spark can read) |
| Metadata | `read_metadata_table`, `write_metadata_table`, `read_trace_metadata_table`, `write_trace_metadata_table` |
| Sequence and activity index | `read_sequence_table(metadata, filter_out)`, `write_sequence_table`, `read_activity_index`, `write_activity_index` |
| Pairs | `read_pairs_index`, `write_pairs_index`, `read_last_checked_table`, `write_last_checked_table`, `read_count_table`, `write_count_table` |
| Mining state | `read_positional_constraints`, `read_existential_constraints`, `read_ordered_constraints`, `read_unordered_constraints`, `write_unordered_constraints`, `read_negation_constraints`, `write_negation_constraints`, `read_all_activity_pairs`, `write_all_activity_pairs` |

The abstract methods' docstrings in `interfaces.py` describe the expected semantics (for example,
`write_sequence_table` must upsert, `read_sequence_table(..., filter_out="mined")` must return only the
events whose `start_timestamp` is after `metadata.last_mined_timestamp`). Tables are exchanged as Spark DataFrames with the
schemas listed in [Storage layout](../concepts/storage.md); the helper
`StorageManager._complete_schema(df, schema)` adds missing columns as nulls.

!!! tip "Start from S3Manager"
    `S3Manager` also implements writers that are not abstract in the interface
    (`write_positional_constraints`, `write_existential_constraints`, `write_ordered_constraints`)
    and that the mining module calls. Mirroring its full set of public methods is the safest
    starting point.
