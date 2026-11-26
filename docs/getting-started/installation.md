# Installation

!!! info "Software versions"
    The container images are built on **Apache Spark 4.0.1** and **Python 3.12**, with Delta Lake
    and `hadoop-aws` jars for S3 access. Storage defaults to **MinIO** (S3-compatible).

## Option A: all-in-one Docker image

The `balaktsis/siesta` image runs the SIESTA API, a Spark master and worker, and MinIO in **one
container**, supervised by `supervisord`. It is published for `linux/amd64` and `linux/arm64`.

![All-in-one image](../assets/images/siesta-all-in-one.svg)

```bash
docker run -d --name siesta \
  -e SIESTA_API_PORT=8000 -p 8000:8000 \
  -e MINIO_ROOT_PASSWORD=change-me-please \
  -v siesta-data:/data \
  balaktsis/siesta:latest
```

Start-up takes about a minute (`docker logs -f siesta` shows `Uvicorn running`). Then open
<http://localhost:8000/docs> for the interactive API.

**Exposure rule.** Every service has a `SIESTA_*_PORT` variable. When the variable is set, the
service listens on `0.0.0.0:<port>`; otherwise it listens on `127.0.0.1` at its internal default
port and is reachable only from inside the container. **Nothing is exposed by default, not even the
API.** With the default bridge network, also publish each port you set with `-p <port>:<port>`.

| Process | Port variable | Internal default |
|---|---|---|
| SIESTA API (FastAPI) | `SIESTA_API_PORT` | 8000 |
| Spark application UI (the API's driver) | `SIESTA_SPARK_UI_PORT` | 4040 |
| Spark master (RPC, for external workers) | `SIESTA_SPARK_MASTER_PORT` | 7077 |
| Spark master web UI | `SIESTA_SPARK_MASTER_UI_PORT` | 8080 |
| Spark worker web UI | `SIESTA_SPARK_WORKER_UI_PORT` | 8081 |
| MinIO S3 API | `SIESTA_MINIO_PORT` | 9000 |
| MinIO web console | `SIESTA_MINIO_CONSOLE_PORT` | 9001 |

All data (MinIO objects, Spark scratch space, `output/`) lives in the `/data` volume; back it up to
back up SIESTA.

### Sizing and other variables

| Variable | Default | Description |
|---|---|---|
| `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` | `minioadmin` / `minioadmin` | Storage credentials, also used by SIESTA (password ≥ 8 characters). **Change them.** |
| `SPARK_WORKER_CORES` | `4` | Cores the in-container Spark worker offers. |
| `SPARK_WORKER_MEMORY` | `8g` | Memory the worker offers to executors. |
| `SPARK_DAEMON_MEMORY` | `1g` | Heap of the Spark master and worker daemons. |
| `SPARK_DRIVER_MEMORY` | `4g` | Heap of the API's Spark driver. |
| `SPARK_EXECUTOR_CORES` / `SPARK_EXECUTOR_MEMORY` | `2` / `3g` | Size of each executor. |
| `SPARK_EXECUTOR_MEMORY_OVERHEAD` | `512m` | Off-heap memory per executor. |
| `SPARK_CORES_MAX` | unset | Cap on the total cores SIESTA uses. |
| `SPARK_SHUFFLE_PARTITIONS` | unset | Fixed `spark.sql.shuffle.partitions` / `spark.default.parallelism`. |
| `SPARK_DRIVER_HOST` | unset | Address external executors use to reach the driver. |
| `SPARK_DRIVER_PORT` / `SPARK_BLOCKMANAGER_PORT` | unset (random) | Fixed driver ports, so they can be published. |
| `SIESTA_CONFIG_OVERRIDE` | unset | Path to a mounted JSON file merged into the [system configuration](../configuration/system.md). `s3_access_key`, `s3_secret_key` and `api` are managed by the container and ignored. |

Rough memory need with the defaults: 4g driver + 8g worker + 2g daemons + about 1g other, i.e.
about 15 GB. Invalid settings (a bad or clashing port, a short password) stop the container at
start-up with an error in the logs.

!!! warning "Security"
    There is no TLS and no API authentication. Expose only what you need and put a reverse proxy in
    front of anything public.

### With docker compose

The SIESTA repository ships a compose file and an `.env.example` for the all-in-one image in
`siesta/dockerbase/AllInOne/`:

```bash
git clone https://github.com/siesta-tool/siesta.git
cd siesta/siesta/dockerbase/AllInOne
cp .env.example .env      # ports, passwords, Spark sizing
docker compose up -d
```

### Adding external Spark workers

1. Set and publish `SIESTA_SPARK_MASTER_PORT`, `SPARK_DRIVER_PORT` and `SPARK_BLOCKMANAGER_PORT`,
   and set `SPARK_DRIVER_HOST` to this host's address as seen by the workers.
2. Expose MinIO (`SIESTA_MINIO_PORT`) and, through `SIESTA_CONFIG_OVERRIDE`, set `s3_endpoint` to an
   address the remote executors can resolve (e.g. `http://<this-host>:<port>`).
3. Start workers with
   `spark-class org.apache.spark.deploy.worker.Worker spark://<this-host>:<port>` from an image with
   the same Spark 4.0.1 / Python 3.12 setup (`siesta/dockerbase/Spark/Spark.dockerfile`).

For a fully multi-node deployment, [Option C](#option-c-distributed-execution-docker-swarm) is
usually simpler.

## Option B: Docker Compose stack

The repository's root `docker-compose.yml` runs each service in its own container: `siesta-api`,
`spark-master`, `spark-worker`, `spark-worker2`, `minio`, `kafka` and `zookeeper`. Use this stack
when you need **Kafka streaming** or want to work on the SIESTA code (the repository is mounted into
the API container at `/workspace`).

```bash
git clone https://github.com/siesta-tool/siesta.git
cd siesta
docker compose up --build siesta-api
```

The API container starts with `config/siesta.docker.config.json`, which uses the compose service
names as host names (`minio`, `kafka`, `spark-master`). To use another file:

```bash
SIESTA_CONFIG=/workspace/config/my.config.json docker compose up --build siesta-api
```

| Service | Host ports |
|---|---|
| `siesta-api` | `8000` (API), `4040` (Spark application UI) |
| `spark-master` | `7077` (RPC), `8085` (web UI) |
| `spark-worker` | `8082` (web UI) |
| `minio` | `9000` (S3 API), `9001` (console) |
| `kafka` | `9092`, `9093` |
| `zookeeper` | `2181` |

Each worker offers 12 cores / 12G by default (override with `SPARK_WORKER_CORES` /
`SPARK_WORKER_MEMORY`).

!!! note "Where Spark settings come from"
    `siesta/core/sparkManager.py` resolves each Spark setting in this order: key in the system
    configuration JSON → `SPARK_*` environment variable → built-in default. With the default
    `config/siesta.docker.config.json`, driver memory (`12g`) and executor memory (`10g`) come from
    the JSON (`spark_driver_memory`, `spark_executor_memory`), so the matching environment variables
    have no effect unless you remove those keys.

## Option C: distributed execution (Docker Swarm)

`docker-compose.distributed.yml` contains the same services as a Docker Swarm stack, with the
driver/executor sizing set on `siesta-api` (`SPARK_DRIVER_HOST`, `SPARK_DRIVER_PORT`,
`SPARK_BLOCKMANAGER_PORT`, `SPARK_DRIVER_MEMORY`, `SPARK_EXECUTOR_*`, `SPARK_CORES_MAX`,
`SPARK_SHUFFLE_PARTITIONS`) and per-node placement constraints.

```bash
# 1. Label the nodes (node-name-1 ... node-name-4)
docker node update --label-add host=node-name-1 <node>
# 2. Push the siesta/* images to a registry every node can reach and point the image: fields at it
#    (swarm does not build images)
# 3. Deploy
docker stack deploy -c docker-compose.distributed.yml siesta
```

The values in that file are sized for the reference cluster; adjust them to your workers.

## Option D: from source

Use this when developing SIESTA. You need Python 3.12, a reachable Spark 4.0.1 master and an
S3-compatible store (for example the `spark-master` and `minio` services of
[Option B](#option-b-docker-compose-stack)).

```bash
git clone https://github.com/siesta-tool/siesta.git
cd siesta
python3 siesta/install_dependencies.py     # installs every **/requirements.txt
python3 main.py --config config/siesta.config.json
```

`config/siesta.config.json` points at `localhost` (`spark://localhost:7077`,
`http://localhost:9000`, `localhost:9092`). At start-up the Spark session requests the Delta Lake,
`hadoop-aws`, AWS SDK and Spark-Kafka packages through `spark.jars.packages`, so the first start
needs access to Maven Central (the all-in-one image has them baked in). The Spark executors must run
the same Python version as the driver.

Test dependencies are installed with `python3 tests/install_dependencies.py`; the integration tests
expect MinIO on `localhost:9000`.
