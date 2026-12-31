"""Plans, daily limits and manual payments."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from accounts import Accounts  # noqa: E402


def make() -> Accounts:
    return Accounts(Path(tempfile.mkdtemp()))


def test_free_plan_stops_at_daily_limit():
    acc = make()
    acc.update_settings(free_daily_limit=2)
    acc.register("u1", "أحمد")
    assert acc.check_and_count("u1")["allowed"] is True
    assert acc.check_and_count("u1")["allowed"] is True
    third = acc.check_and_count("u1")
    assert third["allowed"] is False and third["reason"] == "daily_limit"


def test_unknown_user_is_rejected():
    acc = make()
    assert acc.check_and_count("nobody")["reason"] == "unknown_user"


def test_approved_payment_unlocks_pro():
    acc = make()
    acc.register("u2", "أحمد")
    payment = acc.request_payment("u2", "فودافون كاش", "تحويل", image="data:image/png;base64,AA")
    assert payment["status"] == "pending"
    result = acc.decide_payment(payment["id"], True)
    assert result["status"] == "approved"
    user = acc.get("u2")
    assert user["plan"] == "pro" and user["daily_limit"] == 0
    # pro users are never blocked by the daily limit
    for _ in range(5):
        assert acc.check_and_count("u2")["allowed"] is True


def test_rejected_payment_keeps_free_plan():
    acc = make()
    acc.register("u3", "أحمد")
    payment = acc.request_payment("u3", "USDT", "")
    acc.decide_payment(payment["id"], False)
    assert acc.get("u3")["plan"] == "free"


def test_price_is_configurable():
    acc = make()
    acc.update_settings(pro_price=250, currency="EGP")
    acc.register("u4", "أحمد")
    assert acc.get("u4")["pro_price"] == 250
    payment = acc.request_payment("u4", "فودافون كاش", "")
    assert payment["amount"] == 250
