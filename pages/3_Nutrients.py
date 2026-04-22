import sys, os
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import time
import streamlit as st
from utils.session import step, get_history, is_paused
from utils.xai_panels import page_description, xai_nutrients
from utils.charts import (
    inject_css, section_header, kpi_metric,
    gauge_bar, make_timeseries, status_badge, CLR,
)

st.set_page_config(
    page_title="Nutrients · SuperSCADA",
    page_icon="◈",
    layout="wide",
)
inject_css()

# ── Get current state ─────────────────────────────────────────────────────────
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

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("## Nutrient Management — C:N:P")
st.caption(
    "Thickened sludge feed concentrations · "
    "COD:TKN:TP target ~20:5:1 · "
    "North River WRRF primary digester"
)
st.divider()

# ── KPI strip ─────────────────────────────────────────────────────────────────
c1, c2, c3, c4, c5, c6 = st.columns(6)

with c1:
    kpi_metric(
        "Sludge COD (C)", f"{d['sludge_cod']:.0f}", "mg/L",
        delta="Thickened feed ~4–6% TS", color=CLR["cod"],
    )
with c2:
    kpi_metric(
        "Sludge TKN (N)", f"{d['sludge_tkn']:.0f}", "mg/L",
        delta="Total Kjeldahl Nitrogen", color=CLR["cn"],
    )
with c3:
    kpi_metric(
        "Sludge TP (P)", f"{d['sludge_tp']:.0f}", "mg/L",
        delta="Total Phosphorus", color=CLR["hrt"],
    )
with c4:
    c = (CLR["ok"]   if 15 <= d["cn_ratio"] <= 25 else
         CLR["warn"] if 10 <= d["cn_ratio"] <= 30 else CLR["crit"])
    kpi_metric(
        "C:N (COD:TKN)", f"{d['cn_ratio']:.1f}", "C/N",
        delta="Target 15–25 (municipal AD)", color=c,
    )
with c5:
    c = CLR["ok"] if 50 <= d["cp_ratio"] <= 150 else CLR["warn"]
    kpi_metric(
        "C:P (COD:TP)", f"{d['cp_ratio']:.1f}", "C/P",
        delta="Target 50–150", color=c,
    )
with c6:
    c = (CLR["ok"]   if 3 <= d["np_ratio"] <= 7 else
         CLR["warn"] if 2 <= d["np_ratio"] <= 9 else CLR["crit"])
    kpi_metric(
        "N:P (TKN:TP)", f"{d['np_ratio']:.1f}", "N/P",
        delta="Target 3–7", color=c,
    )

st.divider()
status_badge("C:N:P Status", d["cnp_status"])

st.markdown(
    f"<div style='font-family:monospace;font-size:14px;color:#a8b8cc;margin-bottom:10px'>"
    f"Current ratio (COD:TKN:TP basis): "
    f"<b style='color:#94a3b8'>{d['cn_ratio']:.0f} : {d['np_ratio']:.1f} : 1</b>"
    f"&nbsp;&nbsp;—&nbsp;&nbsp;"
    f"Municipal AD target: "
    f"<b style='color:#38bdf8'>~20 : ~5 : 1</b>"
    f"&nbsp;&nbsp;|&nbsp;&nbsp;"
    f"Sludge feed (thickened, post gravity thickener): ~4–6% TS"
    f"</div>",
    unsafe_allow_html=True,
)

# ── Two-column layout ─────────────────────────────────────────────────────────
left, right = st.columns([2, 3])

with left:
    section_header("◈", "Ratio Gauges — Sludge Feed")

    # Ranges calibrated for thickened municipal sludge (COD:TKN basis)
    gauge_bar("C:N  (COD:TKN)  target 15–25",  d["cn_ratio"],   15, 25,  "C/N", decimals=1)
    gauge_bar("C:P  (COD:TP)   target 50–150",  d["cp_ratio"],   50, 150, "C/P", decimals=1)
    gauge_bar("N:P  (TKN:TP)   target 3–7",     d["np_ratio"],    3,  7,  "N/P", decimals=1)

    st.markdown(
        "<div style='height:8px'></div>",
        unsafe_allow_html=True,
    )
    section_header("◈", "Sludge Feed Concentrations")
    # Thickened sludge: COD 45,000–110,000 mg/L; TKN 2,000–7,000; TP 400–1,800
    gauge_bar("Sludge COD  (mg/L)", d["sludge_cod"], 45_000, 110_000, "mg/L", decimals=0)
    gauge_bar("Sludge TKN  (mg/L)", d["sludge_tkn"],  2_000,   7_000, "mg/L", decimals=0)
    gauge_bar("Sludge TP   (mg/L)", d["sludge_tp"],     400,   1_800, "mg/L", decimals=0)

    st.divider()
    section_header("◈", "AI Nutrient Recommendations")

    cn  = d["cn_ratio"]
    np_ = d["np_ratio"]
    recs = []

    if cn > 25:
        recs.append((
            "C:N High", "INFO",
            f"C:N = {cn:.1f} — excess carbon relative to nitrogen. "
            "Consider adding nitrogen-rich co-substrate (e.g. food waste, "
            "struvite recycle) or blend with higher-TKN WAS fraction.",
        ))
    elif cn < 12:
        recs.append((
            "C:N Low", "INFO",
            f"C:N = {cn:.1f} — excess nitrogen. May suppress methanogenesis "
            "via free ammonia inhibition. Blend with higher-COD primary sludge "
            "or add carbon-rich co-digestion substrate.",
        ))
    if np_ > 7:
        recs.append((
            "N:P High", "INFO",
            f"N:P = {np_:.1f} — nitrogen surplus relative to phosphorus. "
            "Phosphorus limitation unlikely at this ratio but monitor for "
            "struvite precipitation risk downstream.",
        ))
    elif np_ < 3:
        recs.append((
            "N:P Low", "INFO",
            f"N:P = {np_:.1f} — phosphorus excess. "
            "Assess struvite (MgNH₄PO₄) precipitation risk in pipes and "
            "heat exchangers; consider controlled struvite harvest.",
        ))

    if d["cnp_status"] == "OPTIMAL":
        recs.append((
            "Optimal", "OK",
            "✓ C:N:P ratios within optimal range for anaerobic digestion "
            f"of municipal sludge. Microbial growth conditions well-supported.",
        ))

    for cat, sev, msg in recs:
        c = CLR["ok"] if sev == "OK" else CLR["cn"]
        st.markdown(
            f"<div style='background:{c}10;border:1px solid {c}25;"
            f"border-radius:8px;padding:9px 12px;margin-bottom:6px;"
            f"font-size:14px;font-family:monospace;color:{c};line-height:1.6'>"
            f"<b>[{cat}]</b> {msg}</div>",
            unsafe_allow_html=True,
        )

with right:
    section_header("▶", "Sludge Feed Nutrient Trends")
    if history:
        st.plotly_chart(
            make_timeseries(
                history,
                traces=[
                    {"key": "sludge_cod", "label": "Sludge COD mg/L",
                     "color": CLR["cod"], "yaxis": "y"},
                    {"key": "sludge_tkn", "label": "Sludge TKN mg/L",
                     "color": CLR["cn"],  "yaxis": "y2"},
                    {"key": "sludge_tp",  "label": "Sludge TP mg/L",
                     "color": CLR["hrt"], "yaxis": "y2", "dash": "dot"},
                ],
                y1_range=[40_000, 115_000], y1_title="COD mg/L",
                y2_range=[0, 8_000],        y2_title="TKN / TP mg/L",
                height=240,
            ),
            use_container_width=True,
            config={"displayModeBar": False},
        )

    section_header("▶", "C:N and N:P Ratio Trends")
    if history:
        st.plotly_chart(
            make_timeseries(
                history,
                traces=[
                    {"key": "cn_ratio", "label": "C:N Ratio",
                     "color": CLR["cn"],  "yaxis": "y"},
                    {"key": "np_ratio", "label": "N:P Ratio",
                     "color": CLR["hrt"], "yaxis": "y2"},
                ],
                ref_lines=[
                    {"y": 15, "yaxis": "y",  "color": "rgba(56,189,248,0.25)", "label": "C:N min 15"},
                    {"y": 25, "yaxis": "y",  "color": "rgba(56,189,248,0.25)", "label": "C:N max 25"},
                    {"y":  3, "yaxis": "y2", "color": "rgba(129,140,248,0.25)", "label": "N:P min 3"},
                    {"y":  7, "yaxis": "y2", "color": "rgba(129,140,248,0.25)", "label": "N:P max 7"},
                ],
                y1_range=[0, 40], y1_title="C:N",
                y2_range=[0, 12], y2_title="N:P",
                height=220,
            ),
            use_container_width=True,
            config={"displayModeBar": False},
        )

    # Context note
    st.markdown(
        "<div style='background:#06142e;border-radius:8px;padding:10px 14px;"
        "font-family:monospace;font-size:14px;color:#8ca3bf;line-height:1.8'>"
        "<b style='color:#38bdf8'>Why sludge concentrations vs wastewater concentrations?</b><br>"
        "These C:N:P values represent the <b style='color:#94a3b8'>thickened sludge feed</b> "
        "(~4–6% TS), not raw wastewater (~0.03–0.05% TS). "
        "After gravity thickening, COD concentrates ~50,000–100,000 mg/L and "
        "TKN concentrates ~3,000–6,000 mg/L, giving a C:N ratio of 15–25 "
        "on a COD:TKN basis — the appropriate metric for anaerobic digestion nutrient balance. "
        "Target 100:5:1 (C:N:P) on a dry-weight basis corresponds to ~20:5:1 "
        "on a COD:TKN:TP basis for typical municipal sludge."
        "</div>",
        unsafe_allow_html=True,
    )

st.divider()
xai_nutrients(d)

if not is_paused():
    time.sleep(2)
    st.rerun()
