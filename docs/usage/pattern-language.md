# Pattern language

All query types take a **pattern** (SeQL): a regular-expression-like expression over activity
labels, parsed by
[`siesta/modules/querying/parse_seql.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/modules/querying/parse_seql.py).
Detection evaluates the full pattern with an embedded complex event processing (CEP) engine, a
vendored copy of [OpenCEP](https://github.com/ilya-kolchinsky/OpenCEP); statistics and exploration
use the activity pairs the pattern implies.

## At a glance

| Pattern | Matches traces where |
|---|---|
| `placed shipped` | `shipped` comes after `placed`, with anything in between |
| `placed paid packed* shipped` | `packed` may occur any number of times, or not at all (`+` one or more) |
| `placed (cancelled \|\| shipped)` | either activity follows |
| `paid !packed shipped` | `packed` does not occur between the two |
| `placed[channel="web"] shipped` | the `placed` event has that attribute value |
| `placed[position=$1] shipped[position=$1+2]` | `shipped` is exactly two positions after `placed` |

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
attr       ::= LABEL cmp_op attr_value
cmp_op     ::= '=' | '!=' | '<' | '<=' | '>' | '>='
attr_value ::= STRING | var_expr
var_expr   ::= '$' NUMBER (('+' | '-') NUMBER)?
```

- `LABEL` is `[A-Za-z_][A-Za-z0-9_:]*`, so activity names such as `Submit_Application` or
  `W_Complete:application` can be written as they are.
- Any other activity name (with spaces, dashes, dots, ...) is written as a double-quoted
  `STRING`: `"Create Order" "Send Offer"`. Inside quotes, `\"` stands for a quote.
- Elements are separated by whitespace: `A B C` is three activities, `ABC` is one activity named
  `ABC`.
- Literal attribute values are double-quoted strings too, e.g. `[resource="alice"]`.

## Operators

| Syntax | Name | Meaning |
|---|---|---|
| `A B` | Sequence | `A` occurs, and later in the same trace `B` occurs. Other events may occur in between. |
| `A \|\| B` | Alternation | Either branch. Use parentheses to scope it: `A (B \|\| C) D`. |
| `( ... )` | Grouping | Groups a sub-pattern for alternation, quantifiers or negation. |
| `A+` | Kleene plus | One or more occurrences of `A`. |
| `A*` | Kleene star | Zero or more occurrences of `A`. |
| `A?` | Optional | Parsed, but **not supported by detection**: write the alternatives with `\|\|` instead. |
| `!A` or `^A` | Negation | `A` must **not** occur between the surrounding positive elements. `!(B \|\| C)` forbids both. |

!!! note "Sequence is not *directly* follows"
    `A B` matches `A X X B`. To require adjacency, constrain the positions:
    `A[position=$1] B[position=$1+1]` (see below).

Negated elements are never matched themselves; they only filter matches. In `A !B C D`, `B` is
forbidden between `A` and `C` and between `A` and `D`, but not between `C` and `D`. A leading or
trailing negation (`!B A C`, `A C !B`) is checked by the CEP engine.

## Attribute constraints

An activity can carry constraints in square brackets. They are checked against the event's stored
attributes (see [`attributes`](../configuration/indexing.md#field-mappings) in the indexing
configuration) and against two built-in fields, `position` and `timestamp` (Unix seconds).

| Form | Meaning | Example |
|---|---|---|
| `name="value"` | Attribute equals a literal | `A[resource="alice"] B` |
| `name!="value"` | Attribute differs from a literal | `A[status!="cancelled"]` |
| `name<"value"`, `<=`, `>`, `>=` | Ordering against a literal | `pay[amount>="100"]` |
| `name=$k` | **Binds** the variable `$k` to this event's attribute value | `A[resource=$1]` |
| `name op $k` | Compares with the bound value | `A[resource=$1] B[resource=$1]`: same resource |
| `name op $k+n` / `$k-n` | Compares with the bound value plus or minus an integer offset | `A[position=$1] B[position=$1+1]`: `B` directly after `A` |

Several constraints are separated by commas: `A[resource="r1", cost="5.0"]`.

**Variables.** `$k` is a named variable (`$1`, `$2`, ...). In every alternative of the pattern, its
first occurrence, in written order, must be a plain binding `name=$k`; a pattern that compares with
a variable before binding it is rejected. Later occurrences compare their own attribute with the
bound value, so different attributes can be compared: `A[x=$1] B[y>=$1+5]` requires `B.y ≥ A.x + 5`.

**Comparison rules.** Attribute values are stored as strings.

- A missing attribute on either side never satisfies a constraint.
- `=` and `!=` hold on equal strings, or on numerically equal numbers (`"10"` equals `"10.0"`).
- `<`, `<=`, `>`, `>=` compare numerically when both sides are numbers, and as strings otherwise
  (which orders ISO timestamps correctly).
- With an offset (`$k+n`), both sides must be numeric.
- Inside a Kleene element, a binding takes the value of the first iteration, and a comparison must
  hold for every iteration.

## How patterns are evaluated

Detection works in two phases
([`detection_query.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/modules/querying/processors/detection_query.py)):

1. **Pruning with the pairs index.** The pattern is expanded into its alternatives (`||`), and for
   each alternative the ordered pairs of positive activities are derived (for `A B C`: `(A,B)`,
   `(A,C)`, `(B,C)`), each with the activities forbidden between its two events. Pairs that involve
   a `*` element are optional. A trace survives if, for at least one alternative, it contains
   **all required pairs** in the pairs index.
2. **Validation with the CEP engine.** For each surviving trace, the events that appear in the
   fetched pairs are reassembled in position order and matched against the full pattern (negation,
   quantifiers and attribute constraints included). Each `*` is evaluated as two queries, one with
   the element as `+` and one without it, and the matches are merged.

Because pruning relies on the pairs index, two consecutive positive activities can only be matched if
they are within the [lookback](../configuration/indexing.md#lookback) used when indexing.

## Examples

Results on the [example log](index.md#the-example-log) `groundtruth` (traces shown as activity
sequences, positions from 0):

| Pattern | Trace 1: `D A D C` | Trace 2: `B B D A A D A D B` | Trace 4: `D B E C D D A C D` | Trace 5: `B A C C B B` |
|---|---|---|---|---|
| `D A* A` | `[0, 1]` | `[2, 3]` | `[0, 6]` | no match |
| `D !C A` | `[0, 1]` | `[2, 3]` | `[4, 6]` (the `D` at 0 is rejected: `C` at 3) | no match |
| `A+ D` | `[1, 2]` | `[3, 4, 5]` | `[6, 8]` | no match |
| `A B` | no match | `[3, 8]` | no match | `[1, 4]` |
| `B (C \|\| E)` | no match | no match | `[1, 2]` | `[0, 2]` |

The values are the positions of the events of the first match in each trace, as returned in the
`positions` field of a [detection](querying.md#detection) result; each iteration of a Kleene
element is listed (`A+ D` on trace 2 matches the `A`s at 3 and 4).
