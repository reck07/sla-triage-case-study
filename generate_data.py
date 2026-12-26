"""Generate the synthetic service-desk extract for the SLA case study.

No employer, client or real ticket data is used. The fixed snapshot time
(2026-03-18 09:42:00) is what the SQL uses; nothing depends on today's date.
"""

from __future__ import annotations

import csv
import json
import random
import shutil
from datetime import datetime, timedelta
from pathlib import Path

AS_OF = datetime(2026, 3, 18, 9, 42, 0)
START = AS_OF - timedelta(days=30)
SEED = 42
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

QUEUES = [
    # queue_id, name, first-response SLA hours
    (1, "Billing", 6),
    (2, "Technical", 8),
    (3, "Onboarding", 8),
    (4, "Refunds", 6),
    (5, "Complaints", 5),
    (6, "General", 8),
]
QUEUE_BY_ID = {q[0]: q for q in QUEUES}
QUEUE_WEIGHTS = [0.22, 0.24, 0.15, 0.14, 0.13, 0.12]
UNRESPONDED_WEIGHTS = [0.42, 0.22, 0.12, 0.10, 0.08, 0.06]
MET_PROB = {1: 0.90, 2: 0.93, 3: 0.94, 4: 0.91, 5: 0.89, 6: 0.95}
# probability an unresponded ticket is (inside next 4h, already breached)
UNRESP_STATE = {
    1: (0.42, 0.15),
    2: (0.28, 0.10),
    3: (0.22, 0.08),
    4: (0.25, 0.10),
    5: (0.18, 0.08),
    6: (0.15, 0.05),
}
PRIORITIES = [("Low", 0.22), ("Medium", 0.38), ("High", 0.27), ("Urgent", 0.13)]
STATUSES = ["OPEN", "PENDING"]


def write_csv(path: Path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else ""


def weighted_choice(rng, values, weights):
    return rng.choices(values, weights=weights, k=1)[0]


def make_response(rng, sla_hrs, met):
    if met:
        return rng.uniform(0.03 * sla_hrs, 0.97 * sla_hrs)
    return sla_hrs + rng.uniform(0.2, 5.0)


def main():
    rng = random.Random(SEED)
    if DATA.exists():
        shutil.rmtree(DATA)
    DATA.mkdir(parents=True)

    agents = []
    agent_teams = ["Billing", "Technical", "Onboarding", "Refunds", "Complaints", "General"]
    shifts = ["Morning", "Afternoon", "Night"]
    for agent_id in range(1, 41):
        team = agent_teams[(agent_id - 1) % len(agent_teams)]
        agents.append((agent_id, f"Agent {agent_id:02d}", team, shifts[(agent_id - 1) % 3]))
    agent_ids = [a[0] for a in agents]

    def priority():
        return weighted_choice(rng, [p[0] for p in PRIORITIES], [p[1] for p in PRIORITIES])

    tickets = []

    # 1) 150 open tickets that still have no first response
    for _ in range(150):
        qid = weighted_choice(rng, [q[0] for q in QUEUES], UNRESPONDED_WEIGHTS)
        qname, sla = QUEUE_BY_ID[qid][1], QUEUE_BY_ID[qid][2]
        risk_p, breach_p = UNRESP_STATE[qid]
        roll = rng.random()
        if roll < risk_p:
            hrs_left = rng.uniform(0.1, 3.9)
        elif roll < risk_p + breach_p:
            hrs_left = -rng.uniform(0.2, 3.0)
        else:
            hrs_left = rng.uniform(4.1, sla - 0.05)
        age_hrs = sla - hrs_left
        created = AS_OF - timedelta(hours=age_hrs)
        tickets.append(
            {
                "queue_id": qid,
                "agent_id": rng.choice(agent_ids),
                "priority": priority(),
                "status": rng.choices(STATUSES, weights=[0.72, 0.28], k=1)[0],
                "created_at": created,
                "first_response_at": None,
                "resolved_at": None,
            }
        )

    # 2) 1,134 open tickets that already had a first response
    for _ in range(1134):
        qid = weighted_choice(rng, [q[0] for q in QUEUES], QUEUE_WEIGHTS)
        sla = QUEUE_BY_ID[qid][2]
        met = rng.random() < MET_PROB[qid]
        resp_h = make_response(rng, sla, met)
        # Put first response before the snapshot; ticket can still be unresolved.
        created = AS_OF - timedelta(hours=resp_h + rng.uniform(0.1, 24 * 10))
        first_response = created + timedelta(hours=resp_h)
        tickets.append(
            {
                "queue_id": qid,
                "agent_id": rng.choice(agent_ids),
                "priority": priority(),
                "status": rng.choices(STATUSES, weights=[0.68, 0.32], k=1)[0],
                "created_at": created,
                "first_response_at": first_response,
                "resolved_at": None,
            }
        )

    # 3) 11,196 resolved / closed tickets across the 30-day window
    for _ in range(11196):
        qid = weighted_choice(rng, [q[0] for q in QUEUES], QUEUE_WEIGHTS)
        sla = QUEUE_BY_ID[qid][2]
        met = rng.random() < MET_PROB[qid]
        resp_h = make_response(rng, sla, met)
        resolve_h = rng.uniform(0.25, 8.0)
        while True:
            resolved_at = START + timedelta(hours=rng.uniform(0, (AS_OF - START).total_seconds() / 3600 - 2))
            created = resolved_at - timedelta(hours=resp_h + resolve_h)
            if created >= START:
                break
        first_response = created + timedelta(hours=resp_h)
        tickets.append(
            {
                "queue_id": qid,
                "agent_id": rng.choice(agent_ids),
                "priority": priority(),
                "status": "CLOSED" if rng.random() < 0.96 else "RESOLVED",
                "created_at": created,
                "first_response_at": first_response,
                "resolved_at": resolved_at,
            }
        )

    # Sort by created time, then give clean tickets IDs.
    tickets.sort(key=lambda t: t["created_at"])
    clean_rows = []
    for idx, t in enumerate(tickets, start=1):
        clean_rows.append(
            {
                "ticket_id": f"T{idx:07d}",
                "queue_id": t["queue_id"],
                "agent_id": t["agent_id"],
                "priority": t["priority"],
                "status": t["status"],
                "created_at": t["created_at"],
                "first_response_at": t["first_response_at"],
                "resolved_at": t["resolved_at"],
            }
        )

    # Build raw staging rows = clean + 84 duplicate rows + 37 bad dimensions + 19 impossible timestamps.
    raw_rows = [dict(r) for r in clean_rows]

    duplicate_sources = rng.sample(clean_rows, 84)
    raw_rows.extend(dict(r) for r in duplicate_sources)

    bad_dim_rows = []
    for i in range(1, 38):
        created = AS_OF - timedelta(days=rng.uniform(1, 29), hours=rng.uniform(0, 20))
        row = {
            "ticket_id": f"T009{i:04d}",
            "queue_id": None if i % 4 == 0 else (999 if i % 4 == 1 else 1),
            "agent_id": None if i % 5 == 0 else (999 if i % 5 == 1 else 2),
            "priority": "UNKNOWN" if i % 6 == 0 else "Medium",
            "status": "OPEN" if i % 7 != 0 else "UNKNOWN",
            "created_at": created,
            "first_response_at": None,
            "resolved_at": None,
        }
        # Make sure every invalid-dimension row is invalid in at least one dimension.
        if row["queue_id"] in agent_ids or row["agent_id"] is None:
            pass
        if (
            row["queue_id"] in QUEUE_BY_ID
            and row["agent_id"] in agent_ids
            and row["priority"] in ("Low", "Medium", "High", "Urgent")
            and row["status"] in ("OPEN", "PENDING", "RESOLVED", "CLOSED")
        ):
            row["queue_id"] = 999
        bad_dim_rows.append(row)
    raw_rows.extend(bad_dim_rows)

    bad_time_rows = []
    for i in range(1, 20):
        created = AS_OF - timedelta(days=rng.uniform(2, 28), hours=rng.uniform(0, 15))
        if i % 2:
            first_response = created - timedelta(hours=rng.uniform(0.2, 2))
            resolved = None
        else:
            first_response = created + timedelta(hours=1)
            resolved = first_response - timedelta(hours=rng.uniform(0.2, 1))
        row = {
            "ticket_id": f"T0091{i:03d}",
            "queue_id": rng.choice([q[0] for q in QUEUES]),
            "agent_id": rng.choice(agent_ids),
            "priority": "Medium",
            "status": "RESOLVED",
            "created_at": created,
            "first_response_at": first_response,
            "resolved_at": resolved,
        }
        bad_time_rows.append(row)
    raw_rows.extend(bad_time_rows)

    assert len(clean_rows) == 12480
    assert len(raw_rows) == 12620
    assert len(bad_dim_rows) == 37 and len(bad_time_rows) == 19

    quarantine_rows = []
    for i, r in enumerate(duplicate_sources, start=1):
        quarantine_rows.append(
            (i, r["ticket_id"], "duplicate_ticket_id", "high", fmt(AS_OF - timedelta(minutes=35)))
        )
    for i, r in enumerate(bad_dim_rows, start=85):
        quarantine_rows.append(
            (i, r["ticket_id"], "null_or_unknown_dimension", "high", fmt(AS_OF - timedelta(minutes=34)))
        )
    for i, r in enumerate(bad_time_rows, start=122):
        quarantine_rows.append(
            (i, r["ticket_id"], "impossible_timestamp", "medium", fmt(AS_OF - timedelta(minutes=33)))
        )
    assert len(quarantine_rows) == 140

    # Write CSV files consumed by sql/02_load.sql
    write_csv(
        DATA / "dim_queue.csv",
        ["queue_id", "queue_name", "sla_first_response_hrs"],
        QUEUES,
    )
    write_csv(DATA / "dim_agent.csv", ["agent_id", "agent_name", "team", "shift"], agents)
    write_csv(
        DATA / "fact_tickets.csv",
        [
            "ticket_id",
            "queue_id",
            "agent_id",
            "priority",
            "status",
            "created_at",
            "first_response_at",
            "resolved_at",
        ],
        [
            [
                r["ticket_id"],
                r["queue_id"],
                r["agent_id"],
                r["priority"],
                r["status"],
                fmt(r["created_at"]),
                fmt(r["first_response_at"]),
                fmt(r["resolved_at"]),
            ]
            for r in clean_rows
        ],
    )
    write_csv(
        DATA / "stg_tickets_raw.csv",
        [
            "ticket_id",
            "queue_id",
            "agent_id",
            "priority",
            "status",
            "created_at",
            "first_response_at",
            "resolved_at",
        ],
        [
            [
                r["ticket_id"],
                "" if r["queue_id"] is None else r["queue_id"],
                "" if r["agent_id"] is None else r["agent_id"],
                r["priority"],
                r["status"],
                fmt(r["created_at"]),
                fmt(r["first_response_at"]),
                fmt(r["resolved_at"]),
            ]
            for r in raw_rows
        ],
    )
    write_csv(
        DATA / "dq_quarantine.csv",
        ["issue_id", "ticket_id", "check_name", "severity", "quarantined_at"],
        quarantine_rows,
    )

    summary = {
        "as_of": fmt(AS_OF),
        "window_start": fmt(START),
        "window_days": 30,
        "raw_rows": len(raw_rows),
        "clean_rows": len(clean_rows),
        "quarantined_rows": len(quarantine_rows),
        "open_total": sum(1 for r in clean_rows if r["status"] in STATUSES),
        "unresponded_open": sum(
            1 for r in clean_rows if r["status"] in STATUSES and r["first_response_at"] is None
        ),
    }
    (DATA / "generation_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
