#!/usr/bin/env python3
"""Small standard-library API and dashboard for service usage."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import json

ROOT = Path(__file__).parent
DATA = json.loads((ROOT / "service-usage.json").read_text())


def clean(row):
    item = dict(row)
    item["service"] = item["service"].strip().lower()
    item["cost_valid"] = item["cost_usd"] is not None and item["cost_usd"] >= 0
    return item


_normalized = [clean(row) for row in DATA]
_seen = set()
ROWS = []
for _row in _normalized:
    _key = tuple(sorted(_row.items()))
    if _key not in _seen:
        _seen.add(_key)
        ROWS.append(_row)
DUPLICATES_REMOVED = len(_normalized) - len(ROWS)


def filtered(params):
    service = params.get("service", [""])[0].strip().lower()
    start, end = params.get("from", [""])[0], params.get("to", [""])[0]
    search = params.get("q", [""])[0].strip().lower()
    rows = ROWS
    if service and service != "all":
        rows = [r for r in rows if r["service"] == service]
    if start:
        rows = [r for r in rows if r["date"] >= start]
    if end:
        rows = [r for r in rows if r["date"] <= end]
    if search:
        rows = [r for r in rows if search in r["service"] or search in r["region"]]
    return rows


def summary(rows):
    requests = sum(r["requests"] for r in rows)
    errors = sum(r["errors"] for r in rows)
    valid_costs = [r["cost_usd"] for r in rows if r["cost_valid"]]
    latencies = [r["p95_ms"] for r in rows if r["p95_ms"] is not None]
    days = sorted({r["date"] for r in rows})
    expected_per_day = len({r["service"] for r in ROWS})
    per_day = {}
    for r in rows:
        per_day.setdefault(r["date"], set()).add(r["service"])
    # A service/search filter changes the expected coverage, so only flag gaps
    # when the view includes the full service set.
    full_service_view = {r["service"] for r in rows} == {r["service"] for r in ROWS}
    incomplete = [d for d in days if full_service_view and len(per_day[d]) < expected_per_day]
    return {
        "requests": requests, "errors": errors,
        "error_rate": errors / requests if requests else 0,
        "cost_usd": round(sum(valid_costs), 2),
        "avg_p95_ms": round(sum(latencies) / len(latencies)) if latencies else None,
        "records": len(rows), "days": len(days), "incomplete_days": incomplete,
        "invalid_costs": sum(not r["cost_valid"] for r in rows),
        "duplicates_removed": DUPLICATES_REMOVED,
    }


def trend_watch(rows):
    """Compare each service's latest 7 active dates with the previous 7."""
    dates = sorted({r["date"] for r in rows})
    if len(dates) < 14:
        return {"available": False, "reason": "Select a range with at least 14 active days."}
    prior, recent = set(dates[-14:-7]), set(dates[-7:])
    by_service = {}
    for row in rows:
        by_service.setdefault(row["service"], []).append(row)

    def metrics(records):
        requests = sum(r["requests"] for r in records)
        errors = sum(r["errors"] for r in records)
        latency = [r["p95_ms"] for r in records if r["p95_ms"] is not None]
        return {"error_rate": errors / requests * 100 if requests else 0,
                "p95_ms": sum(latency) / len(latency) if latency else None,
                "requests": requests, "days": len({r["date"] for r in records})}

    candidates = []
    for service, service_rows in by_service.items():
        before = metrics([r for r in service_rows if r["date"] in prior])
        after = metrics([r for r in service_rows if r["date"] in recent])
        if before["days"] < 5 or after["days"] < 5:
            continue
        error_delta = after["error_rate"] - before["error_rate"]
        latency_change = ((after["p95_ms"] / before["p95_ms"] - 1) * 100
                          if before["p95_ms"] and after["p95_ms"] is not None else 0)
        # A signal requires a material error-rate increase (0.25pp) or a
        # 25% latency increase. Score ranks the largest normalized change.
        score = max(error_delta / 0.25, latency_change / 25)
        if error_delta >= 0.25 or latency_change >= 25:
            candidates.append({"service": service, "before": before, "recent": after,
                               "error_delta_pp": round(error_delta, 2),
                               "latency_change_pct": round(latency_change, 1), "score": score})
    candidates.sort(key=lambda item: item["score"], reverse=True)
    return {"available": True, "prior_start": dates[-14], "prior_end": dates[-8],
            "recent_start": dates[-7], "recent_end": dates[-1],
            "services_checked": len(by_service), "signals": candidates}


def service_coverage(params):
    """Build a date-scoped matrix independent of text/service table filters."""
    start, end = params.get("from", [""])[0], params.get("to", [""])[0]
    rows = [r for r in ROWS if (not start or r["date"] >= start)
            and (not end or r["date"] <= end)]
    dates = sorted({r["date"] for r in rows})
    services = sorted({r["service"] for r in ROWS})
    present = {service: {day: False for day in dates} for service in services}
    for row in rows:
        present[row["service"]][row["date"]] = True
    return {"dates": dates, "services": services, "present": present,
            "missing": sum(not value for days in present.values() for value in days.values())}


class Handler(BaseHTTPRequestHandler):
    def send_json(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/usage":
            rows = filtered(parse_qs(parsed.query))
            return self.send_json({"summary": summary(rows), "records": rows,
                                   "services": sorted({r["service"] for r in ROWS}),
                                   "trend_watch": trend_watch(rows),
                                   "coverage": service_coverage(parse_qs(parsed.query))})
        if parsed.path in ("/", "/index.html"):
            body = (ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        self.send_error(404)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    print("Service usage dashboard: http://localhost:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
