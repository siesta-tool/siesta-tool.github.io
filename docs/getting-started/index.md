# Getting started

SIESTA needs three things to run: the **SIESTA application** (API and modules), an **Apache
Spark** cluster for computation, and **S3-compatible object storage** (MinIO by default) for the
indices. Kafka is needed only for streaming ingestion.

There are three ways to get these running, from simplest to most flexible:

| Option | What you get | Best for |
|---|---|---|
| [All-in-one image](installation.md#option-a-all-in-one-docker-image) | API + Spark master/worker + MinIO in one container | Trying SIESTA, demos, single machine |
| [Docker Compose stack](installation.md#option-b-docker-compose-stack) | API, Spark master + 2 workers, MinIO, Kafka, ZooKeeper as separate containers | Development, streaming, larger single hosts |
| [Docker Swarm (distributed)](installation.md#option-c-distributed-execution-docker-swarm) | The same services spread over several machines | Large logs, scale-out experiments |
| [From source](installation.md#option-d-from-source) | Python processes against your own Spark/MinIO | Developing SIESTA itself |

Once SIESTA is up, follow the [Quickstart](quickstart.md) to index the sample log and run your
first queries, or open the [Web UI](ui.md).
