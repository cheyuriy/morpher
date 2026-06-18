# The morpher DSL

This is the complete reference for the language stored in `.morph` files: how a
file is structured, every action you can write, and every configuration setting.
For a gentle introduction start with the [README](README.md).

- [File structure](#file-structure)
- [Instructions and actions](#instructions-and-actions)
- [Values and types](#values-and-types)
- [Action reference](#action-reference)
  - [INPUT actions](#input-actions)
  - [POINTER actions (`#`)](#pointer-actions-)
  - [TRANSFORMATION actions (`!`)](#transformation-actions-)
  - [NAMING actions (`@`)](#naming-actions-)
  - [CASTING actions (`^`)](#casting-actions-)
- [Cast types](#cast-types)
- [Configuration settings](#configuration-settings)

---

## File structure

A `.morph` file has three kinds of lines:

```
-- comments start with two dashes and are ignored
# source_field_strategy: auto_drop      -- configuration lines start with #

take id . ^ integer                     -- instructions do the work
```

- **Comments** start with `--` and run to the end of the line.
- **Configuration lines** start with `#`, then `name: value`. They set recipe
  [settings](#configuration-settings) and must appear **before** any instruction.
  A keyword passed to the API overrides the matching `#config` line.
- **Instructions** are everything else — one per line.

## Instructions and actions

An **instruction** is the full pipeline for one output field. It is a sequence of
**actions** joined by the separator ` . ` (a space, a dot, then whitespace):

```
take name . !lower . @ alias username . ^ string
```

Read left to right: *take* the `name` field, lowercase it, rename it to
`username`, then cast it to a string. Each action belongs to one of five
**categories**, marked by a leading **directive** character:

| Category | Directive | Purpose |
|---|---|---|
| INPUT | *(none)* | Start the pipeline (`take`) or remove a field (`drop`). |
| POINTER | `#` | Point into part of a value (an element, some keys). |
| TRANSFORMATION | `!` | Transform the value (extract, flatten, apply, case). |
| NAMING | `@` | Change the field's name; may create virtual fields. |
| CASTING | `^` | Set the output type and convert the value. |

An action is `directive name [arguments]` — e.g. `@ suffix _id` is the `suffix`
naming action with argument `_id`. Writing a directive **alone** uses that
category's default action: `#` → `full`, `!` → `id`, `@` → `alias`, `^` → `cast`.

**Structural rules** (a violating instruction is a parse error):

- An instruction must start with an INPUT action (`take` or `drop`).
- A lone `drop` is a complete instruction.
- Otherwise it must **end** with a NAMING or CASTING action.
- A CASTING action may only appear last.
- Any number of POINTER / TRANSFORMATION / NAMING actions may appear in between.

A field can be the subject of more than one instruction, and instructions can
reference **virtual fields** created by earlier instructions (see
[`@ split`](#naming-actions-) and [`!flatten`](#transformation-actions-)).

## Values and types

While an instruction runs, the current datum is a **Value**, one of:

- **Object** — nested values addressed by key (a JSON object / dict).
- **List** — values addressed by position (a JSON array).
- **Scalar** — a single value (string, integer, float, boolean), plus native
  `datetime`/`date`/`time` from YAML/TOML inputs.
- **Null** — an explicit `None`; written to output as `null`.
- **Absent** — a value that could not be identified (a missing input, or an
  unresolved virtual field). Absent values are **skipped** from output entirely
  rather than written as null.

The Value type decides which actions are legal — you can `#first` a list,
`!flatten` an object, and so on. Every action that receives a **Null** or
**Absent** input returns it unchanged.

The output type of a field is a **FinalType** (`STRING`, `INTEGER`, …), set by
the casting action. It is what the returned `OutputSchema` reports per field.

---

## Action reference

Every example below is a complete recipe run against the `in` data, producing the
`out` data.

### INPUT actions

Each instruction starts here. No directive.

#### `take <name>`

Start a pipeline by taking a field — a real input field, or a virtual field
created by an earlier instruction. If the field doesn't exist, behaviour depends
on [`absent_input_fields_strategy`](#configuration-settings).

```
take id . ^ integer
```
- **in** `{"id": "42"}` → **out** `{"id": 42}`

#### `drop <name>`

Exclude a real input field from the output. A `drop` is a complete instruction on
its own. (Dropping a virtual field does nothing; with the default
`source_field_strategy: auto_drop`, untouched inputs are dropped anyway, so
`drop` matters mostly with the `finalize_at_*` strategies.)

```
take a . ^ string
drop b
```
- **in** `{"a": "x", "b": "y"}` → **out** `{"a": "x"}`

### POINTER actions (`#`)

Narrow the value to a sub-part. Directive `#`; default is `full`.

#### `#full` (or bare `#`)

Use the value as is — the no-op pointer.

#### `#partial[<f1>, <f2>, ...]`

Keep only the named keys of an object. An empty object becomes Null. A non-object
is an error.

```
take addr . #partial[city, zip] . ^ as_is
```
- **in** `{"addr": {"city": "Berlin", "zip": "10115", "country": "DE"}}`
- **out** `{"addr": {"city": "Berlin", "zip": "10115"}}`

#### `#first` / `#last`

The first / last element of a list (Null for an empty list).

```
take tags . #first . ^ string
```
- **in** `{"tags": ["a", "b", "c"]}` → **out** `{"tags": "a"}`

#### `#nth <n>`

The *n*-th element of a list, **1-based** (`#nth 2` → the second element).
Negative indexes count from the end (`#nth -1` → last). Out of range → Null.

```
take tags . #nth 2 . ^ string
```
- **in** `{"tags": ["a", "b", "c"]}` → **out** `{"tags": "b"}`

### TRANSFORMATION actions (`!`)

Transform the value. Directive `!`; default is `id`.

#### `!id` (or bare `!`)

Do nothing — the identity transform.

#### `!extract <jsonpath>`

Treat the value as an object and pull a sub-value out with a JSONPath. Returns the
single match, a list of matches, or Null if nothing matches. Supports the JSONPath
subset of the [`jsonpath-ng`](https://github.com/h2non/jsonpath-ng) package.

```
take blob . !extract $.user.name . ^ string
```
- **in** `{"blob": {"user": {"name": "Sam"}}}` → **out** `{"blob": "Sam"}`

#### `!flatten`

Turn an object into a list of its values, renaming each element
`parentname_key`. Combined with [`@ split`](#naming-actions-) this materialises
one virtual field per nested key, which a later instruction can `take` by name.

```
take addr . !flatten . @ split
take addr_city . ^ string
```
- **in** `{"addr": {"city": "Berlin", "zip": "10115"}}`
- **out** `{"addr_city": "Berlin"}`

#### `!lower` / `!upper`

Lowercase / uppercase a string scalar; any other value passes through unchanged.

```
take name . !lower . ^ string
```
- **in** `{"name": "ALICE"}` → **out** `{"name": "alice"}`

#### `!apply <function>`

Apply a user-registered function to the value (the function receives the raw
payload and returns a JSON-compatible value). The function must be registered
first — see [EXTENSE.md](EXTENSE.md).

```
take msg . !apply shout . ^ string
```
With `register_apply_function("shout", lambda s: s.upper() + "!")`:
- **in** `{"msg": "hi"}` → **out** `{"msg": "HI!"}`

### NAMING actions (`@`)

Change the field's name. Directive `@`; default is `alias`. A naming action only
**renames** the in-flight value; the executor decides whether to persist it as a
**virtual field**, which happens when the naming action is the **last** action in
the instruction — or always, under
[`virtual_fields_creation_strategy: always_with_naming_action`](#configuration-settings).

#### `@alias <name>` (or bare `@`)

Rename the field. Bare `@` (or `@ alias` with no name) is a no-op.

```
take name . @ alias username . ^ string
```
- **in** `{"name": "Sam"}` → **out** `{"username": "Sam"}`

#### `@prefix <p>` / `@suffix <s>`

Prepend / append text to the field name.

```
take id . @ prefix user_ . ^ string
```
- **in** `{"id": "7"}` → **out** `{"user_id": "7"}`

#### `@split`

Expand a list into one virtual field per element, named `name$1`, `name$2`, …
(1-based). A later `take` can use the bare base name (the `$N` may be omitted)
when the elements already have unique names — for example after `!flatten`. See
the `!flatten` example above.

### CASTING actions (`^`)

Set the output type and convert the value. Directive `^`; default is `cast`.
Casting is **terminal** — it must be the last action, and it is what actually
writes the field to the output. An **Absent** value is skipped (no output field);
a **Null** value is written as `null`.

#### `^ cast <type>` (or `^ <type>`)

Strict cast. Raises an error if the value can't be converted.

```
take id . ^ integer
```
- **in** `{"id": "42"}` → **out** `{"id": 42}`

#### `^ cast_safe <type>`

Cast, but on failure set the value to Null instead of raising.

```
take n . ^ cast_safe integer
```
- **in** `{"n": "notanint"}` → **out** `{"n": null}`

#### `^ cast_default <type> [<default>]`

Cast, but on failure use a default — the one you provide, or the type's intrinsic
default if omitted (`""` for string, `0` for integer, `0.0` for float/decimal,
`"{}"` for json, `0` for the unixtimes; `None` for timestamp/date/boolean).

```
take n . ^ cast_default integer 99
```
- **in** `{"n": "notanint"}` → **out** `{"n": 99}`

#### `^ as_is`

Don't cast at all — copy the value straight through (nested objects/lists are
preserved). The schema reports this field as `AS_IS`.

```
take payload . ^ as_is
```
- **in** `{"payload": {"a": [1, 2, 3]}}` → **out** `{"payload": {"a": [1, 2, 3]}}`

## Cast types

These are the `<type>` keywords accepted by `cast` / `cast_safe` / `cast_default`:

| Keyword | Output | Notes |
|---|---|---|
| `string` | text | `str(value)`. |
| `integer` | int | `int(value)`. |
| `decimal` | float | Alias of `float`. |
| `float` (alias `double`) | float | `float(value)`. |
| `boolean` | bool | Accepts `true`/`false` (any case), `1`/`0`, real booleans. |
| `timestamp` | ISO-8601 string | Parsed with [arrow](https://arrow.readthedocs.io/), normalized to UTC (e.g. `2021-06-01T09:30:00+00:00`). |
| `date` | ISO date string | The date part, e.g. `2021-06-01`. |
| `unixtime` | int | Epoch **seconds**. |
| `unixtime_ms` | int | Epoch **milliseconds**. |
| `unixtime_ns` | int | Epoch **nanoseconds**. |
| `json` | string | `json.dumps` of the value. |
| `as_is` | unchanged | Special: no conversion; schema type `AS_IS`. |

A `None`/Null value always casts to `null` regardless of type. The unixtime
casters accept either a parseable timestamp string or a numeric epoch.

## Configuration settings

Set these with `#name: value` lines at the top of a `.morph` file, or as keyword
arguments to `morph` / `create_recipe` / `create_morph` (keyword arguments win).
Every value also accepts the aliases noted below, in any letter case.

### `source_field_strategy`

What happens to input fields you never `take`.

| Value | Behaviour |
|---|---|
| `auto_drop` *(default)* | Untouched input fields are dropped from the output. |
| `finalize_at_start` | Before your instructions, emit every untouched input field as `as_is`. |
| `finalize_at_finish` | After your instructions, emit every untouched input field as `as_is`. |

With either `finalize_*` mode, fields you explicitly `drop` are never emitted, and
an explicit cast on a field always beats the synthesized `as_is`.

```
# source_field_strategy: finalize_at_start
take id . ^ integer
```
- **in** `{"id": "1", "keep": "me"}` → **out** `{"id": 1, "keep": "me"}`

### `absent_input_fields_strategy`

What `take <name>` does when the field doesn't exist.

| Value | Aliases | Behaviour |
|---|---|---|
| `use_absent` *(default)* | `non_strict` | Produce an Absent value (the field is skipped from output). |
| `panic` | `strict` | Raise an error. |

### `virtual_fields_creation_strategy`

When a NAMING action persists a virtual field.

| Value | Behaviour |
|---|---|
| `default` *(default)* | Only when the NAMING action is the **last** action in the instruction. |
| `always_with_naming_action` | After **every** NAMING action. |

### `virtual_name_collisions_strategy`

What happens when two instructions write the same **virtual** field name.

| Value | Aliases | Behaviour |
|---|---|---|
| `rewrite` *(default)* | `non_strict` | Overwrite the existing value. |
| `rewrite_warning` | | Overwrite, and log a warning. |
| `panic` | `strict` | Raise an error on collision. |

### `output_name_collisions_strategy`

What happens when two instructions write the same **output** field name.

| Value | Aliases | Behaviour |
|---|---|---|
| `rewrite` *(default)* | `non_strict` | Overwrite the existing value. |
| `rewrite_warning` | | Overwrite, and log a warning. |
| `panic` | `strict` | Raise an error on collision. |
| `first_only` | | Keep the first value written; ignore later ones. |
| `first_only_warning` | | Keep the first, and log a warning on collision. |

> Warnings go through the `morpher` logger. The CLI prints them to stderr; as a
> library, attach a handler to the `morpher` logger to see them.
