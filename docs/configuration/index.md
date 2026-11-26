# Configuration

SIESTA uses two levels of JSON configuration:

1. **System configuration** — one per running SIESTA instance. It says where Spark, the object store
   and Kafka are and how the API listens. It is passed with `--config` when SIESTA starts, and is
   merged on top of built-in defaults. See [System configuration](system.md).
2. **Task configurations** — one per request. Every module has its own schema
   (`index_config`, `query_config`, `mining_config`, `analyser_config`, ...). Over the API they are
   sent as the request body (or as a form field for indexing); on the command line they are files
   passed with `--<module>_config`. Missing keys take the module's defaults.

The task configurations are documented next to each module:

| Module | CLI name | CLI flag | Documented in |
|---|---|---|---|
| Indexing | `indexer` | `--index_config` | [Indexing configuration](indexing.md) |
| Querying | `executor` | `--query_config` | [Querying](../usage/querying.md) |
| Mining | `miner` | `--mining_config` | [Mining Declare constraints](../usage/mining.md) |
| Analyser | `analyser` | `--analyser_config` | [Process analysis](../usage/analyser.md) |
| Log manager | – (API only) | – | [Log management](../usage/manager.md) |

Every task configuration identifies its log with two keys:

- `log_name` — the name of the log inside a namespace;
- `storage_namespace` — the namespace (an S3 bucket in the default storage backend), default
  `"siesta"`.

The sample files in the repository's `config/` folder are a good starting point.
