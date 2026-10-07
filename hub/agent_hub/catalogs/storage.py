"""Content-addressed blob storage. Local volume now; an S3 implementation can follow the same protocol."""

import hashlib
import os
import tempfile
from collections import OrderedDict
from pathlib import Path
from typing import Protocol


class Storage(Protocol):
    def put(self, data: bytes, *, namespace: str = "objects") -> str: ...

    def get(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...

    def writable(self) -> bool: ...


class LocalStorage:
    def __init__(self, root: Path, cache_items: int = 32) -> None:
        self.root = root
        self._cache: OrderedDict[str, bytes] = OrderedDict()
        self._cache_items = cache_items

    def _path(self, key: str) -> Path:
        if ".." in key or key.startswith("/"):
            raise ValueError("invalid storage key")
        return self.root / key

    @staticmethod
    def key_for(data: bytes, namespace: str = "objects") -> str:
        digest = hashlib.sha256(data).hexdigest()
        return f"{namespace}/{digest[:2]}/{digest}.zip"

    def put(self, data: bytes, *, namespace: str = "objects") -> str:
        key = self.key_for(data, namespace)
        path = self._path(key)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            Path(tmp).replace(path)  # atomic within the volume
        return key

    def get(self, key: str) -> bytes:
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        data = self._path(key).read_bytes()
        self._cache[key] = data
        if len(self._cache) > self._cache_items:
            self._cache.popitem(last=False)
        return data

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def writable(self) -> bool:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.root, prefix=".ready-"):
                pass
        except OSError:
            return False
        return True
