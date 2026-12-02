# Service usage dashboard

A small, dependency-free dashboard and JSON API for the supplied 30-day service usage dataset. It gives an operations lead request volume, error rate, tracked spend and p95 latency, service/date/search filters, a service-day coverage matrix, paginated activity, a daily volume chart, and an explainable two-week deterioration watch.

## Run

Requires Python 3.9 or newer. From this directory:

```sh
python3 app.py
```

Open <http://localhost:8000>. The API is at `/api/usage`; filters are `service`, `from`, `to`, and `q` (matches service or region).

## Data choices

- Service names are trimmed and lowercased, so the single `Payments-API` variant groups with `payments-api`.
- The two missing `p95_ms` values remain missing. They are excluded from the mean and shown as missing in the table.
- The negative `$-130.28` cost for `search` on 2026-10-09 is preserved in the source row and visibly flagged, but excluded from tracked spend.
- The source has 241 rows, including an exact duplicate for `payments-api` on October 12. The API removes that duplicate to avoid double-counting. The resulting 240 records cover 30 dates; October 19 has seven services rather than eight. The dashboard does not synthesize missing data and flags the incomplete day.
- The coverage matrix is date-filtered but independent of the service and text filters, so it always gives an all-service view for the selected dates. It identifies the missing `web-gateway` record on October 19.
- Trend watch compares each service's latest seven active dates with its previous seven. It flags an error-rate increase of at least 0.25 percentage points or a p95 latency increase of at least 25%, and requires at least five observed days in both windows. It shows the measurements and offers a direct service filter. On this dataset, `search` is flagged: error rate rises from about 0.84% to 2.70%, and mean daily p95 rises from about 331 ms to 1,059 ms.

One thing I would change with more time: let each team tune the trend thresholds to match its own alerting and SLO policies.

## Checks

Run `python3 -m unittest test_data` for the data-handling checks. The API uses only the Python standard library, so there are no package installs or build steps.

## Submission notes

**What I built:** A first-page operations dashboard with request volume, error rate, tracked spend, latency, service/date/search filters, a compact paginated activity table, a service-day coverage matrix, and a trend watch that points to worsening services. The JSON API is available at `/api/usage`.

**How I used Codex:** I asked Codex to build the dashboard from the brief, then checked the supplied data, added handling for the duplicate and invalid values, and wrote tests for those decisions.

**With more time:** I would make the trend thresholds configurable to match a team's SLOs.

Before submitting, publish this repository publicly and complete the form's own-work attestation yourself.
