# Emendator

Emendator refactors one file at a time using local Ollama models. Llama plans
and reviews the changes. Qwen simplifies functions and improves variable names.

The prototype supports [Python](src/emendator/instructions/python.md) (`.py`)
and [JavaScript](src/emendator/instructions/javascript.md) (`.js`, `.mjs`)
files up to **1,200 bytes**.

## Requirements

Use Python 3.11 or newer on Windows, macOS or Linux. Start Ollama and
download both models on the machine running the server.

```sh
ollama pull llama3.2:3b
ollama pull qwen2.5-coder:7b
```

Run the commands below from the project directory. Emendator reads
`OLLAMA_HOST` from the environment first, then from `.env` in the current
directory. The example uses `http://127.0.0.1:11434`. Only loopback HTTP
addresses with a port are supported, including local SSH tunnels.
Keep `.env` private.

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
