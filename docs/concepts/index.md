# Concepts

This section explains how SIESTA is built and what it assumes about your data.

- [Architecture](architecture.md): the process, its managers and modules, how a request runs, and
  how the indexes are built.
- [Storage and files](storage.md): the tables SIESTA keeps per log, and the local files it writes.
- [Assumptions & limitations](assumptions.md): data model assumptions, semantics, and known
  limitations.

## Terminology

Event log
:   A collection of events grouped into traces. In SIESTA a log is identified by
    (`storage_namespace`, `log_name`).

Trace
:   The sequence of events of one case (`trace_id`), ordered by `position`.

Event
:   One occurrence of an **activity** in a trace, with a `position`, an optional `start_timestamp`
    and optional string `attributes`.

Activity pair
:   An ordered pair `(A, B)` of activities such that an `A` event is followed by a `B` event in the
    same trace within the lookback. Pairs are the unit of SIESTA's main index.

Namespace
:   A container for logs. With the S3 backend it is a bucket; each log is a folder inside it.

Batch
:   An uploaded file of a log that waits to be indexed. Batches are indexed oldest first, each
    completely or not at all.

Task
:   One request (or command-line run) executed independently of its connection, identified by a
    pid. Its record and result are kept in `output/tasks`.

Module
:   A package under `siesta/modules/` that adds API endpoints and a command-line job, discovered at
    startup.
