# Architecture

![SIESTA architecture](../assets/images/siesta-architecture.png)

## Layers

| Layer | Code | Responsibility |
|---|---|---|
| Entry points | `main.py`, `siesta/siesta.py`, `siesta/api/router.py`, `ui/` | Choose API or CLI mode; register module routes with FastAPI; Streamlit UI over the API. |
| Core | `siesta/core/` | `app.py` (bootstrap and module discovery), `config.py` (system configuration), `sparkManager.py` (Spark session), `storageFactory.py` (storage manager selection), `interfaces.py` (`SiestaModule`, `StorageManager`), `logger.py` (timing). |
| Data model | `siesta/model/` | Event and pair schemas, field mappings (`DataModel.py`), table paths and log metadata (`StorageModel.py`). |
| Modules | `siesta/modules/<name>/main.py` | Indexing, querying, mining, analyser, manager. |
| Storage | `siesta/storage/<Backend>/` | Storage manager implementations; currently `S3/S3Manager.py` (Delta Lake on S3/MinIO). |
| Infrastructure | `siesta/dockerbase/`, compose files | Spark, MinIO, Kafka, API and all-in-one images. |

## Start-up and request flow

1. `main.py` calls `siesta.main(args)`. If the first argument is a module name, SIESTA runs in **CLI
   mode**; otherwise it starts the **API**.
2. `Siesta.startup()` loads the [system configuration](../configuration/system.md), creates the Spark
   session, creates the storage manager from `storage_type`, and **discovers modules** by importing
   every `siesta.modules.*.main` and instantiating each `SiestaModule` subclass found there.
3. In API mode, `router.startup()` asks every module for `register_routes()` and mounts each route at
   `/<module class name in lower case>/<endpoint>`, then serves FastAPI with uvicorn. In CLI mode the
   module whose `name` matches the argument gets `cli_run(args)`.
4. A module reads and writes data only through the global storage manager and runs its computation
   on the shared Spark session.

## The all-in-one deployment

![All-in-one image](../assets/images/siesta-all-in-one.svg)

The editable source of this diagram (with a second page showing the typical workflows) is
[`diagrams/siesta-architecture.drawio`](https://github.com/siesta-tool/siesta-tool.github.io/blob/main/diagrams/siesta-architecture.drawio)
in the documentation repository.

## The indices

Indexing maintains two inverted indices over the sequence table:

- the **activity index** — for each activity, the events at which it occurs;
- the **pairs index** — for each ordered activity pair `(A, B)`, the occurrences
  `(trace_id, source/target timestamp, source/target position, source/target attributes)`.

Pairs are extracted per trace with the **skip-till-next-match** (STNM) policy
(`createTuples` in `siesta/modules/index/computations.py`): for each pair of activity types
`(A, B)` (including `A = B`), the `A` events are scanned in position order; each `A` is paired with
the **next** `B` after it, provided the two are within the [lookback](../configuration/indexing.md#lookback),
and the next `A` considered must not be earlier than that `B`. In other words, occurrences of the same
pair do not overlap.

Example: in the trace `D B E C D D A C D`, the pair `(D, A)` has a single occurrence, `D@0 → A@6`
(the `D`s at 4 and 5 start before that occurrence ends), while `(D, C)` has `D@0 → C@3` and
`D@4 → C@7`.

For incremental batches, the `last_checked_table` stores, per trace and pair, the timestamp of the last
indexed completion, so new pairs start after it.

The **count table** aggregates the pairs index per `(source, target)` (number of completions and
duration statistics); it serves statistics queries, fast exploration and candidate generation.

### Why pairs?

A pattern `A B C` can only match a trace that contains the pairs `(A,B)`, `(A,C)` and `(B,C)`. The
query processor therefore uses the pairs index to discard traces cheaply and runs the expensive,
fully expressive CEP matching only on the remaining ones; see
[How patterns are evaluated](../usage/pattern-language.md#how-patterns-are-evaluated). The design and
its evaluation are described in the [publications](../research/publications.md).
