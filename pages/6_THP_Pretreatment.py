import sys, os
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import time
import streamlit as st
import plotly.graph_objects as go
import pandas as pd

from utils.xai_panels import page_description
from utils.charts import (
    inject_css, section_header, kpi_metric, gauge_bar,
    make_timeseries, render_alarms, CLR, _hex_to_rgba,
)
from utils.session import is_paused, get_history

st.set_page_config(page_title="THP Pretreatment · SuperSCADA", page_icon="◈", layout="wide")
inject_css()

# ── THP engine singleton ───────────────────────────────────────────────────────
if "thp_engine" not in st.session_state:
    from utils.thp_model import THPModel
    st.session_state.thp_engine  = THPModel()
    st.session_state.thp_history = []
    st.session_state.thp_online  = True

thp    = st.session_state.thp_engine
online = st.session_state.thp_online

# Feed current digester values
dg_history = list(get_history())
dg_flow = dg_history[-1].get("influent_flow", 580.0) if dg_history else 580.0
dg_vs   = dg_history[-1].get("vs_loading",   16_000.0) if dg_history else 16_000.0

if not is_paused():
    thp.set_online(online)
    state = thp.tick(dt_seconds=2.0, digester_flow=dg_flow, digester_vs=dg_vs)
    d = state.to_dict()
    d["_ts"] = time.strftime("%H:%M:%S")
    st.session_state.thp_history.append(d)
    if len(st.session_state.thp_history) > 180:
        st.session_state.thp_history = st.session_state.thp_history[-180:]
else:
    hist = st.session_state.thp_history
    d = hist[-1] if hist else thp.tick().to_dict()

thp_history = st.session_state.thp_history

# ── SIDEBAR ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        '<div style="font-size:14px;color:#8ca3bf;letter-spacing:.1em;text-transform:uppercase;'
        'margin-bottom:10px;font-family:monospace">THP Process Controls</div>',
        unsafe_allow_html=True,
    )
    if st.button(
        "THP ONLINE" if online else "THP OFFLINE",
        use_container_width=True,
        type="primary" if online else "secondary",
    ):
        st.session_state.thp_online = not online
        st.rerun()

    st.divider()
    st.markdown('<div style="font-size:14px;color:#a8b8cc;font-family:monospace;margin-bottom:6px">REACTOR PARAMETERS</div>', unsafe_allow_html=True)

    reactor_temp = st.slider("Reactor Temperature (°C)", 140, 170, int(thp.state.reactor_temp_c), 5,
                             help="Primary hydrolysis driver. ≥150°C required for Class A biosolids (report basis).")
    thp.set_reactor_temp(reactor_temp)

    reactor_pres = st.slider("Reactor Pressure (bar)", 6.0, 8.0, float(round(thp.state.reactor_pressure_bar, 1)), 0.1,
                             help="Must exceed steam saturation pressure at target temperature.")
    thp.set_reactor_pressure(reactor_pres)

    residence = st.slider("Residence Time (min)", 20, 60, int(thp.state.residence_time_min), 5,
                          help="Diminishing returns above 40 min. Report range: 20–60 min.")
    thp.set_residence_time(residence)

    st.divider()
    st.markdown('<div style="font-size:14px;color:#a8b8cc;font-family:monospace;margin-bottom:6px">FEED PARAMETERS</div>', unsafe_allow_html=True)

    feed_ts = st.slider("Feed TS (%)", 4.0, 8.0, float(round(thp.state.feed_ts_pct, 1)), 0.5,
                        help="Thickener performance. Higher TS reduces steam per kg VS but increases viscosity.")
    thp.set_feed_ts(feed_ts)

    steam_ratio = st.slider("Steam:Sludge Ratio (kg/kg)", 0.15, 0.30,
                             float(round(thp.state.steam_sludge_ratio, 2)), 0.01,
                             help="Steam input per kg sludge fed. Governs reactor temperature rise rate.")
    thp.set_steam_ratio(steam_ratio)

    st.divider()
    st.caption(f"History: {len(thp_history)}/180 pts · {'LIVE' if not is_paused() else 'PAUSED'}")

# ── HEADER ─────────────────────────────────────────────────────────────────────
st.markdown("## Thermal Hydrolysis Process (THP) — Pretreatment")
st.caption(
    "Pulper Feed Tank → THP Reactor → Flash Tank → Primary Digester  |  "
    "ClearFlow Engineers & Consultants · Recommended Upgrade · North River WRRF"
)

page_description(
    "Thermal Hydrolysis Process (THP) pretreatment is recommended for implementation upstream of the "
    "primary digester at North River WRRF. The three-component system — Pulper Feed Tank, THP Reactor, "
    "and Flash Tank — applies high-temperature (140–170°C) and high-pressure (6–8 bar) steam to "
    "disrupt microbial cell walls and solubilise organic solids before they enter the digester. "
    "This significantly increases biodegradability, improving VS destruction from ~57% to 65–75%, "
    "boosting biogas yield by 25–50%, reducing dewatered sludge volume by 30–40%, and upgrading "
    "biosolids to Class A (pathogen-free). THP was selected based on MCDA evaluation as the highest-"
    "performing pretreatment alternative with the best fit for NRWWTP's space constraints and existing "
    "infrastructure. The XAI layer below explains every parameter recommendation transparently.",
    report_ref="ClearFlow Engineering Report — THP Pretreatment Recommendation and Basis for Selection"
)
if not online:
    st.warning("THP OFFLINE — digesters receiving conventional (non-hydrolysed) sludge. Class A production suspended.")
st.divider()

# ── PROCESS FLOW DIAGRAM ────────────────────────────────────────────────────────
section_header("◈", "Live Process Flow")

def _phase_color(phase):
    return {"FILLING":"#38bdf8","HEATING":"#fb923c","HYDROLYSIS":"#4ade80","DISCHARGE":"#a78bfa"}.get(phase, "#a8b8cc")

phase    = d.get("reactor_cycle_phase","HYDROLYSIS")
phase_c  = _phase_color(phase)
cyc_pct  = d.get("reactor_cycle_pct", 65.0)
nh3_c    = CLR["crit"] if d.get("ammonia_risk_level")=="HIGH" else CLR["warn"] if d.get("ammonia_risk_level")=="MEDIUM" else CLR["ok"]

cols = st.columns([1, 0.12, 1, 0.12, 1, 0.12, 1])

def _block(col, title, main_val, main_unit, main_label, rows, color, extra=""):
    """
    title      : vessel name
    main_val   : primary metric value
    main_unit  : unit of primary metric
    main_label : plain-English label for main_val (explains what it means)
    rows       : list of (label, value) pairs for sub-parameters
    color      : border/text color
    extra      : optional HTML appended at bottom (e.g. cycle progress bar)
    """
    rows_html = "".join(
        f'<div style="display:flex;justify-content:space-between;align-items:center;'
        f'margin-top:5px;padding-top:4px;border-top:1px solid rgba(148,163,184,0.1)">'
        f'<span style="font-size:12px;color:#8ca3bf;font-family:monospace;text-align:left">{lbl}</span>'
        f'<span style="font-size:13px;font-weight:600;color:#e2e8f0;font-family:monospace">{val}</span>'
        f'</div>'
        for lbl, val in rows
    )
    col.markdown(
        f'<div style="background:#060f24;border:2px solid {color};border-radius:10px;padding:13px">'
        f'<div style="font-size:13px;color:#a8b8cc;letter-spacing:.08em;margin-bottom:6px;'
        f'font-family:monospace;text-align:center;text-transform:uppercase">{title}</div>'
        f'<div style="text-align:center;margin-bottom:4px">'
        f'<div style="font-size:24px;font-weight:700;color:{color};font-family:monospace;line-height:1">{main_val}'
        f'<span style="font-size:13px;font-weight:400;color:#a8b8cc;margin-left:3px">{main_unit}</span></div>'
        f'<div style="font-size:11px;color:#8ca3bf;margin-top:2px;font-family:monospace">{main_label}</div>'
        f'</div>'
        f'{rows_html}'
        f'{extra}'
        f'</div>',
        unsafe_allow_html=True,
    )
def _arrow(col):
    col.markdown('<div style="display:flex;align-items:center;justify-content:center;height:100%;font-size:20px;color:#8ca3bf;padding-top:18px">→</div>', unsafe_allow_html=True)

cycle_bar = (
    f'<div style="background:#0a1628;border-radius:3px;height:4px;margin-top:6px">'
    f'<div style="width:{cyc_pct:.0f}%;height:100%;border-radius:3px;background:{phase_c}"></div></div>'
    f'<div style="font-size:14px;color:#8ca3bf;margin-top:2px">{phase} · {cyc_pct:.0f}%</div>'
)

pulper_lvl = d.get("pulper_level_pct", 60)
pulper_ok  = 30 <= pulper_lvl <= 78
_block(cols[0], "PULPER FEED TANK",
       f'{pulper_lvl:.0f}', "% Full",
       "Tank fill level — sludge ready for reactor",
       [
           ("Feed Temp",    f'{d.get("pulper_temp_c",65):.1f}°C'),
           ("Feed TS",      f'{d.get("pulper_ts_pct",5.5):.1f}%  (Total Solids concentration)'),
           ("Mixer Speed",  f'{d.get("pulper_mixing_rpm",45):.0f} RPM  (homogenising sludge floc)'),
       ],
       CLR["ok"] if pulper_ok else CLR["warn"])
_arrow(cols[1])

r_temp   = d.get("reactor_actual_temp", 155)
r_pres   = d.get("reactor_actual_pres", 6.5)
r_steam  = d.get("steam_flow_kg_hr", 0)
# Out-of-range flag: target 140–170°C during HYDROLYSIS phase
r_in_range = (140 <= r_temp <= 170) or phase != "HYDROLYSIS"
r_color    = phase_c if r_in_range else CLR["crit"]
r_range_note = "" if r_in_range else (
    f'<div style="background:rgba(248,113,113,0.12);border:1px solid #f87171;border-radius:6px;'
    f'padding:4px 8px;margin-top:6px;font-size:12px;color:#f87171;font-family:monospace">'
    f'OUT OF RANGE — target 140–170°C</div>'
)
_block(cols[2], "THP REACTOR",
       f'{r_temp:.1f}', "°C",
       f'{"IN RANGE" if r_in_range else "OUT OF RANGE"}  (target 140–170°C)',
       [
           ("Pressure",     f'{r_pres:.1f} bar  (target 6–8 bar)'),
           ("Steam Input",  f'{r_steam:.0f} kg/hr  (direct injection)'),
           ("Phase",        phase),
       ],
       r_color, cycle_bar + r_range_note)
_arrow(cols[3])

f_in_t   = d.get("flash_inlet_temp_c", 155)
f_out_t  = d.get("flash_outlet_temp_c", 102)
f_in_p   = d.get("reactor_actual_pres", 6.5)   # high pressure entering
f_out_p  = d.get("flash_pressure_bar", 0.08)   # near-atmospheric after flash
f_steam  = d.get("flash_steam_kg_hr", 0)        # flash steam generated kg/hr
f_rec    = d.get("flash_steam_recovery_pct", 35)
f_ok     = f_steam > 0 and f_rec >= 28
_block(cols[4], "FLASH TANK",
       f'{f_steam:.0f}', "kg/hr",
       "Flash steam generated (vaporised water captured)",
       [
           ("Pressure Drop", f'{f_in_p:.1f} bar → {f_out_p:.2f} bar  (rapid depressurisation)'),
           ("Temp Drop",     f'{f_in_t:.0f}°C → {f_out_t:.0f}°C  (rapid cooling)'),
           ("Steam Reuse",   f'{f_rec:.0f}% of flash steam returned to pulper pre-heat'),
       ],
       CLR["ok"] if f_ok else CLR["warn"])
_arrow(cols[5])

class_a = d.get("class_a_achieved", True)
_block(cols[6], "PRIMARY DIGESTER",
       f'{d.get("thp_outlet_ts_pct",10.5):.1f}', "% TS",
       "Total Solids in hydrolysed sludge entering digester",
       [
           ("Flow",          f'{d.get("thp_outlet_flow_m3d",520):.0f} m³/day'),
           ("Inlet Temp",    f'{d.get("thp_outlet_temp_c",102):.0f}°C  (pre-warmed — less heating needed)'),
           ("Biosolids",     f'{"Class A" if class_a else "Class B"}  ({d.get("fecal_coliform_log_red",6):.1f} log pathogen reduction)'),
       ],
       CLR["ok"] if class_a else CLR["warn"])

st.divider()

# ── KPI STRIP ──────────────────────────────────────────────────────────────────
section_header("◈", "Key Performance Indicators — THP vs Conventional Baseline")
st.markdown(
    '<div style="font-size:13px;color:#94a3b8;font-family:monospace;margin-bottom:10px">'
    'All % values show improvement <b>relative to conventional digestion without THP</b> '
    'unless otherwise stated. Baseline = current North River operation (8,400 m³/day biogas).'
    '</div>',
    unsafe_allow_html=True,
)

k = st.columns(10)
uplift_pct = d.get("biogas_uplift_pct", 30)
with k[0]: kpi_metric("Biogas Uplift",
                       f"+{uplift_pct:.1f}", "%",
                       delta=f"MORE biogas than baseline 8,400 m³/d",
                       color=CLR["ok"] if uplift_pct > 20 else CLR["warn"])
with k[1]: kpi_metric("Biogas WITH THP",
                       f"{d.get('biogas_thp_m3d',10920):.0f}", "m³/day",
                       delta=f"Baseline without THP: {int(8400):,} m³/d",
                       color=CLR["biogas"])
with k[2]: kpi_metric("Methane Volume",
                       f"{d.get('ch4_volume_thp_m3d',7010):.0f}", "m³/day",
                       delta=f"CH4 fraction: {d.get('methane_pct_thp',64):.1f}% of biogas",
                       color=CLR["ch4"])
elec_up = d.get("elec_uplift_kwh_d", 3000)
with k[3]: kpi_metric("Extra Electricity",
                       f"+{elec_up:.0f}", "kWh/day",
                       delta=f"Additional {elec_up/24:.0f} kW above baseline from extra biogas",
                       color=CLR["ok"] if elec_up > 0 else CLR["crit"])
with k[4]: kpi_metric("Net Energy Gain",
                       f"{d.get('net_energy_gain_kw',80):+.0f}", "kW",
                       delta="Extra electricity minus steam boiler cost",
                       color=CLR["ok"] if d.get("net_energy_gain_kw",0) > 0 else CLR["crit"])
vol_red = d.get("sludge_vol_reduction_pct", 30)
with k[5]: kpi_metric("Sludge Reduction",
                       f"{vol_red:.1f}", "%",
                       delta=f"LESS digested sludge volume to dewater & dispose",
                       color=CLR["ok"])
cake = d.get("cake_ts_pct_thp", 29)
cake_b = d.get("cake_ts_baseline_pct", 22)
with k[6]: kpi_metric("Dewatered Cake TS",
                       f"{cake:.1f}", "% TS",
                       delta=f"Solids content after dewatering (baseline: {cake_b:.0f}% TS — drier = less haulage)",
                       color=CLR["ok"])
biodeg = d.get("biodegradability_increase_pct", 45)
with k[7]: kpi_metric("Biodegradability",
                       f"+{biodeg:.0f}", "%",
                       delta="MORE of the VS is digestible — more gas per kg fed",
                       color=CLR["alk"])
with k[8]: kpi_metric("Ammonia Uplift",
                       f"+{d.get('ammonia_uplift_mg_l',45):.0f}", "mg/L",
                       delta=f"Additional NH3 from protein hydrolysis — {d.get('ammonia_risk_level','LOW')} inhibition risk",
                       color=nh3_c)
with k[9]: kpi_metric("Biosolids Class",
                       "Class A" if class_a else "Class B", "",
                       delta=f"{d.get('fecal_coliform_log_red',6):.1f}-log pathogen reduction (Class A requires ≥6-log)",
                       color=CLR["ok"] if class_a else CLR["warn"])

st.divider()

# ── XAI PANEL ─────────────────────────────────────────────────────────────────
section_header("◈", "Explainable AI (XAI) — Transparent Decision Intelligence")

st.markdown(
    '<div style="background:#030e1e;border:1px solid #0f2744;border-radius:8px;'
    'padding:10px 14px;font-size:14px;color:#a8b8cc;font-family:monospace;margin-bottom:12px;line-height:1.7">'
    '<b style="color:#38bdf8">What is XAI?</b> &nbsp;The AI model continuously optimises THP parameters for '
    'maximum biogas yield and energy recovery. XAI makes every decision transparent: it shows <i>which factors '
    'drove the recommendation</i>, <i>how confident the model is</i>, and <i>what would change if you adjusted '
    'a parameter</i>. No black-box outputs — every recommendation is explainable.'
    '</div>',
    unsafe_allow_html=True,
)

xai_dec = d.get("xai_decision", "")
xai_conf = d.get("xai_confidence", 0.0)
dec_color = CLR["ok"] if "OPTIMAL" in xai_dec else CLR["warn"] if "ADJUST" in xai_dec else "#94a3b8"

xa1, xa2 = st.columns([3, 2])

with xa1:
    # Decision + confidence
    st.markdown(
        f'<div style="background:#030812;border:1px solid {dec_color};border-radius:10px;padding:14px;margin-bottom:10px">'
        f'<div style="font-size:14px;color:#8ca3bf;letter-spacing:.1em;font-family:monospace;margin-bottom:6px">AI DECISION</div>'
        f'<div style="font-size:14px;font-weight:700;color:{dec_color};font-family:monospace">{xai_dec}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Factor attribution (SHAP-style bar chart)
    section_header("▶", "Factor Attribution — What Drove This Decision")
    factors = d.get("xai_factors", [])
    if factors:
        fig = go.Figure()
        colors = [CLR["ok"] if f["direction"] == "positive" else
                  CLR["warn"] if f["direction"] == "neutral" else CLR["crit"]
                  for f in factors]
        fig.add_trace(go.Bar(
            x=[f["pct"] for f in factors],
            y=[f["factor"] for f in factors],
            orientation="h",
            marker_color=colors,
            text=[f'{f["pct"]:.0f}%  ({f["value"]})' for f in factors],
            textposition="outside",
            textfont=dict(size=9, color="#94a3b8", family="monospace"),
        ))
        fig.update_layout(
            height=170, margin=dict(l=8, r=90, t=8, b=8),
            plot_bgcolor="#020c1b", paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#a8b8cc", size=9, family="monospace"),
            xaxis=dict(showgrid=True, gridcolor="rgba(14,39,74,0.5)",
                       color="#8ca3bf", tickfont_size=8, range=[0, 100],
                       title="% contribution to hydrolysis outcome", title_font_size=8),
            yaxis=dict(color="#94a3b8", tickfont_size=9),
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        # Factor notes
        for f in factors:
            c = CLR["ok"] if f["direction"] == "positive" else CLR["warn"] if f["direction"] == "neutral" else CLR["crit"]
            st.markdown(
                f'<div style="display:flex;gap:8px;margin-bottom:5px;align-items:flex-start">'
                f'<span style="background:{_hex_to_rgba(c,0.15)};color:{c};border-radius:4px;'
                f'padding:1px 7px;font-size:14px;font-weight:700;font-family:monospace;white-space:nowrap">'
                f'{f["factor"]}</span>'
                f'<span style="font-size:14px;color:#a8b8cc;font-family:monospace;line-height:1.5">{f["note"]}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

with xa2:
    # Confidence gauge
    conf_c = CLR["ok"] if xai_conf > 80 else CLR["warn"] if xai_conf > 60 else CLR["crit"]
    st.markdown(
        f'<div style="background:#030812;border-radius:10px;padding:14px;margin-bottom:10px">'
        f'<div style="font-size:14px;color:#8ca3bf;letter-spacing:.1em;font-family:monospace;margin-bottom:6px">'
        f'MODEL CONFIDENCE</div>'
        f'<div style="font-size:26px;font-weight:700;color:{conf_c};font-family:monospace">'
        f'{xai_conf:.0f}%</div>'
        f'<div style="background:#06142e;border-radius:3px;height:6px;margin:6px 0">'
        f'<div style="width:{xai_conf:.0f}%;height:100%;border-radius:3px;background:{conf_c};transition:width 0.5s"></div>'
        f'</div>'
        f'<div style="font-size:14px;color:#8ca3bf">Based on proximity to validated operating range<br>'
        f'(Burgos &amp; Monza case studies: 155–165°C, 6–7 bar, 30–40 min)</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Recommendation
    xai_rec = d.get("xai_recommendation", "")
    rec_c = CLR["ok"] if "OPTIMAL" in xai_dec else CLR["warn"]
    st.markdown(
        f'<div style="background:{_hex_to_rgba(rec_c, 0.06)};border:1px solid {_hex_to_rgba(rec_c, 0.25)};'
        f'border-radius:8px;padding:11px 13px;margin-bottom:10px">'
        f'<div style="font-size:14px;color:#8ca3bf;letter-spacing:.1em;font-family:monospace;margin-bottom:5px">AI RECOMMENDATION</div>'
        f'<div style="font-size:14px;color:{rec_c};font-family:monospace;line-height:1.6">{xai_rec}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Tradeoff note (energy vs performance)
    tradeoff = d.get("xai_tradeoff_note", "")
    tradeoff_c = CLR["ok"] if "strongly positive" in tradeoff else CLR["warn"]
    st.markdown(
        f'<div style="background:#030812;border-radius:8px;padding:11px 13px;margin-bottom:10px">'
        f'<div style="font-size:14px;color:#8ca3bf;letter-spacing:.1em;font-family:monospace;margin-bottom:5px">'
        f'ENERGY vs PERFORMANCE TRADEOFF</div>'
        f'<div style="font-size:14px;color:{tradeoff_c};font-family:monospace;line-height:1.5">{tradeoff}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # NH3 alert reason
    nh3_reason = d.get("xai_alert_reason", "")
    st.markdown(
        f'<div style="background:#030812;border-radius:8px;padding:11px 13px">'
        f'<div style="font-size:14px;color:#8ca3bf;letter-spacing:.1em;font-family:monospace;margin-bottom:5px">'
        f'AMMONIA — XAI EXPLANATION</div>'
        f'<div style="font-size:14px;color:{nh3_c};font-family:monospace;line-height:1.5">{nh3_reason}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

st.divider()

# ── WHAT-IF SENSITIVITY ────────────────────────────────────────────────────────
section_header("◈", "What-If Sensitivity Analysis — Operator Scenario Explorer")
st.markdown(
    '<div style="font-size:14px;color:#a8b8cc;font-family:monospace;margin-bottom:10px">'
    'Shows how each parameter change would affect system performance. '
    'XAI makes the AI model\'s sensitivity reasoning visible and auditable.</div>',
    unsafe_allow_html=True,
)

what_if = d.get("xai_what_if", {})
if what_if:
    wi_cols = st.columns(len(what_if))
    for col, (scenario, impact) in zip(wi_cols, what_if.items()):
        positive = ("+" in impact and "%" in impact) or "achieved" in impact
        negative = impact.startswith("-") or "negative" in impact.lower()
        wi_c = CLR["ok"] if positive else CLR["warn"] if not negative else CLR["crit"]
        col.markdown(
            f'<div style="background:#030812;border-radius:8px;padding:10px;text-align:center">'
            f'<div style="font-size:14px;color:#a8b8cc;font-family:monospace;margin-bottom:5px">{scenario}</div>'
            f'<div style="font-size:14px;font-weight:700;color:{wi_c};font-family:monospace;line-height:1.3">{impact}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

st.divider()

# ── CHARTS ────────────────────────────────────────────────────────────────────
c_left, c_right = st.columns([3, 2])

with c_left:
    section_header("▶", "Biogas — THP vs Conventional Baseline")
    if thp_history:
        df = pd.DataFrame(thp_history)
        fig = go.Figure()
        if "biogas_thp_m3d" in df.columns:
            fig.add_trace(go.Scatter(
                x=df.get("_ts", df.index), y=df["biogas_thp_m3d"],
                name="WITH THP", line=dict(color=CLR["biogas"], width=2.5),
                fill="tozeroy", fillcolor=_hex_to_rgba(CLR["biogas"], 0.09),
            ))
        fig.add_trace(go.Scatter(
            x=df.get("_ts", df.index) if "_ts" in df else df.index,
            y=[8400] * len(df), name="Conventional Baseline",
            line=dict(color="#a8b8cc", width=1.5, dash="dash"),
        ))
        fig.update_layout(
            height=200, margin=dict(l=8, r=8, t=8, b=24),
            plot_bgcolor="#020c1b", paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#a8b8cc", size=10, family="monospace"),
            legend=dict(orientation="h", y=-0.22, font_size=9, bgcolor="rgba(0,0,0,0)"),
            xaxis=dict(showgrid=False, tickfont_size=8, color="#8ca3bf", nticks=6),
            yaxis=dict(showgrid=True, gridcolor="rgba(14,39,74,0.5)",
                       color="#8ca3bf", tickfont_size=8, title="m³/day", title_font_size=9),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    section_header("▶", "Hydrolysis Performance + Ammonia Monitoring")
    if thp_history:
        st.plotly_chart(
            make_timeseries(thp_history,
                traces=[
                    {"key": "biodegradability_increase_pct", "label": "Biodegradability %",
                     "color": CLR["alk"], "fill": "tozeroy"},
                    {"key": "cell_lysis_efficiency_pct",     "label": "Cell Lysis %",
                     "color": CLR["ok"], "yaxis": "y2"},
                    {"key": "ammonia_uplift_mg_l",           "label": "NH3 Uplift mg/L",
                     "color": CLR["nh3"], "yaxis": "y2", "dash": "dot"},
                ],
                ref_lines=[
                    {"y": 35,  "color": "#fbbf24", "label": "Min biodeg 35%"},
                    {"y": 70,  "yaxis": "y2", "color": "#fca5a5", "label": "NH3 HIGH >70"},
                    {"y": 40,  "yaxis": "y2", "color": "#fbbf24", "label": "NH3 MEDIUM >40"},
                ],
                y1_range=[0, 80], y1_title="Biodeg. Increase %",
                y2_range=[0, 130], y2_title="Lysis % / NH3 mg/L",
                height=200,
            ),
            use_container_width=True, config={"displayModeBar": False},
        )

with c_right:
    section_header("◈", "Process Parameter Gauges")
    # Reactor temp — alarm context
    r_t = d.get("reactor_actual_temp", 155)
    temp_label = ("Reactor Temp — OPTIMAL range"
                  if 150 <= r_t <= 170 else
                  "Reactor Temp — below Class A threshold (need ≥150°C)"
                  if 140 <= r_t < 150 else
                  "Reactor Temp — OUT OF RANGE (140–170°C required)")
    gauge_bar(temp_label, r_t, 140, 170, "°C", decimals=1)

    gauge_bar("Reactor Pressure — must stay 6–8 bar to maintain steam phase",
              d.get("reactor_actual_pres",6.5), 6.0, 8.0, "bar", decimals=1)

    gauge_bar(f"Biodegradability Increase — % MORE of the VS is digestible (vs baseline, target >35%)",
              d.get("biodegradability_increase_pct",45), 35, 72, "%", decimals=1)

    gauge_bar("Cell Lysis Efficiency — % of microbial cells disrupted by heat/pressure (target >60%)",
              d.get("cell_lysis_efficiency_pct",68), 60, 94, "%", decimals=1)

    gauge_bar("Flash Steam Reuse — % of total steam input recovered from flash tank and returned to pulper pre-heat",
              d.get("flash_steam_recovery_pct",35), 30, 45, "%", decimals=1)

    gauge_bar("Ammonia Uplift — additional NH3 released by protein hydrolysis (keep <70 mg/L to protect digester)",
              d.get("ammonia_uplift_mg_l",45), 0, 70, "mg/L", decimals=0)

    gauge_bar("THP Outlet TS — Total Solids concentration of hydrolysed sludge entering digester (target 8–12%)",
              d.get("thp_outlet_ts_pct",10.5), 8.0, 13.0, "%", decimals=1)

st.divider()

# ── ENERGY + SLUDGE ───────────────────────────────────────────────────────────
eb1, eb2, eb3 = st.columns(3)

with eb1:
    section_header("▶", "Steam Balance")
    sd = {"Gross Steam Demand": d.get("steam_demand_kg_d",11600),
          "Flash Recovery":     d.get("flash_recovery_kg_d",4060),
          "Net (Boiler Only)":  d.get("net_steam_demand_kg_d",7540)}
    fig_s = go.Figure(go.Bar(
        x=list(sd.values()), y=list(sd.keys()), orientation="h",
        marker_color=["#fb923c","#4ade80","#facc15"],
        text=[f"{v:,.0f} kg/d" for v in sd.values()],
        textposition="outside", textfont=dict(size=9,color="#94a3b8",family="monospace"),
    ))
    fig_s.update_layout(height=160,margin=dict(l=8,r=80,t=8,b=8),
        plot_bgcolor="#020c1b",paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#a8b8cc",size=9,family="monospace"),
        xaxis=dict(showgrid=True,gridcolor="rgba(14,39,74,0.5)",color="#8ca3bf",tickfont_size=8),
        yaxis=dict(color="#94a3b8",tickfont_size=9),showlegend=False)
    st.plotly_chart(fig_s, use_container_width=True, config={"displayModeBar": False})

with eb2:
    section_header("▶", "Electricity — THP vs Baseline")
    ed = {"Conventional": d.get("elec_baseline_kwh_d",18760),
          "WITH THP":     d.get("elec_from_gas_thp_kwh_d",21000)}
    fig_e = go.Figure(go.Bar(
        x=list(ed.keys()), y=list(ed.values()),
        marker_color=["#8ca3bf", CLR["biogas"]],
        text=[f"{v:,.0f}\nkWh/d" for v in ed.values()],
        textposition="outside", textfont=dict(size=9,color="#94a3b8",family="monospace"),
    ))
    fig_e.update_layout(height=160,margin=dict(l=8,r=8,t=8,b=8),
        plot_bgcolor="#020c1b",paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#a8b8cc",size=9,family="monospace"),
        xaxis=dict(showgrid=False,color="#8ca3bf",tickfont_size=9),
        yaxis=dict(showgrid=True,gridcolor="rgba(14,39,74,0.5)",color="#8ca3bf",
                   tickfont_size=8,range=[0,max(ed.values())*1.3]),showlegend=False)
    st.plotly_chart(fig_e, use_container_width=True, config={"displayModeBar": False})

with eb3:
    section_header("▶", "Sludge Reduction")
    annual = d.get("annual_disposal_saving_m3",0)
    st.markdown(
        f'<div style="background:#060f24;border:1px solid #0f2744;border-radius:10px;padding:14px">'
        f'<div style="font-size:14px;color:#a8b8cc;font-family:monospace;margin-bottom:8px">ANNUAL DISPOSAL SAVINGS</div>'
        f'<div style="font-size:26px;font-weight:700;color:{CLR["ok"]};font-family:monospace">{annual:,.0f}</div>'
        f'<div style="font-size:14px;color:#a8b8cc;margin-bottom:10px">m³/year less digested sludge</div>'
        f'<div style="font-size:14px;color:#8ca3bf;font-family:monospace;line-height:2">'
        f'Cake TS: <span style="color:#94a3b8">{d.get("cake_ts_pct_thp",29):.1f}%</span> THP vs '
        f'<span style="color:#a8b8cc">{d.get("cake_ts_baseline_pct",22):.0f}%</span> conventional<br>'
        f'Volume reduction: <span style="color:{CLR["ok"]}">{d.get("sludge_vol_reduction_pct",30):.1f}%</span><br>'
        f'Log reduction: <span style="color:{CLR["ok"]}">{d.get("fecal_coliform_log_red",6):.1f}</span> (Class A ≥6)<br>'
        f'Biosolids: <span style="color:{CLR["ok"] if class_a else CLR["warn"]}">'
        f'{"Class A" if class_a else "Class B"}</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

# ── REACTOR TREND + ALARMS ────────────────────────────────────────────────────
st.divider()
tr1, tr2 = st.columns(2)
with tr1:
    section_header("▶", "Reactor Temperature & Pressure — Batch Cycle")
    if thp_history:
        st.plotly_chart(
            make_timeseries(thp_history,
                traces=[
                    {"key":"reactor_actual_temp","label":"Reactor Temp °C","color":CLR["temp"]},
                    {"key":"pulper_temp_c","label":"Pulper Temp °C","color":"#6ee7b7","dash":"dot"},
                    {"key":"reactor_actual_pres","label":"Pressure bar","color":CLR["ch4"],"yaxis":"y2"},
                ],
                ref_lines=[
                    {"y":150,"color":"#fbbf24","label":"Class A 150°C"},
                    {"y":reactor_temp,"color":"#fb923c","label":f"Target {reactor_temp}°C"},
                    {"y":reactor_pres,"yaxis":"y2","color":"#60a5fa","label":f"Target {reactor_pres:.1f} bar"},
                ],
                y1_range=[50,180],y1_title="Temp °C",
                y2_range=[0,10],y2_title="Pressure bar",height=220),
            use_container_width=True, config={"displayModeBar":False})

with tr2:
    section_header("▶", "Biogas Uplift & System Efficiency Trend")
    if thp_history:
        st.plotly_chart(
            make_timeseries(thp_history,
                traces=[
                    {"key":"biogas_uplift_pct","label":"Biogas Uplift %","color":CLR["biogas"]},
                    {"key":"thp_efficiency_pct","label":"System Efficiency %","color":CLR["alk"],"dash":"dot"},
                    {"key":"sludge_vol_reduction_pct","label":"Sludge Reduction %","color":CLR["ok"]},
                ],
                ref_lines=[{"y":20,"color":"#fbbf24","label":"Min uplift 20%"}],
                y1_range=[0,100],y1_title="%",height=220),
            use_container_width=True, config={"displayModeBar":False})

# ── ALARMS ────────────────────────────────────────────────────────────────────
alarms = d.get("alarms",[])
if alarms:
    st.divider()
    section_header("◈", "THP System Alarms")
    for a in alarms:
        c = CLR["crit"] if a.get("level")=="CRITICAL" else CLR["warn"]
        st.markdown(
            f'<div style="padding:7px 12px;border-radius:6px;margin-bottom:5px;'
            f'background:{_hex_to_rgba(c,0.06)};border-left:2px solid {c};'
            f'font-size:14px;font-family:monospace;color:{c}">'
            f'[{a.get("level","INFO")}] {a.get("msg","")}</div>',
            unsafe_allow_html=True,
        )

# ── DESIGN BASIS REFERENCE ────────────────────────────────────────────────────
st.divider()
with st.expander("Engineering Design Basis — ClearFlow Report Reference"):
    st.markdown("""
**Selection basis:** Thermal Hydrolysis Process ranked highest in MCDA evaluation.
Strongest score in treatment performance (most heavily weighted criterion). Alternatives
evaluated: thermal, ultrasonic, microwave, chemical, and biological pretreatment.

**Why THP over alternatives (per report):**
- Ultrasonic/microwave: limited to pilot/lab scale; multiple parallel units needed; cannot expand at NRWWTP
- Chemical pretreatment: pH control burden, chemical storage, risk of inhibiting digester biology
- Biological pretreatment: moderate methane gains, no meaningful sludge volume reduction

**Three-component process (per report):**
1. **Pulper Feed Tank** — Homogenises thickened sludge; pre-heated by flash steam recovery to ~65°C
2. **THP Reactor** — 140–170°C, 6–8 bar, 20–60 min; steam injection disrupts cell walls and solubilises organics
3. **Flash Tank** — Rapid depressurisation; flash steam captured (30–40% heat recovery); hydrolysed sludge to digester

**Key tradeoffs (per report):**
- High steam demand — positive energy balance requires effective heat recovery integration with cogen waste heat
- Elevated capital cost (pressure vessels, steam systems, heat exchangers)
- Ammonia elevation from protein hydrolysis — downstream monitoring required
- Precise T/P/RT control — advanced instrumentation needed

**Infrastructure compatibility:**
- Compact vertical configuration — fits within 28-acre Riverbank platform constraint
- Integrates directly with existing sludge thickening, piping, pumping, and control systems
- Upstream installation does not disrupt primary or secondary digester operation

| Metric | Conventional | With THP | Improvement |
|--------|-------------|----------|-------------|
| VS Destruction | 57% | 65–75% | +14–32% |
| Gas Yield (m³/kgVS) | 0.936 | 1.2–1.4 | +28–50% |
| Daily Biogas (m³/d) | ~8,400 | ~10,500–12,600 | +25–50% |
| Dewatered Cake TS | 22% | 28–32% | +6–10 pts |
| Sludge Volume | Baseline | −30–40% | — |
| Biosolids Class | Class B | Class A | Upgraded |

**Alignment with NYC DEP Envision framework:** Resource Allocation, Climate & Resilience, Leadership.
""")

if not is_paused():
    time.sleep(2)
    st.rerun()
