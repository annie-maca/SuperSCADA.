import sys, os
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import time
import streamlit as st
from utils.session import step, get_history, is_paused
from utils.charts import inject_css, section_header, kpi_metric, gauge_bar, make_timeseries, CLR
from utils.xai_panels import page_description, xai_microbial

st.set_page_config(page_title="Microbial Health · SuperSCADA", page_icon="◈", layout="wide")
inject_css()

# ── Get state ──────────────────────────────────────────────────────────────────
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

st.markdown("## Microbial Health Monitor")
st.caption("VFA · F/M · COD · Biomass · pH Stability — North River WRRF Primary Digesters")

page_description(
    "Microbial stability and conversion efficiency directly contribute to biogas production. "
    "This panel detects signs of microbial stress by measuring Volatile Fatty Acids (VFAs) — "
    "metabolic intermediates that accumulate when methanogens cannot keep pace with acidogenesis. "
    "The Food-to-Microorganism (F/M) ratio tracks whether substrate loading matches the active "
    "biomass population. COD-to-biogas conversion efficiency is assessed at steady-state to maximise "
    "energy recovery. The AI model continuously monitors these indicators and recommends feed adjustments, "
    "temperature corrections, and alkalinity dosing to maintain a stable, high-efficiency microbial community.",
    report_ref="Section 1.2.1 — Microbial Stability and Conversion Efficiency"
)
st.divider()

# ── KPI row ────────────────────────────────────────────────────────────────────
cols = st.columns(7)
items = [
    ("Microbial Stress",  f"{d['microbial_stress']*100:.1f}", "%",          d["microbial_stress"] > 0.5,             CLR["inhib"]),
    ("VFA (direct)",      f"{d['vfa']:.0f}",                  "mg/L",       d["vfa"] > 800,                          CLR["vfa"]),
    ("F/M Ratio",         f"{d['fm_ratio']:.3f}",             "gCOD/gVSS",  d["fm_ratio"] > 0.8,                    CLR["fm"]),
    ("pH",                f"{d['pH']:.2f}",                   "",           d["pH"] < 6.8 or d["pH"] > 7.2,         CLR["pH"]),
    ("Temperature",       f"{d['temperature']:.1f}",          "°C",         d["temperature"] < 35 or d["temperature"] > 37, CLR["temp"]),
    ("Active Biomass",    f"{d['biomass']:.0f}",              "mgVSS/L",    False,                                   CLR["biomass"]),
    ("Digester COD",      f"{d['cod']:.0f}",                  "mg/L",       d["cod"] > 28000,                        CLR["cod"]),
]
for col, (lbl, val, unit, warn, color) in zip(cols, items):
    with col:
        kpi_metric(lbl, val, unit, color=CLR["crit"] if warn else color)

st.divider()

left, right = st.columns([2, 3])

with left:
    section_header("◈", "Process Health Gauges")
    gauge_bar("pH  (target 6.8–7.2)",         d["pH"],             6.8,   7.2,   "",             decimals=2)
    gauge_bar("Temperature  (target 35–37°C)", d["temperature"],   35.0,  37.0,  "°C",           decimals=1)
    gauge_bar("VFA  (target < 500 mg/L)",      d["vfa"],            50,   500,   "mg/L",         decimals=0)
    gauge_bar("F/M  (target 0.05–0.50)",       d["fm_ratio"],      0.05,  0.50,  "gCOD/gVSS·d", decimals=3)
    gauge_bar("VFA/Alk  (alarm > 0.30)",       d["vfa_alk_ratio"], 0.0,   0.30,  "—",            decimals=3)
    gauge_bar("Digester COD",                   d["cod"],          8000, 22000,  "mg/L",         decimals=0)
    gauge_bar("Active Biomass",                 d["biomass"],     15000, 50000,  "mgVSS/L",      decimals=0)

with right:
    section_header("▶", "VFA · F/M · VFA/Alk Trend")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "vfa",          "label": "VFA mg/L",  "color": CLR["vfa"], "fill": "tozeroy"},
                    {"key": "fm_ratio",     "label": "F/M",       "color": CLR["fm"],  "yaxis": "y2"},
                    {"key": "vfa_alk_ratio","label": "VFA/Alk",   "color": CLR["warn"],"yaxis": "y2", "dash": "dot"},
                ],
                ref_lines=[
                    {"y": 500,  "color": "rgba(248,113,113,0.38)", "label": "VFA alarm"},
                    {"y": 0.30, "yaxis": "y2", "color": "rgba(251,191,36,0.38)", "label": "VFA/Alk alarm"},
                    {"y": 0.50, "yaxis": "y2", "color": "rgba(248,113,113,0.38)", "label": "F/M alarm"},
                ],
                y1_range=[0, 2500], y1_title="VFA mg/L",
                y2_range=[0, 1.2],  y2_title="F/M / VFA-Alk",
                height=250,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

    section_header("▶", "pH Stability — Target 6.8–7.2")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "pH",        "label": "pH",       "color": CLR["pH"],  "fill": "tozeroy"},
                    {"key": "alkalinity","label": "Alk mg/L", "color": CLR["alk"], "yaxis": "y2"},
                ],
                ref_lines=[
                    {"y": 6.8, "color": "rgba(251,191,36,0.38)", "label": "6.8"},
                    {"y": 7.2, "color": "rgba(251,191,36,0.38)", "label": "7.2"},
                ],
                y1_range=[6.0, 8.2], y1_title="pH",
                y2_range=[1500, 5000], y2_title="Alk mg/L",
                height=190,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

st.divider()
b_col, c_col = st.columns(2)
with b_col:
    section_header("▶", "Active Biomass Population")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[{"key": "biomass", "label": "Biomass mgVSS/L", "color": CLR["biomass"], "fill": "tozeroy"}],
                y1_range=[5000, 60000], y1_title="mgVSS/L", height=180,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )
with c_col:
    section_header("▶", "COD + Biogas Response")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "cod",        "label": "COD mg/L",   "color": CLR["cod"],    "yaxis": "y"},
                    {"key": "biogas_rate","label": "Biogas m³/d","color": CLR["biogas"], "yaxis": "y2"},
                ],
                y1_range=[5000, 35000], y1_title="COD mg/L",
                y2_range=[3000, 13000], y2_title="Biogas m³/d",
                height=180,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

st.divider()
xai_microbial(d)

if not is_paused():
    time.sleep(2)
    st.rerun()
