"""
Daily CCTV Camera Status Report Generator
Fetches live data from Google Sheets and produces an HTML report + plain-text summary.
"""

import csv
import io
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

SHEET_ID  = "1VrRCPWE_7mh3EV1DJxPqvUaNP6Z3xqknSfZZ_-NgS10"
GID       = "1263139588"   # "Functional & Non Functional Equ" tab
EXPORT_URL = (
    f"https://docs.google.com/spreadsheets/d/{SHEET_ID}"
    f"/export?format=csv&gid={GID}"
)

PKT = timezone(timedelta(hours=5))


def fetch_sheet() -> list[list[str]]:
    req = urllib.request.Request(EXPORT_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return list(csv.reader(io.TextIOWrapper(resp, encoding="utf-8")))


def parse_int(val: str) -> int:
    """Return int from a cell value; return 0 on failure."""
    val = str(val).strip().replace(",", "").replace("=", "")
    # handle formula remnants like "=342+30+26"
    if val and val[0].isdigit():
        try:
            return int(float(val.split("+")[0].split("-")[0]))
        except ValueError:
            pass
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0


CLUSTER_NAMES = {
    "1":  "Cluster 1 — Lahore (Newlands / TNS / BNU)",
    "2":  "Cluster 2 — Lahore (Ring Road / Defence / Walton)",
    "3":  "Cluster 3 — Lahore (LMA / Liberty)",
    "4":  "Cluster 4 — Lahore (BCP Gulberg / BUMP / Askari / Cantt)",
    "5":  "Cluster 5 — Lahore (Peco Road / AITC / BGTL)",
    "6":  "Cluster 6 — Lahore (Johar Town)",
    "7":  "Cluster 7 — Lahore (CSC / SA Gardens / BVTL / Wapda Town)",
    "8":  "Cluster 8 — Bahawalpur / Sahiwal / Okara (BBTC)",
    "9":  "Cluster 9 — Gujranwala / Sialkot",
    "10": "Cluster 10 — Faisalabad / Jhang",
    "11": "Cluster 11 — Faisalabad / Gojra / TT Singh",
    "12": "Cluster 12 — Sargodha / Hafizabad / Sheikhupura",
    "13": "Cluster 13 — Multan",
    "14": "Cluster 14 — Bahawalpur / RYK / Sadiqabad",
    "-":  "Other Campuses — BIC / Gymboree / LEO",
}


def build_data(rows: list[list[str]]) -> tuple[list[dict], int, int]:
    """
    Parse campus rows.  Expected column layout (0-indexed):
      0=Ser, 1=Cluster, 2=Campus, 3=CCTV Total, 4=F, 5=NF, 13=Date
    Returns (campus_records, grand_f, grand_nf).
    """
    campuses = []
    skip_keywords = {"total", "grand", "sub", "state of security", "ser", "functional"}

    for row in rows[4:]:           # skip header rows 0-3
        if len(row) < 6:
            continue
        ser_raw = row[0].strip()
        if not ser_raw:
            continue
        if any(k in ser_raw.lower() for k in skip_keywords):
            continue
        try:
            float(ser_raw)         # must be a number
        except ValueError:
            continue

        cluster = str(row[1]).strip() if row[1].strip() else "-"
        campus  = row[2].strip()
        f_val   = parse_int(row[4])
        nf_val  = parse_int(row[5])
        date_str = row[13].strip() if len(row) > 13 else ""

        if not campus:
            continue

        campuses.append({
            "cluster": cluster,
            "campus":  campus,
            "total":   f_val + nf_val,
            "f":       f_val,
            "nf":      nf_val,
            "date":    date_str,
        })

    grand_f  = sum(c["f"]  for c in campuses)
    grand_nf = sum(c["nf"] for c in campuses)
    return campuses, grand_f, grand_nf


# ── HTML generation ────────────────────────────────────────────────────────────

CSS = """
:root{--navy:#002D72;--navy-dark:#001A4A;--red:#C41230;--green:#1A7A3C;
--green-bg:#E8F5ED;--red-bg:#FBE9EC;--grey-bg:#F4F6FA;--grey-rule:#D0D7E3;
--text:#1C1C2E;--muted:#5A6275;--white:#FFFFFF;}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0;}
body{font-family:"Segoe UI",Arial,sans-serif;font-size:13px;line-height:1.55;
color:var(--text);background:var(--grey-bg);}
.page{max-width:980px;margin:28px auto;background:var(--white);border-radius:4px;
box-shadow:0 2px 14px rgba(0,0,0,.10);overflow:hidden;}
.banner{background:var(--navy);color:var(--white);padding:26px 36px 22px;
border-bottom:5px solid var(--red);}
.banner .org{font-size:11px;letter-spacing:.12em;text-transform:uppercase;
color:rgba(255,255,255,.65);margin-bottom:6px;}
.banner h1{font-size:21px;font-weight:700;}
.banner .sub{font-size:13px;color:rgba(255,255,255,.75);margin-top:4px;}
.summary{display:flex;gap:16px;padding:24px 36px;border-bottom:1px solid var(--grey-rule);flex-wrap:wrap;}
.card{flex:1;min-width:150px;border-radius:6px;padding:16px 20px;text-align:center;}
.card.total{background:#EEF2FA;border:1px solid var(--grey-rule);}
.card.func{background:var(--green-bg);border:1px solid #A8D5B8;}
.card.nonfunc{background:var(--red-bg);border:1px solid #F0B8C3;}
.card .label{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.08em;
color:var(--muted);margin-bottom:6px;}
.card .num{font-size:36px;font-weight:700;line-height:1;}
.card.total .num{color:var(--navy);}
.card.func .num{color:var(--green);}
.card.nonfunc .num{color:var(--red);}
.card .pct{font-size:12px;color:var(--muted);margin-top:4px;}
.content{padding:24px 36px 36px;}
h2.ch{font-size:14px;font-weight:700;color:var(--navy);border-left:4px solid var(--red);
padding-left:10px;margin:24px 0 10px;}
h2.ch:first-of-type{margin-top:0;}
table.ct{width:100%;border-collapse:collapse;margin-bottom:6px;font-size:12.5px;}
table.ct thead tr{background:var(--navy);color:var(--white);}
table.ct thead th{padding:8px 10px;text-align:left;font-weight:600;font-size:11px;
letter-spacing:.05em;text-transform:uppercase;}
table.ct thead th.n{text-align:right;}
table.ct tbody tr{border-bottom:1px solid var(--grey-rule);}
table.ct tbody tr:hover{background:var(--grey-bg);}
table.ct tbody td{padding:7px 10px;vertical-align:middle;}
table.ct tbody td.n{text-align:right;font-weight:600;}
.bf{display:inline-block;background:var(--green-bg);color:var(--green);font-weight:700;
padding:2px 8px;border-radius:10px;font-size:12px;}
.bnf{display:inline-block;background:var(--red-bg);color:var(--red);font-weight:700;
padding:2px 8px;border-radius:10px;font-size:12px;}
.b0{display:inline-block;background:#f0f0f0;color:#888;font-weight:600;
padding:2px 8px;border-radius:10px;font-size:12px;}
tr.sub td{background:#EEF2FA;font-weight:700;color:var(--navy);
border-top:2px solid var(--grey-rule);}
tr.grand td{background:var(--navy);color:var(--white);font-weight:700;
font-size:13px;padding:10px;}
tr.grand td.n{text-align:right;}
.footer{background:var(--navy-dark);color:rgba(255,255,255,.55);font-size:11px;
padding:14px 36px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;}
.footer strong{color:rgba(255,255,255,.85);}
"""


def badge(nf: int, val: int) -> str:
    if nf > 0:
        return f'<span class="bnf">{val}</span>'
    if val == 0:
        return f'<span class="b0">0</span>'
    return f'<span class="bf">{val}</span>'


def cluster_table(records: list[dict]) -> str:
    rows_html = ""
    for i, r in enumerate(records, 1):
        rows_html += (
            f"<tr><td>{i}</td><td>{r['campus']}</td>"
            f"<td class='n'>{r['total']}</td>"
            f"<td class='n'>{badge(0, r['f'])}</td>"
            f"<td class='n'>{badge(r['nf'], r['nf'])}</td>"
            f"<td>{r['date'] or '—'}</td></tr>"
        )
    sub_f  = sum(r["f"]  for r in records)
    sub_nf = sum(r["nf"] for r in records)
    sub_t  = sub_f + sub_nf
    rows_html += (
        f"<tr class='sub'><td colspan='2'>Sub-Total</td>"
        f"<td class='n'>{sub_t}</td><td class='n'>{sub_f}</td>"
        f"<td class='n'>{sub_nf}</td><td></td></tr>"
    )
    return (
        "<table class='ct'>"
        "<thead><tr><th>#</th><th>Campus</th>"
        "<th class='n'>Total</th><th class='n'>Functional</th>"
        "<th class='n'>Non-Functional</th><th>Last Updated</th></tr></thead>"
        f"<tbody>{rows_html}</tbody></table>"
    )


def build_html(campuses: list[dict], grand_f: int, grand_nf: int, report_date: str) -> str:
    grand_t = grand_f + grand_nf
    pct_f   = round(grand_f / grand_t * 100, 1) if grand_t else 0
    pct_nf  = round(grand_nf / grand_t * 100, 1) if grand_t else 0
    n_campuses = len(campuses)

    # Group by cluster, preserving insertion order
    clusters: dict[str, list[dict]] = {}
    for c in campuses:
        clusters.setdefault(c["cluster"], []).append(c)

    sections = ""
    for cl_key, records in clusters.items():
        heading = CLUSTER_NAMES.get(cl_key, f"Cluster {cl_key}")
        sections += f"<h2 class='ch'>{heading}</h2>{cluster_table(records)}"

    # Non-functional attention table
    nf_rows = [c for c in campuses if c["nf"] > 0]
    nf_table = ""
    if nf_rows:
        nf_inner = "".join(
            f"<tr><td>{r['campus']}</td><td class='n'>{r['total']}</td>"
            f"<td class='n'><span class='bf'>{r['f']}</span></td>"
            f"<td class='n'><span class='bnf'>{r['nf']}</span></td></tr>"
            for r in sorted(nf_rows, key=lambda x: -x["nf"])
        )
        nf_table = (
            "<h2 class='ch' style='margin-top:32px;border-left-color:#C41230'>"
            "Attention Required — Campuses with Non-Functional Cameras</h2>"
            "<table class='ct'><thead><tr>"
            "<th>Campus</th><th class='n'>Total</th>"
            "<th class='n'>Functional</th><th class='n'>Non-Functional</th>"
            f"</tr></thead><tbody>{nf_inner}</tbody></table>"
        )

    return f"""<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>CCTV Camera Status — {report_date}</title>
<style>{CSS}</style></head><body><div class="page">
<header class="banner">
<p class="org">Beaconhouse School System — Security Department</p>
<h1>CCTV Camera Status Report — All Campuses</h1>
<p class="sub">Report Date: {report_date} &nbsp;|&nbsp; Live data from Google Sheets</p>
</header>
<div class="summary">
<div class="card total"><div class="label">Total Cameras</div>
<div class="num">{grand_t:,}</div><div class="pct">Across {n_campuses} campuses</div></div>
<div class="card func"><div class="label">Functional</div>
<div class="num">{grand_f:,}</div><div class="pct">{pct_f}% operational</div></div>
<div class="card nonfunc"><div class="label">Non-Functional</div>
<div class="num">{grand_nf:,}</div><div class="pct">{pct_nf}% require attention</div></div>
</div>
<div class="content">{sections}{nf_table}
<table class="ct" style="margin-top:20px;"><tbody>
<tr class="grand">
<td colspan="2" style="font-size:15px">GRAND TOTAL — All {n_campuses} Campuses</td>
<td class="n" style="font-size:15px">{grand_t:,}</td>
<td class="n" style="font-size:15px;color:#7FFFA0">{grand_f:,}</td>
<td class="n" style="font-size:15px;color:#FFB3BE">{grand_nf:,}</td>
<td style="font-size:12px;color:rgba(255,255,255,.65)">As of {report_date}</td>
</tr></tbody></table>
</div>
<footer class="footer">
<span><strong>Adnan Riaz Janjua</strong> — Senior Manager Security, Regional Office Centre</span>
<span>Auto-generated at 10:00 PKT &nbsp;|&nbsp; {report_date}</span>
</footer></div></body></html>"""


def build_plain_text(campuses: list[dict], grand_f: int, grand_nf: int, report_date: str) -> str:
    grand_t = grand_f + grand_nf
    pct_f   = round(grand_f / grand_t * 100, 1) if grand_t else 0

    nf_lines = "\n".join(
        f"  • {c['campus']}: {c['nf']} non-functional"
        for c in sorted([c for c in campuses if c["nf"] > 0], key=lambda x: -x["nf"])
    ) or "  None — all cameras operational."

    return f"""BSS Security Department — Daily CCTV Status Report
Date: {report_date}
{'='*52}

SUMMARY
  Total Cameras    : {grand_t:,}
  Functional       : {grand_f:,}  ({pct_f}%)
  Non-Functional   : {grand_nf:,}
  Campuses tracked : {len(campuses)}

CAMERAS REQUIRING ATTENTION
{nf_lines}

Full HTML report is attached.

—
Adnan Riaz Janjua | Senior Manager Security | BSS Regional Office Centre
Auto-generated daily at 10:00 PKT
"""


def main():
    now = datetime.now(PKT)
    report_date = now.strftime("%d %B %Y")

    print("Fetching Google Sheet …", file=sys.stderr)
    rows = fetch_sheet()
    print(f"  Fetched {len(rows)} rows.", file=sys.stderr)

    campuses, grand_f, grand_nf = build_data(rows)
    print(f"  Parsed {len(campuses)} campuses. F={grand_f}, NF={grand_nf}", file=sys.stderr)

    html = build_html(campuses, grand_f, grand_nf, report_date)
    plain = build_plain_text(campuses, grand_f, grand_nf, report_date)

    # Write outputs for the workflow to pick up
    with open("cctv-camera-status-report.html", "w", encoding="utf-8") as fh:
        fh.write(html)

    with open("/tmp/cctv_plain.txt", "w", encoding="utf-8") as fh:
        fh.write(plain)

    print(f"grand_f={grand_f}", flush=True)
    print(f"grand_nf={grand_nf}", flush=True)
    print(f"grand_t={grand_f + grand_nf}", flush=True)
    print(f"report_date={report_date}", flush=True)


if __name__ == "__main__":
    main()
