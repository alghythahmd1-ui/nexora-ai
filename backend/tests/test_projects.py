import zipfile
import io

import pytest

from projects import Projects, safe_path


@pytest.fixture()
def store(tmp_path):
    return Projects(tmp_path)


def test_safe_path_blocks_traversal():
    assert safe_path("/a/b.txt") == "a/b.txt"
    for bad in ("../x", "a/../../b", "", "/", ".."):
        with pytest.raises(ValueError):
            safe_path(bad)


def test_create_write_read_delete(store):
    project = store.create("u1", "موقع تجريبي", "site", "وصف")
    entry = store.write_file("u1", project["id"], "index.html", "<h1>hi</h1>")
    assert entry["path"] == "index.html"
    assert store.read_file("u1", project["id"], "index.html") == "<h1>hi</h1>"
    assert store.get("u1", project["id"])["files"][0]["path"] == "index.html"
    assert store.get("u2", project["id"]) is None
    assert store.delete_file("u1", project["id"], "index.html") is True
    assert store.read_file("u1", project["id"], "index.html") is None


def test_zip_contains_files(store):
    project = store.create("u1", "api", "api")
    store.write_file("u1", project["id"], "main.py", "print('x')")
    blob = store.zip_bytes("u1", project["id"])
    with zipfile.ZipFile(io.BytesIO(blob)) as bundle:
        names = bundle.namelist()
    assert "main.py" in names and "NEXORA.txt" in names


def test_file_size_limit(store):
    project = store.create("u1", "big", "api")
    with pytest.raises(ValueError):
        store.write_file("u1", project["id"], "big.txt", "x" * (512 * 1024 + 5))


def test_delete_project(store):
    project = store.create("u1", "temp", "api")
    assert store.delete("u1", project["id"]) is True
    assert store.list("u1") == []


def test_share_key_and_preview_lookup(store):
    project = store.create("u1", "site", "site")
    key = store.share_key("u1", project["id"])
    assert key and len(key) >= 16
    assert store.share_key("u1", project["id"]) == key  # stable
    found = store.by_key(key)
    assert found and found["id"] == project["id"]
    assert store.by_key("nope") is None
    assert store.share_key("u2", project["id"]) is None
    assert store.list("u1")[0]["preview"] is True
