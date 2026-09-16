"""Content-addressed filestore (Odoo-like SHA-256 layout, atomic writes).

Files live at ``{DATA_DIR}/{DB_NAME}/{checksum[:2]}/{checksum}``.
``DATA_DIR`` defaults to ``{project}/filestore``. Locations stored in the
database are relative paths ``{checksum[:2]}/{checksum}`` — never absolute.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

from dotenv import load_dotenv

from alycante.exceptions import AlycanteError

_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_dotenv_loaded = False


def _ensure_dotenv_loaded() -> None:
    global _dotenv_loaded
    if _dotenv_loaded:
        return
    env_file = _PROJECT_ROOT / ".env"
    if env_file.is_file():
        load_dotenv(env_file)
    _dotenv_loaded = True


def _normalize_checksum(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Invalid SHA-256 checksum: {value!r}")
    digest = value.strip().lower()
    if not _SHA256_HEX.fullmatch(digest):
        raise ValueError(f"Invalid SHA-256 checksum: {value!r}")
    return digest


def checksum(data: bytes) -> str:
    """Return the SHA-256 hex digest of *data*."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError(f"filestore payload must be bytes, got {type(data).__name__}")
    return hashlib.sha256(bytes(data)).hexdigest()


def get_data_dir() -> Path:
    """Return the filestore root (``DATA_DIR``, default ``{project}/filestore``)."""
    _ensure_dotenv_loaded()
    raw = os.getenv("DATA_DIR", "").strip()
    if not raw:
        return (_PROJECT_ROOT / "filestore").resolve()
    path = Path(raw)
    if not path.is_absolute():
        path = _PROJECT_ROOT / path
    return path.resolve()


def _db_name() -> str:
    _ensure_dotenv_loaded()
    name = os.getenv("DB_NAME", "").strip()
    if not name:
        raise AlycanteError("DB_NAME is required in .env")
    if name in {".", ".."} or "/" in name or "\\" in name:
        raise AlycanteError(f"Invalid DB_NAME for filestore: {name!r}")
    return name


class FileStore:
    """SHA-256 content-addressed store rooted at *root*."""

    __slots__ = ("root",)

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def relative_path(self, digest: str) -> str:
        """Return the database location ``{ab}/{checksum}`` for *digest*."""
        digest = _normalize_checksum(digest)
        return f"{digest[:2]}/{digest}"

    def resolve(self, location: str) -> Path:
        """Resolve a relative location under this store; reject path traversal."""
        digest = self._checksum_from_location(location)
        path = (self.root / digest[:2] / digest).resolve()
        self._assert_inside_root(path)
        return path

    def put(self, data: bytes) -> str:
        """Write *data* atomically and return its SHA-256 checksum."""
        digest = checksum(data)
        dest = self._file_path(digest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_file():
            return digest

        fd, tmp_name = tempfile.mkstemp(prefix=f".tmp-{digest[:8]}-", dir=dest.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, dest)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        return digest

    def get(self, digest: str) -> bytes | None:
        """Return file bytes for *digest*, or ``None`` if it is missing."""
        path = self._file_path(digest)
        try:
            return path.read_bytes()
        except FileNotFoundError:
            return None

    def exists(self, digest: str) -> bool:
        """Return whether a file for *digest* is present."""
        return self._file_path(digest).is_file()

    def delete(self, digest: str) -> None:
        """Remove the file for *digest* and its prefix directory if empty.

        Missing files are ignored.
        """
        path = self._file_path(digest)
        path.unlink(missing_ok=True)
        parent = path.parent
        if parent != self.root and parent.is_dir():
            try:
                parent.rmdir()
            except OSError:
                pass

    def _checksum_from_location(self, location: str) -> str:
        if not isinstance(location, str) or not location.strip():
            raise ValueError(f"Invalid filestore location: {location!r}")
        if Path(location).is_absolute():
            raise ValueError(f"Filestore location must be relative: {location!r}")
        normalized = location.replace("\\", "/").strip()
        if normalized.startswith("/") or normalized.startswith("~"):
            raise ValueError(f"Filestore location must be relative: {location!r}")
        parts = normalized.split("/")
        if len(parts) != 2 or any(part in {"", ".", ".."} for part in parts):
            raise ValueError(f"Invalid filestore location: {location!r}")
        prefix, digest = parts
        digest = _normalize_checksum(digest)
        if prefix != digest[:2]:
            raise ValueError(f"Invalid filestore location: {location!r}")
        return digest

    def _file_path(self, digest: str) -> Path:
        digest = _normalize_checksum(digest)
        path = (self.root / digest[:2] / digest).resolve()
        self._assert_inside_root(path)
        return path

    def _assert_inside_root(self, path: Path) -> None:
        root = self.root.resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"Filestore path escapes root: {path}")


def get_filestore() -> FileStore:
    """Return the filestore for ``DATA_DIR`` and ``DB_NAME``."""
    return FileStore(get_data_dir() / _db_name())


__all__ = [
    "FileStore",
    "checksum",
    "get_data_dir",
    "get_filestore",
]
