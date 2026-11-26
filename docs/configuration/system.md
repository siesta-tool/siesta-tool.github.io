# System configuration

The system configuration is a JSON object loaded once at start-up:

```bash
python3 main.py --config config/siesta.config.json            # API mode
python3 main.py --config config/siesta.config.json <module> ...  # CLI mode
```

It is merged on top of the defaults defined in `siesta/core/config.py` (`SystemConfig`); unknown keys
are kept, so modules can read extra settings. If the file does not exist, SIESTA logs a warning and
runs with the defaults.

## Keys

| Key | Default | Description |
|---|---|---|
| `storage_type` | `"s3"` | Storage backend key, looked up in `StorageManagerFactory` (see [Adding a storage backend](../extending/storage.md)). |
| `api` | `{"host": "0.0.0.0", "port": 8000}` | Host and port of the FastAPI server. |
| `s3_access_key` | `"minioadmin"` | S3/MinIO access key. |
| `s3_secret_key` | `"minioadmin"` | S3/MinIO secret key. |
| `s3_endpoint` | `"http://localhost:9000"` | S3/MinIO endpoint URL. |
| `s3_region` | `"us-east-1"` | S3 region. |
| `empty_namespace` | `false` | Declared in `SystemConfig` ("clear the storage namespace on start-up") but not read by any module in the current release. |
| `enable_streaming` | `true` | Declared in `SystemConfig` but not read by any module; streaming is switched on per task with the indexing key `enable_streaming`. |
| `enable_timing` | `true` | Log the execution time of timed operations. |
| `spark_master` | `"spark://localhost:7077"` | Spark master URL. |
| `spark_app_name` | `"SiestaFramework"` | Spark application name. |
| `kafka_bootstrap_servers` | `"localhost:9092"` | Kafka bootstrap servers. |
| `raw_events_dir` | `"raw_events"` | Folder under `<namespace>/<log_name>/` where the Kafka collector writes raw events. The S3 manager reads this key from the **indexing** task configuration, so set it there to change it. |
| `checkpoint_dir` | `"checkpoints"` | Folder for the Kafka collector's Spark streaming checkpoints. |

### Spark sizing keys

These keys are optional. `siesta/core/sparkManager.py` resolves each setting in the order
**configuration key → environment variable → built-in default**:

| Key | Environment variable | Built-in default |
|---|---|---|
| `spark_master` | `SPARK_MASTER` | `spark://spark-master:7077` (used only if the key is absent) |
| `spark_driver_memory` | `SPARK_DRIVER_MEMORY` | `8g` |
| `spark_executor_memory` | `SPARK_EXECUTOR_MEMORY` | `8g` |
| `spark_executor_cores` | `SPARK_EXECUTOR_CORES` | Spark default |
| `spark_cores_max` | `SPARK_CORES_MAX` | Spark default |
| `spark_executor_memory_overhead` | `SPARK_EXECUTOR_MEMORY_OVERHEAD` | Spark default |
| `spark_shuffle_partitions` | `SPARK_SHUFFLE_PARTITIONS` | Spark default |
| `spark_driver_host` | `SPARK_DRIVER_HOST` | unset |
| – | `SPARK_DRIVER_PORT`, `SPARK_BLOCKMANAGER_PORT` | random |

Because the configuration key wins, an environment variable has no effect when the same setting is
present in the JSON file.

## Example files

The repository provides two system configurations in `config/`:

=== "siesta.config.json (local)"

    ```json
    {
      "App Name": "Siesta Framework",
      "storage_type": "s3",
      "s3_access_key": "minioadmin",
      "s3_secret_key": "minioadmin",
      "s3_endpoint": "http://localhost:9000",
      "s3_region": "us-east-1",
      "spark_master": "spark://localhost:7077",
      "spark_app_name": "SiestaFramework",
      "spark_driver_memory": "8g",
      "spark_executor_memory": "4g",
      "kafka_bootstrap_servers": "localhost:9092",
      "raw_events_dir": "raw_events",
      "checkpoint_dir": "checkpoints",
      "api": {"host": "0.0.0.0", "port": 8000},
      "enable_timing": true
    }
    ```

=== "siesta.docker.config.json (compose)"

    Same keys, with the compose service names as host names:
    `"s3_endpoint": "http://minio:9000"`, `"spark_master": "spark://spark-master:7077"`,
    `"kafka_bootstrap_servers": "kafka:9092"`, and `"spark_driver_memory": "12g"`,
    `"spark_executor_memory": "10g"`.

In the [all-in-one image](../getting-started/installation.md#option-a-all-in-one-docker-image) the
system configuration is generated from environment variables at start-up; use
`SIESTA_CONFIG_OVERRIDE` to merge extra keys into it.
