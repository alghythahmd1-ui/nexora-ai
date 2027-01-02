"""End-to-end smoke test against a running NEXORA server.

Usage: python3 scripts/smoke.py https://host [admin_key]
Prints PASS/FAIL per check and exits non-zero if anything fails.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://nexora-api-d0adb95f.reverhost.com").rstrip("/")
ADMIN = sys.argv[2] if len(sys.argv) > 2 else ""
results = []


def call(method, path, body=None, token="", admin="", raw=False):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    request.add_header("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    request.add_header("Accept", "application/json, text/html;q=0.9,*/*;q=0.8")
    if token:
        request.add_header("Authorization", "Bearer " + token)
    if admin:
        request.add_header("X-NEXORA-ADMIN-KEY", admin)
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = response.read()
            if raw:
                return response.status, payload
            return response.status, json.loads(payload or b"{}")
    except urllib.error.HTTPError as exc:
        body_text = exc.read()
        try:
            return exc.code, json.loads(body_text or b"{}")
        except Exception:
            return exc.code, {"raw": body_text[:200].decode("utf-8", "replace")}
    except Exception as exc:
        return 0, {"error": f"{type(exc).__name__}: {exc}"}


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ((" · " + str(detail)) if detail else ""))


def wait_awake():
    for _ in range(14):
        status, body = call("GET", "/health")
        if status == 200:
            return body
        time.sleep(5)
    return {}


health = wait_awake()
check("health 200", health.get("ok") is True, f"v{health.get('version')} tools={health.get('tools')}")

stamp = str(int(time.time()))
user = f"smoke{stamp}@test"
status, body = call("POST", "/api/auth/register", {"device_id": user, "password": "12345678"})
token = body.get("token", "")
check("register 200 + token", status == 200 and bool(token), status)
status, body = call("POST", "/api/auth/register", {"device_id": user, "password": "12345678"})
check("duplicate register blocked", status == 409, status)
status, body = call("POST", "/api/auth/register", {"device_id": f"x{stamp}", "password": "123456"})
check("short password arabic message", status == 422 and "8" in str(body.get("detail")), str(body.get("detail"))[:40])
status, body = call("GET", "/api/auth/me", token=token)
check("auth/me", status == 200 and body.get("user", {}).get("id") == user, status)

status, body = call("GET", "/app", raw=True)
check("/app served", status == 200 and b"NEXORA" in body, len(body) if body else 0)
status, body = call("GET", "/manifest.webmanifest")
check("manifest", status == 200 and body.get("start_url") == "/app", status)

status, conv = call("POST", "/api/conversations", {"title": "smoke"}, token=token)
cid = conv.get("conversation", {}).get("id", "")
check("conversation create", status == 200 and bool(cid), cid)
call("POST", f"/api/conversations/{cid}/messages", {"role": "user", "text": "اختبار سريع"}, token=token)
status, listing = call("GET", "/api/conversations", token=token)
check("conversation listed", status == 200 and any(c["id"] == cid for c in listing.get("conversations", [])), status)
status, found = call("GET", "/api/conversations/search?q=smoke", token=token)
check("conversation search", status == 200, len(found.get("results", [])))

status, body = call("POST", "/api/agent/stream", {"message": "قل تمام بس", "history": []}, token=token, raw=True)
stream_text = body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body)
check("chat stream answers", status == 200 and "delta" in stream_text, stream_text[:40].replace("\n", " "))

status, project = call("POST", "/api/projects", {"name": "smoke prj"}, token=token)
pid = project.get("project", {}).get("id", "")
check("project create", status == 200 and bool(pid), pid)
status, body = call("PUT", f"/api/projects/{pid}/file", {"path": "main.py", "content": "print(6*7)"}, token=token)
check("project file write", status == 200, status)
status, body = call("POST", f"/api/projects/{pid}/run", {"path": "main.py"}, token=token)
check("sandbox run", status == 200 and "42" in str(body.get("stdout")), str(body.get("engine")))
status, blob = call("GET", f"/api/projects/{pid}/download", token=token, raw=True)
check("project zip", status == 200 and blob[:2] == b"PK", len(blob) if blob else 0)

status, body = call("POST", "/api/support", {"text": "اختبار الدعم"}, token=token)
check("support ticket", status == 200 and body.get("ticket", {}).get("status") == "open", status)
status, body = call("POST", "/api/memory", {"text": "ملاحظة اختبار"}, token=token)
check("memory add", status == 200 and len(body.get("items", [])) >= 1, status)

status, body = call("GET", "/api/tools")
check("tools >= 18", status == 200 and len(body.get("tools", [])) >= 18, len(body.get("tools", [])))

if ADMIN:
    status, body = call("GET", "/api/admin/health", admin=ADMIN)
    check("admin health", status == 200 and body.get("ok") is True, status)
    status, body = call("POST", "/api/admin/coupons", {"code": f"SMOKE{stamp}", "days": 7, "tier": "plus", "max_uses": 1}, admin=ADMIN)
    check("coupon create", status == 200, status)
    status, body = call("POST", "/api/coupon/redeem", {"code": f"SMOKE{stamp}"}, token=token)
    check("coupon redeem", status == 200 and body.get("tier") == "plus", status)
    status, body = call("GET", "/api/admin/revenue", admin=ADMIN)
    check("revenue", status == 200 and "total_revenue" in body, status)
    status, body = call("GET", "/api/admin/usage", admin=ADMIN)
    check("usage metering", status == 200, status)

failed = [name for name, ok, _ in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
if failed:
    print("failed:", ", ".join(failed))
    sys.exit(1)
