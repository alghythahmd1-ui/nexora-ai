from accounts import Accounts, DEFAULT_PLANS


def make(tmp_path=None):
    import tempfile
    from pathlib import Path
    return Accounts(Path(tmp_path or tempfile.mkdtemp()))


def test_five_tiers_exist():
    acc = make()
    plans = acc.plans()
    assert list(plans) == ["free", "plus", "pro", "business", "enterprise"]
    assert plans["free"]["price"] == 0
    assert plans["pro"]["daily_messages"] == 0  # unlimited, keeps the old promise


def test_free_limits_and_quota(tmp_path):
    acc = make(tmp_path)
    acc.register("u1", "أحمد")
    assert acc.check_quota("u1", "job")["allowed"] is True
    assert acc.check_quota("u1", "job")["allowed"] is True
    third = acc.check_quota("u1", "job")
    assert third["allowed"] is False and third["reason"] == "job_limit"
    assert acc.check_quota("u1", "project", current_count=1)["allowed"] is False


def test_set_plan_upgrades_limits(tmp_path):
    acc = make(tmp_path)
    acc.register("u1", "أحمد")
    user = acc.set_plan("u1", "plus")
    assert user["plan"] == "plus" and user["daily_limit"] == 60
    assert acc.check_quota("u1", "project", current_count=4)["allowed"] is True
    assert acc.check_quota("u1", "project", current_count=5)["allowed"] is False
    back = acc.set_plan("u1", "free")
    assert back["plan"] == "free"


def test_owner_can_edit_prices(tmp_path):
    acc = make(tmp_path)
    updated = acc.update_plans({"plus": {"price": 75, "daily_messages": 80}})
    assert updated["plus"]["price"] == 75
    assert updated["plus"]["daily_messages"] == 80
    assert acc.plans()["plus"]["name_ar"] == "بلس"
