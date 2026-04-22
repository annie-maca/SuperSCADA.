"""
SuperSCADA — North River WRRF Process Model
============================================
Pure Python simulation engine. Zero Streamlit dependency.

Plant basis (NYSDEC Permit NY0026247):
  8 x 200,000 ft3 (5,663 m3) circular cast-in-place concrete digesters
  Two-stage mesophilic | 170 MGD | Riverbank State Park (28-acre deck)
  HRT 15-20 d | SRT 15-35 d | Temp 35-37 C (>= 95 F)
  Gas yield basis: 15 ft3/lb VS destroyed = 0.936 m3/kg VS
  Wiggins Gas Holder: 135,000 ft3 = 3,822 m3
  Cogeneration: 5 x 3.37 MW (4 online + 1 standby) = 13.5 MW max

Feed stream (thickened sludge, post gravity thickener):
  Total solids (TS):   ~4-6%   => ~40,000-60,000 mg/L
  Volatile solids (VS):~75% of TS => ~30,000-45,000 mg/L
  COD of sludge feed:  ~60,000-100,000 mg/L (COD:VS ratio ~2.0 for municipal sludge)
  TKN (sludge):        ~3,000-6,000 mg/L
  TP  (sludge):        ~500-1,500 mg/L
  => C:N (COD:TKN basis): ~15-25:1 for typical municipal primary+WAS blend

In-digester conditions (primary stage steady-state):
  COD:       8,000-18,000 mg/L   (substantial removal via methanogenesis)
  Biomass:   15,000-35,000 mg VSS/L
  F/M ratio: 0.05-0.40 g COD/g VSS/day  (low-rate anaerobic systems)
  VFA:       100-500 mg/L as acetic acid (healthy), >1000 = stress
"""

import math
import random
import time
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any

# ── Plant constants ────────────────────────────────────────────────────────────
TANK_VOL_M3    = 5_663          # m3 per digester (200,000 ft3)
N_PRIMARY      = 4              # primary (active) tanks
N_TOTAL        = 8              # total tanks
PRIMARY_VOL    = N_PRIMARY * TANK_VOL_M3   # 22,652 m3
TOTAL_VOL      = N_TOTAL  * TANK_VOL_M3   # 45,304 m3
GAS_HOLDER_MAX = 3_822          # m3 (135,000 ft3)
GAS_YIELD      = 0.936          # m3 biogas / kg VS destroyed (15 ft3/lb)
COGEN_MAX_KW   = 13_500         # kW electrical max
ELEC_EFF       = 0.35
HEAT_EFF       = 0.45
CH4_ENERGY     = 9.97           # kWh / m3 CH4 (lower heating value)

# Diurnal influent flow multipliers (24-h municipal WWTP profile)
DIURNAL = [
    0.82, 0.78, 0.75, 0.74, 0.76, 0.83,   # 00-05
    0.92, 1.05, 1.15, 1.18, 1.16, 1.14,   # 06-11
    1.12, 1.10, 1.09, 1.10, 1.12, 1.15,   # 12-17
    1.13, 1.08, 1.02, 0.97, 0.92, 0.86,   # 18-23
]

# ── Sludge feed nominal concentrations (thickened, post gravity thickener) ────
FEED_COD_NOM = 75_000   # mg/L COD in thickened sludge feed (~75 g/L, realistic for 5% TS)
FEED_TKN_NOM =  4_000   # mg/L TKN in thickened sludge feed
FEED_TP_NOM  =    900   # mg/L TP in thickened sludge feed
# C:N (COD:TKN) nominal = 75000/4000 = 18.75 -- within 15-25 target range


@dataclass
class DigestorState:
    """All simulated process tags. Units documented inline."""

    # ── Primary measured tags ──────────────────────────────────────────────
    influent_flow:       float = 580.0    # m3/day   thickened sludge to primary digesters
    temperature:         float = 35.8     # deg C    mesophilic target 35-37 C
    pH:                  float = 7.05     # -         target 6.8-7.2
    alkalinity:          float = 3_100.0  # mg/L CaCO3  target 2500-4000
    biogas_rate:         float = 8_400.0  # m3/day
    methane_pct:         float = 64.2     # % CH4
    vs_loading:          float = 16_000.0 # kg VS/day fed to primary digesters
    secondary_level:     float = 65.0     # % fill -- secondary digester
    mlss:                float = 2_500.0  # mg/L     aeration basin MLSS (upstream)

    # ── Microbial stress indicators ────────────────────────────────────────
    vfa:                 float = 280.0    # mg/L as HAc  direct measurement; <500 healthy
    cod:                 float = 12_000.0 # mg/L  in-digester COD (8000-18000 normal range)
    tss:                 float = 42_000.0 # mg/L  total suspended solids in digester
    biomass:             float = 28_000.0 # mg VSS/L  active methanogen population
    fm_ratio:            float = 0.18     # g COD/g VSS/day  Food-to-Microorganism ratio

    # ── Inhibitors ─────────────────────────────────────────────────────────
    nh3:                 float = 140.0    # mg/L  free ammonia  (alarm > 200)
    sulfide:             float = 18.0     # mg/L  total sulfide (alarm > 35)
    heavy_metals_idx:    float = 0.10     # 0-1   normalised inhibition index
    toxic_organics_idx:  float = 0.08     # 0-1   normalised inhibition index
    inhibitor_index:     float = 0.08     # 0-1   composite

    # ── Nutrients C:N:P (sludge feed concentrations) ───────────────────────
    # These represent the thickened sludge feed stream, NOT raw wastewater.
    # COD is the carbon proxy; TKN and TP are sludge nutrient concentrations.
    sludge_cod:          float = 75_000.0 # mg/L  COD of sludge feed (carbon proxy)
    sludge_tkn:          float =  4_000.0 # mg/L  TKN in sludge feed
    sludge_tp:           float =    900.0 # mg/L  TP in sludge feed
    cn_ratio:            float = 18.75    # COD:TKN -- target 15-25 for municipal sludge AD
    cp_ratio:            float = 83.3     # COD:TP  -- target 50-150
    np_ratio:            float = 4.44     # TKN:TP  -- target 3-7
    cnp_status:          str   = "OPTIMAL"

    # ── Derived process variables ──────────────────────────────────────────
    olr:                 float = 0.706    # kgVS/m3/day  Organic Loading Rate (primary stage)
    hrt:                 float = 39.1     # days  Primary-stage HRT = PRIMARY_VOL/flow
    srt:                 float = 39.1     # days  For conventional digester: SRT ≈ HRT
    hrt_total:           float = 78.1     # days  Total system HRT = TOTAL_VOL/flow
    vs_destroyed:        float = 9_120.0  # kg VS/day
    ch4_volume:          float = 5_389.0  # m3 CH4/day
    methane_yield:       float = 0.591    # m3 CH4 / kg VS destroyed
    vfa_alk_ratio:       float = 0.09     # dimensionless  (alarm > 0.30)
    microbial_stress:    float = 0.05     # 0-1  composite stress index
    specific_gas_yield:  float = 0.92     # m3 biogas / kg VS destroyed

    # ── Energy / cogeneration ──────────────────────────────────────────────
    elec_kwh_day:        float = 18_760.0 # kWh/day from digester gas
    heat_kwh_day:        float = 24_120.0 # kWh/day heat recovered
    gas_holder_m3:       float = 1_800.0  # m3   current Wiggins holder volume
    gas_holder_pct:      float = 47.1     # %    holder fill level

    # ── Control state ──────────────────────────────────────────────────────
    feed_rate:           float = 1.00     # multiplier 0.3-1.8
    wasting_rate:        float = 1.00     # multiplier 0.4-2.0
    bicarbonate_dose:    float = 0.0      # kg NaHCO3/day auto-dosed
    dilution_active:     bool  = False
    auto_mode:           bool  = True

    # ── Metadata ───────────────────────────────────────────────────────────
    timestamp:           float = field(default_factory=time.time)
    sim_step:            int   = 0
    sim_hour:            int   = 0
    ai_last_action:      str   = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class InhibitorEvent:
    kind:      str    # "heavy_metal" | "toxic_organic"
    severity:  str    # "LOW" | "MEDIUM" | "HIGH"
    value:     float
    timestamp: float = field(default_factory=time.time)


class NorthRiverModel:
    """
    Physics-based process simulation for North River WRRF anaerobic digestion.
    Call tick() every 2 seconds to advance the simulation one step.
    All units are documented in DigestorState above.
    """

    def __init__(self) -> None:
        self.state = DigestorState()
        self._gas_holder    = 1_800.0
        self._step          = 0
        self._hour          = time.localtime().tm_hour
        self._feed_rate     = 1.0
        self._wasting_rate  = 1.0
        self._auto_mode     = True
        self.inhibitor_events: List[InhibitorEvent] = []
        self._event_counts: Dict[str, int] = {
            "ammonia": 0, "sulfide": 0, "heavy_metal": 0, "toxic_organic": 0
        }

    # ── Public setters ────────────────────────────────────────────────────────
    def set_feed_rate(self, r: float) -> None:
        self._feed_rate = float(max(0.30, min(1.80, r)))

    def set_wasting_rate(self, r: float) -> None:
        self._wasting_rate = float(max(0.40, min(2.00, r)))

    def set_auto_mode(self, enabled: bool) -> None:
        self._auto_mode = bool(enabled)

    @property
    def event_counts(self) -> Dict[str, int]:
        return dict(self._event_counts)

    # ── Math helpers ──────────────────────────────────────────────────────────
    @staticmethod
    def _g(scale: float) -> float:
        """Gaussian noise (Box-Muller)."""
        u = 1.0 - random.random()
        v = 1.0 - random.random()
        return math.sqrt(-2.0 * math.log(u)) * math.cos(2.0 * math.pi * v) * scale

    @staticmethod
    def _clamp(value: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, value))

    # ── Derived quantities ────────────────────────────────────────────────────
    def _inhibitor_index(self, s: DigestorState) -> float:
        """Composite inhibitor index 0-1."""
        nh3_s  = max(0.0, (s.nh3    - 100.0) / 300.0)   # free NH3: threshold 100, severe 400
        sulf_s = max(0.0, (s.sulfide - 10.0) /  80.0)   # sulfide:  threshold 10,  severe 90
        raw = (nh3_s * 0.35 + sulf_s * 0.30
               + s.heavy_metals_idx * 0.20
               + s.toxic_organics_idx * 0.15)
        return min(1.0, raw)

    @staticmethod
    def _cnp_status(cn: float, np_: float) -> str:
        """
        C:N:P adequacy for anaerobic digestion.
        C:N target 15-25 (COD:TKN basis for municipal sludge).
        N:P target 3-7.
        """
        if cn > 30 or cn < 8 or np_ > 8 or np_ < 2:
            return "IMBALANCED"
        if cn > 25 or cn < 12 or np_ > 6 or np_ < 3:
            return "MARGINAL"
        return "OPTIMAL"

    def _calc_srt(self, s: DigestorState) -> float:
        """
        For a conventional complete-mix anaerobic digester WITHOUT sludge recycle,
        SRT = HRT = Volume / Flow (all solids leave with effluent).

        The operator wasting_rate control acts as a modifier: wasting_rate > 1.0
        means more aggressive draw-down (e.g. more frequent barge-out to Wards Island),
        which shortens effective SRT.  wasting_rate < 1.0 = reduced wasting -> longer SRT.

        Formula: SRT = PRIMARY_VOL / (influent_flow * wasting_rate)
        Equivalent to: HRT / wasting_rate
        """
        return PRIMARY_VOL / max(1.0, s.influent_flow * self._wasting_rate)

    def _calc_fm(self, s: DigestorState) -> float:
        """
        F/M = Food / Microorganism
             = daily COD load (kg COD/day) / biomass inventory (kg VSS)
        For anaerobic digesters, healthy F/M is 0.05-0.40 g COD / g VSS / day.

        NOTE: Uses influent COD load (daily substrate INPUT), not in-digester residual COD.
        F = sludge_cod (mg/L) * influent_flow (m3/d) / 1000  [kg COD/day]
        M = biomass (mg/L = g/m3) * PRIMARY_VOL (m3) / 1000  [kg VSS]
        """
        F = s.sludge_cod * s.influent_flow / 1_000.0   # kg COD/day  (substrate load)
        M = s.biomass    * PRIMARY_VOL     / 1_000.0   # kg VSS      (biomass inventory)
        return F / max(1.0, M)

    def _microbial_stress(self, s: DigestorState, inhib_idx: float) -> float:
        ph_stress   = max(0.0, 1.0 - max(0.0, (s.pH - 6.5) / 0.7)) if s.pH < 6.8 else 0.0
        temp_stress = (max(0.0, (35.0 - s.temperature) / 5.0) if s.temperature < 35
                       else max(0.0, (s.temperature - 37.0) / 3.0))
        vfa_stress  = max(0.0, (s.vfa - 400.0) / 1_500.0)
        return min(1.0, ph_stress * 0.30 + temp_stress * 0.20
                        + vfa_stress * 0.25 + inhib_idx * 0.25)

    # ── AI autonomous control ─────────────────────────────────────────────────
    def _autonomous_control(self, s: DigestorState, inhib_idx: float) -> str:
        if not self._auto_mode:
            return ""

        actions = []
        vfa_alk = s.vfa / max(1.0, s.alkalinity)

        # 1. Predictive alkalinity dosing (NaHCO3)
        if s.pH < 6.95 or vfa_alk > 0.20 or s.alkalinity < 2_600:
            deficit = max(0.0, 3_000.0 - s.alkalinity)
            dose    = min(800.0, deficit * 0.5 + (7.0 - s.pH) * 300.0)
            s.bicarbonate_dose = dose
            actions.append(f"NaHCO3 {dose:.0f} kg/d (pH={s.pH:.2f}, Alk={s.alkalinity:.0f})")
        else:
            s.bicarbonate_dose = 0.0

        # 2. Feed rate adjustment (VFA / inhibitor stress)
        if vfa_alk > 0.30 or s.pH < 6.75 or inhib_idx > 0.35:
            cut = min(0.30, (vfa_alk - 0.20) * 0.8 + inhib_idx * 0.3)
            self._feed_rate = self._clamp(self._feed_rate - cut, 0.30, 1.80)
            actions.append(f"Feed cut {cut*100:.0f}% (VFA/Alk={vfa_alk:.3f})")
        elif vfa_alk < 0.12 and s.pH > 7.0 and self._feed_rate < 1.05:
            inc = min(0.08, (1.1 - self._feed_rate) * 0.5)
            self._feed_rate = self._clamp(self._feed_rate + inc, 0.30, 1.80)
            if inc > 0.01:
                actions.append(f"Feed recovery +{inc*100:.0f}%")

        # 3. Dilution (inhibitor spike mitigation)
        s.dilution_active = (s.nh3 > 200 or s.sulfide > 35 or inhib_idx > 0.50)
        if s.dilution_active:
            actions.append(f"Dilution ON (NH3={s.nh3:.0f} mg/L, H2S={s.sulfide:.1f} mg/L)")

        # 4. SRT control (sludge wasting adjustment)
        srt = self._calc_srt(s)
        if srt > 32:
            self._wasting_rate = self._clamp(self._wasting_rate + 0.15, 0.40, 2.00)
            actions.append(f"Wasting up => SRT={srt:.1f}d")
        elif srt < 18:
            self._wasting_rate = self._clamp(self._wasting_rate - 0.12, 0.40, 2.00)
            actions.append(f"Wasting down => SRT={srt:.1f}d (protect biomass)")

        # 5. C:N:P advisory
        if s.cn_ratio > 25:
            actions.append(f"C:N={s.cn_ratio:.1f} high - reduce co-substrates or add N")
        elif s.cn_ratio < 12:
            actions.append(f"C:N={s.cn_ratio:.1f} low - blend with higher-C feed stream")

        return " | ".join(actions) if actions else "Nominal — no intervention required"

    # ── Main simulation tick ──────────────────────────────────────────────────
    def tick(self, dt_seconds: float = 2.0) -> DigestorState:
        """
        Advance simulation by dt_seconds (default 2 s). Returns updated DigestorState.
        All intermediate quantities are documented with their units.
        """
        self._step += 1
        # Advance simulated hour every 30 ticks (30 * 2s = 60s real => 1 sim-hour)
        if self._step % 30 == 0:
            self._hour = (self._hour + 1) % 24

        fr  = self._feed_rate       # dimensionless multiplier
        diu = DIURNAL[self._hour]   # dimensionless diurnal factor
        s   = self.state
        g   = self._g               # Gaussian noise helper

        # Compute inhibitor index first (used in control loop and process equations)
        inhib_idx = self._inhibitor_index(s)

        # Run autonomous control (may modify feed_rate, wasting_rate, dose, dilution)
        last_action = self._autonomous_control(s, inhib_idx)
        s.auto_mode      = self._auto_mode
        s.ai_last_action = last_action
        dil = 0.93 if s.dilution_active else 1.0   # dilution reduces concentrations ~7%

        # ── Influent sludge flow [m3/day] ─────────────────────────────────
        s.influent_flow = self._clamp(
            s.influent_flow * 0.91
            + 580.0 * fr * (0.70 + 0.30 * diu) * 0.09
            + g(9),
            350, 900)

        # ── Digester temperature [deg C] ──────────────────────────────────
        # Large thermal mass (22,652 m3 concrete tanks) => slow response
        tgt_t = 36.0 * min(1.05, fr)   # boiler output tracks feed rate
        s.temperature = self._clamp(
            s.temperature * 0.987 + tgt_t * 0.013 + g(0.04),
            33.0, 40.0)

        # ── Sludge feed nutrient concentrations [mg/L] ────────────────────
        # These vary with influent wastewater composition and thickener performance.
        # Ranges calibrated for thickened municipal primary+WAS sludge (4-6% TS).
        s.sludge_cod = self._clamp(
            s.sludge_cod * 0.94 + FEED_COD_NOM * (0.85 + 0.15 * diu) * 0.06 + g(800),
            45_000, 110_000)
        s.sludge_tkn = self._clamp(
            s.sludge_tkn * 0.95 + FEED_TKN_NOM * diu * 0.05 + g(50),
            2_000, 7_000)
        s.sludge_tp = self._clamp(
            s.sludge_tp  * 0.96 + FEED_TP_NOM * diu * 0.04 + g(15),
            400, 1_800)

        # C:N:P ratios (COD:TKN:TP basis, typical municipal sludge range)
        cn  = s.sludge_cod / max(1.0, s.sludge_tkn)   # target 15-25
        cp  = s.sludge_cod / max(1.0, s.sludge_tp)    # target 50-150
        np_ = s.sludge_tkn / max(1.0, s.sludge_tp)    # target 3-7
        s.cn_ratio   = round(cn,  2)
        s.cp_ratio   = round(cp,  1)
        s.np_ratio   = round(np_, 2)
        s.cnp_status = self._cnp_status(cn, np_)

        # ── VFA [mg/L as acetic acid HAc] ────────────────────────────────
        # Produced by acidogenesis (proportional to loading); consumed by methanogens.
        # Inhibition slows methanogen consumption.
        vfa_prod = fr * 85.0 + max(0.0, (6.9 - s.pH) * 120.0)
        vfa_cons = (max(0.0, (s.pH - 6.5) / 0.8)
                    * max(0.3, (s.temperature - 33.0) / 4.0)
                    * 90.0
                    * (1.0 - inhib_idx * 0.5))
        s.vfa = self._clamp(
            s.vfa * 0.94 + (280.0 + vfa_prod - vfa_cons) * 0.06 + g(8),
            50, 2_500)

        # ── pH [-] ────────────────────────────────────────────────────────
        stress_load = max(0.0, (fr - 1.0) * 0.55)   # overloading stress
        vfa_acid    = max(0.0, (s.vfa - 300.0) * 0.0006)
        alk_dose_fx = (s.bicarbonate_dose / 3_000.0) * 80.0  # dose -> alkalinity equivalent
        alk_buf     = max(0.0, (s.alkalinity - 2_400.0) * 0.00008) + alk_dose_fx * 0.003
        ph_tgt      = 7.02 - stress_load - vfa_acid + alk_buf
        s.pH = self._clamp(
            s.pH * 0.942 + ph_tgt * 0.058 + g(0.018),
            6.2, 8.0)

        # ── Alkalinity [mg/L as CaCO3] ───────────────────────────────────
        s.alkalinity = self._clamp(
            s.alkalinity + (-stress_load * 40.0 + g(32)) + alk_dose_fx,
            1_800, 5_000)

        # ── VS loading [kg VS/day] ───────────────────────────────────────
        s.vs_loading = self._clamp(
            s.vs_loading * 0.91
            + 16_000.0 * fr * (0.82 + 0.18 * diu) * 0.09
            + g(180),
            8_000, 25_000)

        # ── Free ammonia [mg/L] via Henderson-Hasselbalch ─────────────────
        # NH3 (free) = TAN * 1/(1 + 10^(pKa - pH)), pKa(NH4+) ≈ 9.25 at 35 C
        # TAN in digester is derived from organic N mineralisation of sludge TKN.
        # Scaled from sludge TKN: ~5-10% of feed TKN becomes free in digester liquor.
        tan_liquor = s.sludge_tkn * 0.08   # ~8% of feed TKN in digester liquor (mg/L equiv.)
        free_frac  = 1.0 / (1.0 + 10.0 ** (9.25 - s.pH))
        nh3_tgt    = tan_liquor * free_frac * diu * fr
        s.nh3 = self._clamp(
            s.nh3 * 0.96 + nh3_tgt * 0.04 + g(3),
            20, 600) * dil

        # ── Total sulfide [mg/L] ──────────────────────────────────────────
        # Produced by sulfate-reducing bacteria; partially inhibited by high pH.
        s.sulfide = self._clamp(
            s.sulfide * 0.97 + (fr * 0.8 + g(0.1)) * 3.5 * 0.03 + g(1.2),
            2, 120) * dil

        # ── Heavy metals (episodic industrial discharge spikes) ───────────
        if random.random() < 0.002:   # ~1 event per 1000 ticks (~33 min at 2s)
            s.heavy_metals_idx = min(1.0, s.heavy_metals_idx + 0.15 + g(0.05))
            sev = "HIGH" if s.heavy_metals_idx > 0.4 else "MEDIUM"
            self.inhibitor_events.append(
                InhibitorEvent("heavy_metal", sev, s.heavy_metals_idx))
            self._event_counts["heavy_metal"] += 1
        s.heavy_metals_idx = self._clamp(
            s.heavy_metals_idx * 0.985 + abs(g(0.004)) * 0.01, 0, 1)

        # ── Toxic organics (CSO / industrial events) ──────────────────────
        if random.random() < 0.003:
            s.toxic_organics_idx = min(1.0, s.toxic_organics_idx + 0.12 + g(0.04))
            self.inhibitor_events.append(
                InhibitorEvent("toxic_organic", "MEDIUM", s.toxic_organics_idx))
            self._event_counts["toxic_organic"] += 1
        s.toxic_organics_idx = self._clamp(
            s.toxic_organics_idx * 0.988 + abs(g(0.003)) * 0.01, 0, 1)

        # Refresh composite inhibitor index after individual updates
        inhib_idx = self._inhibitor_index(s)
        s.inhibitor_index = round(inhib_idx, 4)

        # ── Active biomass [mg VSS/L] ─────────────────────────────────────
        # Monod-like growth minus wasting.
        # mu_max for mesophilic methanogens ≈ 0.40 d-1 (Methanosaeta at 35 C)
        # Net growth per tick = mu_net * dt_day
        mu_max = 0.40   # d-1
        mu_net = (mu_max
                  * max(0.1, (s.temperature - 33.0) / 4.0)   # temp factor (0 at 33C, 1 at 37C)
                  * max(0.1, (s.pH - 6.3) / 1.0)             # pH factor
                  * max(0.1, 1.0 - inhib_idx)                  # inhibition factor
                  - self._wasting_rate * 0.035)               # wasting decay
        dt_day = dt_seconds / 86_400.0
        s.biomass = self._clamp(
            s.biomass * (1.0 + mu_net * dt_day) + g(2),
            8_000, 55_000)

        # ── VS destruction and biogas production ──────────────────────────
        # VS destruction fraction: North River baseline ~57% in primary stage.
        # Reduced by overloading stress and inhibition.
        vs_dest_frac = (0.57
                        * max(0.4, 1.0 - stress_load * 0.28)
                        * max(0.3, 1.0 - inhib_idx * 0.6))
        vs_destroyed = s.vs_loading * vs_dest_frac   # kg VS/day

        # Biogas yield: 0.936 m3/kg VS (design basis, 15 ft3/lb VS)
        # Temperature factor: efficiency peaks at 35-37 C
        temp_fac = 0.78 + 0.22 * (s.temperature - 33.0) / 6.0
        ph_fac   = max(0.2, min(1.0, (s.pH - 6.2) / 1.0))
        biogas_tgt = vs_destroyed * GAS_YIELD * temp_fac * ph_fac   # m3/day
        s.biogas_rate = self._clamp(
            s.biogas_rate * 0.925 + biogas_tgt * 0.075 + g(75),
            4_000, 12_000)

        # Methane content [%]: municipal sludge blend 62-67%
        ch4_tgt = (64.0
                   + (s.temperature - 35.5) * 0.55
                   - max(0.0, (7.0 - s.pH) * 2.2)
                   - inhib_idx * 3.0)
        s.methane_pct = self._clamp(
            s.methane_pct * 0.965 + ch4_tgt * 0.035 + g(0.18),
            55, 72)

        # ── In-digester COD [mg/L] ────────────────────────────────────────
        # Steady-state approach: target = influent load / (volume * removal rate)
        # Influent COD load: sludge_cod * flow / 1000 [kg/day]
        # Removed via methanogenesis; residual tracked as concentration.
        # Healthy range: 8,000-18,000 mg/L (significant removal vs feed COD of ~75k mg/L)
        cod_removal_eff = 0.82 * max(0.4, temp_fac) * max(0.3, ph_fac) * max(0.2, 1.0 - inhib_idx)
        cod_in_load_kg  = s.sludge_cod * s.influent_flow / 1_000.0           # kg/day
        cod_out_load_kg = cod_in_load_kg * (1.0 - cod_removal_eff)           # kg/day (residual)
        cod_ss_mgL      = cod_out_load_kg * 1_000.0 / (PRIMARY_VOL * (s.hrt if s.hrt > 0 else 17))
        s.cod = self._clamp(
            s.cod * 0.93 + cod_ss_mgL * 0.07 + g(150),
            5_000, 22_000)

        # ── F/M ratio [g COD / g VSS / day] ──────────────────────────────
        # F = daily COD load fed to digesters [kg COD/day]
        # M = total active biomass in primary stage [kg VSS]
        # Units: (kg/day) / (kg) = day^-1, equivalent to g COD / g VSS / day
        # Healthy anaerobic F/M: 0.05-0.40; >0.5 = overloaded; <0.05 = underloaded
        s.fm_ratio = round(self._calc_fm(s), 4)

        # ── TSS [mg/L] ────────────────────────────────────────────────────
        s.tss = self._clamp(s.biomass * 1.45 + g(500), 15_000, 80_000)

        # ── Secondary digester fill level [%] ────────────────────────────
        fill_r  = (s.influent_flow / TANK_VOL_M3) * 2.3
        drain_r = 1.75 + g(0.25)   # barge-out to Wards Island for dewatering
        s.secondary_level = self._clamp(
            s.secondary_level + (fill_r - drain_r) * 0.09 + g(0.35),
            30, 95)

        # ── Aeration basin MLSS [mg/L] (upstream, step-feed activated sludge)
        s.mlss = self._clamp(
            s.mlss * 0.975 + (2_500.0 * diu / max(0.3, fr)) * 0.025 + g(28),
            1_500, 3_500)

        # ── Wiggins Gas Holder [m3] ───────────────────────────────────────
        gp = s.biogas_rate / 43_200.0   # m3 per 2-s tick (biogas_rate/day / 43200 ticks/day)
        gc = gp * 1.08                  # cogen draws slightly more than produced (buffer draw)
        self._gas_holder = self._clamp(
            self._gas_holder + (gp - gc), 80, GAS_HOLDER_MAX)

        # ── Derived process variables (calculated each tick) ──────────────
        s.olr              = round(s.vs_loading / PRIMARY_VOL, 4)    # kgVS/m3/day
        s.hrt              = round(PRIMARY_VOL / max(1.0, s.influent_flow), 1)   # days (primary)
        s.hrt_total        = round(TOTAL_VOL   / max(1.0, s.influent_flow), 1)   # days (total 8 tanks)
        s.srt              = round(self._calc_srt(s), 1)             # days
        s.vs_destroyed     = round(vs_destroyed, 0)                  # kg VS/day

        ch4_vol = s.biogas_rate * (s.methane_pct / 100.0)            # m3 CH4/day
        s.ch4_volume       = round(ch4_vol, 0)
        s.methane_yield    = round(ch4_vol / max(1.0, vs_destroyed), 4)  # m3/kgVS
        s.vfa_alk_ratio    = round(s.vfa / max(1.0, s.alkalinity), 4)
        s.microbial_stress = round(self._microbial_stress(s, inhib_idx), 3)
        s.specific_gas_yield = round(s.biogas_rate / max(1.0, vs_destroyed), 3)

        s.elec_kwh_day     = round(ch4_vol * CH4_ENERGY * ELEC_EFF, 0)
        s.heat_kwh_day     = round(ch4_vol * CH4_ENERGY * HEAT_EFF, 0)
        s.gas_holder_m3    = round(self._gas_holder, 0)
        s.gas_holder_pct   = round(self._gas_holder / GAS_HOLDER_MAX * 100.0, 1)

        s.feed_rate        = round(self._feed_rate, 3)
        s.wasting_rate     = round(self._wasting_rate, 3)
        s.timestamp        = time.time()
        s.sim_step         = self._step
        s.sim_hour         = self._hour

        return s


# ── Prediction module ─────────────────────────────────────────────────────────
def predict_next_step(history: List[Dict], n_recent: int = 15) -> Dict:
    """
    AR(1) + process-physics one-step-ahead predictor.
    Uses recent trend + mean-reversion to estimate next tick values.

    Parameters
    ----------
    history : list of state dicts from DigestorState.to_dict()
    n_recent : number of most-recent samples used for trend estimation

    Returns
    -------
    dict with predicted values, risk levels per parameter, recommended actions.
    """
    if len(history) < 3:
        return {"error": "Insufficient history — need at least 3 samples"}

    recent = history[-n_recent:]

    def _pv(key: str) -> float:
        vals = [r[key] for r in recent if key in r and r[key] is not None]
        if not vals:
            return 0.0
        if len(vals) < 2:
            return vals[0]
        trend = (vals[-1] - vals[0]) / len(vals)
        mean  = sum(vals) / len(vals)
        # AR(1): last value + damped trend + mean reversion
        return vals[-1] + trend * 0.55 + (mean - vals[-1]) * 0.14

    n_biogas  = max(4_000.0, _pv("biogas_rate"))
    n_ph      = max(6.2,     _pv("pH"))
    n_vfa_alk = max(0.0,     _pv("vfa_alk_ratio"))
    n_fm      = max(0.0,     _pv("fm_ratio"))
    n_inhib   = max(0.0,     _pv("inhibitor_index"))
    n_stress  = max(0.0,     _pv("microbial_stress"))
    n_srt     = max(5.0,     _pv("srt"))
    n_temp    = max(33.0,    _pv("temperature"))
    n_cn      = max(5.0,     _pv("cn_ratio"))

    def _risk_hi(v, med, hi):      # "bad" = above threshold
        return "HIGH" if v >= hi else "MEDIUM" if v >= med else "LOW"
    def _risk_lo(v, med, crit):    # "bad" = below threshold
        return "HIGH" if v < crit else "MEDIUM" if v < med else "LOW"

    risks = {
        "biogas":    _risk_lo(n_biogas,  7_000, 5_500),
        "ph":        _risk_lo(n_ph,      6.9,   6.6),
        "vfa_alk":   _risk_hi(n_vfa_alk, 0.20,  0.30),
        "fm":        _risk_hi(n_fm,      0.50,  0.80),
        "inhibitor": _risk_hi(n_inhib,   0.25,  0.45),
        "stress":    _risk_hi(n_stress,  0.30,  0.50),
        "srt":       _risk_lo(n_srt,     18,    15),
        "temp":      _risk_lo(n_temp,    35.0,  34.5),
    }

    actions: List[Dict[str, str]] = []

    if risks["vfa_alk"] != "LOW":
        actions.append({
            "cat": "VFA/pH",
            "sev": risks["vfa_alk"],
            "msg": ("VFA/Alk ratio trending high — predictive alkalinity dosing initiated. "
                    "Recommend 10-15% feed reduction to reduce organic acid accumulation."),
        })
    if risks["ph"] != "LOW":
        dose = "800" if n_ph < 6.8 else "400"
        actions.append({
            "cat": "pH",
            "sev": risks["ph"],
            "msg": (f"pH {n_ph:.2f} trending toward acidification threshold. "
                    f"Auto-dose NaHCO3 ~{dose} kg/d. Target alkalinity >3,000 mg/L."),
        })
    if risks["inhibitor"] != "LOW":
        actions.append({
            "cat": "Inhibitor",
            "sev": risks["inhibitor"],
            "msg": ("Composite inhibitor index rising. "
                    "Activate dilution, reduce feed rate, assess CSO/industrial discharge events."),
        })
    if risks["stress"] != "LOW":
        actions.append({
            "cat": "Microbes",
            "sev": risks["stress"],
            "msg": ("Microbial stress index elevated — methanogen population at risk. "
                    "Reduce wasting, verify temperature 35-37°C, check C:N:P nutrient balance."),
        })
    if risks["fm"] != "LOW":
        actions.append({
            "cat": "F/M",
            "sev": risks["fm"],
            "msg": (f"F/M ratio {n_fm:.3f} g COD/g VSS/d elevated above target (<0.40). "
                    "Step down feed rate to match biomass capacity."),
        })
    if risks["srt"] == "HIGH":
        actions.append({
            "cat": "SRT",
            "sev": "HIGH",
            "msg": (f"SRT {n_srt:.1f}d critically short — washout risk for slow-growing methanogens. "
                    "Reduce sludge wasting immediately. Target SRT >15 d for mesophilic AD."),
        })
    if risks["temp"] != "LOW":
        actions.append({
            "cat": "Temperature",
            "sev": risks["temp"],
            "msg": (f"Temperature {n_temp:.1f}°C approaching low alarm. "
                    "Check boiler output, heat exchanger fouling, and digester insulation."),
        })

    if not actions:
        actions.append({
            "cat": "System",
            "sev": "LOW",
            "msg": ("All microbial health indicators nominal. "
                    "Operating within North River WRRF mesophilic design envelope."),
        })

    return {
        "biogas_next":  round(n_biogas,  0),
        "ph_next":      round(n_ph,      2),
        "vfa_alk_next": round(n_vfa_alk, 4),
        "fm_next":      round(n_fm,      3),
        "inhib_next":   round(n_inhib,   3),
        "stress_next":  round(n_stress,  3),
        "srt_next":     round(n_srt,     1),
        "temp_next":    round(n_temp,    1),
        "cn_next":      round(n_cn,      1),
        "risks":        risks,
        "actions":      actions,
        "confidence":   min(96, 50 + len(history) * 0.9),
    }
