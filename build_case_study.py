"""Generate data, load it into MySQL 8, run the SQL and render the dashboard.

Connection settings (all optional):
  MYSQL_BIN   full path to the mysql client (default: mysql on PATH)
  MYSQL_HOST  default 127.0.0.1
  MYSQL_PORT  default 3306
  MYSQL_USER  default root
  MYSQL_PWD   password, if your local server needs one

The server must allow LOCAL INFILE for the CSV loads (SET GLOBAL local_infile=1).
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SQL = ROOT / "sql"
RESULTS = ROOT / "results"
MYSQL = os.environ.get("MYSQL_BIN") or shutil.which("mysql") or "mysql"
BASE = [
    MYSQL,
    "--protocol=TCP",
    "-h",
    os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "-P",
    os.environ.get("MYSQL_PORT", "3306"),
    "-u",
    os.environ.get("MYSQL_USER", "root"),
]


def run_mysql(args, *, capture=False):
    proc = subprocess.run(BASE + args, cwd=ROOT, text=True, capture_output=True, encoding="utf-8")
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise SystemExit(f"mysql failed ({proc.returncode}): {' '.join(args)}")
    return proc.stdout if capture else ""


def source(filename, *, local_infile=False, capture=False):
    args = (["--local-infile=1"] if local_infile else []) + ["-e", f"source sql/{filename}"]
    if capture:
        args = ["--batch", "--raw"] + args
    return run_mysql(args, capture=capture)


def parse_tsv(text):
    rows = list(csv.reader(io.StringIO(text.strip()), delimiter="\t"))
    if not rows:
        return []
    header = rows[0]
    return [dict(zip(header, row)) for row in rows[1:]]


def num(value):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return float(value)


def main():
    subprocess.run([sys.executable, str(ROOT / "generate_data.py")], cwd=ROOT, check=True)
    source("01_schema.sql")
    source("02_load.sql", local_infile=True)

    sla = parse_tsv(source("03_sla_summary.sql", capture=True))[0]
    backlog = parse_tsv(source("04_backlog.sql", capture=True))[0]
    queue_risk = parse_tsv(source("05_queue_risk.sql", capture=True))
    queue_sla = {r["queue_name"]: num(r["sla_attainment_pct"]) for r in parse_tsv(source("06_queue_sla.sql", capture=True))}
    daily = parse_tsv(source("07_daily_flow.sql", capture=True))
    dq_rows = parse_tsv(source("08_dq_checks.sql", capture=True))

    metrics = {
        "snapshot": "2026-03-18 09:42:00",
        "window_start": "2026-02-16 09:42:00",
        "window_days": 30,
        "sla": {
            "responded_tickets": num(sla["responded_tickets"]),
            "sla_attainment_pct": num(sla["sla_attainment_pct"]),
            "avg_first_response_hrs": num(sla["avg_first_response_hrs"]),
        },
        "backlog": {"open_backlog": num(backlog["open_backlog"])},
        "queue_risk": [
            {
                **{k: num(v) if k not in ("queue_name", "next_ticket") else v for k, v in row.items()},
                "sla_attainment_pct": queue_sla.get(row["queue_name"]),
            }
            for row in queue_risk
        ],
        "daily_flow": [{"day": r["day"], "created": num(r["created"]), "resolved": num(r["resolved"])} for r in daily],
        "dq": {r["check_name"]: num(r["n"]) for r in dq_rows},
    }

    totals = {
        "unresponded": sum(q["unresponded"] for q in metrics["queue_risk"]),
        "breached": sum(q["breached"] for q in metrics["queue_risk"]),
        "at_risk_4h": sum(q["at_risk_4h"] for q in metrics["queue_risk"]),
    }
    top = max(metrics["queue_risk"], key=lambda q: q["at_risk_4h"])
    totals.update(
        {
            "top_queue": top["queue_name"],
            "top_at_risk": top["at_risk_4h"],
            "top_share_of_risk_pct": round(100 * top["at_risk_4h"] / totals["at_risk_4h"], 1)
            if totals["at_risk_4h"]
            else 0,
            "top_unresponded": top["unresponded"],
            "top_share_of_unresponded_pct": round(100 * top["unresponded"] / totals["unresponded"], 1)
            if totals["unresponded"]
            else 0,
            "next_breach_hrs": top["next_breach_hrs"],
            "next_ticket": top["next_ticket"],
            "daily_created_total": sum(d["created"] for d in metrics["daily_flow"]),
            "daily_resolved_total": sum(d["resolved"] for d in metrics["daily_flow"]),
        }
    )
    totals["daily_net_added"] = totals["daily_created_total"] - totals["daily_resolved_total"]
    totals["avg_daily_created"] = round(totals["daily_created_total"] / len(metrics["daily_flow"]), 1)
    totals["avg_daily_resolved"] = round(totals["daily_resolved_total"] / len(metrics["daily_flow"]), 1)
    metrics["totals"] = totals

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    from render_dashboard import render

    (ROOT / "dashboard.html").write_text(render(metrics), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    print("Wrote results/metrics.json and dashboard.html")


if __name__ == "__main__":
    main()
