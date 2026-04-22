import sys, os
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import time
import streamlit as st
from utils.session import step, get_history, is_paused, get_engine
from utils.charts import inject_css, section_header, kpi_metric, gauge_bar, make_timeseries, CLR
from utils.xai_panels import page_description, xai_inhibitors

st.set_page_config(page_title="Inhibitors · SuperSCADA", page_icon="◈", layout="wide")
inject_css()

if not is_paused():
    state = step()
else:
    import dataclasses
    from utils.process_model import DigestorState
    hist = list(get_history())
    if hist:
        fields = {f.name for f in dataclasses.fields(DigestorState)}
        state = DigestorState(**{k: v for k, v in hist[-1].items() if k in fields})
    else:
        state = step()

d       = state.to_dict()
history = list(get_history())
engine  = get_engine()

st.markdown("## Inhibitor Monitoring")
st.caption("NH₃ · H₂S · Heavy Metals · Toxic Organics — Pattern Detection & Autonomous Mitigation")

page_description(
    "Inhibitors of anaerobic digestion — ammonia, sulfides, heavy metals, and toxic organics — "
    "can significantly impair or halt methanogenesis if left unchecked. "
    "The AI model continuously assesses inhibitor patterns to recognise when and how frequently "
    "inhibiting events occur, whether from combined sewer overflow (CSO) events, seasonal fluctuations, "
    "or industrial discharges. When thresholds are approached, the system autonomously adjusts "
    "conditions — activating dilution and reducing feed rates — to maintain optimal microbial conditions "
    "and improve operational resilience without requiring manual intervention.",
    report_ref="Section 1.2.4 — Inhibitor Detection"
)
st.divider()

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    c = CLR["crit"] if d["nh3"] > 200 else CLR["warn"] if d["nh3"] > 150 else CLR["ok"]
    kpi_metric("Free NH₃", f"{d['nh3']:.0f}", "mg/L", delta="Alarm >200 mg/L", color=c)
with c2:
    c = CLR["crit"] if d["sulfide"] > 35 else CLR["warn"] if d["sulfide"] > 20 else CLR["ok"]
    kpi_metric("Sulfide", f"{d['sulfide']:.1f}", "mg/L", delta="Alarm >35 mg/L", color=c)
with c3:
    c = CLR["crit"] if d["heavy_metals_idx"] > 0.40 else CLR["warn"] if d["heavy_metals_idx"] > 0.25 else CLR["ok"]
    kpi_metric("Heavy Metals", f"{d['heavy_metals_idx']*100:.1f}", "%", delta="Norm. 0–100%", color=c)
with c4:
    c = CLR["crit"] if d["toxic_organics_idx"] > 0.40 else CLR["warn"] if d["toxic_organics_idx"] > 0.20 else CLR["ok"]
    kpi_metric("Toxic Organics", f"{d['toxic_organics_idx']*100:.1f}", "%", delta="Norm. 0–100%", color=c)
with c5:
    c = CLR["crit"] if d["inhibitor_index"] > 0.45 else CLR["warn"] if d["inhibitor_index"] > 0.25 else CLR["ok"]
    kpi_metric("Composite Index", f"{d['inhibitor_index']*100:.1f}", "%", delta="Alarm >45%", color=c)

if d.get("dilution_active"):
    st.warning("💧 DILUTION ACTIVE — AI has engaged inhibitor suppression. Feed reduced.")

st.divider()
left, right = st.columns([2, 3])

with left:
    section_header("◈", "Inhibitor Level Gauges")
    gauge_bar("Free NH₃  (alarm >200 mg/L)",       d["nh3"],                   0, 200, "mg/L", decimals=1)
    gauge_bar("Total Sulfide  (alarm >35 mg/L)",   d["sulfide"],               0,  35, "mg/L", decimals=1)
    gauge_bar("Heavy Metals Index  (alarm >30%)",  d["heavy_metals_idx"]*100,  0,  30, "%",    decimals=1)
    gauge_bar("Toxic Organics Index  (alarm >25%)",d["toxic_organics_idx"]*100,0,  25, "%",    decimals=1)
    gauge_bar("Composite Inhibitor Index",          d["inhibitor_index"],       0, 0.45,"—",   decimals=3)

    st.divider()
    section_header("◈", "Session Event Counter")
    counts = engine.event_counts
    ev_cols = st.columns(4)
    ev_data = [
        ("NH₃",   counts.get("ammonia", 0)),
        ("H₂S",   counts.get("sulfide", 0)),
        ("Metals",counts.get("heavy_metal", 0)),
        ("Toxic", counts.get("toxic_organic", 0)),
    ]
    for col, (lbl, n) in zip(ev_cols, ev_data):
        with col:
            c = CLR["crit"] if n > 3 else CLR["warn"] if n > 0 else CLR["ok"]
            kpi_metric(lbl, str(n), "events", color=c)

    st.divider()
    section_header("◈", "Recent Inhibitor Events")
    events = engine.inhibitor_events[-8:]
    if events:
        for ev in reversed(events):
            c = CLR["crit"] if ev.severity == "HIGH" else CLR["warn"]
            ts_str = time.strftime("%H:%M:%S", time.localtime(ev.timestamp))
            st.markdown(
                f"<div style='font-family:monospace;font-size:14px;color:{c};"
                f"margin-bottom:3px'>[{ev.severity}] {ev.kind.replace('_',' ').title()} "
                f"— {ev.value:.3f} — {ts_str}</div>",
                unsafe_allow_html=True,
            )
    else:
        st.caption("No inhibitor spike events in this session.")

with right:
    section_header("▶", "NH₃ & Sulfide History")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "nh3",     "label": "Free NH₃ mg/L", "color": CLR["nh3"],    "yaxis": "y"},
                    {"key": "sulfide", "label": "Sulfide mg/L",  "color": CLR["sulfide"],"yaxis": "y2"},
                ],
                ref_lines=[
                    {"y": 200, "color": "rgba(252,165,165,0.38)", "label": "NH₃ alarm"},
                    {"y": 35,  "yaxis": "y2", "color": "rgba(253,230,138,0.38)", "label": "H₂S alarm"},
                ],
                y1_range=[0, 500], y1_title="NH₃ mg/L",
                y2_range=[0, 100], y2_title="Sulfide mg/L",
                height=240,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

    section_header("▶", "Composite Inhibitor Index + Feed Rate Response")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "inhibitor_index", "label": "Inhibitor Index", "color": CLR["crit"],  "fill": "tozeroy"},
                    {"key": "feed_rate",       "label": "Feed Rate",       "color": CLR["ch4"],   "yaxis": "y2", "dash": "dash"},
                ],
                ref_lines=[
                    {"y": 0.45, "color": "rgba(248,113,113,0.38)", "label": "Alarm 0.45"},
                    {"y": 1.0,  "yaxis": "y2", "color": "rgba(56,189,248,0.13)", "label": "Feed nominal"},
                ],
                y1_range=[0, 1], y1_title="Inhibitor Index",
                y2_range=[0, 2], y2_title="Feed Rate",
                height=190,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

    section_header("◈", "Mitigation Actions")
    mitigations = []
    if d["nh3"] > 200:
        mitigations.append(("NH₃", "CRITICAL",
            f"Free NH₃ {d['nh3']:.0f} mg/L above threshold. "
            "Lower pH reduces free fraction via Henderson-Hasselbalch. "
            "Consider dilution or reduced N-loading."))
    if d["sulfide"] > 35:
        mitigations.append(("H₂S", "WARNING",
            f"Sulfide {d['sulfide']:.1f} mg/L elevated. "
            "Iron salt dosing (FeCl₂) precipitates S²⁻; pH control reduces H₂S volatility."))
    if d["heavy_metals_idx"] > 0.30:
        mitigations.append(("Metals", "WARNING",
            "Heavy metal index elevated. "
            "Check industrial pre-treatment compliance. EDTA chelation recommended."))
    if d.get("dilution_active"):
        mitigations.append(("Dilution", "INFO",
            "Dilution active — increasing water input to reduce inhibitor concentrations."))
    if not mitigations:
        mitigations.append(("System", "OK",
            "✓ All inhibitor levels within acceptable range."))
    for cat, sev, msg in mitigations:
        c = CLR["crit"] if sev == "CRITICAL" else CLR["warn"] if sev == "WARNING" else CLR["ok"]
        st.markdown(
            f"<div style='background:{c}10;border:1px solid {c}30;border-radius:8px;"
            f"padding:9px 12px;margin-bottom:6px;font-size:14px;font-family:monospace;"
            f"color:{c};line-height:1.6'><b>[{cat}]</b> {msg}</div>",
            unsafe_allow_html=True,
        )

st.divider()
xai_inhibitors(d)

if not is_paused():
    time.sleep(2)
    st.rerun()
