"""Desktop window. Refine a temporary copy of the code and show the changes."""

import argparse
import os
import re
import shutil
import tempfile
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from io import StringIO
from itertools import accumulate, chain
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, messagebox, ttk

from .diagnostics import Diagnostics
from .files import Snapshot
from .languages import LANGUAGES, for_path
from .workflow import refine

RUFF_FILES = (".ruff.toml", "ruff.toml", "pyproject.toml")
POLL_MS = 100
# Tk may replace a missing font with a proportional one, which breaks columns.
FONT = ("Consolas", 10) if os.name == "nt" else "TkFixedFont"
LIGHT = {
    "window": "#f0f0f0",
    "button": "#e1e1e1",
    "border": "#c8c8c8",
    "field": "#ffffff",
    "gutter": "#f7f7f7",
    "text": "#1f1f1f",
    "muted": "#7a7a7a",
    "selection": "#add6ff",
    "removed": "#ffebe9",
    "removed_part": "#ffb8b0",
    "added": "#e6ffec",
    "added_part": "#9be9a8",
}
DARK = {
    "window": "#252526",
    "button": "#3a3a3c",
    "border": "#505053",
    "field": "#1e1e1e",
    "gutter": "#1e1e1e",
    "text": "#d4d4d4",
    "muted": "#858585",
    "selection": "#264f78",
    "removed": "#3f1d1d",
    "removed_part": "#7a2e2e",
    "added": "#1c3524",
    "added_part": "#2f6b3f",
}


# Running the workflow


@dataclass(frozen=True)
class Outcome:
    before: str
    after: str
    raw: bytes


def _copy_ruff_settings(original: Path, copy: Path) -> None:
    """Give the copy the Ruff settings that apply to the original's folder."""
    rules = for_path(original).project_rules
    if not (wanted := rules(original)):
        return
    for folder in original.resolve().parents:
        for name in RUFF_FILES:
            if (folder / name).is_file():
                shutil.copyfile(folder / name, copy.parent / name)
                if rules(copy) == wanted:
                    return


def refine_copy(
    source: str, suffix: str, opened: Snapshot | None, diagnostics: Diagnostics
) -> Outcome:
    """Run the workflow on a temporary file. The opened file is only read."""
    with tempfile.TemporaryDirectory(
        prefix="emendator-", ignore_cleanup_errors=True
    ) as folder:
        copy = Path(folder, (opened.path.stem if opened else "source") + suffix)
        if opened:
            encoding, newline = opened.encoding, opened.newline
            if opened.path.suffix == suffix:
                _copy_ruff_settings(opened.path, copy)
        else:
            encoding, newline = for_path(copy).encoding(source.encode()), "\n"
        copy.write_bytes(source.replace("\n", newline).encode(encoding))
        refine(copy, diagnostics)
        raw = copy.read_bytes()
    return Outcome(source, raw.decode(encoding).replace(newline, "\n"), raw)


# Comparing two versions


@dataclass
class Marks:
    """Highlights for one version. Lines count from 1, columns from 0."""

    lines: list[int] = field(default_factory=list)
    parts: list[tuple[int, int, int]] = field(default_factory=list)
    # Empty rows to show before a line, so that both versions stay level.
    gaps: dict[int, int] = field(default_factory=dict)


def _mark_words(old: str, new: str, i: int, j: int, left: Marks, right: Marks) -> None:
    words = [re.findall(r"\w+|\s+|[^\w\s]", line) for line in (old, new)]
    starts = [[0, *accumulate(map(len, line))] for line in words]
    for tag, a, b, c, d in SequenceMatcher(None, *words, autojunk=False).get_opcodes():
        if tag != "equal":
            if a < b:
                left.parts.append((i, starts[0][a], starts[0][b]))
            if c < d:
                right.parts.append((j, starts[1][c], starts[1][d]))


def compare(before: str, after: str) -> tuple[Marks, Marks]:
    old, new = before.split("\n"), after.split("\n")
    left, right = Marks(), Marks()
    for tag, a, b, c, d in SequenceMatcher(
        None, old, new, autojunk=False
    ).get_opcodes():
        if tag == "equal":
            continue
        left.lines.extend(range(a + 1, b + 1))
        right.lines.extend(range(c + 1, d + 1))
        for i, j in zip(range(a, b), range(c, d)):
            _mark_words(old[i], new[j], i + 1, j + 1, left, right)
        extra = (d - c) - (b - a)
        if extra > 0:
            left.gaps[b + 1] = extra
        elif extra < 0:
            right.gaps[d + 1] = -extra
    return left, right


# Window


def _paint_title_bar(root: tk.Misc, dark: bool) -> None:
    """Windows draws the title bar itself and needs a separate request."""
    try:
        from ctypes import byref, c_int, windll

        root.update_idletasks()
        window = windll.user32.GetParent(root.winfo_id())
        dark_title = 20  # DWMWA_USE_IMMERSIVE_DARK_MODE
        windll.dwmapi.DwmSetWindowAttribute(window, dark_title, byref(c_int(dark)), 4)
    except (ImportError, AttributeError, OSError):
        pass


def _set_text(box: tk.Text, text: str) -> None:
    state = box["state"]
    box.configure(state="normal")
    box.delete("1.0", "end")
    box.insert("1.0", text)
    box.configure(state=state)


def _code_box(parent: tk.Misc, **options) -> tk.Text:
    settings = {"font": FONT, "wrap": "none", "relief": "flat", "padx": 6, **options}
    box = tk.Text(parent, highlightthickness=0, **settings)
    # A disabled box takes no focus by itself, so Ctrl+C would not work in it.
    box.bind("<Button-1>", lambda event: box.focus_set(), add="+")
    return box


class CodePane(ttk.Frame):
    """Code with line numbers, highlights and an optional scrolling partner."""

    def __init__(self, parent: tk.Misc, title: str, sign: str, **options) -> None:
        super().__init__(parent)
        self.title, self.sign = title, sign
        self.partner: CodePane | None = None
        self.position = ""
        self.gaps: list[str] = []
        self.rowconfigure(1, weight=1)
        self.columnconfigure(1, weight=1)
        self.heading = ttk.Label(self)
        self.gutter = _code_box(self, width=6, state="disabled", takefocus=0)
        self.code = _code_box(self, width=20, **options)
        self.boxes = (self.gutter, self.code)
        self.down = ttk.Scrollbar(self, command=self._scroll)
        across = ttk.Scrollbar(self, orient="horizontal", command=self.code.xview)
        self.code.configure(xscrollcommand=across.set)
        for box in self.boxes:
            box.configure(yscrollcommand=self._follow)
        self.heading.grid(row=0, column=0, columnspan=3, sticky="w", padx=6, pady=4)
        self.gutter.grid(row=1, column=0, sticky="ns")
        self.code.grid(row=1, column=1, sticky="nsew")
        self.down.grid(row=1, column=2, sticky="ns")
        across.grid(row=2, column=1, sticky="ew")

    def _scroll(self, *position: str) -> None:
        self.code.yview(*position)

    def _follow(self, first: str, last: str) -> None:
        self.down.set(first, last)
        # Boxes moved here report back later. Ignore those echoes, so that they
        # cannot undo a newer scroll.
        if first != self.position:
            self.move(first)
            if self.partner:
                self.partner.move(first)

    def move(self, first: str) -> None:
        self.position = first
        for box in self.boxes:
            box.yview_moveto(first)

    def text(self) -> str:
        return self.code.get("1.0", "end-1c")

    def show(self, text: str) -> None:
        _set_text(self.code, text)
        self.mark(Marks())

    def mark(self, marks: Marks) -> None:
        """Replace the line numbers and all highlights."""
        lines = self.text().split("\n")
        changed = set(marks.lines)
        numbers = (
            f"{n:>4}{self.sign if n in changed else ' '}"
            for n in range(1, len(lines) + 1)
        )
        _set_text(self.gutter, "\n".join(numbers))
        self.heading["text"] = f"{self.title} - lines: {len(lines) - (not lines[-1])}"
        row = tkfont.Font(font=FONT).metrics("linespace")
        for box in self.boxes:
            box.tag_remove("changed", "1.0", "end")
            box.tag_remove("part", "1.0", "end")
            box.tag_delete("gap", *self.gaps)
            for n in marks.lines:
                box.tag_add("changed", f"{n}.0", f"{n + 1}.0")
            for n, count in marks.gaps.items():
                # A gap after the last line has no next line to hold it.
                at_end = n > len(lines)
                space = {"spacing3" if at_end else "spacing1": count * row}
                box.tag_configure(f"gap{n}", **space)
                n_held = n - at_end
                box.tag_add(f"gap{n}", f"{n_held}.0", f"{n_held + 1}.0")
        for n, start, end in marks.parts:
            self.code.tag_add("part", f"{n}.{start}", f"{n}.{end}")
        self.gaps = [f"gap{n}" for n in marks.gaps]
        for box in self.boxes:
            # Measure the gaps now. Tk would otherwise estimate the scroll range.
            box.tk.call(box, "sync")
        # New line numbers start at the top. Bring them back beside the code.
        self.move(str(self.code.yview()[0]))

    def paint(self, theme: dict[str, str], change: str) -> None:
        self.gutter.configure(bg=theme["gutter"], fg=theme["muted"])
        for box in self.boxes:
            box.tag_configure("changed", background=theme[change])
            box.tag_configure("part", background=theme[f"{change}_part"])
            box.tag_raise("sel")


class App(ttk.Frame):
    def __init__(self, root: tk.Tk) -> None:
        super().__init__(root, padding=8)
        self.opened: Snapshot | None = None
        self.outcome: Outcome | None = None
        self.results: Queue[Outcome | Exception] = Queue()
        self.suffix = tk.StringVar(value=next(iter(LANGUAGES)))
        self.status = tk.StringVar()
        self.dark = tk.BooleanVar(value=True)

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))
        self.open_button = ttk.Button(bar, text="Open file...", command=self.open)
        self.clear_button = ttk.Button(bar, text="Clear", command=self.clear)
        self.types = ttk.Combobox(
            bar,
            textvariable=self.suffix,
            values=list(LANGUAGES),
            state="readonly",
            width=6,
        )
        self.run_button = ttk.Button(bar, text="Refine", command=self.run)
        self.save_button = ttk.Button(bar, text="Save as...", command=self.save)
        self.copy_button = ttk.Button(bar, text="Copy result", command=self.copy)
        self.open_button.pack(side="left")
        self.clear_button.pack(side="left", padx=4)
        ttk.Label(bar, text="File type:").pack(side="left", padx=(12, 4))
        self.types.pack(side="left")
        self.run_button.pack(side="left", padx=12)
        self.save_button.pack(side="right")
        self.copy_button.pack(side="right", padx=4)
        ttk.Checkbutton(
            bar, text="Dark mode", variable=self.dark, command=self.paint
        ).pack(side="right", padx=12)

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=120)
        ttk.Label(footer, textvariable=self.status).pack(side="left")

        split = ttk.PanedWindow(self, orient="vertical")
        split.pack(fill="both", expand=True)
        code, metrics = ttk.Frame(split), ttk.Frame(split)
        split.add(code, weight=1)
        split.add(metrics, weight=0)

        code.rowconfigure(0, weight=1)
        code.columnconfigure((0, 1), weight=1, uniform="code")
        self.source = CodePane(code, "Original", "-", undo=True)
        self.result = CodePane(code, "Refined", "+", state="disabled")
        self.source.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.result.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.source.code.bind("<<Modified>>", self._edited)

        self.metrics = _code_box(metrics, height=10, width=20, state="disabled")
        self.metrics.tag_configure("note", wrap="word", lmargin2=16)
        down = ttk.Scrollbar(metrics, command=self.metrics.yview)
        self.metrics.configure(yscrollcommand=down.set)
        down.pack(side="right", fill="y", pady=(8, 0))
        self.metrics.pack(fill="both", expand=True, pady=(8, 0))

        self.paint()
        self.clear()

    def paint(self) -> None:
        """Apply the light or dark colors to every widget."""
        theme = DARK if self.dark.get() else LIGHT
        window, text, field_, border = (
            theme[name] for name in ("window", "text", "field", "border")
        )
        style = ttk.Style(self)
        # The native Windows themes ignore custom colors.
        style.theme_use("clam")
        style.configure(
            ".",
            background=window,
            foreground=text,
            fieldbackground=field_,
            troughcolor=window,
            bordercolor=border,
            lightcolor=window,
            darkcolor=window,
            arrowcolor=text,
            focuscolor=border,
            insertcolor=text,
        )
        style.configure("TButton", background=theme["button"])
        style.configure("TScrollbar", background=theme["button"])
        style.configure("TCombobox", background=theme["button"])
        style.configure("TProgressbar", background=theme["selection"])
        style.configure("TCheckbutton", indicatorbackground=field_)
        style.configure("TCheckbutton", indicatorforeground=text)
        # Clam sets its own hover and disabled colors for each kind of widget.
        for name in ("TButton", "TScrollbar", "TCombobox", "TCheckbutton"):
            hover = window if name == "TCheckbutton" else border
            style.map(
                name,
                background=[("disabled", window), ("active", hover)],
                foreground=[("disabled", theme["muted"])],
                arrowcolor=[("disabled", theme["muted"])],
                bordercolor=[("alternate", border)],
                lightcolor=[("pressed", window)],
                darkcolor=[("pressed", window)],
            )
        style.map("TCheckbutton", indicatorbackground=[("active", field_)])
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", field_)],
            selectbackground=[("readonly", field_)],
            selectforeground=[("readonly", text)],
        )
        popup = self.tk.call("ttk::combobox::PopdownWindow", self.types)
        colors = {"-background": field_, "-foreground": text}
        colors["-selectbackground"] = theme["selection"]
        colors["-selectforeground"] = text
        self.tk.call(f"{popup}.f.l", "configure", *chain(*colors.items()))

        for box in (*self.source.boxes, *self.result.boxes, self.metrics):
            box.configure(
                bg=field_,
                fg=text,
                insertbackground=text,
                selectbackground=theme["selection"],
                selectforeground=text,
            )
        self.source.paint(theme, "removed")
        self.result.paint(theme, "added")
        _paint_title_bar(self.winfo_toplevel(), self.dark.get())

    def clear(self) -> None:
        self.opened = None
        self._reset_result()
        self.source.show("")
        self.source.code.edit_reset()
        self.source.code.focus_set()
        self.status.set("Open a file or paste code, then choose Refine.")

    def open(self) -> None:
        patterns = " ".join(f"*{suffix}" for suffix in LANGUAGES)
        name = filedialog.askopenfilename(filetypes=[("Source files", patterns)])
        if name:
            self.load(Path(name))

    def load(self, path: Path) -> None:
        try:
            opened = Snapshot.load(path, for_path(path))
        except Exception as exc:
            messagebox.showerror("Cannot open file", str(exc))
            return
        self.clear()
        self.opened = opened
        self.suffix.set(path.suffix)
        self.source.show(opened.source)
        self.source.code.edit_reset()
        self.status.set(str(path))

    def run(self) -> None:
        source = self.source.text()
        if not source.strip():
            self.status.set("Nothing to refine. Open a file or paste code first.")
            return
        self._reset_result()
        self._set_busy(True)
        diagnostics = Diagnostics()
        job = (source, self.suffix.get(), self.opened, diagnostics)
        Thread(target=self._work, args=job, daemon=True).start()
        self._poll(diagnostics)

    def _work(self, *job) -> None:
        # Tk is not thread-safe. Only the queue connects this thread to the window.
        try:
            self.results.put(refine_copy(*job))
        except Exception as exc:
            self.results.put(exc)

    def _poll(self, diagnostics: Diagnostics) -> None:
        try:
            result = self.results.get_nowait()
        except Empty:
            if diagnostics.calls:
                call = diagnostics.calls[-1]
                self.status.set(f"Running {call.step} ({call.model})...")
            else:
                self.status.set("Starting...")
            self.after(POLL_MS, self._poll, diagnostics)
            return
        self._set_busy(False)
        self._show_metrics(diagnostics)
        if isinstance(result, Exception):
            self._show_error(result, diagnostics)
        else:
            self._show_outcome(result)

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for button in (self.open_button, self.clear_button, self.run_button):
            button.configure(state=state)
        self.types.configure(state="disabled" if busy else "readonly")
        self.source.code.configure(state=state)
        if busy:
            self.progress.pack(side="right")
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.pack_forget()

    def _edited(self, event: tk.Event) -> None:
        # Tk reports the next edit only after this flag is cleared.
        if not self.source.code.edit_modified():
            return
        self.source.code.edit_modified(False)
        if self.source.partner:
            if self.source.text() == self.outcome.before:
                return
            # The highlights describe the code before this edit.
            self._link(False)
            self.result.mark(Marks())
            self.status.set("Original edited. Choose Refine to compare again.")
        self.source.mark(Marks())

    def _link(self, linked: bool) -> None:
        self.source.partner = self.result if linked else None
        self.result.partner = self.source if linked else None

    def _reset_result(self) -> None:
        self._link(False)
        self.outcome = None
        self.source.mark(Marks())
        self.result.show("")
        _set_text(self.metrics, "")
        for button in (self.save_button, self.copy_button):
            button.configure(state="disabled")

    def _show_metrics(self, diagnostics: Diagnostics) -> None:
        report = StringIO()
        diagnostics.show(report)
        lines = report.getvalue().strip().split("\n")
        _set_text(self.metrics, "\n".join(lines))
        for number, line in enumerate(lines, 1):
            if line.startswith("- "):
                self.metrics.tag_add("note", f"{number}.0", f"{number + 1}.0")

    def _show_error(self, error: Exception, diagnostics: Diagnostics) -> None:
        reason = str(error) or type(error).__name__
        self.status.set("No result: " + reason.splitlines()[0])
        if diagnostics.calls:
            call = diagnostics.calls[-1]
            reason += f"\n\nStopped at: {call.step} ({call.result})"
            if call.note:
                reason += f"\n{call.note}"
        messagebox.showerror("Code not changed", reason)

    def _show_outcome(self, outcome: Outcome) -> None:
        self.result.show(outcome.after)
        if outcome.before == outcome.after:
            self.status.set("Done. The models proposed no changes.")
            return
        self.outcome = outcome
        for button in (self.save_button, self.copy_button):
            button.configure(state="normal")
        left, right = compare(outcome.before, outcome.after)
        self.source.mark(left)
        self.result.mark(right)
        self._link(True)
        first = min(right.lines + list(right.gaps))
        self.result.code.yview(max(first - 4, 0))
        self.status.set(
            f"Done. Lines added: {len(right.lines)}, removed: {len(left.lines)}."
        )

    def copy(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.outcome.after)
        self.status.set("Refined code copied to the clipboard.")

    def save(self) -> None:
        suffix = self.suffix.get()
        path = self.opened.path if self.opened else None
        name = filedialog.asksaveasfilename(
            initialdir=path.parent if path else None,
            initialfile=(path.stem if path else "source") + "_refined" + suffix,
            defaultextension=suffix,
            filetypes=[("Source file", f"*{suffix}"), ("All files", "*.*")],
        )
        if not name:
            return
        try:
            Path(name).write_bytes(self.outcome.raw)
        except OSError as exc:
            messagebox.showerror("Cannot save file", str(exc))
            return
        self.status.set(f"Saved: {name}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="emendator",
        description="Open the Emendator window.",
        epilog="Use emendator-cli to refactor a file in the terminal.",
    )
    parser.add_argument(
        "path", type=Path, nargs="?", help=f"file to open ({', '.join(LANGUAGES)})"
    )
    path = parser.parse_args(argv).path
    try:
        # Without this, Windows blurs the window on scaled displays.
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass
    root = tk.Tk()
    root.title("Emendator")
    root.geometry("1200x800")
    root.minsize(800, 500)
    app = App(root)
    app.pack(fill="both", expand=True)
    if path:
        # Draw the window first, so that an error message appears above it.
        root.update()
        app.load(path)
    root.mainloop()


if __name__ == "__main__":
    main()
