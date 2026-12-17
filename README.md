# Emendator

Emendator refactors one source file at a time using local Ollama models. Llama plans
and reviews the changes. Qwen returns a complete replacement for the source file.
The CLI applies approved changes immediately. The optional [desktop app](#desktop-app)
lets you review the differences first.

Emendator supports [Python](src/emendator/instructions/python.md) (`.py`),
[JavaScript](src/emendator/instructions/javascript.md) (`.js`, `.mjs`) and
[TypeScript](src/emendator/instructions/typescript.md) (`.ts`) files. Each
request must fit the selected model's token budget, including the reply.

## How changes are approved

Emendator scans functions and methods across the file for changes it can
verify. One run can rename several locals, inline a single-use temporary,
remove an unnecessary `else` and simplify boolean returns in different
functions. It can also combine edits within the same function. The desktop
app shows one combined diff. Applying it or running the CLI creates one
backup of the original and replaces the file once.

The supported patterns are listed in [the workflow guide](docs/workflow.md).
If none match, the run ends locally. Other improvements may still be possible.
The full file and plan must fit the configured context. Emendator never
silently drops later functions to fit.

Llama receives the original source and an ordered list of changes. It chooses
`keep` to leave the entire file alone or `edit` with one instruction per
change. Qwen returns a complete file. An identical result ends the run
without writing. A partial edit, a name collision or an unexpected change
to the syntax tree blocks the entire proposal before review.

Llama reviews the combined result and can request one revision. Qwen
receives the previous candidate and feedback, and Llama checks the revision
against that feedback. The run stops without saving if Qwen repeats its
proposal, Llama requests another revision or a JSON key appears twice in
the same object from Ollama or a model. Only an explicit `approve` allows
a changed file to be applied.

## Try a multi-function example

Open [shipping.py](examples/shipping.py), [shipping.js](examples/shipping.js)
or [shipping.ts](examples/shipping.ts) in the desktop app and choose **Refine code**.
You can inspect the diff without applying it. For CLI tests, use a disposable
copy as shown in the setup commands below.

All three files contain the same five functions. Look for these changes
in a complete proposal.

| Python | JavaScript and TypeScript | Expected result |
| --- | --- | --- |
| `shipping_fee` | `shippingFee` | Combine the two checks for nonpositive inputs in their original order. |
| `has_tracking` | `hasTracking` | Return the non-null test directly. |
| `packed_weight` | `packedWeight` | Keep the conditional `continue` and move the addition out of the `else`. |
| `handling_fee` | `handlingFee` | Remove the trailing unconditional `continue`. |
| `final_price` | `finalPrice` | Leave this control function unchanged. |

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
  take effect on the next refinement.

Emendator counts tokens locally with the Llama and Qwen vocabularies bundled
in `splintr-rs`. After upgrading, rerun `python -m pip install -e .` in your
environment to install this dependency. No tokenizer download is needed at
runtime.

The budget includes the full instructions, source, chat template allowance
and response. Both the revision and the final review include the first
review's feedback. The revision also includes the previous candidate.
If a step would exceed the budget, the CLI reports the estimated requirement
and configured limit without saving changes.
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

## Desktop app

The desktop app uses PySide6 (Qt Widgets) and Pygments. The base CLI install
works without either package. After setting up the environment and Ollama as
described above, install the `gui` extra from the project directory.

On macOS or Linux, with the virtual environment active, run

```sh
python -m pip install -e ".[gui]"
emendator-gui
emendator-gui "examples/totals.py"
```

On Windows, run these commands from PowerShell

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[gui]"
.\.venv\Scripts\emendator-gui.exe
.\.venv\Scripts\emendator-gui.exe "examples\totals.py"
```

The filename is optional. You can also run `python -m emendator.gui` in
the activated environment. Use a disposable copy when trying **Apply**.

1. **Open file** or drop one local source file into the window. The app
   detects the language and keeps the original read-only. Alternatively,
   type or paste code and choose the language. **Edit as text** detaches
   a copy from its file and disables in-place saving.
2. Select **Refine code**. You can cancel while waiting. The app discards
   late replies and stops the next request. Ollama may finish a request
   already in progress. Errors and unchanged results leave the input in place.
3. Use **Changes**, **Original** and **Refined** to inspect the result.
   The arrows jump between changes. The split button aligns both versions
   side by side. **Back** discards the proposal and returns to the input.
4. Choose how to keep the result. **Copy code** copies the entire refined
   text, even from the diff tab. **Save as…** creates a new file and refuses
   to overwrite existing files. Neither action modifies the input file.
   **Apply** is available only for files opened from disk. It preserves the
   original as `<stem>_backup<suffix>` before replacing it. An existing backup
   or concurrent edit blocks replacement.

The app asks before discarding typed, pasted or detached code when you clear
the editor, open or drop another file, or close the window. **Cancel** is the
default and preserves your input and undo history. Choose **Discard** to
continue. Copying or exporting a refined result leaves the original input
in the editor.

Use the sun or moon button to switch themes. Keyboard shortcuts include
Ctrl+O to open a file, Ctrl+Enter to refine and Esc to cancel or go back.
On macOS use Command in place of Ctrl.

## CLI diagnostics

Emendator prints a row for each attempted Ollama request. The report goes to
stdout on success and stderr on failure. If the run stops before the first
request, the CLI prints only the error. This example uses simulated measurements.

```text
Diagnostics (Read and Write count tokens)
Step      Model             Time   Loading  Speed     Read  Write  Context  Result
plan      llama3.2:3b       2.6 s  1.9 s    48 tok/s  344   15     2%       ok
edit 1    qwen2.5-coder:7b  4.1 s  1.8 s    21 tok/s  348   37     2%       check passed
review 1  llama3.2:3b       0.8 s  0.2 s    48 tok/s  399   12     3%       approve
Total: 7.5 s  Loading: 3.9 s
- edit 1: lines added: 2, removed: 4
```

- **Time** includes **Loading**. The totals sum Ollama's reported durations
  across calls. A dash means a measurement is unavailable. A partial total
  includes only calls that reported that duration.
- **Speed** measures output tokens per second during generation. **Read** and
  **Write** count input and output tokens. **Context** is their combined share
  of the configured context window.
- **Result** shows `keep` when planning ends the run or `ok` when editing can
  begin. Edits show `no change`, `check passed` or `check failed`. Reviews show
  `approve`, `revise` or `reject`. A failed request or malformed response shows
  `failed`. A local budget check that blocks a request adds no row.

Line counts compare each candidate with the original. Diagnostics omit source
code, plans and review feedback because the models can quote the source.
A passed check confirms structural compatibility. Review the diff for behavior
changes. Only the CLI's `Updated` message confirms that the file was replaced.

## Run the tests

The tests simulate Ollama. Install the `gui` extra to include the desktop
tests, which use Qt's offscreen platform. With the environment activated, run
`python -m unittest discover -s tests -v`. In PowerShell you can also run
`.\.venv\Scripts\python.exe -m unittest discover -s tests -v` directly.

### Compare local models

With the same environment and Ollama running, use
`python tools/evaluate_models.py` from the project root. This optional check
uses 30 fixed examples across the three languages, including nine controls
that should stay unchanged. It never writes or runs generated code.

`matched` means the output matches a reference syntax tree. `other` includes
valid alternative names outside the reference list. `missed` means there
was no proposal for an expected edit. `blocked` means the run stopped during
validation or review. Compare results with the same model versions and context
size. This small sample does not establish semantic equivalence.
