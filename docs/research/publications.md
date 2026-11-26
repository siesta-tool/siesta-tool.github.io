# Publications

Papers are listed from the most recent. The summaries paraphrase each paper's abstract; follow the
DOI for the full text, experimental setup and numbers. BibTeX entries are on
[Citing SIESTA](citing.md).

## Adaptive multiperspective indexing (SIESTA-MP)

**Workload-Adaptive Multiperspective Indexing for Attribute-Aware Queries over Evolving Sequence
Databases.**
Christos Balaktsis, Neron Michail Panagiotopoulos, Anastasios Gounaris, et al.
Research Square preprint, 2026. Under review at *The VLDB Journal*.
DOI: [10.21203/rs.3.rs-11638172/v1](https://doi.org/10.21203/rs.3.rs-11638172/v1)

Extends SIESTA's case-centric pair indexing to attribute-aware (multiperspective) pattern queries,
deciding adaptively, from the observed query workload, which perspectives to materialise as the
sequence database evolves.

!!! note
    The adaptive multiperspective indexing of SIESTA-MP is not part of the `main` branch documented on
    this site. The preprint has not been peer reviewed.

## Branched declarative constraints

**Discovering Comprehensive Branched Declarative Process Constraints.**
Christos Balaktsis, Ioannis Mavroudopoulos, Marco Comuzzi, Anastasios Gounaris, Fabrizio Maria Maggi.
*Business Process Management Forum (BPM 2025 Forum)*, LNBIP, pp. 147–164, Springer, 2025.
DOI: [10.1007/978-3-032-02929-4_9](https://doi.org/10.1007/978-3-032-02929-4_9)

On the discovery of branched Declare constraints, whose parameters are sets of activities. SIESTA's
miner exposes branched discovery through the `branching_*` options (see
[Mining → Branched constraints](../usage/mining.md#branched-constraints)).

## Declarative process mining with SIESTA (journal version)

**Declarative process mining in big data scenarios using an application-agnostic framework.**
Ioannis Mavroudopoulos, Christos Balaktsis, Konstantinos Varvoutas, Georgia Kougka,
Anastasios Gounaris, Marco Comuzzi.
*Process Science* 2, article 6, 2025.
DOI: [10.1007/s44311-025-00013-9](https://doi.org/10.1007/s44311-025-00013-9) (open access)

Key points from the abstract:

- builds on SIESTA, an application-agnostic pattern analysis framework, instead of an ad-hoc system,
  to extract the **full set of Declare constraints** from large event logs, more efficiently and
  scalably than ad-hoc competitors;
- makes the approach **incremental**, for logs that are very large or continuously updated with new
  batches of events;
- extends it to mine **temporal violations** of Declare constraints to support variant analysis.

## Declarative process discovery on SIESTA

**Exploiting General Purpose Big-Data Frameworks in Process Mining: The Case of Declarative Process
Discovery.**
Ioannis Mavroudopoulos, Konstantinos Varvoutas, Georgia Kougka, Anastasios Gounaris, Marco Comuzzi.
*Business Process Management (BPM 2024)*, Kraków, Poland, pp. 185–202, Springer, 2024.
DOI: [10.1007/978-3-031-70396-6_11](https://doi.org/10.1007/978-3-031-70396-6_11) ·
[experiments](https://github.com/mavroudo/SIESTA-BPM-experiments)

Shows that Declare constraint extraction can be built on SIESTA's indices and query processor; the
abstract reports that the approach significantly outperforms the existing Declare Miner and MINERful
solutions.

## Cloud-native pattern detection

**A Comprehensive Scalable Framework for Cloud-Native Pattern Detection with Enhanced
Expressiveness.**
Ioannis Mavroudopoulos, Anastasios Gounaris.
arXiv:2401.09960 [cs.DB], 2024.
DOI: [10.48550/arXiv.2401.09960](https://doi.org/10.48550/arXiv.2401.09960)

Integrates a CEP engine into a query processor on top of decoupled storage with inverted indices
(S3/MinIO as an alternative to Cassandra), with incremental indexing and explanations for
non-answers. Per the abstract, the system detects large complex patterns within seconds where ELK
times out after 10 minutes, and significantly outperforms solutions based on FlinkCEP and
`MATCH_RECOGNIZE` SQL queries. This design is the basis of the current query processor (see
[Pattern language](../usage/pattern-language.md#how-patterns-are-evaluated)).

## SIESTA

**SIESTA: A Scalable InfrastructurE of Sequential paTtern Analysis.**
Ioannis Mavroudopoulos, Anastasios Gounaris.
*IEEE Transactions on Big Data* 9(3), pp. 975–990, 2023.
DOI: [10.1109/TBDATA.2022.3229092](https://doi.org/10.1109/TBDATA.2022.3229092)

Introduces SIESTA: an architecture relying on inverted indices built during preprocessing, and a
query processor for sequential pattern analysis tasks over large event logs.

## Precursor

**Sequence detection in event log files.**
Ioannis Mavroudopoulos, Theodoros Toliopoulos, Christos Bellas, Andreas Kosmatopoulos,
Anastasios Gounaris.
*Proceedings of the 24th International Conference on Extending Database Technology (EDBT 2021)*,
pp. 85–96, OpenProceedings.org.
[PDF](https://datalab.csd.auth.gr/~gounaris/2021EDBT.pdf)

Proposes a system architecture for incrementally maintaining indices that enable fast detection of
arbitrary sequences in large activity logs, and investigates alternatives for index building.

---

*Missing a paper? Use the edit button at the top of this page to add it.*
