from __future__ import annotations

import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
import django  # noqa: E402

django.setup()

from apps.core.rls import tenant_atomic  # noqa: E402
from apps.system.models import Institution, User, UserRoleAssignment  # noqa: E402
from apps.system.permissions_catalog import seed_institution_default_roles  # noqa: E402

BASE = "http://127.0.0.1:8000"


def _http(
    method: str, path: str, *, headers: dict | None = None, body: dict | None = None
) -> tuple[int, float]:
    req_hdrs = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{BASE}{path}", data=data, headers=req_hdrs, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
            return resp.status, (time.perf_counter() - t0) * 1000.0
    except urllib.error.HTTPError as exc:
        exc.read()
        return exc.code, (time.perf_counter() - t0) * 1000.0
    except Exception:
        return 599, (time.perf_counter() - t0) * 1000.0


def _summarize(name: str, workers: int, results: list[tuple[int, float]], duration_sec: float) -> dict:
    lats = sorted(lat for _, lat in results)
    errs = sum(1 for st, _ in results if st >= 400)
    n = len(results)
    return {
        "scenario": name,
        "users": workers,
        "total_requests": n,
        "duration_sec": round(duration_sec, 2),
        "rps": round(n / duration_sec, 2) if duration_sec > 0 else 0.0,
        "error_count": errs,
        "error_rate_pct": round(100.0 * errs / n, 2) if n else 0.0,
        "p50_ms": round(statistics.median(lats), 2) if lats else 0.0,
        "p95_ms": round(lats[min(n - 1, int(0.95 * n))], 2) if lats else 0.0,
        "p99_ms": round(lats[min(n - 1, int(0.99 * n))], 2) if lats else 0.0,
        "max_ms": round(max(lats), 2) if lats else 0.0,
    }


def _run_fixed(name: str, workers: int, total_requests: int, targets: list) -> dict:
    def _hit(i: int) -> tuple[int, float]:
        m, p, h = targets[i % len(targets)]
        return _http(m, p, headers=h)

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        res = list(pool.map(_hit, range(total_requests)))
    return _summarize(name, workers, res, time.perf_counter() - t0)


def _run_soak(name: str, workers: int, seconds: float, targets: list) -> dict:
    results: list[tuple[int, float]] = []
    t0 = time.perf_counter()
    end_at = t0 + seconds

    def _worker(wid: int) -> list[tuple[int, float]]:
        local_res: list[tuple[int, float]] = []
        idx = wid
        while time.perf_counter() < end_at:
            m, p, h = targets[idx % len(targets)]
            local_res.append(_http(m, p, headers=h))
            idx += workers
        return local_res

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for chunk in pool.map(_worker, range(workers)):
            results.extend(chunk)
    return _summarize(name, workers, results, time.perf_counter() - t0)


def main() -> None:
    inst, _ = Institution.objects.get_or_create(
        code="LIVEAUD", defaults={"name": "Live Audit", "slug": "live-aud"}
    )
    with tenant_atomic(inst.id):
        role = seed_institution_default_roles(inst)
    email = "liveaudit@liveaud.edu"
    user, created = User.objects.get_or_create(
        email=email, defaults={"full_name": "Live Audit", "institution": inst}
    )
    if created or not user.check_password("AuditPassword!123"):
        user.set_password("AuditPassword!123")
        user.save()
    with tenant_atomic(inst.id):
        UserRoleAssignment.objects.get_or_create(institution=inst, user=user, role=role)

    req = urllib.request.Request(
        f"{BASE}/api/v1/auth/login",
        data=json.dumps({"email": email, "password": "AuditPassword!123"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        tok = json.loads(resp.read().decode())["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    targets = [
        ("GET", "/health", None),
        ("GET", "/api/v1/meta", None),
        ("GET", "/api/v1/system/roles", hdr),
        ("GET", "/api/v1/academic/programmes", hdr),
        ("GET", "/api/v1/finance/invoices", hdr),
        ("GET", "/api/v1/hr/employees", hdr),
    ]

    scenarios = [
        _run_fixed("Load (Steady Concurrency)", workers=16, total_requests=250, targets=targets),
        _run_fixed("Stress (High Concurrency Ramp)", workers=48, total_requests=500, targets=targets),
        _run_fixed("Spike (Sudden 64-User Burst)", workers=64, total_requests=320, targets=targets),
        _run_soak("Soak (10s Sustained Mixed)", workers=12, seconds=10.0, targets=targets),
    ]

    out_path = r"C:\Users\WIN 10\.gemini\antigravity\brain\90180d24-53b4-4c9f-9f84-300b1c425d5d\scratch\perf_results.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(scenarios, fh, indent=2)
    print(json.dumps(scenarios, indent=2))


if __name__ == "__main__":
    main()
