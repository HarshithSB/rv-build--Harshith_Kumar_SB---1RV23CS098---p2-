"""Minimal local web server for the Rider COD Reconciliation Report."""

from __future__ import annotations

import html
import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from reconcile import reconcile


def _fmt_inr(value: int, signed: bool = False) -> str:
    if signed:
        if value > 0:
            return f"+{value:,}"
        if value < 0:
            return f"-{abs(value):,}"
    return f"{value:,}"


def render_html(report: dict) -> str:
    summary = report["summary"]
    riders = report["riders"]

    summary_rows = []
    detail_sections = []

    for r in riders:
        diff = r["difference"]
        diff_cls = "pos" if diff > 0 else ("neg" if diff < 0 else "zero")
        badge = (
            f'<span class="badge ok">All matched</span>'
            if r["mismatch_count"] == 0
            else f'<span class="badge warn">{r["mismatch_count"]} flagged</span>'
        )
        summary_rows.append(
            f"""
            <tr>
              <td><strong><a href="#rider-{html.escape(r['rider_id'])}">{html.escape(r['rider_id'])}</a></strong></td>
              <td class="num">{_fmt_inr(r['total_expected'])}</td>
              <td class="num">{_fmt_inr(r['total_collected'])}</td>
              <td class="num {diff_cls}">{_fmt_inr(diff, signed=True)}</td>
              <td>{badge}</td>
            </tr>
            """
        )

        if r["mismatches"]:
            m_rows = []
            for m in r["mismatches"]:
                mdiff = m["difference"]
                mdiff_cls = "pos" if mdiff > 0 else ("neg" if mdiff < 0 else "zero")
                m_rows.append(
                    f"""
                    <tr>
                      <td><code>{html.escape(m['shipment_id'])}</code></td>
                      <td class="num">{_fmt_inr(m['expected'])}</td>
                      <td class="num">{_fmt_inr(m['collected'])}</td>
                      <td class="num {mdiff_cls}">{_fmt_inr(mdiff, signed=True)}</td>
                      <td>{html.escape(m['reason'])}</td>
                    </tr>
                    """
                )
            m_table = f"""
            <table>
              <thead>
                <tr>
                  <th>Shipment ID</th>
                  <th class="num">Expected</th>
                  <th class="num">Collected</th>
                  <th class="num">Difference</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {''.join(m_rows)}
              </tbody>
            </table>
            """
        else:
            m_table = '<p class="clean">No mismatched or flagged shipments for this rider.</p>'

        detail_sections.append(
            f"""
            <section class="card" id="rider-{html.escape(r['rider_id'])}">
              <div class="card-head">
                <h3>Rider {html.escape(r['rider_id'])}</h3>
                <span class="meta">
                  Expected: <strong>{_fmt_inr(r['total_expected'])}</strong> &middot;
                  Collected: <strong>{_fmt_inr(r['total_collected'])}</strong> &middot;
                  Diff: <strong class="{diff_cls}">{_fmt_inr(diff, signed=True)}</strong>
                </span>
              </div>
              {m_table}
            </section>
            """
        )

    tot_diff = summary["total_difference"]
    tot_diff_cls = "pos" if tot_diff > 0 else ("neg" if tot_diff < 0 else "zero")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Rider COD Cash Reconciliation</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --card: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #64748b;
      --pos: #0369a1;
      --neg: #b91c1c;
      --ok: #15803d;
      --ok-bg: #dcfce7;
      --warn: #b45309;
      --warn-bg: #fef3c7;
    }}
    body {{
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 24px;
      line-height: 1.5;
    }}
    .container {{ max-width: 980px; margin: 0 auto; }}
    h1 {{ margin: 0 0 4px; font-size: 1.6rem; }}
    .subtitle {{ color: var(--muted); margin: 0 0 20px; font-size: 0.95rem; }}
    .kpis {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 12px;
      margin-bottom: 20px;
    }}
    .kpi {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px 14px;
    }}
    .kpi .label {{ font-size: 0.8rem; color: var(--muted); }}
    .kpi .val {{ font-size: 1.25rem; font-weight: 700; margin-top: 2px; }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px;
      margin-bottom: 16px;
    }}
    .card-head {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 10px;
    }}
    .card-head h3 {{ margin: 0; font-size: 1.05rem; }}
    .meta {{ font-size: 0.9rem; color: var(--muted); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
    th, td {{ padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
    th {{ background: #f1f5f9; font-weight: 600; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .pos {{ color: var(--pos); font-weight: 600; }}
    .neg {{ color: var(--neg); font-weight: 600; }}
    .zero {{ color: var(--ok); font-weight: 600; }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 600;
    }}
    .badge.ok {{ background: var(--ok-bg); color: var(--ok); }}
    .badge.warn {{ background: var(--warn-bg); color: var(--warn); }}
    .clean {{ color: var(--muted); margin: 4px 0 0; font-size: 0.9rem; }}
    a {{ color: inherit; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    code {{ background: #f1f5f9; padding: 1px 5px; border-radius: 4px; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Rider COD Cash Reconciliation</h1>
    <p class="subtitle">Comparing <code>p2_expected_cod.csv</code> vs <code>p2_collections.csv</code> (difference = collected &minus; expected)</p>

    <div class="kpis">
      <div class="kpi"><div class="label">Riders</div><div class="val">{summary['total_riders']}</div></div>
      <div class="kpi"><div class="label">Total Expected</div><div class="val">{_fmt_inr(summary['total_expected'])}</div></div>
      <div class="kpi"><div class="label">Total Collected</div><div class="val">{_fmt_inr(summary['total_collected'])}</div></div>
      <div class="kpi"><div class="label">Net Difference</div><div class="val {tot_diff_cls}">{_fmt_inr(tot_diff, signed=True)}</div></div>
      <div class="kpi"><div class="label">Flagged Shipments</div><div class="val">{summary['total_mismatches']}</div></div>
    </div>

    <section class="card">
      <h2 style="margin: 0 0 12px; font-size: 1.15rem;">Per-Rider Summary</h2>
      <table>
        <thead>
          <tr>
            <th>Rider</th>
            <th class="num">Total Expected</th>
            <th class="num">Total Collected</th>
            <th class="num">Difference</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {''.join(summary_rows)}
        </tbody>
      </table>
    </section>

    <h2 style="margin: 22px 0 12px; font-size: 1.15rem;">Mismatched &amp; Flagged Shipments by Rider</h2>
    {''.join(detail_sections)}
  </div>
</body>
</html>
"""


class ReconciliationHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        report = reconcile()
        if self.path == "/api/report":
            body = json.dumps(report, indent=2).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path in ("/", "/index.html"):
            body = render_html(report).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), ReconciliationHandler)
    print(f"Reconciliation report running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
