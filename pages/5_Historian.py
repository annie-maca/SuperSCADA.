import sys, os
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import time
import pandas as pd
import streamlit as st
from utils.xai_panels import page_description, xai_historian
from utils.session import step, get_history, is_paused
from utils.charts import inject_css, section_header, make_timeseries, CLR

st.set_page_config(page_title="Historian · SuperSCADA", page_icon="◈", layout="wide")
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

history = list(get_history())

st.markdown("## Process Historian")
st.caption(f"Rolling buffer: {len(history)}/180 readings · 2-second cadence · North River WRRF")

page_description(
    "The Process Historian records all SCADA tags in a rolling time-series buffer, providing "
    "operators and engineers with the data foundation for trend analysis, post-event review, "
    "and regulatory reporting. The hybrid AI model depends on this historian to identify patterns "
    "across parameters — correlating VFA trends with pH shifts, inhibitor spike frequency, and "
    "loading rate changes. Historical data is also used to build and refine the predictive models "
    "that anticipate process upsets before they occur. All data is available for CSV download "
    "to support external reporting and engineering analysis.",
    report_ref="Section 1.2 — Parameter Tracking: Hybrid AI model organises data for predictive and reactive decisions"
)
st.divider()

if not history:
    st.info("Waiting for data — will auto-update in 2 s...")
    time.sleep(2)
    st.rerun()

# ── Solids & Gas ───────────────────────────────────────────────────────────────
section_header("▶", "Solids & Biogas Production")
st.plotly_chart(
    make_timeseries(history,
        traces=[
            {"key": "biogas_rate",  "label": "Biogas m³/d",    "color": CLR["biogas"], "yaxis": "y"},
            {"key": "vs_loading",   "label": "VS Load kg/d",   "color": CLR["fm"],     "yaxis": "y2"},
            {"key": "vs_destroyed", "label": "VS Dest. kg/d",  "color": CLR["biomass"],"yaxis": "y2"},
            {"key": "ch4_volume",   "label": "CH4 m³/d",       "color": CLR["ch4"],    "yaxis": "y"},
        ],
        ref_lines=[{"y": 8400, "color": "rgba(56,189,248,0.19)", "label": "Design 8400"}],
        y1_range=[3000, 13000], y1_title="m³/d",
        y2_range=[0, 30000],    y2_title="kg/d",
        height=230,
    ),
    use_container_width=True, config={"displayModeBar": False},
)

# ── pH / VFA / Alk ─────────────────────────────────────────────────────────────
section_header("▶", "Microbial Health — pH · VFA · Alkalinity · Temperature")
st.plotly_chart(
    make_timeseries(history,
        traces=[
            {"key": "pH",          "label": "pH",       "color": CLR["pH"],  "yaxis": "y"},
            {"key": "temperature", "label": "Temp °C",  "color": CLR["temp"],"yaxis": "y"},
            {"key": "alkalinity",  "label": "Alk mg/L", "color": CLR["alk"], "yaxis": "y2"},
            {"key": "vfa",         "label": "VFA mg/L", "color": CLR["vfa"], "yaxis": "y2"},
        ],
        ref_lines=[
            {"y": 6.8, "color": "rgba(251,191,36,0.31)", "label": "pH 6.8"},
            {"y": 7.2, "color": "rgba(251,191,36,0.31)", "label": "pH 7.2"},
            {"y": 500, "yaxis": "y2", "color": "rgba(248,113,113,0.31)", "label": "VFA alarm"},
        ],
        y1_range=[6.0, 8.2],  y1_title="pH / Temp",
        y2_range=[0, 5000],   y2_title="Alk / VFA mg/L",
        height=210,
    ),
    use_container_width=True, config={"displayModeBar": False},
)

# ── Retention + Control ────────────────────────────────────────────────────────
rc, cc = st.columns(2)
with rc:
    section_header("▶", "SRT · HRT")
    st.plotly_chart(
        make_timeseries(history,
            traces=[
                {"key": "srt", "label": "SRT d", "color": CLR["srt"]},
                {"key": "hrt", "label": "HRT d", "color": CLR["hrt"]},
            ],
            ref_lines=[{"y": 15, "color": "rgba(56,189,248,0.25)", "label": "Min 15d"},
                       {"y": 35, "color": "rgba(56,189,248,0.25)", "label": "Max 35d"}],
            y1_range=[0, 50], height=190,
        ),
        use_container_width=True, config={"displayModeBar": False},
    )
with cc:
    section_header("▶", "Feed Rate · Stress · Inhibitor")
    st.plotly_chart(
        make_timeseries(history,
            traces=[
                {"key": "feed_rate",       "label": "Feed Rate",    "color": CLR["ch4"]},
                {"key": "microbial_stress","label": "Stress",       "color": CLR["inhib"],  "yaxis": "y2"},
                {"key": "inhibitor_index", "label": "Inhib. Index", "color": CLR["warn"],   "yaxis": "y2"},
            ],
            y1_range=[0, 2.2], y1_title="Feed Rate",
            y2_range=[0, 1],   y2_title="Index (0–1)",
            height=190,
        ),
        use_container_width=True, config={"displayModeBar": False},
    )

# ── Data table ─────────────────────────────────────────────────────────────────
st.divider()
section_header("◈", "Tag Historian Table — Last 30 Readings")

TABLE_COLS = {
    "_ts":               "Time",
    "biogas_rate":       "Biogas m³/d",
    "methane_pct":       "CH4 %",
    "pH":                "pH",
    "alkalinity":        "Alk mg/L",
    "vfa":               "VFA mg/L",
    "fm_ratio":          "F/M",
    "nh3":               "NH3 mg/L",
    "sulfide":           "H2S mg/L",
    "inhibitor_index":   "Inhib.",
    "microbial_stress":  "Stress",
    "srt":               "SRT d",
    "hrt":               "HRT d",
    "cn_ratio":          "C:N",
    "feed_rate":         "Feed Rate",
    "bicarbonate_dose":  "NaHCO3 kg/d",
}

df = pd.DataFrame(history[-30:])
df = df.rename(columns=TABLE_COLS)
display_cols = [v for v in TABLE_COLS.values() if v in df.columns]
df = df[display_cols].iloc[::-1]

for col in df.select_dtypes("float").columns:
    df[col] = df[col].round(3)

st.dataframe(df, use_container_width=True, height=380, hide_index=True)

# XAI panel
st.divider()
if history:
    import dataclasses
    from utils.process_model import DigestorState
    last = history[-1]
    fields = {f.name for f in dataclasses.fields(DigestorState)}
    d_hist = {k: v for k, v in last.items() if k in fields}
    xai_historian(d_hist, history_len=len(history))
    st.divider()

# Download full historian
csv = pd.DataFrame(history).drop(columns=["_ts"], errors="ignore").to_csv(index=False)
st.download_button(
    "Download Full Historian CSV",
    data=csv,
    file_name="north_river_historian.csv",
    mime="text/csv",
)

if not is_paused():
    time.sleep(2)
    st.rerun()
