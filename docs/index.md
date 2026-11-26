---
hide:
  - navigation
  - toc
---

# SIESTA { .visually-hidden }

<div class="siesta-hero" markdown>

![SIESTA](assets/images/siesta-logo.png)

**S**calable **I**nfrastructure for s**E**quential pa**T**tern **A**nalysis

Index large and continuously evolving event logs once, then query, mine and analyse them
interactively on Apache Spark.

[Get started](getting-started/index.md){ .md-button .md-button--primary }
[View on GitHub](https://github.com/siesta-tool/siesta){ .md-button }

</div>

## What is SIESTA?

SIESTA is an application-agnostic, open-source framework for sequential event data such as
business-process event logs, system logs or click streams. It ingests events in **batches or as a
Kafka stream**, maintains a set of **incremental inverted indices** (an activity index and an
activity-pair index) on object storage, and uses these indices to answer analytical requests
without rescanning the raw log.

On top of the indices SIESTA offers:

<div class="grid cards" markdown>

-   :material-database-arrow-down: **Indexing**

    ---

    Batch (CSV, XES) and streaming (Kafka, JSON) ingestion into Delta tables on S3/MinIO, with
    incremental updates as new events arrive.

    [:octicons-arrow-right-24: Indexing](usage/indexing.md)

-   :material-magnify: **Pattern querying**

    ---

    Statistics, detection and exploration queries written in a regular-expression-like pattern
    language with alternation, Kleene operators, negation and attribute constraints.

    [:octicons-arrow-right-24: Querying](usage/querying.md)

-   :material-pickaxe: **Declare mining**

    ---

    Incremental discovery of positional, existential, ordered, unordered and negation Declare
    constraints, with optional branched constraints.

    [:octicons-arrow-right-24: Mining](usage/mining.md)

-   :material-chart-timeline-variant: **Process analysis**

    ---

    Directly-follows graphs, loops, durations, bottlenecks, attribute and temporal deviations,
    group comparisons and process-model discovery (DFG, BPMN, Petri nets).

    [:octicons-arrow-right-24: Analyser](usage/analyser.md)

</div>

## Architecture at a glance

![SIESTA architecture](assets/images/siesta-architecture.png)

SIESTA exposes every module both as a **REST API** (FastAPI, with interactive docs under `/docs`)
and as a **command-line job**. A Streamlit **web UI** sits on top of the API. Storage access goes
through a pluggable storage manager (currently S3/MinIO with Delta Lake) and computation runs on
an Apache Spark cluster. See [Architecture](concepts/architecture.md) for details.

## Where to go next

| I want to... | Read |
|---|---|
| Run SIESTA in five minutes | [Installation](getting-started/installation.md) → [Quickstart](getting-started/quickstart.md) |
| Map my own log's columns | [Indexing configuration](configuration/indexing.md) |
| Write pattern queries | [Pattern language](usage/pattern-language.md) and [Querying](usage/querying.md) |
| Understand what SIESTA assumes about my data | [Assumptions & limitations](concepts/assumptions.md) |
| Add my own module or storage backend | [Extending SIESTA](extending/index.md) |
| Cite SIESTA or read the papers | [Publications](research/publications.md) |

---

<small>SIESTA is developed by the [Data Engineering Group of DATALAB](https://datalab.csd.auth.gr/),
School of Informatics, Aristotle University of Thessaloniki, and is released under the MIT License.</small>
