# Usage

SIESTA's functionality is organised in **modules**. Each is discovered automatically at startup and
is available through the REST API and, except the log manager, from the command line.

![Typical workflows](../assets/images/siesta-workflows.svg)

| Module | API prefix | CLI name | Purpose |
|---|---|---|---|
| [Indexing](indexing.md) | `/indexing` | `indexer` | Upload files and index them, or stream from Kafka |
| [Querying](querying.md) | `/querying` | `executor` | Statistics, detection and exploration of [patterns](pattern-language.md) |
| [Mining](mining.md) | `/mining` | `miner` | Incremental Declare constraint discovery |
| [Analyser](analyser.md) | `/analyser` | `analyser` | Process analysis, group comparison, model discovery |
| [Log manager](manager.md) | `/manager` | – | List, inspect, query and delete stored logs |
| [Tasks](tasks.md) | `/tasks` | `tasks` | Follow, retrieve and cancel the requests of the other modules |
| [System](../configuration/runtime.md) | `/system` | `system` | Show and change the system configuration while SIESTA runs |

## How requests work

Index a log once. Every other request names that log and reads its stored tables, not the original
file.

| Request | What SIESTA does | Reads | Writes |
|---|---|---|---|
| `POST /indexing/upload` | Stores a file until the next indexing run | – | the file |
| `POST /indexing/run` | Maps the columns of the uploaded files, orders events within each trace, then updates the indexes | uploaded files or Kafka topic | all index tables |
| `POST /querying/detection` | Uses the pair index to discard traces that cannot match, then checks the pattern on the rest | `pairs_index` | – |
| `POST /querying/statistics` | Looks up counts and durations for each pair of activities in the pattern | `count_table` | – |
| `POST /querying/exploration` | Ranks the activities most likely to follow a pattern | `count_table`, `pairs_index` | – |
| `POST /mining/run` | Mines the traces that changed since the last run and updates the stored constraints | `sequence_table`, `activity_index` | `declare_constraints/`, CSV in `output/results/<pid>/` |
| `POST /analyser/<method>` | Runs one analysis, group comparison or model discovery | `sequence_table` | result file in `output/results/<pid>/` |
| `/manager/<action>` | Lists, inspects or deletes logs; runs read-only SQL on their tables | any table | – |
| `/tasks/<action>` | Lists, inspects, retrieves or cancels the tasks of the other requests | `output/tasks` | – |
| `/system/<action>` | Shows the state of SIESTA, and reads or changes its configuration while it runs | – | `output/system/overrides.json` |

Almost every request runs as a [task](tasks.md): its pid arrives at once in the `X-Siesta-PID`
header, and its result can be retrieved again later. Requests that change the same log wait for
each other; different logs are processed in parallel.

## Two ways to run a module

=== "REST API"

    Start SIESTA without a module name and call the endpoints:

    ```bash
    python main.py --config config/siesta.config.json
    # Swagger: http://localhost:8000/docs
    ```

    See the [API reference](api.md) for every endpoint.

=== "Command line"

    Each module also runs as a one-off job. The module name comes first:

    ```bash
    python main.py <module> --config config/siesta.config.json <module option> <file.json>
    ```

    | Module | Option | Sample file |
    |---|---|---|
    | `indexer` | `--index_config` | [`config/index.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/index.config.json) |
    | `executor` (queries) | `--query_config` | [`config/query.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/query.config.json) |
    | `miner` | `--mining_config` | [`config/mining.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/mining.config.json) |
    | `analyser` | `--analyser_config` | [`config/analyser.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/analyser.config.json) |

    The files take the same keys as the API requests, plus `log_path` for `indexer` and `method`
    for `executor` and `analyser`. Without `log_path`, `indexer` indexes the uploaded files. The
    samples use the bundled log `datasets/groundtruth.csv`: run `indexer` once, then the others in
    any order. For your own log, change `log_name` in each file, and `log_path` and
    `field_mappings` in the index configuration.

    The process starts Spark, runs the job and exits (a streaming job keeps running until
    Ctrl+C). These runs are recorded as [tasks](tasks.md) too; Ctrl+C ends a run, which is then
    listed as `interrupted`.

!!! warning "One writer per log"
    Do not change the same log from the command line and the API at the same time: the lock that
    serialises changes to a log is held per process.

## Output files

Indexes and mined constraints stay in storage. Files that a request produces (mining CSVs,
analyser CSV, JSON, HTML, PNG and model files) are written to `output/results/<pid>/`, one folder
per task, and are deleted with the task (see [Tasks](tasks.md#history-and-persistence)).
`output_path` in a request only names the file. On the command line, the result is also copied to
`<output_path>_<timestamp>.<ext>`, which is never deleted.

## The example log

The usage pages use the small sample log
[`datasets/groundtruth.csv`](https://github.com/siesta-tool/siesta/blob/main/datasets/groundtruth.csv),
with 5 traces and 33 events, indexed as `groundtruth`:

```text
trace_id,activity,timestamp
1,D,2025-06-27T03:42:35
1,A,2025-06-27T03:51:35
...
```

Ordered by timestamp, its traces are:

| trace_id | activities (position 0, 1, 2, ...) |
|---|---|
| 1 | D A D C |
| 2 | B B D A A D A D B |
| 3 | C E A E A |
| 4 | D B E C D D A C D |
| 5 | B A C C B B |

```bash
curl -LO https://raw.githubusercontent.com/siesta-tool/siesta/main/datasets/groundtruth.csv
curl -X POST http://localhost:8000/indexing/upload -F log_name=groundtruth -F log_file=@groundtruth.csv
curl -X POST http://localhost:8000/indexing/run -H "Content-Type: application/json" \
  -d '{"log_name": "groundtruth", "field_mappings": {"csv": {"trace_id": "trace_id", "activity": "activity", "start_timestamp": "timestamp"}}}'
```
