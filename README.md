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

The window uses Tkinter, which is part of Python and cannot be installed with
pip. The python.org installers for Windows and macOS include it. On Debian or
Ubuntu run `sudo apt install python3-tk`. With Homebrew run
`brew install python-tk`.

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
  take effect on the next run.

Emendator counts tokens locally with the Llama and Qwen vocabularies bundled
in `splintr-rs`. After upgrading, rerun `python -m pip install -e .` in your
environment to install this dependency. No tokenizer download is needed at
runtime.

The budget includes the full instructions, source, applicable Ruff settings,
chat template allowance and response. A revision also needs space for the
previous candidate and feedback. If a step would exceed the budget, Emendator
reports the estimated requirement and configured limit without saving changes.
A separate 1 MiB read limit protects against accidentally selecting a huge file.

## Window and terminal

- `emendator` opens the window. Add a path to open that file at once.
  Choose **Refine** to start. The window works on a temporary copy, so the
  opened file stays unchanged until you save over it with **Save as...**.
- `emendator-cli <path>` runs in the terminal. It replaces the file and keeps
  the original beside it as `<stem>_backup<suffix>`.

`python -m emendator` also opens the window. After upgrading from a version
without the window, rerun `python -m pip install -e .` to update the commands.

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

Try Emendator on a disposable copy. The commands work without activation.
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

Try Emendator on a disposable copy.

```sh
demo=$(mktemp -d)
cp examples/totals.py "$demo/totals.py"
emendator "$demo/totals.py"
```
## Diagnostics
Every run ends with one row per model call, below the code in the window or in
the terminal. This example uses made-up numbers.
```text
Diagnostics (In and Out count tokens)
Step      Model             Time   Speed     In   Out  Context  Result
plan      llama3.2:3b       2.6 s  48 tok/s  344  15   2%       ok
edit 1    qwen2.5-coder:7b  4.1 s  21 tok/s  348  37   2%       check passed
review 1  llama3.2:3b       0.8 s  48 tok/s  399  12   3%       approve
Total: 7.4 s, 3.9 s of it loading models
```
- **Time** is the whole call, including loading the model.
- **Speed** is how fast the model writes its reply.
- **In** and **Out** are the tokens that the model read and wrote.
- **Context** is the share of `EMENDATOR_CONTEXT_SIZE` that the call used.
- **Result** is `ok` for a plan, `check passed` or `no change` for an edit, and
  Llama's decision for a review. `failed` marks the step that stopped the run.

`check passed` means that the edit kept the signatures, imports and comments.
It does not prove that the code still behaves the same.

Ollama measures these numbers. A dash means that it did not send one.
[`diagnostics.py`](src/emendator/diagnostics.py) collects and prints them.

## Run the tests

The tests simulate Ollama. With the environment activated, run
`python -m unittest discover -s tests -v`. In PowerShell you can also run
`.\.venv\Scripts\python.exe -m unittest discover -s tests -v` directly.
