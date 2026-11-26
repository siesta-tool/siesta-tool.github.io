# Usage

SIESTA's functionality is organised in **modules**. Each module is discovered automatically at
start-up and is available both through the REST API and, except the log manager, as a CLI job.

![Typical workflows](../assets/images/siesta-workflows.svg)

| Module | API prefix | CLI name | Purpose |
|---|---|---|---|
| Indexing | `/indexing` | `indexer` | Ingest logs (batch or Kafka) and maintain the indices |
| Querying | `/querying` | `executor` | Statistics, detection and exploration queries |
| Mining | `/mining` | `miner` | Incremental Declare constraint discovery |
| Analyser | `/analyser` | `analyser` | Process analysis, group comparison, model discovery |
| Log manager | `/manager` | – | List, inspect, query and delete stored logs |

## Two ways to run a module

=== "REST API"

    Start SIESTA without a module name and call the endpoints:

    ```bash
    python3 main.py --config config/siesta.config.json
    # FastAPI docs: http://localhost:8000/docs
    ```

    Routes are registered as `/<module class name in lower case>/<endpoint>`, plus `GET /health`.
    See the [API reference](api.md).

=== "Command line"

    Pass the module name and its task configuration file:

    ```bash
    python3 main.py --config <system_config.json> <module> --<module>_config <task_config.json>
    ```

    | Module | Command |
    |---|---|
    | Indexing | `python3 main.py --config config/siesta.config.json indexer --index_config config/index.config.json` |
    | Querying | `python3 main.py --config config/siesta.config.json executor --query_config config/query.config.json` |
    | Mining | `python3 main.py --config config/siesta.config.json miner --mining_config config/mining.config.json` |
    | Analyser | `python3 main.py --config config/siesta.config.json analyser --analyser_config config/analyser.config.json` |

    The process starts Spark, runs the job and exits (a streaming indexing job keeps running until
    interrupted). In CLI mode the querying and analyser task configurations need a `method` key to
    pick the query type or analysis.

## Typical order

1. [Index](indexing.md) a log (and keep indexing new batches as they arrive).
2. Run [queries](querying.md), [mining](mining.md) or [analyses](analyser.md) on the same
   `log_name` and `storage_namespace`.
3. File outputs (mining CSVs, analyser CSV/HTML/model files) are written under `output/` on the
   machine running the API/driver; indices and mined constraints stay in storage.
