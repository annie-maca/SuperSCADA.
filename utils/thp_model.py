"""
SuperSCADA — Thermal Hydrolysis Process (THP) Model
=====================================================
ClearFlow Engineers & Consultants

Basis: ClearFlow Engineering Report — NRWWTP Pretreatment Evaluation
       MCDA analysis ranked physical pretreatment (THP) highest overall,
       with the strongest score in the most heavily weighted criterion:
       treatment performance. Evaluation considered thermal, ultrasonic,
       microwave, chemical, and biological alternatives.

Why THP was selected (from report):
  - Superior treatment performance confirmed at full scale (Burgos, Monza case studies)
  - Compact vertical configuration fits within NRWWTP's Riverbank platform constraint
  - Direct integration with existing sludge thickening, feed, pumping, and piping
  - Increases renewable energy generation through existing cogen infrastructure
  - Reduces off-site sludge handling — a primary operational burden at NRWWTP
  - Aligned with NYC DEP Envision framework: Resource Allocation, Climate & Resilience

Key tradeoffs (from report):
  - High steam demand requires effective heat recovery to achieve positive energy balance
  - Elevated capital cost (pressure reactors, steam systems, heat exchangers)
  - Higher operational complexity — precise T/P/RT control, advanced instrumentation
  - Protein breakdown increases ammonia load — must be managed to protect digestion

Process components (three-unit system):
  1. PULPER FEED TANK  — Homogenises thickened sludge; pre-heated by flash steam recovery
  2. THP REACTOR       — Direct steam injection to 140–170°C, 6–8 bar, 20–60 min residence
  3. FLASH TANK        — Rapid depressurisation; flash steam captured and reused; hydrolysed
                         sludge exits at bottom to primary digester

Expected North River performance:
  - VS destruction:  57% → 65–75%
  - Biogas uplift:   +25–50% (0.936 → 1.2–1.4 m³/kgVS)
  - Cake TS:         22% → 28–32% (improved dewaterability)
  - Sludge volume:   −30–40% digested volume
  - Biosolids class: Class B → Class A (pathogen destruction at T ≥ 150°C)
  - Ammonia:         Elevated — process monitoring required
"""

import math
import random
import time
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional


# ── Physical constants ─────────────────────────────────────────────────────────
STEAM_ENTHALPY_KJ_KG  = 2_750.0   # kJ/kg latent heat at ~6 bar
WATER_CP_KJ_KGC       = 4.18      # kJ/kg·°C
BIOGAS_HV_KJ_M3       = 22_900.0  # kJ/m³ (at 64% CH4 blend)
BOILER_EFF            = 0.80
CH4_ENERGY_KWH_M3     = 9.97
ELEC_EFF              = 0.35

# Baseline digester performance (without THP)
BASELINE_BIOGAS_M3D   = 8_400.0
BASELINE_VS_DEST      = 0.57
BASELINE_CH4_FRAC     = 0.642
BASELINE_GAS_YIELD    = 0.936      # m³/kgVS
BASELINE_CAKE_TS      = 0.22
BASELINE_ELEC_KWH_D   = BASELINE_BIOGAS_M3D * BASELINE_CH4_FRAC * CH4_ENERGY_KWH_M3 * ELEC_EFF


@dataclass
class THPState:
    """Complete THP system state snapshot — all vessels + energy + XAI."""

    # ── Operator-set parameters ───────────────────────────────────────────
    reactor_temp_c:        float = 155.0   # °C  (140–170)
    reactor_pressure_bar:  float = 6.5    # bar (6–8)
    residence_time_min:    float = 35.0   # min (20–60)
    feed_ts_pct:           float = 5.5    # %   (4–8)
    steam_sludge_ratio:    float = 0.20   # kg steam/kg sludge

    # ── Pulper Feed Tank ──────────────────────────────────────────────────
    pulper_temp_c:         float = 65.0
    pulper_level_pct:      float = 60.0
    pulper_mixing_rpm:     float = 45.0
    pulper_ts_pct:         float = 5.5

    # ── THP Reactor ───────────────────────────────────────────────────────
    reactor_actual_temp:   float = 155.0
    reactor_actual_pres:   float = 6.5
    reactor_cycle_phase:   str   = "HYDROLYSIS"
    reactor_cycle_pct:     float = 65.0
    steam_flow_kg_hr:      float = 0.0

    # ── Flash Tank ────────────────────────────────────────────────────────
    flash_inlet_temp_c:    float = 155.0
    flash_outlet_temp_c:   float = 102.0
    flash_pressure_bar:    float = 0.08
    flash_steam_recovery_pct: float = 35.0
    flash_steam_kg_hr:     float = 0.0

    # ── Hydrolysis performance ────────────────────────────────────────────
    biodegradability_increase_pct: float = 45.0
    cell_lysis_efficiency_pct:     float = 68.0
    solubilisation_pct:            float = 38.0
    vs_destruction_thp:            float = 0.68
    effective_gas_yield:           float = 1.25

    # ── Ammonia monitoring (report: protein breakdown elevates NH3) ────────
    ammonia_uplift_mg_l:   float = 45.0   # additional NH3 mg/L vs baseline
    ammonia_risk_level:    str   = "LOW"  # LOW / MEDIUM / HIGH

    # ── THP outlet to digester ────────────────────────────────────────────
    thp_outlet_ts_pct:     float = 10.5
    thp_outlet_flow_m3d:   float = 520.0
    thp_outlet_temp_c:     float = 102.0

    # ── Biogas ────────────────────────────────────────────────────────────
    biogas_thp_m3d:        float = 10_920.0
    biogas_uplift_pct:     float = 30.0
    ch4_volume_thp_m3d:    float = 7_010.0
    methane_pct_thp:       float = 64.2

    # ── Energy balance ────────────────────────────────────────────────────
    steam_demand_kg_d:     float = 11_600.0
    flash_recovery_kg_d:   float = 4_060.0
    net_steam_demand_kg_d: float = 7_540.0
    boiler_extra_gas_m3d:  float = 380.0
    elec_from_gas_thp_kwh_d: float = 24_420.0
    elec_baseline_kwh_d:   float = 18_760.0
    elec_uplift_kwh_d:     float = 5_660.0
    net_energy_gain_kw:    float = 0.0
    energy_balance_positive: bool = True

    # ── Sludge reduction ─────────────────────────────────────────────────
    sludge_vol_reduction_pct:  float = 30.0
    cake_ts_pct_thp:           float = 29.0
    cake_ts_baseline_pct:      float = 22.0
    annual_disposal_saving_m3: float = 0.0

    # ── Class A / pasteurisation ─────────────────────────────────────────
    class_a_achieved:          bool  = True
    fecal_coliform_log_red:    float = 6.0

    # ── System health ─────────────────────────────────────────────────────
    system_online:             bool  = True
    thp_efficiency_pct:        float = 92.0
    alarms:                    list  = field(default_factory=list)

    # ── XAI — Explainable AI fields ───────────────────────────────────────
    xai_decision:              str   = ""     # plain-English decision summary
    xai_factors:               list  = field(default_factory=list)   # [{factor, impact, direction, value}]
    xai_recommendation:        str   = ""     # operator action recommendation
    xai_confidence:            float = 0.0    # 0–100% model confidence
    xai_what_if:               dict  = field(default_factory=dict)   # sensitivity preview
    xai_alert_reason:          str   = ""     # why any alert was triggered
    xai_tradeoff_note:         str   = ""     # energy vs performance tradeoff note

    # ── Metadata ──────────────────────────────────────────────────────────
    timestamp:                 float = field(default_factory=time.time)
    sim_step:                  int   = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class THPModel:
    """
    Physics-based THP simulation aligned with ClearFlow Engineering Report.

    XAI layer provides transparent, human-readable explanations of every
    AI recommendation — what factors drove the decision, their relative
    weights, and what would change under different conditions.
    """

    def __init__(self) -> None:
        self.state       = THPState()
        self._step       = 0
        self._cycle_step = 0
        self._cycle_dur  = 90
        self._online     = True
        self.set_reactor_temp(155.0)
        self.set_reactor_pressure(6.5)
        self.set_residence_time(35.0)
        self.set_feed_ts(5.5)
        self.set_steam_ratio(0.20)

    # ── Setters ────────────────────────────────────────────────────────────
    def set_reactor_temp(self, t: float)   -> None: self.state.reactor_temp_c = max(140.0, min(170.0, float(t)))
    def set_reactor_pressure(self, p: float) -> None: self.state.reactor_pressure_bar = max(6.0, min(8.0, float(p)))
    def set_residence_time(self, rt: float) -> None: self.state.residence_time_min = max(20.0, min(60.0, float(rt)))
    def set_feed_ts(self, ts: float)       -> None: self.state.feed_ts_pct = max(4.0, min(8.0, float(ts)))
    def set_steam_ratio(self, sr: float)   -> None: self.state.steam_sludge_ratio = max(0.15, min(0.30, float(sr)))
    def set_online(self, online: bool)     -> None: self._online = bool(online)

    @staticmethod
    def _g(scale: float) -> float:
        u = max(1e-10, 1.0 - random.random())
        v = max(1e-10, 1.0 - random.random())
        return math.sqrt(-2.0 * math.log(u)) * math.cos(2.0 * math.pi * v) * scale

    @staticmethod
    def _clamp(v: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, v))

    # ── Hydrolysis kinetics ───────────────────────────────────────────────
    def _hydrolysis_performance(self) -> Dict[str, float]:
        """
        Arrhenius-based kinetic model.
        Temperature is the dominant driver (as confirmed by Burgos/Monza case studies).
        Residence time shows diminishing returns above ~40 min.
        Pressure ensures steam-phase conditions; below 6 bar risks incomplete hydrolysis.
        """
        T  = self.state.reactor_temp_c
        RT = self.state.residence_time_min
        P  = self.state.reactor_pressure_bar
        ts = self.state.feed_ts_pct

        # Arrhenius temperature factor (normalised to 155°C reference)
        temp_factor = math.exp(0.055 * (T - 155.0))

        # Residence time: first-order saturation kinetics
        rt_factor = 1.0 - math.exp(-RT / 25.0)

        # Pressure factor: must exceed saturation pressure at T
        p_factor  = self._clamp((P - 4.0) / 4.0, 0.65, 1.05)

        # Feed TS: higher TS reduces heat transfer slightly (thicker fluid)
        ts_factor = 1.0 - max(0.0, (ts - 5.5) * 0.025)

        # COD solubilisation (% of VS solubilised — literature: 30–60% at 155°C/35 min)
        solub = self._clamp(0.42 * temp_factor * rt_factor * p_factor * ts_factor * 100, 18.0, 62.0)

        # Cell lysis efficiency
        lysis = self._clamp(52.0 + solub * 0.40 + (T - 140.0) * 0.55, 48.0, 94.0)

        # Biodegradability increase above baseline (report: +35–70% at optimal conditions)
        biodeg = self._clamp(solub * 1.15 + (T - 140.0) * 0.90, 28.0, 72.0)

        # VS destruction WITH THP (baseline 57%, THP target 65–75%)
        vs_dest = self._clamp(BASELINE_VS_DEST + biodeg / 100.0 * 0.30, 0.60, 0.80)

        # Effective gas yield (m³/kgVS; baseline 0.936, THP improves substrate availability)
        gas_yield = self._clamp(BASELINE_GAS_YIELD * (1.0 + biodeg / 100.0 * 0.55), 0.936, 1.45)

        # Ammonia uplift from protein hydrolysis (report: key tradeoff to manage)
        # Proportional to lysis efficiency and temperature; higher T = more protein breakdown
        nh3_uplift = self._clamp(lysis * 0.60 + (T - 140.0) * 0.80, 15.0, 120.0)

        return {
            "solub": solub, "lysis": lysis, "biodeg": biodeg,
            "vs_dest": vs_dest, "gas_yield": gas_yield,
            "temp_factor": temp_factor, "rt_factor": rt_factor,
            "p_factor": p_factor, "ts_factor": ts_factor,
            "nh3_uplift": nh3_uplift,
        }

    # ── Steam balance ─────────────────────────────────────────────────────
    def _steam_balance(self, feed_flow_m3d: float) -> Dict[str, float]:
        """
        Steam demand to heat sludge from pulper temp (~65°C) to reactor temp.
        Flash recovery: enthalpy released as sludge cools from T_reactor to ~100°C.
        Cogen waste heat (70%) covers most of steam demand at no gas cost (report:
        energy balance requires effective heat recovery to remain positive).
        """
        ts_frac       = self.state.feed_ts_pct / 100.0
        density       = 1_000.0 + ts_frac * 30.0          # kg/m³ (~1016 at 5.5% TS)
        sludge_mass   = feed_flow_m3d * density            # kg/day
        delta_T       = self.state.reactor_temp_c - self.state.pulper_temp_c

        heat_kj       = sludge_mass * WATER_CP_KJ_KGC * delta_T
        steam_demand  = self._clamp(heat_kj / STEAM_ENTHALPY_KJ_KG,
                                    sludge_mass * 0.12, sludge_mass * 0.30)

        # Flash recovery: energy released cooling sludge from T_reactor → 100°C
        flash_heat    = sludge_mass * WATER_CP_KJ_KGC * (self.state.reactor_temp_c - 100.0)
        flash_kg      = self._clamp(flash_heat / STEAM_ENTHALPY_KJ_KG * 0.85,
                                    0.0, steam_demand * 0.45)
        flash_pct     = flash_kg / max(1.0, steam_demand) * 100.0

        net_steam     = max(0.0, steam_demand - flash_kg)

        # Boiler covers 30% of net steam (cogen waste heat covers 70% — report: heat recovery critical)
        boiler_heat_kj = net_steam * 0.30 * STEAM_ENTHALPY_KJ_KG / BOILER_EFF
        boiler_gas     = boiler_heat_kj / BIOGAS_HV_KJ_M3

        return {
            "sludge_mass":    sludge_mass,
            "steam_demand":   steam_demand,
            "flash_kg":       flash_kg,
            "flash_pct":      flash_pct,
            "flash_outlet_t": 100.0 + (self.state.reactor_temp_c - 100.0) * 0.08,
            "net_steam":      net_steam,
            "boiler_gas":     boiler_gas,
            "steam_kg_hr":    steam_demand / 24.0,
        }

    # ── Sludge output ─────────────────────────────────────────────────────
    def _sludge_output(self, feed_flow: float, perf: Dict, steam: Dict) -> Dict[str, float]:
        ts_frac      = self.state.feed_ts_pct / 100.0
        ts_mass      = steam["sludge_mass"] * ts_frac
        water_mass   = steam["sludge_mass"] - ts_mass
        water_lost   = steam["flash_kg"] * 0.92
        net_sludge   = ts_mass + max(0.0, water_mass - water_lost)
        net_ts_pct   = ts_mass / max(1.0, net_sludge) * 100.0
        outlet_dens  = 1_000.0 + net_ts_pct * 8.0
        outlet_flow  = net_sludge / outlet_dens

        # Volume reduction vs baseline digested sludge
        base_dig_vol = feed_flow * (1.0 - BASELINE_VS_DEST * 0.50)
        thp_dig_vol  = feed_flow * (1.0 - perf["vs_dest"] * 0.55)
        vol_red_pct  = max(0.0, (1.0 - thp_dig_vol / max(1.0, base_dig_vol)) * 100.0)
        annual_saving = max(0.0, base_dig_vol - thp_dig_vol) * 365.0

        # Cake TS: THP disrupts EPS → better mechanical dewatering
        cake_ts = self._clamp(BASELINE_CAKE_TS + 0.04 + (perf["lysis"] - 50.0) / 100.0 * 0.11,
                              0.24, 0.36)
        return {
            "outlet_ts_pct":     net_ts_pct,
            "outlet_flow":       outlet_flow,
            "vol_red_pct":       vol_red_pct,
            "cake_ts":           cake_ts * 100.0,
            "annual_saving_m3":  annual_saving,
        }

    # ── XAI ENGINE ───────────────────────────────────────────────────────
    def _build_xai(self, perf: Dict, steam: Dict,
                   biogas_thp: float, elec_uplift: float,
                   vol_red_pct: float, cake_ts: float) -> Dict:
        """
        Explainable AI layer.

        Decomposes every AI recommendation into:
          - Factor contributions (SHAP-style attribution)
          - Plain-English decision rationale
          - Confidence interval
          - What-if sensitivity preview
          - Tradeoff transparency (energy cost vs performance benefit)

        Based on report findings: THP selected for performance, compatibility,
        and sludge reduction; tradeoffs include steam demand, NH3, and capital cost.
        """
        T  = self.state.reactor_temp_c
        RT = self.state.residence_time_min
        P  = self.state.reactor_pressure_bar
        ts = self.state.feed_ts_pct

        # ── Factor attribution (SHAP-style) ────────────────────────────
        # Each factor's contribution to biodegradability improvement
        # expressed as % of total effect — sums to 100%
        temp_contrib  = perf["temp_factor"] * 0.55   # temperature is dominant driver
        rt_contrib    = perf["rt_factor"]   * 0.25   # residence time secondary
        p_contrib     = perf["p_factor"]    * 0.12   # pressure structural requirement
        ts_contrib    = perf["ts_factor"]   * 0.08   # feed quality minor factor
        total         = temp_contrib + rt_contrib + p_contrib + ts_contrib
        norm          = lambda x: round(x / max(0.001, total) * 100.0, 1)

        factors = [
            {
                "factor":    "Reactor Temperature",
                "value":     f"{T:.0f}°C",
                "pct":       norm(temp_contrib),
                "direction": "positive" if T >= 150 else "negative",
                "note":      ("Primary hydrolysis driver. Arrhenius kinetics — each 10°C "
                              "increase roughly doubles reaction rate. Class A requires ≥150°C."),
            },
            {
                "factor":    "Residence Time",
                "value":     f"{RT:.0f} min",
                "pct":       norm(rt_contrib),
                "direction": "positive" if RT >= 30 else "neutral",
                "note":      ("Diminishing returns above ~40 min. Below 20 min risks "
                              "incomplete cell lysis. Report basis: 20–60 min typical."),
            },
            {
                "factor":    "Reactor Pressure",
                "value":     f"{P:.1f} bar",
                "pct":       norm(p_contrib),
                "direction": "positive" if P >= 6.5 else "negative",
                "note":      ("Must exceed steam saturation pressure at target temperature. "
                              "Below 6 bar: incomplete pressurisation, hydrolysis impaired."),
            },
            {
                "factor":    "Feed TS Concentration",
                "value":     f"{ts:.1f}%",
                "pct":       norm(ts_contrib),
                "direction": "positive" if ts <= 6.5 else "neutral",
                "note":      ("Higher TS reduces heat transfer efficiency slightly. "
                              "Report: thickener performance directly affects THP economics."),
            },
        ]

        # ── Recommendation logic ────────────────────────────────────────
        issues = []
        actions = []

        if T < 150:
            issues.append(f"reactor temperature ({T:.0f}°C) below Class A threshold (150°C)")
            actions.append(f"Increase reactor temperature to ≥150°C to achieve Class A biosolids")
        if T < 145:
            issues.append("temperature too low for effective cell disruption")
            actions.append("Increase steam flow rate — current temperature insufficient for target hydrolysis")
        if RT < 25:
            issues.append(f"residence time ({RT:.0f} min) below recommended minimum")
            actions.append("Extend residence time to ≥25 min — current cycle too short for complete hydrolysis")
        if P < 6.2:
            issues.append(f"reactor pressure ({P:.1f} bar) below target range")
            actions.append("Check steam injection valve — pressure may indicate steam supply issue")
        if ts > 7.0:
            issues.append(f"feed TS ({ts:.1f}%) elevated — check thickener operation")
            actions.append("Adjust thickener polymer dose — high TS risks reactor plugging and heat transfer limitation")
        if perf["nh3_uplift"] > 70:
            issues.append(f"ammonia uplift {perf['nh3_uplift']:.0f} mg/L elevated — protein breakdown high")
            actions.append("Monitor digester free NH3 closely — consider struvite harvesting or controlled dilution")
        if elec_uplift < 500:
            issues.append("energy balance marginal — heat recovery may be insufficient")
            actions.append("Verify flash steam recovery system — report: positive energy balance requires effective heat capture")

        if not issues:
            recommendation = (
                f"System operating optimally. Reactor at {T:.0f}°C/{P:.1f} bar with "
                f"{RT:.0f} min residence time delivers {perf['biodeg']:.0f}% biodegradability "
                f"increase and {biogas_thp/BASELINE_BIOGAS_M3D*100-100:.0f}% biogas uplift. "
                f"Class A biosolids confirmed. Energy balance positive (+{elec_uplift/24:.0f} kW)."
            )
            decision = "OPTIMAL — All THP parameters within report design envelope."
        else:
            recommendation = " | ".join(actions) if actions else "Review system parameters."
            decision = f"ADJUST — {'; '.join(issues[:2])}."

        # ── Confidence score ────────────────────────────────────────────
        # Based on parameter proximity to validated operating range
        # (Burgos/Monza case studies: 155–165°C, 6–7 bar, 30–40 min)
        t_conf  = 100.0 - abs(T - 158.0) * 3.5
        rt_conf = 100.0 - abs(RT - 35.0) * 1.8
        p_conf  = 100.0 - abs(P - 6.5) * 12.0
        confidence = self._clamp((t_conf * 0.55 + rt_conf * 0.25 + p_conf * 0.20), 40.0, 97.0)

        # ── What-if sensitivity ─────────────────────────────────────────
        # Show operator: "if you change X by Y, the outcome changes by Z"
        def _biodeg_at(t, rt): 
            tf = math.exp(0.055 * (t - 155.0))
            rf = 1.0 - math.exp(-rt / 25.0)
            return self._clamp(0.42 * tf * rf * 100 * 1.15 + (t - 140.0) * 0.90, 28.0, 72.0)

        current_biodeg = perf["biodeg"]
        what_if = {
            "+10°C temp":    f"+{_biodeg_at(T+10, RT) - current_biodeg:.1f}% biodegradability",
            "-10°C temp":    f"{_biodeg_at(T-10, RT) - current_biodeg:.1f}% biodegradability",
            "+10 min RT":    f"+{_biodeg_at(T, RT+10) - current_biodeg:.1f}% biodegradability",
            "-10 min RT":    f"{_biodeg_at(T, RT-10) - current_biodeg:.1f}% biodegradability",
            "+1% feed TS":   "−3–5% heat transfer efficiency, +4% steam demand",
            "Temp to 150°C": "Class A achieved" if T < 150 else "Class A already achieved",
        }

        # ── Tradeoff note (report: energy balance is key risk) ──────────
        steam_cost_kw = steam["net_steam"] * 0.30 * STEAM_ENTHALPY_KJ_KG / (24 * 3600)
        elec_gain_kw  = elec_uplift / 24.0
        if elec_gain_kw > steam_cost_kw * 1.5:
            tradeoff = (
                f"Energy balance strongly positive: +{elec_gain_kw:.0f} kW electricity "
                f"vs {steam_cost_kw:.0f} kW boiler load. Flash steam recovery covering ~70% "
                f"of steam demand via cogen waste heat, as recommended in report."
            )
        elif elec_gain_kw > 0:
            tradeoff = (
                f"Energy balance marginally positive (+{elec_gain_kw:.0f} kW net). "
                f"Report caution: performance sensitive to heat recovery efficiency. "
                f"Verify flash steam capture system and cogen waste heat integration."
            )
        else:
            tradeoff = (
                "Energy balance currently negative — steam cost exceeds biogas gain. "
                "Report: this is the primary THP tradeoff risk. Check heat recovery "
                "system and consider increasing feed TS to reduce steam-per-unit-VS demand."
            )

        # ── NH3 alert reason ───────────────────────────────────────────
        if perf["nh3_uplift"] > 70:
            nh3_reason = (
                f"High temperature ({T:.0f}°C) and efficient lysis ({perf['lysis']:.0f}%) "
                f"accelerate protein hydrolysis, releasing organic nitrogen as NH4+. "
                f"Report notes this as a key tradeoff requiring downstream process control."
            )
        elif perf["nh3_uplift"] > 40:
            nh3_reason = (
                f"Moderate ammonia elevation ({perf['nh3_uplift']:.0f} mg/L) from protein breakdown. "
                f"Normal for THP at this temperature. Monitor digester free NH3 regularly."
            )
        else:
            nh3_reason = f"Ammonia uplift within expected range ({perf['nh3_uplift']:.0f} mg/L). No action required."

        return {
            "decision":       decision,
            "factors":        factors,
            "recommendation": recommendation,
            "confidence":     round(confidence, 1),
            "what_if":        what_if,
            "tradeoff_note":  tradeoff,
            "alert_reason":   nh3_reason,
        }

    # ── Main tick ─────────────────────────────────────────────────────────
    def tick(self, dt_seconds: float = 2.0,
             digester_flow: float = 580.0,
             digester_vs:   float = 16_000.0) -> THPState:

        self._step += 1
        s = self.state
        g = self._g

        if not self._online:
            s.system_online  = False
            s.alarms         = [{"msg": "THP System OFFLINE — bypassed to conventional digestion",
                                  "level": "WARNING"}]
            s.xai_decision   = "OFFLINE — XAI inactive"
            s.xai_recommendation = "Bring THP online to restore Class A production and biogas uplift."
            s.xai_confidence = 0.0
            return s

        s.system_online = True
        s.sim_step      = self._step
        feed_flow       = self._clamp(digester_flow, 350.0, 900.0)

        # ── Pulper ────────────────────────────────────────────────────────
        s.pulper_level_pct  = self._clamp(s.pulper_level_pct + g(1.2) + (55 - s.pulper_level_pct) * 0.01, 30, 80)
        s.pulper_temp_c     = self._clamp(s.pulper_temp_c * 0.99 + 65.0 * 0.01 + g(0.3), 58, 72)
        s.pulper_ts_pct     = self._clamp(s.pulper_ts_pct * 0.97 + s.feed_ts_pct * 0.03 + g(0.08), 4.0, 8.5)
        s.pulper_mixing_rpm = self._clamp(s.pulper_mixing_rpm + g(0.5) + (45 - s.pulper_mixing_rpm) * 0.02, 30, 65)

        # ── Reactor cycle (FILLING → HEATING → HYDROLYSIS → DISCHARGE) ───
        self._cycle_step += 1
        frac = (self._cycle_step % self._cycle_dur) / self._cycle_dur
        if frac < 0.10:
            s.reactor_cycle_phase = "FILLING"
            s.reactor_actual_temp = self._clamp(60 + frac * 200 + g(2), 50, 100)
            s.reactor_actual_pres = self._clamp(0.1 + frac * 1.5, 0.05, 1.5)
        elif frac < 0.30:
            hp = (frac - 0.10) / 0.20
            s.reactor_cycle_phase = "HEATING"
            s.reactor_actual_temp = self._clamp(60 + hp * (s.reactor_temp_c - 60) + g(1.5), 60, 175)
            s.reactor_actual_pres = self._clamp(0.1 + hp * s.reactor_pressure_bar + g(0.1), 0.1, 9.0)
        elif frac < 0.85:
            s.reactor_cycle_phase = "HYDROLYSIS"
            s.reactor_actual_temp = self._clamp(s.reactor_temp_c + g(1.0), s.reactor_temp_c - 2.5, s.reactor_temp_c + 2.5)
            s.reactor_actual_pres = self._clamp(s.reactor_pressure_bar + g(0.07), s.reactor_pressure_bar - 0.25, s.reactor_pressure_bar + 0.25)
        else:
            s.reactor_cycle_phase = "DISCHARGE"
            s.reactor_actual_temp = self._clamp(s.reactor_actual_temp * 0.87 + g(2), 90, 160)
            s.reactor_actual_pres = self._clamp(s.reactor_actual_pres * 0.45 + g(0.04), 0.04, 3.0)
        s.reactor_cycle_pct = round(frac * 100.0, 1)

        # ── Hydrolysis performance ────────────────────────────────────────
        perf = self._hydrolysis_performance()
        s.solubilisation_pct            = self._clamp(perf["solub"]    + g(0.7), 15.0, 65.0)
        s.cell_lysis_efficiency_pct     = self._clamp(perf["lysis"]    + g(0.6), 45.0, 96.0)
        s.biodegradability_increase_pct = self._clamp(perf["biodeg"]   + g(0.9), 25.0, 75.0)
        s.vs_destruction_thp            = self._clamp(perf["vs_dest"]  + g(0.004), 0.58, 0.82)
        s.effective_gas_yield           = self._clamp(perf["gas_yield"]+ g(0.007), 0.93, 1.48)
        s.ammonia_uplift_mg_l           = self._clamp(perf["nh3_uplift"]+ g(2.0), 10.0, 130.0)
        s.ammonia_risk_level = ("HIGH"   if s.ammonia_uplift_mg_l > 70 else
                                "MEDIUM" if s.ammonia_uplift_mg_l > 40 else "LOW")

        # ── Steam balance ─────────────────────────────────────────────────
        stm = self._steam_balance(feed_flow)
        s.steam_demand_kg_d        = round(stm["steam_demand"] + g(15), 0)
        s.flash_recovery_kg_d      = round(stm["flash_kg"]     + g(8),  0)
        s.net_steam_demand_kg_d    = round(stm["net_steam"]     + g(12), 0)
        s.boiler_extra_gas_m3d     = round(stm["boiler_gas"]   + g(4),  0)
        s.steam_flow_kg_hr         = round(stm["steam_kg_hr"]  + g(1.5),1)
        s.flash_steam_recovery_pct = round(stm["flash_pct"]    + g(0.4),1)
        s.flash_outlet_temp_c      = round(stm["flash_outlet_t"]+ g(0.3),1)
        s.flash_inlet_temp_c       = round(s.reactor_actual_temp, 1)
        s.flash_pressure_bar       = self._clamp(0.06 + g(0.01), 0.02, 0.15)
        s.flash_steam_kg_hr        = round(s.flash_recovery_kg_d / 24.0, 1)

        # ── THP outlet ────────────────────────────────────────────────────
        slg = self._sludge_output(feed_flow, perf, stm)
        s.thp_outlet_ts_pct   = round(slg["outlet_ts_pct"] + g(0.2), 1)
        s.thp_outlet_flow_m3d = round(slg["outlet_flow"]   + g(3),   0)
        s.thp_outlet_temp_c   = round(stm["flash_outlet_t"]+ g(0.4), 1)

        # ── Biogas ────────────────────────────────────────────────────────
        vs_dest_kg   = digester_vs * s.vs_destruction_thp
        biogas_thp   = vs_dest_kg  * s.effective_gas_yield
        s.biogas_thp_m3d    = self._clamp(round(biogas_thp + g(55), 0), 8_000, 16_000)
        s.biogas_uplift_pct = round((s.biogas_thp_m3d / max(1, BASELINE_BIOGAS_M3D) - 1) * 100 + g(0.4), 1)
        s.methane_pct_thp   = self._clamp(s.methane_pct_thp * 0.97 + BASELINE_CH4_FRAC * 100 * 0.03 + g(0.2), 62.0, 68.0)
        s.ch4_volume_thp_m3d= round(s.biogas_thp_m3d * (s.methane_pct_thp / 100.0), 0)

        # ── Energy balance ────────────────────────────────────────────────
        extra_biogas      = max(0.0, s.biogas_thp_m3d - BASELINE_BIOGAS_M3D)
        net_extra_biogas  = max(0.0, extra_biogas - s.boiler_extra_gas_m3d)
        extra_ch4         = net_extra_biogas * (s.methane_pct_thp / 100.0)
        s.elec_from_gas_thp_kwh_d = round(
            (BASELINE_BIOGAS_M3D * BASELINE_CH4_FRAC + extra_ch4) * CH4_ENERGY_KWH_M3 * ELEC_EFF, 0)
        s.elec_baseline_kwh_d     = round(BASELINE_ELEC_KWH_D, 0)
        s.elec_uplift_kwh_d       = round(s.elec_from_gas_thp_kwh_d - s.elec_baseline_kwh_d, 0)
        s.net_energy_gain_kw      = round(s.elec_uplift_kwh_d / 24.0, 1)
        s.energy_balance_positive = (s.net_energy_gain_kw > 0)

        # ── Sludge reduction ──────────────────────────────────────────────
        s.sludge_vol_reduction_pct  = round(slg["vol_red_pct"]   + g(0.4), 1)
        s.cake_ts_pct_thp           = round(slg["cake_ts"]       + g(0.2), 1)
        s.cake_ts_baseline_pct      = round(BASELINE_CAKE_TS * 100.0, 1)
        s.annual_disposal_saving_m3 = round(slg["annual_saving_m3"], 0)

        # Class A: requires T ≥ 150°C (report: key benefit for biosolids management)
        s.class_a_achieved       = (s.reactor_temp_c >= 150.0)
        s.fecal_coliform_log_red = self._clamp(4.5 + (s.reactor_temp_c - 140.0) * 0.12, 4.0, 7.5)

        # ── Alarms ────────────────────────────────────────────────────────
        alarms = []
        if s.reactor_actual_temp < 140 and s.reactor_cycle_phase == "HYDROLYSIS":
            alarms.append({"msg": f"Reactor temp {s.reactor_actual_temp:.1f}°C below 140°C — hydrolysis incomplete", "level": "CRITICAL"})
        if s.reactor_actual_pres > 8.5:
            alarms.append({"msg": f"Reactor pressure {s.reactor_actual_pres:.1f} bar HIGH — check relief valve", "level": "CRITICAL"})
        if not s.class_a_achieved:
            alarms.append({"msg": f"Reactor {s.reactor_temp_c:.0f}°C — Class A requires ≥150°C. Currently producing Class B.", "level": "WARNING"})
        if s.ammonia_risk_level == "HIGH":
            alarms.append({"msg": f"NH3 uplift {s.ammonia_uplift_mg_l:.0f} mg/L HIGH — monitor digester inhibition risk", "level": "WARNING"})
        if not s.energy_balance_positive:
            alarms.append({"msg": "Energy balance negative — verify flash steam recovery and cogen heat integration", "level": "WARNING"})
        s.alarms = alarms

        # ── XAI ──────────────────────────────────────────────────────────
        xai = self._build_xai(perf, stm, s.biogas_thp_m3d,
                               s.elec_uplift_kwh_d, s.sludge_vol_reduction_pct,
                               s.cake_ts_pct_thp)
        s.xai_decision       = xai["decision"]
        s.xai_factors        = xai["factors"]
        s.xai_recommendation = xai["recommendation"]
        s.xai_confidence     = xai["confidence"]
        s.xai_what_if        = xai["what_if"]
        s.xai_tradeoff_note  = xai["tradeoff_note"]
        s.xai_alert_reason   = xai["alert_reason"]

        s.thp_efficiency_pct = self._clamp(
            86 + perf["temp_factor"] * 5 + perf["rt_factor"] * 4 + g(0.3), 72.0, 99.0)
        s.timestamp = time.time()
        return s
