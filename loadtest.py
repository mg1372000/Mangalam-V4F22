"""Read-only Mangalam API load test.

Usage:
  MANGALAM_TEST_PASSWORD='...' python loadtest.py --url http://127.0.0.1:5000 --user supervisor --users 5 --seconds 60

Each virtual user signs in separately and sends the returned X-Session token on
subsequent API calls, matching the application's browser authentication model.
The workload is read-only: ping, state, batch history, sample history and search.
Use only a test/staging database and a dedicated test account.
"""
import argparse
import json
import math
import os
import statistics
import threading
import time
import urllib.error
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:5000")
ap.add_argument("--user", required=True)
ap.add_argument("--password", default=os.getenv("MANGALAM_TEST_PASSWORD"))
ap.add_argument("--users", type=int, default=5)
ap.add_argument("--seconds", type=int, default=30)
a = ap.parse_args()

if not a.password:
    ap.error("Set MANGALAM_TEST_PASSWORD or pass --password.")
if a.users < 1 or a.seconds < 1:
    ap.error("--users and --seconds must both be positive.")

base_url = a.url.rstrip("/")
latencies, errors = [], []
lock = threading.Lock()


def request_json(method, path, token=None, body=None):
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if token:
        headers["X-Session"] = token
    req = urllib.request.Request(base_url + path, method=method, data=data, headers=headers)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            status = response.status
        payload = json.loads(raw.decode("utf-8")) if raw else {}
        return status, payload, (time.perf_counter() - started) * 1000
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError("%s %s: %s" % (method, path, exc)) from exc


def record_error(message):
    with lock:
        errors.append(message)


def worker(_index):
    try:
        status, payload, _ = request_json(
            "POST", "/api/login", body={"id": a.user, "password": a.password}
        )
        token = payload.get("token") if status == 200 else None
        if not token:
            record_error("POST /api/login: no session token returned (HTTP %s)" % status)
            return
    except Exception as exc:
        record_error(str(exc))
        return

    deadline = time.monotonic() + a.seconds
    paths = (
        "/api/ping",
        "/api/state",
        "/api/batches?limit=25",
        "/api/samples?limit=25",
        "/api/search?q=II",
    )
    while time.monotonic() < deadline:
        for path in paths:
            try:
                status, _payload, elapsed = request_json("GET", path, token=token)
                if status < 200 or status >= 300:
                    record_error("GET %s: HTTP %s" % (path, status))
                else:
                    with lock:
                        latencies.append(elapsed)
            except Exception as exc:
                record_error(str(exc))
        time.sleep(1)


threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(a.users)]
started = time.monotonic()
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
elapsed = max(time.monotonic() - started, 0.001)

latencies.sort()
total = len(latencies) + len(errors)
print("users=%d elapsed=%.1fs requests=%d successful=%d errors=%d" %
      (a.users, elapsed, total, len(latencies), len(errors)))
if latencies:
    p95_index = min(len(latencies) - 1, max(0, math.ceil(0.95 * len(latencies)) - 1))
    print("median=%.0fms p95=%.0fms max=%.0fms successful_rps=%.2f" %
          (statistics.median(latencies), latencies[p95_index], latencies[-1], len(latencies) / elapsed))
for message in errors[:10]:
    print("ERROR", message)
