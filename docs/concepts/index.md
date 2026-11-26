# Concepts

This section explains how SIESTA is built and what it assumes about your data.

- [Architecture](architecture.md) — layers, modules, request flow, and how the indices are built.
- [Storage layout](storage.md) — the tables SIESTA keeps per log, with their schemas.
- [Assumptions & limitations](assumptions.md) — data model assumptions, semantics, and known issues.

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
