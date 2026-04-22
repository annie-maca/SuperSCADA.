"""
SuperSCADA — North River WRRF | Main Dashboard (Overview)
Run locally:  streamlit run app.py
Deploy:       Push repo to GitHub, connect to share.streamlit.io
"""

import sys
import os

# ── Streamlit Cloud path fix ──────────────────────────────────────────────────
# Ensures 'utils' is importable regardless of how Streamlit sets cwd
_root = os.path.dirname(os.path.abspath(__file__))
if _root not in sys.path:
    sys.path.insert(0, _root)
# ─────────────────────────────────────────────────────────────────────────────

import time
import streamlit as st

from utils.session import (
    step, get_history, get_alarms, get_prediction,
    is_paused, toggle_pause, is_auto, toggle_auto, get_engine,
)
from utils.xai_panels import page_description, xai_overview
from utils.charts import (
    inject_css, kpi_metric, section_header,
    make_timeseries, make_radar, render_alarms, status_badge, CLR,
    render_sidebar_brand, render_page_brand,
)

st.set_page_config(
    page_title="Operator Dashboard — SuperSCADA",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()

# ── Sidebar nav rename: "app" → "Operator Dashboard" ─────────────────────────
# Streamlit derives sidebar page name from filename ("app" for app.py).
# We inject CSS that intercepts the nav link text and replaces it.
st.markdown(
    """<style>
    /* Rename "app" nav entry to "Operator Dashboard" */
    [data-testid="stSidebarNavLink"] span:first-child {
        font-size: 14px !important;
        color: #cbd5e1 !important;
    }
    /* Target the first nav link (app.py = Operator Dashboard) */
    [data-testid="stSidebarNav"] li:first-child a span::before {
        content: "Operator Dashboard";
        display: block;
    }
    [data-testid="stSidebarNav"] li:first-child a span {
        font-size: 0 !important;
    }
    [data-testid="stSidebarNav"] li:first-child a span::before {
        font-size: 14px !important;
        color: #cbd5e1 !important;
        font-family: "Courier New", monospace;
    }
    /* Style all nav links */
    [data-testid="stSidebarNavLink"] {
        font-size: 14px !important;
        padding: 8px 14px !important;
    }
    </style>""",
    unsafe_allow_html=True,
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    render_sidebar_brand()
    st.divider()

    col_p, col_a = st.columns(2)
    with col_p:
        # primary = active/on state (visually filled), secondary = inactive
        paused_now = is_paused()
        if st.button(
            "RESUME" if paused_now else "PAUSE",
            use_container_width=True,
            type="primary" if paused_now else "secondary",
        ):
            toggle_pause()
    with col_a:
        auto_now = is_auto()
        if st.button(
            "AUTO ON" if auto_now else "AUTO OFF",
            use_container_width=True,
            type="primary" if auto_now else "secondary",
        ):
            toggle_auto()

    st.divider()
    st.markdown("**OPERATOR CONTROLS**")

    engine = get_engine()
    auto   = is_auto()

    feed_pct = st.slider("Feed Rate (%)", 30, 180, 100, 5, disabled=auto,
                         help="Disabled in AI AUTO mode")
    if not auto:
        engine.set_feed_rate(feed_pct / 100)

    wasting_pct = st.slider("Wasting Rate (%)", 40, 200, 100, 5, disabled=auto,
                             help="Controls SRT. Disabled in AI AUTO mode")
    if not auto:
        engine.set_wasting_rate(wasting_pct / 100)

    st.divider()
    st.markdown("**SCENARIO PRESETS**")
    presets = [
        ("Normal Ops",   100, 100),
        ("Peak Wet Wx",  145, 100),
        ("Low Feed",      70, 100),
        ("Overload",     160, 130),
        ("Washout Risk", 180,  80),
    ]
    p_cols = st.columns(2)
    for i, (name, fr, wr) in enumerate(presets):
        with p_cols[i % 2]:
            if st.button(name, use_container_width=True, disabled=auto):
                engine.set_feed_rate(fr / 100)
                engine.set_wasting_rate(wr / 100)
                st.rerun()

    st.divider()
    hist_len = len(get_history())
    st.caption(f"History: {hist_len}/180 pts · Refresh 2 s")

# ── Advance simulation ─────────────────────────────────────────────────────────
if not is_paused():
    state = step()
else:
    import dataclasses
    from utils.process_model import DigestorState
    hist = list(get_history())
    if hist:
        fields = {f.name for f in dataclasses.fields(DigestorState)}
        d0 = {k: v for k, v in hist[-1].items() if k in fields}
        state = DigestorState(**d0)
    else:
        state = step()

d       = state.to_dict()
history = list(get_history())
alarms  = get_alarms()

# ── Header ─────────────────────────────────────────────────────────────────────
stress    = d.get("microbial_stress", 0)
stability = "STABLE" if stress < 0.25 else "CAUTION" if stress < 0.5 else "UNSTABLE"
crit_n    = sum(1 for a in alarms if a.get("level") == "CRITICAL")
auto_txt  = "AI AUTO" if d.get("auto_mode") else "MANUAL"

hc, bc = st.columns([3, 1])
with hc:
    render_page_brand()
    st.markdown(
        f'<div style="font-size:14px;color:#8ca3bf;font-family:monospace;margin-top:2px">'
        f'pH {d["pH"]:.2f} &nbsp;·&nbsp; VFA {d["vfa"]:.0f} mg/L &nbsp;·&nbsp; '
        f'F/M {d["fm_ratio"]:.3f} &nbsp;·&nbsp; Stress {d["microbial_stress"]*100:.0f}% '
        f'&nbsp;·&nbsp; SRT {d["srt"]:.1f}d &nbsp;·&nbsp; HRT {d["hrt"]:.1f}d '
        f'&nbsp;&nbsp;|&nbsp;&nbsp; {auto_txt}'
        f'</div>',
        unsafe_allow_html=True,
    )
with bc:
    status_badge("System", stability)
    if crit_n:
        st.markdown(
            f"<div style='color:#f87171;font-family:monospace;font-size:14px;"
            f"font-weight:700'>⚠ {crit_n} CRITICAL</div>",
            unsafe_allow_html=True,
        )
    dose = d.get("bicarbonate_dose", 0)
    if dose > 0:
        st.markdown(
            f"<div style='color:#34d399;font-family:monospace;font-size:14px'>"
            f"⚗ NaHCO₃ {dose:.0f} kg/d</div>",
            unsafe_allow_html=True,
        )

st.divider()

page_description(
    "This dashboard provides real-time monitoring and AI-assisted control of the anaerobic digestion "
    "system at North River WRRF. The hybrid AI model tracks parameters essential to biogas production "
    "and energy recovery — including microbial stability, alkalinity, pH, temperature, nutrient balance, "
    "inhibitor levels, and retention times. The system runs predictive and reactive decisions based on "
    "continuous real-time monitoring across all eight digesters (4 primary + 4 secondary), the Wiggins "
    "Gas Holder, and the five-engine cogeneration system. Use the sidebar to navigate to detailed "
    "sub-panels for each process area.",
    report_ref="Section 1.2 — Parameter Tracking: Hybrid AI model for predictive and reactive decisions"
)

# ── KPI strip ──────────────────────────────────────────────────────────────────
section_header("◈", "Key Performance Indicators")
cols = st.columns(8)

kpi_data = [
    ("Microbial Stress",  f"{stress*100:.1f}",          "%",         CLR["crit"] if stress > 0.5 else CLR["warn"] if stress > 0.25 else CLR["ok"]),
    ("VFA Direct",        f"{d['vfa']:.0f}",             "mg/L",      CLR["crit"] if d["vfa"] > 800 else CLR["warn"] if d["vfa"] > 500 else CLR["ok"]),
    ("F/M Ratio",         f"{d['fm_ratio']:.3f}",        "gCOD/gVSS", CLR["crit"] if d["fm_ratio"] > 0.8 else CLR["warn"] if d["fm_ratio"] > 0.5 else CLR["ok"]),
    ("pH",                f"{d['pH']:.2f}",              "",          CLR["crit"] if d["pH"] < 6.5 or d["pH"] > 7.8 else CLR["warn"] if d["pH"] < 6.8 or d["pH"] > 7.2 else CLR["ok"]),
    ("Temperature",       f"{d['temperature']:.1f}",    "°C",        CLR["crit"] if d["temperature"] < 34 or d["temperature"] > 39 else CLR["warn"] if d["temperature"] < 35 or d["temperature"] > 37 else CLR["ok"]),
    ("Inhibitor Index",   f"{d['inhibitor_index']*100:.1f}", "%",     CLR["crit"] if d["inhibitor_index"] > 0.45 else CLR["warn"] if d["inhibitor_index"] > 0.25 else CLR["ok"]),
    ("SRT",               f"{d['srt']:.1f}",             "d",         CLR["warn"] if d["srt"] < 20 or d["srt"] > 60 else CLR["ok"]),
    ("Biogas",            f"{d['biogas_rate']:.0f}",     "m³/d",      CLR["biogas"]),
]
for col, (label, value, unit, color) in zip(cols, kpi_data):
    with col:
        kpi_metric(label, value, unit, color=color)

st.divider()

# ── Main charts ────────────────────────────────────────────────────────────────
c1, c2, c3 = st.columns([5, 5, 3])

with c1:
    section_header("▶", "Biogas + VFA Trend")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "biogas_rate", "label": "Biogas m³/d", "color": CLR["biogas"]},
                    {"key": "vfa",         "label": "VFA mg/L",    "color": CLR["vfa"], "yaxis": "y2"},
                ],
                ref_lines=[
                    {"y": 8400, "color": "rgba(56,189,248,0.25)", "label": "Nominal"},
                    {"y": 800,  "yaxis": "y2", "color": "rgba(248,113,113,0.31)", "label": "VFA alarm"},
                ],
                y1_range=[3000, 13000], y1_title="m³/d",
                y2_range=[0, 2500],     y2_title="VFA mg/L",
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

with c2:
    section_header("▶", "pH · Alkalinity · Dosing")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "pH",         "label": "pH",       "color": CLR["pH"]},
                    {"key": "alkalinity", "label": "Alk mg/L", "color": CLR["alk"], "yaxis": "y2"},
                ],
                ref_lines=[
                    {"y": 6.8, "color": "rgba(251,191,36,0.38)", "label": "pH lo 6.8"},
                    {"y": 7.2, "color": "rgba(251,191,36,0.38)", "label": "pH hi 7.2"},
                ],
                y1_range=[6.0, 8.2], y1_title="pH",
                y2_range=[1500, 5000], y2_title="Alk mg/L",
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

with c3:
    section_header("◈", "Microbial Health Radar")
    st.plotly_chart(make_radar(d), use_container_width=True,
                    config={"displayModeBar": False})

# ── Row 2 ──────────────────────────────────────────────────────────────────────
r2a, r2b = st.columns(2)

with r2a:
    section_header("▶", "Microbial Stress + Inhibitor Index")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "microbial_stress", "label": "Stress",         "color": CLR["inhib"], "fill": "tozeroy"},
                    {"key": "inhibitor_index",  "label": "Inhibitor Index", "color": CLR["warn"]},
                ],
                ref_lines=[{"y": 0.5, "color": "rgba(248,113,113,0.38)", "label": "Stress alarm"}],
                y1_range=[0, 1], height=190,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

with r2b:
    section_header("▶", "SRT / HRT — Retention Envelope")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "srt", "label": "SRT days", "color": CLR["srt"]},
                    {"key": "hrt", "label": "HRT days", "color": CLR["hrt"]},
                ],
                ref_lines=[
                    {"y": 15, "color": "rgba(56,189,248,0.25)", "label": "Min 15d"},
                    {"y": 35, "color": "rgba(196,181,253,0.25)", "label": "SRT max 35d"},
                    {"y": 20, "color": "rgba(129,140,248,0.25)", "label": "HRT max 20d"},
                ],
                y1_range=[0, 50], height=190,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

# ── C:N:P quick row ────────────────────────────────────────────────────────────
st.divider()
n1, n2, n3, ai_col = st.columns([1, 1, 1, 3])
with n1:
    c = CLR["ok"] if 15 <= d["cn_ratio"] <= 25 else CLR["crit"]
    kpi_metric("C:N Ratio", f"{d['cn_ratio']:.1f}", "C/N", delta="Target 15–25", color=c)
with n2:
    c = CLR["ok"] if 3 <= d["np_ratio"] <= 7 else CLR["crit"]
    kpi_metric("N:P Ratio", f"{d['np_ratio']:.1f}", "N/P", delta="Target 3–7", color=c)
with n3:
    kpi_metric("C:N:P Status", d["cnp_status"], "",
               color=CLR["ok"] if d["cnp_status"] == "OPTIMAL" else CLR["warn"])
with ai_col:
    section_header("◉", "AI Last Action")
    st.markdown(
        f"<div style='font-family:monospace;font-size:14px;color:#94a3b8;"
        f"background:#06142e;border-radius:8px;padding:10px;line-height:1.6'>"
        f"{d.get('ai_last_action', '—')}</div>",
        unsafe_allow_html=True,
    )

st.divider()
xai_overview(d)

# ── Alarms ─────────────────────────────────────────────────────────────────────
if alarms:
    st.divider()
    section_header("⚠", "Active Alarms")
    render_alarms(alarms, max_show=5)

# ── Auto-refresh ───────────────────────────────────────────────────────────────
if not is_paused():
    time.sleep(2)
    st.rerun()
