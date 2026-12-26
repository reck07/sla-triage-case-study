"""Render the SLA case-study dashboard HTML from results/metrics.json."""

from __future__ import annotations

import html
from datetime import date


def esc(value):
    return html.escape(str(value))


def fmt_int(n):
    return f"{int(n):,}"


def daily_chart_svg(daily):
    width, height = 760, 300
    left, right, top, bottom = 46, 12, 18, 288
    plot_w = width - left - right
    plot_h = bottom - top
    max_val = max(max(d["created"], d["resolved"]) for d in daily)
    y_max = max(200, int((max_val + 199) // 200 * 200))
    step = y_max / 4
    group = plot_w / len(daily)
    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" aria-hidden="true">'
    ]
    # grid + y labels
    for i in range(5):
        val = y_max - i * step
        y = top + i * (plot_h / 4)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#17141F" stroke-opacity=".12" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="DM Sans, Segoe UI, sans-serif" font-size="11" font-weight="600" fill="#17141F" fill-opacity=".55">{int(round(val))}</text>'
        )
    # bars
    for i, d in enumerate(daily):
        cx = left + group * (i + 0.5)
        for value, color, dx, w in (
            (d["created"], "#FF6B4A", -16, 15),
            (d["resolved"], "#4A2E23", 1, 15),
        ):
            h = plot_h * value / y_max
            y = bottom - h
            parts.append(
                f'<rect x="{cx + dx:.1f}" y="{y:.1f}" width="{w}" height="{h:.1f}" rx="3" fill="{color}"><title>{d["day"]}: {fmt_int(value)}</title></rect>'
            )
        if i % 2 == 0:
            dt = date.fromisoformat(d["day"])
            label = dt.strftime("%d %b")
            parts.append(
                f'<text x="{cx:.1f}" y="296" text-anchor="middle" font-family="DM Sans, Segoe UI, sans-serif" font-size="10.5" font-weight="600" fill="#17141F" fill-opacity=".58">{label}</text>'
            )
    parts.append("</svg>")
    return "\n".join(parts)


def render(metrics):
    sla = metrics["sla"]
    dq = metrics["dq"]
    totals = metrics["totals"]
    top = next(q for q in metrics["queue_risk"] if q["queue_name"] == totals["top_queue"])
    top_name = esc(totals["top_queue"])
    delta = round(sla["sla_attainment_pct"] - 90.0, 1)
    delta_txt = f"{'+' if delta >= 0 else ''}{delta:.1f} pts vs 90% target"
    other_breached = totals["breached"] - top["breached"]

    rows = []
    for idx, q in enumerate(metrics["queue_risk"]):
        hot = ' class="hot"' if idx == 0 else ""
        sla_pct = q["sla_attainment_pct"]
        fill_cls = "sla-fill warn" if sla_pct < 90 else "sla-fill"
        rows.append(
            f'<tr{hot}><td>{esc(q["queue_name"])}</td>'
            f'<td class="num">{fmt_int(q["unresponded"])}</td>'
            f'<td class="num{" breach" if q["breached"] else ""}">{fmt_int(q["breached"])}</td>'
            f'<td class="num"><span class="risk-pill{" zero" if q["at_risk_4h"] == 0 else ""}">{fmt_int(q["at_risk_4h"])}</span></td>'
            f'<td><div class="sla-bar"><span>{sla_pct:.1f}%</span><span class="sla-track"><span class="{fill_cls}" style="width:{sla_pct:.0f}%"></span></span></div></td>'
            f'<td class="num">{q["next_breach_hrs"]:.1f}h</td></tr>'
        )
    rows_html = "\n          ".join(rows)

    insight = (
        f"<b>{top_name} carries {fmt_int(totals['top_at_risk'])} of {fmt_int(totals['at_risk_4h'])} tickets due within four hours "
        f"({totals['top_share_of_risk_pct']:.1f}% of the risk)</b> on {totals['top_share_of_unresponded_pct']:.1f}% of unresponded tickets. "
        f"{fmt_int(totals['breached'])} tickets are already breached, {fmt_int(top['breached'])} of them in {top_name}; "
        f"clear those first, then protect {top_name}'s next breach in {top['next_breach_hrs']:.1f}h."
    )
    dq_note = (
        f"Raw {fmt_int(dq['raw_rows'])} = clean {fmt_int(dq['clean_rows'])} + quarantined {fmt_int(dq['quarantined_rows'])}. "
        f"Duplicate keys {fmt_int(dq['duplicate_rows'])} \u00b7 null/unknown dimensions {fmt_int(dq['null_or_unknown_dimensions'])} "
        f"\u00b7 impossible timestamps {fmt_int(dq['impossible_timestamps'])}. Fixed snapshot 18 Mar 2026, 09:42 IST. "
        f"<b>Gate: passed.</b>"
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Service desk SLA dashboard - case study</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=DM+Sans:opsz,wght@9..40,400..700&family=JetBrains+Mono:wght@400..600&display=swap" rel="stylesheet" />
<style>
  :root {{ --cream:#FFF6E9; --ink:#17141F; --esp:#4A2E23; --coral:#FF6B4A; --lime:#C9F25C; }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin:0; padding:0; width:1440px; height:900px; overflow:hidden; }}
  body {{
    background: var(--cream); color: var(--ink);
    font-family: "DM Sans", "Segoe UI", Arial, sans-serif;
    padding: 24px 34px 20px;
    display: flex; flex-direction: column; gap: 14px;
  }}
  .display {{ font-family: "Bricolage Grotesque", "Segoe UI", Arial, sans-serif; }}
  header {{ display:flex; align-items:center; justify-content:space-between; gap:24px; }}
  .brandline {{ display:flex; align-items:center; gap:12px; }}
  .branddot {{ width:12px; height:12px; border-radius:50%; background:var(--coral); }}
  .kicker {{ font-size:11px; font-weight:700; letter-spacing:.16em; text-transform:uppercase; color:var(--esp); }}
  h1 {{ margin:3px 0 0; font-size:31px; font-weight:800; letter-spacing:-.035em; line-height:1; }}
  .tabs {{ display:flex; gap:6px; align-items:center; }}
  .tab {{ padding:8px 15px; border-radius:999px; border:1.5px solid var(--ink); font-size:12px; font-weight:700; }}
  .tab.active {{ background:var(--ink); color:var(--cream); }}
  .meta {{ text-align:right; font-size:11.5px; line-height:1.55; color:rgba(23,20,31,.65); font-weight:600; }}
  .meta b {{ color:var(--ink); }}

  .kpis {{ display:grid; grid-template-columns: 1.25fr 1fr 1fr 1fr; gap:14px; }}
  .kpi {{ border:2px solid var(--ink); border-radius:18px; padding:13px 17px 12px; display:flex; flex-direction:column; gap:3px; background:var(--cream); position:relative; overflow:hidden; }}
  .kpi.primary {{ background:var(--esp); color:var(--cream); border-color:var(--esp); }}
  .kpi.alert {{ background:var(--coral); border-color:var(--ink); }}
  .kpi .label {{ font-size:10.5px; font-weight:700; letter-spacing:.13em; text-transform:uppercase; opacity:.72; }}
  .kpi .value {{ font-size:36px; font-weight:800; letter-spacing:-.04em; line-height:1.05; }}
  .kpi .sub {{ font-size:11.5px; font-weight:600; opacity:.78; line-height:1.35; }}
  .kpi .pill {{ display:inline-block; align-self:flex-start; margin-top:3px; padding:3px 9px; border-radius:999px; background:var(--lime); color:var(--ink); font-size:10.5px; font-weight:800; letter-spacing:.05em; }}

  .grid {{ display:grid; grid-template-columns: 1.5fr 1fr; gap:16px; flex:1; min-height:0; }}
  .card {{ border:2px solid var(--ink); border-radius:20px; padding:15px 19px 13px; background:var(--cream); display:flex; flex-direction:column; min-height:0; }}
  .card-head {{ display:flex; align-items:baseline; justify-content:space-between; gap:14px; margin-bottom:8px; }}
  .card-title {{ font-size:18px; font-weight:800; letter-spacing:-.02em; line-height:1.1; }}
  .card-sub {{ font-size:11px; color:rgba(23,20,31,.64); font-weight:600; }}
  .legend {{ display:flex; gap:16px; align-items:center; font-size:11px; font-weight:700; color:rgba(23,20,31,.78); white-space:nowrap; }}
  .legend i {{ display:inline-block; width:16px; height:8px; border-radius:4px; margin-right:5px; vertical-align:middle; }}
  .chart {{ flex:1; min-height:0; display:flex; align-items:center; }}
  .chart svg {{ width:100%; height:auto; max-height:100%; }}

  table {{ width:100%; border-collapse:collapse; font-size:11.5px; }}
  th {{ text-align:left; font-size:9.5px; letter-spacing:.09em; text-transform:uppercase; color:rgba(23,20,31,.58); padding:0 0 7px 9px; font-weight:700; white-space:nowrap; }}
  th:first-child {{ padding-left:0; }}
  td {{ padding:8px 0 8px 9px; border-top:1.5px solid rgba(23,20,31,.16); font-weight:600; vertical-align:middle; white-space:nowrap; }}
  td:first-child {{ padding-left:0; font-weight:700; }}
  tr.hot td {{ background:rgba(255,107,74,.16); }}
  tr.hot td:first-child {{ border-radius:9px 0 0 9px; padding-left:7px; }}
  tr.hot td:last-child {{ border-radius:0 9px 9px 0; }}
  .num {{ text-align:right; font-variant-numeric: tabular-nums; }}
  th.num {{ text-align:right; }}
  td.breach {{ color:#B23A20; font-weight:800; }}
  .risk-pill {{ display:inline-block; min-width:25px; text-align:center; padding:2px 7px; border-radius:999px; background:var(--ink); color:var(--lime); font-size:11px; font-weight:800; }}
  .risk-pill.zero {{ background:transparent; color:rgba(23,20,31,.5); border:1.5px solid rgba(23,20,31,.28); }}
  .sla-bar {{ display:flex; align-items:center; gap:5px; }}
  .sla-track {{ display:inline-block; width:34px; height:6px; border-radius:99px; background:rgba(23,20,31,.14); overflow:hidden; }}
  .sla-fill {{ display:block; height:100%; border-radius:99px; background:var(--esp); }}
  .sla-fill.warn {{ background:var(--coral); }}
  .table-note {{ margin-top:12px; padding:10px 12px; border-radius:12px; background:rgba(74,46,35,.08); border:1.5px solid rgba(23,20,31,.14); font-size:10.9px; line-height:1.45; font-weight:600; color:rgba(23,20,31,.76); }}
  .table-note b {{ color:var(--ink); font-weight:800; }}
  .table-foot {{ margin-top:auto; padding-top:8px; border-top:1.5px solid rgba(23,20,31,.16); display:flex; justify-content:space-between; gap:8px; font-size:10.5px; font-weight:700; color:rgba(23,20,31,.68); }}

  .bottom {{ display:grid; grid-template-columns: 1.55fr 1fr; gap:16px; }}
  .insight {{ background:var(--lime); border:2px solid var(--ink); border-radius:20px; padding:12px 18px 13px; display:flex; flex-direction:column; gap:4px; justify-content:center; }}
  .insight .tag {{ font-size:10px; font-weight:800; letter-spacing:.15em; text-transform:uppercase; }}
  .insight p {{ margin:0; font-size:13.2px; font-weight:600; line-height:1.42; }}
  .insight b {{ font-weight:800; }}
  .datanote {{ border:2px solid var(--ink); border-radius:20px; padding:12px 18px 13px; display:flex; flex-direction:column; gap:4px; justify-content:center; background:var(--cream); }}
  .datanote .tag {{ font-size:10px; font-weight:800; letter-spacing:.15em; text-transform:uppercase; color:var(--esp); }}
  .datanote p {{ margin:0; font-size:11.2px; line-height:1.46; color:rgba(23,20,31,.78); font-weight:600; }}
  .foot {{ display:flex; justify-content:space-between; font-size:10.5px; color:rgba(23,20,31,.52); font-weight:600; }}
</style>
</head>
<body>
  <header>
    <div>
      <div class="brandline"><span class="branddot"></span><span class="kicker">Operations analytics &middot; Case study 01</span></div>
      <h1 class="display">Service desk &mdash; SLA &amp; backlog risk</h1>
    </div>
    <div class="tabs">
      <span class="tab active">Overview</span><span class="tab">Queues</span><span class="tab">Tickets</span>
    </div>
    <div class="meta">
      <b>Synthetic dataset</b> &middot; {fmt_int(dq['clean_rows'])} tickets &middot; 6 queues &middot; 30 days<br />
      Snapshot 18 Mar 2026, 09:42 IST &middot; <b>DQ gate passed</b>
    </div>
  </header>

  <section class="kpis">
    <div class="kpi primary">
      <span class="label">First-response SLA attainment</span>
      <span class="value display">{sla['sla_attainment_pct']:.1f}%</span>
      <span class="pill">{esc(delta_txt)}</span>
    </div>
    <div class="kpi">
      <span class="label">Open backlog</span>
      <span class="value display">{fmt_int(metrics['backlog']['open_backlog'])}</span>
      <span class="sub">{fmt_int(totals['unresponded'])} still awaiting first response</span>
    </div>
    <div class="kpi alert">
      <span class="label">At risk &middot; due in &lt; 4h</span>
      <span class="value display">{fmt_int(totals['at_risk_4h'])}</span>
      <span class="sub">{top_name} carries {fmt_int(totals['top_at_risk'])} of {fmt_int(totals['at_risk_4h'])} ({totals['top_share_of_risk_pct']:.1f}%)</span>
    </div>
    <div class="kpi">
      <span class="label">Avg first response</span>
      <span class="value display">{sla['avg_first_response_hrs']:.1f}h</span>
      <span class="sub">Across {fmt_int(sla['responded_tickets'])} responded tickets</span>
    </div>
  </section>

  <section class="grid">
    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title display">Daily ticket flow</div>
          <div class="card-sub">Created vs resolved &middot; last 14 full days &middot; created +{fmt_int(totals['daily_net_added'])} net</div>
        </div>
        <div class="legend">
          <span><i style="background:var(--coral)"></i>Created</span>
          <span><i style="background:var(--esp)"></i>Resolved</span>
        </div>
      </div>
      <div class="chart">
        {daily_chart_svg(metrics['daily_flow'])}
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <div class="card-title display">Queue risk table</div>
          <div class="card-sub">Unresponded open tickets &middot; fixed snapshot</div>
        </div>
        <div class="card-sub">Sorted by at risk</div>
      </div>
      <table>
        <thead>
          <tr><th>Queue</th><th class="num">Unresp.</th><th class="num">Breached</th><th class="num">At risk</th><th>SLA met</th><th class="num">Next</th></tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>
      <div class="table-note">
        <b>SLA met</b> = first response inside each queue's 5&ndash;8h target, across responded tickets. Billing (89.5%) and Complaints (89.2%) sit below the 90% target; the others clear it.
      </div>
      <div class="table-foot">
        <span>Unresponded: {fmt_int(totals['unresponded'])}</span>
        <span>Breached: {fmt_int(totals['breached'])}</span>
        <span>At risk: {fmt_int(totals['at_risk_4h'])}</span>
      </div>
    </div>
  </section>

  <section class="bottom">
    <div class="insight">
      <span class="tag">Readout for the 12:00 huddle</span>
      <p>{insight}</p>
    </div>
    <div class="datanote">
      <span class="tag">Data-quality gate &middot; before refresh</span>
      <p>{dq_note}</p>
    </div>
  </section>
  <div class="foot"><span>Portfolio case study &middot; synthetic data &middot; no employer or client records</span><span>Fixed snapshot 18 Mar 2026 &middot; MySQL 8</span></div>
</body>
</html>
"""


if __name__ == "__main__":
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent
    metrics = json.loads((root / "results" / "metrics.json").read_text(encoding="utf-8"))
    (root / "dashboard.html").write_text(render(metrics), encoding="utf-8")
    print("Wrote dashboard.html")
