# Emendator

**Emendator makes one source file easier to read, using language models that run on
your own computer. It only accepts changes that it can check.**

A model asked to "clean up this code" can quietly change what the code does.
Emendator avoids that by finding the possible improvements itself. Llama plans the
work, Qwen edits the file, and a local check compares the result with the syntax
tree it expects. Anything outside the plan is rejected and nothing is written.

It supports Python (`.py`), JavaScript (`.js`, `.mjs`) and TypeScript (`.ts`), in a
desktop app or in the terminal.

![The desktop app comparing access.py with its expected result](docs/review.png)

_The expected result for [`examples/access.py`](examples/access.py): four functions
become simpler and the file on disk stays unchanged until you choose Apply._

**Contents:** [Example](#example) · [Quick start](#quick-start) ·
[Example files](#example-files) · [What it can change](#what-it-can-change) ·
[How it works](#how-it-works) · [Desktop app](#desktop-app) · [Terminal](#terminal) ·
[Configuration](#configuration) · [Limits](#limits) · [Development](#development)

## Example

Before, from [`examples/warehouse.py`](examples/warehouse.py):

```python
def restock_cost(quantities, unit_price):
    x = 0
    for q in quantities:
        if q <= 0:
            continue
        else:
            x += q * unit_price
    return x
```

After:

```python
def restock_cost(quantities, unit_price):
    total = 0
    for quantity in quantities:
        if quantity <= 0:
            continue
        total += quantity * unit_price
    return total
```

The local check compares the whole file, so these answers to the same request are
rejected even if the reviewing model approves them:

| The model also…                | Result   |
| ------------------------------ | -------- |
| changes `+=` to `-=`           | rejected |
| replaces the loop with `sum()` | rejected |
| renames `x` but forgets `q`    | rejected |
| edits another function         | rejected |

## Quick start

You need Python 3.11 or newer and [Ollama](https://ollama.com) on Windows, macOS or
Linux. Start Ollama and download both models:

```sh
ollama pull llama3.2:3b
ollama pull qwen2.5-coder:7b
```

Then install Emendator from the project directory and open an example.

**Windows (PowerShell)**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[gui]"
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
.\.venv\Scripts\emendator-gui.exe examples\shipping.py
```

Replace `py -3.11` with `python` if that command already runs Python 3.11 or newer.

**macOS and Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[gui]"
test -f .env || cp .env.example .env
emendator-gui examples/shipping.py
```

Choose **Refine code** and compare both versions. Opening and refining a file does
not change it.

## Example files

Each set has the same functions in all three languages. The last function in every
file is already clear and should stay unchanged.

| Files                                                                                               | What to look for                                                              | Changes |
| --------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- | ------- |
| `shipping` [py](examples/shipping.py) · [js](examples/shipping.js) · [ts](examples/shipping.ts)     | Repeated checks, an inverted condition and unnecessary `continue` and `else`  | 4       |
| `access` [py](examples/access.py) · [js](examples/access.js) · [ts](examples/access.ts)             | Conditions that return true or false the long way, and nested `if` statements | 4       |
| `invoice` [py](examples/invoice.py) · [js](examples/invoice.js) · [ts](examples/invoice.ts)         | Unclear names and variables that are returned straight away                   | 5       |
| `warehouse` [py](examples/warehouse.py) · [js](examples/warehouse.js) · [ts](examples/warehouse.ts) | Several changes inside the same function                                      | 6       |

The names that the models choose can differ from run to run. More changes in one file
also give the models more chances to make a mistake, so `warehouse` is the hardest set.

## How it works

![Workflow: find changes locally, plan with Llama, edit with Qwen, check locally, review with Llama, then show the diff or save](docs/emendator-workflow.png)

1. **Find.** Emendator scans the functions in the file and lists the changes it can
   verify.
2. **Plan.** `llama3.2:3b` either keeps the file as it is or gives one instruction
   for every listed change.
3. **Edit.** `qwen2.5-coder:7b` returns the complete file.
4. **Check.** Function signatures, imports and comments must be intact, and the syntax
   tree must match the plan. A partial edit or a name collision blocks the whole file.
   The code being checked is never run.
5. **Review.** Llama approves, rejects or asks for one revision. Only an explicit
   approval lets a changed file through.

A run takes three model requests, or five with a revision.

The original is kept as `<stem>_backup<suffix>`, an existing
backup is never overwritten, and the file is replaced in one step. If someone else
edits the file during a run, Emendator stops. Encoding and line endings are preserved.

## Desktop app

1. **Open file**, drop a file into the window, or paste code and choose its language.
   An opened file is read-only. **Edit as text** turns it into a separate copy.
2. Choose **Refine code**. You can cancel while waiting. Ollama may still finish a
   request that has already started.
3. Compare the result under **Changes**, **Original** and **Refined**. The arrows jump
   between changes and the split button shows both versions side by side.
4. Keep the result or go **Back** to discard it:
   - **Apply** replaces the opened file and keeps a backup.
   - **Save as…** writes a new file and never overwrites an existing one.
   - **Copy code** copies the whole refined file.

The app asks before it discards code that you typed or pasted. The sun or moon button
switches themes. Shortcuts are Ctrl+O to open, Ctrl+Enter to refine and Esc to cancel
or go back. On macOS use Command in place of Ctrl.

`python -m emendator.gui` also starts the app.

## Terminal

The terminal version needs only `python -m pip install -e .`, without the `gui` extra.
**It replaces the file as soon as the change is approved**, so try it on a copy.

```powershell
# Windows
Copy-Item examples\totals.py $env:TEMP\totals.py
.\.venv\Scripts\emendator.exe "$env:TEMP\totals.py"
```

```sh
# macOS and Linux
demo=$(mktemp -d)
cp examples/totals.py "$demo/totals.py"
emendator "$demo/totals.py"
```

Each run ends with a table of the model requests. The numbers below are made up.

```text
Diagnostics (Read and Write count tokens)
Step      Model             Time   Loading  Speed     Read  Write  Context  Result
plan      llama3.2:3b       2.6 s  1.9 s    48 tok/s  344   15     2%       ok
edit 1    qwen2.5-coder:7b  4.1 s  1.8 s    21 tok/s  348   37     2%       check passed
review 1  llama3.2:3b       0.8 s  0.2 s    48 tok/s  399   12     3%       approve
Total: 7.5 s  Loading: 3.9 s
- edit 1: lines added: 2, removed: 4
```

<summary>What the columns mean</summary>

- **Time** includes **Loading**, the time spent loading the model. A dash means that
  Ollama did not report the value. A partial total covers only the reported calls.
- **Speed** is the number of output tokens per second.
- **Read** and **Write** count input and output tokens. **Context** is their combined
  share of the configured context size.
- **Result** is `ok` or `keep` for a plan, `check passed`, `check failed` or
  `no change` for an edit, and `approve`, `revise` or `reject` for a review. `failed`
  means that the request failed or the reply was malformed.

## Configuration

Settings come from `.env` in the directory where you start Emendator. Environment
variables with the same name take priority.

| Setting                  | Default                         | Meaning                                                                                        |
| ------------------------ | ------------------------------- | ---------------------------------------------------------------------------------------------- |
| `OLLAMA_HOST`            | required, set in `.env.example` | Ollama address with a port. It must be on the local machine, such as `http://127.0.0.1:11434`. |
| `EMENDATOR_CONTEXT_SIZE` | `16384`                         | Tokens available to each request, from 4096 to 32768. Try 8192 if GPU memory is limited.       |

The instructions, the source and the whole reply must fit in the context size.
Emendator counts the tokens locally before each request. If they do not fit, it stops
and reports how many it needs. It never cuts off part of the file.

## Limits

- Emendator improves readability. It does not look for bugs or security problems. For
  example, it proposes only new names in
  [`review_python.py`](examples/review_python.py), which also contains `eval`.
- It works on one file at a time, up to 1 MiB, and only makes the changes listed above.
- One unexpected edit rejects the whole proposal.
- The check confirms the structure of the code, not that a new name makes sense. Read
  the diff and run your own tests before you keep a change.

## Development

```text
src/emendator/
  cli.py              terminal command
  gui/                desktop app (PySide6)
  workflow.py         plan, edit, check and review
  languages/          finding and checking changes in each language
  instructions/       prompts for the models
  ollama.py           requests and reply validation
  tokens.py           token budget
  files.py            reading, backup and replacement
  diagnostics.py      measurements for the terminal
examples/             files to try
tests/                automated tests
tools/                model comparison
```

Run the tests with the environment activated. Ollama is simulated, so it does not have
to be running. The desktop tests need the `gui` extra.

```sh
python -m unittest discover -s tests
```

To see how well the real models do, start Ollama and run

```sh
python tools/evaluate_models.py
```

It tries 30 small cases, nine of which should stay unchanged, and never writes the
results to your files. `matched` means the expected result, `other` a different accepted
result such as another name, `missed` no proposal and `blocked` a rejected one.
`unchanged` is the expected outcome for the nine control cases.
