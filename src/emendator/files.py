"""Read a source snapshot and commit only against that version."""

import os
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from . import EmendatorError
from .languages import Language

# Bound the initial read and each snapshot recheck independently of token limits.
MAX_SOURCE_BYTES = 1024 * 1024
WINDOWS = os.name == "nt"
BINARY_FLAG = getattr(os, "O_BINARY", 0)


def _read(path: Path) -> tuple[bytes, os.stat_result]:
    if not stat.S_ISREG(path.lstat().st_mode):
        raise EmendatorError(
            f"Expected a regular file, not a symlink or directory: {path}"
        )
    flags = os.O_RDONLY | BINARY_FLAG
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise EmendatorError(f"Expected a regular file: {path}")
        data = stream.read(MAX_SOURCE_BYTES + 1)
    if len(data) > MAX_SOURCE_BYTES:
        raise EmendatorError("Source file exceeds the 1 MiB read limit.")
    return data, info


def _write(stream: BinaryIO, data: bytes, mode: int) -> None:
    if stream.write(data) != len(data):
        raise OSError("Incomplete write")
    stream.flush()
    if not WINDOWS:
        os.chmod(stream.fileno(), mode)
    os.fsync(stream.fileno())


@dataclass(frozen=True)
class Snapshot:
    path: Path
    raw: bytes
    info: os.stat_result
    source: str
    encoding: str
    newline: str

    @classmethod
    def load(cls, path: Path, language: Language) -> "Snapshot":
        data, info = _read(path)
        encoding = language.encoding(data)
        text = data.decode(encoding)
        if not text.strip():
            raise EmendatorError(f"Empty source file: {path}")
        if text.encode(encoding) != data:
            raise EmendatorError(f"Cannot round-trip the source encoding: {encoding}")
        endings = {end for end in ("\n", "\r") if end in text.replace("\r\n", "")}
        if "\r\n" in text:
            endings.add("\r\n")
        if len(endings) > 1:
            raise EmendatorError(
                "Mixed line endings. Normalize the file before editing."
            )
        newline = next(iter(endings), "\n")
        return cls(path, data, info, text.replace(newline, "\n"), encoding, newline)

    def render(self, code: str, language: Language) -> tuple[str, bytes]:
        normalized = code.replace("\r\n", "\n").replace("\r", "\n")
        # A model may omit the last line break or add one of its own.
        content = normalized.rstrip("\n") + self.source[len(self.source.rstrip("\n")) :]
        text = content.replace("\n", self.newline)
        result = text.encode(self.encoding)
        if (
            language.encoding(result) != self.encoding
            or result.decode(self.encoding) != text
        ):
            raise EmendatorError("The proposed edit changes the source encoding.")
        return content, result

    def _check_current(self) -> None:
        data, info = _read(self.path)
        if (
            not os.path.samestat(info, self.info)
            or data != self.raw
            or info.st_mode != self.info.st_mode
            or info.st_mtime_ns != self.info.st_mtime_ns
        ):
            raise EmendatorError(f"Source changed during processing: {self.path}")

    def commit(self, result: bytes) -> Path | None:
        if result == self.raw:
            self._check_current()
            return None

        if WINDOWS and not (self.info.st_mode & stat.S_IWRITE):
            raise EmendatorError(f"Cannot replace a read-only file: {self.path}")

        backup = self.path.with_stem(self.path.stem + "_backup")
        mode = stat.S_IMODE(self.info.st_mode)
        staged = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=self.path.parent, prefix=".emendator-", delete=False
            ) as stream:
                staged = Path(stream.name)
                _write(stream, result, mode)
            self._check_current()
            try:
                flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | BINARY_FLAG
                fd = os.open(backup, flags, 0o600)
            except FileExistsError as exc:
                raise EmendatorError(
                    f"Backup already exists. Move it before retrying: {backup}"
                ) from exc
            try:
                with os.fdopen(fd, "wb") as copy:
                    _write(copy, self.raw, mode)
            except BaseException:
                backup.unlink(missing_ok=True)
                raise
            try:
                self._check_current()
                os.replace(staged, self.path)
            except (OSError, EmendatorError) as exc:
                raise EmendatorError(
                    f"{exc}. Original backup kept at {backup}"
                ) from exc
            return backup
        finally:
            if staged is not None:
                staged.unlink(missing_ok=True)
