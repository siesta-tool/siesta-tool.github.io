# Installation

!!! info "Software versions"
    The images are built on **Apache Spark 4.0.1** and **Python 3.12**, with the Delta Lake, S3
    (`hadoop-aws`) and Spark-Kafka jars. Storage defaults to **MinIO**, which is S3-compatible.

!!! warning "No authentication, no TLS"
    The API has no authentication or TLS. Do not expose it to an untrusted network; put a reverse
    proxy in front of anything public.

## Option A: all-in-one Docker image

The `balaktsis/siesta` image runs the SIESTA API, Spark and MinIO in **one container**, supervised
by `supervisord`. It is published for `linux/amd64` and `linux/arm64` on Docker Hub and as
`ghcr.io/siesta-tool/siesta`. You only need Docker and about 5 GB of free memory.

```bash
docker run -d --name siesta \
  -e SIESTA_API_PORT=8000 -p 8000:8000 \
  -e MINIO_ROOT_PASSWORD=change-me-please \
  -v siesta-data:/data \
  balaktsis/siesta:latest
```

Startup takes about a minute (`docker logs -f siesta` shows `Uvicorn running`). Then
[check that it runs](#check-that-it-runs).

![All-in-one image](../assets/images/siesta-all-in-one.svg)

### Ports

Every service has a `SIESTA_*_PORT` variable. When the variable is set, the service listens on
`0.0.0.0:<port>`; otherwise it listens on `127.0.0.1` at its internal default port and is reachable
only from inside the container. **Nothing is exposed by default, not even the API.** With Docker's
default bridge network, also publish each port you set with `-p <port>:<port>`; with
`--network host`, setting the variable is enough.

| Process | Port variable | Internal default |
|---|---|---|
| SIESTA API (FastAPI) | `SIESTA_API_PORT` | 8000 |
| Spark application UI (the API's driver) | `SIESTA_SPARK_UI_PORT` | 4040 |
| Spark master (RPC, for external workers), `embedded` only | `SIESTA_SPARK_MASTER_PORT` | 7077 |
| Spark master web UI, `embedded` only | `SIESTA_SPARK_MASTER_UI_PORT` | 8080 |
| Spark worker web UI, `embedded` only | `SIESTA_SPARK_WORKER_UI_PORT` | 8081 |
| MinIO S3 API | `SIESTA_MINIO_PORT` | 9000 |
| MinIO web console | `SIESTA_MINIO_CONSOLE_PORT` | 9001 |

All data (MinIO objects, Spark scratch space, `output/` with tasks and results) lives in the
`/data` volume: back it up to back up SIESTA. The Spark jars are baked in, so the container needs
no internet access at runtime.

### Where Spark runs

`SIESTA_SPARK_MASTER` decides where Spark runs:

| Value | Spark processes in the container | Use it for |
|---|---|---|
| `local[*]` (default) or `local[N]` | none: Spark runs inside the API process, on all or N CPUs | a single host; fastest startup, least memory |
| `embedded` | a Spark master and a worker | sizing executors explicitly, or [adding external workers](#external-spark-workers) |
| `spark://host:port` | none | an [external Spark cluster](#external-spark-cluster) |

In local mode only `SPARK_DRIVER_MEMORY` and `SPARK_SHUFFLE_PARTITIONS` apply.

### Environment variables

| Variable | Default | Description |
|---|---|---|
| `SIESTA_SPARK_MASTER` | `local[*]` | `local[*]`, `local[N]`, `embedded` or `spark://host:port`. |
| `SIESTA_S3_ENDPOINT` | in-container MinIO | S3 endpoint for SIESTA and its executors. Set it with an external Spark master, to an address the executors can reach. |
| `SIESTA_*_PORT` | unset | See [Ports](#ports). Ports must be distinct; master/worker ports are ignored unless `embedded`. |
| `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` | `minioadmin` / `minioadmin` | Storage credentials, also used by SIESTA (password ≥ 8 characters). **Change them.** |
| `SPARK_DRIVER_MEMORY` | `4g` | Heap of the API's Spark driver. In local mode all Spark work runs here. |
| `SPARK_WORKER_CORES` / `SPARK_WORKER_MEMORY` | `4` / `8g` | What the in-container worker offers (`embedded`). |
| `SPARK_DAEMON_MEMORY` | `1g` | Heap of the Spark master and worker daemons (`embedded`). |
| `SPARK_EXECUTOR_CORES` / `SPARK_EXECUTOR_MEMORY` | `2` / `3g` | Size of each executor (`embedded` or external cluster). |
| `SPARK_EXECUTOR_MEMORY_OVERHEAD` | `512m` | Off-heap memory per executor (`embedded` or external cluster). |
| `SPARK_CORES_MAX` | unset | Cap on the total cores SIESTA uses (`embedded` or external cluster). |
| `SPARK_SHUFFLE_PARTITIONS` | unset | Fixed `spark.sql.shuffle.partitions` / `spark.default.parallelism`. |
| `SPARK_DRIVER_HOST` | unset | Address external executors use to reach the driver; the driver then binds to `0.0.0.0`. |
| `SPARK_DRIVER_PORT` / `SPARK_BLOCKMANAGER_PORT` | unset (random) | Fixed driver ports, so they can be published. |
| `SIESTA_CONFIG_OVERRIDE` | unset | Path to a mounted JSON file merged into the [system configuration](../configuration/system.md) (e.g. `s3_region`, `kafka_bootstrap_servers`, `module_defaults`). `s3_access_key`, `s3_secret_key`, `api` and `spark_master` are managed by the container and ignored. |
| `SIESTA_CORS_ORIGINS` | unset | Browser origins allowed to call the API from another origin, comma-separated, e.g. `http://localhost:5173` for a development copy of the UI; `*` allows any. Not needed for the [web UI](ui.md) service. |
| `SIESTA_ADMIN_TOKEN` | unset | When set, [changing settings at runtime](../configuration/runtime.md) needs it in the `X-Siesta-Admin-Token` header. The keys the container manages are locked. Changes are kept in `/data/output/system/overrides.json`. |

Rough memory need with the defaults: about **5 GB in local mode** (4g driver + about 1g other);
with `embedded`, 4g driver + 8g worker + 2g daemons + about 1g other, i.e. about 15 GB. Invalid
settings (a bad or clashing port, a short password) stop the container at startup with an error in
the logs.

### With docker compose

The SIESTA repository ships a compose file and an `.env.example` for the all-in-one image:

```bash
git clone https://github.com/siesta-tool/siesta.git
cd siesta/siesta/dockerbase/AllInOne
cp .env.example .env      # ports, passwords, Spark sizing
docker compose up -d
```

Besides SIESTA, it starts the [web UI](ui.md) on <http://localhost:3000>. The UI's server calls the
API over the compose network, so keep `SIESTA_API_PORT` set (as in `.env.example`).
`SIESTA_UI_PORT` and `SIESTA_UI_IMAGE` change the UI's host port and image.

### External Spark cluster

To run SIESTA's Spark work on an existing Spark standalone cluster:

```bash
docker run -d --name siesta \
  -e SIESTA_SPARK_MASTER=spark://<cluster-host>:7077 \
  -e SIESTA_API_PORT=8000 -p 8000:8000 \
  -e SIESTA_MINIO_PORT=9000 -p 9000:9000 \
  -e SIESTA_S3_ENDPOINT=http://<this-host>:9000 \
  -e SPARK_DRIVER_HOST=<this-host> \
  -e SPARK_DRIVER_PORT=7078 -e SPARK_BLOCKMANAGER_PORT=7079 -p 7078:7078 -p 7079:7079 \
  -v siesta-data:/data -e MINIO_ROOT_PASSWORD=change-me-please \
  balaktsis/siesta:latest
```

`<this-host>` is this machine's address as seen from the cluster. The executors connect back to the
driver (`SPARK_DRIVER_*`) and read and write data through `SIESTA_S3_ENDPOINT`, which can also point
to another S3 service. The workers need the same Spark 4.0.1 / Python 3.12 setup
(`/usr/bin/python3.12`), which the `balaktsis/siesta-spark` image provides.

### External Spark workers

To add workers on other machines to the in-container master instead, set
`SIESTA_SPARK_MASTER=embedded`, publish `SIESTA_SPARK_MASTER_PORT`, set the same `SPARK_DRIVER_*`
and S3 variables as above, and start each worker from `balaktsis/siesta-spark`:

```bash
docker run -d --name siesta-worker --network host \
  -e SPARK_WORKER_CORES=8 -e SPARK_WORKER_MEMORY=16g \
  -e SPARK_USER=spark -e PYSPARK_PYTHON=/usr/bin/python3.12 \
  balaktsis/siesta-spark:latest \
  /opt/spark/bin/spark-class org.apache.spark.deploy.worker.Worker spark://<this-host>:<master port>
```

`--network host` lets the worker advertise an address the driver and the other executors can reach.
The same command adds workers to any external Spark standalone cluster. For a fully multi-node
deployment, [Option C](#option-c-several-machines-docker-swarm) is usually simpler.

## Option B: Docker Compose

The repository's root `docker-compose.yml` runs the API **from your working copy** (mounted at
`/workspace`), next to MinIO and Spark:

```bash
git clone https://github.com/siesta-tool/siesta.git
cd siesta
docker compose up -d siesta-api
```

This starts `siesta-api`, `minio`, `spark-master` and `spark-worker`. To add the
[web UI](ui.md) on <http://localhost:3000>, start its service too:

```bash
docker compose up -d siesta-ui
```

The UI image is pulled from Docker Hub; it is built in its own repository,
[siesta-ui](https://github.com/siesta-tool/siesta-ui). The API starts with
`config/siesta.docker.config.json`, which uses the compose service names as host names (`minio`,
`kafka`) and runs Spark inside the API process (`local[*]`); set `"spark_master":
"spark://spark-master:7077"` to use the compose cluster instead. To start with another file:

```bash
SIESTA_CONFIG=/workspace/config/my.config.json docker compose up -d siesta-api
```

The **Kafka** broker (with ZooKeeper) is not started by default; see
[Streaming ingestion](../usage/indexing.md#streaming-ingestion-from-kafka).

| Service | Host ports |
|---|---|
| `siesta-api` | `8000` (API), `4040` (Spark application UI) |
| `siesta-ui` | `3000` (web UI; `SIESTA_UI_PORT`) |
| `spark-master` | `7077` (RPC), `8085` (web UI) |
| `spark-worker` | `8082` (web UI) |
| `spark-worker2` | `8083` (web UI) |
| `minio` | `9000` (S3 API), `9001` (console) |
| `kafka` | `9092` (from the host), `9093` (from containers) |
| `zookeeper` | `2181` |

Each worker offers 12 cores and 12G by default (override with `SPARK_WORKER_CORES` /
`SPARK_WORKER_MEMORY`). The API writes tasks and results to `./output` in your working copy.

!!! tip "Working on the code"
    After a code change, `docker compose restart siesta-api`; follow the logs with
    `docker compose logs -f siesta-api`. After changing a Dockerfile or a `requirements.txt`,
    rebuild the images, Spark first:
    `docker compose build spark-master && docker compose build siesta-api`.

## Option C: several machines (Docker Swarm)

[`docker-compose.distributed.yml`](https://github.com/siesta-tool/siesta/blob/main/docker-compose.distributed.yml)
deploys the same services as a Docker Swarm stack, with the driver and executor sizing set on
`siesta-api` (`SPARK_DRIVER_HOST`, `SPARK_DRIVER_PORT`, `SPARK_BLOCKMANAGER_PORT`,
`SPARK_DRIVER_MEMORY`, `SPARK_EXECUTOR_*`, `SPARK_CORES_MAX`, `SPARK_SHUFFLE_PARTITIONS`) and
per-node placement constraints.

```bash
# 1. Label the nodes (node-name-1 ... node-name-4)
docker node update --label-add host=node-name-1 <node>
# 2. Every node pulls balaktsis/siesta-api, balaktsis/siesta-spark and balaktsis/siesta-ui
#    from Docker Hub.
#    To run modified images, push your own builds and change the image: fields.
# 3. On the node that runs siesta-api, create a writable output directory in the repository
#    (Swarm does not create bind-mount sources; the API runs as UID 1001)
mkdir -p output && chmod a+rwx output
# 4. Deploy
docker stack deploy -c docker-compose.distributed.yml siesta
```

The values in that file are sized for the reference cluster; adjust them to your workers. The stack
includes the web UI on port 3000.

## Option D: from source

To run SIESTA without a container you need **Python 3.12** and **Java 17 or later**. MinIO can
still come from Compose:

```bash
git clone https://github.com/siesta-tool/siesta.git
cd siesta
docker compose up -d minio
python3.12 -m venv .venv && source .venv/bin/activate
python siesta/install_dependencies.py      # installs every requirements.txt under siesta/
python main.py --config config/siesta.config.json
```

`config/siesta.config.json` points at `localhost` (`http://localhost:9000`, `localhost:9092`) and
runs Spark inside the process (`local[*]`). At startup the Spark session requests the Delta Lake,
`hadoop-aws`, AWS SDK and Spark-Kafka packages from Maven Central, so the first start needs
internet access. With a Spark cluster, the executors must run the same Python version as the driver.

## Check that it runs

Startup takes about a minute. Then this returns `"status":"ok"`:

```bash
curl http://localhost:8000/health
```

The answer also holds `api_version`, the version of the [API contract](../usage/api.md#the-api-contract).
Every endpoint can be tried from the browser at <http://localhost:8000/docs>, and
`curl http://localhost:8000/system/status` shows the state of Spark, storage and the tasks. If you
started the [web UI](ui.md), open <http://localhost:3000>. Next: the [Quickstart](quickstart.md).
