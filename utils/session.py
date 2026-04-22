"""
SuperSCADA — Streamlit Session State Manager
============================================
Manages the singleton engine and history across Streamlit reruns.
Adds sys.path fix so imports work on Streamlit Cloud.
"""

import sys
import os
import time
from datetime import datetime, timezone, timedelta
from collections import deque

# Eastern Daylight Time = UTC-4 (EDT active April–November)
_EDT = timezone(timedelta(hours=-4))

def _now_edt() -> str:
    """Return current time in Eastern Daylight Time HH:MM:SS."""
    return datetime.now(_EDT).strftime('%H:%M:%S')
from typing import Optional, Dict, List, Any

import streamlit as st

# ── Path fix: ensure project root is on sys.path (Streamlit Cloud safe) ───────
_here = os.path.dirname(os.path.abspath(__file__))         # .../utils/
_root = os.path.dirname(_here)                             # project root
if _root not in sys.path:
    sys.path.insert(0, _root)

from utils.process_model import NorthRiverModel, DigestorState, predict_next_step

# ── Constants ─────────────────────────────────────────────────────────────────
HISTORY_MAX  = 180    # rolling buffer size (~6 min at 2 s)
REFRESH_SEC  = 2.0

ALARM_RULES = [
    # (state_key, label, lo_alarm, hi_alarm, level)
    ("pH",              "pH",             6.5,  7.8,   "CRITICAL"),
    ("vfa",             "VFA",            0,    800,   "WARNING"),
    ("methane_pct",     "Methane %",      60,   70,    "WARNING"),
    ("temperature",     "Temperature",    34,   39,    "WARNING"),
    ("nh3",             "Free NH3",       0,    200,   "WARNING"),
    ("sulfide",         "Sulfide",        0,    35,    "WARNING"),
    ("srt",             "SRT",            20,   60,    "WARNING"),
    ("hrt",             "Primary HRT",    25,   55,    "WARNING"),
    ("inhibitor_index", "Inhibitor Idx",  0,    0.45,  "WARNING"),
    ("biogas_rate",     "Biogas",         5000, 11500, "WARNING"),
    ("vfa_alk_ratio",   "VFA/Alk",        0,    0.30,  "WARNING"),
]


# ── Engine singleton ──────────────────────────────────────────────────────────
def get_engine() -> NorthRiverModel:
    if "engine" not in st.session_state:
        st.session_state.engine = NorthRiverModel()
    return st.session_state.engine


def get_history() -> deque:
    if "history" not in st.session_state:
        st.session_state.history = deque(maxlen=HISTORY_MAX)
    return st.session_state.history


def get_alarms() -> List[Dict]:
    if "alarms" not in st.session_state:
        st.session_state.alarms = []
    return st.session_state.alarms


def _get_alarm_state() -> Dict:
    if "alarm_state" not in st.session_state:
        st.session_state.alarm_state = {}
    return st.session_state.alarm_state


def get_prediction() -> Optional[Dict]:
    return st.session_state.get("prediction", None)


# ── Tick ──────────────────────────────────────────────────────────────────────
def step() -> DigestorState:
    """Advance simulation, update history + alarms, refresh prediction."""
    engine  = get_engine()
    history = get_history()
    alarms  = get_alarms()
    astate  = _get_alarm_state()

    state = engine.tick(dt_seconds=REFRESH_SEC)
    d     = state.to_dict()
    d["_ts"] = _now_edt()
    history.append(d)

    # Edge-triggered alarm evaluation
    now = _now_edt()
    for key, label, lo, hi, level in ALARM_RULES:
        val = d.get(key)
        if val is None:
            continue
        prev = astate.get(key, "ok")
        if val < lo and prev != "lo":
            alarms.insert(0, {"msg": f"{label} LOW: {val:.2f}", "level": "CRITICAL", "time": now, "cat": label})
            astate[key] = "lo"
        elif val > hi and prev != "hi":
            alarms.insert(0, {"msg": f"{label} HIGH: {val:.2f}", "level": level, "time": now, "cat": label})
            astate[key] = "hi"
        elif lo <= val <= hi:
            astate[key] = "ok"

    del alarms[60:]  # cap log

    # Refresh prediction every 5 ticks
    if len(history) >= 5 and engine._step % 5 == 0:
        st.session_state.prediction = predict_next_step(list(history))

    st.session_state.alarm_state = astate
    st.session_state.alarms      = alarms
    return state


# ── Pause / auto helpers ──────────────────────────────────────────────────────
def is_paused() -> bool:
    return st.session_state.get("paused", False)

def toggle_pause() -> None:
    st.session_state.paused = not st.session_state.get("paused", False)

def is_auto() -> bool:
    return st.session_state.get("auto_mode", True)

def toggle_auto() -> None:
    new_val = not st.session_state.get("auto_mode", True)
    st.session_state.auto_mode = new_val
    get_engine().set_auto_mode(new_val)
