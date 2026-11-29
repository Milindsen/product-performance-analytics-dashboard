"""Build the public full-window reference tables using the upstream definitions."""
from dataclasses import asdict
from html import escape
from pathlib import Path
import sys
import pandas as pd

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from src import metrics as m
from src.data_loader import CSVDataSource
from src.recommendations import generate_recommendations

source = CSVDataSource()
users, orders, events, products = (source.load(t) for t in ("users","orders","events","products"))
reports = {
    "Commerce overview": pd.DataFrame(asdict(m.kpi_summary(users, orders)).items(), columns=["Metric","Value"]),
    "Conversion funnel": m.funnel_counts(events),
    "Traffic sources": m.traffic_source_performance(users, orders, events),
    "Retention by week": m.retention_curve(users, events),
    "Product sales": m.product_sales(orders, products),
    "Customer segments": m.segment_summary(m.rfm_table(users,orders)),
    "Recommendations": pd.DataFrame([r.to_dict() for r in generate_recommendations(users,orders,events,products)])
}
sections=[]
for title, frame in reports.items():
    frame.columns=[c.replace("_"," ").title() for c in frame.columns]
    sections.append("<details><summary>"+escape(title)+"</summary><div class='scroll'>"+frame.to_html(index=False,border=0,float_format=lambda n:f"{n:,.2f}")+"</div></details>")
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Report archive · Fieldnote</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f4f6fa;color:#172033;font:16px/1.5 system-ui,sans-serif}header{background:#172033;color:white;padding:18px 6vw}header a{color:white;text-decoration:none;font-weight:650}main{max-width:1100px;margin:36px auto;padding:0 22px}h1{font-size:clamp(36px,6vw,54px);letter-spacing:-.055em;margin:0}p{color:#536078;margin:6px 0 24px}details{background:white;border:1px solid #dbe1eb;border-radius:8px;margin:10px 0}summary{font-weight:650;cursor:pointer;padding:16px 20px}details[open] summary{color:#304fd4}.scroll{overflow:auto;padding:0 20px 20px}table{border-collapse:collapse;text-align:left;font-size:14px}td,th{padding:8px 12px;border-bottom:1px solid #dbe1eb}th{color:#536078;text-align:left}details:last-child td{min-width:100px}</style>
<header><a href="/">← Fieldnote workspace</a></header><main><h1>Report archive</h1><p>Full-period simulated commerce data · Original business definitions. Workspace filters apply to the eight interactive reports.</p>"""+''.join(sections)+"</main></html>"
(root/"public"/"reference.html").write_text(page,encoding="utf-8")
