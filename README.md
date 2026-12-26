# SLA early-warning & backlog triage — SQL case study

A self-directed SQL/BI case study on **synthetic service-desk data**. It turns a raw ticket extract into a fixed-snapshot triage list: which unresponded tickets are already breached, which will breach in the next four hours, and where agents should be reallocated today.

**No employer or client data is used.** The generator is deterministic (`random_state`/seed `42`); rerunning it recreates the same CSVs.

## What is in this repo

| Path | Purpose |
|---|---|
| `generate_data.py` | Builds the synthetic service-desk extract and quarantine log (Python standard library only). |
| `data/` | Generated CSVs (`stg_tickets_raw.csv`, `dim_queue.csv`, `dim_agent.csv`, `fact_tickets.csv`, `dq_quarantine.csv`). |
| `sql/01_schema.sql` | MySQL 8 schema: staging, dimensions, fact and quarantine tables. |
| `sql/02_load.sql` | Loads raw staging with `LOAD DATA LOCAL INFILE`, applies data-quality gates, loads clean facts. |
| `sql/03_sla_summary.sql` … `07_daily_flow.sql` | Attainment, open backlog, queue risk, per-queue SLA and 14-day created-vs-resolved flow. |
| `sql/08_dq_checks.sql` | Returns the counts used in the data-quality gates. |
| `build_case_study.py` | Generates data, loads MySQL, runs every query and writes `results/metrics.json` + `dashboard.html`. |
| `render_dashboard.py` | Renders the flat-colour HTML/CSS dashboard demo from the metrics. |
| `dashboard.html`, `dashboard.png` | Dashboard demo and its 1440×900 screenshot. |
| `results/metrics.json` | Committed output of the last real run. |

## Dashboard note (honest scope)

The dashboard is an **HTML/CSS demo build**, not a native Power BI report. There is **no `.pbix` file in this repo** — Power BI Desktop was not available when this was built, so I did not fabricate one. Power BI/DAX/Power Query are not claimed as tools used on this case study. All SQL, data and dashboard source are here; the screenshot is rendered from `dashboard.html`, and every number in it comes from the MySQL results in `results/metrics.json`.

## Reproduce it

Requirements: Python 3.10+ (standard library only) and a MySQL 8 server with `LOCAL INFILE` enabled, e.g. `SET GLOBAL local_infile=1;`.

```powershell
$env:MYSQL_PORT = "3307"   # optional; defaults to 127.0.0.1:3306, user root
python build_case_study.py
```

Optional env vars: `MYSQL_BIN`, `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PWD`.
The build script runs `generate_data.py`, sources the SQL files in order, executes the queries, and rewrites `results/metrics.json` and `dashboard.html`.
To rerender only the HTML from the committed metrics: `python render_dashboard.py`.

Tested with MySQL 8.0.44 and Python 3.13. The data is synthetic; results depend only on the committed generator and SQL.

## Actual run output

- Snapshot: **2026-03-18 09:42:00**; rolling 30-day window starts 2026-02-16 09:42:00.
- Responded tickets: **12,330**; SLA attainment **92.0%**; average first response **3.9h**.
- Open backlog: **1,284** tickets.
- Unresponded open tickets: **150** — **13 already breached**, **53 at risk in < 4 hours** (breached and at-risk are disjoint: `hrs_left < 0` vs `0 <= hrs_left < 4`).
- All `now()` calls were replaced with a fixed `as_of` parameter so the snapshot is repeatable.

| Queue | Unresponded | Breached | At risk <4h | Avg age (h) | Next ticket | Next breach (h) | Monthly SLA |
|---|---:|---:|---:|---:|---|---:|---:|
| Billing | 61 | 4 | 27 | 2.8 | T0012351 | 0.2 | 89.5% |
| Technical | 37 | 6 | 15 | 5.0 | T0012318 | 0.3 | 93.2% |
| Onboarding | 22 | 1 | 5 | 3.1 | T0012324 | 0.6 | 94.4% |
| Refunds | 11 | 0 | 3 | 1.8 | T0012360 | 0.8 | 91.0% |
| General | 4 | 0 | 2 | 5.0 | T0012317 | 0.2 | 95.4% |
| Complaints | 15 | 2 | 1 | 1.5 | T0012405 | 2.6 | 89.2% |

- Billing holds **27 of the 53** at-risk tickets (**50.9%**) while making up **61 of the 150** unresponded tickets (**40.7%**).
- Over the last 14 full days (04–17 Mar 2026): created **6,393** vs resolved **5,328** → **+1,065 net added** (456.6 vs 380.6 per day). Created exceeded resolved on 13 of 14 days.
- Recommendation: clear the 13 breached tickets first, move agents toward Billing before its next breach (0.2h), then rerun the same fixed-snapshot query. Billing (89.5%) and Complaints (89.2%) are below the 90% target.

### Data-quality gates (actual counts)

| Gate | Result |
|---|---|
| Duplicate ticket IDs | 84 duplicate rows quarantined (0.7%) |
| Null / unknown dimensions | 37 rows rejected (0.3%) |
| Impossible timestamps | 19 tickets flagged and excluded from SLA maths |
| Row reconciliation | 12,620 raw = 12,480 clean + 140 quarantined |

## Files to read first

- `sql/05_queue_risk.sql` — fixed `as_of`, separate breached count, at-risk `<4h`, next-ticket ranking.
- `sql/02_load.sql` — staging → clean/quarantine gating.
- `results/metrics.json` — checked-in numbers behind the dashboard and portfolio copy.
