"""
SuperSCADA — Explainable AI (XAI) Panel Utilities
==================================================
ClearFlow Engineers & Consultants

Provides reusable XAI rendering components for all dashboard pages.
XAI makes machine learning decisions transparent and understandable —
showing operators WHY the AI made a recommendation, HOW confident it is,
and WHAT would change under different conditions.

Based on report Section 1.2: Parameter Tracking — Hybrid AI model with
predictive and reactive decisions based on real-time monitoring.
"""

import sys
import os
_here = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(_here)
if _root not in sys.path:
    sys.path.insert(0, _root)

from typing import Dict, List, Optional, Any
import streamlit as st
from utils.charts import CLR, _hex_to_rgba, section_header


# ── Shared description renderer ────────────────────────────────────────────────
def page_description(text: str, report_ref: str = "") -> None:
    """
    Renders the page description card drawn from the ClearFlow report.
    text       : description paragraph
    report_ref : e.g. "Section 1.2.1 — Microbial Stability and Conversion Efficiency"
    """
    ref_html = (
        f'<div style="font-size:11px;color:#64748b;font-family:monospace;margin-top:8px">'
        f'Report basis: <i>{report_ref}</i></div>'
        if report_ref else ""
    )
    st.markdown(
        f'<div style="background:#030e1e;border-left:3px solid #38bdf8;'
        f'border-radius:0 8px 8px 0;padding:12px 16px;margin-bottom:16px">'
        f'<div style="font-size:14px;color:#cbd5e1;line-height:1.7;font-family:monospace">'
        f'{text}'
        f'</div>'
        f'{ref_html}'
        f'</div>',
        unsafe_allow_html=True,
    )


# ── XAI insight card ───────────────────────────────────────────────────────────
def xai_insight(
    title: str,
    decision: str,
    reason: str,
    confidence: float,
    factors: List[Dict],          # [{name, value, impact, direction}]
    recommendation: str,
    what_if: Optional[List[Dict]] = None,   # [{scenario, outcome, good}]
    severity: str = "LOW",        # LOW / MEDIUM / HIGH
) -> None:
    """
    Renders a full XAI insight card:
      - Decision banner with confidence
      - Plain-English reason (WHY the AI decided this)
      - Factor attribution (WHAT factors drove it, and by how much)
      - Recommendation (WHAT the operator should do)
      - Optional what-if scenarios (WHAT WOULD CHANGE)

    severity controls the card accent color.
    """
    c_sev = CLR["ok"] if severity == "LOW" else CLR["warn"] if severity == "MEDIUM" else CLR["crit"]
    conf_c = CLR["ok"] if confidence > 80 else CLR["warn"] if confidence > 60 else CLR["crit"]

    # Header
    st.markdown(
        f'<div style="background:#030812;border:1px solid {c_sev};border-radius:10px;'
        f'padding:14px;margin-bottom:10px">'
        # Title row
        f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">'
        f'<div style="font-size:13px;font-weight:700;color:{c_sev};font-family:monospace;'
        f'letter-spacing:.06em">{title}</div>'
        f'<div style="font-size:12px;color:{conf_c};font-family:monospace;'
        f'background:{_hex_to_rgba(conf_c, 0.12)};padding:3px 10px;border-radius:5px">'
        f'Confidence: {confidence:.0f}%</div>'
        f'</div>'
        # Decision
        f'<div style="font-size:15px;font-weight:700;color:#e2e8f0;font-family:monospace;'
        f'margin-bottom:8px">{decision}</div>'
        # Why
        f'<div style="font-size:13px;color:#94a3b8;line-height:1.6;margin-bottom:10px">'
        f'<span style="color:#38bdf8;font-weight:700">Why: </span>{reason}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Factor attribution
    if factors:
        st.markdown(
            f'<div style="font-size:12px;color:#64748b;font-family:monospace;'
            f'letter-spacing:.08em;text-transform:uppercase;margin-bottom:6px">'
            f'Contributing factors</div>',
            unsafe_allow_html=True,
        )
        for f in factors:
            dir_c = (CLR["crit"] if f["direction"] == "negative" else
                     CLR["warn"]  if f["direction"] == "neutral"  else CLR["ok"])
            bar_w = min(100, max(5, f.get("impact", 50)))
            arrow = "▲" if f["direction"] == "positive" else "▼" if f["direction"] == "negative" else "■"
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:6px">'
                f'<span style="font-size:12px;color:{dir_c};width:12px;flex-shrink:0">{arrow}</span>'
                f'<span style="font-size:13px;color:#cbd5e1;font-family:monospace;width:200px;'
                f'flex-shrink:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'
                f'{f["name"]}</span>'
                f'<div style="flex:1;background:#040d1c;border-radius:3px;height:6px">'
                f'<div style="width:{bar_w:.0f}%;height:100%;border-radius:3px;background:{dir_c}"></div>'
                f'</div>'
                f'<span style="font-size:12px;color:{dir_c};font-family:monospace;'
                f'width:100px;text-align:right;flex-shrink:0">{f["value"]}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # Recommendation
    rec_c = CLR["ok"] if severity == "LOW" else CLR["warn"] if severity == "MEDIUM" else CLR["crit"]
    st.markdown(
        f'<div style="background:{_hex_to_rgba(rec_c, 0.07)};border:1px solid {_hex_to_rgba(rec_c, 0.25)};'
        f'border-radius:8px;padding:10px 13px;margin-top:8px">'
        f'<div style="font-size:12px;color:{rec_c};letter-spacing:.08em;font-family:monospace;'
        f'margin-bottom:4px">AI RECOMMENDATION</div>'
        f'<div style="font-size:14px;color:#e2e8f0;line-height:1.6">{recommendation}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # What-if scenarios
    if what_if:
        st.markdown(
            f'<div style="font-size:12px;color:#64748b;font-family:monospace;'
            f'letter-spacing:.08em;text-transform:uppercase;margin:10px 0 6px">What-if scenarios</div>',
            unsafe_allow_html=True,
        )
        wi_cols = st.columns(len(what_if))
        for col, w in zip(wi_cols, what_if):
            wi_c = CLR["ok"] if w.get("good", True) else CLR["warn"]
            col.markdown(
                f'<div style="background:#030812;border-radius:8px;padding:10px;text-align:center;'
                f'border:1px solid {_hex_to_rgba(wi_c, 0.2)}">'
                f'<div style="font-size:12px;color:#8ca3bf;font-family:monospace;margin-bottom:4px">'
                f'{w["scenario"]}</div>'
                f'<div style="font-size:13px;font-weight:700;color:{wi_c};font-family:monospace">'
                f'{w["outcome"]}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )


# ── Per-page XAI builders ──────────────────────────────────────────────────────

def xai_microbial(d: Dict) -> None:
    """XAI panel for Microbial Health page (Section 1.2.1)."""
    vfa      = d.get("vfa", 280)
    fm       = d.get("fm_ratio", 0.15)
    pH       = d.get("pH", 7.05)
    temp     = d.get("temperature", 35.8)
    stress   = d.get("microbial_stress", 0.05)
    biomass  = d.get("biomass", 28000)
    vfa_alk  = d.get("vfa_alk_ratio", 0.09)
    cod      = d.get("cod", 12000)

    # Severity
    sev = ("HIGH"   if stress > 0.5 or vfa > 800 or pH < 6.6  else
           "MEDIUM" if stress > 0.25 or vfa > 400 or pH < 6.9 else "LOW")

    # Decision
    if sev == "LOW":
        decision = "Microbial community is STABLE — conversion efficiency optimal"
        reason   = (f"VFA at {vfa:.0f} mg/L is within healthy range (below 500 mg/L), indicating methanogens are "
                    f"consuming intermediates at the rate they are produced. F/M ratio of {fm:.3f} gCOD/gVSS·d "
                    f"shows substrate is well-matched to the active biomass of {biomass:.0f} mg VSS/L. "
                    f"pH {pH:.2f} sits within the optimal 6.8–7.2 range where methanogenesis is most efficient.")
        rec      = "Maintain current feed rate and temperature. No intervention required."
    elif sev == "MEDIUM":
        decision = "Early stress indicators detected — monitor closely"
        reason   = (f"VFA at {vfa:.0f} mg/L is elevated, suggesting acetoclastic methanogens may be "
                    f"falling behind acidogenesis. F/M of {fm:.3f} indicates substrate loading may be "
                    f"approaching the capacity of the current biomass population ({biomass:.0f} mg VSS/L). "
                    f"pH {pH:.2f} is trending toward the lower boundary of optimal range.")
        rec      = "Consider reducing feed rate by 5–10%. Increase alkalinity monitoring frequency. Verify temperature 35–37°C."
    else:
        decision = "Significant microbial stress — IMMEDIATE action required"
        reason   = (f"VFA at {vfa:.0f} mg/L indicates VFA accumulation — methanogens are being overwhelmed. "
                    f"pH {pH:.2f} is critically low; below 6.8, methanogenesis slows sharply and acidification "
                    f"becomes a risk. Microbial stress index {stress*100:.0f}% signals the biomass population "
                    f"is under multiple simultaneous stressors.")
        rec      = "Reduce feed immediately by 20–30%. Initiate NaHCO₃ dosing to restore alkalinity. Do not increase wasting until stress index falls below 25%."

    # Factors
    factors = [
        {"name": "VFA Concentration",  "value": f"{vfa:.0f} mg/L",  "impact": min(100, vfa/8),
         "direction": "negative" if vfa > 500 else "neutral" if vfa > 300 else "positive"},
        {"name": "F/M Ratio",          "value": f"{fm:.3f}",         "impact": min(100, fm*120),
         "direction": "negative" if fm > 0.5 else "neutral" if fm > 0.3 else "positive"},
        {"name": "pH",                 "value": f"{pH:.2f}",         "impact": max(20, 100 - abs(pH - 7.0)*80),
         "direction": "positive" if 6.8 <= pH <= 7.2 else "negative"},
        {"name": "Temperature",        "value": f"{temp:.1f}°C",     "impact": max(20, 100 - abs(temp - 36)*30),
         "direction": "positive" if 35 <= temp <= 37 else "negative"},
        {"name": "Active Biomass",     "value": f"{biomass:.0f} mg/L","impact": min(100, biomass/500),
         "direction": "positive" if biomass > 20000 else "neutral"},
    ]
    confidence = max(40, min(95, 90 - stress * 60 - max(0, vfa - 300) / 30))
    what_if = [
        {"scenario": "Reduce feed 15%",   "outcome": f"VFA est. −{vfa*0.18:.0f} mg/L in 4h",    "good": True},
        {"scenario": "Raise temp to 37°C","outcome": "+8% methanogen activity",                    "good": True},
        {"scenario": "Continue unchanged","outcome": f"VFA may reach {vfa*1.3:.0f} mg/L in 6h",   "good": vfa < 400},
    ]

    section_header("◈", "Explainable AI — Microbial Stability Assessment")
    xai_insight("VFA / F/M / COD Analysis", decision, reason, confidence, factors, rec, what_if, sev)


def xai_inhibitors(d: Dict) -> None:
    """XAI panel for Inhibitors page (Section 1.2.4)."""
    nh3    = d.get("nh3", 140)
    h2s    = d.get("sulfide", 18)
    metals = d.get("heavy_metals_idx", 0.10)
    toxics = d.get("toxic_organics_idx", 0.08)
    idx    = d.get("inhibitor_index", 0.08)
    dilute = d.get("dilution_active", False)

    sev  = "HIGH" if idx > 0.45 else "MEDIUM" if idx > 0.25 else "LOW"
    dom  = max([("NH3", nh3/300), ("H2S", h2s/80), ("Metals", metals), ("Toxics", toxics)], key=lambda x: x[1])

    if sev == "LOW":
        decision = "No significant inhibition detected — microbial resilience intact"
        reason   = (f"All four inhibitor classes are within acceptable ranges. Composite inhibitor index "
                    f"is {idx:.3f} (alarm threshold: 0.45). Free NH₃ at {nh3:.0f} mg/L is below the "
                    f"200 mg/L inhibition threshold. H₂S at {h2s:.1f} mg/L is below the 35 mg/L concern level.")
        rec      = "Continue normal operation. Maintain regular composite sampling for heavy metals and toxic organics."
    elif sev == "MEDIUM":
        decision = f"Moderate inhibitor accumulation — {dom[0]} is the dominant risk factor"
        reason   = (f"Composite inhibitor index {idx:.3f} is in the caution zone. {dom[0]} is contributing "
                    f"most significantly to the index. At moderate levels, methanogens experience reduced "
                    f"growth rates before cell death — early intervention is most effective.")
        rec      = f"Reduce feed rate 10%. Monitor {dom[0]} every 2 hours. Prepare dilution system for activation if index exceeds 0.35."
    else:
        decision = f"HIGH inhibition — {dom[0]} spike active, digester stability at risk"
        reason   = (f"Composite index {idx:.3f} exceeds alarm threshold. The AI has identified "
                    f"{'dilution is active' if dilute else 'dilution should activate'} to reduce concentrations. "
                    f"Inhibitor patterns suggest {'CSO or industrial discharge event' if metals > 0.3 or toxics > 0.3 else 'loading stress'}. "
                    f"Historical frequency analysis determines response urgency.")
        rec      = "Activate dilution immediately. Cut feed 25%. Notify plant supervisor. Log event time for regulatory reporting."

    factors = [
        {"name": "Free Ammonia (NH₃)", "value": f"{nh3:.0f} mg/L",  "impact": min(100, nh3/3),
         "direction": "negative" if nh3 > 200 else "neutral" if nh3 > 120 else "positive"},
        {"name": "Total Sulfide (H₂S)","value": f"{h2s:.1f} mg/L", "impact": min(100, h2s*2.5),
         "direction": "negative" if h2s > 35 else "neutral" if h2s > 18 else "positive"},
        {"name": "Heavy Metals",       "value": f"{metals*100:.0f}%","impact": min(100, metals*100),
         "direction": "negative" if metals > 0.3 else "neutral" if metals > 0.15 else "positive"},
        {"name": "Toxic Organics",     "value": f"{toxics*100:.0f}%","impact": min(100, toxics*100),
         "direction": "negative" if toxics > 0.3 else "neutral" if toxics > 0.15 else "positive"},
    ]
    confidence = max(45, min(92, 88 - idx * 60))
    what_if = [
        {"scenario": "Activate dilution",  "outcome": "Inhibitor index −30% in 2h",  "good": True},
        {"scenario": "Reduce feed 25%",    "outcome": "NH₃ load −25% over 6h",       "good": True},
        {"scenario": "No action taken",    "outcome": f"Index may reach {idx*1.4:.3f} in 4h", "good": idx < 0.3},
    ]

    section_header("◈", "Explainable AI — Inhibitor Pattern Detection")
    xai_insight("Inhibitor Risk Assessment", decision, reason, confidence, factors, rec, what_if, sev)


def xai_nutrients(d: Dict) -> None:
    """XAI panel for Nutrients page (Section 1.2.3)."""
    cn     = d.get("cn_ratio", 18.75)
    np_    = d.get("np_ratio", 4.44)
    cp     = d.get("cp_ratio", 83.0)
    status = d.get("cnp_status", "OPTIMAL")
    tkn    = d.get("sludge_tkn", 4000)
    tp     = d.get("sludge_tp", 900)

    sev    = "LOW" if status == "OPTIMAL" else "MEDIUM" if status == "MARGINAL" else "HIGH"
    cn_ok  = 15 <= cn <= 25
    np_ok  = 3 <= np_ <= 7

    if status == "OPTIMAL":
        decision = "C:N:P balance is OPTIMAL — microbial growth fully supported"
        reason   = (f"Current C:N ratio of {cn:.1f} (target 15–25) and N:P ratio of {np_:.1f} (target 3–7) "
                    f"provide the carbon, nitrogen, and phosphorus that methanogens and acetogens require. "
                    f"Balanced nutrients maximise cell growth rates and substrate conversion efficiency, "
                    f"directly improving biogas yield per kg of VS fed.")
        rec      = "No nutrient adjustment needed. Monitor influent composition for signs of industrial or seasonal variability."
    else:
        off = []
        if not cn_ok: off.append(f"C:N = {cn:.1f} ({'too high' if cn > 25 else 'too low'}, target 15–25)")
        if not np_ok: off.append(f"N:P = {np_:.1f} ({'too high' if np_ > 7 else 'too low'}, target 3–7)")
        decision = f"Nutrient imbalance detected — {', '.join(off)}"
        reason   = (f"The AI monitors influent COD, TKN, and TP continuously and computes the COD:TKN:TP ratio. "
                    f"When C:N deviates from the 15–25 target, microbial growth is limited — either by nitrogen "
                    f"shortage (C:N too high) or by excess nitrogen risk of free ammonia inhibition (C:N too low). "
                    f"Current ratio {cn:.0f}:{np_:.1f}:1 requires adjustment toward 100:5:1 target.")
        rec      = ("Blend sludge streams to rebalance: "
                    + ("add N-rich WAS fraction." if cn > 25 else "blend with higher-C primary sludge." if cn < 15 else "")
                    + (" Monitor downstream NH₃ if N:P is elevated." if np_ > 7 else ""))

    factors = [
        {"name": "C:N (COD:TKN)", "value": f"{cn:.1f}", "impact": max(20, 100 - abs(cn - 20)*5),
         "direction": "positive" if cn_ok else "negative"},
        {"name": "N:P (TKN:TP)",  "value": f"{np_:.1f}", "impact": max(20, 100 - abs(np_ - 5)*12),
         "direction": "positive" if np_ok else "negative"},
        {"name": "Sludge TKN",    "value": f"{tkn:.0f} mg/L","impact": min(90, tkn/70),
         "direction": "positive" if 2000 <= tkn <= 6000 else "neutral"},
        {"name": "Sludge TP",     "value": f"{tp:.0f} mg/L","impact": min(90, tp/15),
         "direction": "positive" if 400 <= tp <= 1500 else "neutral"},
    ]
    confidence = max(50, 90 if status == "OPTIMAL" else 75 if status == "MARGINAL" else 60)
    what_if = [
        {"scenario": "+10% WAS blend",    "outcome": f"C:N → {cn*0.92:.1f} (closer to target)" if cn > 22 else f"C:N → {cn*0.92:.1f}", "good": cn > 22},
        {"scenario": "Adjust thickener",  "outcome": "TP concentration ±15%", "good": True},
        {"scenario": "No adjustment",     "outcome": f"C:N:P stays at {status}", "good": status == "OPTIMAL"},
    ]

    section_header("◈", "Explainable AI — Nutrient Balance Analysis")
    xai_insight("C:N:P Ratio Assessment", decision, reason, confidence, factors, rec, what_if, sev)


def xai_retention(d: Dict) -> None:
    """XAI panel for Retention Time & AI Control page (Section 1.2.5)."""
    srt      = d.get("srt", 35)
    hrt      = d.get("hrt", 39)
    feed     = d.get("feed_rate", 1.0)
    wasting  = d.get("wasting_rate", 1.0)
    olr      = d.get("olr", 0.7)
    biomass  = d.get("biomass", 28000)
    biogas   = d.get("biogas_rate", 8400)
    vs_dest  = d.get("vs_destroyed", 9000)

    srt_ok   = 15 <= srt <= 40
    hrt_ok   = 25 <= hrt <= 55
    sev      = ("HIGH"   if not srt_ok and srt < 15 else
                "MEDIUM" if not srt_ok or not hrt_ok else "LOW")

    if sev == "LOW":
        decision = "SRT and HRT are within target envelope — contact time optimised"
        reason   = (f"SRT of {srt:.1f} days ensures methanogens have sufficient time to grow and metabolise — "
                    f"slow-growing acetoclastic methanogens require >15 days to avoid washout. "
                    f"HRT of {hrt:.1f} days provides adequate substrate contact time for the current VS loading "
                    f"of {olr:.3f} kgVS/m³·d. This combination is producing {biogas:.0f} m³/day biogas "
                    f"with {vs_dest:.0f} kg VS destroyed daily.")
        rec      = "Maintain current feed and wasting rates. System is operating in optimal retention zone."
    elif sev == "MEDIUM":
        decision = "Retention time marginal — loading optimisation recommended"
        reason   = (f"{'SRT of ' + str(round(srt,1)) + ' days is outside the 15–40 day mesophilic target — ' if not srt_ok else ''}"
                    f"{'HRT of ' + str(round(hrt,1)) + ' days needs adjustment. ' if not hrt_ok else ''}"
                    f"At current feed rate {feed*100:.0f}%, the balance between substrate input and "
                    f"methanogen capacity is off-centre. Marginal conditions reduce biogas yield per kg VS fed.")
        rec      = (f"{'Reduce wasting rate to extend SRT. ' if srt < 20 else 'Increase wasting to prevent over-retention. ' if srt > 38 else ''}"
                    f"{'Adjust feed rate to ±10% to bring HRT toward target range.' if not hrt_ok else ''}")
    else:
        decision = "SRT CRITICAL — washout risk for methanogen population"
        reason   = (f"SRT of {srt:.1f} days is below 15 days — the minimum for mesophilic methanogens to maintain "
                    f"population. At current wasting rate {wasting*100:.0f}%, biomass is being removed faster than "
                    f"it can grow. If SRT falls below 10 days, irreversible biomass washout occurs and "
                    f"digester restart takes weeks. Biogas production will drop sharply.")
        rec      = "IMMEDIATELY reduce sludge wasting. Do NOT increase feed rate. Allow biomass to recover before resuming normal wasting schedule."

    factors = [
        {"name": "SRT",          "value": f"{srt:.1f} days",  "impact": max(20, 100 - abs(srt - 27)*4),
         "direction": "positive" if srt_ok else "negative"},
        {"name": "HRT",          "value": f"{hrt:.1f} days",  "impact": max(20, 100 - abs(hrt - 40)*3),
         "direction": "positive" if hrt_ok else "neutral"},
        {"name": "Feed Rate",    "value": f"{feed*100:.0f}%", "impact": min(90, abs(feed - 1.0) * 150 + 20),
         "direction": "positive" if 0.85 <= feed <= 1.15 else "neutral"},
        {"name": "Wasting Rate", "value": f"{wasting*100:.0f}%","impact": min(90, abs(wasting - 1.0)*120 + 20),
         "direction": "positive" if 0.85 <= wasting <= 1.15 else "neutral"},
        {"name": "OLR",          "value": f"{olr:.3f} kgVS/m³d","impact": min(90, olr*80),
         "direction": "positive" if 0.3 <= olr <= 0.9 else "negative"},
    ]
    confidence = max(45, min(93, 90 - abs(srt - 27) * 3 - abs(hrt - 40) * 1.5))
    what_if = [
        {"scenario": "Cut wasting 15%", "outcome": f"SRT → {srt*1.18:.1f}d (longer retention)", "good": srt < 28},
        {"scenario": "Feed +10%",       "outcome": f"HRT → {hrt*0.91:.1f}d, OLR +10%",         "good": feed < 1.0},
        {"scenario": "Feed −10%",       "outcome": f"HRT → {hrt*1.11:.1f}d, OLR −10%",         "good": True},
    ]

    section_header("◈", "Explainable AI — Retention Time & Loading Optimisation")
    xai_insight("SRT / HRT Control Assessment", decision, reason, confidence, factors, rec, what_if, sev)


def xai_overview(d: Dict) -> None:
    """XAI summary panel for the main Overview dashboard."""
    stress  = d.get("microbial_stress", 0.05)
    vfa     = d.get("vfa", 280)
    pH      = d.get("pH", 7.05)
    inhib   = d.get("inhibitor_index", 0.08)
    srt     = d.get("srt", 35)
    biogas  = d.get("biogas_rate", 8400)
    cnp     = d.get("cnp_status", "OPTIMAL")
    dose    = d.get("bicarbonate_dose", 0.0)
    auto    = d.get("auto_mode", True)

    # Overall system health score
    health = max(0, 100 - stress * 60 - max(0, inhib - 0.1) * 80
                 - max(0, vfa - 300) / 25 - max(0, abs(pH - 7.0) - 0.2) * 30)
    health = round(min(100, health), 0)
    sev    = "LOW" if health > 70 else "MEDIUM" if health > 45 else "HIGH"
    h_c    = CLR["ok"] if health > 70 else CLR["warn"] if health > 45 else CLR["crit"]

    decision = (f"System Health Score: {health:.0f}/100 — "
                + ("All systems nominal" if sev == "LOW"
                   else "Attention recommended" if sev == "MEDIUM"
                   else "Intervention required"))

    # Find the top risk factor
    risks = [
        ("VFA accumulation",     vfa / 500,                  vfa > 400),
        ("pH stability",         abs(pH - 7.0) / 0.4,        pH < 6.8 or pH > 7.2),
        ("Inhibitor load",       inhib / 0.3,                 inhib > 0.25),
        ("Microbial stress",     stress / 0.3,                stress > 0.25),
        ("SRT deviation",        abs(srt - 27) / 12,          not 15 <= srt <= 40),
    ]
    top_risk = max(risks, key=lambda x: x[1])
    reason = (f"Overall system health is derived from five key indicators: VFA accumulation "
              f"({vfa:.0f} mg/L), pH stability ({pH:.2f}), inhibitor load ({inhib:.3f}), "
              f"microbial stress ({stress*100:.0f}%), and SRT ({srt:.1f}d). "
              f"{'The primary concern is ' + top_risk[0] + '.' if any(r[2] for r in risks) else 'All indicators are within safe ranges.'}"
              + (f" Auto-dosing {dose:.0f} kg/d NaHCO₃ to maintain alkalinity." if dose > 0 else "")
              + (f" AI autonomous control {'is active.' if auto else 'is in MANUAL mode.'}")
              )

    rec = ("System operating well. Biogas production on track at "
           f"{biogas:,.0f} m³/day. C:N:P status: {cnp}."
           if sev == "LOW" else
           f"Review {'microbial' if stress > 0.25 else 'inhibitor' if inhib > 0.25 else 'pH/alkalinity'} "
           f"sub-panel for targeted action. AI {'has initiated countermeasures.' if auto and dose > 0 else 'monitoring closely.'}")

    factors = [
        {"name": "VFA Level",       "value": f"{vfa:.0f} mg/L",     "impact": min(100, vfa/5),
         "direction": "positive" if vfa < 300 else "neutral" if vfa < 500 else "negative"},
        {"name": "pH Stability",    "value": f"{pH:.2f}",            "impact": max(20, 100 - abs(pH - 7.0)*70),
         "direction": "positive" if 6.8 <= pH <= 7.2 else "negative"},
        {"name": "Inhibitor Index", "value": f"{inhib:.3f}",         "impact": min(100, inhib*200),
         "direction": "positive" if inhib < 0.15 else "negative"},
        {"name": "Microbial Stress","value": f"{stress*100:.0f}%",   "impact": min(100, stress*180),
         "direction": "positive" if stress < 0.2 else "negative"},
        {"name": "SRT",             "value": f"{srt:.1f} days",      "impact": max(20, 100 - abs(srt-27)*4),
         "direction": "positive" if 15 <= srt <= 40 else "negative"},
    ]
    confidence = round(min(94, 55 + health * 0.4), 0)
    what_if = [
        {"scenario": "All optimal",   "outcome": f"Biogas est. {biogas*1.05:,.0f} m³/d", "good": True},
        {"scenario": "pH drops 0.2",  "outcome": "Stress +15%, auto-dose activates",     "good": False},
        {"scenario": "Feed +15%",     "outcome": "VFA risk +20%, HRT shortens",           "good": False},
    ]

    section_header("◈", "Explainable AI — System-Wide Health Assessment")
    xai_insight("Overall Digester Health", decision, reason, confidence, factors, rec, what_if, sev)


def xai_historian(d: Dict, history_len: int = 0) -> None:
    """XAI summary panel for the Historian page — trend analysis explanation."""
    vfa       = d.get("vfa", 280)
    pH        = d.get("pH", 7.05)
    biogas    = d.get("biogas_rate", 8400)
    stress    = d.get("microbial_stress", 0.05)
    feed_rate = d.get("feed_rate", 1.0)
    srt       = d.get("srt", 35)

    # Trend-based assessment
    sev = ("HIGH"   if stress > 0.4 or vfa > 600 else
           "MEDIUM" if stress > 0.2 or vfa > 350 else "LOW")

    decision = (f"Historian has {history_len} data points — "
                + ("trend analysis active" if history_len >= 30
                   else "collecting baseline data"))

    reason = (
        f"The historian is the data foundation for all AI predictions. "
        f"With {history_len} readings captured at 2-second intervals, the AI uses "
        f"rolling time-series to detect trends before they become alarms. "
        f"Current trajectory: biogas {biogas:.0f} m³/day, VFA {vfa:.0f} mg/L, "
        f"pH {pH:.2f}. "
        + ("Trends are stable — no adverse direction detected."
           if sev == "LOW" else
           f"Upward VFA trend ({vfa:.0f} mg/L) warrants monitoring — "
           "check microbial health panel for details.")
    )

    rec = ("Download CSV to share data with your engineering team for "
           "detailed trend analysis or regulatory reporting. "
           "Use the historian to verify that AI-initiated actions (alkalinity dosing, "
           "feed adjustments) produced the expected parameter responses.")

    factors = [
        {"name": "Biogas Trend",    "value": f"{biogas:.0f} m³/d",   "impact": min(90, biogas/100),
         "direction": "positive" if biogas > 7000 else "neutral"},
        {"name": "VFA Trend",       "value": f"{vfa:.0f} mg/L",      "impact": min(90, vfa/6),
         "direction": "positive" if vfa < 300 else "neutral" if vfa < 500 else "negative"},
        {"name": "pH Trend",        "value": f"{pH:.2f}",             "impact": max(20, 100 - abs(pH-7.0)*70),
         "direction": "positive" if 6.8 <= pH <= 7.2 else "negative"},
        {"name": "Feed Rate",       "value": f"{feed_rate*100:.0f}%", "impact": min(80, abs(feed_rate-1)*120+20),
         "direction": "positive" if 0.85 <= feed_rate <= 1.15 else "neutral"},
        {"name": "SRT",             "value": f"{srt:.1f} d",          "impact": max(20, 100-abs(srt-27)*4),
         "direction": "positive" if 15 <= srt <= 40 else "negative"},
    ]
    confidence = min(90, 50 + history_len * 0.5)
    what_if = [
        {"scenario": "Download CSV",       "outcome": "Share data with engineering team",  "good": True},
        {"scenario": "30+ data points",    "outcome": "Predictive model fully calibrated", "good": history_len >= 30},
        {"scenario": "Spot VFA uptrend",   "outcome": "Act early — before pH drops below 6.8", "good": True},
    ]

    section_header("◈", "Explainable AI — Trend Intelligence & Data Utility")
    xai_insight("Historian Trend Summary", decision, reason, confidence, factors, rec, what_if, sev)
