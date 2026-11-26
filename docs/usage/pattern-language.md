# Pattern language

All query types take a **pattern**: a regular-expression-like expression over activity labels,
parsed by `siesta/modules/query/parse_seql.py`. Detection evaluates the full pattern with an
embedded complex event processing (CEP) engine, a vendored copy of
[OpenCEP](https://github.com/ilya-kolchinsky/OpenCEP); statistics and exploration use the pairs and
activities the pattern implies.

## Grammar

```text
pattern    ::= or_expr
or_expr    ::= seq_expr ('||' seq_expr)*
seq_expr   ::= element+
element    ::= neg_atom quantifier?
neg_atom   ::= ('!' | '^') atom | atom          # negation prefix
quantifier ::= '*' | '+' | '?'
atom       ::= activity | '(' or_expr ')'
activity   ::= (LABEL | STRING) ('[' attr_list ']')?
attr_list  ::= attr (',' attr)*
attr       ::= LABEL ('=' | '!=') attr_value
attr_value ::= STRING | var_expr
var_expr   ::= '$' NUMBER (('+' | '-') NUMBER)?
```

- `LABEL` is `[A-Za-z_][A-Za-z0-9_:]*`, so activity names such as `Submit_Application` or
  `W_Complete:application` can be written as they are.
- Any other activity name (with spaces, dashes, dots, ...) is written as a double-quoted
  `STRING`: `"Create Order" "Send Offer"`. Inside quotes, `\"` stands for a quote.
- Elements are separated by whitespace: `A B C` is three activities, `ABC` is one activity named
  `ABC`.
- Attribute values that are literals are also double-quoted strings, e.g. `[resource="alice"]`.

## Operators

| Syntax | Name | Meaning |
|---|---|---|
| `A B` | Sequence | `A` occurs, and later in the same trace `B` occurs. Other events may occur in between. |
| `A \|\| B` | Alternation | Either branch. Use parentheses to scope it: `A (B \|\| C) D`. |
| `( ... )` | Grouping | Groups a sub-pattern for alternation, quantifiers or negation. |
| `A+` | Kleene plus | One or more occurrences of `A`. |
| `A*` | Kleene star | Zero or more occurrences of `A`. |
| `A?` | Optional | Parsed, but **not supported by detection** (the CEP adapter raises an error). |
| `!A` or `^A` | Negation | `A` must **not** occur between the surrounding positive elements. `!(B \|\| C)` forbids both. |

!!! note "Sequence is not *directly* follows"
    `A B` matches `A X X B`. To require adjacency, constrain the positions:
    `A B[position=$1+1]` (see below).

Negated elements are never matched themselves; they only filter matches. In `A !B C D`, `B` is
forbidden between `A` and `C` and between `A` and `D`, but not between `C` and `D`.

## Attribute constraints

An activity can carry constraints in square brackets. Constraints are checked against the event's
stored attributes (see [`attributes`](../configuration/indexing.md#field-mappings) in the indexing
configuration) and against two built-in fields, `position` and `timestamp` (Unix seconds).

| Form | Meaning | Example |
|---|---|---|
| `name="value"` | Attribute equals a literal | `A[resource="alice"] B` |
| `name!="value"` | Attribute differs from a literal | `A[status!="cancelled"]` |
| `name=$N` | Equals the same attribute of the **N-th positive event** of the pattern (1-based, left to right) | `A[resource=$1] B[resource=$1]` — same resource |
| `name!=$N` | Differs from it | `A B[resource!=$1]` — different resource |
| `name=$N+k` / `name=$N-k` | Numeric equality with an integer offset | `A B[position=$1+1]` — `B` directly after `A` |

Several constraints are separated by commas: `A[resource="r1", cost="5.0"]`. Attribute values are
stored as strings: literal comparison is a string comparison, and `$N±k` converts both sides to
numbers (a value that is not numeric never matches).

## How patterns are evaluated

Detection works in two phases (`siesta/modules/query/processors/detection_query.py`):

1. **Pruning with the pairs index.** The pattern is expanded into its alternatives (`||`), and for
   each alternative the ordered pairs of positive activities are derived (for `A B C`: `(A,B)`,
   `(A,C)`, `(B,C)`). Pairs that involve a `*` element are optional. A trace survives if, for at least
   one alternative, it contains **all required pairs** in the pairs index.
2. **Validation with the CEP engine.** For each surviving trace, the events that appear in the
   fetched pairs are reassembled in position order and matched against the full pattern (negation,
   quantifiers and attribute constraints included). Each `*` is evaluated as two queries, one with
   the element as `+` and one without it, and the matches are merged.

Because pruning relies on the pairs index, two consecutive positive activities can only be matched if
they are within the [lookback](../configuration/indexing.md#lookback) used when indexing.

## Examples

Tested with SIESTA's matcher on the sample log `datasets/groundtruth.csv` (traces shown as
activity sequences, positions from 0):

| Pattern | Trace `D A D C` | Trace `B B D A A D A D B` | Trace `D B E C D D A C D` |
|---|---|---|---|
| `D A* A` | `[0, 1]` | `[2, 3]` | `[0, 6]` |
| `D !C A` | `[0, 1]` | `[2, 3]` | `[4, 6]` (the `D` at 0 is rejected: `C` at 3) |
| `A B` | no match | `[3, 8]` | no match |
| `B (C \|\| E)` | no match | no match | `[1, 2]` |

and on `datasets/test.csv`, whose events carry `resource` and `cost` attributes:

| Pattern | Trace `A(r1) B(r2) C(r3)` | Trace `A(r1) C(r3)` |
|---|---|---|
| `A[resource="r1"] C` | `[0, 2]` | `[0, 1]` |
| `A B[position=$1+1]` | `[0, 1]` | no match |
| `A C[position=$1+1]` | no match | `[0, 1]` |

The values are the positions of the first match in each trace, as returned in the `positions` field
of a [detection](querying.md#detection) result.
