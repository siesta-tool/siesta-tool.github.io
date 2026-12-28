# Architecture

![SIESTA architecture: the API and its modules run as tasks and run Spark jobs over tables behind an abstract StorageManager](../assets/images/siesta-architecture.svg)

SIESTA is **one Python process**. It serves the API, loads the modules and drives Spark, which runs
inside that process by default or on a standalone cluster. Modules reach each log's tables through
the abstract `StorageManager`. The default backend, `S3Manager`, keeps them under
`<storage_namespace>/<log_name>/` in MinIO or another S3-compatible store;
[other backends](../extending/storage.md) can be added.

## Components

| Component | Code | Responsibility |
|---|---|---|
| Entry point | `main.py`, `siesta/siesta.py` | Starts the API, or runs one module from the command line. |
| Application | `siesta/core/app.py` | Starts the system manager, discovers and starts the modules. |
| API | `siesta/api/router.py` | Turns module routes into FastAPI endpoints and wraps them as tasks; adds the `X-Siesta-API-Version` header and CORS. |
| API contract | `siesta/api/contract.py`, `siesta/api/openapi.py` | The response models and the version of the [API contract](../usage/api.md#the-api-contract); writes `openapi.json`. |
| System manager | `siesta/core/systemManager.py` | Owns the system configuration and what is built from it: file manager, task manager, Spark session, storage manager. Rebuilds only what a setting change needs. |
| Configuration | `siesta/core/config.py` | `SystemConfig`: every setting, its default, environment variable and `apply` level. |
| File manager | `siesta/core/fileManager.py` | All local files: task results, scratch files, the overrides file, logs. |
| Task manager | `siesta/core/taskManager.py` | Runs requests as tasks: pids, queueing, records, cancellation, per-log locks. |
| Task logs | `siesta/core/taskLogs.py` | Makes logging task-aware: tags console lines with the task, and writes each task's [log](../usage/tasks.md#task-logs). |
| Events | `siesta/core/events.py` | In-process notifications, e.g. `log.indexed` and `pipeline.finished`, which the watchdog listens to. |
| Spark manager | `siesta/core/sparkManager.py` | The Spark session (local or cluster) and the code shipped to executors. |
| Storage factory | `siesta/core/storageFactory.py` | Picks the `StorageManager` for `storage_type`. |
| Interfaces | `siesta/core/interfaces.py` | `SiestaModule` and `StorageManager`. |
| Data model | `siesta/model/` | Event, pair and constraint schemas, field mappings, table paths and log metadata. |
| Modules | `siesta/modules/<name>/` | `indexing`, `querying`, `generation`, `mining`, `analyser`, `pipelines`, `manager`, `tasks`, `system`. |
| Storage | `siesta/storage/S3/` | `S3Manager`: Delta Lake and Parquet on S3/MinIO. |
| Web UI | [siesta-ui](https://github.com/siesta-tool/siesta-ui) (own repository) | The [web UI](../getting-started/ui.md), built against the API contract. |

## Startup

1. `main.py` calls `siesta.main(args)`. If a module name is given, SIESTA runs that module once
   (**command-line mode**); otherwise it starts the **API**. Logging is made task-aware first.
2. `Siesta.startup()` reads the file given with `--config` and creates the **system manager**,
   which composes the [configuration layers](../configuration/system.md#layers) (defaults,
   environment, file, overrides).
3. The system manager installs the **file manager** and the **task manager**, which marks tasks of
   processes that ended as `interrupted`. Then it starts the **Spark session** and creates the
   **storage manager**. Command-line modules that do not need them (`tasks`, `system`) skip Spark
   and storage.
4. SIESTA **discovers modules** by importing every `siesta.modules.<name>.main` and instantiating
   each `SiestaModule` subclass defined there; no registration is needed. The folder name is the
   module's name.
5. In API mode, the router asks every module for `register_routes()`, mounts each route at
   `/<name>/<endpoint>`, wraps it as a task, calls each module's `serve()` hook (the pipelines
   module starts its watchdog there), and serves the app with uvicorn.

## How a request runs

```mermaid
flowchart LR
    C[Client] -->|HTTP| R[Router]
    R -->|pid at once| C
    R --> TM[Task manager]
    TM -->|slot free| M[Module handler]
    M -->|log_lock for writes| SM[StorageManager]
    M --> SP[Spark jobs<br/>job group = pid]
    SP <--> SM
    M --> FM[File manager<br/>output/results/pid]
    TM -->|record + result| T[(output/tasks)]
```

- **Every request is a task.** The router submits the handler to the task manager and answers at
  once with the pid in the `X-Siesta-PID` header; the body follows when the task ends. At most
  `max_concurrent_tasks` tasks run at once; the others wait in the queue. See [Tasks](../usage/tasks.md).
- **Requests that change the same log wait for each other** through `log_lock(namespace, log)`;
  different logs are processed in parallel.
- **Spark jobs are tagged with the task's pid**, so cancelling a task cancels its Spark jobs.
  Writes that must not be cut off halfway run outside that job group.
- **Modules use shared services** (`self.storage`, `self.files`, `self.system_config`) that always
  return the current instances, because the system manager may replace them at runtime.
- **Module state is per request.** One module object serves concurrent requests, so a request keeps
  its state in local variables or a run object (`IndexRun`, `MiningRun`, `AnalysisRun`,
  `GenerationRun`, `PipelineRun`).
- **Each task has its own log.** Lines logged in a task's thread, or in a thread bound to it (such as
  a pipeline's node workers), are appended to `output/tasks/<pid>.log`.

## Pipelines and the watchdog

A [pipeline](../usage/pipelines.md) run is one task. Its nodes call the same entry points as the
endpoints (`Querying`, `MiningRun`, `AnalysisRun`), on worker threads bound to the task, so they
compute what the endpoints compute and are cancelled with the task. The **watchdog** is a thread of
the API process that starts pipelines on their triggers. Indexing publishes `log.indexed` events
in the process; the watchdog also reads log metadata periodically, to notice indexing done by
other processes. If several processes share `output/`, a lock file elects the one that starts
runs.

## Runtime reconfiguration

Each setting declares what a change needs (`live`, `storage`, `spark` or `process`). For `storage`
and `spark` changes, the system manager **drains** SIESTA: it pauses task execution (new tasks
queue), waits for the running ones (or cancels them with `force`), recreates Spark and/or the
storage manager, and resumes. If the new settings fail, the previous ones are restored. See
[Changing settings at runtime](../configuration/runtime.md).

## Fault tolerance

- **Indexing is atomic per file.** Before an indexing step writes, the storage manager records the
  version of each Delta table it will change in an **indexing journal**
  (`<log>/indexing_journal/`). If the step fails, is cancelled or SIESTA is killed, the tables are
  restored to those versions, at once or when the next run finds the unfinished journal entry.
  A file that was completely indexed but not yet removed from the queue is recognised and not
  indexed twice.
- **Streams resume from checkpoints.** Each streaming query keeps its checkpoint. The sequence and
  pair steps of a micro-batch are journaled like file indexing, and the activity index skips
  micro-batches it has already written, so a micro-batch replayed after a crash is not indexed
  twice.
- **Mining is restartable.** The mining watermark is cleared while constraints are rewritten, so an
  interrupted run makes the next one mine all traces again.
- **Tasks survive restarts.** Records, results and logs are files in `output/tasks`. Each process holds a
  lock file while it lives, so other processes can tell that its unfinished tasks were
  interrupted.

## The all-in-one deployment

![All-in-one image](../assets/images/siesta-all-in-one.svg)

The editable source of this diagram (with a second page showing the typical workflows) is
[`diagrams/siesta-architecture.drawio`](https://github.com/siesta-tool/siesta-tool.github.io/blob/main/diagrams/siesta-architecture.drawio)
in the documentation repository.

## The indexes

Indexing maintains two inverted indexes over the sequence table:

- the **activity index**: for each activity, the events at which it occurs;
- the **pairs index**: for each ordered activity pair `(A, B)`, the occurrences
  `(trace_id, source/target timestamp, source/target position, source/target attributes)`.

Pairs are extracted per trace with the **skip-till-next-match** (STNM) policy
(`siesta/modules/indexing/computations.py`): for each pair of activity types `(A, B)` (including
`A = B`), the `A` events are scanned in position order; each `A` is paired with the **next** `B`
after it, provided the two are within the [lookback](../configuration/indexing.md#lookback), and
the next `A` considered must not be earlier than that `B`. In other words, occurrences of the same
pair do not overlap.

Example: in the trace `D B E C D D A C D`, the pair `(D, A)` has a single occurrence, `D@0 → A@6`
(the `D`s at 4 and 5 start before that occurrence ends), while `(D, C)` has `D@0 → C@3` and
`D@4 → C@7`.

For incremental batches, the `last_checked_table` stores, per trace and pair, the timestamp and
position of the last indexed completion, so new pairs start after it.

The **count table** aggregates the pairs index per `(source, target)`: number of completions and
duration statistics in seconds, merged with every new batch. It serves statistics queries, fast
exploration and candidate generation.

### Why pairs?

A pattern `A B C` can only match a trace that contains the pairs `(A,B)`, `(A,C)` and `(B,C)`. The
query processor therefore uses the pairs index to discard traces cheaply and runs the expensive,
fully expressive CEP matching only on the remaining ones; see
[How patterns are evaluated](../usage/pattern-language.md#how-patterns-are-evaluated). The design and
its evaluation are described in the [publications](../research/publications.md).
