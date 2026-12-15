from pathlib import Path
from typing import Protocol


class MediaStorageProtocol(Protocol):
    """Extensible storage abstraction (local disk now, object storage later)."""

    def put(self, key: str, data: bytes) -> None: ...
    def get(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...
    def delete(self, key: str) -> None: ...


class LocalMediaStorage:
    """Protected local filesystem media store outside public frontend assets."""

    def __init__(self, base_dir: str | Path) -> None:
        self._base = Path(base_dir).resolve()
        self._base.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        target = (self._base / key).resolve()
        if not target.is_relative_to(self._base):
            raise ValueError("Invalid media storage key.")
        return target

    def put(self, key: str, data: bytes) -> None:
        path = self._safe_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes:
        path = self._safe_path(key)
        return path.read_bytes()

    def exists(self, key: str) -> bool:
        return self._safe_path(key).is_file()

    def delete(self, key: str) -> None:
        path = self._safe_path(key)
        if path.is_file():
            path.unlink()
