# Extending morpher

morpher is built to be extended without forking it. There are five extension
points, each a single `register_*` call:

| You want to… | Use | Section |
|---|---|---|
| Add a new DSL action with an existing directive | `register_action` | [Custom actions](#1-custom-actions) |
| Add a function callable from `!apply` | `register_apply_function` | [Apply functions](#2-apply-functions) |
| Tweak every output field after rendering | `register_postprocessor` | [Post-processors](#3-post-processors) |
| Read / write a new file format | `register_reader` / `register_writer` | [Readers and writers](#4-readers-and-writers) |
| Change how an output type materialises | `register_renderer` | [Renderers](#5-renderers) |

All five are importable from the package root (except `register_renderer`, noted
below). They mutate a process-wide registry, so register once at import time and
every later `morph()` call sees them.

Beyond registration, you can also [add brand-new DSL syntax](#adding-new-dsl-syntax)
(new keywords or whole operation categories) by editing the grammar.

---

## 1. Custom actions

**Purpose.** Add a new action to one of the existing categories (POINTER `#`,
TRANSFORMATION `!`, NAMING `@`, CASTING `^`) using its directive plus a new
keyword — e.g. `!reverse`. No grammar change is needed: a directive followed by
an unrecognised name parses into an "unknown op" node that the parser resolves
against the registered custom actions.

**Requirements.** Subclass the right per-category base class from
`morpher.engine.actions`:

| Category | Base class | What it gives you |
|---|---|---|
| POINTER | `PointerAction` | Null/Absent passthrough; implement `_apply`. |
| TRANSFORMATION | `PassthroughTransformationAction` | Null/Absent passthrough; implement `_apply`. |
| TRANSFORMATION (handle Null/Absent yourself) | `TransformationAction` | Implement `run`. |
| NAMING | `NamingAction` | Implement `run`; override `virtual_entries` for split-like behaviour. |
| CASTING | `CastingAction` | Set `final_type`; implement `_cast`. |

Your subclass must:

- Set the class variable `op_name` to the DSL keyword (it may **not** shadow a
  built-in name for the same directive).
- Implement the behaviour method (`run`, or `_apply` for the passthrough bases),
  returning a **new** `Value` — never mutate the input. Use `value.derive(raw)`
  to build a new value of the right subtype while preserving its name metadata,
  or `value.rename(new_name)` to rename.
- *(optional)* Override `from_operation(cls, op, registry)` to validate and bind
  arguments once, at compile time. `op.args` is a tuple of raw strings; raise
  `BindError` on bad input. The default builds a no-argument action.

**Example** — a transformation that reverses a string:

```python
from morpher import morph, register_action
from morpher.engine.actions import PassthroughTransformationAction
from morpher.model.values import ScalarValue

class ReverseAction(PassthroughTransformationAction):
    op_name = "reverse"

    def _apply(self, value, state):
        if isinstance(value, ScalarValue) and isinstance(value.value, str):
            return value.derive(value.value[::-1])
        return value

register_action(ReverseAction)

out, _ = morph("take code . !reverse . ^ string", data={"code": "abc"})
# out == {"code": "cba"}
```

**Example with arguments** — binding/validating at compile time. Note the
constraint below: only **custom POINTER** ops accept an inline argument without a
grammar change, so this example is a pointer that keeps the first *n* list
elements:

```python
from morpher.engine.actions import PointerAction
from morpher.errors import BindError
from morpher.model.values import ListValue

class HeadAction(PointerAction):
    op_name = "head"

    def __init__(self, n: int) -> None:
        self.n = n

    @classmethod
    def from_operation(cls, op, registry):
        if not op.args:
            raise BindError("head requires a count")
        try:
            return cls(int(op.args[0]))
        except ValueError as exc:
            raise BindError(f"head count must be an integer, got {op.args[0]!r}") from exc

    def _apply(self, value, state):
        if isinstance(value, ListValue):
            return value.derive(value.value[: self.n])
        return value
```

Used as `take tags . #head 2 . ^ as_is` → on `{"tags": ["a","b","c","d"]}`
yields `{"tags": ["a", "b"]}`.

> **Argument constraint.** The fallback grammar that resolves custom keywords
> lets only a **custom POINTER** op carry an inline argument (`#myop <arg>`).
> Custom TRANSFORMATION, NAMING and CASTING keywords parse with **no** argument
> (`!myop`, `@myop`, `^myop`). If you need an argument-taking op under one of
> those directives, add a real grammar rule for it — see
> [adding new DSL syntax](#adding-new-dsl-syntax).

> A custom CASTING action subclasses `CastingAction`, sets `final_type`, and
> implements `_cast(self, value) -> Value`. To introduce a genuinely new output
> *type* (not just reuse an existing `FinalType`), see
> [adding new DSL syntax](#adding-new-dsl-syntax) and add a member to `FinalType`
> with its caster.

## 2. Apply functions

**Purpose.** Make an arbitrary Python function callable from the DSL via
`!apply <name>`, without writing an action class. Best for one-off, data-shaped
transforms.

**Requirements.** `register_apply_function(name, fn)` where `fn` has the
signature `fn(value) -> result`:

- `value` is the **raw** Python payload of the in-flight value (the dict, list,
  str, int, … — not the `Value` wrapper).
- `result` must be a JSON-compatible value: `None`, `bool`, `int`, `float`,
  `str`, `datetime`/`date`/`time`, or nested `dict`/`list` of those. The result
  is re-wrapped into a `Value` automatically.

The function is resolved at **bind time**, so referencing an unregistered name is
an error before any data is processed.

**Example:**

```python
from morpher import morph, register_apply_function

register_apply_function("shout", lambda s: str(s).upper() + "!")

out, _ = morph("take msg . !apply shout . ^ string", data={"msg": "hi"})
# out == {"msg": "HI!"}
```

## 3. Post-processors

**Purpose.** Adjust **every** output field after the dictionary has been rendered
— for example, turn every `TIMESTAMP` string into a real `datetime`, or redact
fields by name. Post-processing runs less generic, more Python-flavoured logic
than DSL actions, keyed off the output schema.

**Requirements.** `register_postprocessor(fn)` where `fn` has the signature
`fn(field_name, final_type, value) -> value`:

- It is called once per output field. The function itself decides whether to act
  (by inspecting `field_name` and/or `final_type`) and must return the value
  unchanged when it doesn't apply.
- `final_type` is a `FinalType` member (`morpher.FinalType`).
- Global post-processors run first, then any passed per-recipe via the
  `postprocessors=[...]` argument to `create_recipe` / `create_morph` / `morph`.

**Example** — materialise timestamps as `datetime` objects:

```python
import arrow
from morpher import morph, register_postprocessor, FinalType

def parse_timestamps(name, final_type, value):
    if final_type is FinalType.TIMESTAMP and value is not None:
        return arrow.get(value).datetime
    return value

register_postprocessor(parse_timestamps)

out, _ = morph("take t . ^ timestamp", data={"t": "2021-01-01T00:00:00Z"})
# out["t"] is a datetime.datetime
```

## 4. Readers and writers

**Purpose.** Teach morpher to read or write a file format beyond the built-in
JSON / YAML / TOML / JSONL — or to override how one of those is handled.

**Requirements.**

- A **reader** has the signature `reader(path: Path) -> data` and returns a
  `dict` (or a `list` of dicts, which morpher processes record by record).
  Register it for a `FileFormat` with `register_reader(fmt, reader)`.
- A **writer** has the signature `writer(path: Path, data, schema: OutputSchema)
  -> None`. It receives the rendered data and the output schema (so it can use
  type information). Register it with `register_writer(fmt, writer)`.

Both keys are `morpher.FileFormat` members. To wire up a brand-new format you can
register against an existing `FileFormat`, or pass a one-off reader/writer
directly to the API instead of registering globally:

```python
morph("r.morph", input_path="in.csv", input_reader=my_csv_reader,
      output_path="out.json")
```

**Example** — register a CSV reader and an NDJSON-style writer:

```python
import csv, json
from pathlib import Path
from morpher import register_reader, register_writer, FileFormat

def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))      # a list of dicts → processed per row

def write_pretty(path: Path, data, schema):
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")

register_reader(FileFormat.JSONL, read_csv)   # reuse a format slot, or add your own
register_writer(FileFormat.JSON, write_pretty)
```

## 5. Renderers

**Purpose.** Change how an output **type** materialises into a Python object at
write time, without touching cast strictness. This is the lower-level cousin of a
post-processor: it applies to a `FinalType` globally, runs during rendering, and
takes only the value.

**Requirements.** `register_renderer(final_type, fn)` from
`morpher.model.final_type`, where `fn(value) -> python`. By default every type
renders as the identity (cast already produced the output-shaped value).

**Example:**

```python
import arrow
from morpher.model.final_type import FinalType, register_renderer

register_renderer(FinalType.TIMESTAMP, lambda v: arrow.get(v).datetime)
```

> Use a **renderer** to change how a type always materialises; use a
> **post-processor** when the decision depends on the field name or you want it
> scoped to a single recipe.

---

## Adding new DSL syntax

Registering a custom action covers "a new keyword under an existing directive".
Changing the **grammar** is needed when you want genuinely new syntax — a new
operation that takes an unusual argument shape, or a whole new operation
category. The DSL is a [Lark](https://lark-parser.readthedocs.io/) grammar in
[src/morpher/dsl/grammar.py](src/morpher/dsl/grammar.py); parse and execution
stay decoupled, so a new keyword touches a predictable set of files.

### Adding a built-in keyword operation

To add, say, a `#middle` pointer op as a first-class keyword (rather than a
registered custom action):

1. **Grammar** — in [grammar.py](src/morpher/dsl/grammar.py), add a rule to the
   relevant `_<category>_ops` alternation and give it `.2` priority so the
   concrete keyword wins over the `unknown_*_op` and `alias` fallbacks:

   ```
   _pointer_ops: (full_op | partial_op | first_op | last_op | nth_op | middle_op | unknown_pointer_op)
   middle_op.2: _POINTER_DIRECTIVE "middle" -> middle_op
   ```

   The `-> name` alias is the tree-node label the parser keys on.

2. **Operation class** — in [operations.py](src/morpher/dsl/operations.py), add an
   `Operation` subclass and list it in the `_OP_CLASSES` tuple (the `rule_to_op`
   map is derived from it, expecting the alias to be `<full_op_name>_op`):

   ```python
   class MiddleOp(Operation):
       op_type = OperationType.POINTER
       full_op_name = "middle"
   ```

3. **Action class** — add the matching `Action` under
   [src/morpher/engine/actions/](src/morpher/engine/actions/) (the module for its
   category) and include it in `BUILTIN_ACTIONS` so the registry seeds it. The
   `op_name` must equal the operation's `full_op_name`.

After that, `#middle` parses and runs like any built-in.

### Adding a new operation category or directive

Categories are modelled by `OperationType` (in
[operations.py](src/morpher/dsl/operations.py)) and mapped to a directive in
`op_type_to_directive`. Adding one means: a new `OperationType` member and
directive mapping, a directive terminal plus an `_<category>_ops` alternation and
an `unknown_<category>_op` rule in the grammar, an entry in `unknown_rule_to_type`,
a per-category base `Action` (mirroring `PointerAction` etc.) in
[actions/base.py](src/morpher/engine/actions/base.py), and handling in the
executor if the category has special semantics (like NAMING's virtual-field
writes or CASTING's output writes). This is the heaviest extension — most needs
are met by custom actions or new keyword ops above.

### Adding a new cast type

A new output type (a new `FinalType`) needs both a grammar and a model edit:

1. Add the keyword to the `TYPE_NAME` terminal in
   [grammar.py](src/morpher/dsl/grammar.py).
2. In [final_type.py](src/morpher/model/final_type.py), add the `FinalType`
   member and entries in `_CASTERS` (a `value -> (result, error)` function) and
   `_DEFAULTS` (the `cast_default` fallback). Optionally add a `_RENDERERS`
   override, or register one later with [`register_renderer`](#5-renderers).

Each caster returns `(result, error)` rather than raising, so the central `cast`
logic can apply the strict / safe / default modes uniformly.
