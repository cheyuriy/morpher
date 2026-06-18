# morpher

Transform JSON-like Python dictionaries from one shape to another using a small
DSL stored in `.morph` files. Keep your transformations out of code and in a
dedicated, declarative place — handy for ETL/ELT pipelines. Available as a
library and a CLI.

`morpher` works with JSON-compatible data only: strings, integers, floats,
booleans, nulls, and nested arrays/objects.

## Install

Requires Python 3.11+. `morpher` is built and installed with [uv](https://docs.astral.sh/uv/).

**From source** (clone, then build/install the wheel):

```bash
git clone https://github.com/cheyuriydev/morpher.git
cd morpher
uv build                       # produces dist/*.whl
uv pip install dist/*.whl      # or: uv sync, for a dev checkout
```

**Directly from GitHub:**

```bash
uv pip install "git+https://github.com/cheyuriydev/morpher.git"
# pin to a tag:
uv pip install "git+https://github.com/cheyuriydev/morpher.git@v0.1.0"
```

**As a project dependency.** Add it to `pyproject.toml`:

```toml
[project]
dependencies = [
    "morpher @ git+https://github.com/cheyuriydev/morpher.git",
    # or pinned: "morpher @ git+https://github.com/cheyuriydev/morpher.git@v0.1.0",
]
```

or to `requirements.txt`:

```
morpher @ git+https://github.com/cheyuriydev/morpher.git
```

then `uv add` / `uv pip install -r requirements.txt` as usual.

## How it works

There are three pieces:

- A **`.morph` file** — text in the morpher DSL. It lists, line by line, which
  input fields to take, how to reshape them, and what type the result should be.
- **Input data** — a JSON-like Python `dict` (or a file: JSON, YAML, TOML,
  JSONL). A list of dicts is processed record by record.
- **Output data** — a new `dict` (or file) holding only the fields the recipe
  produced, plus an `OutputSchema` describing each output field's type.

You give morpher a recipe and some input; it gives you reshaped output. Nothing
in the input is changed unless a line in the recipe asks for it.

## Example

Given this input:

```json
{
  "id": "1042",
  "name": "ALICE",
  "email": "alice@example.com",
  "address": {"city": "Berlin", "zip": "10115", "country": "DE"},
  "tags": ["vip", "early-adopter"],
  "signup": "2021-06-01T09:30:00Z",
  "secret_token": "xyz"
}
```

and this `recipe.morph`:

```
-- comments start with two dashes
# source_field_strategy: auto_drop          -- config lines start with #

take id . ^ integer                         -- take a field and cast it
take name . !lower . @ alias username . ^ string
take address . #partial[city, country] . ^ as_is   -- keep only some keys
take tags . #first . @ alias primary_tag . ^ string  -- first list element
take signup . @ alias signup_at . ^ timestamp
drop secret_token                           -- exclude a field from output
```

you get:

```json
{
  "id": 1042,
  "username": "alice",
  "address": {"city": "Berlin", "country": "DE"},
  "primary_tag": "vip",
  "signup_at": "2021-06-01T09:30:00+00:00"
}
```

Each line is an **instruction**: a pipeline of **actions** separated by ` . `,
starting with `take`/`drop` and (usually) ending with a cast. A leading
directive marks each action's category — `#` pointer, `!` transformation,
`@` naming, `^` casting — while `take`/`drop` need none. With
`source_field_strategy: auto_drop` (the default), any input field you don't
`take` is left out, so `email` disappears without an explicit `drop`.

**See [DSL.md](DSL.md) for the full DSL reference** — every action with a small
example, all the casts, and every configuration setting.

## Library

```python
from morpher import morph, create_recipe

# One-shot
output, schema = morph("take id . ^ integer", data={"id": "42"})
# output == {"id": 42}; schema.fields == {"id": "INTEGER"}

# Reusable recipe (parse/compile once, run many times)
recipe = create_recipe("recipe.morph")           # path, DSL text, or instructions
output, schema = recipe.morph({"id": "42"})
```

`morph` / `create_morph` can also read and write files:

```python
morph("recipe.morph", input_path="in.json", output_path="out.yaml")
```

Settings can be passed as keyword arguments (they override `#config` lines in the
file):

```python
morph(recipe, data=data, source_field_strategy="finalize_at_start")
```

## CLI

```bash
morpher --input 'data/*.json' --morph recipe.morph --output-dir out/ \
        --output-type yaml --set-extensions
```

| Flag | Short | Description |
|---|---|---|
| `--input` | `-i` | Input file or glob pattern. **Required.** |
| `--morph` | `-m` | Path to the `.morph` recipe. **Required.** |
| `--output` | `-o` | Output file. Required for a single input (unless `--inplace`). |
| `--output-dir` | | Output directory. Required for multiple inputs (unless `--inplace`). Reuses each input's filename. |
| `--input-type` | | `json` \| `yaml` \| `yml` \| `jsonl` \| `toml`. Defaults to the file extension. |
| `--output-type` | | Same values; defaults to the input type / output extension. |
| `--inplace` | | Overwrite the input files in place. |
| `--set-extensions` | | Swap the file extension when input and output types differ (multi-input or `--inplace`). |

## Extensibility

morpher exposes five extension points — register custom actions, `apply`
functions, post-processors, and file readers/writers, or add new DSL syntax:

```python
from morpher import register_apply_function, register_postprocessor

register_apply_function("shout", lambda s: s.upper() + "!")   # used by `!apply shout`
register_postprocessor(lambda name, ftype, value: value)      # final per-field hook
```

**See [EXTENSE.md](EXTENSE.md) for the full extensibility guide.**

## Development

morpher uses [uv](https://docs.astral.sh/uv/). `uv sync` reads `pyproject.toml`,
creates a virtual environment in `.venv/`, and installs the project plus the
`dev` dependency group (pytest, ruff, mypy, …):

```bash
uv sync                       # create .venv and install deps + dev group
uv run pytest                 # unit + integration tests
uv run pytest --cov=morpher --cov-report=term-missing
uv run ruff check src tests   # lint
uv run ruff format src tests  # format
uv run mypy src               # type-check (strict)
```

`uv run <cmd>` runs a command inside the managed environment without activating
it; use `uv add <pkg>` / `uv add --dev <pkg>` to add dependencies (this updates
`pyproject.toml` and `uv.lock`). All four gates — pytest, `ruff check`,
`ruff format --check`, `mypy --strict` — must stay green. Target is Python 3.11+.

Integration tests are data-driven: each directory under
`tests/integration/cases/` is a scenario (recipe + input + expected output).
Adding a case is just dropping in a folder.
