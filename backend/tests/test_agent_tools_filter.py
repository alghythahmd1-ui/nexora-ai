from agent import _schema_for


def test_schema_filter_keeps_only_picked_tools():
    everything = _schema_for(None)
    assert len(everything) >= 10
    picked = _schema_for(["web_search", "calculator"])
    names = {item["name"] for item in picked}
    assert names == {"web_search", "calculator"}


def test_schema_filter_falls_back_when_nothing_matches():
    assert len(_schema_for(["tool_that_does_not_exist"])) == len(_schema_for(None))


def test_retry_safe_tools_are_read_only():
    from agent import RETRY_SAFE
    from tools import TOOLS

    assert "web_search" in RETRY_SAFE
    for name in RETRY_SAFE:
        assert name in TOOLS, name
        assert TOOLS[name].sensitive is False, name
    # write-ish tools must never be in the retry set
    assert "save_note" not in RETRY_SAFE
    assert "write_workspace_file" not in RETRY_SAFE
