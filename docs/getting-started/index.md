# Getting started

SIESTA needs three things: the **SIESTA process** (API, modules and the Spark driver), **Apache
Spark** for computation, and **S3-compatible object storage** (MinIO by default) for the indexes.
Spark runs inside the SIESTA process by default, so a single container is enough to start. Kafka is
needed only for streaming ingestion.

| Option | What you get | Best for |
|---|---|---|
| [All-in-one image](installation.md#option-a-all-in-one-docker-image) | API, Spark and MinIO in one container, about 5 GB of memory (its compose file adds the web UI) | Trying SIESTA, demos, a single machine |
| [Clone and Docker Compose](installation.md#option-b-docker-compose) | The API runs your working copy, next to MinIO, a Spark cluster and (optionally) the web UI and Kafka | Development, streaming |
| [Docker Swarm](installation.md#option-c-several-machines-docker-swarm) | The same services spread over several machines | Large logs, scale-out experiments |
| [From source](installation.md#option-d-from-source) | A Python process against your own MinIO and Spark | Developing SIESTA itself |

Once SIESTA runs, follow the [Quickstart](quickstart.md) to index a small log and ask questions
about it, or open the [web UI](ui.md), [siesta-ui](https://github.com/siesta-tool/siesta-ui), which
covers every module from the browser.
