from agent import _schema_for


def test_schema_filter_keeps_only_picked_tools():
    everything = _schema_for(None)
    assert len(everything) >= 10
    picked = _schema_for(["web_search", "calculator"])
    names = {item["name"] for item in picked}
    assert names == {"web_search", "calculator"}


def test_schema_filter_falls_back_when_nothing_matches():
    assert len(_schema_for(["tool_that_does_not_exist"])) == len(_schema_for(None))
