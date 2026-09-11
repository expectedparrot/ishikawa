"""Atomic project persistence. A short-lived lock rejects concurrent writers."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile

from .models import Analysis


def write_text(path: Path, content: str, *, overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(content)
        return
    name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as handle:
            name = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.path = root / ".ishikawa" / "project.json"

    def load(self) -> Analysis:
        if not self.path.exists():
            raise ValueError(f"No project at {self.root}. Run ishikawa init first.")
        return Analysis.model_validate_json(self.path.read_text(encoding="utf-8"))

    def save(self, analysis: Analysis) -> None:
        validated = Analysis.model_validate(analysis.model_dump())
        write_text(
            self.path,
            json.dumps(validated.model_dump(), indent=2, ensure_ascii=False) + "\n",
            overwrite=True,
        )

    @contextmanager
    def transaction(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock = self.path.parent / "write.lock"
        try:
            lock.mkdir()
        except FileExistsError:
            raise ValueError(
                f"Project is locked: {lock}. Retry after the other writer finishes."
            ) from None
        try:
            yield self
        finally:
            lock.rmdir()
