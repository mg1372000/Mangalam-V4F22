"""Simple load test for the Mangalam Production Monitor (plain Python 3, no extra packages).
Usage:  python loadtest.py --url http://192.168.1.141:5000 --user supervisor --password YOURPASS --users 5 --seconds 60
Every virtual user signs in separately, then repeats: ping, full state, batch list, QC list, search - with a 1 s pause.
Prints request count, errors and response times (median, 95th percentile, slowest). Run it for 5, 10, 25 and 50 users and
write down the numbers you measure on YOUR server PC; results from another computer do not apply to it.
Use a Supervisor or Admin account that has no 'must change password' flag (sign in once in the browser first)."""
import argparse, json, threading, time, statistics, urllib.request, http.cookiejar
ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:5000"); ap.add_argument("--user", required=True); ap.add_argument("--password", required=True)
ap.add_argument("--users", type=int, default=5); ap.add_argument("--seconds", type=int, default=30)
a = ap.parse_args()
lat, errs, lock = [], [], threading.Lock()
def call(op, method, path, body=None):
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(a.url + path, method=method, data=json.dumps(body or {}).encode() if method != "GET" else None, headers={"Content-Type": "application/json"})
        with op.open(req, timeout=30) as r:
            r.read()
        ok = True
    except Exception as e:
        ok = False
        with lock: errs.append("%s %s: %s" % (method, path, e))
    if ok:
        with lock: lat.append((time.perf_counter() - t0) * 1000)
    return ok
def worker(i):
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    if not call(op, "POST", "/api/login", {"id": a.user, "password": a.password}): return
    end = time.time() + a.seconds
    while time.time() < end:
        for p in ("/api/ping", "/api/state", "/api/batches?limit=25", "/api/samples?limit=25", "/api/search?q=II"):
            call(op, "GET", p)
        time.sleep(1)
ts = [threading.Thread(target=worker, args=(i,)) for i in range(a.users)]
t0 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]; el = time.time() - t0
lat.sort()
print("users=%d seconds=%.0f requests=%d errors=%d" % (a.users, el, len(lat) + len(errs), len(errs)))
if lat: print("median %.0f ms | 95th percentile %.0f ms | slowest %.0f ms | requests/s %.1f" % (statistics.median(lat), lat[int(len(lat) * .95) - 1], lat[-1], len(lat) / el))
for e in errs[:5]: print("ERROR", e)
