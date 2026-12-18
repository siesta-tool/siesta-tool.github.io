---
hide:
  - navigation
  - toc
---

# SIESTA { .visually-hidden }

<div class="siesta-hero" markdown>

![SIESTA](assets/images/siesta-logo.png)

**S**calable **I**nfrastructure for **E**vent-**S**equence **T**ailored **A**nalysis

Index large and continuously growing event logs once, then query, mine and analyse them
interactively on Apache Spark.

[Get started](getting-started/index.md){ .md-button .md-button--primary }
[Quickstart](getting-started/quickstart.md){ .md-button }
[View on GitHub](https://github.com/siesta-tool/siesta){ .md-button }

</div>

## What is SIESTA?

SIESTA is an open-source, domain-agnostic framework for **any log whose events have a trace ID, an
activity and a timestamp**: orders, support tickets, patient pathways, machine or application logs.
You map your columns to those three fields; SIESTA builds **incremental indexes** on object storage,
and every later request reuses them instead of re-reading the raw log.

It runs on Apache Spark and S3-compatible storage, on one machine or a cluster, and is used through
a **REST API**, a **command line** or a **web UI**.

<div class="grid cards" markdown>

-   :material-database-arrow-down: **Index**

    ---

    CSV, XES or JSON files, or a Kafka stream. New events extend the existing indexes, and each
    file is indexed completely or not at all.

    [:octicons-arrow-right-24: Indexing](usage/indexing.md)

-   :material-magnify: **Query**

    ---

    Patterns with gaps, repetition, alternatives, negation and attribute conditions, answered
    from a pair index that discards non-matching traces early.

    [:octicons-arrow-right-24: Pattern language](usage/pattern-language.md)

-   :material-pickaxe: **Mine**

    ---

    Declare constraints, the rules that traces follow ("every *paid* is followed by
    *shipped*"), incrementally and optionally branched.

    [:octicons-arrow-right-24: Mining](usage/mining.md)

-   :material-chart-timeline-variant: **Analyse**

    ---

    Loops, durations, bottlenecks and deviations, comparison of trace groups, and process models
    (BPMN, Petri net, directly-follows graph).

    [:octicons-arrow-right-24: Process analysis](usage/analyser.md)

-   :material-progress-clock: **Follow**

    ---

    Every request is a task: its pid comes at once, its result survives a dropped connection and
    a restart, and it can be listed and cancelled.

    [:octicons-arrow-right-24: Tasks](usage/tasks.md)

-   :material-tune-variant: **Operate**

    ---

    Change memory, concurrency or module defaults while SIESTA runs; it rebuilds only what the
    change needs.

    [:octicons-arrow-right-24: Runtime settings](configuration/runtime.md)

</div>

## Architecture at a glance

![SIESTA architecture: the API and its modules run as tasks and run Spark jobs over tables behind an abstract StorageManager](assets/images/siesta-architecture.svg)

SIESTA is **one Python process**. It serves the API, loads the modules and drives Spark, which runs
inside that process by default or on a standalone cluster. Each request runs as a task, and modules
reach each log's tables through an abstract storage manager (S3/MinIO with Delta Lake by default).
See [Architecture](concepts/architecture.md) for the details.

## Where to go next

| I want to... | Read |
|---|---|
| Run SIESTA in five minutes | [Installation](getting-started/installation.md) → [Quickstart](getting-started/quickstart.md) |
| Map my own log's columns | [Indexing configuration](configuration/indexing.md) |
| Write pattern queries | [Pattern language](usage/pattern-language.md) and [Querying](usage/querying.md) |
| Get a result after my connection dropped | [Tasks](usage/tasks.md) |
| Tune memory, cores or defaults | [System configuration](configuration/system.md) and [Changing settings at runtime](configuration/runtime.md) |
| Understand what SIESTA assumes about my data | [Assumptions & limitations](concepts/assumptions.md) |
| Add my own module or storage backend | [Extending SIESTA](extending/index.md) |
| Cite SIESTA or read the papers | [Publications](research/publications.md) |

---

<small>SIESTA is developed by the [Data Engineering Group of DATALAB](https://datalab.csd.auth.gr/),
School of Informatics, Aristotle University of Thessaloniki, and is released under the MIT License.</small>
