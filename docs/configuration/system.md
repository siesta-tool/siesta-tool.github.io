# System configuration

The system configuration says where storage and Spark are, how they are sized, how many tasks run
at once and where local files go. It is defined, with every default, in
[`siesta/core/config.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/core/config.py)
(`SystemConfig`), the only place where the defaults live.

## Layers

The effective configuration is built from four layers. Each overrides the ones before it:

1. the **defaults** in `siesta/core/config.py`;
2. **environment variables**, for the settings that have one (e.g. `SPARK_DRIVER_MEMORY`);
3. the **file** given with `--config`, which SIESTA never writes to;
4. the **changes made while SIESTA runs**, kept in `output/system/overrides.json`
   (see [Changing settings at runtime](runtime.md)).

```bash
python main.py --config config/siesta.config.json                   # API
python main.py <module> --config config/siesta.config.json ...      # command line
```

If the file does not exist, SIESTA logs a warning and runs with the other layers. Keys that are not
declared in `SystemConfig` are kept, so older files remain valid. `GET /system/schema` shows, for
every setting, its value, default and the layer it comes from.

```json title="Example"
{
  "s3_endpoint": "http://localhost:9000",
  "s3_access_key": "minioadmin",
  "s3_secret_key": "minioadmin",
  "spark_master": "local[*]",
  "spark_driver_memory": "8g",
  "api": { "host": "0.0.0.0", "port": 8000 },
  "output_dir": "output",
  "task_history": 200,
  "max_concurrent_tasks": 16,
  "module_defaults": { "mining": { "support_threshold": 0.1 } }
}
```

## Settings

The **Apply** column says what a change needs while SIESTA runs: `live` takes effect at once,
`storage` recreates the storage manager, `spark` restarts Spark (and then the storage manager), and
`process` needs SIESTA to be restarted. See [Changing settings at runtime](runtime.md#what-a-change-needs).

### Storage

| Key | Default | Apply | Description |
|---|---|---|---|
| `storage_type` | `"s3"` | storage | Storage backend, looked up in `StorageManagerFactory` (see [Adding a storage backend](../extending/storage.md)). |
| `s3_endpoint` | `"http://localhost:9000"` | spark | S3/MinIO endpoint URL. |
| `s3_access_key` | `"minioadmin"` | spark | S3/MinIO access key. Secret: masked when read. |
| `s3_secret_key` | `"minioadmin"` | spark | S3/MinIO secret key. Secret: masked when read. |
| `s3_region` | `"us-east-1"` | storage | S3 region. |

### Spark

| Key | Environment variable | Default | Description |
|---|---|---|---|
| `spark_master` | `SPARK_MASTER` | `"local[*]"` | Where Spark runs, see [below](#running-spark-on-a-cluster). |
| `spark_app_name` | – | `"SiestaFramework"` | Spark application name. |
| `spark_driver_memory` | `SPARK_DRIVER_MEMORY` | `"8g"` | Memory of the Spark driver, i.e. of the SIESTA process. In local mode all Spark work runs here. |
| `spark_executor_memory` | `SPARK_EXECUTOR_MEMORY` | `"8g"` | Memory of each executor. |
| `spark_executor_cores` | `SPARK_EXECUTOR_CORES` | Spark default | Cores per executor (cluster only). |
| `spark_cores_max` | `SPARK_CORES_MAX` | Spark default | Total cores of the application (cluster only). |
| `spark_executor_memory_overhead` | `SPARK_EXECUTOR_MEMORY_OVERHEAD` | Spark default | Off-heap memory per executor. |
| `spark_shuffle_partitions` | `SPARK_SHUFFLE_PARTITIONS` | Spark default | Shuffle partitions, also used as the default parallelism. |
| `spark_driver_host` | `SPARK_DRIVER_HOST` | unset | Address executors use to reach the driver. |
| `spark_driver_port` / `spark_blockmanager_port` | `SPARK_DRIVER_PORT` / `SPARK_BLOCKMANAGER_PORT` | random | Fixed driver ports, so they can be published. |

All Spark settings apply at the `spark` level.

### Streaming

| Key | Default | Apply | Description |
|---|---|---|---|
| `kafka_bootstrap_servers` | `"localhost:9092"` | live | Kafka bootstrap servers; a change applies to streams started afterwards. |
| `raw_events_dir` | `"raw_events"` | live | Folder, inside a log, where the streaming collector stores raw events. |
| `checkpoint_dir` | `"checkpoints"` | live | Folder, inside a log, where streaming queries keep their checkpoints. |

### Files and tasks

| Key | Default | Apply | Description |
|---|---|---|---|
| `output_dir` | `"output"` | process | Local folder for result files, task records and the overrides file (see [Local files](../concepts/storage.md#local-files)). |
| `task_dir` | `<output_dir>/tasks` | process | Local folder for task records. |
| `task_history` | `200` | live | Finished tasks kept, together with their result files; older ones are deleted. |
| `max_concurrent_tasks` | `16` | live | API tasks that run at once; further tasks wait in the queue. |
| `enable_timing` | `true` | live | Log the execution time of instrumented steps. |

Each task also has its own log, kept as `<pid>.log` next to its record; see
[Task logs](../usage/tasks.md#task-logs).

### Pipelines

| Key | Default | Apply | Description |
|---|---|---|---|
| `pipelines_watchdog_enabled` | `true` | live | Whether the watchdog starts [pipelines](../usage/pipelines.md) on their triggers (API process only). |
| `pipeline_max_parallel_nodes` | `4` | live | Upper bound on the nodes of one pipeline run that run at once. |
| `alert_history` | `1000` | live | Pipeline alerts kept. |
| `watchdog_poll_seconds` | `30` | live | How often the watchdog reads the metadata of logs with data triggers, to notice indexing by other SIESTA processes. |
| `webhook_allowed_hosts` | `[]` | live | Hosts that pipeline webhooks may call; empty allows any. |

### Service

| Key | Default | Apply | Description |
|---|---|---|---|
| `api` | `{"host": "0.0.0.0", "port": 8000}` | process | Host and port of the REST API. |
| `module_defaults` | `{}` | live | Default request values per module, see [Module defaults](#module-defaults). |
| `admin_token` | unset | live | If set, runtime changes need it in the `X-Siesta-Admin-Token` header. Environment variable `SIESTA_ADMIN_TOKEN`. Secret. |
| `overrides_path` | `<output_dir>/system/overrides.json` | process | File where runtime changes are kept. Environment variable `SIESTA_OVERRIDES`. Cannot be changed at runtime. |
| `locked_keys` | `[]` | process | Settings that cannot be changed at runtime. Cannot itself be changed at runtime. |
| `cors_origins` | `[]` | process | Browser origins allowed to call the API from another origin, e.g. a UI served elsewhere; `["*"]` allows any. Environment variable `SIESTA_CORS_ORIGINS`, comma-separated. Not needed for the [web UI](../getting-started/ui.md), whose server makes the calls. |

## Module defaults

`module_defaults` changes the defaults of a module's requests, keyed by the module's name
(`indexing`, `querying`, `generation`, `mining`, `analyser`, ...), or `"*"` for every module:

```json
{
  "module_defaults": {
    "*":      { "storage_namespace": "production" },
    "mining": { "support_threshold": 0.1, "categories": ["ordered", "negation"] }
  }
}
```

The former names `indexer`, `executor`, `miner` and `generator` are still accepted, with a warning,
and moved to the current ones.

A request still overrides these with the keys it sets. Entries that are not keys of a module's
request are ignored for that module.

## Example files

The repository provides two system configurations in `config/`:

| File | Used for |
|---|---|
| [`config/siesta.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/siesta.config.json) | Running SIESTA directly on your machine: `localhost` endpoints, `local[*]`, 8g driver. |
| [`config/siesta.docker.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/siesta.docker.config.json) | Docker Compose, the default there: compose host names (`http://minio:9000`, `kafka:9093`), `local[*]`, 12g driver. |

In the [all-in-one image](../getting-started/installation.md#option-a-all-in-one-docker-image) the
system configuration is generated from environment variables at startup; use
`SIESTA_CONFIG_OVERRIDE` to merge further keys into it.

## Running Spark on a cluster

`spark_master` decides where Spark runs:

- `local[*]` (default) or `local[N]`: inside the SIESTA process, on all or N cores. Executor
  settings do not apply.
- `spark://host:7077`: on a standalone cluster. Docker Compose already starts one at
  `spark://spark-master:7077`. SIESTA ships its own code to the executors when Spark starts;
  the executors must run the same Python version as the driver.

For several machines, see [Docker Swarm](../getting-started/installation.md#option-c-several-machines-docker-swarm).
