# Usage

SIESTA's functionality is organised in **modules**. Each is discovered automatically at startup and
is available through the REST API and, except the log manager, from the command line. A module's
name is the prefix of its URLs and its name on the command line.

![Typical workflows](../assets/images/siesta-workflows.svg)

| Module | API prefix and CLI name | Purpose |
|---|---|---|
| [Indexing](indexing.md) | `indexing` | Upload files and index them, or stream from Kafka |
| [Querying](querying.md) | `querying` | Statistics, detection and exploration of [patterns](pattern-language.md) |
| [Generation](generation.md) | `generation` | Synthetic logs, learnt from a log or built from a specification |
| [Mining](mining.md) | `mining` | Incremental Declare constraint discovery |
| [Analyser](analyser.md) | `analyser` | Process analysis, group comparison, model discovery |
| [Pipelines](pipelines.md) | `pipelines` | Chain methods into pipelines, started by triggers; conditions raise alerts |
| [Log manager](manager.md) | `manager` (API only) | List, inspect, query and delete stored logs |
| [Tasks](tasks.md) | `tasks` | Follow, retrieve, read the logs of and cancel the requests of the other modules |
| [System](../configuration/runtime.md) | `system` | Show and change the system configuration while SIESTA runs |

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
| `POST /generation/run` | Learns the profile of a reference log (or reads a specification), draws new traces, and stores them as an uploaded file of a new log | `sequence_table` or uploaded files | the file, in the new log |
| `POST /mining/run` | Mines the traces that changed since the last run and updates the stored constraints | `sequence_table`, `activity_index` | `declare_constraints/`, CSV in `output/results/<pid>/` |
| `POST /analyser/<method>` | Runs one analysis, group comparison or model discovery | `sequence_table` | result file in `output/results/<pid>/` |
| `POST /pipelines/run` | Runs the nodes of a pipeline, each as its endpoint would | as its nodes | outputs in `output/results/<pid>/`, alerts in `output/pipelines/` |
| `/manager/<action>` | Lists, inspects or deletes logs; runs read-only SQL on their tables | any table | – |
| `/tasks/<action>` | Lists, inspects, retrieves, reads the logs of or cancels the tasks of the other requests | `output/tasks` | – |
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

    Each module also runs as a one-off job. The module name, the same as in its URLs, comes first,
    and its request file follows `--<module>_config`:

    ```bash
    python main.py <module> --config config/siesta.config.json --<module>_config <file.json>
    ```

    | Module | Sample file |
    |---|---|
    | `indexing` | [`config/index.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/index.config.json) |
    | `querying` | [`config/query.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/query.config.json) |
    | `generation` | [`config/generation.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/generation.config.json) |
    | `mining` | [`config/mining.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/mining.config.json) |
    | `analyser` | [`config/analyser.config.json`](https://github.com/siesta-tool/siesta/blob/main/config/analyser.config.json) |
    | `pipelines` | a [pipeline definition](pipelines.md#an-example) |

    For example, `python main.py indexing --config config/siesta.config.json --indexing_config
    config/index.config.json`.

    The files take the same keys as the API requests, plus `log_path` for `indexing` and `method`
    for `querying` and `analyser`. Without `log_path`, `indexing` indexes the uploaded files. The
    samples use the bundled log `datasets/groundtruth.csv`: run `indexing` once, then the others in
    any order. For your own log, change `log_name` in each file, and `log_path` and
    `field_mappings` in the index configuration.

    !!! note "Former names"
        Earlier versions called the modules `indexer`, `executor` and `miner` on the command line,
        with the options `--index_config` and `--query_config`. These names still
        work, with a warning, and so do the former names as keys of `module_defaults`.

    The process starts Spark, runs the job and exits (a streaming job keeps running until
    Ctrl+C). These runs are recorded as [tasks](tasks.md) too; Ctrl+C ends a run, which is then
    listed as `interrupted`.

!!! warning "One writer per log"
    Do not change the same log from the command line and the API at the same time: the lock that
    serialises changes to a log is held per process.

## Output files

Indexes and mined constraints stay in storage, and so do generated logs, as uploaded files. Files
that a request produces (mining CSVs, analyser CSV, JSON, HTML, PNG and model files, pipeline
outputs) are written to `output/results/<pid>/`, one folder per task, and are deleted with the task (see [Tasks](tasks.md#history-and-persistence)).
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
