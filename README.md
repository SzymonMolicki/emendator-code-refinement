# Emendator

Emendator refactors one file at a time using local Ollama models. Llama plans
and reviews the changes. Qwen simplifies functions and improves variable names.

The prototype supports [Python](src/emendator/instructions/python.md) (`.py`)
and [JavaScript](src/emendator/instructions/javascript.md) (`.js`, `.mjs`)
files. Each request must fit the selected model's token budget, including
the reply.

## Requirements

Use Python 3.11 or newer on Windows, macOS or Linux. Start Ollama and
download both models on the machine running the server.

```sh
ollama pull llama3.2:3b
ollama pull qwen2.5-coder:7b
```

## Configuration

Run the commands below from the project directory. The setup commands
copy [`.env.example`](.env.example) if `.env` is missing. Keep `.env` private.
Explicit environment variables override the corresponding settings in the
current directory's `.env`.

```dotenv
OLLAMA_HOST=http://127.0.0.1:11434
EMENDATOR_CONTEXT_SIZE=16384
```

- `OLLAMA_HOST` is required. Use a loopback HTTP address with a port, including
  the local end of an SSH tunnel.
- `EMENDATOR_CONTEXT_SIZE` defaults to **16384 tokens per request**. Choose
  an integer from 4096 to 32768. Try 8192 if GPU memory is limited. Changes
  take effect on the next CLI run.

Emendator counts tokens locally with the Llama and Qwen vocabularies bundled
in `splintr-rs`. After upgrading, rerun `python -m pip install -e .` in your
environment to install this dependency. No tokenizer download is needed at
runtime.

The budget includes the full instructions, source, applicable Ruff settings,
chat template allowance and response. A revision also needs space for the
previous candidate and feedback. If a step would exceed the budget, the CLI
reports the estimated requirement and configured limit without saving changes.
A separate 1 MiB read limit protects against accidentally selecting a huge file.

## Windows (PowerShell)

Use the Python launcher to create the environment. Replace `py -3.11`
with `python` if that command already runs Python 3.11 or newer.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

Try the CLI on a disposable copy. The commands work without activation.
To use the shorter `emendator` command, you can activate the environment
with `.\.venv\Scripts\Activate.ps1`.

```powershell
$demo = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $demo | Out-Null
Copy-Item -LiteralPath .\examples\totals.py -Destination $demo
.\.venv\Scripts\emendator.exe "$demo\totals.py"
```

## macOS and Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
test -f .env || cp .env.example .env
```

Try the CLI on a disposable copy.

```sh
demo=$(mktemp -d)
cp examples/totals.py "$demo/totals.py"
emendator "$demo/totals.py"
```

## Run the tests

The tests simulate Ollama. With the environment activated, run
`python -m unittest discover -s tests -v`. In PowerShell you can also run
`.\.venv\Scripts\python.exe -m unittest discover -s tests -v` directly.
