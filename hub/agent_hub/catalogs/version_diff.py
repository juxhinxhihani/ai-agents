"""Compare the files of two published plugin versions: added, removed and changed, with a unified diff for text."""

import difflib
import zipfile
from dataclasses import dataclass, field
from typing import Literal

MAX_FILE_BYTES = 256 * 1024
MAX_PATCH_LINES = 400
MAX_FILES = 300

Status = Literal["added", "removed", "changed"]


@dataclass(frozen=True)
class FileDiff:
    path: str
    status: Status
    added: int = 0
    removed: int = 0
    patch: list[tuple[str, str]] = field(default_factory=list)  # (kind, text) with kind in "+", "-", " ", "@"
    note: str = ""


@dataclass(frozen=True)
class VersionDiff:
    files: list[FileDiff]
    truncated: bool

    @property
    def added(self) -> int:
        return sum(1 for f in self.files if f.status == "added")

    @property
    def removed(self) -> int:
        return sum(1 for f in self.files if f.status == "removed")

    @property
    def changed(self) -> int:
        return sum(1 for f in self.files if f.status == "changed")


def _files(zf: zipfile.ZipFile, prefix: str) -> dict[str, zipfile.ZipInfo]:
    return {
        i.filename[len(prefix) :]: i
        for i in zf.infolist()
        if not i.is_dir() and i.filename.startswith(prefix) and not i.filename.endswith(".DS_Store")
    }


def _text(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> list[str] | None:
    if info.file_size > MAX_FILE_BYTES:
        return None
    try:
        return zf.read(info).decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return None


def _patch(old: list[str], new: list[str]) -> tuple[list[tuple[str, str]], int, int]:
    lines: list[tuple[str, str]] = []
    plus = minus = 0
    for line in difflib.unified_diff(old, new, n=2, lineterm=""):
        if line.startswith(("---", "+++")):
            continue
        if line.startswith("@@"):
            lines.append(("@", line))
        elif line.startswith("+"):
            plus += 1
            lines.append(("+", line[1:]))
        elif line.startswith("-"):
            minus += 1
            lines.append(("-", line[1:]))
        else:
            lines.append((" ", line[1:]))
    return lines, plus, minus


def compare(old_zip: zipfile.ZipFile, old_prefix: str, new_zip: zipfile.ZipFile, new_prefix: str) -> VersionDiff:
    old, new = _files(old_zip, old_prefix), _files(new_zip, new_prefix)
    out: list[FileDiff] = []
    for path in sorted(set(old) | set(new)):
        a, b = old.get(path), new.get(path)
        if a is not None and b is not None:
            if a.CRC == b.CRC and a.file_size == b.file_size:
                continue
            before, after = _text(old_zip, a), _text(new_zip, b)
            if before is None or after is None:
                out.append(FileDiff(path, "changed", note="binary or larger than 256 KB; not shown"))
                continue
            patch, plus, minus = _patch(before, after)
            note = f"showing the first {MAX_PATCH_LINES} lines" if len(patch) > MAX_PATCH_LINES else ""
            out.append(FileDiff(path, "changed", plus, minus, patch[:MAX_PATCH_LINES], note))
        elif b is not None:
            after = _text(new_zip, b)
            if after is None:
                out.append(FileDiff(path, "added", note="binary or larger than 256 KB; not shown"))
            else:
                note = f"showing the first {MAX_PATCH_LINES} lines" if len(after) > MAX_PATCH_LINES else ""
                out.append(FileDiff(path, "added", len(after), 0, [("+", ln) for ln in after[:MAX_PATCH_LINES]], note))
        elif a is not None:
            before = _text(old_zip, a)
            out.append(FileDiff(path, "removed", 0, len(before) if before is not None else 0))
    return VersionDiff(out[:MAX_FILES], len(out) > MAX_FILES)
