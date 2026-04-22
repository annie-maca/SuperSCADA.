"""
SuperSCADA — Shared chart helpers, CSS theming, and branding.
ClearFlow Engineers & Consultants
"""

import sys
import os

_here = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(_here)
if _root not in sys.path:
    sys.path.insert(0, _root)

from typing import List, Dict, Optional, Any
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ── Load logo (base64-embedded, no file-path dependency on Cloud) ──────────────
try:
    from utils.logo_b64 import LOGO_B64
    LOGO_IMG_TAG = (
        f'<img src="data:image/jpeg;base64,{LOGO_B64}" '
        f'style="height:44px;width:auto;object-fit:contain;display:block;margin:0 auto">'
    )
except Exception:
    LOGO_IMG_TAG = '<div style="color:#38bdf8;font-size:20px;text-align:center">◈</div>'


def _hex_to_rgba(hex_color: str, alpha: float = 1.0) -> str:
    """Convert any hex color to rgba(). Handles 6-digit and 8-digit hex."""
    h = hex_color.lstrip('#')
    if len(h) == 8:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        alpha = round(int(h[6:8], 16) / 255, 2)
    elif len(h) == 6:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    else:
        return hex_color
    return f'rgba({r},{g},{b},{alpha})'


# ── Colour palette ─────────────────────────────────────────────────────────────
CLR: Dict[str, str] = {
    "ok":      "#4ade80",
    "warn":    "#fbbf24",
    "crit":    "#f87171",
    "biogas":  "#facc15",
    "ch4":     "#60a5fa",
    "pH":      "#a78bfa",
    "temp":    "#fb923c",
    "alk":     "#34d399",
    "vfa":     "#f87171",
    "cod":     "#f97316",
    "fm":      "#e879f9",
    "nh3":     "#fca5a5",
    "sulfide": "#fde68a",
    "inhib":   "#fb7185",
    "biomass": "#86efac",
    "srt":     "#c4b5fd",
    "hrt":     "#818cf8",
    "olr":     "#fbbf24",
    "holder":  "#6ee7b7",
    "cn":      "#38bdf8",
    "elec":    "#6ee7b7",
}

BG   = "#020c1b"
BG2  = "#060f24"
GRID = "rgba(14,39,74,0.5)"


def _risk_color(v: float, lo: float, hi: float, margin: float = 0.12) -> str:
    if v < lo or v > hi:
        return CLR["crit"]
    span = hi - lo
    return CLR["warn"] if v < lo + span * margin or v > hi - span * margin else CLR["ok"]


# ── Sidebar branding ───────────────────────────────────────────────────────────
def render_sidebar_brand() -> None:
    st.sidebar.markdown(
        '<div style="text-align:center;padding:10px 0 14px">'
        + LOGO_IMG_TAG
        + '<div style="font-size:14px;color:#a8b8cc;margin-top:8px;letter-spacing:.05em">'
        'NORTH RIVER WRRF · NYCDEP &nbsp;|&nbsp; 170 MGD</div>'
        '</div>',
        unsafe_allow_html=True,
    )


# ── Page header branding ───────────────────────────────────────────────────────
def render_page_brand(subtitle: str = "NORTH RIVER WRRF · ANAEROBIC DIGESTION SYSTEM · 170 MGD") -> None:
    st.markdown(
        '<div style="display:flex;align-items:center;gap:12px;margin-bottom:4px">'
        + LOGO_IMG_TAG.replace('margin:0 auto', 'margin:0').replace('height:44px', 'height:36px')
        + '<div>'
        '<div style="font-size:15px;font-weight:700;color:#cbd5e1;letter-spacing:.1em">SuperSCADA</div>'
        f'<div style="font-size:14px;color:#8ca3bf;font-family:monospace">{subtitle}</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )


# ── Button helpers — clear ON/OFF visual state ─────────────────────────────────
def toggle_button(label_on: str, label_off: str, state: bool,
                  on_click, key: str) -> None:
    """
    Render a button that clearly shows active vs inactive state.
    Active = solid accent background with dark text.
    Inactive = dark outline with muted text.
    """
    label = label_on if state else label_off
    bg    = "#38bdf8"  if state else "#0a1628"
    color = "#020c1b" if state else "#94a3b8"
    border= "#38bdf8"  if state else "#8ca3bf"
    st.markdown(
        f'<style>'
        f'div[data-testid="stButton"] button[kind="secondary"]#{key}_btn {{'
        f'background:{bg}!important;color:{color}!important;'
        f'border:1.5px solid {border}!important;font-weight:600!important}}'
        f'</style>',
        unsafe_allow_html=True,
    )
    if st.button(label, use_container_width=True, key=key):
        on_click()


# ── KPI card ──────────────────────────────────────────────────────────────────
def kpi_metric(label: str, value: str, unit: str = "",
               delta: Optional[str] = None, color: str = "#94a3b8") -> None:
    delta_part = (
        f'<div style="font-size:14px;color:#a8b8cc;margin-top:3px;font-family:monospace">{delta}</div>'
        if delta else ""
    )
    html = (
        f'<div style="background:{BG2};border:1px solid rgba(148,163,184,0.12);'
        f'border-top:2px solid {color};border-radius:10px;padding:11px 13px;margin-bottom:6px">'
        f'<div style="font-size:14px;color:#a8b8cc;letter-spacing:.09em;text-transform:uppercase;'
        f'margin-bottom:3px;font-family:monospace">{label}</div>'
        f'<div style="font-size:21px;font-weight:700;color:{color};'
        f'font-family:\'Courier New\',monospace;line-height:1">'
        f'{value}'
        f'<span style="font-size:14px;font-weight:400;color:#a8b8cc;margin-left:3px">{unit}</span>'
        f'</div>'
        f'{delta_part}'
        f'</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


# ── Gauge bar ─────────────────────────────────────────────────────────────────
def gauge_bar(label: str, value: float, lo: float, hi: float,
              unit: str = "", decimals: int = 1) -> None:
    pct   = max(0.0, min(100.0, (value - lo) / max(1e-9, hi - lo) * 100))
    color = _risk_color(value, lo, hi)
    html = (
        f'<div style="margin-bottom:10px">'
        f'<div style="display:flex;justify-content:space-between;margin-bottom:3px">'
        f'<span style="font-size:14px;color:#a8b8cc;font-family:monospace">{label}</span>'
        f'<span style="font-size:14px;font-weight:700;color:{color};font-family:monospace">'
        f'{value:.{decimals}f}'
        f'<span style="font-size:14px;color:#a8b8cc"> {unit}</span>'
        f'</span>'
        f'</div>'
        f'<div style="position:relative;background:#040d1c;border-radius:4px;height:7px">'
        f'<div style="width:{pct:.1f}%;height:100%;border-radius:4px;background:{color}"></div>'
        f'</div>'
        f'<div style="display:flex;justify-content:space-between;margin-top:3px;'
        f'font-size:14px;color:#8ca3bf;font-family:monospace">'
        f'<span>{lo}</span><span style="color:#8ca3bf">TARGET</span><span>{hi}</span>'
        f'</div>'
        f'</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


# ── Time-series chart ─────────────────────────────────────────────────────────
def make_timeseries(
    history: List[Dict],
    traces: List[Dict],
    height: int = 220,
    ref_lines: Optional[List[Dict]] = None,
    y1_range: Optional[List] = None,
    y2_range: Optional[List] = None,
    y1_title: str = "",
    y2_title: str = "",
) -> go.Figure:
    df     = pd.DataFrame(history)
    fig    = go.Figure()
    has_y2 = any(t.get("yaxis") == "y2" for t in traces)
    x_col  = "_ts" if "_ts" in df.columns else df.index

    for t in traces:
        key = t["key"]
        if key not in df.columns:
            continue
        fig.add_trace(go.Scatter(
            x=df[x_col] if isinstance(x_col, str) else x_col,
            y=df[key],
            name=t["label"],
            line=dict(color=t["color"], width=1.8, dash=t.get("dash", "solid")),
            fill=t.get("fill"),
            fillcolor=_hex_to_rgba(t["color"], 0.12) if t.get("fill") else None,
            yaxis="y2" if t.get("yaxis") == "y2" else "y",
            mode="lines",
        ))

    for rl in (ref_lines or []):
        yref  = "y2" if rl.get("yaxis") == "y2" else "y"
        raw   = rl.get("color", "#a8b8cc")
        color = _hex_to_rgba(raw) if raw.startswith("#") else raw
        label = rl.get("label", "")
        fig.add_shape(
            type="line",
            xref="paper", x0=0, x1=1,
            yref=yref, y0=rl["y"], y1=rl["y"],
            line=dict(color=color, width=0.8, dash="dot"),
        )
        if label:
            fig.add_annotation(
                xref="paper", x=1.01,
                yref=yref, y=rl["y"],
                text=label,
                showarrow=False,
                font=dict(size=11, color=color, family="monospace"),
                xanchor="left",
                yanchor="middle",
            )

    layout: Dict[str, Any] = dict(
        height=height,
        margin=dict(l=8, r=8, t=8, b=24),
        plot_bgcolor=BG,
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#94a3b8", size=12, family="monospace"),
        legend=dict(orientation="h", y=-0.22, font_size=11, bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(showgrid=False, tickfont_size=11, color="#94a3b8", nticks=6),
        yaxis=dict(showgrid=True, gridcolor=GRID, gridwidth=0.4,
                   color="#94a3b8", tickfont_size=11,
                   range=y1_range, title=y1_title, title_font_size=11),
    )
    if has_y2:
        layout["yaxis2"] = dict(
            overlaying="y", side="right",
            showgrid=False, color="#94a3b8", tickfont_size=11,
            range=y2_range, title=y2_title, title_font_size=11,
        )
    fig.update_layout(**layout)
    return fig


# ── Radar chart ────────────────────────────────────────────────────────────────
def make_radar(d: Dict) -> go.Figure:
    ph_h  = max(0, 100 - abs(d.get("pH", 7) - 7.0) * 60)
    tmp_h = max(0, 100 - abs(d.get("temperature", 36) - 36) * 25)
    vfa_h = max(0, 100 - (d.get("vfa", 0) / 600) * 80)
    fm_h  = max(0, 100 - (d.get("fm_ratio", 0) / 0.8) * 80)
    inh_h = max(0, 100 - d.get("inhibitor_index", 0) * 120)
    cnp_h = {"OPTIMAL": 95, "MARGINAL": 65, "IMBALANCED": 35}.get(d.get("cnp_status", "OPTIMAL"), 65)
    srt_v = d.get("srt", 22)
    srt_h = 90 if 15 <= srt_v <= 35 else max(0, 100 - abs(srt_v - 25) * 4)

    cats    = ["pH", "Temp", "VFA", "F/M", "Inhibitors", "C:N:P", "SRT"]
    vals    = [ph_h, tmp_h, vfa_h, fm_h, inh_h, cnp_h, srt_h]
    overall = sum(vals) / len(vals)
    color   = CLR["ok"] if overall > 75 else CLR["warn"] if overall > 50 else CLR["crit"]

    fig = go.Figure(go.Scatterpolar(
        r=vals + [vals[0]], theta=cats + [cats[0]],
        fill="toself",
        fillcolor=_hex_to_rgba(color, 0.12),
        line_color=color,
        line_width=2,
    ))
    fig.update_layout(
        height=230,
        margin=dict(l=24, r=24, t=30, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(visible=True, range=[0, 100],
                            tickfont_size=10, gridcolor=GRID, color="#8ca3bf"),
            angularaxis=dict(tickfont_size=12, color="#a8b8cc"),
        ),
        showlegend=False,
        annotations=[dict(
            text=f"Health<br>{overall:.0f}/100",
            x=0.5, y=0.5, showarrow=False,
            font=dict(color=color, size=13, family="monospace"),
            xref="paper", yref="paper",
        )],
    )
    return fig


# ── Alarm renderer ─────────────────────────────────────────────────────────────
def render_alarms(alarms: List[Dict], max_show: int = 10) -> None:
    if not alarms:
        st.markdown(
            '<div style="color:#4ade80;font-family:monospace;font-size:14px;padding:10px 0">No active alarms</div>',
            unsafe_allow_html=True,
        )
        return
    for a in alarms[:max_show]:
        lvl = a.get("level", "INFO")
        c   = (CLR["crit"] if lvl == "CRITICAL" else
               CLR["warn"] if lvl == "WARNING"  else "#94a3b8")
        cat = a.get("cat", "")
        html = (
            f'<div style="padding:6px 10px;border-radius:6px;margin-bottom:4px;'
            f'background:{_hex_to_rgba(c, 0.06)};border-left:2px solid {c};'
            f'font-size:14px;font-family:monospace;display:flex;gap:8px;align-items:flex-start">'
            f'<span style="background:{_hex_to_rgba(c, 0.15)};color:{c};border-radius:4px;'
            f'padding:1px 6px;font-size:14px;font-weight:700;white-space:nowrap">{cat}</span>'
            f'<span style="color:#e2e8f0;flex:1">{a["msg"]}</span>'
            f'<span style="color:#8ca3bf;font-size:14px">{a["time"]}</span>'
            f'</div>'
        )
        st.markdown(html, unsafe_allow_html=True)


# ── Section header ─────────────────────────────────────────────────────────────
def section_header(icon: str, title: str) -> None:
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:8px;font-size:14px;font-weight:700;'
        f'letter-spacing:.08em;color:#94a3b8;text-transform:uppercase;margin-bottom:8px;'
        f'border-bottom:1px solid #050f22;padding-bottom:6px;font-family:monospace">'
        f'<span style="color:#38bdf8">{icon}</span>{title}'
        f'</div>',
        unsafe_allow_html=True,
    )


# ── Status badge ───────────────────────────────────────────────────────────────
def status_badge(label: str, status: str) -> None:
    c = (CLR["ok"]   if status in ("OPTIMAL", "LOW", "STABLE")      else
         CLR["warn"] if status in ("MARGINAL", "MEDIUM", "CAUTION") else
         CLR["crit"])
    st.markdown(
        f'<div style="display:inline-flex;align-items:center;gap:6px;'
        f'background:{_hex_to_rgba(c, 0.09)};border:1px solid {_hex_to_rgba(c, 0.25)};'
        f'border-radius:6px;padding:3px 10px;margin-bottom:6px">'
        f'<div style="width:5px;height:5px;border-radius:50%;background:{c}"></div>'
        f'<span style="font-size:14px;font-weight:700;color:{c};'
        f'font-family:monospace;letter-spacing:.06em">{label}: {status}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ── Global CSS — button states + dark theme ─────────────────────────────────
def inject_css() -> None:
    st.markdown(
        '<style>'
        # ── Global dark theme ──
        f'html,body,[data-testid="stApp"]{{background-color:{BG}!important;color:#e2e8f0;'
        'font-family:"Courier New",monospace;font-size:14px}'
        # Enforce 14px minimum everywhere via cascade
        '* {font-size: max(14px, inherit)}'
        # Targeted overrides for elements that Streamlit sets too small
        'p,span,div,label,li,td,th,caption{min-font-size:14px}'
        'small{font-size:12px!important}'  # only <small> tags allowed below 14
        # Sidebar
        f'[data-testid="stSidebar"]{{background-color:#020c1b!important;border-right:1px solid #1e3a5f}}'
        '[data-testid="stSidebar"] *{color:#cbd5e1!important;font-size:14px!important}'
        '[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{'
        'color:#cbd5e1!important;font-size:14px!important}'
        # Sidebar nav links (page names)
        '[data-testid="stSidebarNavLink"]{'
        'font-size:14px!important;color:#cbd5e1!important;padding:8px 12px!important}'
        '[data-testid="stSidebarNavLink"]:hover{color:#38bdf8!important;background:rgba(56,189,248,0.08)!important}'
        '[data-testid="stSidebarNavLink"][aria-selected="true"]{'
        'color:#38bdf8!important;font-weight:700!important;'
        'border-left:3px solid #38bdf8!important}'
        # Sidebar headings
        '[data-testid="stSidebarContent"] h1,'
        '[data-testid="stSidebarContent"] h2,'
        f'[data-testid="stSidebarContent"] h3{{color:#38bdf8!important;font-size:15px!important}}'
        # Sidebar caption/small text
        '[data-testid="stSidebar"] .stCaption{color:#94a3b8!important;font-size:12px!important}'
        # Slider labels
        '[data-testid="stSlider"] label{color:#cbd5e1!important;font-size:14px!important}'
        '[data-testid="stSlider"] div{color:#cbd5e1!important}'
        # Main content text
        f'[data-testid="stMarkdownContainer"] p{{color:#e2e8f0;font-size:14px}}'
        'caption{color:#a8b8cc!important;font-size:12px}'
        # Metrics
        f'[data-testid="stMetric"]{{background:{BG2};border-radius:10px;padding:12px;border:1px solid #1e3a5f}}'
        '[data-testid="stMetricValue"]{font-family:"Courier New",monospace!important;font-size:22px!important;color:#e2e8f0}'
        '[data-testid="stMetricLabel"]{color:#cbd5e1!important;font-size:13px!important}'
        # Tables / dataframes
        '[data-testid="stDataFrame"] th{color:#cbd5e1!important;font-size:13px!important}'
        '[data-testid="stDataFrame"] td{color:#e2e8f0!important;font-size:13px!important}'
        # Expander headers
        '[data-testid="stExpander"] summary{color:#e2e8f0!important;font-size:14px!important}'
        # Selectbox / input labels
        'label{color:#cbd5e1!important;font-size:14px!important}'
        # Plotly chart text will be controlled per-chart
        # Tab labels
        '[data-testid="stTabs"] button{color:#cbd5e1!important;font-size:14px!important}'
        # Caption text (allow 12px for true captions)
        '.stCaption{color:#a8b8cc!important;font-size:12px!important}'
        # Divider
        'hr{border-color:#1e3a5f}'
        # Hide Streamlit chrome
        '#MainMenu{visibility:hidden}'
        'footer{visibility:hidden}'
        # ── Button base ──
        '[data-testid="stButton"] button{'
        'background:#0d1f3c!important;color:#e2e8f0!important;'
        'border:1.5px solid #2d4a6e!important;'
        'font-family:"Courier New",monospace!important;'
        'font-size:14px!important;font-weight:600!important;'
        'letter-spacing:.04em!important;transition:all 0.15s ease!important}'
        '[data-testid="stButton"] button:hover{'
        'border-color:#38bdf8!important;color:#38bdf8!important;background:#0a2040!important}'
        # Primary (active/ON state)
        '[data-testid="stButton"] button[kind="primary"]{'
        'background:#38bdf8!important;color:#020c1b!important;'
        'border:1.5px solid #38bdf8!important;font-weight:700!important}'
        '[data-testid="stButton"] button[kind="primary"]:hover{'
        'background:#7dd3fc!important;border-color:#7dd3fc!important}'
        # Download button
        '[data-testid="stDownloadButton"] button{'
        'background:#0d3349!important;color:#38bdf8!important;'
        'border:1.5px solid #38bdf8!important;'
        'font-family:"Courier New",monospace!important;'
        'font-size:14px!important;font-weight:600!important}'
        '[data-testid="stDownloadButton"] button:hover{background:#0a4a66!important}'
        '</style>',
        unsafe_allow_html=True,
    )
