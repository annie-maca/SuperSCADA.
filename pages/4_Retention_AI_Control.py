import sys, os
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import time
import streamlit as st
from utils.xai_panels import page_description, xai_retention
from utils.session import (
    step, get_history, get_alarms, get_prediction,
    is_paused, is_auto, toggle_auto, get_engine,
)
from utils.charts import inject_css, section_header, kpi_metric, gauge_bar, make_timeseries, render_alarms, CLR

st.set_page_config(page_title="Retention & AI Control · SuperSCADA", page_icon="◈", layout="wide")
inject_css()

engine = get_engine()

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
alarms  = get_alarms()
pred    = get_prediction()
auto    = is_auto()

st.markdown("## Retention Time & AI Control")
st.caption("SRT · HRT · Dynamic Feed & Wasting · Autonomous Alkalinity Dosing · Predictive Intelligence")

page_description(
    "Solids Retention Time (SRT) and Hydraulic Retention Time (HRT) measure how long solids and liquid "
    "remain in the digester. Appropriate retention times ensure sufficient contact time for biodegradation — "
    "for mesophilic digestion, this is typically 15–40 days. The AI optimises methane yield and loading rate "
    "through dynamic adjustment of feed rates and sludge wasting to maintain SRT and HRT within target ranges. "
    "This prevents two critical failure modes: biomass washout (SRT too short — methanogens leave faster than "
    "they grow) and digester overloading (HRT too short — substrate overwhelms the available biomass). "
    "The autonomous control loop also manages alkalinity dosing with bicarbonate to prevent pH acidification "
    "events that would cause digester failure and costly downtime.",
    report_ref="Section 1.2.2 & 1.2.5 — Alkalinity/pH/Temperature Controls and SRT/HRT"
)
st.divider()

# ── Mode + KPIs ────────────────────────────────────────────────────────────────
mc, kc = st.columns([2, 4])
with mc:
    c_m = CLR["ok"] if auto else CLR["warn"]
    st.markdown(
        f"<div style='background:{c_m}12;border:1px solid {c_m}40;border-radius:10px;"
        f"padding:12px 16px'>"
        f"<div style='font-size:14px;color:{c_m};letter-spacing:.1em;margin-bottom:4px'>CONTROL MODE</div>"
        f"<div style='font-size:20px;font-weight:700;color:{c_m}'>"
        f"{'AI AUTONOMOUS' if auto else 'MANUAL OVERRIDE'}</div>"
        f"<div style='font-size:14px;color:#a8b8cc;margin-top:4px'>"
        f"{'AI managing feed, wasting, dosing, dilution' if auto else 'Operator direct control'}"
        f"</div></div>",
        unsafe_allow_html=True,
    )
    auto_on = is_auto()
    if st.button(
        "AUTO CONTROL: ON" if auto_on else "AUTO CONTROL: OFF",
        use_container_width=True,
        type="primary" if auto_on else "secondary",
    ):
        toggle_auto()
        st.rerun()

with kc:
    k1, k2, k3, k4 = st.columns(4)
    srt_c = CLR["crit"] if d["srt"] < 12 or d["srt"] > 38 else CLR["warn"] if d["srt"] < 15 or d["srt"] > 35 else CLR["ok"]
    hrt_c = CLR["warn"] if d["hrt"] < 25 or d["hrt"] > 55 else CLR["ok"]
    with k1: kpi_metric("SRT",          f"{d['srt']:.1f}",             "d",   delta="Target 15–35 d",  color=srt_c)
    with k2: kpi_metric("Primary HRT",  f"{d['hrt']:.1f}",             "d",   delta="Primary stage HRT", color=hrt_c)
    with k3: kpi_metric("Feed Rate",    f"{d['feed_rate']*100:.0f}",   "%",   delta="AI-managed" if auto else "Manual", color=CLR["ch4"])
    with k4: kpi_metric("Wasting Rate", f"{d['wasting_rate']*100:.0f}","%",   delta="Controls SRT",   color=CLR["srt"])

st.divider()

# ── Controls + Charts ──────────────────────────────────────────────────────────
ctrl, chart = st.columns([2, 3])

with ctrl:
    section_header("◈", "Operator Controls")
    st.markdown(
        "<div style='background:#030e00;border:1px solid rgba(74,222,128,0.15);border-radius:8px;"
        "padding:8px 12px;margin-bottom:12px;font-size:14px;color:#4ade80;font-family:monospace'>"
        "28-acre Riverbank platform — no tank expansion possible. "
        "Optimise through loading and retention only.</div>",
        unsafe_allow_html=True,
    )

    fr_pct = st.slider("Feed Rate (%)", 30, 180, int(d["feed_rate"] * 100), 5,
                       disabled=auto, help="AI-managed in AUTO mode")
    if not auto:
        engine.set_feed_rate(fr_pct / 100)

    wr_pct = st.slider("Wasting Rate (%)", 40, 200, int(d["wasting_rate"] * 100), 5,
                       disabled=auto, help="Higher = shorter SRT")
    if not auto:
        engine.set_wasting_rate(wr_pct / 100)

    if not auto:
        st.markdown("**Scenario Presets**")
        sc = st.columns(2)
        presets = [("Normal", 100, 100), ("Overload", 160, 130),
                   ("Low Feed", 70, 100), ("Washout Risk", 180, 80)]
        for i, (nm, fr, wr) in enumerate(presets):
            with sc[i % 2]:
                if st.button(nm, use_container_width=True):
                    engine.set_feed_rate(fr / 100)
                    engine.set_wasting_rate(wr / 100)
                    st.rerun()

    st.divider()
    section_header("◈", "Control State")
    rows = [
        ("Feed Rate",        f"{d['feed_rate']*100:.0f}%",      d["feed_rate"] < 0.8 or d["feed_rate"] > 1.3),
        ("Wasting Rate",     f"{d['wasting_rate']*100:.0f}%",   False),
        ("SRT",              f"{d['srt']:.1f} d",               d["srt"] < 15 or d["srt"] > 35),
        ("Primary HRT",   f"{d['hrt']:.1f} d",               d["hrt"] < 25 or d["hrt"] > 55),
        ("NaHCO₃ Dose",     f"{d['bicarbonate_dose']:.0f} kg/d",False),
        ("Dilution",         "ACTIVE" if d.get("dilution_active") else "STANDBY",
                              d.get("dilution_active", False)),
        ("pH → 6.8–7.2",    f"{d['pH']:.2f}",                  d["pH"] < 6.8 or d["pH"] > 7.2),
        ("OLR",              f"{d['olr']:.4f} kgVS/m³d",        d["olr"] > 0.5),
    ]
    for lbl, val, warn in rows:
        c = CLR["warn"] if warn else "#a8b8cc"
        st.markdown(
            f"<div style='display:flex;justify-content:space-between;margin-bottom:4px;"
            f"font-family:monospace;font-size:14px'>"
            f"<span style='color:#8ca3bf'>{lbl}</span>"
            f"<span style='color:{c};font-weight:600'>{val}</span></div>",
            unsafe_allow_html=True,
        )

    st.divider()
    dose = d.get("bicarbonate_dose", 0)
    dose_c = CLR["alk"] if dose > 0 else "#8ca3bf"
    st.markdown(
        f"<div style='background:#030812;border-radius:8px;padding:12px;"
        f"border:1px solid {dose_c}30'>"
        f"<div style='font-size:14px;color:#8ca3bf;margin-bottom:4px'>NaHCO₃ AUTO-DOSE</div>"
        f"<div style='font-size:24px;font-weight:700;color:{dose_c};font-family:monospace'>"
        f"{dose:.0f} <span style='font-size:14px;color:#a8b8cc'>kg/day</span></div>"
        f"<div style='font-size:14px;color:#8ca3bf;margin-top:3px'>"
        f"{'Dosing active — pH ' + str(round(d['pH'],2)) + ', Alk ' + str(int(d['alkalinity'])) + ' mg/L' if dose > 0 else 'No dosing — alkalinity sufficient'}"
        f"</div></div>",
        unsafe_allow_html=True,
    )

with chart:
    section_header("▶", "SRT · HRT — Mesophilic Retention Envelope")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "srt", "label": "SRT days", "color": CLR["srt"], "fill": "tozeroy"},
                    {"key": "hrt", "label": "HRT days", "color": CLR["hrt"]},
                ],
                ref_lines=[
                    {"y": 15, "color": "rgba(56,189,248,0.25)", "label": "Min 15d"},
                    {"y": 35, "color": "rgba(196,181,253,0.25)", "label": "SRT max 35d"},
                    {"y": 55, "color": "rgba(129,140,248,0.25)", "label": "Primary HRT max ~55d"},
                ],
                y1_range=[0, 50], y1_title="days", height=220,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

    section_header("▶", "Feed Rate · Wasting Rate")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "feed_rate",    "label": "Feed Rate",    "color": CLR["ch4"]},
                    {"key": "wasting_rate", "label": "Wasting Rate", "color": CLR["srt"], "dash": "dash"},
                ],
                ref_lines=[{"y": 1.0, "color": "rgba(56,189,248,0.13)", "label": "Nominal"}],
                y1_range=[0, 2.2], y1_title="Multiplier", height=180,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

    section_header("▶", "Biomass + Biogas")
    if history:
        st.plotly_chart(
            make_timeseries(history,
                traces=[
                    {"key": "biomass",    "label": "Biomass mgVSS/L", "color": CLR["biomass"], "yaxis": "y"},
                    {"key": "biogas_rate","label": "Biogas m³/d",     "color": CLR["biogas"],  "yaxis": "y2"},
                ],
                y1_range=[5000, 60000], y1_title="mgVSS/L",
                y2_range=[3000, 13000], y2_title="m³/d",
                height=180,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

# ── Predictions ────────────────────────────────────────────────────────────────
st.divider()
section_header("◉", "Predictive Intelligence — AR(1) + Process Physics")

if pred:
    risks = pred.get("risks", {})
    p_cols = st.columns(7)
    pred_items = [
        ("Next Biogas",   f"{pred['biogas_next']:.0f}", "m³/d",  risks.get("biogas", "LOW")),
        ("Next pH",       str(pred["ph_next"]),          "",      risks.get("ph", "LOW")),
        ("VFA/Alk",       str(pred["vfa_alk_next"]),     "",      risks.get("vfa_alk", "LOW")),
        ("F/M Next",      str(pred["fm_next"]),           "",      risks.get("fm", "LOW")),
        ("Inhib. Next",   str(pred["inhib_next"]),        "",      risks.get("inhibitor", "LOW")),
        ("Stress Next",   str(pred["stress_next"]),       "",      risks.get("stress", "LOW")),
        ("SRT Next",      f"{pred['srt_next']}",          "d",    risks.get("srt", "LOW")),
    ]
    for col, (lbl, val, unit, risk) in zip(p_cols, pred_items):
        with col:
            c = CLR["crit"] if risk == "HIGH" else CLR["warn"] if risk == "MEDIUM" else CLR["ok"]
            kpi_metric(lbl, val, unit, delta=risk, color=c)

    st.divider()
    section_header("◈", "Recommended Actions")
    for action in pred.get("actions", []):
        sev = action.get("sev", "LOW")
        c   = CLR["crit"] if sev == "HIGH" else CLR["warn"] if sev == "MEDIUM" else CLR["ok"]
        st.markdown(
            f"<div style='background:{c}10;border:1px solid {c}25;border-radius:8px;"
            f"padding:9px 12px;margin-bottom:6px;font-size:14px;font-family:monospace;"
            f"color:{c};line-height:1.6'>"
            f"<b>[{action.get('cat','')}]</b> {action.get('msg','')}</div>",
            unsafe_allow_html=True,
        )
else:
    st.caption("Collecting data for prediction model...")

st.divider()
section_header("⚠", "Active Alarms")
render_alarms(alarms, max_show=8)

st.divider()
xai_retention(d)

if not is_paused():
    time.sleep(2)
    st.rerun()
