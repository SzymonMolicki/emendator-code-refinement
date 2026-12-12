# Emendator

Emendator refactors one file at a time using local Ollama models. Llama plans
and reviews the changes. Qwen simplifies functions and improves variable names.

The prototype supports [Python](src/emendator/instructions/python.md) (`.py`)
and [JavaScript](src/emendator/instructions/javascript.md) (`.js`, `.mjs`)
files up to **1,200 bytes**.

## Setup

On the machine running Ollama, download
both models.

```sh
ollama pull llama3.2:3b
ollama pull qwen2.5-coder:7b
```

From the project directory, install Emendator and create `.env`.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
test -f .env || cp .env.example .env
```

## Try it

```sh
demo=$(mktemp -d)
cp examples/totals.py "$demo/totals.py"
emendator "$demo/totals.py"
```

Emendator saves the original as `totals_backup.py` before updating `totals.py`.
It never overwrites an existing backup. If it reports `No changes`, it writes
nothing. Review the diff and run your project's tests before keeping an edit.
