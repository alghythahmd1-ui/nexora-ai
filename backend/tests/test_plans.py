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


def test_owner_user_ops(tmp_path):
    acc = make(tmp_path)
    acc.register("u1", "أحمد")
    users = acc.list_users()
    assert users and users[0]["disabled"] is False
    assert acc.set_disabled("u1", True)["disabled"] is True
    assert acc.is_disabled("u1") is True
    acc.set_disabled("u1", False)
    assert acc.is_disabled("u1") is False
    stats = acc.stats()
    assert stats["users"] == 1 and stats["paid_users"] == 0


def test_admin_log_and_notifications(tmp_path):
    acc = make(tmp_path)
    acc.log_admin("plans_updated", "plus")
    assert acc.admin_log()[0]["action"] == "plans_updated"
    acc.add_notification("صيانة الليلة 2ص")
    assert acc.notifications()[0]["text"].startswith("صيانة")
    assert acc.notifications("u-other")[0]["audience"] == "all"


def test_password_presence_and_duplicate_guard(tmp_path):
    acc = make(tmp_path)
    acc.register("ahmed@test", "أحمد")
    assert acc.has_password("ahmed@test") is False
    acc.set_password("ahmed@test", "12345678")
    assert acc.has_password("ahmed@test") is True
    assert acc.has_password("nobody@test") is False


def test_coupon_flow(tmp_path):
    acc = make(tmp_path)
    acc.register("u1", "أحمد")
    coupon = acc.create_coupon("nexora30", 30, "plus", 2)
    assert coupon["code"] == "NEXORA30"
    result = acc.redeem_coupon("u1", "nexora30")
    assert result["ok"] is True and result["tier"] == "plus"
    assert acc.get("u1")["plan"] == "plus"
    again = acc.redeem_coupon("u1", "NEXORA30")
    assert again["ok"] is False and again["reason"] == "already_used"
    acc.register("u2")
    assert acc.redeem_coupon("u2", "NEXORA30")["ok"] is True
    acc.register("u3")
    exhausted = acc.redeem_coupon("u3", "NEXORA30")
    assert exhausted["ok"] is False and exhausted["reason"] == "code_used"
    assert acc.redeem_coupon("u3", "nope")["reason"] == "invalid_code"


def test_revenue_report(tmp_path):
    acc = make(tmp_path)
    acc.register("u1", "أحمد")
    payment = acc.request_payment("u1", "فودافون كاش", "تحويل", 100)
    acc.decide_payment(payment["id"], True)
    report = acc.revenue()
    assert report["total_revenue"] >= 100
    assert report["approved_payments"] == 1
    assert report["paid_users"] == 1


def test_usage_counters(tmp_path):
    acc = make(tmp_path)
    acc.record_usage("gemini", "gemini-3.5-flash-lite", 1200, True)
    acc.record_usage("gemini", "gemini-3.5-flash-lite", 800, False)
    acc.record_usage("pollinations", "openai-fast", 400, True)
    usage = acc.usage()
    day = list(usage)[0]
    assert usage[day]["gemini"]["calls"] == 2
    assert usage[day]["gemini"]["errors"] == 1
    assert usage[day]["gemini"]["ms"] == 2000
    assert usage[day]["pollinations"]["calls"] == 1


def test_guest_account_has_three_messages(tmp_path):
    acc = make(tmp_path)
    guest = acc.register_guest()
    assert guest["id"].startswith("guest-")
    allowed = [acc.check_and_count(guest["id"])["allowed"] for _ in range(4)]
    assert allowed == [True, True, True, False]


def test_guest_upgrade_keeps_identity(tmp_path):
    acc = make(tmp_path)
    guest = acc.register_guest()
    result = acc.upgrade_guest(guest["id"], "ahmed@test", "12345678")
    assert result["ok"] is True
    assert acc.get("ahmed@test")["id"] == "ahmed@test"
    assert acc.get(guest["id"]) is None
    again = acc.upgrade_guest(guest["id"], "x@test", "12345678")
    assert again["ok"] is False
