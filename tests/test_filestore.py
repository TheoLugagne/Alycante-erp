"""Unit tests for the content-addressed filestore."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from alycante.exceptions import AlycanteError
from alycante.filestore import FileStore, checksum, get_data_dir, get_filestore


def _payloads_with_shared_prefix() -> tuple[bytes, bytes]:
    seen: dict[str, bytes] = {}
    for index in range(4096):
        payload = f"payload-{index}".encode()
        prefix = checksum(payload)[:2]
        if prefix in seen:
            return seen[prefix], payload
        seen[prefix] = payload
    raise AssertionError("could not find two payloads with the same SHA-256 prefix")


def test_checksum_is_sha256_hex() -> None:
    data = b"hello filestore"
    digest = checksum(data)
    assert digest == hashlib.sha256(data).hexdigest()
    assert len(digest) == 64


def test_checksum_identical_for_same_bytes() -> None:
    assert checksum(b"same") == checksum(b"same")
    assert checksum(b"same") != checksum(b"other")


def test_checksum_rejects_non_bytes() -> None:
    with pytest.raises(TypeError):
        checksum("not-bytes")  # type: ignore[arg-type]


def test_put_get_roundtrip(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    data = "café — UTF-8 body".encode()
    digest = store.put(data)
    assert store.get(digest) == data
    assert store.exists(digest)


def test_put_writes_odoo_like_path(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    data = b"layout"
    digest = store.put(data)
    relative = store.relative_path(digest)
    assert relative == f"{digest[:2]}/{digest}"
    assert (tmp_path / digest[:2] / digest).read_bytes() == data
    assert store.resolve(relative) == (tmp_path / digest[:2] / digest).resolve()


def test_put_same_content_shares_file_and_checksum(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    first = store.put(b"dedup-me")
    second = store.put(b"dedup-me")
    assert first == second
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert len(files) == 1
    assert files[0].name == first


def test_put_leaves_no_temp_files(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    store.put(b"atomic")
    leftovers = [p for p in tmp_path.rglob("*") if p.is_file() and p.name.startswith(".tmp-")]
    assert leftovers == []


def test_put_is_atomic_on_write_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = FileStore(tmp_path)

    def exploding_fdopen(fd: int, mode: str):
        os.close(fd)
        raise OSError("disk full")

    monkeypatch.setattr(os, "fdopen", exploding_fdopen)
    with pytest.raises(OSError, match="disk full"):
        store.put(b"partial")

    leftover_files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert leftover_files == []


def test_get_missing_returns_none(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    digest = checksum(b"absent")
    assert store.get(digest) is None
    assert not store.exists(digest)


def test_delete_removes_file_and_empty_prefix_dir(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    digest = store.put(b"only-one")
    prefix = tmp_path / digest[:2]
    assert prefix.is_dir()
    store.delete(digest)
    assert not store.exists(digest)
    assert not prefix.exists()


def test_delete_keeps_shared_prefix_dir(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    first_payload, second_payload = _payloads_with_shared_prefix()
    first = store.put(first_payload)
    second = store.put(second_payload)
    assert first[:2] == second[:2]
    store.delete(first)
    assert store.get(second) == second_payload
    assert (tmp_path / second[:2]).is_dir()


def test_delete_missing_does_not_raise(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    store.delete(checksum(b"never-written"))


def test_resolve_rejects_parent_and_absolute_paths(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    digest = checksum(b"target")
    with pytest.raises(ValueError):
        store.resolve("../" + store.relative_path(digest))
    with pytest.raises(ValueError):
        store.resolve(str(tmp_path / digest[:2] / digest))
    with pytest.raises(ValueError):
        store.resolve(f"{digest[:2]}/../{digest}")
    with pytest.raises(ValueError):
        store.resolve("/etc/passwd")
    with pytest.raises(ValueError):
        store.resolve(f"zz/{digest}")


def test_get_filestore_uses_data_dir_and_db_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "mydb")
    store = get_filestore()
    assert store.root == tmp_path.resolve() / "mydb"
    digest = store.put(b"from-env")
    assert (tmp_path / "mydb" / digest[:2] / digest).is_file()


def test_get_data_dir_defaults_to_project_filestore(monkeypatch: pytest.MonkeyPatch) -> None:
    get_data_dir()
    monkeypatch.delenv("DATA_DIR", raising=False)
    project_root = Path(__file__).resolve().parent.parent
    assert get_data_dir() == (project_root / "filestore").resolve()


def test_get_filestore_requires_db_name(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "")
    with pytest.raises(AlycanteError, match="DB_NAME"):
        get_filestore()
