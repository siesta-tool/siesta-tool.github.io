# Configuration

SIESTA has two kinds of configuration:

<div class="grid cards" markdown>

-   :material-server-outline: **System configuration**

    ---

    One per running SIESTA. Where storage and Spark are, how much memory they get, how many tasks
    run at once, where local files go. Built from defaults, environment variables, a file and
    runtime changes.

    [:octicons-arrow-right-24: System configuration](system.md) ·
    [:octicons-arrow-right-24: Changing it at runtime](runtime.md)

-   :material-file-cog-outline: **Request configuration**

    ---

    One per request: which log, which pattern, which thresholds. Sent as the JSON body of an API
    request, or as a file on the command line.

    [:octicons-arrow-right-24: Indexing configuration](indexing.md)

</div>

## Request configuration

Each module defines its request model. A request names its log with two keys:

- `log_name`: the name of the log inside a namespace (default `example_log`);
- `storage_namespace`: the namespace, i.e. the S3 bucket in the default backend (default `siesta`).

The value of every other key is composed from three layers, each overriding the ones before it:

1. the defaults of the module's request model;
2. `module_defaults` in the [system configuration](system.md#module-defaults): first the entries
   under `"*"`, then those under the module's name;
3. the keys the request sets.

Keys a request leaves out therefore take the configured defaults, and a request still overrides
them with the keys it sets. The top-level keys are replaced, not merged: a request that sends
`field_mappings` replaces the whole default block.

| Module (API prefix, CLI name) | CLI option | Documented in |
|---|---|---|
| `indexing` | `--indexing_config` | [Indexing configuration](indexing.md) |
| `querying` | `--querying_config` | [Querying](../usage/querying.md#query-configuration) |
| `generation` | `--generation_config` | [Generation](../usage/generation.md#settings) |
| `mining` | `--mining_config` | [Mining](../usage/mining.md#mining-configuration) |
| `analyser` | `--analyser_config` | [Process analysis](../usage/analyser.md) |
| `pipelines` | `--pipelines_config` | [Pipelines](../usage/pipelines.md#the-definition) |
| `manager` (API only) | – | [Log management](../usage/manager.md) |
| `tasks` | `--list`, `--inspect`, `--retrieve`, `--logs` | [Tasks](../usage/tasks.md) |
| `system` | `--show`, `--schema`, `--set`, `--reset` | [Changing settings at runtime](runtime.md) |

On the command line, the files take the same keys as the API requests, plus `log_path` for
`indexing` and `method` for `querying` and `analyser`. The former names `indexer`, `executor` and
`miner` (and `--index_config`, `--query_config`) still work, with a warning. Sample files for the bundled log
`datasets/groundtruth.csv` are in the repository's
[`config/`](https://github.com/siesta-tool/siesta/tree/main/config) folder.

Swagger, at `http://<host>:8000/docs`, lists every key of every request with its default.
