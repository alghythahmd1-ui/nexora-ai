from conversations import Conversations


def make(tmp_path):
    return Conversations(tmp_path)


def test_create_append_and_list(tmp_path):
    store = make(tmp_path)
    conv = store.create("u1", "محادثة جديدة")
    store.append("u1", conv["id"], "user", "اشرحلي الـAPI")
    store.append("u1", conv["id"], "assistant", "الـAPI وسيط برمجي")
    items = store.list("u1")
    assert items and items[0]["messages_count"] == 2
    assert items[0]["title"].startswith("اشرحلي")
    full = store.get("u1", conv["id"])
    assert full["messages"][1]["role"] == "assistant"
    assert store.get("u2", conv["id"]) is None


def test_rename_pin_archive_delete(tmp_path):
    store = make(tmp_path)
    conv = store.create("u1")
    store.update("u1", conv["id"], title="مهم", pinned=True)
    assert store.list("u1")[0]["pinned"] is True
    store.update("u1", conv["id"], archived=True)
    assert store.list("u1") == []
    assert store.list("u1", include_archived=True)[0]["archived"] is True
    assert store.delete("u1", conv["id"]) is True
    assert store.get("u1", conv["id"]) is None


def test_search(tmp_path):
    store = make(tmp_path)
    conv = store.create("u1")
    store.append("u1", conv["id"], "user", "عايز خطة تسويق لتطبيق")
    assert store.search("u1", "تسويق")
    assert store.search("u1", "حاجة مش موجودة") == []


def test_migrate_moves_conversations(tmp_path):
    store = make(tmp_path)
    conv = store.create("guest-abc")
    store.append("guest-abc", conv["id"], "user", "أهلاً")
    assert store.migrate("guest-abc", "ahmed@test") == 1
    assert store.list("guest-abc") == []
    assert store.list("ahmed@test")[0]["messages_count"] == 1
