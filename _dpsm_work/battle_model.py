# -*- coding: utf-8 -*-
"""
DpsMeter Offline Battle Modeler: L1 Counterfactual Optimizer + L2 Monte Carlo Simulator.

Combines deterministic reverse-engineered damage/healing formulas, dumped masterdata
(artifact / engraving / engraving_ability / engraving_mutate / equipment / battle_define),
and live v1.7.63 telemetry (events[].calc, actors[].profile, hpTrace, shieldTrace,
skillTimeline) into two offline modeling engines:
  - L1 (Counterfactual Replay & Full-Pool Gear Optimizer): holds a battle's observed
    hit/heal timeline fixed, strips equipped gear from live stats to recover the exact
    unit chassis, and evaluates candidate Artifact + Main Engraving + Mutate Substat
    loadouts (enforcing isUnique, non-stacking clauses, and vanguard restrictions).
  - L2 (Discrete-Event Monte Carlo Simulator): runs N stochastic trials at 0.1s (3-frame)
    or 1/30s resolution with per-unit Common Random Number (CRN) streams over skill CDs,
    evasion, blindness, crit, freeze, time-stop, instant-death, revives, comeback timers,
    damage substitution (1060), and arena heal-reversal windows.

Strictly offline (ZERO network I/O, ZERO game process interaction).
Stdout is ASCII-only (Windows GBK safe); Markdown and JSON reports are UTF-8.

USAGE:
    python _dpsm_work/battle_model.py --latest --runs 2000
    python _dpsm_work/battle_model.py --latest --unit "ヒメリナ・ラリッサ" --runs 3000
    python _dpsm_work/battle_model.py --latest --unit "T.O.W.E.R.typeR" --lock-artifacts
    python _dpsm_work/battle_model.py --battle <path_or_id> --whatif recipe.json --runs 5000
    python _dpsm_work/battle_model.py --selftest
"""

import argparse
import bisect
import collections
import copy
import glob
import json
import math
import os
import random
import re
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
REPO = os.path.dirname(ROOT)
EXPORTS_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "exports")
MASTERDATA_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "masterdata")
MODELS_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "models")
DEFAULT_INVENTORY_PATH = os.path.join(REPO, "BepInEx", "config", "dpsmeter_inventory.local.json")

from dpsm_core import (
    CONFIDENCE_BADGE as _CONFIDENCE_BADGE,
    DiagnosticItem,
    compute_heal_reversal_net as _compute_heal_reversal_net,
    fmt_num as _fmt_num,
    fmt_signed as _fmt_signed,
    format_reversal_net_summary as _format_reversal_net_summary,
    gate_recommendations as _gate_recommendations,
    is_auto_over_skill as _core_is_auto_over_skill,
    read_master_rows as _core_read_master_rows,
    render_diagnostics_markdown as _render_diagnostics_markdown,
    summarize_diagnostics as _summarize_diagnostics,
    wilson_ci95 as _wilson_ci95,
)


# ---------------------------------------------------------------------------
# 1. Effect Specification & Masterdata Catalog
# ---------------------------------------------------------------------------

STATIC_PANEL_KEYS = frozenset({
    "hp_pct", "atk_pct", "def_pct", "mdef_pct", "crit_rate", "crit_dmg",
    "pen", "heal_rate", "evasion", "aspd_pct", "move_pct",
    "main_eng_hp_pct", "main_eng_atk_pct", "main_eng_def_pct",
    "main_eng_mdef_pct", "main_eng_aspd",
})

STATIC_PANEL_TIDS = frozenset({1, 6, 11, 16, 21, 26, 78, 80, 86, 88, 89, 90})

# Supported runtime atomic cond predicates on 神器 / 刻印 (audited by model_audit B5)
SUPPORTED_GEAR_CONDS = frozenset({
    "HpRate", "IsVanguard", "IsRearguard", "Faction", "GiveTalent",
    "ExistenceTime", "IsAutoSkill1Activated", "IsOverSkillActivated",
    "PrivateGeneralCounter", "Frozen",
})

# Explicit registry of masterdata talents tracked as tag/skipped rather than direct DPS math
KNOWN_UNMODELED_TALENTS = {
    (54, 1012): "incarnation_summon_tracked_as_tag_only",
    (90, 1012): "incarnation_summon_tracked_as_tag_only",
    (10060, 1012): "incarnation_summon_tracked_as_tag_only",
    (81, 6, 18): "on_kill_stacking_skipped_in_baseline",
}


def _empty_effect():
    return {
        "hp_pct": 0.0,            # In-battle %HP (artifacts/passives)
        "main_eng_hp_pct": 0.0,   # Out-of-battle main engraving %HP (【活力】/【強獣】: multiplies in-battle %HP)
        "atk_pct": 0.0,           # In-battle %ATK (artifacts/skills: additive with in-battle Rate+%)
        "main_eng_atk_pct": 0.0,  # Out-of-battle main engraving %ATK (【破壊】/【強獣】/【蝶舞】: multiplies in-battle Rate+%)
        "aura_water_hp_pct": 0.0, # Team-wide Water ally %HP aura (e.g. 水神クタアト, applies regardless of carrier element)
        "aura_water_atk_pct": 0.0,# Team-wide Water ally %ATK aura (e.g. 水神クタアト, applies regardless of carrier element)
        "aura_all_atk_pct": 0.0,  # Team-wide ALL ally %ATK aura (e.g. クトゥルフの邪神像 id=10060 +10%)
        "aura_van_periodic_heals": [], # Team-wide vanguard periodic heals [(interval_s, maxhp_pct)] (e.g. 色あせた光輪 10s 2%)
        "def_pct": 0.0,
        "main_eng_def_pct": 0.0,
        "mdef_pct": 0.0,
        "main_eng_mdef_pct": 0.0,
        "aspd_pct": 0.0,
        "main_eng_aspd": 0.0,     # 【撃速】の刻印 (+30%): stacks without conflict with potential & in-battle ASPD
        "inbattle_aspd_max": 0.0, # Highest in-battle ASPD source (artifacts/skills/mutates take max only, never stack)
        "aspd_nostack": {},       # legacy alias kept for compat
        "move_pct": 0.0,
        "crit_rate": 0.0,
        "crit_dmg": 0.0,
        "oncrit_1s_cdmg": 0.0,    # Dynamic 1s on-crit critDmg proc (e.g. バルザイの偃月刀 id=10120: +5% for 1s after crit)
        "pen": 0.0,
        "heal_rate": 0.0,
        "evasion": 0.0,
        "os_first_cd_pct": 0.0,
        "os_atk_pct": 0.0,
        "low50_def_pct": 0.0,
        "def_to_atk_pct": 0.0,
        "mdef_to_atk_pct": 0.0,
        "hp_to_atk_pct": 0.0,
        "as1_crit_3s": 0.0,
        "os_crit_3s": 0.0,
        "os_aspd_5s": 0.0,
        "os_team_aspd_10s": 0.0,
        "os_team_move_10s": 0.0,
        "dealt_all": [],          # list of multiplicative percentages e.g. [20, 5] -> *1.20*1.05
        "dealt_phys": [],
        "dealt_mag": [],
        "dealt_hp80_van": [],
        "dealt_status": [],       # list of (status_name, pct)
        "block_enemy_vuln": [],
        "onhit_pdef_shred": 0.0,
        "onhit_mdef_shred": 0.0,
        "onhit_pdef_shred_events": [], # list of (shred_pct, duration_s)
        "onhit_mdef_shred_events": [], # list of (shred_pct, duration_s)
        "bonus_pen_atk_pct": 0.0, # #16: +10% per copy
        "as1_bonus_phys_pct": 0.0,
        "as1_bonus_mag_pct": 0.0,
        "onhit_stun": 0.0,
        "taken_all_red": [],      # list of reduction % e.g. [9] -> *0.91
        "taken_phys_red": [],
        "taken_mag_red": [],
        "taken_hp50_van_red": [],
        "taken_hp20_van_red": [],
        "os_invuln_3s": False,
        "revives": [],            # list of revive hp%
        "comeback_short_pct": 0.0,
        "periodic_heals": [],     # list of (interval_s, maxhp_pct)
        "os_regen_3s_pct": 0.0,
        "start_barrier_nostack": {},
        "resist_all_9": 0.0,
        "resist_burn": 0.0,
        "incarnation_ids": [],    # list of tid=1012 incarnation summon IDs (e.g. 34001/34002/34003)
        "unique_series": set(),   # set of seriesIds with isUnique / チーム内に一つまで
    }


def _merge_effects(eff_list):
    out = _empty_effect()
    for e in eff_list:
        if not e:
            continue
        for k in (
            "hp_pct", "atk_pct", "def_pct", "mdef_pct", "aspd_pct", "move_pct",
            "crit_rate", "crit_dmg", "pen", "heal_rate", "evasion",
            "os_first_cd_pct", "os_atk_pct", "low50_def_pct",
            "def_to_atk_pct", "mdef_to_atk_pct", "hp_to_atk_pct",
            "as1_crit_3s", "os_crit_3s",
            "onhit_pdef_shred", "onhit_mdef_shred",
            "bonus_pen_atk_pct", "as1_bonus_phys_pct", "as1_bonus_mag_pct",
            "onhit_stun", "comeback_short_pct", "os_regen_3s_pct",
            "resist_all_9", "resist_burn",
        ):
            out[k] += e[k]
        # In-battle ASPD buffs, 【撃速】, team-unique auras, and out-of-battle main-engraving % stats take max (never stack)
        for mk in (
            "main_eng_hp_pct", "main_eng_atk_pct", "main_eng_def_pct", "main_eng_mdef_pct",
            "main_eng_aspd", "inbattle_aspd_max", "os_aspd_5s", "os_team_aspd_10s", "os_team_move_10s",
            "aura_water_hp_pct", "aura_water_atk_pct", "aura_all_atk_pct", "oncrit_1s_cdmg",
        ):
            if e.get(mk, 0.0) > out[mk]:
                out[mk] = e[mk]
        for nk, nv in e["aspd_nostack"].items():
            out["aspd_nostack"][nk] = max(out["aspd_nostack"].get(nk, 0.0), nv)
        for nk, nv in e["start_barrier_nostack"].items():
            out["start_barrier_nostack"][nk] = max(out["start_barrier_nostack"].get(nk, 0.0), nv)
        for lk in (
            "dealt_all", "dealt_phys", "dealt_mag", "dealt_hp80_van",
            "dealt_status", "block_enemy_vuln",
            "taken_all_red", "taken_phys_red", "taken_mag_red",
            "taken_hp50_van_red", "taken_hp20_van_red",
            "revives", "periodic_heals", "aura_van_periodic_heals",
            "onhit_pdef_shred_events", "onhit_mdef_shred_events",
            "incarnation_ids",
        ):
            out[lk].extend(e.get(lk) or ())
        if e.get("unique_series"):
            out["unique_series"].update(e["unique_series"])
        if e["os_invuln_3s"]:
            out["os_invuln_3s"] = True
    return out


def _total_aspd_pct(eff):
    return eff["main_eng_aspd"] + max(eff["inbattle_aspd_max"], eff["aspd_pct"])


def _total_start_barrier_pct(eff):
    return sum(eff["start_barrier_nostack"].values())


class ModelCatalog:
    def __init__(self, master_dir):
        self.master_dir = master_dir
        self.artifacts_by_id = {}
        self.artifacts_by_name = {}
        self.top_artifacts = []       # max-grade per seriesId
        self.engravings = {}          # id -> row
        self.engravings_by_name = {}
        self.engraving_abilities = {} # id -> row
        self.mutates = {}             # id -> row
        self.mutates_by_text = {}
        self.quests = {}
        self.over_skills = {}         # id -> row
        self.over_skills_by_name = {} # name -> row
        self.jobs_by_name = {}        # job name -> row (for attackInterval frames @ 30fps)
        self.crit_limit_default = 50
        self._load()

    def _read_rows(self, name):
        return _core_read_master_rows(self.master_dir, name)

    def _load(self):
        for r in self._read_rows("battle_define"):
            if r.get("define") == "Parameter_CriticalRateLimit":
                try:
                    self.crit_limit_default = int(r.get("value") or 50)
                except ValueError:
                    pass
        for r in self._read_rows("quest"):
            if isinstance(r.get("id"), int):
                self.quests[r["id"]] = r
        for r in self._read_rows("over_skill"):
            if isinstance(r.get("id"), int):
                self.over_skills[r["id"]] = r
            nm = (r.get("name") or "").strip()
            if nm and nm not in self.over_skills_by_name:
                self.over_skills_by_name[nm] = r
        for r in self._read_rows("job"):
            nm = (r.get("name") or "").strip()
            if nm and nm not in self.jobs_by_name:
                self.jobs_by_name[nm] = r
        by_series = collections.defaultdict(list)
        for r in self._read_rows("artifact"):
            aid = r.get("id")
            if isinstance(aid, int):
                self.artifacts_by_id[aid] = r
                sid = r.get("seriesId", aid)
                by_series[sid].append(r)
        for sid, group in sorted(by_series.items()):
            best = max(group, key=lambda x: (x.get("grade", 0), x.get("id", 0)))
            self.top_artifacts.append(best)
            nm = (best.get("name") or "").strip()
            if nm:
                self.artifacts_by_name[nm] = best
        for r in self.artifacts_by_id.values():
            nm = (r.get("name") or "").strip()
            if nm and nm not in self.artifacts_by_name:
                self.artifacts_by_name[nm] = r

        for r in self._read_rows("engraving"):
            ab_id = r.get("abilityId") or r.get("id")
            if isinstance(ab_id, int):
                self.engravings[ab_id] = r
                nm = (r.get("name") or "").strip()
                if nm:
                    self.engravings_by_name[nm] = ab_id
        for r in self._read_rows("engraving_ability"):
            if isinstance(r.get("id"), int):
                self.engraving_abilities[r["id"]] = r
        for r in self._read_rows("engraving_mutate"):
            mid = r.get("id")
            if isinstance(mid, int):
                self.mutates[mid] = r
                txt = " ".join(str(r.get("text") or "").split())
                if txt:
                    self.mutates_by_text[txt] = mid

    def is_auto_over_skill(self, skill_id=None, skill_name="", desc=""):
        return _core_is_auto_over_skill(self.over_skills, self.over_skills_by_name, skill_id, skill_name, desc)

    def get_job_attack_wait_sec(self, job_name=""):
        """Return fixed inter-attack wait duration (attackInterval / 30.0s, unscaled by ASPD).

        Disassembled from Character.ActUpdateParamBuff / Character.UpdateActionState:
        m_attackInterval (10 frames = 0.3333s for all playable jobs) counts up ONLY while
        m_actionState != Attacking(4) and is NOT scaled by m_attackSpeed.
        """
        row = self.jobs_by_name.get(str(job_name or "").strip())
        if row is not None:
            try:
                iv_f = int(row.get("attackInterval") or 10)
                if iv_f > 0:
                    return iv_f / 30.0
            except (TypeError, ValueError):
                pass
        return 10.0 / 30.0

    def is_main_engraving_ab(self, ab):
        if not isinstance(ab, dict):
            return False
        name = (ab.get("name") or "").strip()
        ab_id = ab.get("id")
        if name.endswith("の刻印"):
            return True
        if ab_id in self.engravings and name and name == (self.engravings[ab_id].get("name") or "").strip():
            return True
        norm = " ".join(name.split())
        if norm in self.mutates_by_text:
            return False
        tals = ab.get("talents") or []
        if tals and all(str(t.get("timing") or "") in ("Status", "26") for t in tals):
            return True
        return False

    def infer_main_engraving_level(self, ab):
        ab_id = ab.get("id")
        raw_lv = ab.get("level") or 1
        tals = ab.get("talents") or []
        p0 = None
        if tals and isinstance(tals[0].get("p"), list) and tals[0]["p"]:
            p0 = tals[0]["p"][0]
        ea = self.engraving_abilities.get(ab_id)
        if ea and ea.get("entries"):
            if p0 is not None:
                for idx, ent in enumerate(ea["entries"]):
                    et = ent.get("talents") or []
                    if et and et[0].get("param") and et[0]["param"][0][0] == p0:
                        return ent.get("level") or (idx + 1)
            idx = max(0, min(len(ea["entries"]) - 1, raw_lv - 1))
            return ea["entries"][idx].get("level") or (idx + 1)
        return raw_lv

    def main_engraving_effect(self, eng_id, level, unit_ctx=None):
        eff = _empty_effect()
        ea = self.engraving_abilities.get(eng_id)
        if not ea or not ea.get("entries"):
            return eff
        entries = ea["entries"]
        idx = max(0, min(len(entries) - 1, (level or 5) - 1))
        ent = entries[idx]
        txt = str(ent.get("text") or "")
        nostack = "重複しない" in txt
        for t in ent.get("talents") or []:
            tid = t.get("talentId")
            val = float(t["param"][0][0]) if (t.get("param") and t["param"][0]) else 0.0
            if tid == 1:
                eff["main_eng_hp_pct"] = max(eff["main_eng_hp_pct"], val)
            elif tid == 6:
                eff["main_eng_atk_pct"] = max(eff["main_eng_atk_pct"], val)
            elif tid == 11:
                eff["main_eng_def_pct"] = max(eff["main_eng_def_pct"], val)
            elif tid == 16:
                eff["main_eng_mdef_pct"] = max(eff["main_eng_mdef_pct"], val)
            elif tid == 21:
                eff["move_pct"] += val
            elif tid == 26:
                eff["main_eng_aspd"] = max(eff["main_eng_aspd"], val)
                if nostack:
                    eff["aspd_nostack"][f"eng_{eng_id}"] = val
            elif tid == 78:
                eff["crit_rate"] += val
            elif tid == 80:
                eff["crit_dmg"] += val
            elif tid == 86:
                eff["pen"] += val
            elif tid == 88:
                eff["heal_rate"] += val
            elif tid == 90:
                eff["evasion"] += val
        return eff

    def mutate_effect(self, mut_id, unit_ctx=None):
        eff = _empty_effect()
        r = self.mutates.get(mut_id)
        if not r:
            return eff
        pos = int((unit_ctx or {}).get("position") or 0)
        is_van = (pos == 1)
        if r.get("conditionCategory") == 1 and not is_van:
            return eff
        if mut_id == 1:
            eff["dealt_mag"].append(10.0)
        elif mut_id == 2:
            eff["dealt_phys"].append(10.0)
        elif mut_id == 3:
            eff["taken_mag_red"].append(15.0)
        elif mut_id == 4:
            eff["taken_phys_red"].append(15.0)
        elif mut_id == 5:
            eff["taken_hp20_van_red"].append(40.0)
        elif mut_id == 6:
            eff["dealt_hp80_van"].append(20.0)
        elif mut_id == 7:
            eff["os_invuln_3s"] = True
        elif mut_id == 8:
            eff["os_team_aspd_10s"] += 5.0
        elif mut_id == 9:
            eff["os_team_move_10s"] = max(eff["os_team_move_10s"], 30.0)
        elif mut_id == 10:
            eff["as1_bonus_phys_pct"] += 20.0
        elif mut_id == 11:
            eff["as1_bonus_mag_pct"] += 20.0
        elif mut_id == 12:
            eff["as1_crit_3s"] += 50.0
        elif mut_id == 13:
            eff["os_crit_3s"] += 50.0
        elif mut_id == 14:
            eff["os_aspd_5s"] += 30.0
        elif mut_id == 15:
            eff["onhit_stun"] += 3.0
        elif mut_id == 16:
            eff["bonus_pen_atk_pct"] += 10.0
        elif mut_id == 17:
            eff["os_first_cd_pct"] += 10.0
        elif mut_id == 18:
            eff["onhit_pdef_shred_events"].append((5.0, 5.0))
        elif mut_id == 19:
            eff["onhit_mdef_shred_events"].append((5.0, 5.0))
        elif mut_id == 20:
            eff["os_regen_3s_pct"] += 2.0
        elif mut_id == 21:
            eff["comeback_short_pct"] += 50.0
        elif mut_id in (22, 27):
            # Known on-kill mutates (move speed on kill / +10 flat ATK on kill): skipped in PvP baseline
            pass
        elif mut_id == 23:
            eff["def_to_atk_pct"] += 50.0
        elif mut_id == 24:
            eff["mdef_to_atk_pct"] += 50.0
        elif mut_id == 25:
            eff["hp_to_atk_pct"] += 2.0
        elif mut_id == 26:
            if is_van:
                eff["block_enemy_vuln"].append(10.0)
        elif mut_id == 28:
            if is_van:
                eff["revives"].append(30.0)
        else:
            # Generic fallback for synthetic/future mutates (guard timing & vanguard clause)
            txt = str(r.get("text") or "")
            if ("前衛のみ" in txt or "前衛が装備時" in txt) and not is_van:
                return eff
            for t in r.get("talents") or []:
                tid = t.get("talentId")
                timing = t.get("timing")
                if timing not in (1, 2, 3, None):
                    continue
                val = float(t["param"][0][0]) if (t.get("param") and t["param"][0]) else 0.0
                if abs(val) >= 9000.0:
                    continue
                if tid == 1005:
                    eff["dealt_all"].append(val)
                elif tid == 1006:
                    eff["taken_all_red"].append(val)
        return eff

    def artifact_effect(self, art_id, unit_ctx=None, runtime_ab=None):
        eff = _empty_effect()
        r = self.artifacts_by_id.get(art_id)
        # Fail-closed on missing position: only explicit pos==1 is vanguard, pos==2 is rearguard
        pos = int((unit_ctx or {}).get("position") or 0)
        is_van = (pos == 1)
        is_rear = (pos == 2)
        faction_id = int((unit_ctx or {}).get("factionId") or 0)

        if not r:
            # Fallback to runtime ability talents (e.g. uncataloged new artifacts / synthetic selftest fixtures)
            if runtime_ab:
                for t in runtime_ab.get("talents") or []:
                    tid = t.get("type")
                    raw_p = t.get("p") or [0]
                    try:
                        pv = float(raw_p[0])
                    except (TypeError, ValueError, IndexError):
                        continue
                    if abs(pv) >= 9000.0:
                        continue  # Guard sentinel params such as p=[99999]
                    cond = str(t.get("cond") or "")
                    timing = str(t.get("timing") or "Passive")
                    if "Faction(1)" in cond and faction_id != 1:
                        continue
                    if "IsVanguard(1)" in cond and not is_van:
                        continue
                    if "IsRearguard(1)" in cond and not is_rear:
                        continue
                    if any(tok in cond for tok in (
                        "HpRate(", "GiveTalent(", "IsOverSkillActivated(", "IsAutoSkill1Activated("
                    )):
                        continue
                    if tid in STATIC_PANEL_TIDS and timing not in ("Passive", "Status", "1", "26"):
                        continue
                    if tid == 1005:
                        if "Frozen" in cond:
                            eff["dealt_status"].append(("凍結", pv))
                        else:
                            eff["dealt_all"].append(pv)
                    elif tid == 1006:
                        eff["taken_all_red"].append(pv)
                    elif tid == 6:
                        eff["atk_pct"] += pv
                    elif tid == 1:
                        eff["hp_pct"] += pv
                    elif tid == 86:
                        eff["pen"] += pv
            return eff

        txt = " ".join(str(r.get("text") or "").split())
        series = r.get("seriesId", art_id)
        nostack = "重複しない" in txt
        if r.get("isUnique") or "チーム内に一つまで" in txt:
            eff["unique_series"].add(series)

        # Series-exact handling for multi-clause conditional artifacts, backed by talent params
        tals = r.get("talents") or []
        p_by_tid = collections.defaultdict(list)
        for t in tals:
            val = float(t["param"][0][0]) if (t.get("param") and t["param"][0]) else 0.0
            p_by_tid[t.get("talentId")].append((val, t))

        # Track incarnation summons (tid=1012: クトゥルフ/ハスター/ダゴン) gated by vanguard/rearguard clause
        if p_by_tid.get(1012):
            inc_ok = True
            if "前衛が装備時" in txt:
                inc_ok = is_van
            elif "後衛が装備時" in txt:
                inc_ok = is_rear
            if inc_ok:
                for v, _ in p_by_tid.get(1012, []):
                    if v > 0:
                        eff["incarnation_ids"].append(int(round(v)))

        # Status conditions in text (poison / burn / freeze)
        if "凍結状態の敵" in txt:
            for v, _ in p_by_tid.get(1005, []):
                eff["dealt_status"].append(("凍結", v))
            return eff
        if "火傷状態の敵" in txt and "毒" not in txt:
            for v, _ in p_by_tid.get(6, []):
                eff["atk_pct"] += v
            for v, _ in p_by_tid.get(1005, []):
                eff["dealt_status"].append(("火傷", v))
            eff["resist_burn"] += sum(v for v, _ in p_by_tid.get(414, []))
            return eff
        if "毒と火傷状態の敵" in txt:
            for v, _ in p_by_tid.get(26, []):
                eff["inbattle_aspd_max"] = max(eff["inbattle_aspd_max"], v)
                eff["aspd_nostack"][f"art_s{series}"] = v
            vals = [v for v, _ in p_by_tid.get(1005, [])]
            if len(vals) >= 2:
                eff["dealt_status"].append(("毒", vals[0]))
                eff["dealt_status"].append(("火傷", vals[1]))
            return eff
        if "毒状態の敵" in txt:
            for v, _ in p_by_tid.get(6, []):
                eff["atk_pct"] += v
            for v, _ in p_by_tid.get(1005, []):
                eff["dealt_status"].append(("毒", v))
            return eff

        # Specific conditional series
        if "オーバースキル発動中" in txt:
            vals = [v for v, _ in p_by_tid.get(6, [])]
            if len(vals) == 2:
                eff["atk_pct"] += vals[0]
                eff["os_atk_pct"] += vals[1]
            elif len(vals) == 1:
                eff["os_atk_pct"] += vals[0]
            return eff

        if "腐食の毒薬" in (r.get("name") or "") or ("回復率-" in txt and "80%以上" in txt):
            for v, _ in p_by_tid.get(89, []):
                eff["heal_rate"] -= v
            dvals = [v for v, _ in p_by_tid.get(1005, [])]
            if is_van:
                if len(dvals) >= 1:
                    eff["dealt_all"].append(dvals[0])
                if len(dvals) >= 2:
                    eff["dealt_hp80_van"].append(dvals[1])
            return eff

        if "夢のクリスタライザー" in (r.get("name") or "") or ("即復活" in txt and "50%以下" in txt):
            if is_van:
                for v, _ in p_by_tid.get(1041, []):
                    eff["revives"].append(v)
                for v, _ in p_by_tid.get(1006, []):
                    eff["taken_hp50_van_red"].append(v)
            return eff

        if "バルザイの偃月刀" in (r.get("name") or ""):
            for v, _ in p_by_tid.get(78, []):
                eff["crit_rate"] += v
            cvals = [v for v, _ in p_by_tid.get(80, [])]
            if cvals:
                eff["crit_dmg"] += cvals[0]
                if len(cvals) > 1:
                    eff["oncrit_1s_cdmg"] = max(eff["oncrit_1s_cdmg"], cvals[1])
            return eff

        if "水神クタアト" in (r.get("name") or ""):
            # Team-unique aura: grants +4/7/10% HP & ATK to ALL Water (attrId==3) allies regardless of wearer's element
            for v, _ in p_by_tid.get(1, []):
                eff["aura_water_hp_pct"] = max(eff["aura_water_hp_pct"], v)
            for v, _ in p_by_tid.get(6, []):
                eff["aura_water_atk_pct"] = max(eff["aura_water_atk_pct"], v)
            return eff

        if "クトゥルフの邪神像" in (r.get("name") or ""):
            # Grades 1-3: self +5/10/15% ATK; Grade 4 (id=10060): self +20% ATK + team-wide ALL allies +10% ATK aura
            vals = [v for v, _ in p_by_tid.get(6, [])]
            if vals:
                eff["atk_pct"] += vals[0]
                if len(vals) >= 2:
                    eff["aura_all_atk_pct"] = max(eff["aura_all_atk_pct"], vals[1])
            return eff

        if "ダゴンの邪神像" in (r.get("name") or ""):
            for v, _ in p_by_tid.get(78, []):
                eff["crit_rate"] += v
            # Runtime cond is Faction(1) (Rog.Domain.FactionType.Rlyeh == 1 from PlayerData.Faction),
            # NOT CharacterDataBase.Tribe (tribeId == 1 for all player units). Fail-closed when factionId==0.
            if faction_id == 1:
                for v, _ in p_by_tid.get(1005, []):
                    eff["dealt_all"].append(v)
            return eff

        if "帝国騎士の鎧" in (r.get("name") or ""):
            dvals = [v for v, _ in p_by_tid.get(11, [])]
            if dvals:
                eff["def_pct"] += dvals[0]
                if len(dvals) > 1 and is_van:
                    eff["low50_def_pct"] += dvals[1]
            return eff

        if "魔法の笛" in (r.get("name") or ""):
            for v, _ in p_by_tid.get(16, []):
                eff["mdef_pct"] += v
            if is_van:
                for v, _ in p_by_tid.get(1006, []):
                    eff["taken_mag_red"].append(v)
            return eff

        if "時蝕者の塵" in (r.get("name") or ""):
            for v, _ in p_by_tid.get(1021, []):
                eff["periodic_heals"].append((5.0, v))
            if is_van:
                for v, _ in p_by_tid.get(1006, []):
                    eff["taken_all_red"].append(v)
            return eff

        if "色あせた光輪" in (r.get("name") or ""):
            for v, _ in p_by_tid.get(1, []):
                eff["hp_pct"] += v
            hvals = [v for v, _ in p_by_tid.get(1021, [])]
            if hvals:
                eff["periodic_heals"].append((5.0, hvals[0]))
                if len(hvals) > 1:
                    # 2nd 1021 has cond=GiveTalent(1)+ExistenceTime(300) (no IsVanguard gate): heals ALL allied vanguards
                    eff["aura_van_periodic_heals"].append((10.0, hvals[1]))
            return eff

        if "水晶玉" in (r.get("name") or ""):
            if is_van and tals and len(tals[0].get("param") or []) >= 2:
                eff["start_barrier_nostack"][f"art_s{series}"] = float(tals[0]["param"][1][0])
            return eff

        # General talent loop for standard passive/combat artifacts
        van_only = ("前衛のみ" in txt)
        rear_only = ("後衛のみ" in txt)
        mag_1005 = ("魔法攻撃の与ダメージ" in txt)
        mag_1006 = ("魔法被ダメージ" in txt or "魔法攻撃の被ダメージ" in txt)
        for t in tals:
            tid = t.get("talentId")
            timing = t.get("timing")
            val = float(t["param"][0][0]) if (t.get("param") and t["param"][0]) else 0.0
            if timing == 18:
                continue  # on-kill stacking skipped in 1v1/PvP baseline unless triggered
            if tid in STATIC_PANEL_TIDS and timing not in (1, 26, None):
                continue  # Hard invariant: non-Passive talents never write into STATIC_PANEL_KEYS
            if (van_only and not is_van) or (rear_only and not is_rear):
                continue
            if tid == 1:
                eff["hp_pct"] += val
            elif tid == 6:
                eff["atk_pct"] += val
            elif tid == 11:
                eff["def_pct"] += val
            elif tid == 16:
                eff["mdef_pct"] += val
            elif tid == 17:
                dur_f = float(t["param"][1][0]) if (len(t.get("param") or []) >= 2 and t["param"][1]) else 30.0
                eff["onhit_mdef_shred_events"].append((val, max(0.1, dur_f / 30.0)))
            elif tid == 21:
                eff["move_pct"] += val
            elif tid == 26:
                eff["inbattle_aspd_max"] = max(eff["inbattle_aspd_max"], val)
                if nostack:
                    eff["aspd_nostack"][f"art_s{series}"] = val
            elif tid == 78:
                eff["crit_rate"] += val
            elif tid == 80:
                eff["crit_dmg"] += val
            elif tid == 86:
                eff["pen"] += val
            elif tid == 88:
                eff["heal_rate"] += val
            elif tid == 89:
                eff["heal_rate"] -= val
            elif tid == 90:
                eff["evasion"] += val
            elif tid == 400:
                eff["resist_all_9"] += val
            elif tid == 1005:
                if mag_1005:
                    eff["dealt_mag"].append(val)
                else:
                    eff["dealt_all"].append(val)
            elif tid == 1006:
                if mag_1006:
                    eff["taken_mag_red"].append(val)
                else:
                    eff["taken_all_red"].append(val)
        return eff


def run_masterdata_contract_audit(catalog):
    """C1.1 + C3: Differential sensitivity & static/dynamic isolation contract probe over masterdata."""
    violations = []
    if catalog is None:
        return ["catalog is None"]

    ctx_van_rlyeh = {"position": 1, "factionId": 1, "attrId": 3, "hitType": 1}
    ctx_rear_rlyeh = {"position": 2, "factionId": 1, "attrId": 3, "hitType": 1}
    ctx_pos0_rlyeh = {"position": 0, "factionId": 1, "attrId": 3, "hitType": 1}
    ctx_van_arkham = {"position": 1, "factionId": 3, "attrId": 3, "hitType": 1}
    ctx_van_f0 = {"position": 1, "factionId": 0, "attrId": 3, "hitType": 1}

    tid_to_static_key = {
        1: "hp_pct",
        6: "atk_pct",
        11: "def_pct",
        16: "mdef_pct",
        21: "move_pct",
        78: "crit_rate",
        80: "crit_dmg",
        86: "pen",
        88: "heal_rate",
        90: "evasion",
    }

    rows_to_check = list(catalog.top_artifacts or catalog.artifacts_by_id.values())
    for r in rows_to_check:
        aid = r.get("id")
        nm = str(r.get("name") or f"art#{aid}")
        txt = " ".join(str(r.get("text") or "").split())
        tals = r.get("talents") or []

        eff_van = catalog.artifact_effect(aid, ctx_van_rlyeh)
        eff_rear = catalog.artifact_effect(aid, ctx_rear_rlyeh)
        eff_pos0 = catalog.artifact_effect(aid, ctx_pos0_rlyeh)

        has_van_kw = ("前衛のみ" in txt or "前衛が装備時" in txt)
        has_rear_kw = ("後衛のみ" in txt or "後衛が装備時" in txt)
        if has_van_kw:
            if eff_van == eff_rear:
                violations.append(f"[C1.1] art#{aid}({nm}): vanguard clause produced identical effect for pos=1 vs pos=2")
            if not has_rear_kw and eff_pos0 != eff_rear:
                violations.append(f"[C1.1] art#{aid}({nm}): missing position=0 failed OPEN (must equal pos=2)")
        if has_rear_kw:
            if eff_rear == eff_van:
                violations.append(f"[C1.1] art#{aid}({nm}): rearguard clause produced identical effect for pos=2 vs pos=1")
            if not has_van_kw and eff_pos0 != eff_van:
                violations.append(f"[C1.1] art#{aid}({nm}): missing position=0 failed OPEN for rearguard clause")

        if "勢力" in txt:
            eff_f1 = catalog.artifact_effect(aid, ctx_van_rlyeh)
            eff_f2 = catalog.artifact_effect(aid, ctx_van_arkham)
            eff_f0 = catalog.artifact_effect(aid, ctx_van_f0)
            if eff_f1 == eff_f2:
                violations.append(f"[C1.1] art#{aid}({nm}): faction clause produced identical effect for factionId=1 vs 3")
            if eff_f0 != eff_f2:
                violations.append(f"[C1.1] art#{aid}({nm}): factionId=0 failed OPEN (must equal non-matching faction)")

        if any(k in txt for k in ("味方全て", "味方前衛", "味方後衛")):
            has_aura = (
                eff_van["aura_water_hp_pct"] > 0.0
                or eff_van["aura_water_atk_pct"] > 0.0
                or eff_van["aura_all_atk_pct"] > 0.0
                or bool(eff_van["aura_van_periodic_heals"])
            )
            if not has_aura:
                violations.append(f"[C1.1] art#{aid}({nm}): team aura text wrote no aura_* field")

        if r.get("isUnique") or "チーム内に一つまで" in txt:
            if not eff_van["unique_series"]:
                violations.append(f"[C1.1] art#{aid}({nm}): unique artifact did not populate unique_series")

        # C3: Static/dynamic separation invariants
        tids_present = collections.defaultdict(list)
        for t in tals:
            tid = t.get("talentId")
            timing = t.get("timing")
            val = float(t["param"][0][0]) if (t.get("param") and t["param"][0]) else 0.0
            tids_present[tid].append((timing, val))

        for tid, skey in tid_to_static_key.items():
            entries = tids_present.get(tid) or []
            if entries and all(tm not in (1, 26, None) for tm, _ in entries):
                if abs(eff_van.get(skey, 0.0)) > 1e-6:
                    violations.append(f"[C3] art#{aid}({nm}): non-Passive tid={tid} leaked into static {skey}={eff_van[skey]}")

        if "会心時1秒間" in txt and tids_present.get(80):
            tot_80 = sum(v for _, v in tids_present[80])
            if eff_van["oncrit_1s_cdmg"] <= 0.0 or eff_van["crit_dmg"] >= tot_80 - 1e-6:
                violations.append(f"[C3] art#{aid}({nm}): dynamic 1s on-crit critDmg leaked into static crit_dmg={eff_van['crit_dmg']}")
        if "オーバースキル発動中" in txt and tids_present.get(6):
            tot_6 = sum(v for _, v in tids_present[6])
            if eff_van["os_atk_pct"] <= 0.0 or eff_van["atk_pct"] >= tot_6 - 1e-6:
                violations.append(f"[C3] art#{aid}({nm}): OS-only ATK% leaked into static atk_pct={eff_van['atk_pct']}")
        if "味方全ての攻撃力" in txt and tids_present.get(6):
            tot_6 = sum(v for _, v in tids_present[6])
            if eff_van["aura_all_atk_pct"] <= 0.0 or eff_van["atk_pct"] >= tot_6 - 1e-6:
                violations.append(f"[C3] art#{aid}({nm}): team aura ATK% leaked into self static atk_pct={eff_van['atk_pct']}")
        if "現在耐久が50%以下" in txt and tids_present.get(11):
            tot_11 = sum(v for _, v in tids_present[11])
            if eff_van["low50_def_pct"] <= 0.0 or eff_van["def_pct"] >= tot_11 - 1e-6:
                violations.append(f"[C3] art#{aid}({nm}): low-HP DEF% leaked into static def_pct={eff_van['def_pct']}")
        if tids_present.get(17) and any(tm == 2 for tm, _ in tids_present[17]):
            if eff_van["onhit_mdef_shred"] != 0.0 or not eff_van["onhit_mdef_shred_events"]:
                violations.append(f"[C3] art#{aid}({nm}): on-hit shred must use dynamic onhit_mdef_shred_events, not flat onhit_mdef_shred={eff_van['onhit_mdef_shred']}")

    # Also verify engraving_mutate contract (vanguard fail-closed & static/dynamic isolation)
    empty_eff = _empty_effect()
    for mid, mr in sorted((catalog.mutates or {}).items()):
        mtxt = str(mr.get("text") or "")
        is_van_mut = (mr.get("conditionCategory") == 1) or ("前衛のみ" in mtxt)
        if is_van_mut:
            if catalog.mutate_effect(mid, ctx_rear_rlyeh) != empty_eff:
                violations.append(f"[C1.1] mut#{mid}: vanguard-only mutate leaked onto pos=2")
            if catalog.mutate_effect(mid, ctx_pos0_rlyeh) != empty_eff:
                violations.append(f"[C1.1] mut#{mid}: vanguard-only mutate failed OPEN on pos=0")
        m_eff = catalog.mutate_effect(mid, ctx_van_rlyeh)
        for sk in STATIC_PANEL_KEYS:
            if abs(m_eff.get(sk, 0.0)) > 1e-6:
                violations.append(f"[C3] mut#{mid}: dynamic mutate wrote non-zero static key {sk}={m_eff[sk]}")
        if m_eff["onhit_pdef_shred"] != 0.0 or m_eff["onhit_mdef_shred"] != 0.0:
            violations.append(f"[C3] mut#{mid}: on-hit shred wrote flat scalar instead of dynamic *_shred_events")

    return violations


# ---------------------------------------------------------------------------
# 2. Loadout Representation & Differential Stat Rebuilder
# ---------------------------------------------------------------------------

def _merge_main_engravings_max(main_effs):
    """Between two equipped main engravings, overlapping stat bonuses take the higher value (max), not sum."""
    out = _empty_effect()
    for e in main_effs:
        if not e:
            continue
        for k in (
            "hp_pct", "main_eng_hp_pct", "atk_pct", "main_eng_atk_pct",
            "def_pct", "main_eng_def_pct", "mdef_pct", "main_eng_mdef_pct",
            "aspd_pct", "main_eng_aspd", "move_pct",
            "crit_rate", "crit_dmg", "pen", "heal_rate", "evasion",
        ):
            if e[k] > out[k]:
                out[k] = e[k]
        for _, nv in e["aspd_nostack"].items():
            out["aspd_nostack"]["main_eng_aspd"] = max(out["aspd_nostack"].get("main_eng_aspd", 0.0), nv)
    return out


class Loadout:
    """Represents 0..2 artifacts + 0..2 main engravings (with Lv1..5 & 0..2 mutates each)."""
    def __init__(self, artifacts=None, engravings=None, runtime_art_objs=None):
        self.artifacts = list(artifacts or [])       # list of int artifact IDs
        self.engravings = list(engravings or [])     # list of {"id": int, "level": int, "mutates": [int, ...]}
        self.runtime_art_objs = runtime_art_objs or {}

    def combined_effect(self, catalog, unit_ctx):
        parts = []
        for aid in self.artifacts:
            parts.append(catalog.artifact_effect(aid, unit_ctx, self.runtime_art_objs.get(aid)))
        main_effs = []
        for eg in self.engravings:
            main_effs.append(catalog.main_engraving_effect(eg["id"], eg.get("level", 5), unit_ctx))
            for mid in eg.get("mutates") or []:
                parts.append(catalog.mutate_effect(mid, unit_ctx))
        if main_effs:
            parts.append(_merge_main_engravings_max(main_effs))
        return _merge_effects(parts)

    def format_label(self, catalog, compact=False):
        art_names = []
        for aid in self.artifacts:
            r = catalog.artifacts_by_id.get(aid) or self.runtime_art_objs.get(aid) or {}
            art_names.append(r.get("name") or f"神器#{aid}")
        eng_strs = []
        for eg in self.engravings:
            eid = eg["id"]
            lv = eg.get("level", 5)
            ename = ((catalog.engravings.get(eid) or {}).get("name") or f"刻印#{eid}").strip()
            if compact:
                ename = ename.replace("の刻印", "")
            mut_names = []
            for mid in eg.get("mutates") or []:
                mr = catalog.mutates.get(mid) or {}
                mt = " ".join(str(mr.get("text") or f"变异#{mid}").split())
                if compact:
                    mt = mt.replace("（前衛のみ）", "(前)")
                mut_names.append(mt)
            if mut_names:
                sep = "/" if compact else "; "
                eng_strs.append(f"{ename}Lv{lv}[{sep.join(mut_names)}]")
            else:
                eng_strs.append(f"{ename}Lv{lv}")
        a_txt = " + ".join(art_names) if art_names else "无"
        e_txt = " / ".join(eng_strs) if eng_strs else "无"
        return f"神器[{a_txt}] | 刻印[{e_txt}]"

    def to_dict(self, catalog):
        arts = []
        for aid in self.artifacts:
            r = catalog.artifacts_by_id.get(aid) or self.runtime_art_objs.get(aid) or {}
            arts.append({"id": aid, "name": r.get("name") or f"#{aid}"})
        engs = []
        for eg in self.engravings:
            eid = eg["id"]
            ename = ((catalog.engravings.get(eid) or {}).get("name") or f"#{eid}").strip()
            muts = []
            for mid in eg.get("mutates") or []:
                mr = catalog.mutates.get(mid) or {}
                muts.append({"id": mid, "text": " ".join(str(mr.get("text") or "").split())})
            engs.append({"id": eid, "name": ename, "level": eg.get("level", 5), "mutates": muts})
        return {"artifacts": arts, "engravings": engs}


def extract_actor_loadout(actor, catalog):
    arts = []
    rt_arts = {}
    engs = []
    for ab in actor.get("abilities") or []:
        sn = ab.get("slotName") or ""
        slot = ab.get("slot")
        if sn == "神器" or slot == 9:
            aid = ab.get("id")
            if isinstance(aid, int):
                arts.append(aid)
                rt_arts[aid] = ab
        elif sn == "刻印" or slot == 10:
            aid = ab.get("id")
            if catalog.is_main_engraving_ab(ab):
                lv = catalog.infer_main_engraving_level(ab)
                engs.append({"id": aid, "level": lv, "mutates": []})
            else:
                # Match mutate ID by ID or text
                mid = aid
                if mid not in catalog.mutates:
                    norm = " ".join(str(ab.get("name") or "").split())
                    mid = catalog.mutates_by_text.get(norm, aid)
                if engs:
                    engs[-1]["mutates"].append(mid)
                else:
                    engs.append({"id": 0, "level": 1, "mutates": [mid]})
    return Loadout(artifacts=arts, engravings=engs, runtime_art_objs=rt_arts)


def _extract_passive_pcts(actor):
    """Sum unconditional passive % bonuses from non-gear slots (class/passive/potential)."""
    pcts = {"hp": 0.0, "atk": 0.0, "def": 0.0, "mdef": 0.0, "aspd": 0.0}
    for ab in actor.get("abilities") or []:
        sn = ab.get("slotName") or ""
        slot = ab.get("slot")
        if sn in ("神器", "刻印") or slot in (9, 10):
            continue
        for t in ab.get("talents") or []:
            if t.get("cond"):
                continue
            tm = str(t.get("timing") or "")
            if tm not in ("Status", "Passive", "1", "26"):
                continue
            tid = t.get("type")
            pv = float((t.get("p") or [0])[0])
            if tid == 1:
                pcts["hp"] += pv
            elif tid == 6:
                pcts["atk"] += pv
            elif tid == 11:
                pcts["def"] += pv
            elif tid == 16:
                pcts["mdef"] += pv
            elif tid == 26:
                pcts["aspd"] += pv
    return pcts


def _group_non_summon_actors(data):
    """Merge duplicate non-summon actors sharing (team, name) (e.g. mid-battle re-instantiation).

    Returns list of (primary_actor, all_keys_set). Citadels (kind=='C') are kept individual.
    """
    groups = {}
    order = []
    for a in data.get("actors") or []:
        if a.get("summon"):
            continue
        k = a.get("key")
        tm = 1 if a.get("team") == 1 else 2
        nm = a.get("name") or f"#{k}"
        gkey = (tm, "C", k) if a.get("kind") == "C" else (tm, "U", nm)
        if gkey not in groups:
            groups[gkey] = []
            order.append(gkey)
        groups[gkey].append(a)

    out = []
    for gkey in order:
        lst = groups[gkey]
        primary = max(
            lst,
            key=lambda x: (
                1 if (x.get("abilities") or []) else 0,
                1 if (x.get("profile") or {}) else 0,
                float(x.get("dealt") or 0) + float(x.get("taken") or 0) + float(x.get("healingGiven") or 0),
            ),
        )
        all_keys = {x.get("key") for x in lst if x.get("key") is not None}
        # Preserve earliest valid battle-start `profile.liveStart` across duplicate rows (e.g. v1.7.68)
        p_prof = primary.get("profile") if isinstance(primary.get("profile"), dict) else {}
        p_ls = p_prof.get("liveStart")
        has_valid_p_ls = (
            isinstance(p_ls, dict)
            and float(p_ls.get("maxLife") or 0.0) > 0.0
            and float(p_ls.get("power") or 0.0) > 0.0
        )
        if not has_valid_p_ls and len(lst) > 1:
            best_ls = None
            best_t = float("inf")
            for x in lst:
                xp = x.get("profile")
                xls = xp.get("liveStart") if isinstance(xp, dict) else None
                if (
                    isinstance(xls, dict)
                    and float(xls.get("maxLife") or 0.0) > 0.0
                    and float(xls.get("power") or 0.0) > 0.0
                ):
                    xt = float(xls.get("t") if xls.get("t") is not None else 9999.0)
                    if xt < best_t:
                        best_t = xt
                        best_ls = xls
            if best_ls is not None:
                merged_prof = dict(p_prof)
                merged_prof["liveStart"] = dict(best_ls)
                primary = dict(primary)
                primary["profile"] = merged_prof
        out.append((primary, all_keys))
    return out


def _actor_keys_for(data, actor):
    """Return all actor keys belonging to the same non-summon (team, name) unit."""
    k0 = actor.get("key")
    if actor.get("summon") or actor.get("kind") == "C":
        return {k0} if k0 is not None else set()
    tm = 1 if actor.get("team") == 1 else 2
    nm = actor.get("name")
    keys = {
        a.get("key") for a in (data.get("actors") or [])
        if not a.get("summon") and a.get("kind") != "C"
        and (1 if a.get("team") == 1 else 2) == tm
        and a.get("name") == nm
        and a.get("key") is not None
    }
    if k0 is not None:
        keys.add(k0)
    return keys


def _infer_mode_hp_scale(data):
    """PvP Arena (quest=9999) applies a fixed 9.0x HP scale on top of base.life; PvE uses 1.0x."""
    if isinstance(data, dict) and data.get("quest") == 9999:
        return 9.0
    return 1.0


def _loadout_water_aura(loadout, catalog):
    hp_p = 0.0
    atk_p = 0.0
    all_atk_p = 0.0
    van_heals_by_iv = {}
    if loadout is None:
        return {
            "water_hp_pct": 0.0,
            "water_atk_pct": 0.0,
            "all_atk_pct": 0.0,
            "van_periodic_heals": [],
        }
    for aid in (loadout.artifacts or ()):
        ef = catalog.artifact_effect(aid, None)
        hp_p = max(hp_p, float(ef.get("aura_water_hp_pct") or 0.0))
        atk_p = max(atk_p, float(ef.get("aura_water_atk_pct") or 0.0))
        all_atk_p = max(all_atk_p, float(ef.get("aura_all_atk_pct") or 0.0))
        for iv, pct in (ef.get("aura_van_periodic_heals") or ()):
            van_heals_by_iv[iv] = max(van_heals_by_iv.get(iv, 0.0), float(pct))
    return {
        "water_hp_pct": hp_p,
        "water_atk_pct": atk_p,
        "all_atk_pct": all_atk_p,
        "van_periodic_heals": sorted(van_heals_by_iv.items()),
    }


def _extract_team_stat_conv_aura(team_actors):
    """Extract team-wide passive stat->ATK conversion auras (e.g. [闇惑]モネモネ AB 88: +4% HP, +100% DEF/MDEF -> ATK)."""
    hp_p = 0.0
    def_p = 0.0
    mdef_p = 0.0
    for a in (team_actors or ()):
        if not isinstance(a, dict) or a.get("kind") == "C":
            continue
        abs_list = a.get("abilities") or []
        prof = a.get("profile") or {}
        uid = prof.get("unitId") if prof else a.get("unitId")
        nm = str(a.get("name") or "")
        found_on_actor = False
        for ab in abs_list:
            if (ab.get("slotName") in ("神器", "刻印")) or (ab.get("slot") in (9, 10)):
                continue
            for t in (ab.get("talents") or ()):
                if t.get("type") != 8 or str(t.get("timing") or "") != "Passive":
                    continue
                if "GiveTalent" not in str(t.get("cond") or ""):
                    continue
                p = t.get("p") or []
                if len(p) < 3:
                    continue
                pv = float(p[0] or 0.0)
                ref = int(p[2] or 0)
                if pv <= 0.0:
                    continue
                if ref == 51:
                    hp_p = max(hp_p, pv)
                    found_on_actor = True
                elif ref == 53:
                    def_p = max(def_p, pv)
                    found_on_actor = True
                elif ref == 54:
                    mdef_p = max(mdef_p, pv)
                    found_on_actor = True
        if not abs_list and not found_on_actor and (uid == 88 or "[闇惑]モネモネ" in nm):
            # Fallback when enemy [闇惑]モネモネ abilities were GC'd before export
            hp_p = max(hp_p, 4.0)
            def_p = max(def_p, 100.0)
            mdef_p = max(mdef_p, 100.0)
    return {
        "hp_to_atk_pct": hp_p,
        "def_to_atk_pct": def_p,
        "mdef_to_atk_pct": mdef_p,
    }


def _other_team_water_aura(team_loadouts, exclude_name, catalog, team_actors=None):
    """Compute highest team artifact auras (水神クタアト Water, クトゥルフ +10% ALL ATK, 色あせた光輪 vanguard heal)
    from OTHER teammates + team-wide stat->ATK conversion auras."""
    hp_p = 0.0
    atk_p = 0.0
    all_atk_p = 0.0
    van_heals_by_iv = {}
    for uname, lo in (team_loadouts or {}).items():
        if uname == exclude_name:
            continue
        au = _loadout_water_aura(lo, catalog)
        hp_p = max(hp_p, au["water_hp_pct"])
        atk_p = max(atk_p, au["water_atk_pct"])
        all_atk_p = max(all_atk_p, au["all_atk_pct"])
        for iv, pct in (au.get("van_periodic_heals") or ()):
            van_heals_by_iv[iv] = max(van_heals_by_iv.get(iv, 0.0), float(pct))
    out = {
        "water_hp_pct": hp_p,
        "water_atk_pct": atk_p,
        "all_atk_pct": all_atk_p,
        "van_periodic_heals": sorted(van_heals_by_iv.items()),
    }
    if team_actors is not None:
        out.update(_extract_team_stat_conv_aura(team_actors))
    return out


def _effective_periodic_heals(eff, other_aura, is_van):
    """Combine unit's own periodic heals with team-wide vanguard periodic heal auras (e.g. 色あせた光輪)."""
    heals = list((eff or {}).get("periodic_heals") or ())
    if is_van:
        by_iv = {}
        for iv, pct in ((eff or {}).get("aura_van_periodic_heals") or ()):
            by_iv[iv] = max(by_iv.get(iv, 0.0), float(pct))
        for iv, pct in ((other_aura or {}).get("van_periodic_heals") or ()):
            by_iv[iv] = max(by_iv.get(iv, 0.0), float(pct))
        heals.extend(sorted(by_iv.items()))
    return heals


def _pick_clean_live(prof):
    """Prefer battle-start `profile.liveStart` snapshot (v1.7.68+, captured at t~0.5s before OS/AS1 buffs)
    over battle-end `profile.live`, falling back cleanly for older exports."""
    if not isinstance(prof, dict):
        return {}, "live"
    base_live = prof.get("live") if isinstance(prof.get("live"), dict) else {}
    ls = prof.get("liveStart")
    if isinstance(ls, dict) and float(ls.get("maxLife") or 0.0) > 0.0 and float(ls.get("power") or 0.0) > 0.0:
        merged = dict(base_live)
        merged.update(ls)
        return merged, "liveStart"
    return base_live, "live"


def extract_unit_chassis(actor, catalog, cur_loadout, events=None, actor_keys=None,
                         mode_hp_scale=1.0, other_team_aura=None):
    """Recover exact pre-gear chassis so rebuild_stats(cur_loadout) == live stats (0.00% error).

    When ``events`` is supplied, strips runtime ``calc.atkAdd`` buff/skill additions
    (e.g. ヒメリナ 30% HP->ATK or [闇惑]モネモネ 4% HP->ATK) before solving ``atk_chassis``
    so mid-buff ``profile.live.power`` snapshots never inflate ``%ATK`` sensitivity.
    Also infers ``implicit_inb_hp_pct`` from ``base.life`` vs ``live.maxLife`` so in-battle
    %HP artifacts (e.g. 黄金の蜂蜜酒 +20%) dilute additively with existing in-battle HP% buffs
    instead of multiplying ``live.maxLife`` directly.
    """
    prof = actor.get("profile") or {}
    base = prof.get("base") or {}
    live, live_src = _pick_clean_live(prof)
    pos = prof.get("position") or (1 if (actor.get("taken") or 0) > 0 else 2)
    unit_ctx = {
        "position": pos,
        "tribeId": prof.get("tribeId", 0),
        "factionId": int(prof.get("factionId") or 0),
        "attrId": prof.get("attrId", 0),
        "hitType": prof.get("hitType", 1),
    }
    passives = _extract_passive_pcts(actor)
    eff0 = cur_loadout.combined_effect(catalog, unit_ctx)
    other_aura0 = dict(other_team_aura or {})
    is_water = (unit_ctx.get("attrId") == 3)
    aura_water_hp0 = max(eff0["aura_water_hp_pct"], float(other_aura0.get("water_hp_pct", 0.0))) if is_water else 0.0
    aura_water_atk0 = max(eff0["aura_water_atk_pct"], float(other_aura0.get("water_atk_pct", 0.0))) if is_water else 0.0
    aura_all_atk0 = max(eff0["aura_all_atk_pct"], float(other_aura0.get("all_atk_pct", 0.0)))

    live_hp = float(live.get("maxLife") or base.get("life") or 100000)
    live_atk = float(live.get("power") or base.get("power") or 10000)
    live_def = float(live.get("def") or base.get("def") or 300)
    live_mdef = float(live.get("mdef") or base.get("mdef") or 300)
    live_aspd = float(live.get("atkSpeed") or base.get("atkSpeed") or 100)
    crit_limit = int(live.get("critRateLimit") or catalog.crit_limit_default or 50)
    live_crit_nocap = float(live.get("critRateNoCap", live.get("critRate", base.get("critRate", 0))))
    live_crit_dmg = float(live.get("critDmg") or base.get("critDmg") or 150)
    live_pen = float(live.get("penetration") or base.get("penetration") or 0)
    live_heal = float(live.get("healRate") if live.get("healRate") is not None else 100)
    live_eva = float(live.get("evasion") or 0)

    # Real exports bake main_eng_hp_pct (【活力】/【強獣】) into base.life and apply mode_hp_scale (9.0x in PvP)
    # times (1 + sum(in-battle HP%) / 100) to produce live.maxLife. Recover implicit in-battle HP% (e.g.
    # vanguard +100%, conditional potentials, hidden passives) so artifact %HP adds into the same additive pool.
    implicit_inb_hp_pct = 0.0
    base_hp_raw = float(base.get("life") or 0.0)
    eff_mode_scale = max(1.0, float(mode_hp_scale or 1.0))
    if base_hp_raw > 0.0 and live_hp >= base_hp_raw * eff_mode_scale * 0.99:
        obs_hp_ratio = live_hp / (base_hp_raw * eff_mode_scale)
        # Guard synthetic non-PvP fixtures that leave main_eng_hp_pct out of base.life
        is_syn_unbaked_eng = (
            eff_mode_scale <= 1.01
            and eff0["main_eng_hp_pct"] > 0.0
            and eff0["hp_pct"] == 0.0
            and passives["hp"] == 0.0
            and aura_water_hp0 == 0.0
            and abs(obs_hp_ratio - (1.0 + eff0["main_eng_hp_pct"] / 100.0)) < 0.02
        )
        if not is_syn_unbaked_eng:
            obs_inb_hp_pct = max(0.0, (obs_hp_ratio - 1.0) * 100.0)
            implicit_inb_hp_pct = max(0.0, obs_inb_hp_pct - passives["hp"] - aura_water_hp0 - eff0["hp_pct"])

    hp_mult0 = (
        max(0.1, 1.0 + eff0["main_eng_hp_pct"] / 100.0)
        * max(0.1, 1.0 + (passives["hp"] + implicit_inb_hp_pct + aura_water_hp0 + eff0["hp_pct"]) / 100.0)
    )
    def_mult0 = max(0.1, 1.0 + eff0["main_eng_def_pct"] / 100.0) * max(0.1, 1.0 + (passives["def"] + eff0["def_pct"]) / 100.0)
    mdef_mult0 = max(0.1, 1.0 + eff0["main_eng_mdef_pct"] / 100.0) * max(0.1, 1.0 + (passives["mdef"] + eff0["mdef_pct"]) / 100.0)

    # Exact ASPD stacking rule:
    # - Non-conflicting multipliers: Potential (潜在) ASPD and 【撃速】 engraving (+30%).
    # - In-battle ASPD tier: ONLY the single highest source applies: max(passive_inbattle, artifact_aspd, os_aspd_5s, os_team_aspd_10s).
    pot_aspd = 0.0
    non_pot_passive_aspd = 0.0
    for ab in actor.get("abilities") or []:
        if (ab.get("slotName") in ("神器", "刻印")) or (ab.get("slot") in (9, 10)):
            continue
        is_pot = (ab.get("slotName") == "潜在" or ab.get("slot") == 5)
        for t in ab.get("talents") or []:
            if t.get("cond"):
                continue
            if t.get("type") == 26:
                pv = float((t.get("p") or [0])[0])
                if is_pot:
                    pot_aspd += pv
                else:
                    non_pot_passive_aspd = max(non_pot_passive_aspd, pv)
    eng_aspd0 = eff0["main_eng_aspd"]
    gear_inb_aspd0 = eff0["inbattle_aspd_max"]
    base_aspd_raw = float(base.get("atkSpeed") or 0.0)
    passive_inbattle_aspd = non_pot_passive_aspd
    if base_aspd_raw > 0.0 and live_aspd > base_aspd_raw + 1.0:
        obs_ratio = live_aspd / base_aspd_raw
        # Real exports bake 【撃速】 into base.atkSpeed; synthetic fixtures may put unbuffed base.atkSpeed
        if not (eng_aspd0 > 0.0 and gear_inb_aspd0 == 0.0 and abs(obs_ratio - (1.0 + eng_aspd0 / 100.0)) < 0.02):
            obs_inb_pct = max(0.0, (obs_ratio / max(0.1, 1.0 + pot_aspd / 100.0) - 1.0) * 100.0)
            if obs_inb_pct > gear_inb_aspd0 + 2.0:
                passive_inbattle_aspd = max(passive_inbattle_aspd, obs_inb_pct)
    inb_aspd0 = max(passive_inbattle_aspd, gear_inb_aspd0)
    aspd_mult0 = (1.0 + pot_aspd / 100.0) * (1.0 + eng_aspd0 / 100.0) * (1.0 + inb_aspd0 / 100.0)

    team_hp_conv0 = float(other_aura0.get("hp_to_atk_pct", 0.0))
    team_def_conv0 = float(other_aura0.get("def_to_atk_pct", 0.0))
    team_mdef_conv0 = float(other_aura0.get("mdef_to_atk_pct", 0.0))
    gear_conv0 = (
        live_def * (eff0["def_to_atk_pct"] / 100.0)
        + live_mdef * (eff0["mdef_to_atk_pct"] / 100.0)
        + live_hp * (eff0["hp_to_atk_pct"] / 100.0)
    )
    team_conv0 = (
        live_def * (team_def_conv0 / 100.0)
        + live_mdef * (team_mdef_conv0 / 100.0)
        + live_hp * (team_hp_conv0 / 100.0)
    )
    conv0 = gear_conv0 + team_conv0
    atk_pre_conv0 = max(1.0, live_atk - conv0)
    non_gear_atk_add0 = 0.0
    l2_skill_hp_atk_in_live = 0.0

    # Infer true %ATK-scaled base power by stripping runtime calc.atkAdd from observed hits,
    # and anchor panel_atk0 from calc.atkAdd[].base so in-battle/artifact %ATK bonuses are strictly
    # additive on panel ATK (never multiplying flat HP/DEF->ATK additions or implicit passive %ATK).
    rate_base_samples = []
    if events:
        ak_set = set(actor_keys) if actor_keys is not None else {actor.get("key")}
        pure_samples = []
        for ev in events:
            if ev.get("type") != "dmg" or ev.get("friendly") or ev.get("atkKey") not in ak_set:
                continue
            calc = ev.get("calc") or {}
            ap = float(calc.get("attackPower") or 0.0)
            adds = calc.get("atkAdd") or []
            if ap <= 0.0 or not adds:
                continue
            for aa in adds:
                rb = float(aa.get("base") or 0.0)
                if rb > 0.0:
                    rate_base_samples.append(rb)
            add_sum = sum(float(aa.get("dPower") or 0.0) for aa in adds)
            h_hp = live_hp
            for aa in adds:
                lbl = str(aa.get("label") or "")
                if "refCurrentLife" in lbl:
                    m = re.search(r"Actual\+(\d+)", lbl)
                    dp = float(aa.get("dPower") or 0.0)
                    if m and float(m.group(1)) > 0 and dp > 0:
                        h_hp = dp / (float(m.group(1)) / 100.0)
                        break
            h_conv = (
                live_def * (eff0["def_to_atk_pct"] / 100.0)
                + live_mdef * (eff0["mdef_to_atk_pct"] / 100.0)
                + h_hp * (eff0["hp_to_atk_pct"] / 100.0)
            )
            pure = ap - add_sum - h_conv
            if 1.0 <= pure <= (live_atk - gear_conv0 + 5.0):
                pure_samples.append(pure)
        if pure_samples:
            est_pure = statistics.median(pure_samples)
            if est_pure < atk_pre_conv0 - 1.0:
                non_gear_atk_add0 = atk_pre_conv0 - est_pure
                atk_pre_conv0 = max(1.0, est_pure)
                # Detect if live.power snapshot already baked in self HP->ATK skill buff (avoid L2 double-count)
                self_hp_skill_pct = 0.0
                for sk in prof.get("skills") or []:
                    m = re.search(r"現在耐久の(\d+)%分の値を攻撃力に加算", str(sk.get("desc") or ""))
                    if m:
                        self_hp_skill_pct = max(self_hp_skill_pct, float(m.group(1)))
                if self_hp_skill_pct > 0.0:
                    exp_sk_add = live_hp * (self_hp_skill_pct / 100.0)
                    if non_gear_atk_add0 >= exp_sk_add * 0.85:
                        l2_skill_hp_atk_in_live = min(non_gear_atk_add0, exp_sk_add)

    panel_atk_mult0 = max(0.1, 1.0 + eff0["main_eng_atk_pct"] / 100.0)
    inb_atk_mult0 = max(0.1, 1.0 + (passives["atk"] + aura_water_atk0 + aura_all_atk0 + eff0["atk_pct"]) / 100.0)
    implicit_inb_atk_pct = 0.0
    if rate_base_samples:
        panel_atk0 = statistics.median(rate_base_samples)
        if 1.0 <= panel_atk0 <= atk_pre_conv0 + 5.0:
            implicit_inb_atk_pct = max(
                0.0,
                (atk_pre_conv0 / max(1.0, panel_atk0) - 1.0) * 100.0 - passives["atk"] - aura_water_atk0 - aura_all_atk0 - eff0["atk_pct"],
            )
            inb_atk_mult0 = max(0.1, 1.0 + (passives["atk"] + implicit_inb_atk_pct + aura_water_atk0 + aura_all_atk0 + eff0["atk_pct"]) / 100.0)
            atk_chassis = panel_atk0 / panel_atk_mult0
        else:
            atk_chassis = atk_pre_conv0 / (panel_atk_mult0 * inb_atk_mult0)
    else:
        atk_chassis = atk_pre_conv0 / (panel_atk_mult0 * inb_atk_mult0)

    return {
        "unit_ctx": unit_ctx,
        "liveSource": live_src,
        "critNoCapApprox": ("critRateNoCap" not in live),
        "passives": passives,
        "eff0": eff0,
        "other_team_aura0": other_aura0,
        "live0": {
            "maxLife": live_hp,
            "power": live_atk,
            "atkBase": atk_pre_conv0,
            "panelAtk": atk_chassis * panel_atk_mult0,
            "gearConv": conv0,
            "def": live_def,
            "mdef": live_mdef,
            "atkSpeed": live_aspd,
            "critRate": min(float(crit_limit), max(0.0, live_crit_nocap)),
            "critRateNoCap": live_crit_nocap,
            "critLimit": crit_limit,
            "critDmg": live_crit_dmg,
            "penetration": live_pen,
            "healRate": live_heal,
            "evasion": live_eva,
        },
        "hp_chassis": live_hp / hp_mult0,
        "implicit_inb_hp_pct": implicit_inb_hp_pct,
        "atk_chassis": atk_chassis,
        "implicit_inb_atk_pct": implicit_inb_atk_pct,
        "non_gear_atk_add0": non_gear_atk_add0,
        "l2_skill_hp_atk_in_live": l2_skill_hp_atk_in_live,
        "def_chassis": live_def / def_mult0,
        "mdef_chassis": live_mdef / mdef_mult0,
        "aspd_chassis": live_aspd / max(0.1, aspd_mult0),
        "pot_aspd": pot_aspd,
        "passive_inbattle_aspd": passive_inbattle_aspd,
        "base_crit_nocap": live_crit_nocap - eff0["crit_rate"],
        "base_crit_dmg": live_crit_dmg - eff0["crit_dmg"],
        "base_pen": live_pen - eff0["pen"],
        "base_heal_rate": live_heal - eff0["heal_rate"],
        "base_eva": live_eva - eff0["evasion"],
    }


def rebuild_stats(chassis, catalog, new_loadout, other_team_aura=None):
    eff = new_loadout.combined_effect(catalog, chassis["unit_ctx"])
    pas = chassis["passives"]
    other_aura = chassis.get("other_team_aura0") if other_team_aura is None else other_team_aura
    is_water = (chassis["unit_ctx"].get("attrId") == 3)
    aura_water_hp = max(eff["aura_water_hp_pct"], float((other_aura or {}).get("water_hp_pct", 0.0))) if is_water else 0.0
    aura_water_atk = max(eff["aura_water_atk_pct"], float((other_aura or {}).get("water_atk_pct", 0.0))) if is_water else 0.0
    aura_all_atk = max(eff["aura_all_atk_pct"], float((other_aura or {}).get("all_atk_pct", 0.0)))
    imp_hp = float(chassis.get("implicit_inb_hp_pct", 0.0))
    hp = (
        chassis["hp_chassis"]
        * max(0.1, 1.0 + eff["main_eng_hp_pct"] / 100.0)
        * max(0.1, 1.0 + (pas["hp"] + imp_hp + aura_water_hp + eff["hp_pct"]) / 100.0)
    )
    df = chassis["def_chassis"] * max(0.1, 1.0 + eff["main_eng_def_pct"] / 100.0) * max(0.1, 1.0 + (pas["def"] + eff["def_pct"]) / 100.0)
    mdf = chassis["mdef_chassis"] * max(0.1, 1.0 + eff["main_eng_mdef_pct"] / 100.0) * max(0.1, 1.0 + (pas["mdef"] + eff["mdef_pct"]) / 100.0)
    pot_aspd = float(chassis.get("pot_aspd", 0.0))
    passive_inb = float(chassis.get("passive_inbattle_aspd", 0.0))
    inb_aspd = max(passive_inb, eff["inbattle_aspd_max"])
    aspd = chassis["aspd_chassis"] * (1.0 + pot_aspd / 100.0) * (1.0 + eff["main_eng_aspd"] / 100.0) * (1.0 + inb_aspd / 100.0)
    panel_atk_mult = max(0.1, 1.0 + eff["main_eng_atk_pct"] / 100.0)
    imp_atk = float(chassis.get("implicit_inb_atk_pct", 0.0))
    inb_atk_mult = max(0.1, 1.0 + (pas["atk"] + imp_atk + aura_water_atk + aura_all_atk + eff["atk_pct"]) / 100.0)
    panel_atk = chassis["atk_chassis"] * panel_atk_mult
    atk_base = panel_atk * inb_atk_mult
    team_hp_conv = float((other_aura or {}).get("hp_to_atk_pct", 0.0))
    team_def_conv = float((other_aura or {}).get("def_to_atk_pct", 0.0))
    team_mdef_conv = float((other_aura or {}).get("mdef_to_atk_pct", 0.0))
    gear_conv = (
        df * (eff["def_to_atk_pct"] / 100.0)
        + mdf * (eff["mdef_to_atk_pct"] / 100.0)
        + hp * (eff["hp_to_atk_pct"] / 100.0)
    )
    team_conv = (
        df * (team_def_conv / 100.0)
        + mdf * (team_mdef_conv / 100.0)
        + hp * (team_hp_conv / 100.0)
    )
    conv = gear_conv + team_conv
    non_gear = float(chassis.get("non_gear_atk_add0", 0.0))
    atk = max(1.0, atk_base + conv + non_gear)
    crit_nc = chassis["base_crit_nocap"] + eff["crit_rate"]
    climit = chassis["live0"]["critLimit"]
    crit = min(float(climit), max(0.0, crit_nc))
    cdmg = max(100.0, chassis["base_crit_dmg"] + eff["crit_dmg"])
    pen = min(100.0, max(0.0, chassis["base_pen"] + eff["pen"]))
    hrate = max(0.0, chassis["base_heal_rate"] + eff["heal_rate"])
    eva = min(99.0, max(0.0, chassis["base_eva"] + eff["evasion"]))
    return {
        "maxLife": hp,
        "power": atk,
        "atkBase": atk_base,
        "panelAtk": panel_atk,
        "gearConv": gear_conv,
        "teamConv": team_conv,
        "teamHpToAtkPct": team_hp_conv,
        "teamDefToAtkPct": team_def_conv,
        "teamMdefToAtkPct": team_mdef_conv,
        "def": df,
        "mdef": mdf,
        "atkSpeed": aspd,
        "inbattleAspdBase": inb_aspd,
        "critRate": crit,
        "critRateNoCap": crit_nc,
        "critLimit": climit,
        "critDmg": cdmg,
        "penetration": pen,
        "healRate": hrate,
        "evasion": eva,
        "eff": eff,
    }


# ---------------------------------------------------------------------------
# 3. Battle Context & Global Environment Calibration
# ---------------------------------------------------------------------------

def _extract_skill_windows(data, unit_name, team):
    tl = data.get("skillTimeline") or {}
    rows = tl.get("rows") if team == 1 else tl.get("enemyRows")
    os_stamps = []
    as1_stamps = []
    os_dur = 12.0
    as1_dur = 5.0
    for a in data.get("actors") or []:
        if a.get("name") == unit_name and a.get("team") == team:
            prof = a.get("profile") or {}
            for sk in prof.get("skills") or []:
                if sk.get("kind") == "奥义" and (sk.get("duration") or 0) > 0:
                    os_dur = float(sk["duration"])
                elif sk.get("kind") == "自动1" and (sk.get("duration") or 0) > 0:
                    as1_dur = float(sk["duration"])
    for sr in rows or []:
        if sr.get("unit") != unit_name:
            continue
        if sr.get("kind") == "奥义":
            os_stamps.extend(float(t) for t in (sr.get("t") or []))
        elif sr.get("kind") == "自动1":
            as1_stamps.extend(float(t) for t in (sr.get("t") or []))
    return os_stamps, os_dur, as1_stamps, as1_dur


def detect_battle_environment(data):
    events = data.get("events") or []
    quest = data.get("quest")
    actors = data.get("actors") or []
    # Note: masterdata quest.json id=9999 is literally "PvP用（本番）" (Arena PvP).
    # Legacy regression docs call 9999 "训练场 / not_comparable" only because opponent rosters vary per match.
    is_pvp = (quest == 9999) or any(a.get("team") == 2 and a.get("kind") == "P" for a in actors)
    rev_info = _compute_heal_reversal_net(events, actors)
    rev_times = rev_info["revTimes"]
    rev_times_by_team = rev_info["revTimesByTeam"]
    rev_ratios = rev_info["revRatios"]
    rev_net_by_team = rev_info["netByTeam"]

    def _merge_windows(ts):
        wins = []
        if not ts:
            return wins
        ts = sorted(ts)
        ws, we = ts[0], ts[0]
        for t in ts[1:]:
            if t - we <= 4.5:
                we = t
            else:
                wins.append((max(0.0, ws - 0.2), we + 0.5))
                ws, we = t, t
        wins.append((max(0.0, ws - 0.2), we + 0.5))
        return wins

    rev_windows = _merge_windows(rev_times)
    rev_windows_by_team = {1: _merge_windows(rev_times_by_team[1]), 2: _merge_windows(rev_times_by_team[2])}
    rev_hits_by_team = {1: len(rev_times_by_team[1]), 2: len(rev_times_by_team[2])}

    rev_ratio = statistics.median(rev_ratios) if rev_ratios else (1.2 if rev_times else 0.0)

    # Arena/global damage factor estimation from median non-crit residual
    non_crit_res = []
    pvp_half_dr_hits = 0
    for ev in events:
        if ev.get("type") == "dmg" and not ev.get("friendly"):
            calc = ev.get("calc") or {}
            if ev.get("critObserved") == 1:
                res = calc.get("residual")
                if isinstance(res, (int, float)) and 0.15 <= res <= 2.0:
                    non_crit_res.append(float(res))
            if is_pvp and pvp_half_dr_hits < 5:
                for fd in (calc.get("fold") or ()):
                    if fd.get("side") == "vic" and fd.get("kind") == "given" and "/1006/50" in str(fd.get("origin") or ""):
                        pvp_half_dr_hits += 1
                        break
    global_res = statistics.median(non_crit_res) if len(non_crit_res) >= 6 else 1.0
    pvp_folded_half_dr = bool(is_pvp and pvp_half_dr_hits >= 3 and global_res > 0.70)

    # Pre-scan per-actor empirical cadence & mitigation once (avoids re-scanning 30MB events[] per L2 run)
    first_act = {}
    dmg_count = collections.Counter()
    heal_count = collections.Counter()
    norm_atk_times = collections.defaultdict(list)
    heal_act_times = collections.defaultdict(list)
    emp_skill_mult = collections.defaultdict(list)
    emp_vic_taken_mult = collections.defaultdict(list)
    for ev in events:
        ak = ev.get("atkKey")
        vk = ev.get("vicKey")
        t = float(ev.get("t") or 0.0)
        if ak is not None and ak not in first_act and t >= 0.5:
            first_act[ak] = t
        if ev.get("type") == "dmg" and not ev.get("friendly"):
            calc = ev.get("calc") or {}
            if ak is not None:
                dmg_count[ak] += 1
                src = ev.get("source", 0)
                ht = int(calc.get("hitType") if calc.get("hitType") is not None else (ev.get("calcHitType") or 1))
                ap = float(calc.get("attackPower") or 0.0)
                pw = float(calc.get("power") or 0.0)
                ratio = (pw / ap) if (ap > 0.0 and pw > 0.0) else 1.0
                if src in (0, 1) and ht != 3 and ratio <= 2.5:
                    norm_atk_times[ak].append(t)
            if ak is not None and (calc.get("attackPower") or 0) > 0 and (calc.get("power") or 0) > 0:
                r = float(calc["power"]) / float(calc["attackPower"])
                if 0.4 <= r <= 4.0:
                    emp_skill_mult[ak].append(r)
            if vk is not None and isinstance(calc.get("takenMult"), (int, float)) and 0.1 <= calc["takenMult"] <= 2.0:
                emp_vic_taken_mult[vk].append(float(calc["takenMult"]))
        elif ev.get("type") == "heal" and ak is not None:
            heal_count[ak] += 1
            heal_act_times[ak].append(t)

    return {
        "isPvp": is_pvp,
        "mode": "pvp" if is_pvp else "pve",
        "healReversalActive": bool(rev_times),
        "healReversalRatio": rev_ratio,
        "healReversalHits": len(rev_times),
        "healReversalHitsByTeam": rev_hits_by_team,
        "healReversalNetByTeam": rev_net_by_team,
        "healReversalWindows": rev_windows,
        "healReversalWindowsByTeam": rev_windows_by_team,
        "medianNonCritResidual": round(global_res, 3),
        "pvpFoldedHalfDr": pvp_folded_half_dr,
        "_eventStats": {
            "firstAct": first_act,
            "dmgCount": dict(dmg_count),
            "healCount": dict(heal_count),
            "normAtkTimes": dict(norm_atk_times),
            "healActTimes": dict(heal_act_times),
            "empSkillMult": {k: statistics.median(v) for k, v in emp_skill_mult.items() if v},
            "empVicTakenMult": {k: statistics.median(v) for k, v in emp_vic_taken_mult.items() if v},
        },
    }


# ---------------------------------------------------------------------------
# 4. L1 Counterfactual Replay Engine & Two-Stage Optimizer
# ---------------------------------------------------------------------------

def _in_any_window(t, stamps, length):
    return any(s <= t <= s + length for s in stamps)


def _dealt_factor(eff, hit_type, hp_pct, vic_statuses, vic_blocking):
    m = 1.0
    for p in eff["dealt_all"]:
        m *= (1.0 + p / 100.0)
    if hit_type in (1, 5):
        for p in eff["dealt_phys"]:
            m *= (1.0 + p / 100.0)
    elif hit_type == 2:
        for p in eff["dealt_mag"]:
            m *= (1.0 + p / 100.0)
    if hp_pct >= 80.0:
        for p in eff["dealt_hp80_van"]:
            m *= (1.0 + p / 100.0)
    if vic_statuses:
        vset = set(vic_statuses)
        for st_name, p in eff["dealt_status"]:
            if st_name in vset:
                m *= (1.0 + p / 100.0)
    if vic_blocking:
        for p in eff["block_enemy_vuln"]:
            m *= (1.0 + p / 100.0)
    return m


def _taken_factor(eff, hit_type, hp_pct, in_os_3s):
    if in_os_3s and eff["os_invuln_3s"]:
        return 0.0
    m = 1.0
    for p in eff["taken_all_red"]:
        m *= max(0.0, 1.0 - p / 100.0)
    if hit_type in (1, 5):
        for p in eff["taken_phys_red"]:
            m *= max(0.0, 1.0 - p / 100.0)
    elif hit_type == 2:
        for p in eff["taken_mag_red"]:
            m *= max(0.0, 1.0 - p / 100.0)
    if hp_pct <= 50.0:
        for p in eff["taken_hp50_van_red"]:
            m *= max(0.0, 1.0 - p / 100.0)
    if hp_pct <= 20.0:
        for p in eff["taken_hp20_van_red"]:
            m *= max(0.0, 1.0 - p / 100.0)
    return m


def prepare_unit_l1_cache(data, actor, catalog):
    key = actor.get("key")
    all_keys = _actor_keys_for(data, actor)
    name = actor.get("name") or f"#{key}"
    team = actor.get("team", 1)
    loadout0 = extract_actor_loadout(actor, catalog)
    events = data.get("events") or []
    team_loadouts0 = {}
    team_actors0 = []
    for ta, _ in _group_non_summon_actors(data):
        if ta.get("team", 1) == team and ta.get("kind") != "C":
            tname = ta.get("name") or f"#{ta.get('key')}"
            team_loadouts0[tname] = extract_actor_loadout(ta, catalog)
            team_actors0.append(ta)
    other_aura0 = _other_team_water_aura(team_loadouts0, name, catalog, team_actors=team_actors0)
    chassis = extract_unit_chassis(
        actor, catalog, loadout0, events=events, actor_keys=all_keys,
        mode_hp_scale=_infer_mode_hp_scale(data), other_team_aura=other_aura0,
    )
    os_stamps, os_dur, as1_stamps, as1_dur = _extract_skill_windows(data, name, team)
    hp_arr = actor.get("hpPct") or []

    def hp_pct_at(t):
        if not hp_arr:
            return 100.0
        idx = max(0, min(len(hp_arr) - 1, int(t)))
        return hp_arr[idx] / 10.0

    live_hp0 = max(1.0, float(chassis["live0"]["maxLife"]))
    actors_all = data.get("actors") or []
    is_pve_boss = any(a.get("kind") == "Boss" for a in actors_all) and not any(
        a.get("team") == 2 and a.get("kind") == "P" for a in actors_all
    )
    has_onhit_dot_trait = (
        "デバッファー" in str((actor.get("profile") or {}).get("job") or "")
        or any(
            (ab.get("slot") == 2 or ab.get("slotName") == "职业特性")
            and any(t.get("type") == 1093 and t.get("timing") == "Attack" for t in (ab.get("talents") or []))
            for ab in (actor.get("abilities") or [])
        )
    )
    out_hits = []
    normal_hit_samples = []
    for ev in events:
        if ev.get("type") != "dmg" or ev.get("friendly"):
            continue
        if ev.get("atkKey") not in all_keys:
            continue
        t = float(ev.get("t") or 0.0)
        amt = float(ev.get("amount") or 0.0)
        nom = float(ev.get("nominal") or amt)
        basis_dmg = nom if is_pve_boss else amt
        calc = ev.get("calc") or {}
        ht = int(calc.get("hitType") if calc.get("hitType") is not None else (ev.get("calcHitType") or chassis["unit_ctx"]["hitType"] or 1))
        atk0 = float(calc.get("attackPower") or chassis["live0"]["power"] or 1.0)
        pow0 = float(calc.get("power") or amt or 1.0)
        ratio = pow0 / atk0 if atk0 > 0 else 1.0
        raw_def = float(calc.get("defense") or 0.0)
        base0 = float(calc.get("base") or max(1.0, pow0 - float(calc.get("effectiveDefense") or 0.0)))
        vic_st = calc.get("victimStatuses") or []
        vic_blk = bool(calc.get("vicBlocking"))

        # Track ALL runtime stat-to-ATK additions (both self skills like ヒメリナ 30% HP->ATK
        # and teammate buffs like [闇惑]モネモネ 4% HP->ATK / 100% DEF+MDEF->ATK)
        atk_add_life = 0.0
        atk_add_def = 0.0
        atk_add_mdef = 0.0
        atk_add_rate = 0.0
        inferred_hp = None
        for aa in calc.get("atkAdd") or []:
            lbl = str(aa.get("label") or "")
            dp = float(aa.get("dPower") or 0.0)
            if dp <= 0.0:
                continue
            r_v = float(aa.get("rate") or 0.0)
            if r_v != 0.0:
                b_v = float(aa.get("base") or 0.0)
                atk_add_rate += (b_v * r_v / 100.0) if b_v > 0.0 else dp
            if "refCurrentLife" in lbl:
                atk_add_life += dp
                if inferred_hp is None:
                    m = re.search(r"Actual\+(\d+)", lbl)
                    if m and float(m.group(1)) > 0:
                        inferred_hp = dp / (float(m.group(1)) / 100.0)
            elif "refCurrentMagicDefense" in lbl:
                atk_add_mdef += dp
            elif "refCurrentDefense" in lbl:
                # Combined Defense + MagicDefense entries (e.g. モネモネ) split proportionally by live def/mdef
                if "MagicDefense" in str(aa.get("origin") or ""):
                    d_tot = max(1.0, chassis["live0"]["def"] + chassis["live0"]["mdef"])
                    atk_add_def += dp * (chassis["live0"]["def"] / d_tot)
                    atk_add_mdef += dp * (chassis["live0"]["mdef"] / d_tot)
                else:
                    atk_add_def += dp

        hp_pct_v = hp_pct_at(t)
        hp_scale_obs = (inferred_hp / live_hp0) if inferred_hp is not None else (hp_pct_v / 100.0)

        is_pen_proc = (ht == 3 and 0.08 <= ratio <= 0.12 and chassis["eff0"]["bonus_pen_atk_pct"] > 0)
        is_as1_proc = (0.18 <= ratio <= 0.22 and (chassis["eff0"]["as1_bonus_phys_pct"] > 0 or chassis["eff0"]["as1_bonus_mag_pct"] > 0))
        is_debuffer_trait_proc = bool(has_onhit_dot_trait and ev.get("source") == 14)
        # source=0 (normal) and source=1 (passive/OS-modified normal attacks, ratio<=2.5) both follow ASPD cadence
        is_normal_cadence = (
            ev.get("source", 0) in (0, 1)
            and ratio <= 2.5
            and not is_pen_proc
            and not is_as1_proc
        )

        rec = {
            "t": t,
            "amount": amt,
            "nominal": nom,
            "basisDmg": basis_dmg,
            "hitType": ht,
            "atk0": atk0,
            "pow0": pow0,
            "ratio": ratio,
            "rawDef": raw_def,
            "base0": max(1.0, base0),
            "hpPct": hp_pct_v,
            "hpScaleObs": hp_scale_obs,
            "inOs": _in_any_window(t, os_stamps, os_dur),
            "inOs3s": _in_any_window(t, os_stamps, 3.0),
            "inOs5s": _in_any_window(t, os_stamps, 5.0),
            "inAs1": _in_any_window(t, as1_stamps, as1_dur),
            "inAs1Trail": _in_any_window(t, as1_stamps, as1_dur + 4.0),
            "inAs13s": _in_any_window(t, as1_stamps, 3.0),
            "vicStatuses": vic_st,
            "vicBlocking": vic_blk,
            "atkAddLife": atk_add_life,
            "atkAddDef": atk_add_def,
            "atkAddMdef": atk_add_mdef,
            "atkAddRate": atk_add_rate,
            "dealtMult0": float(calc.get("dealtMult") or 1.0),
            "isPenProc": is_pen_proc,
            "isAs1Proc": is_as1_proc,
            "isDebufferTraitProc": is_debuffer_trait_proc,
            "isNormalCadence": is_normal_cadence,
            "takenMult": float(calc.get("takenMult") or 1.0),
        }
        out_hits.append(rec)
        if is_normal_cadence:
            normal_hit_samples.append(rec)

    # Precompute exact number of prior hits from this unit in the preceding 1.0s window for each hit
    # (drives exact renewal-process uptime of バルザイの偃月刀 1s +5% on-crit critDmg bonus).
    out_ts_sorted = sorted(float(h["t"]) for h in out_hits)
    for h in out_hits:
        th = float(h["t"])
        lo_i = bisect.bisect_left(out_ts_sorted, th - 1.0)
        hi_i = bisect.bisect_left(out_ts_sorted, th)
        h["prev1sHits"] = min(8, max(0, hi_i - lo_i))
    mean_prev_1s = (sum(h["prev1sHits"] for h in out_hits) / len(out_hits)) if out_hits else 0.0

    # Extract real-battle shieldTrace & survival observations for tactical evasion/reforge ROI guardrails
    sh_abs = 0.0
    sh_peak = 0.0
    sh_last = 0.0
    sh_breaks = 0
    st_blk = data.get("shieldTrace") if team == 1 else data.get("enemyShieldTrace")
    if isinstance(st_blk, dict):
        for su_t in (st_blk.get("units") or []):
            if (su_t.get("key") in all_keys) or (su_t.get("name") == name):
                sh_abs = max(sh_abs, float(su_t.get("absorbed") or 0.0))
                sh_peak = max(sh_peak, float(su_t.get("peak") or 0.0))
                sh_last = max(sh_last, float(su_t.get("lastLife") or 0.0))
                sh_breaks = max(sh_breaks, sum(1 for x in (su_t.get("absorbs") or []) if x.get("kind") != "absorbed"))
    sv_obs = actor.get("survival") or {}
    obs_deaths = int(sv_obs.get("deathCount") or (1 if sv_obs.get("dead") else 0))
    obs_min_hp_pct = float(sv_obs.get("minHpPct") if sv_obs.get("minHpPct") is not None else 100.0)

    # Exact state-bucketing of out_hits so 30MB Raid Boss exports (3,000+ hits) run in <0.2s with 0% error
    bucket_map = {}
    bucket_order = []
    for h in out_hits:
        bkey = (
            h["hitType"],
            round(h["atk0"], 0),
            round(h["pow0"], 0),
            round(h["rawDef"], 0),
            round(h["base0"], 0),
            round(h["hpPct"], 0),
            round(h["hpScaleObs"], 3),
            h["inOs"], h["inOs3s"], h["inOs5s"],
            h["inAs1"], h["inAs1Trail"], h["inAs13s"],
            tuple(h["vicStatuses"]),
            h["vicBlocking"],
            round(h["atkAddLife"], 0),
            round(h["atkAddDef"], 0),
            round(h["atkAddMdef"], 0),
            round(h["atkAddRate"], 0),
            round(h["dealtMult0"], 3),
            h["isPenProc"], h["isAs1Proc"], h["isDebufferTraitProc"], h["isNormalCadence"],
            round(h["takenMult"], 3),
            h["prev1sHits"],
        )
        if bkey in bucket_map:
            bucket_map[bkey]["amount"] += h["amount"]
            bucket_map[bkey]["nominal"] += h["nominal"]
            bucket_map[bkey]["basisDmg"] += h["basisDmg"]
            bucket_map[bkey]["count"] += 1.0
        else:
            clone = dict(h)
            clone["count"] = 1.0
            bucket_map[bkey] = clone
            bucket_order.append(clone)

    norm_bucket_map = {}
    norm_buckets = []
    for h in normal_hit_samples:
        nkey = (
            h["hitType"],
            round(h["atk0"], 0), round(h["rawDef"], 0), round(h["hpPct"], 0), round(h["hpScaleObs"], 3),
            h["inAs1"], h["inAs13s"], h["inOs3s"], h["inOs5s"],
            tuple(h["vicStatuses"]), h["vicBlocking"],
            round(h["atkAddLife"], 0), round(h["atkAddDef"], 0), round(h["atkAddMdef"], 0),
            round(h["atkAddRate"], 0), round(h["dealtMult0"], 3), round(h["takenMult"], 3),
        )
        if nkey in norm_bucket_map:
            norm_bucket_map[nkey]["count"] += 1.0
        else:
            nc = dict(h)
            nc["count"] = 1.0
            norm_bucket_map[nkey] = nc
            norm_buckets.append(nc)

    # Incoming timeline for survival replay (dmg + heal + hpTrace + shieldTrace)
    inc_stream = []
    for ev in events:
        if ev.get("vicKey") not in all_keys:
            continue
        t = float(ev.get("t") or 0.0)
        if ev.get("type") == "dmg":
            is_rev = bool(ev.get("friendly") or "回复反噬" in str(ev.get("comp2") or ""))
            calc = ev.get("calc") or {}
            inc_stream.append({
                "t": t, "kind": "rev" if is_rev else "dmg",
                "amount": float(ev.get("nominal") or ev.get("amount") or 0.0),
                "hitType": int(calc.get("hitType") if calc.get("hitType") is not None else (ev.get("calcHitType") or 1)),
                "pow": float(calc.get("power") or 0.0),
                "base": float(calc.get("base") or 0.0),
                "def": float(calc.get("defense") or 0.0),
            })
        elif ev.get("type") == "heal":
            inc_stream.append({
                "t": t, "kind": "heal",
                "amount": float(ev.get("nominal") or ev.get("amount") or 0.0),
                "fromSelf": (ev.get("atkKey") in all_keys),
            })
    for u in (data.get("hpTrace") or {}).get("units") or []:
        if u.get("key") in all_keys:
            for ch in u.get("changes") or []:
                f_hp = float(ch.get("from") or 1.0)
                t_hp = float(ch.get("to") or f_hp)
                if f_hp > 0:
                    inc_stream.append({"t": float(ch.get("t") or 0.0), "kind": "maxhp_scale", "scale": t_hp / f_hp})
    for sk_key in ("shieldTrace", "enemyShieldTrace"):
        for u in (data.get(sk_key) or {}).get("units") or []:
            if u.get("key") in all_keys:
                for g in u.get("grants") or []:
                    inc_stream.append({"t": float(g.get("t") or 0.0), "kind": "barrier_set", "life": float(g.get("life") or 0.0)})
    inc_stream.sort(key=lambda x: x["t"])

    # Passive character revives (excluding slot 9/10 gear revives)
    passive_revives = []
    for ab in actor.get("abilities") or []:
        if (ab.get("slotName") in ("神器", "刻印")) or (ab.get("slot") in (9, 10)):
            continue
        for t in ab.get("talents") or []:
            if t.get("type") == 1041:
                # Only count active skill-level tier if cond specifies AutoSkill2Level
                cond = str(t.get("cond") or "")
                if "AutoSkill2Level" in cond and "AutoSkill2Level(3)" not in cond:
                    continue
                passive_revives.append(float((t.get("p") or [50])[0]))

    # Calibrate observed normal-attack cycle = obs_anim_sec (ASPD-scaled) + atk_wait_sec (fixed 10f=0.333s)
    job_name = str((actor.get("profile") or {}).get("job") or "")
    atk_wait_sec = catalog.get_job_attack_wait_sec(job_name)
    norm_ts = []
    for h in sorted(normal_hit_samples, key=lambda x: x["t"]):
        if not norm_ts or h["t"] - norm_ts[-1] >= 0.25:
            norm_ts.append(h["t"])
    norm_dts = [norm_ts[i + 1] - norm_ts[i] for i in range(len(norm_ts) - 1) if 0.55 <= norm_ts[i + 1] - norm_ts[i] <= 4.5]
    if len(norm_dts) >= 2:
        obs_norm_iv = statistics.median(norm_dts)
    else:
        obs_norm_iv = max(0.55, 190.0 / max(50.0, chassis["live0"]["atkSpeed"]) + atk_wait_sec)
    obs_anim_sec = max(0.15, obs_norm_iv - atk_wait_sec)

    # Infer per-unit heal-reversal windows & ratio directly from inc_stream for reversal-aware L1 periodic heals
    rev_ts_u = sorted(ev["t"] for ev in inc_stream if ev["kind"] == "rev")
    rev_windows_u = []
    for rt in rev_ts_u:
        if not rev_windows_u or rt - rev_windows_u[-1][1] > 4.5:
            rev_windows_u.append([max(0.0, rt - 0.5), rt + 1.0])
        else:
            rev_windows_u[-1][1] = rt + 1.0
    rev_ratios_u = []
    heal_evs_u = [ev for ev in inc_stream if ev["kind"] == "heal" and ev["amount"] > 0.0]
    for ev in inc_stream:
        if ev["kind"] == "rev" and ev["amount"] > 0.0:
            best_h = None
            best_dt = 0.25
            for hev in heal_evs_u:
                dt_h = abs(hev["t"] - ev["t"])
                if dt_h <= best_dt:
                    best_dt = dt_h
                    best_h = hev
            if best_h is not None:
                rr = ev["amount"] / best_h["amount"]
                if 0.3 <= rr <= 3.0:
                    rev_ratios_u.append(rr)
    rev_ratio_u = statistics.median(rev_ratios_u) if rev_ratios_u else (1.2 if rev_ts_u else 0.0)

    return {
        "actor": actor,
        "key": key,
        "allKeys": all_keys,
        "name": name,
        "team": team,
        "duration": max(1.0, float(data.get("duration") or 30.0)),
        "loadout0": loadout0,
        "chassis": chassis,
        "outHits": bucket_order,
        "normalSamples": norm_buckets,
        "incStream": inc_stream,
        "revWindows": [(w[0], w[1]) for w in rev_windows_u],
        "revRatio": rev_ratio_u,
        "osStamps": os_stamps,
        "osDur": os_dur,
        "as1Stamps": as1_stamps,
        "as1Dur": as1_dur,
        "passiveRevives": passive_revives,
        "useNominal": is_pve_boss,
        "hasDebufferTrait": has_onhit_dot_trait,
        "atkWaitSec": atk_wait_sec,
        "obsAnimSec": obs_anim_sec,
        "meanPrev1sHits": mean_prev_1s,
        "shieldObs": {"absorbed": sh_abs, "peak": sh_peak, "lastLife": sh_last, "breaks": sh_breaks},
        "survivalObs": {"deaths": obs_deaths, "minHpPct": obs_min_hp_pct},
        "direct0": sum(h["basisDmg"] for h in out_hits),
        "taken0": float(actor.get("taken") or 0.0),
    }


def evaluate_loadout_l1(ucache, catalog, cand_loadout, other_team_aura=None):
    ch = ucache["chassis"]
    st0 = ch["live0"]
    eff0 = ch["eff0"]
    st1 = rebuild_stats(ch, catalog, cand_loadout, other_team_aura=other_team_aura)
    eff1 = st1["eff"]
    climit = float(st1["critLimit"])

    # 1) Outgoing expected damage & raw-power barrier-shred replay
    total_dmg = 0.0
    total_barrier_shred = 0.0
    d_base_atk = st1["atkBase"] - st0["atkBase"]
    d_gear_conv_hp = (st1["maxLife"] * (eff1["hp_to_atk_pct"] / 100.0)) - (st0["maxLife"] * (eff0["hp_to_atk_pct"] / 100.0))
    d_gear_conv_def = (
        (st1["def"] * (eff1["def_to_atk_pct"] / 100.0) + st1["mdef"] * (eff1["mdef_to_atk_pct"] / 100.0))
        - (st0["def"] * (eff0["def_to_atk_pct"] / 100.0) + st0["mdef"] * (eff0["mdef_to_atk_pct"] / 100.0))
    )
    hp_ratio = st1["maxLife"] / max(1.0, st0["maxLife"])
    def_ratio = st1["def"] / max(1.0, st0["def"])
    mdef_ratio = st1["mdef"] / max(1.0, st0["mdef"])
    # Main engraving %ATK (【破壊】/【強獣】/【蝶舞】) scales out-of-battle panel ATK, multiplying ALL in-battle Rate+% buffs
    panel_atk_ratio = (1.0 + eff1["main_eng_atk_pct"] / 100.0) / max(0.1, 1.0 + eff0["main_eng_atk_pct"] / 100.0)

    def _delta_atk_for_hit(h):
        d_add = (
            h["atkAddLife"] * (hp_ratio - 1.0)
            + h["atkAddDef"] * (def_ratio - 1.0)
            + h["atkAddMdef"] * (mdef_ratio - 1.0)
            + h.get("atkAddRate", 0.0) * (panel_atk_ratio - 1.0)
        )
        return d_base_atk + d_gear_conv_hp * h["hpScaleObs"] + d_gear_conv_def + d_add

    atk_wait_sec = float(ucache.get("atkWaitSec") or (10.0 / 30.0))
    obs_anim_sec = float(ucache.get("obsAnimSec") or 1.0)
    live_aspd0 = max(1.0, float(st0["atkSpeed"]))

    def _aspd_ratio_for_hit(h):
        pot_m = 1.0 + float(ch.get("pot_aspd", 0.0)) / 100.0
        pas_inb = float(ch.get("passive_inbattle_aspd", 0.0))
        inb0 = max(pas_inb, eff0["inbattle_aspd_max"], eff0["os_aspd_5s"] if h["inOs5s"] else 0.0)
        inb1 = max(pas_inb, eff1["inbattle_aspd_max"], eff1["os_aspd_5s"] if h["inOs5s"] else 0.0)
        a0 = ch["aspd_chassis"] * pot_m * (1.0 + eff0["main_eng_aspd"] / 100.0) * (1.0 + inb0 / 100.0)
        a1 = ch["aspd_chassis"] * pot_m * (1.0 + eff1["main_eng_aspd"] / 100.0) * (1.0 + inb1 / 100.0)
        if abs(a1 - a0) < 1e-6:
            return 1.0
        # Non-linear attack-cycle scaling: ASPD only scales Attacking(4) motion (obs_anim_sec),
        # while m_attackInterval (atk_wait_sec = 10f = 0.333s) is fixed and unscaled by ASPD.
        anim0 = obs_anim_sec * (live_aspd0 / max(1.0, a0))
        anim1 = obs_anim_sec * (live_aspd0 / max(1.0, a1))
        return (anim0 + atk_wait_sec) / max(0.15, anim1 + atk_wait_sec)

    pen_copies0 = eff0["bonus_pen_atk_pct"] / 10.0
    pen_copies1 = eff1["bonus_pen_atk_pct"] / 10.0
    as1_copies0 = (eff0["as1_bonus_phys_pct"] + eff0["as1_bonus_mag_pct"]) / 20.0
    as1_copies1 = (eff1["as1_bonus_phys_pct"] + eff1["as1_bonus_mag_pct"]) / 20.0
    oncrit_cd0 = float(eff0.get("oncrit_1s_cdmg") or 0.0)
    oncrit_cd1 = float(eff1.get("oncrit_1s_cdmg") or 0.0)
    mean_prev1s = float(ucache.get("meanPrev1sHits") or 0.0)
    total_obs_hits = sum(float(h.get("count", 1.0)) for h in ucache["outHits"])
    obs_hit_rate = total_obs_hits / max(1.0, float(ucache["duration"]))

    def _eff_shred_pct(eff_obj, is_phys, spd_scale=1.0):
        ev_key = "onhit_pdef_shred_events" if is_phys else "onhit_mdef_shred_events"
        leg_key = "onhit_pdef_shred" if is_phys else "onhit_mdef_shred"
        total = float(eff_obj.get(leg_key) or 0.0)
        for spct, dur_s in (eff_obj.get(ev_key) or ()):
            if spct <= 0.0 or dur_s <= 0.0:
                continue
            rate = max(0.05, obs_hit_rate * max(0.2, spd_scale))
            uptime = 1.0 - math.exp(-rate * dur_s)
            total += spct * uptime
        return total

    def _eff_crit_mult(cr_pct, base_cd_pct, oncrit_bonus, prev_1s, spd_scale=1.0):
        cr = max(0.0, min(1.0, cr_pct / 100.0))
        if cr <= 0.0:
            return 1.0
        dyn_bonus = 0.0
        if oncrit_bonus > 0.0 and prev_1s > 0.0:
            p_act = 1.0 - ((1.0 - cr) ** max(0.0, prev_1s * max(0.2, spd_scale)))
            dyn_bonus = oncrit_bonus * p_act
        return 1.0 + cr * ((base_cd_pct + dyn_bonus) / 100.0 - 1.0)

    for h in ucache["outHits"]:
        h_dmg = h.get("basisDmg", h["amount"])
        h_prev1s = float(h.get("prev1sHits") or 0.0)
        if h["isPenProc"] and pen_copies0 > 0:
            if pen_copies1 <= 0:
                continue
            d_atk = _delta_atk_for_hit(h)
            atk_scale = max(0.1, (h["atk0"] + d_atk) / max(1.0, h["atk0"]))
            # Penetration bonus hits (hitType=3) inherit ALL general dealtMult (e.g. 腐食/HP>=80%/毒), takenMult, crit, and ASPD
            df0_p = _dealt_factor(eff0, 3, h["hpPct"], h["vicStatuses"], h["vicBlocking"])
            df1_p = _dealt_factor(eff1, 3, h["hpPct"], h["vicStatuses"], h["vicBlocking"])
            dealt_r_p = df1_p / max(1e-6, df0_p)
            aspd_s = _aspd_ratio_for_hit(h)
            c0_p = min(climit, max(0.0, st0["critRateNoCap"] + (eff0["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff0["os_crit_3s"] if h["inOs3s"] else 0.0)))
            c1_p = min(climit, max(0.0, st1["critRateNoCap"] + (eff1["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff1["os_crit_3s"] if h["inOs3s"] else 0.0)))
            ec0_p = _eff_crit_mult(c0_p, st0["critDmg"], oncrit_cd0, h_prev1s, 1.0)
            ec1_p = _eff_crit_mult(c1_p, st1["critDmg"], oncrit_cd1, h_prev1s, aspd_s)
            crit_r_p = ec1_p / max(1e-6, ec0_p)
            total_dmg += h_dmg * (pen_copies1 / pen_copies0) * atk_scale * dealt_r_p * crit_r_p * aspd_s
            continue

        if h["isAs1Proc"] and as1_copies0 > 0:
            if as1_copies1 <= 0:
                continue
            d_os_atk = ch["atk_chassis"] * (1.0 + eff1["main_eng_atk_pct"] / 100.0) * ((eff1["os_atk_pct"] - eff0["os_atk_pct"]) / 100.0) if h["inOs"] else 0.0
            atk1 = max(1.0, h["atk0"] + _delta_atk_for_hit(h) + d_os_atk)
            pow1 = h["pow0"] * (atk1 / max(1.0, h["atk0"]))
            aspd_s = _aspd_ratio_for_hit(h)
            is_phys_h = h["hitType"] in (1, 5)
            shred_pct = _eff_shred_pct(eff1, is_phys_h, aspd_s)
            shred0_pct = _eff_shred_pct(eff0, is_phys_h, 1.0)
            raw_d = h["rawDef"] * max(0.5, 1.0 - (shred_pct - shred0_pct) / 100.0)
            eff_d1 = math.floor(raw_d * (100.0 - st1["penetration"]) / 100.0)
            base1 = max(math.floor(pow1 * 0.05), pow1 - eff_d1)
            base_ratio = max(0.05, base1 / h["base0"])
            df0_a = _dealt_factor(eff0, h["hitType"], h["hpPct"], h["vicStatuses"], h["vicBlocking"])
            df1_a = _dealt_factor(eff1, h["hitType"], h["hpPct"], h["vicStatuses"], h["vicBlocking"])
            dealt_r_a = df1_a / max(1e-6, df0_a)
            c0_a = min(climit, max(0.0, st0["critRateNoCap"] + (eff0["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff0["os_crit_3s"] if h["inOs3s"] else 0.0)))
            c1_a = min(climit, max(0.0, st1["critRateNoCap"] + (eff1["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff1["os_crit_3s"] if h["inOs3s"] else 0.0)))
            ec0_a = _eff_crit_mult(c0_a, st0["critDmg"], oncrit_cd0, h_prev1s, 1.0)
            ec1_a = _eff_crit_mult(c1_a, st1["critDmg"], oncrit_cd1, h_prev1s, aspd_s)
            crit_r_a = ec1_a / max(1e-6, ec0_a)
            total_dmg += h_dmg * (as1_copies1 / as1_copies0) * base_ratio * dealt_r_a * crit_r_a * aspd_s
            if h["hitType"] != 3:
                total_barrier_shred += h.get("count", 1.0) * pow1 * (as1_copies1 / as1_copies0) * aspd_s
            continue

        d_os_atk = ch["atk_chassis"] * (1.0 + eff1["main_eng_atk_pct"] / 100.0) * ((eff1["os_atk_pct"] - eff0["os_atk_pct"]) / 100.0) if h["inOs"] else 0.0
        atk1 = max(1.0, h["atk0"] + _delta_atk_for_hit(h) + d_os_atk)
        pow1 = h["pow0"] * (atk1 / max(1.0, h["atk0"]))
        aspd_ratio = _aspd_ratio_for_hit(h) if (h["isNormalCadence"] or h.get("isDebufferTraitProc")) else 1.0

        if h["hitType"] == 3:
            base1 = pow1
        else:
            is_phys_h = h["hitType"] in (1, 5)
            shred_pct = _eff_shred_pct(eff1, is_phys_h, aspd_ratio)
            shred0_pct = _eff_shred_pct(eff0, is_phys_h, 1.0)
            raw_d = h["rawDef"] * max(0.5, 1.0 - (shred_pct - shred0_pct) / 100.0)
            eff_d1 = math.floor(raw_d * (100.0 - st1["penetration"]) / 100.0)
            base1 = max(math.floor(pow1 * 0.05), pow1 - eff_d1)
        base_ratio = max(0.05, base1 / h["base0"])

        df0 = _dealt_factor(eff0, h["hitType"], h["hpPct"], h["vicStatuses"], h["vicBlocking"])
        df1 = _dealt_factor(eff1, h["hitType"], h["hpPct"], h["vicStatuses"], h["vicBlocking"])
        dealt_ratio = df1 / max(1e-6, df0)
        c0 = min(climit, max(0.0, st0["critRateNoCap"] + (eff0["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff0["os_crit_3s"] if h["inOs3s"] else 0.0)))
        c1 = min(climit, max(0.0, st1["critRateNoCap"] + (eff1["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff1["os_crit_3s"] if h["inOs3s"] else 0.0)))
        ec0 = _eff_crit_mult(c0, st0["critDmg"], oncrit_cd0, h_prev1s, 1.0)
        ec1 = _eff_crit_mult(c1, st1["critDmg"], oncrit_cd1, h_prev1s, aspd_ratio)
        crit_ratio = ec1 / max(1e-6, ec0)
        # Debuffer class trait (type=1093, 4x50% on-attack): both #16 pen-proc and #10/#11 AS1-proc trigger 4x50%
        # (AS1-proc ticks inherit the AS1 ATK snapshot and land up to 4s after AS1 ends)
        if h.get("isDebufferTraitProc"):
            in_as1_win = bool(h.get("inAs1") or h.get("inAs1Trail"))
            as1_c0 = as1_copies0 if in_as1_win else 0.0
            as1_c1 = as1_copies1 if in_as1_win else 0.0
            trait_proc_ratio = (1.0 + pen_copies1 + as1_c1) / max(1.0, 1.0 + pen_copies0 + as1_c0)
        else:
            trait_proc_ratio = 1.0

        total_dmg += h_dmg * base_ratio * dealt_ratio * crit_ratio * aspd_ratio * trait_proc_ratio
        if h["hitType"] != 3:
            total_barrier_shred += h.get("count", 1.0) * pow1 * aspd_ratio * trait_proc_ratio

    # Synthesize newly added #16 / #10 / #11 bonus hits when baseline had 0 copies
    if pen_copies0 == 0 and pen_copies1 > 0 and ucache["normalSamples"]:
        for h in ucache["normalSamples"]:
            cnt = h.get("count", 1.0)
            atk1 = max(1.0, h["atk0"] + _delta_atk_for_hit(h))
            df0_norm = _dealt_factor(eff0, h["hitType"], h["hpPct"], h["vicStatuses"], h["vicBlocking"])
            non_gear_dm = max(1.0, h.get("dealtMult0", 1.0) / max(1e-6, df0_norm))
            df1_pen = _dealt_factor(eff1, 3, h["hpPct"], h["vicStatuses"], h["vicBlocking"])
            c1_p = min(climit, max(0.0, st1["critRateNoCap"] + (eff1["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff1["os_crit_3s"] if h["inOs3s"] else 0.0)))
            aspd_s = _aspd_ratio_for_hit(h)
            ec1_p = _eff_crit_mult(c1_p, st1["critDmg"], oncrit_cd1, mean_prev1s, aspd_s)
            total_dmg += cnt * pen_copies1 * (0.10 * atk1) * (non_gear_dm * df1_pen) * max(0.2, h["takenMult"]) * ec1_p * aspd_s

    for bonus_key, b_ht in (("as1_bonus_phys_pct", 1), ("as1_bonus_mag_pct", 2)):
        if eff0[bonus_key] <= 0.0 and eff1[bonus_key] > 0.0 and ucache["normalSamples"]:
            for h in ucache["normalSamples"]:
                if not h["inAs1"]:
                    continue
                cnt = h.get("count", 1.0)
                atk1 = max(1.0, h["atk0"] + _delta_atk_for_hit(h))
                raw_p = atk1 * (eff1[bonus_key] / 100.0)
                eff_d = math.floor(h["rawDef"] * (100.0 - st1["penetration"]) / 100.0)
                df0_norm = _dealt_factor(eff0, h["hitType"], h["hpPct"], h["vicStatuses"], h["vicBlocking"])
                non_gear_dm = max(1.0, h.get("dealtMult0", 1.0) / max(1e-6, df0_norm))
                df1_b = _dealt_factor(eff1, b_ht, h["hpPct"], h["vicStatuses"], h["vicBlocking"])
                c1_b = min(climit, max(0.0, st1["critRateNoCap"] + (eff1["as1_crit_3s"] if h["inAs13s"] else 0.0) + (eff1["os_crit_3s"] if h["inOs3s"] else 0.0)))
                aspd_s = _aspd_ratio_for_hit(h)
                ec1_b = _eff_crit_mult(c1_b, st1["critDmg"], oncrit_cd1, mean_prev1s, aspd_s)
                b_dmg = cnt * max(raw_p * 0.05, raw_p - eff_d) * (non_gear_dm * df1_b) * max(0.2, h["takenMult"]) * ec1_b * aspd_s
                total_dmg += b_dmg
                total_barrier_shred += cnt * raw_p * aspd_s
    total_dmg = max(0.0, total_dmg)
    barrier_dps = max(0.0, total_barrier_shred) / max(1.0, float(ucache["duration"]))

    # 2) Survival & HP trajectory replay
    max_hp = st1["maxLife"]
    cur_hp = max_hp
    barrier = max_hp * (_total_start_barrier_pct(eff1) / 100.0) - st0["maxLife"] * (_total_start_barrier_pct(eff0) / 100.0)
    barrier = max(0.0, barrier)
    revives = list(ucache["passiveRevives"]) + list(eff1["revives"])
    revives_used = 0
    deaths = 0
    first_death_t = None
    min_hp_pct = 100.0
    total_mitigated_taken = 0.0
    net_heal_delta = 0.0

    hr_ratio = (st1["healRate"] / max(1.0, st0["healRate"])) if st0["healRate"] > 0 else (st1["healRate"] / 100.0)
    eva_factor = (1.0 - st1["evasion"] / 100.0) / max(0.01, 1.0 - st0["evasion"] / 100.0)

    # Periodic heal delta schedule from artifacts/mutates (including team-wide vanguard periodic heal auras)
    extra_heals = []
    dur = ucache["duration"]
    is_van_u = (ch["unit_ctx"].get("position") == 1)
    other_aura_cur = ch.get("other_team_aura0")
    other_aura_new = other_aura_cur if other_team_aura is None else other_team_aura
    for iv, pct in _effective_periodic_heals(eff1, other_aura_new, is_van_u):
        t_cur = iv
        while t_cur <= dur:
            extra_heals.append((t_cur, max_hp * (pct / 100.0) * (st1["healRate"] / 100.0)))
            t_cur += iv
    for iv, pct in _effective_periodic_heals(eff0, other_aura_cur, is_van_u):
        t_cur = iv
        while t_cur <= dur:
            extra_heals.append((t_cur, -st0["maxLife"] * (pct / 100.0) * (st0["healRate"] / 100.0)))
            t_cur += iv
    if eff1["os_regen_3s_pct"] != eff0["os_regen_3s_pct"]:
        dpct = eff1["os_regen_3s_pct"] - eff0["os_regen_3s_pct"]
        for s in ucache["osStamps"]:
            for dt_s in (1.0, 2.0, 3.0):
                if s + dt_s <= dur:
                    extra_heals.append((s + dt_s, max_hp * (dpct / 100.0)))

    rev_windows = ucache.get("revWindows") or []
    rev_ratio = float(ucache.get("revRatio") or 0.0)
    def _in_rev_win(t_val):
        return any(ws <= t_val <= we for ws, we in rev_windows)

    merged = list(ucache["incStream"]) + [{"t": t0, "kind": "extra_heal", "amount": a0} for t0, a0 in extra_heals]
    merged.sort(key=lambda x: x["t"])

    for ev in merged:
        t = ev["t"]
        k = ev["kind"]
        if k == "maxhp_scale":
            old_m = max_hp
            max_hp = max(1.0, max_hp * ev["scale"])
            if max_hp > old_m:
                cur_hp = max(cur_hp, min(max_hp, cur_hp + (max_hp - old_m)))
            # Verified from real-battle telemetry: when temporary MaxHP buff (e.g. モネモネ OS) expires,
            # overflow CurrentLife is retained until damaged down (never clamped to lower max_hp).
        elif k == "barrier_set":
            barrier = max(barrier, ev["life"])
        elif k == "heal":
            # Self maxHP%-based heals scale with maxLife ratio too
            hp_scale = (st1["maxLife"] / max(1.0, st0["maxLife"])) if ev["fromSelf"] else 1.0
            h_amt = ev["amount"] * hr_ratio * hp_scale
            actual_gain = max(0.0, min(max_hp - cur_hp, h_amt))
            cur_hp += actual_gain
            net_heal_delta += actual_gain
        elif k == "extra_heal":
            in_rev = (rev_ratio > 0.0 and _in_rev_win(t))
            if ev["amount"] >= 0:
                h_nom = ev["amount"]
                gain = max(0.0, min(max_hp - cur_hp, h_nom))
                cur_hp += gain
                net_heal_delta += gain
                if in_rev and h_nom > 0.0:
                    # Verified reversal law: hurt unit nets gain - rev_ratio*h_nom (-20% at 1.2x), full-HP unit nets -120%
                    r_dmg = h_nom * rev_ratio
                    cur_hp -= r_dmg
                    total_mitigated_taken += r_dmg
                    net_heal_delta -= r_dmg
            else:
                h_rem = -ev["amount"]
                if in_rev and h_rem > 0.0:
                    if cur_hp >= max_hp - 1.0:
                        saved = h_rem * rev_ratio
                        cur_hp = min(max_hp, cur_hp + saved)
                        total_mitigated_taken = max(0.0, total_mitigated_taken - saved)
                        net_heal_delta += saved
                    else:
                        net_saved = h_rem * (rev_ratio - 1.0)
                        cur_hp = min(max_hp, max(1.0, cur_hp + net_saved))
                        total_mitigated_taken = max(0.0, total_mitigated_taken - h_rem * rev_ratio)
                        net_heal_delta += net_saved
                else:
                    cur_hp = max(1.0, cur_hp - h_rem)
                    net_heal_delta -= h_rem
        elif k == "rev":
            # Reversal damage scales with healRate change (ignores defense/barrier/evasion!)
            r_amt = ev["amount"] * hr_ratio
            cur_hp -= r_amt
            total_mitigated_taken += r_amt
            net_heal_delta -= r_amt
        elif k == "dmg":
            hp_pct_now = (cur_hp * 100.0 / max_hp) if max_hp > 0 else 0.0
            in_os3 = _in_any_window(t, ucache["osStamps"], 3.0)
            tf0 = _taken_factor(eff0, ev["hitType"], hp_pct_now, in_os3)
            tf1 = _taken_factor(eff1, ev["hitType"], hp_pct_now, in_os3)
            t_ratio = (tf1 / max(1e-4, tf0)) if tf0 > 0 else tf1

            # Defense delta
            def_ratio = 1.0
            if ev["hitType"] != 3 and ev["pow"] > 0 and ev["base"] > 0:
                if ev["hitType"] in (1, 5):
                    d_def = (st1["def"] - st0["def"]) + (ch["def_chassis"] * eff1["low50_def_pct"] / 100.0 if hp_pct_now <= 50.0 else 0.0)
                else:
                    d_def = st1["mdef"] - st0["mdef"]
                new_b = max(ev["pow"] * 0.05, ev["base"] - d_def)
                def_ratio = max(0.05, new_b / ev["base"])

            d_amt = ev["amount"] * def_ratio * t_ratio * eva_factor
            if ev["hitType"] != 3 and barrier > 0.0:
                # Verified from real-battle shieldTrace & ApplyBarrierDamage(int power):
                # Barrier drains by raw `pow` (evasion still protects it; defense/dealt/taken mults do NOT).
                bar_hit = (ev["pow"] if ev["pow"] > 0.0 else ev["amount"]) * eva_factor
                if barrier >= bar_hit:
                    barrier -= bar_hit
                    hp_loss = 0.0
                else:
                    rem_frac = (bar_hit - barrier) / max(1e-9, bar_hit)
                    barrier = 0.0
                    hp_loss = d_amt * rem_frac
            else:
                hp_loss = d_amt
            total_mitigated_taken += hp_loss
            cur_hp -= hp_loss

        if k in ("dmg", "rev", "extra_heal"):
            if cur_hp <= 0.0:
                if revives:
                    rev_pct = revives.pop(0)
                    revives_used += 1
                    cur_hp = max_hp * (rev_pct / 100.0)
                else:
                    deaths += 1
                    if first_death_t is None:
                        first_death_t = t
                    cur_hp = 0.0
            pct_now = max(0.0, min(100.0, cur_hp * 100.0 / max(1.0, max_hp)))
            if pct_now < min_hp_pct:
                min_hp_pct = pct_now
            if deaths > 0 and not revives:
                # Remains down until comeback (modeled fully in L2; L1 records collapse point)
                break

    end_hp_pct = 0.0 if deaths > 0 else max(0.0, min(100.0, cur_hp * 100.0 / max(1.0, max_hp)))

    # Effective Survival / EHP composite metric
    revive_pool_mult = 1.0 + sum(eff1["revives"]) / 100.0 + (0.12 if eff1["comeback_short_pct"] > 0 else 0.0)
    dmg_red_est = _taken_factor(eff1, 1, 50.0, False) * 0.5 + _taken_factor(eff1, 2, 50.0, False) * 0.5
    eva_e = 1.0 / max(0.01, 1.0 - st1["evasion"] / 100.0)
    ehp_theoretical = st1["maxLife"] * revive_pool_mult * eva_e / max(0.15, dmg_red_est)
    surv_bonus = (min_hp_pct * 0.6 + end_hp_pct * 0.4) if deaths == 0 else (-200.0 + (first_death_t or 0.0) * 3.0)

    return {
        "stats": st1,
        "expectedDamage": total_dmg,
        "barrierDps": barrier_dps,
        "expectedTaken": total_mitigated_taken,
        "minHpPct": min_hp_pct,
        "endHpPct": end_hp_pct,
        "deaths": deaths,
        "firstDeathTime": first_death_t,
        "revivesUsed": revives_used,
        "netHealDelta": net_heal_delta,
        "ehpIndex": ehp_theoretical,
        "survivalScore": ehp_theoretical * (1.0 + surv_bonus / 300.0),
    }


def _score_candidate(res, base_res, objective):
    if objective == "dps":
        eff = res["stats"]["eff"]
        util = eff["os_first_cd_pct"] * 0.002 + eff["os_team_aspd_10s"] * 0.003
        return res["expectedDamage"] * (1.0 + util) + res["stats"]["maxLife"] * 0.01
    if objective == "ehp":
        return res["survivalScore"]
    # balanced (frontline bruiser): Cobb-Douglas geometric trade-off prevents sacrificing >50% DPS for pure tankiness
    d_norm = max(0.05, res["expectedDamage"] / max(1.0, base_res["expectedDamage"]))
    s_norm = max(0.05, min(2.2, res["survivalScore"] / max(1.0, base_res["survivalScore"])))
    return (d_norm ** 0.72) * (s_norm ** 0.28)


def choose_unit_objective(actor, requested_obj):
    if requested_obj in ("dps", "ehp", "balanced"):
        return requested_obj
    prof = actor.get("profile") or {}
    pos = prof.get("position") or 2
    job = str(prof.get("job") or "")
    atk_range = int((prof.get("base") or {}).get("range") or 0)
    dealt = float(actor.get("dealt") or 0)
    taken = float(actor.get("taken") or 0)
    if "シールダー" in job or "ガーディアン" in job:
        return "ehp"
    if pos == 1:
        # Ranged vanguard (e.g. ブラヴァ range=530) with low taken acts primarily as DPS/bruiser
        if atk_range >= 250 and dealt > 300_000 and taken < dealt * 0.4:
            return "balanced"
        if taken >= max(80_000, dealt * 0.8) or dealt < 400_000:
            return "ehp"
        return "balanced"
    return "dps"


def _classify_loadout_change_cost(cur_l, new_l):
    """Classify real in-game reforging cost of switching from cur_l to new_l.

    Artifact swaps are cheap/reversible; swapping main engravings or rolling mutate sub-stats
    has real in-game resource cost and must clear a meaningful ROI threshold.
    """
    if cur_l is None or new_l is None:
        return {"tier": "ZERO_CHANGE", "label": "保持现装", "artChanges": 0, "mainEngChanges": 0, "mutChanges": 0}
    c_arts = collections.Counter(cur_l.artifacts or [])
    n_arts = collections.Counter(new_l.artifacts or [])
    art_chg = sum((n_arts - c_arts).values())
    c_mains = collections.Counter(int(e.get("id") or 0) for e in (cur_l.engravings or []))
    n_mains = collections.Counter(int(e.get("id") or 0) for e in (new_l.engravings or []))
    main_chg = sum((n_mains - c_mains).values())
    c_muts = collections.Counter(int(m) for e in (cur_l.engravings or []) for m in (e.get("mutates") or []))
    n_muts = collections.Counter(int(m) for e in (new_l.engravings or []) for m in (e.get("mutates") or []))
    mut_chg = sum((n_muts - c_muts).values())
    # Also check if same multiset of mutates moved between different main engravings
    if main_chg == 0 and mut_chg == 0:
        c_pairs = sorted((int(e.get("id") or 0), tuple(sorted(int(m) for m in (e.get("mutates") or [])))) for e in (cur_l.engravings or []))
        n_pairs = sorted((int(e.get("id") or 0), tuple(sorted(int(m) for m in (e.get("mutates") or [])))) for e in (new_l.engravings or []))
        if c_pairs != n_pairs:
            mut_chg = 1
    if art_chg == 0 and main_chg == 0 and mut_chg == 0:
        return {"tier": "ZERO_CHANGE", "label": "保持现装", "artChanges": 0, "mainEngChanges": 0, "mutChanges": 0}
    if main_chg == 0 and mut_chg == 0:
        return {"tier": "ARTIFACT_ONLY", "label": f"低成本:仅换神器×{art_chg}", "artChanges": art_chg, "mainEngChanges": 0, "mutChanges": 0}
    parts = []
    if main_chg > 0:
        parts.append(f"换主刻印×{main_chg}")
    if mut_chg > 0:
        parts.append(f"洗副词条×{mut_chg}")
    if art_chg > 0:
        parts.append(f"换神器×{art_chg}")
    return {
        "tier": "ENGRAVING_REFORGE",
        "label": "高成本:" + "/".join(parts),
        "artChanges": art_chg,
        "mainEngChanges": main_chg,
        "mutChanges": mut_chg,
    }


def optimize_unit_l1(data, actor, catalog, objective="auto", lock_artifacts=False,
                     exclude_teammate_unique=True, inventory=None, top_k=5):
    ucache = prepare_unit_l1_cache(data, actor, catalog)
    obj = choose_unit_objective(actor, objective)
    cur_loadout = ucache["loadout0"]
    base_eval = evaluate_loadout_l1(ucache, catalog, cur_loadout)

    # Build legal artifact pairs (ignore duplicate keys belonging to the same unit)
    teammate_uniques = set()
    if exclude_teammate_unique:
        self_keys = ucache["allKeys"]
        for other in data.get("actors") or []:
            if other.get("team") == actor.get("team") and other.get("key") not in self_keys:
                for ab in other.get("abilities") or []:
                    if ab.get("slotName") == "神器" or ab.get("slot") == 9:
                        aid = ab.get("id")
                        ar = catalog.artifacts_by_id.get(aid)
                        if ar and ar.get("isUnique"):
                            teammate_uniques.add(ar.get("seriesId", aid))

    raw_owned = (inventory.get("ownedArtifactIds") or []) if isinstance(inventory, dict) else []
    has_owned_filter = isinstance(inventory, dict) and ("ownedArtifactIds" in inventory) and len(raw_owned) > 0
    owned_ids = None
    inv_stats = None
    if has_owned_filter:
        owned_ids = set()
        for x in raw_owned:
            try:
                owned_ids.add(int(x))
            except (TypeError, ValueError):
                pass
        top_art_ids = {r["id"] for r in (catalog.top_artifacts or [])}
        inv_stats = {
            "requested": len(set(raw_owned)),
            "matchedInCatalog": sum(1 for aid in owned_ids if aid in catalog.artifacts_by_id),
            "matchedInCandidates": sum(1 for aid in owned_ids if aid in top_art_ids),
        }
    art_counts = (inventory.get("artifactCounts") or {}) if isinstance(inventory, dict) else {}
    max_eng_lv = int(inventory.get("maxEngravingLevel", 5)) if isinstance(inventory, dict) else 5

    if lock_artifacts or not catalog.top_artifacts:
        art_pairs = [tuple(cur_loadout.artifacts)]
    else:
        cand_arts = []
        for r in catalog.top_artifacts:
            aid = r["id"]
            sid = r.get("seriesId", aid)
            if sid in teammate_uniques:
                continue
            if owned_ids is not None and aid not in owned_ids:
                continue
            cand_arts.append(r)
        if inv_stats is not None:
            inv_stats["usableAfterTeammateUnique"] = len(cand_arts)
        art_pairs = []
        if cur_loadout.artifacts:
            art_pairs.append(tuple(cur_loadout.artifacts))
        for i in range(len(cand_arts)):
            r1 = cand_arts[i]
            a1 = r1["id"]
            txt1 = str(r1.get("text") or "")
            can_dup = (not r1.get("isUnique")) and ("重複しない" not in txt1)
            if str(a1) in art_counts and int(art_counts[str(a1)]) < 2:
                can_dup = False
            if can_dup:
                art_pairs.append((a1, a1))
            for j in range(i + 1, len(cand_arts)):
                art_pairs.append((a1, cand_arts[j]["id"]))
        art_pairs = list(dict.fromkeys(art_pairs))

    # Legal main engravings & mutates (same main engraving cannot be equipped twice on one unit: e1 != e2)
    pos = ucache["chassis"]["unit_ctx"]["position"]
    eng_ids = sorted(catalog.engraving_abilities.keys())
    main_pairs = []
    for i in range(len(eng_ids)):
        for j in range(i + 1, len(eng_ids)):
            main_pairs.append((eng_ids[i], eng_ids[j]))

    legal_muts = [
        mid for mid, mr in sorted(catalog.mutates.items())
        if not (mr.get("conditionCategory") == 1 and pos != 1)
    ]

    # Rank individual mutates on this unit to pick top relevant substats without losing synergies
    if legal_muts and eng_ids:
        probe_eng = cur_loadout.engravings[0]["id"] if cur_loadout.engravings else eng_ids[0]
        mut_scores = []
        for mid in legal_muts:
            tl = Loadout(artifacts=list(cur_loadout.artifacts), engravings=[{"id": probe_eng, "level": max_eng_lv, "mutates": [mid]}], runtime_art_objs=cur_loadout.runtime_art_objs)
            ev = evaluate_loadout_l1(ucache, catalog, tl)
            mut_scores.append((_score_candidate(ev, base_eval, obj), mid))
        mut_scores.sort(reverse=True)
        top_muts = [mid for _, mid in mut_scores[:9]]
        # Always include HP%->ATK (#25), DEF->ATK (#23/#24), and AS1+20% (#10/#11) when relevant
        special_pool = [25, 23, 24, 16, 2, 1, 5, 28]
        if ucache.get("hasDebufferTrait") or ucache.get("as1Stamps"):
            special_pool.extend([10, 11])
        for special_m in special_pool:
            if special_m in legal_muts and special_m not in top_muts:
                top_muts.append(special_m)
        top_muts = top_muts[:12]
    else:
        top_muts = []

    mut_2combos = []
    for i in range(len(top_muts)):
        for j in range(i + 1, len(top_muts)):
            mut_2combos.append([top_muts[i], top_muts[j]])
    if not mut_2combos:
        mut_2combos = [[]]

    # Stage 1A: Screen all artifact pairs holding current engravings fixed
    scored_arts = []
    for ap in art_pairs:
        tl = Loadout(artifacts=list(ap), engravings=cur_loadout.engravings, runtime_art_objs=cur_loadout.runtime_art_objs)
        ev = evaluate_loadout_l1(ucache, catalog, tl)
        scored_arts.append((_score_candidate(ev, base_eval, obj), ap))
    scored_arts.sort(key=lambda x: x[0], reverse=True)
    elite_arts = [ap for _, ap in scored_arts[:10]]
    if tuple(cur_loadout.artifacts) not in elite_arts and cur_loadout.artifacts:
        elite_arts.append(tuple(cur_loadout.artifacts))

    # Stage 1B: Screen main engraving pairs with best single mutate pair
    best_mp0 = mut_2combos[0]
    scored_mains = []
    base_ap = elite_arts[0] if elite_arts else ()
    for mp in main_pairs:
        eg_list = [{"id": mp[0], "level": max_eng_lv, "mutates": best_mp0}, {"id": mp[1], "level": max_eng_lv, "mutates": best_mp0}]
        tl = Loadout(artifacts=list(base_ap), engravings=eg_list, runtime_art_objs=cur_loadout.runtime_art_objs)
        ev = evaluate_loadout_l1(ucache, catalog, tl)
        scored_mains.append((_score_candidate(ev, base_eval, obj), mp))
    scored_mains.sort(key=lambda x: x[0], reverse=True)
    elite_mains = [mp for _, mp in scored_mains[:10]]

    # Screen symmetric & asymmetric mutate 4-tuples on top main engraving pair
    top_mp = elite_mains[0] if elite_mains else None
    elite_mut_quads = []
    if top_mp:
        mquad_scores = []
        for mc in mut_2combos:
            eg_list = [{"id": top_mp[0], "level": max_eng_lv, "mutates": mc}, {"id": top_mp[1], "level": max_eng_lv, "mutates": mc}]
            tl = Loadout(artifacts=list(base_ap), engravings=eg_list, runtime_art_objs=cur_loadout.runtime_art_objs)
            ev = evaluate_loadout_l1(ucache, catalog, tl)
            mquad_scores.append((_score_candidate(ev, base_eval, obj), (mc, mc)))
        mquad_scores.sort(key=lambda x: x[0], reverse=True)
        top_halves = [q[0] for _, q in mquad_scores[:5]]
        seen_q = set()
        for h1 in top_halves:
            for h2 in top_halves:
                key_q = tuple(sorted((tuple(h1), tuple(h2))))
                if key_q not in seen_q:
                    seen_q.add(key_q)
                    elite_mut_quads.append((h1, h2))
    else:
        elite_mut_quads = [([], [])]

    # Stage 2: Joint cross-evaluation over Elite Artifacts x Elite Mains x Elite Mutate Quads
    candidates = {}
    for ap in elite_arts:
        if not elite_mains:
            tl = Loadout(artifacts=list(ap), engravings=[], runtime_art_objs=cur_loadout.runtime_art_objs)
            ev = evaluate_loadout_l1(ucache, catalog, tl)
            sc = _score_candidate(ev, base_eval, obj)
            candidates[(tuple(sorted(ap)), ())] = (sc, tl, ev)
            continue
        for mp in elite_mains[:8]:
            for mq1, mq2 in elite_mut_quads[:6]:
                eg_list = [
                    {"id": mp[0], "level": max_eng_lv, "mutates": list(mq1)},
                    {"id": mp[1], "level": max_eng_lv, "mutates": list(mq2)},
                ]
                sig_e = tuple(sorted((mp[0], tuple(sorted(mq1))) if i == 0 else (mp[1], tuple(sorted(mq2))) for i in (0, 1)))
                sig = (tuple(sorted(ap)), sig_e)
                if sig in candidates:
                    continue
                tl = Loadout(artifacts=list(ap), engravings=eg_list, runtime_art_objs=cur_loadout.runtime_art_objs)
                ev = evaluate_loadout_l1(ucache, catalog, tl)
                sc = _score_candidate(ev, base_eval, obj)
                candidates[sig] = (sc, tl, ev)

    ranked = sorted(candidates.values(), key=lambda x: x[0], reverse=True)
    base_score = _score_candidate(base_eval, base_eval, obj)

    top_out = []
    for sc, tl, ev in ranked[:top_k]:
        d_dmg_pct = ((ev["expectedDamage"] - base_eval["expectedDamage"]) * 100.0 / base_eval["expectedDamage"]) if base_eval["expectedDamage"] > 0 else 0.0
        d_ehp_pct = ((ev["ehpIndex"] - base_eval["ehpIndex"]) * 100.0 / base_eval["ehpIndex"]) if base_eval["ehpIndex"] > 0 else 0.0
        d_bar_pct = ((ev["barrierDps"] - base_eval["barrierDps"]) * 100.0 / base_eval["barrierDps"]) if base_eval.get("barrierDps", 0.0) > 0 else 0.0
        top_out.append({
            "score": sc,
            "scoreDeltaPct": ((sc - base_score) * 100.0 / abs(base_score)) if base_score else 0.0,
            "loadout": tl,
            "eval": ev,
            "dmgDeltaPct": d_dmg_pct,
            "ehpDeltaPct": d_ehp_pct,
            "barrierDeltaPct": d_bar_pct,
            "swapCost": _classify_loadout_change_cost(cur_loadout, tl),
        })

    return {
        "unit": ucache["name"],
        "key": ucache["key"],
        "objective": obj,
        "currentLoadout": cur_loadout,
        "baselineEval": base_eval,
        "baselineScore": base_score,
        "evaluatedCount": len(candidates) + len(scored_arts) + len(scored_mains),
        "inventory": inv_stats,
        "shieldObs": ucache.get("shieldObs") or {},
        "survivalObs": ucache.get("survivalObs") or {},
        "topCandidates": top_out,
    }


# ---------------------------------------------------------------------------
# 5. L2 Discrete-Event Timeline Monte Carlo Simulator (CRN Variance-Reduced)
# ---------------------------------------------------------------------------

def _parse_skill_spec(sk, unit_pos, catalog=None):
    desc = str(sk.get("desc") or "")
    kind = sk.get("kind") or "自动1"
    name = sk.get("name") or ""
    auto_act = (
        bool(catalog.is_auto_over_skill(sk.get("id"), name, desc))
        if (kind == "奥义" and catalog is not None)
        else ("自動で発動" in desc)
    )
    spec = {
        "id": sk.get("id"),
        "kind": kind,
        "name": name,
        "autoActivate": auto_act,
        "firstCool": max(0.5, float(sk.get("firstCool") or 8.0)),
        "cool": max(1.5, float(sk.get("cool") or 12.0)),
        "duration": float(sk.get("duration") or 0.0),
        "atkRateNext": 0.0,
        "atkRateDur": 0.0,
        "hpToAtkNext": 0.0,
        "hpToAtkDur": 0.0,
        "teamHpBuff": 0.0,
        "vanTempHpBuff": 0.0,
        "vanHpPerm": 0.0,
        "selfHpBuff": 0.0,
        "defBuff": 0.0,
        "mdefBuff": 0.0,
        "barrierAtkMult": 0.0,
        "barrierMaxHpPct": 0.0,
        "healAtkMult": 0.0,
        "healSelfMaxHpPct": 0.0,
        "healCitadelPct": 0.0,
        "bilateralTargetAtkHeal": 0.0,
        "bilateralRegenPct": 0.0,
        "stopSec": 0.0,
        "freezeDur": 0.0,
        "freezeStopChance": 0.0,
        "blindChance": 0.0,
        "freezeExecChance": 0.0,
        "cleanseFrzPetSec": 0.0,
        "immuneStunMadness": False,
        "periodicAs1Sec": 0.0,
        "aoeFrzPetDur": 0.0,
        "aoeFrzPetVuln": 0.0,
        "instantDmgMult": 0.0,
        "instantDmgHitType": 1,
        "frozenBonusMagMult": 0.0,
        "buffDur": 0.0,
        "castPauseSec": 0.0,
        "locksNormal": ("通常回復/攻撃を行わなくなる" in desc or "回復と攻撃を行わなくなる" in desc),
        "warifuri": ("割り振" in desc),
        "windupSec": 0.0,
        "hits": 1,
        "targets": 1,
        "extraTargets": 0,
    }
    m = re.search(r"次回攻撃時のみ攻撃力\+(\d+)%", desc)
    if m:
        spec["atkRateNext"] = float(m.group(1))
    m = re.search(r"\d+秒間.*攻撃力\+(\d+)%", desc)
    if m:
        spec["atkRateDur"] = float(m.group(1))
    m = re.search(r"次回攻撃時のみ.*現在耐久の(\d+)%分の値を攻撃力に加算", desc)
    if m:
        spec["hpToAtkNext"] = float(m.group(1))
    else:
        m = re.search(r"現在耐久の(\d+)%分の値を攻撃力に加算", desc)
        if m:
            spec["hpToAtkDur"] = float(m.group(1))
    m = re.search(r"前衛全ての最大耐久が永続で(\d+)%上昇", desc)
    if m:
        spec["vanHpPerm"] = float(m.group(1))
    m = re.search(r"(?:味方ヴァイス全て|味方全体)の最大耐久\+(\d+)%", desc)
    if m:
        spec["teamHpBuff"] = float(m.group(1))
    m = re.search(r"前衛全ての最大耐久\+(\d+)%", desc)
    if m:
        spec["vanTempHpBuff"] = float(m.group(1))
    if "効果時間無限、最大耐久+150%" in desc:
        spec["selfHpBuff"] = 150.0
        spec["duration"] = 999.0
    elif "最大耐久+60%" in desc:
        spec["selfHpBuff"] = 60.0
    m_inst_buf = re.search(r"最大耐久\+(\d+)%、攻撃力\+(\d+)%の効果を(\d+)秒間付与", desc)
    if m_inst_buf and spec["duration"] <= 0.0:
        spec["selfHpBuff"] = float(m_inst_buf.group(1))
        spec["atkRateDur"] = float(m_inst_buf.group(2))
        spec["buffDur"] = float(m_inst_buf.group(3))
    m_inst_dmg = re.search(r"現在攻撃力の(\d+)%分の(物理|魔法)ダメージを与え", desc)
    if m_inst_dmg:
        spec["instantDmgMult"] = float(m_inst_dmg.group(1)) / 100.0
        spec["instantDmgHitType"] = 1 if m_inst_dmg.group(2) == "物理" else 2
    m_frz_bonus = re.search(r"既に凍結状態の場合は、現在攻撃力の(\d+)%分の追加魔法ダメージ", desc)
    if m_frz_bonus:
        spec["frozenBonusMagMult"] = float(m_frz_bonus.group(1)) / 100.0
    if "スタン" in desc and "狂気" in desc and "無効化" in desc:
        spec["immuneStunMadness"] = True
    m_per_as1 = re.search(r"(\d+)秒毎にオートスキル1の効果が発動", desc)
    if m_per_as1:
        spec["periodicAs1Sec"] = float(m_per_as1.group(1))
    m = re.search(r"物理防御力\+(\d+)%", desc)
    if m:
        spec["defBuff"] = float(m.group(1))
    m = re.search(r"魔法防御力\+(\d+)%", desc)
    if m:
        spec["mdefBuff"] = float(m.group(1))
    m = re.search(r"現在攻撃力の(\d+)[%％]分のバリア", desc)
    if m:
        spec["barrierAtkMult"] = float(m.group(1)) / 100.0
    m = re.search(r"最大耐久の(\d+)%分のバリア", desc)
    if m:
        spec["barrierMaxHpPct"] = float(m.group(1)) / 100.0
    if "城壁以外の敵と前衛全て" in desc:
        m = re.search(r"現在攻撃力の(\d+)%分回復", desc)
        if m:
            spec["bilateralTargetAtkHeal"] = float(m.group(1)) / 100.0
        m2 = re.search(r"3秒毎に対象の最大耐久の(\d+)%分回復", desc)
        if m2:
            spec["bilateralRegenPct"] = float(m2.group(1)) / 100.0
    else:
        if "攻撃力+400%" in desc and "700%分回復" in desc:
            spec["healAtkMult"] = 35.0  # (1 + 4.0) * 7.0x
        else:
            m = re.search(r"攻撃力の(\d+)[%％]分回復", desc)
            if m:
                spec["healAtkMult"] = float(m.group(1)) / 100.0
    m = re.search(r"発動時、最大耐久の(\d+)%分回復", desc)
    if m:
        spec["healSelfMaxHpPct"] = float(m.group(1)) / 100.0
    m = re.search(r"城壁を最大耐久の(\d+)%分回復", desc)
    if m:
        spec["healCitadelPct"] = float(m.group(1)) / 100.0
    m = re.search(r"(\d+)連続(?:範囲|魔法)?攻撃", desc)
    if m:
        spec["hits"] = int(m.group(1))
    m = re.search(r"攻撃対象数\+(\d+)", desc)
    if m:
        spec["extraTargets"] = int(m.group(1))
        spec["targets"] += int(m.group(1))
    m_ht = re.search(r"回復/攻撃対象数が(\d+)体", desc)
    if m_ht:
        spec["targets"] = max(spec["targets"], int(m_ht.group(1)))
    if "指定した範囲内の敵" in desc:
        spec["targets"] = max(spec["targets"], 4)
    if "周囲の敵全て" in desc or "範囲魔法攻撃" in desc or "範囲攻撃" in desc:
        spec["targets"] = max(spec["targets"], 2)
    if "凍結" in desc and "停止" in desc and ("確率で" in desc or "両状態" in desc):
        spec["freezeStopChance"] = 0.70 if "高確率" in desc else (0.45 if "中確率" in desc else 0.25)
        m_fd = re.search(r"(\d+(?:\.\d+)?)秒間[^。]*凍結", desc)
        fd_v = float(m_fd.group(1)) if m_fd else 4.5
        spec["freezeDur"] = fd_v
        spec["stopSec"] = fd_v
    elif "停止" in desc:
        spec["stopSec"] = 5.0
    if "暗闇" in desc:
        spec["blindChance"] = 0.25
    if "凍結状態の敵に攻撃した場合" in desc and "即死" in desc:
        spec["freezeExecChance"] = 0.35 if "中確率" in desc else 0.15
    if "石化" in desc and "凍結" in desc and "無効化" in desc:
        m_imm = re.search(r"(\d+)秒間無効化", desc)
        spec["cleanseFrzPetSec"] = float(m_imm.group(1)) if m_imm else 5.0
    if "石化" in desc and "凍結" in desc and "被ダメージがそれぞれ" in desc:
        m_dur = re.search(r"(\d+)秒間.*被ダメージがそれぞれ", desc)
        m_pct = re.search(r"被ダメージがそれぞれ(\d+)%増加", desc)
        spec["aoeFrzPetDur"] = float(m_dur.group(1)) if m_dur else 8.0
        spec["aoeFrzPetVuln"] = (float(m_pct.group(1)) / 100.0) if m_pct else 0.40
        spec["castPauseSec"] = 3.5  # Verified from 012-014 exports: ク＝ルヴィ OS pauses normal heals ~3.5s
    if spec["vanHpPerm"] > 0.0 and spec["barrierMaxHpPct"] > 0.0:
        # Verified from real-battle shieldTrace/hpTrace: シャーコット OS lands ~1.3s after cast
        spec["windupSec"] = 1.3
    return spec


def _extract_passive_os_first_cd_mult(actor):
    """Return multiplicative first-OS-CD factor from character non-gear Passive type=1038 talents.

    Verified from real exports on シャーコット (firstCool=15s, passive 1038 p=[50,1,0]):
      - 0x -10% engraving -> 15 * 0.50 * 1.00 = 7.50s (observed 7.47-7.53s)
      - 1x -10% engraving -> 15 * 0.50 * 0.90 = 6.75s (observed 6.73s)
      - 2x -10% engraving -> 15 * 0.50 * 0.80 = 6.00s (observed 6.03-6.07s)
    """
    abs_list = actor.get("abilities") or []
    prof = actor.get("profile") or {}
    if not abs_list and actor.get("kind") == "P" and prof.get("unitId") == 30:
        return 0.50  # GC'd enemy シャーコット fallback (狂乱の芳香破 -50%)
    mult = 1.0
    for ab in abs_list:
        is_gear = (ab.get("slotName") in ("神器", "刻印")) or (ab.get("slot") in (9, 10))
        if is_gear:
            continue
        for t in ab.get("talents") or []:
            if t.get("type") != 1038:
                continue
            if str(t.get("timing") or "") != "Passive":
                continue
            if "GiveTalent" in str(t.get("cond") or ""):
                continue
            p = t.get("p") or []
            if not p:
                continue
            pv = float(p[0])
            # p[1] == 1 denotes OverSkill first-CD reduction (e.g. [50, 1, 0])
            if pv > 0.0 and (len(p) < 2 or int(p[1]) == 1):
                mult *= max(0.15, 1.0 - pv / 100.0)
    return max(0.15, mult)


_ATTR_ADVANTAGE_PAIRS = frozenset(((2, 4), (4, 5), (5, 3), (3, 2)))


def _attr_advantage_mult(atk_attr_id, vic_attr_id):
    """Elemental advantage multiplier (2.0x on advantage, 1.0x otherwise; 2=火->4=風->5=土->3=水->2=火)."""
    return 2.0 if (int(atk_attr_id or 0), int(vic_attr_id or 0)) in _ATTR_ADVANTAGE_PAIRS else 1.0


def build_l2_template(data, catalog, env, loadout_overrides=None, os_delay_overrides=None):
    """Extract bilateral actor templates calibrated from the battle export."""
    loadout_overrides = loadout_overrides or {}  # (team, name) or name -> Loadout
    os_delay_overrides = os_delay_overrides or {}  # (team, name) or name -> {"delaySec": float, "firstCastSec": float|None}
    dur_obs = max(10.0, float(data.get("duration") or 35.0))
    max_sim_sec = min(120.0, max(45.0, dur_obs * 1.45)) if env["isPvp"] else max(60.0, dur_obs)

    est = env.get("_eventStats") or {}
    first_act = est.get("firstAct") or {}
    dmg_count = est.get("dmgCount") or {}
    heal_count = est.get("healCount") or {}
    norm_atk_times = est.get("normAtkTimes") or {}
    heal_act_times = est.get("healActTimes") or {}
    emp_skill_med = est.get("empSkillMult") or {}
    emp_vic_tm_med = est.get("empVicTakenMult") or {}

    units = []
    events = data.get("events") or []
    mode_hp_scale = _infer_mode_hp_scale(data)
    grouped_actors = _group_non_summon_actors(data)
    team_cur_loadouts = {1: {}, 2: {}}
    team_cand_loadouts = {1: {}, 2: {}}
    team_actors_by_side = {1: [], 2: []}
    prepped = []
    for a, all_keys in grouped_actors:
        k = a.get("key")
        name = a.get("name") or f"#{k}"
        team = 1 if a.get("team") == 1 else 2
        kind = a.get("kind") or ("P" if team == 1 else "E")
        cur_l = extract_actor_loadout(a, catalog)
        cand_l = loadout_overrides.get((team, name)) or loadout_overrides.get(name) or cur_l
        if kind != "C":
            team_cur_loadouts[team][name] = cur_l
            team_cand_loadouts[team][name] = cand_l
            team_actors_by_side[team].append(a)
        prepped.append((a, all_keys, k, name, team, kind, cur_l, cand_l))

    for a, all_keys, k, name, team, kind, cur_l, cand_l in prepped:
        prof = a.get("profile") or {}
        pos = prof.get("position") or (1 if kind in ("C", "Boss") or (a.get("taken") or 0) > 0 else 2)
        if kind == "C":
            pos = 3  # Citadel backstop

        other_aura0 = _other_team_water_aura(team_cur_loadouts[team], name, catalog, team_actors=team_actors_by_side[team]) if kind != "C" else None
        other_aura1 = _other_team_water_aura(team_cand_loadouts[team], name, catalog, team_actors=team_actors_by_side[team]) if kind != "C" else None
        ch = extract_unit_chassis(
            a, catalog, cur_l, events=events, actor_keys=all_keys,
            mode_hp_scale=mode_hp_scale, other_team_aura=other_aura0,
        )
        st = rebuild_stats(ch, catalog, cand_l, other_team_aura=other_aura1)
        eff = st["eff"]
        # Remove self HP->ATK skill buff if it was already baked into live.power snapshot (avoid L2 double-count)
        l2_power = max(1.0, st["power"] - float(ch.get("l2_skill_hp_atk_in_live", 0.0)))
        # Also detect mid-AS1/OS flat Rate+% snapshot pollution (e.g. ブラヴァ captured at t=4.8s with AS1 +800%)
        max_sk_rate_pct = 0.0
        for sk in (prof.get("skills") or []):
            sd = str(sk.get("desc") or "")
            for m_r in re.finditer(r"攻撃力\+(\d+)%", sd):
                rv = float(m_r.group(1))
                if rv >= 300.0:
                    max_sk_rate_pct = max(max_sk_rate_pct, rv)
        ng_add = float(ch.get("non_gear_atk_add0", 0.0))
        panel_a = float(st.get("panelAtk") or 0.0)
        if max_sk_rate_pct >= 300.0 and panel_a > 0.0 and ng_add >= panel_a * 2.5 and float(ch.get("l2_skill_hp_atk_in_live", 0.0)) <= 0.0:
            l2_power = max(1.0, l2_power - ng_add)

        # Passive status procs from abilities (freeze / instant death / substitution 1060 / on-hit OS CD 1038 / freeze aura 1006 / TokenSummon 30097 / extra targets 47 / passive dFrz 1005 / team DR aura 1006)
        freeze_on_hit = 0.0
        exec_on_hit = 0.0
        sub_base = 0.0
        sub_os = 0.0
        hit_os_cd_red_sec = 0.0
        team_frz_vuln = 1.0
        team_frz_dr = 1.0
        team_pet_dr = 1.0
        team_all_dr = 1.0
        passive_d_frz = 1.0
        rev_aura_ratio = 0.0
        extra_base_targets = 0
        has_polypoid_token = False
        passive_revs = []
        for ab in a.get("abilities") or []:
            is_gear = (ab.get("slotName") in ("神器", "刻印")) or (ab.get("slot") in (9, 10))
            ab_text = str(ab.get("name") or "") + str(ab.get("desc") or "")
            ab_id = ab.get("id")
            if ab_id == 97:
                has_polypoid_token = True
            for t in ab.get("talents") or []:
                tid = t.get("type")
                pv = float((t.get("p") or [0])[0])
                cond = str(t.get("cond") or "")
                timing = str(t.get("timing") or "")
                if tid == 47 and not is_gear and not cond and pv > 0.0:
                    extra_base_targets += int(round(pv))
                elif tid == 1012 and not is_gear and int(round(pv)) == 30097:
                    has_polypoid_token = True
                elif tid == 1005 and pv > 0.0 and not is_gear and timing == "Attack":
                    # Passive frozen-target damage dealt bonus (ヒメリナ AB 20098 極北の永久凍土葬: +30% AND empirically verified 2.0x vs already-frozen targets across 001/002/005/006!)
                    if ab_id == 20098 or "凍土" in ab_text:
                        passive_d_frz *= (1.0 + pv / 100.0) * 2.0
                    elif "凍結" in ab_text:
                        passive_d_frz *= (1.0 + pv / 100.0)
                elif tid == 515:
                    freeze_on_hit = max(freeze_on_hit, 0.35)
                elif tid == 519 and kind == "P":
                    exec_on_hit = max(exec_on_hit, min(0.30, pv / 100.0 * 0.5))
                elif tid == 1060:
                    if "IsOverSkillActivated(1)" in cond:
                        sub_os = max(sub_os, pv / 100.0)
                    else:
                        sub_base = max(sub_base, pv / 100.0)
                elif tid == 1038 and timing == "BlockIgnoreHeal" and pv > 0.0 and not is_gear:
                    # SkillWaitTimeShortening on BlockIgnoreHeal (e.g. T.O.W.E.R.typeR p=[5,1,0] -> 0.5s per body hit)
                    hit_os_cd_red_sec = max(hit_os_cd_red_sec, pv * 0.1)
                elif tid == 1006 and pv < 0.0 and not is_gear:
                    # Team-wide frozen vulnerability aura (e.g. 極北の永久凍土葬 cond=GiveTalent(1) p=[-30] -> 1.30x)
                    if ("凍結" in ab_text or "凍土" in ab_text) and ("GiveTalent" in cond or "GiveTalent" in timing or "被ダメージ" in ab_text):
                        team_frz_vuln = max(team_frz_vuln, 1.0 + abs(pv) / 100.0)
                elif tid == 1006 and pv > 0.0 and not is_gear:
                    # Team-wide Freeze/Petrify DR aura (ク＝ルヴィ id=20068) vs general team DR aura (シャーコット id=30 p=[15])
                    if ab_id == 20068 or "多面体" in ab_text or (("石化" in ab_text or "凍結" in ab_text) and "GiveTalent" in cond):
                        dr_fac = max(0.10, 1.0 - pv / 100.0)
                        if "GiveTalent(1)" in cond or "石化" in ab_text or ab_id == 20068:
                            team_pet_dr = min(team_pet_dr, dr_fac)
                        if "GiveTalent(2)" in cond or "凍結" in ab_text or ab_id == 20068:
                            team_frz_dr = min(team_frz_dr, dr_fac)
                    elif "GiveTalent" in cond and (ab_id == 30 or "シャーコット" in ab_text):
                        team_all_dr = min(team_all_dr, max(0.10, 1.0 - pv / 100.0))
                elif tid == 1094 and pv > 0.0 and not is_gear:
                    # Dynamic skill-driven heal reversal aura (e.g. ネフェスティス p=[120,0,0] active during AS1/OS)
                    rev_aura_ratio = max(rev_aura_ratio, pv / 100.0)
                elif tid == 1041 and not is_gear:
                    if "AutoSkill2Level" in cond and "AutoSkill2Level(3)" not in cond:
                        continue
                    passive_revs.append(pv)

        # Fallback HP for PvE bosses without profile.live
        max_hp = st["maxLife"]
        if kind != "P" and not prof:
            sv = a.get("survival") or {}
            end_pct = sv.get("endHpPct")
            taken_obs = float(a.get("taken") or 0.0)
            if end_pct is not None and end_pct < 99.0 and taken_obs > 0:
                max_hp = max(taken_obs / max(0.05, 1.0 - end_pct / 100.0), taken_obs)
            else:
                max_hp = max(500_000.0, taken_obs * 1.25)

        job = str(prof.get("job") or "")
        h_cnt = sum(heal_count.get(ak, 0) for ak in all_keys)
        d_cnt = sum(dmg_count.get(ak, 0) for ak in all_keys)
        is_healer = ("ヒーラー" in job) if job else (pos != 1 and h_cnt > d_cnt and h_cnt >= 3)
        fa_vals = [first_act[ak] for ak in all_keys if ak in first_act]
        engage_t = min(8.0, max(1.0, min(fa_vals) if fa_vals else (2.2 if pos == 1 else 3.0)))

        # Calibrate attack cycle = attackAnimSec(scaled by ASPD) + attackWaitSec(fixed attackInterval/30s).
        # Verified via GameAssembly.dll: BattleObject.ChangeMotionSpeedForAttackSpeed scales Spine motion
        # timeScale = m_attackSpeed * 0.01f during Attacking(4), while m_attackInterval (10f=0.333s) is
        # fixed and only ticks outside Attacking(4).
        # Use deduped median inter-swing interval (matching L1) so multi-target volleys / pen procs do not
        # artificially inflate attack speed and barrier-absorbed hits do not artificially deflate it.
        atk_wait_sec = catalog.get_job_attack_wait_sec(job) if kind != "C" else 999.0
        obs_acts = h_cnt if is_healer else d_cnt
        src_ts_map = heal_act_times if is_healer else norm_atk_times
        raw_ts = []
        for ak in all_keys:
            raw_ts.extend(src_ts_map.get(ak) or ())
        raw_ts.sort()
        dedup_ts = []
        for ts in raw_ts:
            if not dedup_ts or ts - dedup_ts[-1] >= 0.25:
                dedup_ts.append(ts)
        swing_dts = [
            dedup_ts[i + 1] - dedup_ts[i]
            for i in range(len(dedup_ts) - 1)
            if 0.55 <= dedup_ts[i + 1] - dedup_ts[i] <= 4.5
        ]
        if kind == "C" or (obs_acts == 0 and (a.get("dealt") or 0) == 0 and not is_healer):
            atk_interval = 999.0
            atk_anim_sec = 0.0
            atk_wait_sec = 999.0
        elif len(swing_dts) >= 2:
            base_iv = max(0.55, min(4.5, statistics.median(swing_dts)))
            base_anim_sec = max(0.15, base_iv - atk_wait_sec)
            aspd_scale = st["atkSpeed"] / max(1.0, ch["live0"]["atkSpeed"])
            atk_anim_sec = max(0.12, base_anim_sec / max(0.3, aspd_scale))
            atk_interval = atk_anim_sec + atk_wait_sec
        elif not is_healer and obs_acts > 0 and dur_obs / max(1, obs_acts) > 4.5:
            # Sparse melee tank (e.g. T.O.W.E.R.typeR: 2-4 chip hits over 30-90s): preserve observed cadence
            base_iv = min(20.0, dur_obs / max(1, obs_acts))
            base_anim_sec = max(0.25, base_iv - atk_wait_sec)
            aspd_scale = st["atkSpeed"] / max(1.0, ch["live0"]["atkSpeed"])
            atk_anim_sec = max(0.20, base_anim_sec / max(0.3, aspd_scale))
            atk_interval = atk_anim_sec + atk_wait_sec
        else:
            atk_anim_sec = max(0.25, 190.0 / max(50.0, st["atkSpeed"]))
            atk_interval = atk_anim_sec + atk_wait_sec

        sm_vals = [emp_skill_med[ak] for ak in all_keys if ak in emp_skill_med]
        norm_mult = statistics.median(sm_vals) if sm_vals else (1.0 if kind == "P" else 1.2)
        atk_rate_base = float(st.get("panelAtk") or l2_power)
        if kind != "P" and not prof and d_cnt > 0:
            l2_power = max(l2_power, float(a.get("dealt") or 0) / d_cnt * 1.25)
            atk_rate_base = l2_power

        skills_parsed = [_parse_skill_spec(sk, pos, catalog=catalog) for sk in (prof.get("skills") or []) if sk.get("kind") in ("奥义", "自动1")]
        if rev_aura_ratio <= 0.0 and any(s["bilateralRegenPct"] > 0.0 for s in skills_parsed):
            rev_aura_ratio = 1.20  # Fallback for GC'd enemy ネフェスティス (abilities == [])
        os_ov = os_delay_overrides.get((team, name)) or os_delay_overrides.get(name) or {}
        raw_d = float(os_ov.get("delaySec") or 0.0) if isinstance(os_ov, dict) else float(os_ov or 0.0)
        os_delay_sec = max(-3.0, raw_d) if team == 1 else max(0.0, raw_d)
        os_first_cast_sec = (
            float(os_ov["firstCastSec"])
            if (isinstance(os_ov, dict) and os_ov.get("firstCastSec") is not None)
            else None
        )

        # Precompute fast scalar multipliers for L2 inner loop
        d_all = 1.0
        for p in eff["dealt_all"]:
            d_all *= (1.0 + p / 100.0)
        d_phys = d_all
        for p in eff["dealt_phys"]:
            d_phys *= (1.0 + p / 100.0)
        d_mag = d_all
        for p in eff["dealt_mag"]:
            d_mag *= (1.0 + p / 100.0)
        d_hp80 = 1.0
        for p in eff["dealt_hp80_van"]:
            d_hp80 *= (1.0 + p / 100.0)
        d_frz = passive_d_frz
        for s_nm, p in eff["dealt_status"]:
            if s_nm == "凍結":
                d_frz *= (1.0 + p / 100.0)
        d_blk = 1.0
        for p in eff["block_enemy_vuln"]:
            d_blk *= (1.0 + p / 100.0)

        t_all = 1.0
        for p in eff["taken_all_red"]:
            t_all *= max(0.0, 1.0 - p / 100.0)
        t_phys = t_all
        for p in eff["taken_phys_red"]:
            t_phys *= max(0.0, 1.0 - p / 100.0)
        t_mag = t_all
        for p in eff["taken_mag_red"]:
            t_mag *= max(0.0, 1.0 - p / 100.0)
        t_hp50 = 1.0
        for p in eff["taken_hp50_van_red"]:
            t_hp50 *= max(0.0, 1.0 - p / 100.0)
        t_hp20 = 1.0
        for p in eff["taken_hp20_van_red"]:
            t_hp20 *= max(0.0, 1.0 - p / 100.0)

        # Fallback for GC'd enemy units (abilities == []) using observed calc.takenMult & mirror unit passives.
        # Citadel (kind=="C") mitigation is modeled dynamically in deal_hit (alive-vanguard staircase + substitution).
        tm_vals = [emp_vic_tm_med[ak] for ak in all_keys if ak in emp_vic_tm_med]
        used_emp_tm = False
        if kind != "C" and not (a.get("abilities") or []) and tm_vals:
            emp_tm = statistics.median(tm_vals)
            t_phys = emp_tm
            t_mag = emp_tm
            t_all = emp_tm
            used_emp_tm = True
        if kind != "C" and env.get("pvpFoldedHalfDr") and not used_emp_tm:
            # Real PvP exports >= v1.7.60 fold global PvP 被伤害-50% (phys/mag only, not true/pen) into calc.takenMult
            # so residual=1.0; apply that 0.50x to t_phys/t_mag on non-GC'd units so attrMult=2.0x isn't over-scaled.
            t_phys *= 0.50
            t_mag *= 0.50
        if not (a.get("abilities") or []) and kind == "P" and prof.get("unitId") == 81 and not passive_revs:
            passive_revs = [50.0]
            sub_base = 0.30
            sub_os = 0.60
            hit_os_cd_red_sec = 0.5

        if not (a.get("abilities") or []) and kind == "P" and prof.get("unitId") == 30:
            team_all_dr = min(team_all_dr, 0.85)
        if not (a.get("abilities") or []) and kind == "P" and prof.get("unitId") == 98:
            passive_d_frz = max(passive_d_frz, 2.60)
            d_frz = max(d_frz, passive_d_frz)
        if not (a.get("abilities") or []) and kind == "P" and prof.get("unitId") == 97:
            has_polypoid_token = True
        polypoid_max_hp = 0.0
        if has_polypoid_token:
            for pa in (data.get("actors") or []):
                if pa.get("team") == team and (pa.get("name") == "ポリポイド" or ((pa.get("profile") or {}).get("unitId") == 30097)):
                    p_live, _ = _pick_clean_live(pa.get("profile") or {})
                    p_hp = float(p_live.get("maxLife") or 0.0)
                    if p_hp > 0.0:
                        polypoid_max_hp = max(polypoid_max_hp, p_hp)
            if polypoid_max_hp <= 0.0:
                polypoid_max_hp = max_hp * 0.80

        passive_os_first_cd_mult = _extract_passive_os_first_cd_mult(a)
        units.append({
            "key": k,
            "name": name,
            "team": team,
            "kind": kind,
            "pos": pos,
            "attrId": int(ch["unit_ctx"].get("attrId") or 0),
            "hitType": ch["unit_ctx"]["hitType"] or 1,
            "baseTargets": max(1, 1 + extra_base_targets),
            "polypoidMaxHp": polypoid_max_hp,
            "usedEmpTm": used_emp_tm,
            "hpToAtkPct": float(eff["hp_to_atk_pct"]) + float(st.get("teamHpToAtkPct") or 0.0),
            "defToAtkPct": float(eff["def_to_atk_pct"]) + float(st.get("teamDefToAtkPct") or 0.0),
            "mdefToAtkPct": float(eff["mdef_to_atk_pct"]) + float(st.get("teamMdefToAtkPct") or 0.0),
            "isHealer": is_healer,
            "maxLife": max_hp,
            "power": l2_power,
            "atkRateBase": atk_rate_base,
            "osAtkPct": eff["os_atk_pct"],
            "def": st["def"],
            "mdef": st["mdef"],
            "critRate": st["critRate"],
            "critRateNoCap": st["critRateNoCap"],
            "critLimit": float(st["critLimit"]),
            "critMult": st["critDmg"] / 100.0,
            "oncrit1sCdmg": float(eff.get("oncrit_1s_cdmg") or 0.0) / 100.0,
            "penMult": (100.0 - st["penetration"]) / 100.0,
            "atkSpeed": st["atkSpeed"],
            "inbattleAspdBase": st["inbattleAspdBase"],
            "healRateMult": st["healRate"] / 100.0,
            "evaProb": st["evasion"] / 100.0,
            "eff": eff,
            "periodicHeals": _effective_periodic_heals(eff, other_aura1, pos == 1),
            "engageT": engage_t,
            "atkInterval": atk_interval,
            "atkAnimSec": atk_anim_sec,
            "atkWaitSec": atk_wait_sec,
            "normMult": norm_mult,
            "skills": skills_parsed,
            "osDelaySec": os_delay_sec,
            "osFirstCastSec": os_first_cast_sec,
            "freezeOnHit": freeze_on_hit,
            "execOnHit": exec_on_hit,
            "subBase": sub_base,
            "subOs": sub_os,
            "hitOsCdRedSec": hit_os_cd_red_sec,
            "passiveOsFirstCdMult": passive_os_first_cd_mult,
            "teamFrzVuln": team_frz_vuln,
            "teamFrzDR": team_frz_dr,
            "teamPetDR": team_pet_dr,
            "teamAllDR": team_all_dr,
            "revAuraRatio": rev_aura_ratio,
            "revives": passive_revs + list(eff["revives"]),
            "dPhys": d_phys, "dMag": d_mag, "dAll": d_all,
            "dHp80": d_hp80, "dFrz": d_frz, "dBlk": d_blk,
            "tPhys": t_phys, "tMag": t_mag, "tAll": t_all,
            "tHp50": t_hp50, "tHp20": t_hp20,
            "osInvuln": bool(eff["os_invuln_3s"]),
            "penCopies": int(round(eff["bonus_pen_atk_pct"] / 10.0)),
            "as1Crit3s": eff["as1_crit_3s"],
            "osCrit3s": eff["os_crit_3s"],
            "osAspd5s": eff["os_aspd_5s"],
            "osTeamAspd10s": eff["os_team_aspd_10s"],
            "resBonus": eff["resist_all_9"] / 100.0,
            "comebackSec": 24.0 * max(0.2, 1.0 - eff["comeback_short_pct"] / 100.0),
            "startBarPct": _total_start_barrier_pct(eff) / 100.0,
        })

    return {
        "units": units,
        "maxSec": max_sim_sec,
        "env": env,
        "arenaScale": env["medianNonCritResidual"] if env["isPvp"] else 1.0,
    }


def _run_one_mc_trial(tpl, seed, trial_idx):
    dt = 0.2  # 6 game frames (exact divisor of 1.0s / 3.0s / 5.0s / 6.0s / 8.0s / 10.0s / 12.0s / 15.0s / 20.0s)
    max_steps = int(round(tpl["maxSec"] / dt))
    env = tpl["env"]
    is_pvp = env["isPvp"]
    rev_on = env["healReversalActive"]
    rev_ratio = env["healReversalRatio"]
    rev_wins = env["healReversalWindows"]
    rev_wins_by_team = env.get("healReversalWindowsByTeam") or {1: rev_wins, 2: rev_wins}
    arena_scale = tpl["arenaScale"]

    st_units = []
    by_team = {1: [], 2: []}
    vans_by_team = {1: [], 2: []}
    cits_by_team = {1: [], 2: []}
    non_cits_by_team = {1: [], 2: []}
    prot_by_team = {1: [], 2: []}
    rev_casters_by_team = {1: [], 2: []}

    for idx, u in enumerate(tpl["units"]):
        rng = random.Random((seed * 1000003) ^ (trial_idx * 9973) ^ (u["team"] * 313) ^ (idx * 37))
        os_cd_red = min(0.6, u["eff"]["os_first_cd_pct"] / 100.0)
        pas_os_mult = float(u.get("passiveOsFirstCdMult", 1.0))
        sk_states = []
        for sk in u["skills"]:
            raw_fc = sk["firstCool"] * pas_os_mult * (1.0 - os_cd_red) if sk["kind"] == "奥义" else sk["firstCool"]
            fc = raw_fc
            if sk["kind"] == "奥义" and not sk.get("autoActivate", False):
                if is_pvp and u.get("osFirstCastSec") is None:
                    fc += 3.0  # Player.SkillAutoWaitFrame = 90f (3.0s) for non-auto OS in auto-battle PvP
                fc_abs = u.get("osFirstCastSec")
                if fc_abs is not None:
                    fc = max(raw_fc, float(fc_abs))
                d_sec = float(u.get("osDelaySec") or 0.0)
                if d_sec != 0.0:
                    fc = max(raw_fc, fc + max(-3.0, d_sec))
            sk_states.append([sk, fc, -1.0, 0, -1.0])  # [spec, cd, activeUntil, fired, subTick]
        su = {
            "u": u,
            "rng": rng,
            "alive": True,
            "comeback": -1.0,
            "comebackUsed": False,
            "baseMaxHp": u["maxLife"],
            "permHpPct": 0.0,
            "maxHp": u["maxLife"],
            "hp": u["maxLife"],
            "polypoidHp": float(u.get("polypoidMaxHp") or 0.0),
            "barrier": u["maxLife"] * u["startBarPct"],
            "selfBuffUntil": -1.0,
            "selfBuffHpPct": 0.0,
            "selfBuffAtkPct": 0.0,
            "stunMadnessImmune": False,
            "atkWaitTimer": u["engageT"],
            "atkBusyUntil": -1.0,
            "nextAtkBonusPct": 0.0,
            "nextHpToAtkPct": 0.0,
            "nextTargets": 0,
            "nextWarifuri": False,
            "nextFreezeExec": 0.0,
            "osActiveUntil": -1.0,
            "os3sUntil": -1.0,
            "os5sUntil": -1.0,
            "as13sUntil": -1.0,
            "critCdmg1sUntil": -1.0,
            "lockUntil": -1.0,
            "stopUntil": -1.0,
            "freezeUntil": -1.0,
            "petrifyUntil": -1.0,
            "frzPetImmuneUntil": -1.0,
            "osFrzVulnUntil": -1.0,
            "osPetVulnUntil": -1.0,
            "osFrzPetVuln": 1.0,
            "blindUntil": -1.0,
            "revives": list(u["revives"]),
            "revivesUsed": 0,
            "deaths": 0,
            "firstDeathT": None,
            "dealt": 0.0,
            "healNet": 0.0,
            "revLoss": 0.0,
            "revHealIn": 0.0,
            "as1LockDelaySec": 0.0,
            "as1CancelledByOs": 0,
            "as1CastTimes": [],
            "osCastTimes": [],
            "killedByExec": False,
            "killedByRev": False,
            "lastHitCdStep": -1,
            "skills": sk_states,
        }
        st_units.append(su)
        tm = u["team"]
        by_team[tm].append(su)
        if u["kind"] == "C":
            cits_by_team[tm].append(su)
        else:
            non_cits_by_team[tm].append(su)
            if u["pos"] == 1:
                vans_by_team[tm].append(su)
            if u["subBase"] > 0 or u["subOs"] > 0:
                prot_by_team[tm].append(su)
            if u.get("revAuraRatio", 0.0) > 0.0:
                rev_casters_by_team[tm].append(su)

    if rev_ratio <= 0.0:
        rev_ratio = max(
            (rc["u"].get("revAuraRatio", 0.0) for tm in (1, 2) for rc in rev_casters_by_team[tm]),
            default=0.0,
        )

    # [allHpPct, defPct, mdefPct, until, aspdPct, aspdUntil, vanHpPct, vanUntil]
    tb1 = [0.0, 0.0, 0.0, -1.0, 0.0, -1.0, 0.0, -1.0]
    tb2 = [0.0, 0.0, 0.0, -1.0, 0.0, -1.0, 0.0, -1.0]
    team_buffs = {1: tb1, 2: tb2}
    cur_step = [0]
    frz_vuln_by_team = {1: 1.0, 2: 1.0}
    frz_dr_by_team = {1: 1.0, 2: 1.0}
    pet_dr_by_team = {1: 1.0, 2: 1.0}
    team_dr_by_team = {1: 1.0, 2: 1.0}
    pending_effects = []

    def _shorten_os_cd_on_body_hit(vic_su, t):
        red = vic_su["u"].get("hitOsCdRedSec", 0.0)
        if red <= 0.0 or not vic_su["alive"] or vic_su["lastHitCdStep"] == cur_step[0]:
            return
        vic_su["lastHitCdStep"] = cur_step[0]
        for o_sks in vic_su["skills"]:
            if o_sks[0]["kind"] == "奥义" and t > o_sks[2] and o_sks[1] > 0.0:
                o_sks[1] = max(0.0, o_sks[1] - red)

    def _apply_van_perm_and_barrier(caster_su, sp, t):
        my_tm = caster_su["u"]["team"]
        for al in vans_by_team[my_tm]:
            if al["alive"]:
                al["permHpPct"] += sp["vanHpPerm"]
                refresh_max_hp(al, t)
                if sp["barrierMaxHpPct"] > 0.0:
                    b_new = al["maxHp"] * sp["barrierMaxHpPct"]
                    if b_new > al["barrier"]:
                        al["barrier"] = b_new

    def is_reversal_at(t, team):
        enemy_tm = 2 if team == 1 else 1
        casters = rev_casters_by_team[enemy_tm]
        if casters:
            # Dynamic skill-driven heal reversal (type=1094): active ONLY while enemy reversal caster's AS1 or OS is active
            for rc in casters:
                if rc["alive"] and any(t <= o_sks[2] for o_sks in rc["skills"]):
                    return True
            return False
        if not rev_on:
            return False
        wins = rev_wins_by_team.get(team) or []
        if not wins:
            return False
        for ws, we in wins:
            if ws <= t <= we:
                return True
        if t > wins[-1][1] + 4.0:
            return ((t - wins[0][0]) % 14.0) <= 6.0
        return False

    def refresh_max_hp(su, t):
        tb = team_buffs[su["u"]["team"]]
        t_hp = tb[0] if t <= tb[3] else 0.0
        v_hp = (tb[6] if t <= tb[7] else 0.0) if su["u"]["pos"] == 1 else 0.0
        self_b = su["selfBuffHpPct"] if t <= su["selfBuffUntil"] else 0.0
        for sks in su["skills"]:
            if t <= sks[2]:
                self_b += sks[0]["selfHpBuff"]
        new_m = su["baseMaxHp"] * (1.0 + (su["permHpPct"] + t_hp + v_hp + self_b) * 0.01)
        old_m = su["maxHp"]
        if new_m > old_m + 1.0:
            su["hp"] = max(su["hp"], min(new_m, su["hp"] + (new_m - old_m)))
        # Verified from real-battle telemetry: when temporary MaxHP buff (e.g. モネモネ OS) expires,
        # overflow HP (su["hp"] > new_m) is retained until damaged down, keeping CurrentLife->ATK buffs active.
        su["maxHp"] = new_m

    def handle_collapse(su, t, by_exec=False, by_rev=False):
        if su["revives"]:
            rp = su["revives"].pop(0)
            su["revivesUsed"] += 1
            su["hp"] = su["maxHp"] * (rp * 0.01)
            return
        su["alive"] = False
        su["hp"] = 0.0
        su["barrier"] = 0.0
        su["deaths"] += 1
        if su["firstDeathT"] is None:
            su["firstDeathT"] = t
        if by_exec:
            su["killedByExec"] = True
        if by_rev:
            su["killedByRev"] = True
        u = su["u"]
        if u["kind"] == "P" and u["pos"] == 1 and not su["comebackUsed"]:
            su["comebackUsed"] = True
            su["comeback"] = t + u["comebackSec"]

    def apply_heal(target_su, raw_heal, t, rev_flag):
        if not target_su["alive"] or raw_heal <= 0.0:
            return
        nom = raw_heal * target_su["u"]["healRateMult"]
        if nom <= 0.0:
            return
        lack = target_su["maxHp"] - target_su["hp"]
        gain = nom if nom < lack else (lack if lack > 0.0 else 0.0)
        target_su["hp"] += gain
        target_su["healNet"] += gain
        if rev_flag:
            rev_dmg = nom * rev_ratio
            target_su["hp"] -= rev_dmg
            target_su["healNet"] -= rev_dmg
            target_su["revLoss"] += rev_dmg
            target_su["revHealIn"] += gain
            if target_su["hp"] <= 0.0:
                handle_collapse(target_su, t, by_rev=True)
            elif rev_dmg > 0.0:
                _shorten_os_cd_on_body_hit(target_su, t)

    def deal_hit(atk_su, vic_su, atk_val, mult, hit_type, t, can_proc=True):
        """Apply one hit; returns True iff the hit landed and penetrated barrier to deal >0 HP damage."""
        if not vic_su["alive"]:
            return False
        au = atk_su["u"]
        vu = vic_su["u"]
        rng = atk_su["rng"]
        if t <= atk_su["blindUntil"] and rng.random() < 0.45:
            return False
        if vu["evaProb"] > 0.0 and rng.random() < vu["evaProb"]:
            return False

        if vu["kind"] == "C":
            for pr in prot_by_team[vu["team"]]:
                if pr["alive"]:
                    sub_r = pr["u"]["subOs"] if (t <= pr["osActiveUntil"] and pr["u"]["subOs"] > 0.0) else pr["u"]["subBase"]
                    if sub_r > 0.0:
                        deal_hit(atk_su, pr, atk_val, mult * sub_r, hit_type, t, can_proc=False)
                        mult *= (1.0 - sub_r)
                    break

        if t <= vic_su["os3sUntil"] and vu["osInvuln"]:
            return False

        pow_v = atk_val * mult
        # ブラヴァ AB 97 TokenSummon 30097 ポリポイド: splits 50% of incoming raw power BEFORE defense/barrier
        if vic_su["polypoidHp"] > 0.0 and pow_v > 0.0:
            share_p = pow_v * 0.5
            pow_v -= share_p
            poly_pvp_fac = 0.5 if is_pvp else 1.0
            poly_dmg = max(1.0, share_p * poly_pvp_fac * arena_scale)
            dealt_poly = poly_dmg if poly_dmg < vic_su["polypoidHp"] else vic_su["polypoidHp"]
            vic_su["polypoidHp"] -= dealt_poly
            atk_su["dealt"] += dealt_poly
        # Verified from real-battle shieldTrace & DamageCalculater.ApplyBarrierDamage(int power):
        # Barrier intercepts non-true (hitType != 3) hits at raw `power` BEFORE defense,
        # damage-dealt (df), damage-taken (tf), crit, attribute, and arena scale.
        # Even the breaking hit (0 < barrier <= pow_v) is fully absorbed with 0 HP spillover & no CC proc.
        if hit_type != 3 and vic_su["barrier"] > 0.0:
            if pow_v <= 0.0:
                return False
            if vic_su["barrier"] > pow_v:
                vic_su["barrier"] -= pow_v
            else:
                vic_su["barrier"] = 0.0
            return False

        if hit_type == 3:
            base_d = pow_v
            df = au["dAll"]
            tf = vu["tAll"]
        else:
            tb_v = team_buffs[vu["team"]]
            if hit_type == 1 or hit_type == 5:
                raw_d = vu["def"] * (1.0 + (tb_v[1] * 0.01 if t <= tb_v[3] else 0.0))
                df = au["dPhys"]
                tf = vu["tPhys"]
            else:
                raw_d = vu["mdef"] * (1.0 + (tb_v[2] * 0.01 if t <= tb_v[3] else 0.0))
                df = au["dMag"]
                tf = vu["tMag"]
            eff_d = raw_d * au["penMult"]
            floor_d = pow_v * 0.05
            diff_d = pow_v - eff_d
            base_d = diff_d if diff_d > floor_d else floor_d

        if au["dHp80"] != 1.0 and atk_su["hp"] >= atk_su["maxHp"] * 0.8:
            df *= au["dHp80"]
        if au["dFrz"] != 1.0 and t <= vic_su["freezeUntil"]:
            df *= au["dFrz"]
        if au["dBlk"] != 1.0 and vu["pos"] == 1:
            df *= au["dBlk"]

        vic_hp = vic_su["hp"]
        vic_mhp = vic_su["maxHp"]
        if vu["tHp50"] != 1.0 and vic_hp <= vic_mhp * 0.5:
            tf *= vu["tHp50"]
        if vu["tHp20"] != 1.0 and vic_hp <= vic_mhp * 0.2:
            tf *= vu["tHp20"]
        # PvP Citadel alive-vanguard damage reduction staircase: -30% per alive vanguard (max 3 -> -90%),
        # stacks multiplicatively with substitution (e.g., T.O.W.E.R. 0.70/0.40 -> 0.07/0.04/0.28/0.49).
        if hit_type != 3 and vu["kind"] != "C" and not vu.get("usedEmpTm"):
            tdr = team_dr_by_team[vu["team"]]
            if tdr != 1.0:
                tf *= tdr
        if is_pvp and vu["kind"] == "C":
            alive_vans = sum(1 for v in vans_by_team[vu["team"]] if v["alive"])
            tf *= max(0.10, 1.0 - 0.30 * min(3, alive_vans))
        # Team-wide frozen/petrify modifiers:
        #   - Attacker-side frozen vulnerability aura (ヒメリナ 極北の永久凍土葬 -> 1.30x)
        #   - Victim-side status DR aura (ク＝ルヴィ 多面体素粒子の噴出 id=20068 -> 0.60x Frozen, 0.60x Petrified)
        #   - Attacker-side ク＝ルヴィ OS conditional vulnerability (+40% on Frozen, +40% on Petrified)
        if t <= vic_su["freezeUntil"]:
            fv = frz_vuln_by_team[au["team"]]
            if fv != 1.0:
                tf *= fv
            fdr = frz_dr_by_team[vu["team"]]
            if fdr != 1.0:
                tf *= fdr
            if t <= vic_su["osFrzVulnUntil"]:
                tf *= vic_su["osFrzPetVuln"]
        if t <= vic_su["petrifyUntil"]:
            pdr = pet_dr_by_team[vu["team"]]
            if pdr != 1.0:
                tf *= pdr
            if t <= vic_su["osPetVulnUntil"]:
                tf *= vic_su["osFrzPetVuln"]

        if hit_type != 3:
            c_rate = au["critRateNoCap"] + (au["as1Crit3s"] if t <= atk_su["as13sUntil"] else 0.0) + (au["osCrit3s"] if t <= atk_su["os3sUntil"] else 0.0)
            if c_rate > au["critLimit"]:
                c_rate = au["critLimit"]
            if c_rate > 0.0 and rng.random() < c_rate * 0.01:
                oc_b = float(au.get("oncrit1sCdmg") or 0.0)
                c_mult = au["critMult"] + (oc_b if (oc_b > 0.0 and t <= atk_su["critCdmg1sUntil"]) else 0.0)
                if oc_b > 0.0:
                    atk_su["critCdmg1sUntil"] = t + 1.0
            else:
                c_mult = 1.0
        else:
            c_mult = 1.0

        attr_m = 1.0 if hit_type == 3 else _attr_advantage_mult(au.get("attrId", 0), vu.get("attrId", 0))
        dmg = base_d * attr_m * df * tf * c_mult * arena_scale
        if dmg <= 0.0:
            return False
        atk_su["dealt"] += (dmg if dmg < vic_hp else vic_hp)
        vic_su["hp"] = vic_hp - dmg

        if vic_su["hp"] <= 0.0:
            handle_collapse(vic_su, t)
            return True

        _shorten_os_cd_on_body_hit(vic_su, t)

        if can_proc and vu["kind"] != "C":
            rb = vu["resBonus"]
            if au["freezeOnHit"] > 0.0 and t > vic_su["frzPetImmuneUntil"] and rng.random() < max(0.05, au["freezeOnHit"] - rb):
                if t + 4.5 > vic_su["freezeUntil"]:
                    vic_su["freezeUntil"] = t + 4.5
            if au["execOnHit"] > 0.0 and vu["kind"] == "P":
                if rng.random() < max(0.02, au["execOnHit"] - rb):
                    vic_su["hp"] = 0.0
                    handle_collapse(vic_su, t, by_exec=True)
        return True

    winner = 0
    end_t = tpl["maxSec"]
    for step in range(1, max_steps + 1):
        cur_step[0] = step
        t = step * dt
        rev_by_team = {1: is_reversal_at(t, 1), 2: is_reversal_at(t, 2)}
        frz_vuln_by_team[1] = max((x["u"].get("teamFrzVuln", 1.0) for x in non_cits_by_team[1] if x["alive"]), default=1.0)
        frz_vuln_by_team[2] = max((x["u"].get("teamFrzVuln", 1.0) for x in non_cits_by_team[2] if x["alive"]), default=1.0)
        frz_dr_by_team[1] = min((x["u"].get("teamFrzDR", 1.0) for x in non_cits_by_team[1] if x["alive"]), default=1.0)
        frz_dr_by_team[2] = min((x["u"].get("teamFrzDR", 1.0) for x in non_cits_by_team[2] if x["alive"]), default=1.0)
        pet_dr_by_team[1] = min((x["u"].get("teamPetDR", 1.0) for x in non_cits_by_team[1] if x["alive"]), default=1.0)
        pet_dr_by_team[2] = min((x["u"].get("teamPetDR", 1.0) for x in non_cits_by_team[2] if x["alive"]), default=1.0)
        team_dr_by_team[1] = min((x["u"].get("teamAllDR", 1.0) for x in non_cits_by_team[1] if x["alive"]), default=1.0)
        team_dr_by_team[2] = min((x["u"].get("teamAllDR", 1.0) for x in non_cits_by_team[2] if x["alive"]), default=1.0)
        check_hp_step = (step % 5 == 0)

        for su in st_units:
            if not su["alive"]:
                if su["comeback"] > 0.0 and t >= su["comeback"]:
                    su["comeback"] = -1.0
                    su["alive"] = True
                    su["hp"] = su["maxHp"]
                continue
            if check_hp_step:
                refresh_max_hp(su, t)
            for iv, pct in su["u"].get("periodicHeals", su["u"]["eff"]["periodic_heals"]):
                if abs((t % iv) - dt) < 1e-5 and t >= iv - 0.01:
                    apply_heal(su, su["maxHp"] * (pct * 0.01), t, rev_by_team[su["u"]["team"]])

        if pending_effects:
            still_pending = []
            for eff_t, eff_su, eff_sp in pending_effects:
                if t + 1e-6 >= eff_t:
                    if eff_su["alive"]:
                        _apply_van_perm_and_barrier(eff_su, eff_sp, t)
                else:
                    still_pending.append((eff_t, eff_su, eff_sp))
            pending_effects = still_pending

        for su in st_units:
            if not su["alive"]:
                continue
            u = su["u"]
            if u["kind"] == "C" or t <= su["stopUntil"] or t <= su["freezeUntil"] or t <= su["petrifyUntil"]:
                continue

            my_team = u["team"]
            foe_team = 2 if my_team == 1 else 1
            cur_atk = u["power"]
            if u.get("hpToAtkPct", 0.0) > 0.0 and su["hp"] != su["baseMaxHp"]:
                cur_atk += (su["hp"] - su["baseMaxHp"]) * (u["hpToAtkPct"] * 0.01)
            tb_self = team_buffs[my_team]
            if t <= tb_self[3]:
                if u.get("defToAtkPct", 0.0) > 0.0 and tb_self[1] > 0.0:
                    cur_atk += u["def"] * (tb_self[1] * 0.01) * (u["defToAtkPct"] * 0.01)
                if u.get("mdefToAtkPct", 0.0) > 0.0 and tb_self[2] > 0.0:
                    cur_atk += u["mdef"] * (tb_self[2] * 0.01) * (u["mdefToAtkPct"] * 0.01)
            atk_rb = u["atkRateBase"]
            if u["osAtkPct"] > 0.0 and t <= su["osActiveUntil"]:
                cur_atk += atk_rb * (u["osAtkPct"] * 0.01)
            if t <= su["selfBuffUntil"] and su["selfBuffAtkPct"] > 0.0:
                cur_atk += atk_rb * (su["selfBuffAtkPct"] * 0.01)
            for sks in su["skills"]:
                if t <= sks[2]:
                    sp = sks[0]
                    cur_atk += atk_rb * (sp["atkRateDur"] * 0.01) + su["hp"] * (sp["hpToAtkDur"] * 0.01)
            cur_atk = max(1.0, cur_atk)

            as1_fired_this_step = False
            for sks in su["skills"]:
                sp = sks[0]
                if sp["bilateralRegenPct"] > 0.0 and t <= sks[2] and sks[4] > 0.0 and t >= sks[4]:
                    sks[4] += 3.0
                    for al in non_cits_by_team[1] + non_cits_by_team[2]:
                        if al["alive"] and (al["u"]["team"] != my_team or al["u"]["pos"] == 1):
                            apply_heal(al, al["maxHp"] * sp["bilateralRegenPct"], t, rev_by_team[al["u"]["team"]])
                # T.O.W.E.R.typeR OS 電脳掌都: trigger AutoSkill1 heal every 10s while infinite OS is active
                if sp.get("periodicAs1Sec", 0.0) > 0.0 and t <= sks[2] and sks[4] > 0.0 and t >= sks[4]:
                    sks[4] += sp["periodicAs1Sec"]
                    for o_sks in su["skills"]:
                        if o_sks[0]["kind"] != "奥义":
                            osp = o_sks[0]
                            if osp["healSelfMaxHpPct"] > 0.0:
                                apply_heal(su, su["maxHp"] * osp["healSelfMaxHpPct"], t, rev_by_team[my_team])
                            if osp["healCitadelPct"] > 0.0:
                                for al in cits_by_team[my_team]:
                                    if al["alive"]:
                                        al["hp"] = max(al["hp"], min(al["maxHp"], al["hp"] + al["maxHp"] * osp["healCitadelPct"]))
                            break

                # Skill.Update: cooldown only charges while skill is NOT currently active (m_activatedType != 1 && != 2)
                if t > sks[2]:
                    sks[1] -= dt
                if sks[1] <= 0.0 and t > sks[2] and t >= u["engageT"]:
                    is_os = (sp["kind"] == "奥义")
                    if not is_os:
                        # Player.CanActivateAutoSkillForPassiveSkill:
                        # 1) Blocked while OverSkill is active (m_activatedType == 1 || 2)
                        if any(o[0]["kind"] == "奥义" and t <= o[2] for o in su["skills"]):
                            sks[1] = 0.0
                            continue
                        # 2) AutoSkill1 (Index==0) blocked during Attacking(4) normal-attack/heal motion ("平A卡技能")
                        if t < su["atkBusyUntil"] - 1e-6:
                            sks[1] = 0.0
                            su["as1LockDelaySec"] += dt
                            continue
                        as1_fired_this_step = True

                    next_cool = sp["cool"] + (3.0 if (is_os and is_pvp and not sp.get("autoActivate", False)) else 0.0)
                    sks[1] = next_cool
                    sks[3] += 1
                    dur_s = sp["duration"]
                    if dur_s > 0.0:
                        sks[2] = t + dur_s
                        if u.get("revAuraRatio", 0.0) > 0.0:
                            rev_by_team[foe_team] = True
                    if is_os:
                        su["osCastTimes"].append(round(t, 2))
                        # Player.ActivateSkill -> StopAutoSkillForPassiveSkill("オーバースキル発動", -1, true):
                        # Activating OverSkill immediately stops any active AutoSkill1 and resets its cooldown.
                        for o_sks in su["skills"]:
                            if o_sks[0]["kind"] != "奥义" and t <= o_sks[2]:
                                o_sks[2] = -1.0
                                o_sks[4] = -1.0
                                o_sks[1] = o_sks[0]["cool"]
                                su["as1CancelledByOs"] += 1
                                if o_sks[0]["locksNormal"] and not sp["locksNormal"]:
                                    su["lockUntil"] = min(su["lockUntil"], t)
                        su["osActiveUntil"] = max(su["osActiveUntil"], t + (dur_s if dur_s > 10.0 else 10.0))
                        su["os3sUntil"] = t + 3.0
                        su["os5sUntil"] = t + 5.0
                        if u["osTeamAspd10s"] > 0.0:
                            tb = team_buffs[my_team]
                            cur_ta = tb[4] if t <= tb[5] else 0.0
                            tb[4] = max(cur_ta, u["osTeamAspd10s"])
                            tb[5] = max(tb[5], t + 10.0) if u["osTeamAspd10s"] >= cur_ta else tb[5]
                        if sp["selfHpBuff"] > 0.0 and sp.get("buffDur", 0.0) <= 0.0:
                            refresh_max_hp(su, t)
                        if sp.get("immuneStunMadness"):
                            su["stunMadnessImmune"] = True
                        if sp.get("periodicAs1Sec", 0.0) > 0.0:
                            sks[4] = t + sp["periodicAs1Sec"]
                        if sp.get("buffDur", 0.0) > 0.0:
                            su["selfBuffUntil"] = max(su["selfBuffUntil"], t + sp["buffDur"])
                            su["selfBuffHpPct"] = max(su["selfBuffHpPct"], sp["selfHpBuff"])
                            su["selfBuffAtkPct"] = max(su["selfBuffAtkPct"], sp["atkRateDur"])
                            refresh_max_hp(su, t)
                    else:
                        su["as1CastTimes"].append(round(t, 2))
                        su["as13sUntil"] = t + 3.0

                    if sp["locksNormal"] and dur_s > 0.0:
                        su["lockUntil"] = max(su["lockUntil"], t + dur_s)
                    if sp["castPauseSec"] > 0.0:
                        su["lockUntil"] = max(su["lockUntil"], t + sp["castPauseSec"])
                    if sp["cleanseFrzPetSec"] > 0.0:
                        for al in vans_by_team[my_team]:
                            if al["alive"]:
                                al["freezeUntil"] = -1.0
                                al["petrifyUntil"] = -1.0
                                al["frzPetImmuneUntil"] = max(al["frzPetImmuneUntil"], t + sp["cleanseFrzPetSec"])
                    if sp["aoeFrzPetDur"] > 0.0:
                        a_dur = sp["aoeFrzPetDur"]
                        a_vuln = 1.0 + sp["aoeFrzPetVuln"]
                        for foe in non_cits_by_team[foe_team]:
                            if not foe["alive"] or foe["barrier"] > 0.0 or t <= foe["frzPetImmuneUntil"]:
                                continue
                            rb_f = foe["u"]["resBonus"]
                            p_proc = max(0.10, 0.70 - rb_f)
                            got_f = su["rng"].random() < p_proc
                            got_p = su["rng"].random() < p_proc
                            if got_f:
                                foe["freezeUntil"] = max(foe["freezeUntil"], t + a_dur)
                                foe["osFrzVulnUntil"] = max(foe["osFrzVulnUntil"], t + a_dur)
                                foe["osFrzPetVuln"] = max(foe["osFrzPetVuln"], a_vuln)
                            if got_p:
                                foe["petrifyUntil"] = max(foe["petrifyUntil"], t + a_dur)
                                foe["osPetVulnUntil"] = max(foe["osPetVulnUntil"], t + a_dur)
                                foe["osFrzPetVuln"] = max(foe["osFrzPetVuln"], a_vuln)
                    if sp["vanHpPerm"] > 0.0:
                        w_sec = float(sp.get("windupSec") or 0.0)
                        if w_sec > 0.0:
                            pending_effects.append((t + w_sec, su, sp))
                        else:
                            _apply_van_perm_and_barrier(su, sp, t)
                    if sp["teamHpBuff"] > 0.0:
                        tb = team_buffs[my_team]
                        act = (t <= tb[3])
                        tb[0] = max(tb[0] if act else 0.0, sp["teamHpBuff"])
                        tb[1] = max(tb[1] if act else 0.0, sp["defBuff"])
                        tb[2] = max(tb[2] if act else 0.0, sp["mdefBuff"])
                        tb[3] = max(tb[3], t + dur_s)
                        for al in non_cits_by_team[my_team]:
                            if al["alive"]:
                                refresh_max_hp(al, t)
                    if sp["vanTempHpBuff"] > 0.0:
                        tb = team_buffs[my_team]
                        act_v = (t <= tb[7])
                        tb[6] = max(tb[6] if act_v else 0.0, sp["vanTempHpBuff"])
                        tb[7] = max(tb[7], t + dur_s)
                        for al in vans_by_team[my_team]:
                            if al["alive"]:
                                refresh_max_hp(al, t)
                    if sp["barrierAtkMult"] > 0.0:
                        b_val = cur_atk * sp["barrierAtkMult"]
                        for al in vans_by_team[my_team]:
                            if al["alive"] and b_val > al["barrier"]:
                                al["barrier"] = b_val
                    if sp["healAtkMult"] > 0.0:
                        h_val = cur_atk * sp["healAtkMult"]
                        for al in vans_by_team[my_team]:
                            if al["alive"]:
                                apply_heal(al, h_val, t, rev_by_team[my_team])
                    if sp["healSelfMaxHpPct"] > 0.0:
                        apply_heal(su, su["maxHp"] * sp["healSelfMaxHpPct"], t, rev_by_team[my_team])
                    if sp["healCitadelPct"] > 0.0:
                        for al in cits_by_team[my_team]:
                            if al["alive"]:
                                al["hp"] = max(al["hp"], min(al["maxHp"], al["hp"] + al["maxHp"] * sp["healCitadelPct"]))
                    if sp["bilateralTargetAtkHeal"] > 0.0:
                        sks[4] = t + 3.0
                        for al in non_cits_by_team[1] + non_cits_by_team[2]:
                            if al["alive"] and (al["u"]["team"] != my_team or al["u"]["pos"] == 1):
                                apply_heal(al, al["u"]["power"] * sp["bilateralTargetAtkHeal"], t, rev_by_team[al["u"]["team"]])
                    if sp["atkRateNext"] > 0.0 and sp["atkRateNext"] > su["nextAtkBonusPct"]:
                        su["nextAtkBonusPct"] = sp["atkRateNext"]
                    if sp.get("hpToAtkNext", 0.0) > 0.0:
                        su["nextHpToAtkPct"] = max(su["nextHpToAtkPct"], sp["hpToAtkNext"])
                        if sp["targets"] > su["nextTargets"]:
                            su["nextTargets"] = sp["targets"]
                        if sp.get("warifuri"):
                            su["nextWarifuri"] = True
                        if sp["freezeExecChance"] > su["nextFreezeExec"]:
                            su["nextFreezeExec"] = sp["freezeExecChance"]

                    if sp["instantDmgMult"] > 0.0 or sp["freezeStopChance"] > 0.0 or sp["stopSec"] > 0.0 or (sp["hits"] > 1 and dur_s <= 0.0):
                        foes = [f for f in vans_by_team[foe_team] if f["alive"]]
                        n_sk_tgt = max(sp["targets"], u.get("baseTargets", 1) + int(sp.get("extraTargets") or 0))
                        if n_sk_tgt > len(foes):
                            foes = foes + [c for c in cits_by_team[foe_team] if c["alive"]]
                        if not foes:
                            foes = [f for f in by_team[foe_team] if f["alive"]]
                        hit_atk = cur_atk + atk_rb * (su["nextAtkBonusPct"] * 0.01)
                        su["nextAtkBonusPct"] = 0.0
                        dmg_mult = sp["instantDmgMult"] if sp["instantDmgMult"] > 0.0 else 1.0
                        if sp["instantDmgMult"] > 0.0:
                            ht_use = sp["instantDmgHitType"]
                        elif sp["stopSec"] > 0.0 and sp["freezeStopChance"] <= 0.0:
                            ht_use = 2
                        else:
                            ht_use = u["hitType"]
                        for vic in foes[:n_sk_tgt]:
                            was_frz = (t <= vic["freezeUntil"])
                            any_pen = False
                            for _ in range(sp["hits"]):
                                if deal_hit(su, vic, hit_atk, dmg_mult, ht_use, t):
                                    any_pen = True
                            if any_pen and vic["alive"] and vic["u"]["kind"] != "C":
                                if was_frz and sp.get("frozenBonusMagMult", 0.0) > 0.0:
                                    deal_hit(su, vic, hit_atk, sp["frozenBonusMagMult"], 2, t, can_proc=False)
                                rb_v = vic["u"]["resBonus"]
                                if sp["freezeStopChance"] > 0.0:
                                    p_cc = max(0.08, sp["freezeStopChance"] - rb_v)
                                    if sp["freezeDur"] > 0.0 and t > vic["frzPetImmuneUntil"] and su["rng"].random() < p_cc:
                                        vic["freezeUntil"] = max(vic["freezeUntil"], t + sp["freezeDur"])
                                    if sp["stopSec"] > 0.0 and su["rng"].random() < p_cc:
                                        vic["stopUntil"] = max(vic["stopUntil"], t + sp["stopSec"])
                                elif sp["stopSec"] > 0.0 and su["rng"].random() < max(0.10, 0.75 - rb_v):
                                    vic["stopUntil"] = max(vic["stopUntil"], t + sp["stopSec"])
                                if sp["blindChance"] > 0.0 and su["rng"].random() < sp["blindChance"]:
                                    vic["blindUntil"] = max(vic["blindUntil"], t + 4.0)
                        if sp["atkRateNext"] > 0.0 and not is_os:
                            # 次回攻撃時のみ AS1 consumes the normal attack swing cycle (prevents double-swing 0.2s later)
                            su["atkBusyUntil"] = max(su["atkBusyUntil"], t + u["atkAnimSec"])
                            su["atkWaitTimer"] = u["atkWaitSec"]

            if as1_fired_this_step or t < su["lockUntil"] or u["atkInterval"] > 100.0:
                continue
            # Character.UpdateActionState: m_attackIntervalCounter ONLY ticks when m_actionState != Attacking(4)
            if t < su["atkBusyUntil"] - 1e-6:
                continue
            su["atkWaitTimer"] -= dt
            if su["atkWaitTimer"] <= 0.0:
                tb_m = team_buffs[my_team]
                inb_base = u["inbattleAspdBase"]
                inb_now = max(
                    inb_base,
                    tb_m[4] if t <= tb_m[5] else 0.0,
                    u["osAspd5s"] if t <= su["os5sUntil"] else 0.0,
                )
                dyn_aspd = (1.0 + inb_now * 0.01) / (1.0 + inb_base * 0.01)
                anim_dur = max(0.10, u["atkAnimSec"] / max(0.25, dyn_aspd))
                su["atkBusyUntil"] = t + anim_dur
                su["atkWaitTimer"] = u["atkWaitSec"]
                if u["isHealer"]:
                    n_heal_tgt = int(u.get("baseTargets") or 1)
                    for sks in su["skills"]:
                        if t <= sks[2] and sks[0]["targets"] > n_heal_tgt:
                            n_heal_tgt = sks[0]["targets"]
                    injured = [
                        al for al in vans_by_team[my_team]
                        if al["alive"] and al["hp"] < al["maxHp"]
                    ]
                    injured.sort(key=lambda al: al["hp"] / max(1.0, al["maxHp"]))
                    for al in injured[:n_heal_tgt]:
                        apply_heal(al, cur_atk, t, rev_by_team[my_team])
                else:
                    n_tgt = int(u.get("baseTargets") or 1)
                    n_hits = 1
                    exec_f = 0.0
                    is_warifuri = False
                    for sks in su["skills"]:
                        if t <= sks[2]:
                            if sks[0]["targets"] > n_tgt:
                                n_tgt = sks[0]["targets"]
                            if sks[0]["hits"] > n_hits:
                                n_hits = sks[0]["hits"]
                            if sks[0]["freezeExecChance"] > exec_f:
                                exec_f = sks[0]["freezeExecChance"]
                            if sks[0].get("warifuri"):
                                is_warifuri = True
                    if su["nextTargets"] > n_tgt:
                        n_tgt = su["nextTargets"]
                    if su["nextWarifuri"]:
                        is_warifuri = True
                    if su["nextFreezeExec"] > exec_f:
                        exec_f = su["nextFreezeExec"]
                    if is_warifuri:
                        # 割り振り: round-robin over alive vanguards + alive citadel (N=4,T=5->2,1,1,1; N=3,T=5->2,2,1)
                        pool = [f for f in vans_by_team[foe_team] if f["alive"]] + [c for c in cits_by_team[foe_team] if c["alive"]]
                        if not pool:
                            pool = [f for f in non_cits_by_team[foe_team] if f["alive"]]
                        volley_targets = [pool[i % len(pool)] for i in range(n_tgt)] if pool else []
                    else:
                        targets = [f for f in vans_by_team[foe_team] if f["alive"]]
                        if not targets:
                            targets = [f for f in cits_by_team[foe_team] if f["alive"]]
                            if not targets:
                                targets = [f for f in non_cits_by_team[foe_team] if f["alive"]]
                        volley_targets = targets[:n_tgt]
                    if volley_targets:
                        hit_atk = (
                            cur_atk
                            + atk_rb * (su["nextAtkBonusPct"] * 0.01)
                            + su["hp"] * (su["nextHpToAtkPct"] * 0.01)
                        )
                        su["nextAtkBonusPct"] = 0.0
                        su["nextHpToAtkPct"] = 0.0
                        su["nextTargets"] = 0
                        su["nextWarifuri"] = False
                        su["nextFreezeExec"] = 0.0
                        pc = u["penCopies"]
                        frozen_before = {id(v): (t <= v["freezeUntil"]) for v in volley_targets}
                        exec_popped = set()
                        for vic in volley_targets:
                            for _h in range(n_hits):
                                if not vic["alive"]:
                                    break
                                was_frozen_before = frozen_before.get(id(vic), False)
                                pen_hp = deal_hit(su, vic, hit_atk, u["normMult"], u["hitType"], t)
                                if pen_hp:
                                    # Verified from 1,130 battles (0/550 orphan pen procs, 0/182 unfrozen->freeze+exec combos):
                                    # 10% pen proc (1069) ONLY triggers when main hit penetrates barrier;
                                    # once triggered, each pen proc re-runs Attack-timing status/execute checks,
                                    # but execute requires target to ALREADY be frozen before the arrow landed (0/182 same-arrow combos).
                                    for _ in range(pc):
                                        if vic["alive"]:
                                            deal_hit(su, vic, hit_atk, 0.10, 3, t, can_proc=True)
                                    if was_frozen_before and id(vic) not in exec_popped and vic["alive"] and exec_f > 0.0 and vic["hp"] <= vic["maxHp"] * 0.30:
                                        if vic["u"]["kind"] == "P":
                                            # 1 + pc independent execute rolls within this volley (at most 1 collapse per target)
                                            eff_exec = 1.0 - ((1.0 - min(0.99, exec_f)) ** (1 + pc))
                                            if su["rng"].random() < eff_exec:
                                                exec_popped.add(id(vic))
                                                vic["hp"] = 0.0
                                                handle_collapse(vic, t, by_exec=True)

        if is_pvp:
            c2_dead = any(not x["alive"] for x in cits_by_team[2])
            t2_alive = any(x["alive"] for x in non_cits_by_team[2])
            if c2_dead or not t2_alive:
                winner = 1
                end_t = t
                break
            c1_dead = any(not x["alive"] for x in cits_by_team[1])
            t1_alive = any(x["alive"] for x in non_cits_by_team[1])
            if c1_dead or not t1_alive:
                winner = 2
                end_t = t
                break
        else:
            if not any(x["alive"] for x in by_team[2]):
                winner = 1
                end_t = t
                break
            if not any(x["alive"] for x in non_cits_by_team[1]):
                winner = 2
                end_t = t
                break

    loss_reason = None
    if winner != 1:
        if winner == 0:
            loss_reason = "timeout"
        elif any(x["u"]["team"] == 1 and x["u"]["pos"] == 1 and x["killedByExec"] for x in st_units):
            loss_reason = "vanguard_instant_death"
        elif any(x["u"]["team"] == 1 and x["u"]["pos"] == 1 and x["killedByRev"] for x in st_units):
            loss_reason = "heal_reversal_collapse"
        else:
            loss_reason = "vanguard_collapsed_citadel_broken"

    return {
        "winner": winner,
        "duration": end_t,
        "lossReason": loss_reason,
        "units": [
            {
                "key": x["u"]["key"],
                "name": x["u"]["name"],
                "team": x["u"]["team"],
                "dealt": x["dealt"],
                "deaths": x["deaths"],
                "firstDeathT": x["firstDeathT"],
                "revivesUsed": x["revivesUsed"],
                "healNet": x["healNet"],
                "revLoss": x["revLoss"],
                "revHealIn": x["revHealIn"],
                "as1LockDelaySec": round(x["as1LockDelaySec"], 2),
                "as1CancelledByOs": x["as1CancelledByOs"],
                "as1CastTimes": list(x["as1CastTimes"]),
                "osCastTimes": list(x["osCastTimes"]),
                "freezeUntil": round(x["freezeUntil"], 2),
                "barrier": round(x["barrier"], 1),
                "hp": round(x["hp"], 1),
                "maxHp": round(x["maxHp"], 1),
            }
            for x in st_units
        ],
    }


def _paired_winrate_delta(base_wins, cand_wins):
    """Exact paired CRN win-rate difference and 95% normal CI from per-trial 0/1 outcomes."""
    n = min(len(base_wins or []), len(cand_wins or []))
    if n <= 0:
        return {"deltaPct": 0.0, "ci95HalfPct": 0.0, "ci95RangePct": [0.0, 0.0], "significant": False, "runs": 0}
    diffs = [(cand_wins[i] - base_wins[i]) for i in range(n)]
    mean_d = sum(diffs) / float(n)
    if n > 1:
        var_d = sum((x - mean_d) ** 2 for x in diffs) / float(n - 1)
        se = math.sqrt(var_d / float(n))
    else:
        se = 0.0
    half95 = 1.96 * se
    sig = bool(n >= 20 and abs(mean_d) > half95)
    return {
        "deltaPct": round(mean_d * 100.0, 2),
        "ci95HalfPct": round(half95 * 100.0, 2),
        "ci95RangePct": [round((mean_d - half95) * 100.0, 2), round((mean_d + half95) * 100.0, 2)],
        "significant": sig,
        "runs": n,
    }


def _infer_observed_result(data):
    """Return (raw_code, has_benchmark, display_label) for battle win/loss ground truth."""
    raw = data.get("result")
    if raw and str(raw) not in ("None", "?", ""):
        return str(raw), True, str(raw)
    c1_dead = False
    c2_dead = False
    for a in data.get("actors") or []:
        if a.get("kind") != "C":
            continue
        sv = a.get("survival") or {}
        dead = bool(sv.get("dead")) or (sv.get("endHpPct") is not None and float(sv.get("endHpPct")) <= 0.0)
        if a.get("team") == 1 and dead:
            c1_dead = True
        elif a.get("team") == 2 and dead:
            c2_dead = True
    if c2_dead and not c1_dead:
        return "Win(inferred)", True, "推得:胜(敌城塞破)"
    if c1_dead and not c2_dead:
        return "Lose(inferred)", True, "推得:负(我城塞破)"
    return "None", False, "无实机胜负对照"


def run_monte_carlo_l2(data, catalog, env, runs=2000, seed=42, loadout_overrides=None, os_delay_overrides=None):
    if runs <= 0:
        return None
    tpl = build_l2_template(data, catalog, env, loadout_overrides=loadout_overrides, os_delay_overrides=os_delay_overrides)
    modelled_by_key = {
        (u["team"], u["name"], u["key"]): (not u["isHealer"] and u["atkInterval"] < 100.0 and u["kind"] != "C")
        for u in tpl["units"]
    }
    wins = 0
    losses = 0
    timeouts = 0
    trial_wins = []
    durs = []
    loss_reasons = collections.Counter()
    by_unit = collections.defaultdict(lambda: {"dealt": [], "died": 0, "deathT": [], "revUsed": [], "healNet": [], "revLoss": [], "revHealIn": [], "as1Lock": [], "as1Cancel": [], "team": 1, "name": ""})

    for i in range(runs):
        tr = _run_one_mc_trial(tpl, seed, i)
        durs.append(tr["duration"])
        if tr["winner"] == 1:
            wins += 1
            trial_wins.append(1)
        elif tr["winner"] == 2:
            losses += 1
            trial_wins.append(0)
            if tr["lossReason"]:
                loss_reasons[tr["lossReason"]] += 1
        else:
            timeouts += 1
            trial_wins.append(0)
            loss_reasons["timeout"] += 1
        for ur in tr["units"]:
            uk = (ur["team"], ur["name"], ur["key"])
            st = by_unit[uk]
            st["team"] = ur["team"]
            st["name"] = ur["name"]
            st["dealt"].append(ur["dealt"])
            if ur["deaths"] > 0:
                st["died"] += 1
            if ur["firstDeathT"] is not None:
                st["deathT"].append(ur["firstDeathT"])
            st["revUsed"].append(ur["revivesUsed"])
            st["healNet"].append(ur["healNet"])
            st["revLoss"].append(ur["revLoss"])
            st["revHealIn"].append(ur.get("revHealIn", 0.0))
            st["as1Lock"].append(ur.get("as1LockDelaySec", 0.0))
            st["as1Cancel"].append(ur.get("as1CancelledByOs", 0))

    ci_lo, ci_hi = _wilson_ci95(wins, runs)
    unit_rows = []
    for (tm, nm, uk), st in sorted(by_unit.items(), key=lambda x: (x[0][0], -statistics.mean(x[1]["dealt"]))):
        ds = sorted(st["dealt"])
        p10 = ds[int(0.10 * (len(ds) - 1))]
        p90 = ds[int(0.90 * (len(ds) - 1))]
        unit_rows.append({
            "key": uk,
            "team": tm,
            "name": nm,
            "modelledDamage": bool(modelled_by_key.get((tm, nm, uk), False) or p90 > 0.0),
            "meanDealt": statistics.mean(ds),
            "p10Dealt": p10,
            "p90Dealt": p90,
            "collapseRate": st["died"] / float(runs),
            "meanFirstDeathSec": statistics.mean(st["deathT"]) if st["deathT"] else None,
            "meanRevivesUsed": statistics.mean(st["revUsed"]),
            "meanHealNet": statistics.mean(st["healNet"]),
            "meanRevLoss": statistics.mean(st["revLoss"]),
            "meanRevHealIn": statistics.mean(st["revHealIn"]),
            "meanNetRevDmg": statistics.mean(st["revLoss"]) - statistics.mean(st["revHealIn"]),
            "meanAs1LockDelaySec": round(statistics.mean(st["as1Lock"]), 2) if st["as1Lock"] else 0.0,
            "meanAs1CancelledByOs": round(statistics.mean(st["as1Cancel"]), 3) if st["as1Cancel"] else 0.0,
        })

    sim_enemy_net_rev = sum(r["meanNetRevDmg"] for r in unit_rows if r["team"] == 2)
    sim_ally_net_rev = sum(r["meanNetRevDmg"] for r in unit_rows if r["team"] == 1)
    return {
        "runs": runs,
        "seed": seed,
        "winRate": wins / float(runs),
        "lossRate": losses / float(runs),
        "timeoutRate": timeouts / float(runs),
        "winRateCi95": [round(ci_lo, 4), round(ci_hi, 4)],
        "avgDurationSec": round(statistics.mean(durs), 2),
        "simEnemyNetRevDmg": round(sim_enemy_net_rev, 1),
        "simAllyNetRevDmg": round(sim_ally_net_rev, 1),
        "lossReasons": dict(loss_reasons),
        "unitStats": unit_rows,
        "_trialWins": trial_wins,
    }


# ---------------------------------------------------------------------------
# 6. High-Level Modeling Pipeline, What-If Parsing & Markdown Renderer
# ---------------------------------------------------------------------------

def parse_recipe_loadout(ov, actor, catalog):
    cur = extract_actor_loadout(actor, catalog)
    arts = list(cur.artifacts)
    if "artifacts" in ov:
        arts = []
        for spec in ov["artifacts"]:
            if isinstance(spec, int):
                arts.append(spec)
            else:
                r = catalog.artifacts_by_name.get(str(spec).strip())
                if r:
                    arts.append(r["id"])
    engs = copy.deepcopy(cur.engravings)
    if "engravings" in ov:
        engs = []
        for espec in ov["engravings"]:
            m_raw = espec.get("main")
            eid = m_raw if isinstance(m_raw, int) else catalog.engravings_by_name.get(str(m_raw).strip(), 1)
            lv = int(espec.get("level", 5))
            muts = []
            for ms in espec.get("mutates") or []:
                if isinstance(ms, int):
                    muts.append(ms)
                else:
                    norm = " ".join(str(ms).split())
                    if norm in catalog.mutates_by_text:
                        muts.append(catalog.mutates_by_text[norm])
            engs.append({"id": eid, "level": lv, "mutates": muts})
    return Loadout(artifacts=arts, engravings=engs, runtime_art_objs=cur.runtime_art_objs)


def select_default_target_units(data):
    allies = [a for a, _ in _group_non_summon_actors(data) if a.get("team") == 1 and a.get("kind") != "C"]
    dps_sorted = sorted(allies, key=lambda a: float(a.get("dealt") or 0), reverse=True)
    tank_sorted = sorted([a for a in allies if (a.get("taken") or 0) > 0], key=lambda a: float(a.get("taken") or 0), reverse=True)
    picked = []
    seen = set()
    for a in dps_sorted[:2] + tank_sorted[:2]:
        if a.get("key") not in seen:
            seen.add(a.get("key"))
            picked.append(a)
    return picked


def _extract_os_timing_summary(data, catalog):
    """Extract ally Over Skill auto/manual flags, estimated ready times, and observed first-cast timestamps."""
    st = data.get("skillTimeline") or {}
    obs_by_unit = {}
    for sr in (st.get("rows") or []):
        if sr.get("kind") != "奥义":
            continue
        uname = sr.get("unit") or ""
        ts = [float(x) for x in (sr.get("t") or []) if x is not None]
        if uname and ts:
            prev = obs_by_unit.get(uname)
            if prev is None or min(ts) < prev["firstT"]:
                obs_by_unit[uname] = {"firstT": min(ts), "count": len(ts)}

    rows = []
    for a, _ in _group_non_summon_actors(data):
        if a.get("team") != 1 or a.get("kind") == "C":
            continue
        prof = a.get("profile") or {}
        os_sk = next((sk for sk in (prof.get("skills") or []) if sk.get("kind") == "奥义"), None)
        if not os_sk:
            continue
        uname = a.get("name") or f"#{a.get('key')}"
        pos = prof.get("position") or 1
        sp = _parse_skill_spec(os_sk, pos, catalog=catalog)
        cur_l = extract_actor_loadout(a, catalog)
        ch = extract_unit_chassis(a, catalog, cur_l)
        eff = rebuild_stats(ch, catalog, cur_l)["eff"]
        pas_os_mult = _extract_passive_os_first_cd_mult(a)
        os_cd_red = min(0.6, eff["os_first_cd_pct"] / 100.0)
        ready_est = round(sp["firstCool"] * pas_os_mult * (1.0 - os_cd_red), 1)
        obs_info = obs_by_unit.get(uname)
        obs_t = round(obs_info["firstT"], 2) if obs_info else None
        obs_cnt = obs_info["count"] if obs_info else 0
        obs_delay = round(obs_t - ready_est, 1) if obs_t is not None else None
        appears_delayed = bool((not sp["autoActivate"]) and obs_delay is not None and obs_delay >= 3.5)
        rows.append({
            "unit": uname,
            "skill": sp["name"],
            "skillId": sp.get("id"),
            "autoActivate": bool(sp["autoActivate"]),
            "firstCool": sp["firstCool"],
            "cool": sp["cool"],
            "readyEstSec": ready_est,
            "observedFirstT": obs_t,
            "observedCastCount": obs_cnt,
            "observedDelayEstSec": obs_delay,
            "appearsManuallyDelayed": appears_delayed,
            "_spec": sp,
            "_impact": float(a.get("dealt") or 0.0) + float(a.get("healingGiven") or 0.0) + float(a.get("taken") or 0.0),
        })
    rows.sort(key=lambda r: (r["observedFirstT"] if r["observedFirstT"] is not None else 999.0, r["readyEstSec"], r["unit"]))
    return rows


def _scan_manual_os_delays(data, catalog, env, os_timing, base_mc, runs, seed):
    """Probe manual OS delay timings (CRN paired) on top manual-cast ally Over Skills."""
    if runs <= 0 or not os_timing:
        return None
    scan_runs = min(runs, 150)
    if base_mc is not None and base_mc.get("runs") == scan_runs and base_mc.get("_trialWins"):
        base_scan_mc = base_mc
    else:
        base_scan_mc = run_monte_carlo_l2(data, catalog, env, runs=scan_runs, seed=seed)
    if not base_scan_mc or not base_scan_mc.get("_trialWins"):
        return None
    base_wins = base_scan_mc["_trialWins"]

    # Find ally team HP-buff OS ready times for burst-alignment probes
    team_buff_times = [
        r["readyEstSec"] for r in os_timing
        if (r.get("_spec") or {}).get("teamHpBuff", 0.0) > 0.0 or (r.get("_spec") or {}).get("vanTempHpBuff", 0.0) > 0.0
    ]
    ally_rev_wins = (env.get("healReversalWindowsByTeam") or {}).get(1) or []

    def _has_l2_os_effect(sp):
        return any(
            sp.get(k, 0.0) > 0.0 for k in (
                "atkRateNext", "atkRateDur", "hpToAtkDur", "teamHpBuff", "vanTempHpBuff",
                "selfHpBuff", "barrierAtkMult", "barrierMaxHpPct", "healAtkMult",
                "healSelfMaxHpPct", "bilateralTargetAtkHeal", "stopSec",
            )
        ) or sp.get("hits", 1) > 1

    manual_cands = [r for r in os_timing if (not r["autoActivate"]) and _has_l2_os_effect(r.get("_spec") or {})]
    manual_cands.sort(key=lambda r: r.get("_impact", 0.0), reverse=True)
    manual_cands = manual_cands[:3]
    if not manual_cands:
        return None

    cand_out = []
    for r in manual_cands:
        sp = r.get("_spec") or {}
        ready = r["readyEstSec"]
        raw_delays = []
        # Context probe 1: align DPS OS with a later ally team-HP buff OS
        if sp.get("atkRateDur", 0.0) > 0.0 or sp.get("hpToAtkDur", 0.0) > 0.0 or sp.get("hits", 1) > 1:
            for bt_t in team_buff_times:
                if bt_t > ready + 1.5:
                    raw_delays.append(round((bt_t - ready) * 2.0) / 2.0)
        # Context probe 2: delay heal OS past an overlapping ally heal-reversal window
        if sp.get("healAtkMult", 0.0) > 0.0 or sp.get("bilateralTargetAtkHeal", 0.0) > 0.0 or sp.get("healSelfMaxHpPct", 0.0) > 0.0:
            for w0, w1 in ally_rev_wins:
                if (w0 - 1.5) <= ready <= (w1 + 0.5):
                    raw_delays.append(round((w1 - ready + 1.0) * 2.0) / 2.0)
        raw_delays.extend([-3.0, 3.0, 6.0, 10.0])

        delays = []
        for d in raw_delays:
            if (d < -3.0 or (-1.5 < d < 1.5) or d > 25.0):
                continue
            if all(abs(d - prev) >= 1.5 for prev in delays):
                delays.append(d)
            if len(delays) >= 3:
                break

        probes = []
        for d in delays:
            mc_d = run_monte_carlo_l2(
                data, catalog, env, runs=scan_runs, seed=seed,
                os_delay_overrides={(1, r["unit"]): {"delaySec": d}},
            )
            pd = _paired_winrate_delta(base_wins, mc_d.get("_trialWins") or [])
            probes.append({
                "delaySec": d,
                "winRate": round(mc_d["winRate"], 4),
                "deltaPct": pd["deltaPct"],
                "ci95HalfPct": pd["ci95HalfPct"],
                "significant": pd["significant"],
            })
        if not probes:
            continue
        best = max(probes, key=lambda x: (x["significant"] and x["deltaPct"] > 0, x["deltaPct"]))
        cand_out.append({
            "unit": r["unit"],
            "skill": r["skill"],
            "readyEstSec": ready,
            "bestDelaySec": best["delaySec"],
            "bestWinRate": best["winRate"],
            "deltaPct": best["deltaPct"],
            "ci95HalfPct": best["ci95HalfPct"],
            "significant": best["significant"],
            "recommended": bool(best["significant"] and best["deltaPct"] > 0.0),
            "probes": probes,
        })

    return {"runs": scan_runs, "candidates": cand_out} if cand_out else None


def get_modeled_registry():
    """Dynamically expose ability IDs and talent types modeled by battle_model.py (single source of truth for A2)."""
    return {
        "abilityIds": {81, 88, 97, 101, 20068},
        "ignorableAbilityIds": {403, 11010, 11020, 12001},
        "talentTypes": {
            1, 6, 8, 11, 16, 26, 44, 47, 78, 80, 86, 89, 90, 515, 519,
            1004, 1005, 1006, 1021, 1038, 1041, 1042, 1060, 1094,
        },
        "staticPanelTalentTypes": {1, 6, 11, 16, 26, 44, 47, 78, 80, 86, 89, 90, 1001, 1002},
        "ignorableMarkerTalentTypes": {66, 511, 911, 1029, 1045, 1063},
    }


_HIGH_IMPACT_KEYWORDS = (
    "凍結", "石化", "停止", "眩暈", "スタン", "気絶", "沈黙",
    "無効", "解除", "ダメージ軽減", "被ダメージ-", "被ダメージを",
    "反転", "無敵", "不死", "復活", "即死", "身代わり",
    "バリア", "シールド", "味方全体", "属性の味方",
    "冻结", "免疫", "净化", "减伤", "反转", "护盾",
)
_SEVERE_ENEMY_KEYWORDS = (
    "凍結", "石化", "停止", "無効", "解除", "ダメージ軽減", "被ダメージ-", "反転", "無敵", "不死", "即死",
)


def _skill_unmodeled_mechanisms(sk, unit_pos, catalog=None):
    """Compare high-impact keywords in skill desc against fields actually parsed by _parse_skill_spec."""
    desc = str(sk.get("desc") or "")
    if not desc:
        return []
    sp = _parse_skill_spec(sk, unit_pos, catalog)
    missing = []
    if any(k in desc for k in ("解除", "無効", "净化", "免疫")) and sp.get("cleanseFrzPetSec", 0.0) <= 0.0 and not sp.get("immuneStunMadness"):
        missing.append("解控/免疫")
    if any(k in desc for k in ("凍結", "石化", "冻结")) and sp.get("aoeFrzPetDur", 0.0) <= 0.0 and sp.get("freezeDur", 0.0) <= 0.0 and sp.get("freezeExecChance", 0.0) <= 0.0:
        missing.append("冻结/石化")
    if "停止" in desc and sp.get("stopSec", 0.0) <= 0.0:
        missing.append("时间停止")
    if any(k in desc for k in ("無敵", "不死")):
        missing.append("无敌/不死")
    if any(k in desc for k in ("ダメージ軽減", "被ダメージ-", "被ダメージを", "减伤")):
        missing.append("减伤")
    if any(k in desc for k in ("バリア", "シールド", "护盾")) and sp.get("barrierAtkMult", 0.0) <= 0.0 and sp.get("barrierMaxHpPct", 0.0) <= 0.0:
        missing.append("护盾")
    if any(k in desc for k in ("反転", "反转")) and sp.get("bilateralTargetAtkHeal", 0.0) <= 0.0:
        missing.append("回复反转")
    return missing


def audit_base_to_live_sanity(export_data):
    """Layer A1 (P1): Flag extreme base->live stat ratio anomalies without assuming account-wide passives."""
    items = []
    if not isinstance(export_data, dict):
        return items
    is_pvp = (export_data.get("quest") == 9999)
    for a, _ in _group_non_summon_actors(export_data):
        if a.get("kind") == "C":
            continue
        prof = a.get("profile") or {}
        base = prof.get("base") or {}
        live, _ = _pick_clean_live(prof)
        b_hp = float(base.get("life") or 0.0)
        l_hp = float(live.get("maxLife") or 0.0)
        b_atk = float(base.get("power") or 0.0)
        l_atk = float(live.get("power") or 0.0)
        uname = a.get("name") or f"#{a.get('key')}"
        side = "ally" if a.get("team") == 1 else "enemy"
        if b_hp > 0.0 and l_hp > 0.0:
            ratio = l_hp / b_hp
            if l_hp < b_hp * 0.98:
                items.append(DiagnosticItem(
                    code="BASE_LIVE_OUT_OF_BOUNDS",
                    severity="WARN",
                    layer="A_BASE_LIVE",
                    scope="unit",
                    target=f"{uname} ({side})",
                    title=f"live 血量低于 base ({ratio:.2f}x)",
                    evidence={"baseLife": round(b_hp, 1), "liveMaxLife": round(l_hp, 1), "ratio": round(ratio, 3)},
                    suspectedCause="导出快照可能异常或存在未建模的最大耐久削减效果",
                    userAction=f"核对 {uname} 的实机面板与战斗中最大耐久减益",
                    affectedUnits=[uname] if side == "ally" else [],
                ))
            elif is_pvp and (ratio < 7.0 or ratio > 30.0):
                items.append(DiagnosticItem(
                    code="BASE_LIVE_OUT_OF_BOUNDS",
                    severity="WARN",
                    layer="A_BASE_LIVE",
                    scope="unit",
                    target=f"{uname} ({side})",
                    title=f"PvP 血量倍率越界 ({ratio:.2f}x)",
                    evidence={"baseLife": round(b_hp, 1), "liveMaxLife": round(l_hp, 1), "ratio": round(ratio, 3), "expectedRange": "[7.0, 30.0]"},
                    suspectedCause="PvP 9x 血量池外存在超大额未建模耐久倍率或异常快照",
                    userAction=f"确认 {uname} 是否带有非常规开局血量翻倍被动或导出时已叠加多轮永续增血",
                    affectedUnits=[uname] if side == "ally" else [],
                ))
        if b_atk > 0.0 and l_atk > 0.0 and l_atk < b_atk * 0.5:
            items.append(DiagnosticItem(
                code="BASE_LIVE_OUT_OF_BOUNDS",
                severity="WARN",
                layer="A_BASE_LIVE",
                scope="unit",
                target=f"{uname} ({side})",
                title=f"live 攻击显著低于 base ({l_atk / b_atk:.2f}x)",
                evidence={"basePower": round(b_atk, 1), "livePower": round(l_atk, 1)},
                suspectedCause="导出时可能处于强降攻减益快照",
                userAction=f"核对 {uname} 的攻击底盘是否被降攻污染",
                affectedUnits=[uname] if side == "ally" else [],
            ))
    return items


def audit_kit_coverage(export_data, l2_cal, catalog=None):
    """Layer A2 (P0): Detect unmodeled high-impact skills/abilities, noise-suppressed when L2 backtest is tight."""
    items = []
    if not isinstance(export_data, dict):
        return items
    reg = get_modeled_registry()
    modeled_ab_ids = reg["abilityIds"]
    ignorable_ab_ids = reg["ignorableAbilityIds"]
    modeled_tids = reg["talentTypes"]
    static_tids = reg["staticPanelTalentTypes"]
    marker_tids = reg["ignorableMarkerTalentTypes"]

    metrics = (l2_cal or {}).get("metrics") or {}
    wape = float(metrics.get("wapePct") or 0.0)
    l2_status = str((l2_cal or {}).get("status") or "ok")
    max_carry_err = float(metrics.get("maxCarryAbsRelErrPct") or 0.0)
    l2_tight = (l2_status == "ok" and wape < 15.0 and max_carry_err < 20.0)

    tl_casts = collections.Counter()
    for row in ((export_data.get("skillTimeline") or {}).get("rows") or []):
        uname = str(row.get("unit") or "")
        sname = str(row.get("skill") or "")
        n_cast = int(row.get("n") or len(row.get("t") or []))
        if uname and sname:
            tl_casts[(uname, sname)] += n_cast

    for a, _ in _group_non_summon_actors(export_data):
        if a.get("kind") == "C":
            continue
        uname = a.get("name") or f"#{a.get('key')}"
        is_enemy = (a.get("team") != 1)
        side = "enemy" if is_enemy else "ally"
        prof = a.get("profile") or {}
        pos = prof.get("position") or (1 if (a.get("taken") or 0) > 0 else 2)

        unmodeled_parts = []
        severe_hit = False

        for ab in (a.get("abilities") or []):
            if (ab.get("slotName") in ("神器", "刻印", "クラス", "ジョブ")) or (ab.get("slot") in (9, 10)):
                continue
            ab_id = ab.get("id")
            ab_name = str(ab.get("name") or f"ab#{ab_id}")
            ab_desc = str(ab.get("desc") or "")
            if ab_id in modeled_ab_ids or ab_id in ignorable_ab_ids or "非表示用" in ab_name:
                continue
            tals = ab.get("talents") or []
            unmod_tids = [
                int(t.get("type")) for t in tals
                if t.get("type") is not None
                and int(t.get("type")) not in modeled_tids
                and int(t.get("type")) not in static_tids
                and int(t.get("type")) not in marker_tids
            ]
            kw_hit = any(k in ab_desc or k in ab_name for k in _HIGH_IMPACT_KEYWORDS)
            if (unmod_tids and (kw_hit or any(tid >= 500 for tid in unmod_tids))) or (not tals and kw_hit):
                unmodeled_parts.append(f"被动《{ab_name}》(id={ab_id}, tids={unmod_tids[:3]})")
                if any(k in ab_desc or k in ab_name for k in _SEVERE_ENEMY_KEYWORDS) or any(tid in (514, 516, 517, 518, 1007, 1008, 1061) for tid in unmod_tids):
                    severe_hit = True

        for sk in (prof.get("skills") or []):
            sname = str(sk.get("name") or f"sk#{sk.get('id')}")
            kind = str(sk.get("kind") or "")
            cast_cnt = tl_casts.get((uname, sname), 0)
            if cast_cnt <= 0 and kind not in ("被动", "パッシブ", "奥义"):
                continue
            missing = _skill_unmodeled_mechanisms(sk, pos, catalog)
            if missing:
                unmodeled_parts.append(f"{kind}《{sname}》缺[{ '/'.join(missing) }]")
                if any(m in ("解控/免疫", "冻结/石化", "时间停止", "无敌/不死", "减伤", "回复反转") for m in missing):
                    severe_hit = True

        if not unmodeled_parts:
            continue

        if l2_tight:
            sev = "INFO"
        elif is_enemy and severe_hit and wape >= 30.0:
            sev = "BLOCK"
        else:
            sev = "WARN"

        items.append(DiagnosticItem(
            code="UNMODELED_HIGH_IMPACT_KIT",
            severity=sev,
            layer="A_COVERAGE",
            scope="battle" if is_enemy else "unit",
            target=f"{uname} ({side})",
            title=f"存在 {len(unmodeled_parts)} 项未完全建模的高影响机制",
            evidence={
                "items": unmodeled_parts[:4],
                "l2WapePct": round(wape, 1),
                "l2Status": l2_status,
            },
            suspectedCause=f"{uname} 的部分运行时控场/减伤/免疫或被动天赋尚未在 L2 仿真中完整实现",
            userAction=f"若本场回测误差偏大，优先核查 {uname} 上述技能/被动对实战承伤与输出的影响并补齐建模",
            affectedUnits=[] if is_enemy else [uname],
        ))
    return items


def audit_calc_residuals(export_data, l2_cal=None):
    """Layer A3 (P0): Single-pass events[].calc formula residual & unexplained takenMult step-drop detector."""
    items = []
    if not isinstance(export_data, dict):
        return items
    events = export_data.get("events") or []
    if not events:
        return items

    name_by_key = {}
    team_by_key = {}
    kind_by_key = {}
    polypoid_teams = set()
    polypoid_share_keys = set()
    for a in (export_data.get("actors") or []):
        k = a.get("key")
        nm = a.get("name") or f"#{k}"
        tm = a.get("team", 1)
        uid = (a.get("profile") or {}).get("unitId")
        name_by_key[k] = nm
        team_by_key[k] = tm
        kind_by_key[k] = a.get("kind") or "P"
        if nm == "ポリポイド" or uid == 30097:
            polypoid_teams.add(tm)
            polypoid_share_keys.add(k)
    for a in (export_data.get("actors") or []):
        k = a.get("key")
        nm = a.get("name") or f"#{k}"
        tm = a.get("team", 1)
        uid = (a.get("profile") or {}).get("unitId")
        if tm in polypoid_teams and (nm == "ブラヴァ" or uid == 97):
            polypoid_share_keys.add(k)

    metrics = (l2_cal or {}).get("metrics") or {}
    l2_tight = (
        isinstance(l2_cal, dict)
        and l2_cal.get("status") == "ok"
        and float(metrics.get("wapePct") or 0.0) < 15.0
        and float(metrics.get("maxCarryAbsRelErrPct") or 0.0) < 20.0
    )

    group_errs = collections.defaultdict(list)
    group_obs = collections.defaultdict(list)
    group_pred = collections.defaultdict(list)
    vic_taken_seq = collections.defaultdict(list)

    for ev in events:
        if ev.get("type") != "dmg" or ev.get("friendly"):
            continue
        calc = ev.get("calc")
        if not isinstance(calc, dict):
            continue
        # Skip untrusted calc pairings, crit hits (theory is pre-crit), source!=0 bonus pen hits, unknown atkKey, and Citadel targets
        if calc.get("pairTrusted") is False or ev.get("crit") or ev.get("atkKey") in (None, "", 0) or int(ev.get("source") or 0) != 0:
            continue
        vk = ev.get("vicKey")
        if kind_by_key.get(vk) == "C":
            continue
        obs = float(ev.get("nominal") or ev.get("amount") or 0.0)
        if obs < 50.0:
            continue
        ak = ev.get("atkKey")
        eff_id = calc.get("effectId") or ev.get("source") or 0
        theory = float(calc.get("theory") or 0.0)
        if theory <= 0.0:
            base_v = float(calc.get("base") or 0.0)
            dm = float(calc.get("dealtMult") or 1.0)
            tm = float(calc.get("takenMult") or 1.0)
            theory = base_v * dm * tm
        def _matches_polypoid_split():
            if vk not in polypoid_share_keys:
                return False
            ap_v = float(calc.get("attackPower") or 0.0)
            eff_d_v = float(calc.get("effectiveDefense") or 0.0)
            ht_v = int(calc.get("hitType") or 1)
            attr_m_v = float(calc.get("attrMult") or 1.0)
            dm_v = float(calc.get("dealtMult") or 1.0)
            tm_v = float(calc.get("takenMult") or 1.0)
            crit_m_v = max(1.0, float(calc.get("critDamageRate") or 150.0) / 100.0) if ev.get("crit") else 1.0
            if ap_v > 0.0:
                half_base = (ap_v * 0.5) if ht_v == 3 else max(ap_v * 0.025, ap_v * 0.5 - eff_d_v)
                half_th = half_base * attr_m_v * dm_v * tm_v * crit_m_v
            else:
                half_th = theory * 0.5 * crit_m_v
            return half_th > 0.0 and abs(obs - half_th) / max(1.0, obs) <= 0.12

        res_v = calc.get("residual")
        if res_v is not None and float(res_v) > 0.0:
            rv = float(res_v)
            cd_r = max(1.0, float(calc.get("critDamageRate") or 150.0) / 100.0)
            # Skip known 割り振り multi-hit integer volleys (2x..5x) and volley*crit multiples
            is_known_volley = any(
                abs(rv - float(k)) <= 0.04 * k or abs(rv - k * cd_r) <= 0.04 * k * cd_r
                for k in (2, 3, 4, 5)
            ) or abs(rv - cd_r) <= 0.04 * cd_r
            if is_known_volley or _matches_polypoid_split():
                rel_err = None
            else:
                rel_err = (1.0 / rv) - 1.0
        elif theory > 0.0:
            rel_err = None if _matches_polypoid_split() else ((theory - obs) / obs)
        else:
            rel_err = None
        if rel_err is not None:
            gkey = (ak, vk, eff_id)
            group_errs[gkey].append(rel_err)
            group_obs[gkey].append(obs)
            group_pred[gkey].append(theory if theory > 0.0 else obs * (1.0 + rel_err))
        tm_val = calc.get("takenMult")
        if tm_val is not None and float(tm_val) > 0.0:
            vic_fold_prod = 1.0
            for f in (calc.get("fold") or []):
                if f.get("side") == "vic" and f.get("factor") is not None:
                    vic_fold_prod *= max(0.05, float(f.get("factor")))
            unexp_tm = float(tm_val) / max(0.05, vic_fold_prod)
            vic_taken_seq[vk].append((float(ev.get("t") or 0.0), float(tm_val), unexp_tm))

    for (ak, vk, eff_id), errs in group_errs.items():
        if len(errs) < 5:
            continue
        med_err = statistics.median(errs)
        if abs(med_err) <= 0.05:
            continue
        aname = name_by_key.get(ak, f"#{ak}")
        vname = name_by_key.get(vk, f"#{vk}")
        sev = "INFO" if l2_tight else ("BLOCK" if abs(med_err) > 0.15 else "WARN")
        items.append(DiagnosticItem(
            code="CALC_FORMULA_BIAS",
            severity=sev,
            layer="A_CALC",
            scope="unit",
            target=f"{aname} -> {vname} (eff={eff_id})",
            title=f"逐击伤害公式残差中位数 {med_err * 100:+.1f}%",
            evidence={
                "samples": len(errs),
                "medianObs": round(statistics.median(group_obs[(ak, vk, eff_id)]), 1),
                "medianPred": round(statistics.median(group_pred[(ak, vk, eff_id)]), 1),
                "medianRelErrPct": round(med_err * 100.0, 2),
            },
            suspectedCause="calc 乘区存在未归因倍率（隐藏增/减伤、属性克制或特殊护盾/真伤分支）",
            userAction=f"抽查 {aname} 攻击 {vname} (effectId={eff_id}) 的 events[].calc 残差项",
            affectedUnits=[aname] if team_by_key.get(ak) == 1 else [],
        ))

    for vk, seq in vic_taken_seq.items():
        if len(seq) < 6:
            continue
        seq.sort(key=lambda x: x[0])
        base_unexp = statistics.median(x[2] for x in seq[:min(5, len(seq))])
        if base_unexp <= 0.05:
            continue
        run_cnt = 0
        run_start = 0.0
        min_unexp = base_unexp
        triggered = None
        for ts, tm_val, unexp_tm in seq:
            if unexp_tm <= base_unexp * 0.75:
                if run_cnt == 0:
                    run_start = ts
                    min_unexp = unexp_tm
                else:
                    min_unexp = min(min_unexp, unexp_tm)
                run_cnt += 1
                if run_cnt >= 3 and triggered is None:
                    triggered = (run_start, ts, min_unexp)
            else:
                run_cnt = 0
        if triggered is not None:
            vname = name_by_key.get(vk, f"#{vk}")
            side = "ally" if team_by_key.get(vk) == 1 else "enemy"
            drop_pct = (1.0 - triggered[2] / base_unexp) * 100.0
            items.append(DiagnosticItem(
                code="UNEXPLAINED_TAKEN_MULT_DROP",
                severity="WARN",
                layer="A_CALC",
                scope="battle" if side == "enemy" else "unit",
                target=f"{vname} ({side})",
                title=f"t={triggered[0]:.1f}s 起受击倍率无归因骤降 -{drop_pct:.0f}%",
                evidence={
                    "baselineUnexpTakenMult": round(base_unexp, 3),
                    "droppedUnexpTakenMult": round(triggered[2], 3),
                    "dropPct": round(drop_pct, 1),
                    "startSec": round(triggered[0], 1),
                },
                suspectedCause="目标在战斗中触发了未被 calc.fold/模型覆盖的动态减伤或状态免伤",
                userAction=f"核查 {vname} 在 t={triggered[0]:.1f}s 附近触发的减伤技能/被动（如冰冻/石化减伤）",
                affectedUnits=[vname] if side == "ally" else [],
            ))
    return items


def _evaluate_l2_calibration(env, base_mc, bt, export_data=None):
    """Layer A4 (P0): Multi-dimensional L2 backtest calibration gate (WAPE + carry residuals + outcome/survival/mechanics)."""
    is_pve = (env.get("mode") == "pve")
    if is_pve:
        return {
            "calibrated": False,
            "winRateSuppressed": True,
            "status": "pve_skipped",
            "reason": "pve_mode",
            "message": "PvE 讨伐/副本的胜利条件与多体/分阶段 Boss 血量不适用 PvP 胜率仿真，不输出 L2 胜率；请以 L1 期望输出/EHP 为准",
            "metrics": {},
            "_diagItems": [],
        }

    diag_items = []
    metrics = {}
    if bt:
        team_err = float(bt.get("teamRelErrorPct") or 0.0)
        wape = float(bt.get("unitWapePct") or 0.0)
        in_band = int(bt.get("unitsInP10P90") or 0)
        compared = int(bt.get("unitsCompared") or 0)
        in_band_ratio = (in_band / compared) if compared > 0 else 1.0
        obs_dur = float(bt.get("observedDurationSec") or 0.0)
        sim_dur = float(bt.get("simDurationSec") or 0.0)
        dur_err = float(bt.get("durationErrorSec") or (sim_dur - obs_dur))
        units = bt.get("units") or []
        obs_mod_total = sum(float(u.get("observedDealt") or 0.0) for u in units if u.get("modelledDamage"))
        modelled_units = [u for u in units if u.get("modelledDamage")]
        modelled_units.sort(key=lambda u: -float(u.get("observedDealt") or 0.0))

        max_carry_abs_err = 0.0
        # 1) Legacy extreme team error
        if abs(team_err) >= 80.0:
            diag_items.append(DiagnosticItem(
                code="L2_TEAM_ERR_EXTREME",
                severity="BLOCK",
                layer="A_L2_CAL",
                scope="battle",
                target="全队直伤回测",
                title=f"全队回测偏差极端 ({team_err:+.1f}%)",
                evidence={"teamRelErrorPct": round(team_err, 1), "wapePct": round(wape, 1)},
                suspectedCause="L2 全队输出规模与实机严重偏离，可能缺失核心机制或环境倍率",
                userAction="先核对未建模机制与实机战报，勿直接采用 L2 胜率结论",
            ))

        # 2) WAPE gate (prevents positive/negative canceling residuals)
        if compared > 0 and obs_mod_total >= 50_000.0:
            if wape >= 35.0:
                diag_items.append(DiagnosticItem(
                    code="L2_WAPE_UNTRUSTED",
                    severity="BLOCK",
                    layer="A_L2_CAL",
                    scope="battle",
                    target="全队回测 WAPE",
                    title=f"分角色加权误差 WAPE={wape:.1f}% (>=35%)",
                    evidence={"wapePct": round(wape, 1), "teamRelErrorPct": round(team_err, 1), "inBand": f"{in_band}/{compared}"},
                    suspectedCause="分角色误差过大（可能被正负抵消掩盖），L2 胜率与换装差值可靠性不足",
                    userAction="优先核查高残差单卡与敌我未建模技能后再采纳 L2 换装建议",
                ))
            elif wape >= 20.0:
                diag_items.append(DiagnosticItem(
                    code="L2_WAPE_DEGRADED",
                    severity="WARN",
                    layer="A_L2_CAL",
                    scope="battle",
                    target="全队回测 WAPE",
                    title=f"分角色加权误差偏高 WAPE={wape:.1f}%",
                    evidence={"wapePct": round(wape, 1), "teamRelErrorPct": round(team_err, 1), "inBand": f"{in_band}/{compared}"},
                    suspectedCause="部分角色输出节奏、减伤或控场覆盖存在误差",
                    userAction="采纳微弱胜率提升（<3%）前请结合单卡残差复核",
                ))

        # 3) Core carry single-unit residual gate
        for rank_idx, u in enumerate(modelled_units):
            obs_u = float(u.get("observedDealt") or 0.0)
            sim_u = float(u.get("simMeanDealt") or 0.0)
            rel_u = float(u.get("relErrorPct") or 0.0)
            share_pct = (obs_u / obs_mod_total * 100.0) if obs_mod_total > 0 else 0.0
            is_core = (obs_u >= 50_000.0) and (share_pct >= 15.0 or rank_idx < 2)
            if not is_core:
                continue
            max_carry_abs_err = max(max_carry_abs_err, abs(rel_u))
            uname = str(u.get("unit") or "?")
            if abs(rel_u) >= 45.0 and share_pct >= 25.0:
                diag_items.append(DiagnosticItem(
                    code="L2_CARRY_RESIDUAL_BLOCK",
                    severity="BLOCK",
                    layer="A_L2_CAL",
                    scope="unit",
                    target=uname,
                    title=f"核心主力回测偏差 {rel_u:+.1f}% (占比 {share_pct:.0f}%)",
                    evidence={"observed": round(obs_u, 0), "predicted": round(sim_u, 0), "relErrPct": round(rel_u, 1), "sharePct": round(share_pct, 1)},
                    suspectedCause=f"{uname} 的技能倍率、控场停手、护盾破盾或增减伤乘区在 L2 中存在显著错估",
                    userAction=f"先核实 {uname} 的实机输出曲线与受控/减伤事件，暂缓按 L2 胜率调整该卡配装",
                    affectedUnits=[uname],
                ))
            elif abs(rel_u) >= 25.0:
                diag_items.append(DiagnosticItem(
                    code="L2_CARRY_RESIDUAL_WARN",
                    severity="WARN",
                    layer="A_L2_CAL",
                    scope="unit",
                    target=uname,
                    title=f"主力角色回测偏差 {rel_u:+.1f}% (占比 {share_pct:.0f}%)",
                    evidence={"observed": round(obs_u, 0), "predicted": round(sim_u, 0), "relErrPct": round(rel_u, 1), "sharePct": round(share_pct, 1)},
                    suspectedCause=f"{uname} 的实际攻速/目标分配/护盾或敌方控场覆盖与 L2 假设存在差异",
                    userAction=f"参考 {uname} 的 L2 推荐时请重点对比 L1 反事实输出与实机手感",
                    affectedUnits=[uname],
                ))

        # 4) P10-P90 band coverage
        if compared > 0 and in_band == 0:
            diag_items.append(DiagnosticItem(
                code="L2_ZERO_IN_BAND",
                severity="BLOCK",
                layer="A_L2_CAL",
                scope="battle",
                target="P10-P90 区间命中",
                title=f"所有已建模角色 (0/{compared}) 均落出 P10-P90 区间",
                evidence={"inBand": in_band, "compared": compared, "teamRelErrorPct": round(team_err, 1)},
                suspectedCause="L2 整体节奏或伤害尺度系统性偏离实机",
                userAction="排查未建模环境机制或时长偏差，勿信任本场 L2 胜率",
            ))
        elif compared >= 2 and in_band_ratio < 0.5:
            diag_items.append(DiagnosticItem(
                code="L2_LOW_BAND_COVERAGE",
                severity="WARN",
                layer="A_L2_CAL",
                scope="battle",
                target="P10-P90 区间命中",
                title=f"区间覆盖率偏低 ({in_band}/{compared} < 50%)",
                evidence={"inBand": in_band, "compared": compared},
                suspectedCause="多名主力的仿真分布与实机偏离",
                userAction="关注落出区间的角色并核对单卡偏差原因",
            ))

        # 5) Outcome flip
        obs_res = str(bt.get("observedResult") or "")
        sim_wr = float(bt.get("simWinRate") or 0.0)
        if (obs_res == "win" and sim_wr < 0.20) or (obs_res == "loss" and sim_wr > 0.80):
            diag_items.append(DiagnosticItem(
                code="L2_OUTCOME_FLIP",
                severity="BLOCK" if wape >= 25.0 else "WARN",
                layer="A_L2_CAL",
                scope="battle",
                target="胜负一致性",
                title=f"实机 {bt.get('observedResultLabel')} 但 L2 胜率 {sim_wr * 100:.1f}%",
                evidence={"observedResult": obs_res, "simWinRatePct": round(sim_wr * 100.0, 1), "wapePct": round(wape, 1)},
                suspectedCause="实机关键胜负手（即死/爆发/保命/反转）在 L2 中分布与实机明显相反",
                userAction="确认该场是否为极小概率运气局，或存在未建模胜负机制",
            ))

        # 6) Duration mismatch
        if obs_dur >= 10.0 and abs(dur_err) > max(12.0, 0.25 * obs_dur):
            diag_items.append(DiagnosticItem(
                code="L2_DURATION_MISMATCH",
                severity="WARN",
                layer="A_L2_CAL",
                scope="battle",
                target="战斗时长一致性",
                title=f"仿真时长 {sim_dur:.1f}s vs 实机 {obs_dur:.1f}s ({dur_err:+.1f}s)",
                evidence={"observedSec": round(obs_dur, 1), "simSec": round(sim_dur, 1), "deltaSec": round(dur_err, 1)},
                suspectedCause="前排倒坦速度、破盾效率或回复/减伤循环与实机节奏不同步",
                userAction="检查前排倒坦时刻与敌方减伤/治疗覆盖",
            ))

        # 7) Survival & mechanic consistency (when export_data & base_mc are available)
        if isinstance(export_data, dict) and isinstance(base_mc, dict):
            sim_by_name = {u["name"]: u for u in (base_mc.get("unitStats") or []) if u.get("team") == 1}
            for a, _ in _group_non_summon_actors(export_data):
                if a.get("team") != 1 or a.get("kind") == "C":
                    continue
                prof = a.get("profile") or {}
                if (prof.get("position") or 2) != 1:
                    continue
                sv = a.get("survival") or {}
                uname = a.get("name") or ""
                su = sim_by_name.get(uname)
                if not sv or not su:
                    continue
                obs_deaths = int(sv.get("deaths") or 0)
                min_hp = float(sv.get("minHpPct") if sv.get("minHpPct") is not None else 100.0)
                coll = float(su.get("collapseRate") or 0.0)
                if (obs_deaths == 0 and min_hp > 30.0 and coll >= 0.60) or (obs_deaths > 0 and coll <= 0.15):
                    diag_items.append(DiagnosticItem(
                        code="L2_SURVIVAL_MISMATCH",
                        severity="WARN",
                        layer="A_L2_CAL",
                        scope="unit",
                        target=uname,
                        title=f"生存状态错配 (实机死{obs_deaths}次/最低{min_hp:.0f}% vs L2倒坦{coll * 100:.0f}%)",
                        evidence={"obsDeaths": obs_deaths, "obsMinHpPct": round(min_hp, 1), "simCollapsePct": round(coll * 100.0, 1)},
                        suspectedCause="坦度/复活/敌方即死或回复反转扣血与实机存在明显偏差",
                        userAction=f"核对 {uname} 的实机复活触发、护盾吸收与受反噬血量曲线",
                        affectedUnits=[uname],
                    ))

            rev_net_map = (env or {}).get("healReversalNetByTeam") or {}
            rev_t2 = rev_net_map.get(2) or rev_net_map.get("2") or {}
            obs_enemy_rev = float(rev_t2.get("netHpDrop") if rev_t2.get("netHpDrop") is not None else (rev_t2.get("netLoss") or 0.0))
            sim_enemy_rev = float(base_mc.get("simEnemyNetRevDmg") or 0.0)
            if env.get("healReversalActive") and max(obs_enemy_rev, sim_enemy_rev) >= 1_000_000.0:
                if obs_enemy_rev <= 0.0:
                    diag_items.append(DiagnosticItem(
                        code="L2_MECHANIC_MISMATCH",
                        severity="WARN",
                        layer="A_L2_CAL",
                        scope="battle",
                        target="回复反转净伤害",
                        title=f"对敌反转净伤偏差 (实测 0.0万 vs L2 {sim_enemy_rev / 1e4:.1f}万)",
                        evidence={"obsNetRev": 0.0, "simNetRev": round(sim_enemy_rev, 0), "absDelta": round(sim_enemy_rev, 0)},
                        suspectedCause="反转窗口衔接、敌方治疗频率或自回神器周期在 L2 中存在偏差",
                        userAction="复核双方反转技能轴与周期回血触发次数",
                    ))
                else:
                    rel_rev = abs(sim_enemy_rev - obs_enemy_rev) / obs_enemy_rev
                    if rel_rev > 0.40:
                        diag_items.append(DiagnosticItem(
                            code="L2_MECHANIC_MISMATCH",
                            severity="WARN",
                            layer="A_L2_CAL",
                            scope="battle",
                            target="回复反转净伤害",
                            title=f"对敌反转净伤偏差 (实测 {obs_enemy_rev / 1e4:.1f}万 vs L2 {sim_enemy_rev / 1e4:.1f}万)",
                            evidence={"obsNetRev": round(obs_enemy_rev, 0), "simNetRev": round(sim_enemy_rev, 0), "relErrPct": round(rel_rev * 100.0, 1)},
                            suspectedCause="反转窗口衔接、敌方治疗频率或自回神器周期在 L2 中存在偏差",
                            userAction="复核双方反转技能轴与周期回血触发次数",
                        ))

        metrics = {
            "wapePct": round(wape, 2),
            "teamRelErrorPct": round(team_err, 2),
            "inBandRatio": round(in_band_ratio, 3),
            "maxCarryAbsRelErrPct": round(max_carry_abs_err, 2),
            "durationErrorSec": round(dur_err, 2),
        }
        has_block = any(d.severity == "BLOCK" for d in diag_items)
        has_warn = any(d.severity == "WARN" for d in diag_items)
        if has_block:
            return {
                "calibrated": False,
                "winRateSuppressed": False,
                "status": "uncalibrated",
                "reason": "backtest_uncalibrated",
                "teamRelErrorPct": round(team_err, 2),
                "unitWapePct": round(wape, 2),
                "unitsInP10P90": in_band,
                "unitsCompared": compared,
                "metrics": metrics,
                "message": f"未校准（回测全队偏差 {team_err:+.1f}%，WAPE {wape:.1f}%，落入 P10–P90 {in_band}/{compared} 人，L2 胜率不可信）",
                "_diagItems": diag_items,
            }
        if has_warn:
            return {
                "calibrated": True,
                "winRateSuppressed": False,
                "status": "degraded",
                "reason": "backtest_degraded",
                "teamRelErrorPct": round(team_err, 2),
                "unitWapePct": round(wape, 2),
                "unitsInP10P90": in_band,
                "unitsCompared": compared,
                "metrics": metrics,
                "message": f"降级校准（WAPE {wape:.1f}%，存在单卡/时长/机制告警，请结合顶部待确认项审阅）",
                "_diagItems": diag_items,
            }
        return {
            "calibrated": True,
            "winRateSuppressed": False,
            "status": "ok",
            "reason": "ok",
            "teamRelErrorPct": round(team_err, 2),
            "unitWapePct": round(wape, 2),
            "unitsInP10P90": in_band,
            "unitsCompared": compared,
            "metrics": metrics,
            "_diagItems": [],
        }

    if base_mc is not None:
        return {"calibrated": True, "winRateSuppressed": False, "status": "ok", "reason": "ok", "metrics": {}, "_diagItems": []}
    return None


def _extract_item_tactical_tags(loadout, catalog, unit_ctx=None):
    """Extract non-DPS tactical utility tags from a Loadout's artifacts & mutates."""
    tags = {}
    if loadout is None or catalog is None:
        return tags
    ctx_probe = unit_ctx if unit_ctx is not None else {"position": 1}
    for aid in (loadout.artifacts or ()):
        r = catalog.artifacts_by_id.get(aid) or {}
        nm = str(r.get("name") or f"art#{aid}")
        txt = str(r.get("text") or "")
        ef = catalog.artifact_effect(aid, ctx_probe)
        if ef.get("inbattle_aspd_max", 0.0) > 0.0 or "時の砂時計" in nm or "攻撃速度" in txt:
            tags.setdefault("ASPD_TIMING", []).append(nm)
        if ef.get("os_first_cd_pct", 0.0) > 0.0 or "クールタイム" in txt:
            tags.setdefault("CD_CYCLE", []).append(nm)
        if (
            ef.get("aura_water_hp_pct", 0.0) > 0.0
            or ef.get("aura_water_atk_pct", 0.0) > 0.0
            or ef.get("aura_all_atk_pct", 0.0) > 0.0
            or bool(ef.get("aura_van_periodic_heals"))
            or "水神クタアト" in nm
            or "味方全" in txt
            or "味方前衛" in txt
            or "属性の味方" in txt
        ):
            tags.setdefault("TEAM_AURA", []).append(nm)
        if ef.get("revives") or ef.get("start_barrier_nostack") or any(k in txt for k in ("復活", "無敵", "バリア", "解除", "反転")):
            tags.setdefault("UTILITY_PROC", []).append(nm)
    for eng in (loadout.engravings or ()):
        for mid in (eng.get("mutates") or ()):
            ef = catalog.mutate_effect(mid, ctx_probe)
            mtxt = str((catalog.mutates.get(mid) or {}).get("text") or f"mut#{mid}")
            if ef.get("os_team_aspd_10s", 0.0) > 0.0 or ef.get("os_aspd_5s", 0.0) > 0.0:
                tags.setdefault("ASPD_TIMING", []).append(mtxt[:20])
            if ef.get("os_first_cd_pct", 0.0) > 0.0:
                tags.setdefault("CD_CYCLE", []).append(mtxt[:20])
            if ef.get("revives") or ef.get("os_invuln_3s"):
                tags.setdefault("UTILITY_PROC", []).append(mtxt[:20])
    return tags


def audit_tactical_intent_guardrail(opt_results, export_data, catalog, whatif_overrides=None, l2_cal=None):
    """Layer A5 (P0 + Post-P2 + C4): Flag timing/CD/aura removals, unique conflicts, shield/heal-cut risks, and low-ROI reforges."""
    all_diags = []
    cand_diag_map = {}
    if not isinstance(export_data, dict):
        return all_diags, cand_diag_map

    actors_by_name = {}
    enemy_names = set()
    ally_total_dealt = 0.0
    ally_unique_owners = {}  # seriesId -> set of ally unit names wearing it
    for a, _ in _group_non_summon_actors(export_data):
        if a.get("kind") == "C":
            continue
        nm = a.get("name") or ""
        if a.get("team") == 1:
            actors_by_name[nm] = a
            ally_total_dealt += float(a.get("dealt") or 0.0)
            lo_a = extract_actor_loadout(a, catalog)
            for aid in (lo_a.artifacts or ()):
                ef_u = catalog.artifact_effect(aid, None)
                for sid in (ef_u.get("unique_series") or ()):
                    ally_unique_owners.setdefault(sid, set()).add(nm)
        else:
            enemy_names.add(nm)

    # Observed received/self healing per ally unit (for C4 Heal-Cut guard on 腐食の毒薬)
    heal_received_by_name = {}
    key_to_ally_name = {}
    for a, akeys in _group_non_summon_actors(export_data):
        if a.get("team") == 1 and a.get("kind") != "C":
            nm = a.get("name") or ""
            for ak in akeys:
                key_to_ally_name[ak] = nm
            heal_received_by_name[nm] = max(heal_received_by_name.get(nm, 0.0), float(a.get("heal") or 0.0))
    for ev in (export_data.get("events") or ()):
        if ev.get("type") == "heal" and ev.get("friendly") is not False:
            vk = ev.get("vicKey")
            nm = key_to_ally_name.get(vk)
            if nm:
                heal_received_by_name[nm] = heal_received_by_name.get(nm, 0.0) + max(0.0, float(ev.get("amount") or 0.0))

    shield_by_name = {}
    st_blk = export_data.get("shieldTrace")
    if isinstance(st_blk, dict):
        for su_t in (st_blk.get("units") or []):
            nm = str(su_t.get("name") or "")
            if not nm:
                continue
            prev = shield_by_name.get(nm) or {"absorbed": 0.0, "peak": 0.0, "lastLife": 0.0, "breaks": 0}
            prev["absorbed"] = max(prev["absorbed"], float(su_t.get("absorbed") or 0.0))
            prev["peak"] = max(prev["peak"], float(su_t.get("peak") or 0.0))
            prev["lastLife"] = max(prev["lastLife"], float(su_t.get("lastLife") or 0.0))
            prev["breaks"] = max(prev["breaks"], sum(1 for x in (su_t.get("absorbs") or []) if x.get("kind") != "absorbed"))
            shield_by_name[nm] = prev

    l2_calibrated = bool(l2_cal and l2_cal.get("calibrated"))

    def _is_tactical_sensitive(uname, act):
        if not act:
            return False, []
        reasons = []
        dealt = float(act.get("dealt") or 0.0)
        share_pct = (dealt / ally_total_dealt * 100.0) if ally_total_dealt > 0.0 else 0.0
        if share_pct < 12.0:
            reasons.append(f"低伤害占比({share_pct:.1f}%)")
        prof = act.get("profile") or {}
        for sk in (prof.get("skills") or []):
            desc = str(sk.get("desc") or "")
            if any(k in desc for k in ("反転", "解除", "無効", "凍結", "石化", "停止")):
                reasons.append("核心机制/控场/反转技能")
                break
        for ab in (act.get("abilities") or []):
            if any(int(t.get("type") or 0) == 1094 for t in (ab.get("talents") or [])):
                reasons.append("回复反转光环")
                break
        if uname in enemy_names:
            reasons.append("敌我镜像对位")
        return bool(reasons), list(dict.fromkeys(reasons))

    def _check_pair(uname, cur_l, new_l, target_tag=None, team_keeps_water_aura=False):
        act = actors_by_name.get(uname)
        sens, reasons = _is_tactical_sensitive(uname, act)
        old_tags = _extract_item_tactical_tags(cur_l, catalog)
        new_tags = _extract_item_tactical_tags(new_l, catalog)
        out = []
        for tag_key, code, risk_desc in (
            ("ASPD_TIMING", "TACTICAL_TIMING_RISK", "攻速与普攻锁帧节奏（可能破坏 6+12+6 等技能轴衔接或镜像错峰窗口）"),
            ("CD_CYCLE", "TACTICAL_TIMING_RISK", "奥义初动/循环轴（可能打断团队技能链衔接）"),
            ("TEAM_AURA", "TEAM_AURA_REMOVAL_RISK", "全队光环收益（若未由其他队友接棒将损失全队属性）"),
        ):
            if tag_key != "TEAM_AURA" and not sens:
                continue
            if tag_key == "TEAM_AURA" and team_keeps_water_aura:
                continue
            old_items = old_tags.get(tag_key) or []
            if old_items and not new_tags.get(tag_key):
                item_s = "/".join(dict.fromkeys(old_items))
                out.append(DiagnosticItem(
                    code=code,
                    severity="WARN",
                    layer="A_TACTICAL",
                    scope="recommendation",
                    target=target_tag or f"{uname} / {item_s}",
                    title=f"建议拆除战术/功能装【{item_s}】需人工确认",
                    evidence={"unit": uname, "removedTag": tag_key, "removedItems": old_items, "sensitivity": reasons},
                    suspectedCause=f"移除【{item_s}】会影响{risk_desc}，离线模型未穷尽所有微观帧级错峰博弈",
                    userAction=f"拆除【{item_s}】前请确认不影响【{uname}】的既有配轴、全队光环接棒或镜像错峰策略",
                    affectedUnits=[uname],
                ))
        return out

    def _check_c4_cross_dimension_risks(uname, opt, cand):
        """C4: Check unique conflict, HP->shield break cascade, and heal-cut sustain drop."""
        extra = []
        act = actors_by_name.get(uname)
        b_ev = opt.get("baselineEval") or {}
        c_ev = cand.get("eval") or {}
        b_st = b_ev.get("stats") or {}
        c_st = c_ev.get("stats") or {}
        cand_l = cand.get("loadout")

        # 1) Unique artifact conflict with another teammate (e.g. under --no-exclude-teammate-unique)
        if cand_l is not None:
            for aid in (cand_l.artifacts or ()):
                ef_u = catalog.artifact_effect(aid, None)
                for sid in (ef_u.get("unique_series") or ()):
                    others = sorted(o for o in ally_unique_owners.get(sid, set()) if o != uname)
                    if others:
                        nm_art = str((catalog.artifacts_by_id.get(aid) or {}).get("name") or f"art#{aid}")
                        extra.append(DiagnosticItem(
                            code="UNIQUE_ARTIFACT_CONFLICT",
                            severity="WARN",
                            layer="A_TACTICAL",
                            scope="recommendation",
                            target=f"{uname} / {nm_art}",
                            title=f"队内唯一神器【{nm_art}】与队友冲突（需换人）",
                            evidence={"unit": uname, "artifact": nm_art, "seriesId": sid, "teammateOwners": others},
                            suspectedCause=f"【{nm_art}】限队内装备 1 件，当前已由队友 {', '.join(others)} 佩戴，不能免费白嫖",
                            userAction=f"若要给【{uname}】换装【{nm_art}】，必须同时为 {', '.join(others)} 规划替代神器并用团队 What-If 评估净收益",
                            affectedUnits=[uname] + others,
                        ))

        if not b_st or not c_st:
            return extra
        pos = int(((act.get("profile") or {}).get("position") if act else 0) or (opt.get("unitCtx") or {}).get("position") or 0)
        if pos == 0:
            pos = 1 if (opt.get("shieldObs") or shield_by_name.get(uname)) else 2
        if pos != 1:
            return extra

        # 2) HP -> Shield -> HP80 Cascade
        b_hp = float(b_st.get("maxLife") or 0.0)
        c_hp = float(c_st.get("maxLife") or 0.0)
        sh = opt.get("shieldObs") or shield_by_name.get(uname) or {}
        sh_abs = float(sh.get("absorbed") or 0.0)
        sh_last = float(sh.get("lastLife") or 0.0)
        sh_breaks = int(sh.get("breaks") or 0)
        eff_new = c_st.get("eff") or {}
        has_hp80 = bool(eff_new.get("dealt_hp80_van"))
        if b_hp > 0.0 and (c_hp - b_hp) / b_hp <= -0.10:
            hp_drop_pct = (c_hp - b_hp) / b_hp * 100.0
            sh_ratio = sh_abs / b_hp
            proj_last = sh_last - (b_hp - c_hp) * 0.5
            if (sh_ratio >= 0.25 or sh_breaks >= 1 or has_hp80) and (proj_last <= 0.0 or sh_breaks >= 1):
                extra.append(DiagnosticItem(
                    code="HP_SHIELD_BREAK_RISK",
                    severity="WARN",
                    layer="A_TACTICAL",
                    scope="recommendation",
                    target=f"{uname} / 最大耐久({hp_drop_pct:+.1f}%)",
                    title=f"大幅降低最大耐久({hp_drop_pct:+.1f}%)存在护盾/续航缩水破盾风险",
                    evidence={
                        "unit": uname,
                        "curMaxHp": round(b_hp, 1),
                        "newMaxHp": round(c_hp, 1),
                        "hpDeltaPct": round(hp_drop_pct, 1),
                        "shieldAbsorbRatio": round(sh_ratio, 2),
                        "projShieldMargin": round(proj_last, 1),
                        "hasHp80Dmg": has_hp80,
                    },
                    suspectedCause="拆除血量装会同步缩水按最大耐久结算的护盾基数与周期回血，容易提前破盾并打断 HP≥80% 增伤",
                    userAction=f"更换前请确认【{uname}】降低最大耐久后不会提前破盾或跌破 80% 血线",
                    affectedUnits=[uname],
                ))

        # 3) Heal-Cut Sustain Guard (e.g. equipping 腐食の毒薬 -75% healRate on a heal-reliant vanguard)
        b_hr = float(b_st.get("healRate") if b_st.get("healRate") is not None else 100.0)
        c_hr = float(c_st.get("healRate") if c_st.get("healRate") is not None else 100.0)
        if c_hr - b_hr <= -50.0 and b_hp > 0.0:
            obs_heal = float(opt.get("healObs") if opt.get("healObs") is not None else heal_received_by_name.get(uname, 0.0))
            heal_ratio = obs_heal / b_hp
            if heal_ratio >= 0.50:
                extra.append(DiagnosticItem(
                    code="HEAL_CUT_SUSTAIN_RISK",
                    severity="WARN",
                    layer="A_TACTICAL",
                    scope="recommendation",
                    target=f"{uname} / 回復率({b_hr:.0f}%->{c_hr:.0f}%)",
                    title=f"大幅削减回复率({b_hr:.0f}%→{c_hr:.0f}%)存在前卫断续航风险",
                    evidence={
                        "unit": uname,
                        "curHealRate": round(b_hr, 1),
                        "newHealRate": round(c_hr, 1),
                        "obsHealToMaxHp": round(heal_ratio, 2),
                    },
                    suspectedCause=f"该前卫实机受疗/自疗达最大耐久的 {heal_ratio:.2f} 倍；装备减疗神器（如腐食の毒薬 -75%）将大幅削弱续航与 HP≥80% 维持能力",
                    userAction=f"给【{uname}】换装减疗神器前，请确认队友护盾/治疗足以兜住生存与血线",
                    affectedUnits=[uname],
                ))
        return extra

    def _check_evasion_shield_risk(uname, opt, cand):
        act = actors_by_name.get(uname)
        b_ev = opt.get("baselineEval") or {}
        c_ev = cand.get("eval") or {}
        b_st = b_ev.get("stats") or {}
        c_st = c_ev.get("stats") or {}
        if not b_st or not c_st:
            return None
        pos = int(((act.get("profile") or {}).get("position") if act else 0) or 1)
        if pos != 1:
            return None
        cur_eva = float(b_st.get("evasion") or 0.0)
        new_eva = float(c_st.get("evasion") or 0.0)
        if new_eva - cur_eva > -15.0:
            return None
        hit_mult = (1.0 - new_eva / 100.0) / max(0.05, 1.0 - cur_eva / 100.0)
        sh = opt.get("shieldObs") or shield_by_name.get(uname) or {}
        sh_abs = float(sh.get("absorbed") or 0.0)
        sh_last = float(sh.get("lastLife") or 0.0)
        sh_breaks = int(sh.get("breaks") or 0)
        eff_new = c_st.get("eff") or {}
        has_hp80 = bool(eff_new.get("dealt_hp80_van"))
        proj_load = sh_abs * hit_mult
        shield_threat = (sh_abs >= 200_000.0 or sh_breaks >= 1) and (hit_mult >= 1.35)
        if not (shield_threat or (has_hp80 and hit_mult >= 1.40)):
            return None
        reasons = []
        if sh_abs >= 200_000.0 or sh_breaks >= 1:
            reasons.append(f"实机护盾吸收{sh_abs/1e4:.1f}万/余盾{sh_last/1e4:.1f}万/破盾{sh_breaks}次，受击×{hit_mult:.2f}倍后预计冲击{proj_load/1e4:.1f}万极易提前破盾吃控")
        if has_hp80:
            reasons.append("携带HP≥80%增伤词条，破盾掉血跌破80%后增伤将直接熄火")
        return DiagnosticItem(
            code="EVASION_SHIELD_CC_RISK",
            severity="WARN",
            layer="A_TACTICAL",
            scope="recommendation",
            target=f"{uname} / 回避({cur_eva:.0f}%->{new_eva:.0f}%)",
            title=f"大幅降低回避({cur_eva:.0f}%→{new_eva:.0f}%)存在提前破盾吃控与增伤断档风险",
            evidence={
                "unit": uname,
                "curEvasionPct": round(cur_eva, 1),
                "newEvasionPct": round(new_eva, 1),
                "hitFreqMult": round(hit_mult, 2),
                "shieldAbsorbed": round(sh_abs, 1),
                "shieldLastLife": round(sh_last, 1),
                "shieldBreaks": sh_breaks,
                "projShieldLoad": round(proj_load, 1),
                "hasHp80Dmg": has_hp80,
            },
            suspectedCause="护盾同样受回避保护；" + "；".join(reasons) + "，L1 纸面增伤实机可能不升反降",
            userAction=f"切勿仅凭 L1 打桩增伤拆除【{uname}】的回避装（如【霊避】），更换前请结合实机护盾承压与敌方控场验证",
            affectedUnits=[uname],
        )

    def _annotate_roi(uname, opt, cand):
        cost = cand.get("swapCost") or _classify_loadout_change_cost(opt.get("currentLoadout"), cand.get("loadout"))
        cand["swapCost"] = cost
        tier = cost.get("tier") or "ZERO_CHANGE"
        if tier == "ZERO_CHANGE":
            cand["roiStatus"] = "CURRENT"
            cand["roiNote"] = ""
            return None
        obj = str(opt.get("objective") or "dps")
        d_dmg = float(cand.get("dmgDeltaPct") or 0.0)
        d_ehp = float(cand.get("ehpDeltaPct") or 0.0)
        sv = opt.get("survivalObs") or {}
        obs_deaths = int(sv.get("deaths") or 0)
        has_l2 = ("l2WinDeltaPct" in cand)
        l2_d = float(cand.get("l2WinDeltaPct") or 0.0)
        l2_sig = bool(cand.get("l2WinSignificant"))
        roi_status = "OK"
        roi_note = ""
        if tier == "ARTIFACT_ONLY":
            if obj == "dps" and d_dmg < 2.0 and d_ehp < 5.0:
                roi_status = "NEGLIGIBLE"
                roi_note = f"仅增伤 {d_dmg:+.1f}%（<2% 误差级），无需专门更换神器"
            elif obj == "ehp" and obs_deaths == 0 and d_ehp < 10.0 and d_dmg < 2.0:
                roi_status = "NEGLIGIBLE"
                roi_note = "本场0阵亡且增益微弱，无需更换"
        elif tier == "ENGRAVING_REFORGE":
            if l2_calibrated and has_l2 and (not l2_sig or l2_d < 2.0):
                roi_status = "LOW_ROI"
                roi_note = f"{cost['label']}，但 L2 胜率增量仅 {l2_d:+.1f}%（非显著），不建议花资源洗刻印/词条"
            elif obj == "dps" and d_dmg < 5.0:
                roi_status = "LOW_ROI"
                roi_note = f"{cost['label']}，但 L1 增伤仅 {d_dmg:+.1f}%（<5%），性价比偏低，不建议花资源洗词条"
            elif obj == "ehp" and obs_deaths == 0:
                roi_status = "LOW_ROI"
                roi_note = f"{cost['label']}，但该角色本场 0 阵亡（非当前战局倒坦瓶颈），不建议花高成本洗词条"
            elif obj == "balanced" and d_dmg < 5.0 and (obs_deaths == 0 or d_ehp < 10.0):
                roi_status = "LOW_ROI"
                roi_note = f"{cost['label']}，综合增益偏低，不建议花资源洗词条"
        cand["roiStatus"] = roi_status
        cand["roiNote"] = roi_note
        if roi_status in ("LOW_ROI", "NEGLIGIBLE"):
            return DiagnosticItem(
                code="LOW_ROI_REFORGE_RISK",
                severity="INFO",
                layer="A_TACTICAL",
                scope="recommendation",
                target=f"{uname} / {cost['label']}",
                title=f"候选方案改造成本偏高或收益微弱（{roi_status}）",
                evidence={
                    "unit": uname,
                    "costTier": tier,
                    "costLabel": cost["label"],
                    "dmgDeltaPct": round(d_dmg, 2),
                    "ehpDeltaPct": round(d_ehp, 2),
                    "obsDeaths": obs_deaths,
                    "l2WinDeltaPct": round(l2_d, 2) if has_l2 else None,
                    "l2Calibrated": l2_calibrated,
                },
                suspectedCause=roi_note,
                userAction="保持当前配装即可，无需投入资源洗刻印或切低收益配件",
                affectedUnits=[uname],
            )
        return None

    for opt in (opt_results or []):
        uname = str(opt.get("unit") or "")
        cur_l = opt.get("currentLoadout")
        for idx, cand in enumerate(opt.get("topCandidates") or []):
            diags = _check_pair(uname, cur_l, cand.get("loadout"))
            eva_diag = _check_evasion_shield_risk(uname, opt, cand)
            if eva_diag is not None:
                diags.append(eva_diag)
            diags.extend(_check_c4_cross_dimension_risks(uname, opt, cand))
            roi_diag = _annotate_roi(uname, opt, cand)
            if roi_diag is not None and idx == 0:
                all_diags.append(roi_diag)
            if diags:
                cand_diag_map[(uname, idx)] = diags
                all_diags.extend(diags)

    for rec_lbl, ov_items, team_keeps_wa in (whatif_overrides or []):
        for uname, cur_l, new_l in ov_items:
            diags = _check_pair(uname, cur_l, new_l, target_tag=f"{uname} ({rec_lbl})", team_keeps_water_aura=team_keeps_wa)
            if diags:
                all_diags.extend(diags)

    return all_diags, cand_diag_map


def run_full_model(battle_path, data, catalog, unit_filter="", objective="auto",
                   lock_artifacts=False, exclude_teammate_unique=True,
                   inventory=None, whatif=None, runs=400, seed=42, top_k=5,
                   os_delay_scan=True, force_pve_l2=False):
    t0 = time.time()
    env = detect_battle_environment(data)
    is_pve = (env.get("mode") == "pve")
    eff_runs = runs if (runs > 0 and (not is_pve or force_pve_l2)) else 0
    l2_skipped_reason = "pve_mode" if (runs > 0 and is_pve and not force_pve_l2) else None

    if unit_filter:
        targets = [a for a, _ in _group_non_summon_actors(data) if a.get("team") == 1 and a.get("kind") != "C" and unit_filter in (a.get("name") or "")]
    else:
        targets = select_default_target_units(data)

    base_mc = run_monte_carlo_l2(data, catalog, env, runs=eff_runs, seed=seed) if eff_runs > 0 else None

    opt_results = []
    l2_verifications = []
    mc_verify_runs = min(eff_runs, 300) if eff_runs > 0 else 0
    base_verify_mc = None
    if mc_verify_runs > 0 and base_mc is not None:
        base_verify_mc = base_mc if mc_verify_runs == eff_runs else run_monte_carlo_l2(data, catalog, env, runs=mc_verify_runs, seed=seed)

    for a in targets:
        opt = optimize_unit_l1(
            data, a, catalog, objective=objective,
            lock_artifacts=lock_artifacts,
            exclude_teammate_unique=exclude_teammate_unique,
            inventory=inventory, top_k=top_k,
        )
        # Verify Top 2 distinct candidates in L2 with paired CRN seeds + paired 95% CI
        if mc_verify_runs > 0 and base_verify_mc is not None:
            checked = 0
            cur_lbl = opt["currentLoadout"].format_label(catalog, compact=True)
            base_v_wins = base_verify_mc.get("_trialWins") or []
            base_verify_wr = base_verify_mc["winRate"]
            for cand in opt["topCandidates"]:
                c_lbl = cand["loadout"].format_label(catalog, compact=True)
                if c_lbl == cur_lbl:
                    cand["l2WinRate"] = base_mc["winRate"]
                    cand["l2WinDeltaPct"] = 0.0
                    cand["l2WinDeltaCi95HalfPct"] = 0.0
                    cand["l2WinSignificant"] = False
                    continue
                if checked >= 2:
                    break
                checked += 1
                mc_c = run_monte_carlo_l2(data, catalog, env, runs=mc_verify_runs, seed=seed,
                                          loadout_overrides={(1, opt["unit"]): cand["loadout"]})
                pd = _paired_winrate_delta(base_v_wins, mc_c.get("_trialWins") or [])
                cand["l2WinRate"] = mc_c["winRate"]
                cand["l2WinDeltaPct"] = pd["deltaPct"]
                cand["l2WinDeltaCi95HalfPct"] = pd["ci95HalfPct"]
                cand["l2WinSignificant"] = pd["significant"]
                l2_verifications.append({
                    "unit": opt["unit"],
                    "loadoutCompact": c_lbl,
                    "baseWinRate": base_verify_wr,
                    "candWinRate": mc_c["winRate"],
                    "deltaWinPct": pd["deltaPct"],
                    "deltaCi95HalfPct": pd["ci95HalfPct"],
                    "deltaCi95RangePct": pd["ci95RangePct"],
                    "significant": pd["significant"],
                    "runs": pd["runs"],
                    "avgDurationSec": mc_c["avgDurationSec"],
                })
        opt_results.append(opt)

    os_timing_raw = _extract_os_timing_summary(data, catalog)
    os_delay_scan_res = (
        _scan_manual_os_delays(data, catalog, env, os_timing_raw, base_verify_mc or base_mc, eff_runs, seed)
        if (os_delay_scan and eff_runs > 0 and os_timing_raw) else None
    )
    os_timing = [{k: v for k, v in r.items() if not k.startswith("_")} for r in os_timing_raw]

    whatif_results = []
    whatif_tactical_pairs = []
    if isinstance(whatif, dict):
        recipes = whatif.get("recipes") if isinstance(whatif.get("recipes"), list) else [whatif]
        for rec in recipes:
            lbl = rec.get("label") or "What-if 方案"
            ov_map = {}
            os_delay_map = {}
            unit_l1_diffs = []
            warnings = []
            team1_cand_loadouts = {}
            for ta, _ in _group_non_summon_actors(data):
                if ta.get("team") == 1 and ta.get("kind") != "C":
                    tname = ta.get("name") or f"#{ta.get('key')}"
                    team1_cand_loadouts[tname] = extract_actor_loadout(ta, catalog)
            parsed_ovs = []
            for ov in rec.get("overrides") or []:
                uname = ov.get("unit") or ""
                act = next((a for a, _ in _group_non_summon_actors(data) if a.get("team") == 1 and uname in (a.get("name") or "")), None)
                if not act:
                    continue
                new_l = parse_recipe_loadout(ov, act, catalog)
                ov_map[(1, act["name"])] = new_l
                team1_cand_loadouts[act["name"]] = new_l
                parsed_ovs.append((ov, act, new_l))

            team1_actors = [a for a, _ in _group_non_summon_actors(data) if a.get("team", 1) == 1 and a.get("kind") != "C"]
            team_keeps_wa = _other_team_water_aura(team1_cand_loadouts, "__NONE__", catalog, team_actors=team1_actors).get("water_hp_pct", 0.0) > 0.0
            rec_tac_items = []
            for ov, act, new_l in parsed_ovs:
                uc = prepare_unit_l1_cache(data, act, catalog)
                rec_tac_items.append((act["name"], uc["loadout0"], new_l))
                b_ev = evaluate_loadout_l1(uc, catalog, uc["loadout0"])
                other_aura1 = _other_team_water_aura(team1_cand_loadouts, act["name"], catalog, team_actors=team1_actors)
                n_ev = evaluate_loadout_l1(uc, catalog, new_l, other_team_aura=other_aura1)

                os_delay_note = ""
                raw_delay = ov.get("osDelaySec")
                raw_first = ov.get("osFirstCastSec")
                has_os_req = (raw_delay is not None and float(raw_delay) > 0.0) or (raw_first is not None)
                if has_os_req:
                    prof_a = act.get("profile") or {}
                    os_sk = next((sk for sk in (prof_a.get("skills") or []) if sk.get("kind") == "奥义"), None)
                    os_nm = (os_sk.get("name") or "") if os_sk else ""
                    os_desc = (os_sk.get("desc") or "") if os_sk else ""
                    is_auto = (
                        catalog.is_auto_over_skill(os_sk.get("id"), os_nm, os_desc)
                        if os_sk else False
                    )
                    if os_sk is None:
                        warnings.append(f"[WARN] {act['name']} 未找到奥义技能信息，已忽略奥义延后设定")
                    elif is_auto:
                        warnings.append(
                            f"[WARN] {act['name']} 的奥义《{os_nm}》为自动释放(autoActivate=1)，不可手动延后，已忽略该延后设定"
                        )
                    else:
                        d_val = max(0.0, float(raw_delay or 0.0))
                        f_val = float(raw_first) if raw_first is not None else None
                        os_delay_map[(1, act["name"])] = {"delaySec": d_val, "firstCastSec": f_val}
                        n_parts = []
                        if f_val is not None:
                            n_parts.append(f"奥义首放≥{f_val:g}s")
                        if d_val > 0.0:
                            n_parts.append(f"奥义延后+{d_val:g}s")
                        os_delay_note = " / ".join(n_parts)

                diff_entry = {
                    "unit": act["name"],
                    "oldLabel": uc["loadout0"].format_label(catalog, compact=True),
                    "newLabel": new_l.format_label(catalog, compact=True),
                    "oldDmg": b_ev["expectedDamage"],
                    "newDmg": n_ev["expectedDamage"],
                    "oldEhp": b_ev["ehpIndex"],
                    "newEhp": n_ev["ehpIndex"],
                }
                if os_delay_note:
                    diff_entry["osDelayNote"] = os_delay_note
                unit_l1_diffs.append(diff_entry)
            if rec_tac_items:
                whatif_tactical_pairs.append((lbl, rec_tac_items, team_keeps_wa))
            w_mc = (
                run_monte_carlo_l2(
                    data, catalog, env, runs=eff_runs, seed=seed,
                    loadout_overrides=ov_map, os_delay_overrides=os_delay_map,
                )
                if eff_runs > 0 and (ov_map or os_delay_map) else None
            )
            w_delta = _paired_winrate_delta(base_mc.get("_trialWins") or [], w_mc.get("_trialWins") or []) if (w_mc and base_mc) else None
            whatif_results.append({
                "label": lbl,
                "unitDiffs": unit_l1_diffs,
                "warnings": warnings,
                "osDelays": {k[1]: v for k, v in os_delay_map.items()},
                "mc": w_mc,
                "pairedDelta": w_delta,
            })

    inv_summary = None
    if isinstance(inventory, dict) and inventory.get("ownedArtifactIds"):
        raw_owned_all = inventory.get("ownedArtifactIds") or []
        owned_int_set = set()
        for x in raw_owned_all:
            try:
                owned_int_set.add(int(x))
            except (TypeError, ValueError):
                pass
        top_art_ids_all = {r["id"] for r in (catalog.top_artifacts or [])}
        inv_summary = {
            "requested": len(set(raw_owned_all)),
            "matchedInCatalog": sum(1 for aid in owned_int_set if aid in catalog.artifacts_by_id),
            "matchedInCandidates": sum(1 for aid in owned_int_set if aid in top_art_ids_all),
        }

    obs_res_code, has_obs_res, obs_res_lbl = _infer_observed_result(data)
    bt_res = run_backtest(data, catalog, env, runs=eff_runs, seed=seed, base_mc=base_mc) if (eff_runs > 0 and base_mc) else None
    l2_cal = _evaluate_l2_calibration(env, base_mc, bt_res, export_data=data)

    # Layer A (A1/A2/A3/A4/A5) + Layer C unified diagnostics & recommendation confidence gating
    diag_items = []
    if isinstance(l2_cal, dict):
        diag_items.extend(l2_cal.get("_diagItems") or [])
    diag_items.extend(audit_base_to_live_sanity(data))
    diag_items.extend(audit_kit_coverage(data, l2_cal, catalog=catalog))
    diag_items.extend(audit_calc_residuals(data, l2_cal=l2_cal))
    tac_diags, cand_diag_map = audit_tactical_intent_guardrail(
        opt_results, data, catalog, whatif_overrides=whatif_tactical_pairs, l2_cal=l2_cal,
    )
    diag_items.extend(tac_diags)
    diag_summary = _summarize_diagnostics(diag_items)
    _gate_recommendations(opt_results, diag_summary, cand_diag_map=cand_diag_map)

    elapsed = time.time() - t0
    return {
        "schemaVersion": "1.2",
        "battleFile": os.path.basename(battle_path),
        "battlePath": battle_path,
        "quest": data.get("quest"),
        "observedResult": obs_res_code,
        "observedResultLabel": obs_res_lbl,
        "hasObservedResult": has_obs_res,
        "durationObserved": data.get("duration"),
        "elapsedSec": round(elapsed, 2),
        "environment": env,
        "inventory": inv_summary,
        "l2SkippedReason": l2_skipped_reason,
        "l2Calibration": l2_cal,
        "diagnostics": diag_summary,
        "baselineSim": base_mc,
        "backtest": bt_res,
        "osTiming": os_timing,
        "osDelayScan": os_delay_scan_res,
        "optimizations": opt_results,
        "l2Verifications": l2_verifications,
        "whatifResults": whatif_results,
    }


def run_backtest(data, catalog, env, runs=1000, seed=42, base_mc=None):
    """Compare L2 Monte Carlo baseline simulation against actual observed battle telemetry."""
    mc = base_mc if base_mc is not None else run_monte_carlo_l2(data, catalog, env, runs=runs, seed=seed)
    obs_res_code, has_obs_res, obs_res_lbl = _infer_observed_result(data)
    actors = data.get("actors") or []
    ally_non_c = {
        a.get("key"): a for a in actors
        if a.get("team") == 1 and a.get("kind") != "C" and not a.get("summon")
    }
    obs_by_name = collections.defaultdict(float)
    for ev in (data.get("events") or []):
        if ev.get("type") != "dmg" or ev.get("friendly"):
            continue
        ak = ev.get("atkKey")
        if ak in ally_non_c:
            obs_by_name[ally_non_c[ak].get("name") or "?"] += float(ev.get("amount") or 0.0)
    # Fallback to actor.dealt if events lacked atkKey (e.g. minimal fixtures)
    if not obs_by_name:
        for a in ally_non_c.values():
            obs_by_name[a.get("name") or "?"] += float(a.get("dealt") or 0.0)

    sim_by_name = {}
    for u in mc.get("unitStats") or []:
        if u.get("team") == 1:
            sim_by_name[u["name"]] = u

    unit_rows = []
    obs_team = 0.0
    sim_team = 0.0
    obs_mod_team = 0.0
    abs_err_mod_sum = 0.0
    in_band_cnt = 0
    modelled_cnt = 0
    unmodelled_cnt = 0
    for name in sorted(set(list(obs_by_name.keys()) + list(sim_by_name.keys()))):
        obs = float(obs_by_name.get(name, 0.0))
        su = sim_by_name.get(name) or {}
        sim = float(su.get("meanDealt", 0.0))
        p10 = float(su.get("p10Dealt", 0.0))
        p90 = float(su.get("p90Dealt", 0.0))
        if obs < 1.0 and sim < 1.0:
            continue
        modelled_dmg = bool(su.get("modelledDamage", p90 > 0.0))
        err = sim - obs
        rel_pct = (err / obs * 100.0) if obs > 0 else (0.0 if sim == 0 else 100.0)
        high_err = bool(modelled_dmg and abs(rel_pct) >= 50.0)
        in_band = (p10 <= obs <= p90) if (modelled_dmg and p90 > 0) else False
        obs_team += obs
        sim_team += sim
        if modelled_dmg:
            modelled_cnt += 1
            obs_mod_team += obs
            abs_err_mod_sum += abs(err)
            if in_band:
                in_band_cnt += 1
        else:
            unmodelled_cnt += 1
        unit_rows.append({
            "unit": name,
            "modelledDamage": modelled_dmg,
            "highError": high_err,
            "observedDealt": round(obs, 1),
            "simMeanDealt": round(sim, 1),
            "simP10": round(p10, 1),
            "simP90": round(p90, 1),
            "absError": round(abs(err), 1),
            "relErrorPct": round(rel_pct, 2),
            "inP10P90": in_band,
        })
    unit_rows.sort(key=lambda r: (not r["modelledDamage"], -r["observedDealt"]))
    team_err = sim_team - obs_team
    team_rel_pct = (team_err / obs_team * 100.0) if obs_team > 0 else 0.0
    mae = (abs_err_mod_sum / modelled_cnt) if modelled_cnt > 0 else 0.0
    wape_pct = (abs_err_mod_sum / obs_mod_team * 100.0) if obs_mod_team > 0 else 0.0
    obs_dur = float(data.get("duration") or 0.0)
    sim_dur = float(mc.get("avgDurationSec") or 0.0)
    dur_err = sim_dur - obs_dur
    dur_rel_pct = (dur_err / obs_dur * 100.0) if obs_dur > 0 else 0.0
    return {
        "runs": mc.get("runs", runs),
        "seed": seed,
        "observedResult": obs_res_code,
        "observedResultLabel": obs_res_lbl,
        "hasObservedResult": has_obs_res,
        "simWinRate": round(float(mc.get("winRate") or 0.0), 4),
        "observedDurationSec": round(obs_dur, 2),
        "simDurationSec": round(sim_dur, 2),
        "durationErrorSec": round(dur_err, 2),
        "durationRelErrorPct": round(dur_rel_pct, 2),
        "observedTeamDealt": round(obs_team, 1),
        "simTeamDealt": round(sim_team, 1),
        "teamRelErrorPct": round(team_rel_pct, 2),
        "unitMae": round(mae, 1),
        "unitWapePct": round(wape_pct, 2),
        "unitsInP10P90": in_band_cnt,
        "unitsCompared": modelled_cnt,
        "unmodelledDamageUnits": unmodelled_cnt,
        "unmodelledDamageUnitNames": [r["unit"] for r in unit_rows if not r["modelledDamage"]],
        "units": unit_rows,
    }


def render_model_markdown(res, catalog, as_section_9=False, verbose_diag=False):
    lines = []
    h_top = "## 9. 战斗建模推演（L1 全词条池寻优 + L2 蒙特卡洛胜率仿真）" if as_section_9 else "# DpsMeter 离线战斗建模报告（L1 配装寻优 + L2 蒙特卡洛仿真）"
    h_sub = "###" if as_section_9 else "##"
    lines.append(h_top)
    lines.append("")
    env = res["environment"]
    rh_by_t = env.get("healReversalHitsByTeam") or {}
    rev_side_s = f"（我方 {rh_by_t.get(1, 0)} / 敌方 {rh_by_t.get(2, 0)}）" if rh_by_t else ""
    rev_s = (
        f"检测到回复反转（倍率 ×{env['healReversalRatio']:.2f}，实测触发 {env['healReversalHits']} 次{rev_side_s}）"
        if env["healReversalActive"] else "未检测到回复反转"
    )
    lines.append(
        f"- **建模基线**：`{res['battleFile']}`（关卡 `{res['quest']}`，模式 `{env['mode'].upper()}`，实机时长 {res['durationObserved']:.1f}s，计算耗时 {res['elapsedSec']:.2f}s）"
    )
    lines.append(f"- **场地环境识别**：{rev_s} | 非暴击残差中位数 `×{env['medianNonCritResidual']:.3f}`")
    rev_net_map = env.get("healReversalNetByTeam") or {}
    if env["healReversalActive"] and rev_net_map:
        rn_s = _format_reversal_net_summary(rev_net_map)
        if rn_s:
            lines.append("- **回复反转净伤害贡献（扣除强奶/窗内实奶）**：" + rn_s)
    inv_sum = res.get("inventory")
    if isinstance(inv_sum, dict) and inv_sum.get("requested", 0) > 0:
        req_n = inv_sum["requested"]
        cat_m = inv_sum.get("matchedInCatalog", 0)
        cand_m = inv_sum.get("matchedInCandidates", 0)
        lines.append(
            f"- **库存神器筛选**：请求 `{req_n}` 个，其中 **{cat_m}** 个在主数据目录内、**{cand_m}** 个命中神器候选池"
        )
        if cat_m == 0:
            lines.append(
                '  - **[WARN]** 库存 id 全部不在主数据目录内，已退回"当前配装 + 刻印/变异搜索"（请核对神器 id，切勿混填 seriesId）'
            )
        elif cand_m == 0:
            lines.append(
                '  - **[WARN]** 库存 id 虽在主数据目录内，但无一进入高星神器候选池，已退回"当前配装 + 刻印/变异搜索"'
            )
        elif cat_m > cand_m:
            lines.append(
                f"  - *注：另有 {cat_m - cand_m} 个 id 属于非满阶版本，未进入满阶神器候选池（若已升满请改填满阶 id）。*"
            )
    if res.get("l2SkippedReason") == "pve_mode":
        lines.append(
            f"- **L2 仿真说明**：PvE 讨伐/副本（关卡 `{res['quest']}`）的胜利条件与多体/分阶段 Boss 血量不适用 PvP 胜率仿真，"
            "已默认跳过 L2 仅输出 L1 配装寻优（如需强制查看 L2 回测偏差，请加 `--force-pve-l2` 或 `--backtest`）。"
        )
    lines.append("")

    diag_sum = res.get("diagnostics")
    if isinstance(diag_sum, dict):
        diag_md = _render_diagnostics_markdown(
            diag_sum,
            max_display=5,
            verbose=verbose_diag,
            heading=f"{h_sub} 疑似错估项 / 待确认项",
        )
        if diag_md:
            lines.append(diag_md.rstrip())
            lines.append("")

    mc = res["baselineSim"]
    bt = res.get("backtest")
    l2_cal = res.get("l2Calibration") if res.get("l2Calibration") is not None else _evaluate_l2_calibration(env, mc, bt)
    has_obs_res = res.get("hasObservedResult", True)
    obs_res_lbl = res.get("observedResultLabel") or res.get("observedResult") or "无实机胜负对照"
    if mc:
        lines.append(f"{h_sub} {'9.1' if as_section_9 else '1.'} 当前阵容 L2 蒙特卡洛压测（{mc['runs']} 局随机检定模拟）")
        lines.append("")
        lines.append(
            "> *口径说明：L2 为离散时间轴随机仿真，绝对值与下一节 L1（实机逐击反事实重放）口径不同；L2 仅用于团队趋势与同场同种子 CRN 换装差值（delta）判断。*"
        )
        ci = mc["winRateCi95"]
        obs_tag = f"（实机：{obs_res_lbl}）" if has_obs_res else "（无实机胜负对照，仅供参考）"
        if l2_cal and l2_cal.get("winRateSuppressed"):
            lines.append(
                f"- **L2 模拟胜率**：**不适用（PvE 模式）**{obs_tag} — PvE 胜利条件与多体 Boss 血量不适用 PvP 胜率模型，请以 §2 L1 期望输出/EHP 为准 | "
                f"仿真平均时长 **{mc['avgDurationSec']:.1f}s**"
            )
        elif l2_cal and not l2_cal.get("calibrated", True):
            lines.append(
                f"- **L2 模拟胜率**：**{l2_cal.get('message', '未校准（胜率不可信）')}**（原始参考值 `{mc['winRate'] * 100:.1f}%`）{obs_tag} | "
                f"平均结算时长 **{mc['avgDurationSec']:.1f}s**"
            )
        else:
            lines.append(
                f"- **L2 模拟胜率**：**{mc['winRate'] * 100:.1f}%**（95% 置信区间 `{ci[0] * 100:.1f}%–{ci[1] * 100:.1f}%`）{obs_tag} | "
                f"败北率 {mc['lossRate'] * 100:.1f}% | 超时率 {mc['timeoutRate'] * 100:.1f}% | 平均结算时长 **{mc['avgDurationSec']:.1f}s**"
            )
        if mc["lossReasons"]:
            lr_map = {
                "vanguard_collapsed_citadel_broken": "前卫全灭/城塞被破",
                "vanguard_instant_death": "前卫遭即死判定秒杀",
                "heal_reversal_collapse": "回复反转窗口扣血致死",
                "timeout": "超时未决",
            }
            lr_parts = [f"{lr_map.get(k, k)}: {v}局({v * 100.0 / mc['runs']:.1f}%)" for k, v in sorted(mc["lossReasons"].items(), key=lambda x: -x[1])]
            lines.append("- **败因分布拆解**：" + "；".join(lr_parts))
        sim_en_rev = float(mc.get("simEnemyNetRevDmg") or 0.0)
        sim_al_rev = float(mc.get("simAllyNetRevDmg") or 0.0)
        if sim_en_rev > 1.0 or sim_al_rev > 1.0:
            rev_mc_parts = []
            if sim_en_rev > 1.0:
                rev_mc_parts.append(f"我方对敌反转净掉血 **{_fmt_num(sim_en_rev)}**")
            if sim_al_rev > 1.0:
                rev_mc_parts.append(f"敌方对我反转净掉血 **{_fmt_num(sim_al_rev)}**")
            lines.append("- **L2 仿真反转净伤害（已扣除窗内强奶/实奶）**：" + " | ".join(rev_mc_parts))
        lines.append("")
        lines.append("| 我方角色 | L2 仿真直伤均值 (P10–P90) | 倒坦率 | 均首死时刻 | 均消耗复活 | 治疗净收益(实奶−反转扣血) |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for u in mc["unitStats"]:
            if u["team"] != 1:
                continue
            if u["meanDealt"] < 1000 and u["collapseRate"] == 0 and abs(u["meanHealNet"]) < 1000:
                continue
            dt_s = f"{u['meanFirstDeathSec']:.1f}s" if u["meanFirstDeathSec"] is not None else "-"
            hn_s = f"{_fmt_signed(u['meanHealNet'])}" + (f" (反噬-{_fmt_num(u['meanRevLoss'])})" if u["meanRevLoss"] > 1000 else "")
            dmg_s = (
                f"{_fmt_num(u['meanDealt'])} ({_fmt_num(u['p10Dealt'])}–{_fmt_num(u['p90Dealt'])})"
                if u.get("modelledDamage", True) else "未建模直伤(治疗/纯坦)"
            )
            lines.append(
                f"| {u['name']} | {dmg_s} | "
                f"{u['collapseRate'] * 100:.1f}% | {dt_s} | {u['meanRevivesUsed']:.2f}次 | {hn_s} |"
            )
        lines.append("")

    if bt:
        lines.append(f"{h_sub} {'9.1b' if as_section_9 else '1.5.'} L2 回测精度对照（实测战报 vs 蒙特卡洛基线）")
        lines.append("")
        unmod_n = bt.get("unmodelledDamageUnits", 0)
        unmod_names = bt.get("unmodelledDamageUnitNames") or [r["unit"] for r in (bt.get("units") or []) if not r.get("modelledDamage", True)]
        unmod_name_s = f"：{', '.join(unmod_names)}" if unmod_names else ""
        unmod_s = f"（另 {unmod_n} 人未建模直伤不计入分角色误差{unmod_name_s}）" if unmod_n > 0 else ""
        lines.append(
            f"- **全队直伤回测**：实测 **{_fmt_num(bt['observedTeamDealt'])}** vs 仿真均值 **{_fmt_num(bt['simTeamDealt'])}** "
            f"（偏差 `{bt['teamRelErrorPct']:+.1f}%`）| 已建模角色 WAPE `{bt['unitWapePct']:.1f}%` | MAE `{_fmt_num(bt['unitMae'])}` | "
            f"落入 P10–P90 `{bt['unitsInP10P90']}/{bt['unitsCompared']}` 人{unmod_s}"
        )
        bt_res_lbl = bt.get("observedResultLabel") or bt.get("observedResult") or "无实机胜负对照"
        bt_wr_s = (
            "PvE 模式不计 L2 胜率"
            if (l2_cal and l2_cal.get("winRateSuppressed"))
            else (
                f"L2 模拟胜率 `未校准`（参考值 {bt['simWinRate'] * 100:.1f}%）"
                if (l2_cal and not l2_cal.get("calibrated", True))
                else f"L2 模拟胜率 `{bt['simWinRate'] * 100:.1f}%`"
            )
        )
        lines.append(
            f"- **时长与胜负对照**：实测 `{bt['observedDurationSec']:.1f}s`（{bt_res_lbl}）vs "
            f"仿真均值 `{bt['simDurationSec']:.1f}s` (`{bt['durationErrorSec']:+.1f}s` / `{bt['durationRelErrorPct']:+.1f}%`)，"
            f"{bt_wr_s}"
        )
        lines.append("")
        lines.append("| 我方角色 | 实测直伤 | L2 仿真均值 (P10–P90) | 相对偏差 | 校验状态 |")
        lines.append("|---|---:|---:|---:|:---:|")
        for u in bt["units"]:
            if not u.get("modelledDamage", True):
                lines.append(
                    f"| {u['unit']} | {_fmt_num(u['observedDealt'])} | 未建模直伤(治疗/纯坦) | — | 未建模 |"
                )
            else:
                hi = u.get("highError", False)
                err_s = f"{u['relErrorPct']:+.1f}%" + (" ⚠" if hi else "")
                if u["inP10P90"]:
                    mark = "✓(宽区间/高偏差⚠)" if hi else "✓"
                else:
                    mark = "✗(高偏差⚠)" if hi else "✗"
                lines.append(
                    f"| {u['unit']} | {_fmt_num(u['observedDealt'])} | {_fmt_num(u['simMeanDealt'])} "
                    f"({_fmt_num(u['simP10'])}–{_fmt_num(u['simP90'])}) | {err_s} | {mark} |"
                )
        lines.append("")

    os_timing = res.get("osTiming") or []
    os_scan = res.get("osDelayScan")
    if os_timing:
        lines.append(f"{h_sub} {'9.1c' if as_section_9 else '1.6.'} 奥义释放轴观测与手动延后敏感性")
        lines.append("")
        lines.append(
            "> *机制说明：`[自动]` 奥义（`autoActivate=1`）到点自动释放，不可手动延后；`[可延后]` 奥义（`autoActivate=0`）可在实机中手动延后释放，用于对齐爆发/血量 Buff 或错开敌方回复反转窗口。*"
        )
        scan_by_unit = {c["unit"]: c for c in ((os_scan or {}).get("candidates") or [])}
        recs = [c for c in scan_by_unit.values() if c.get("recommended")]
        if recs:
            rec_parts = [
                f"**{c['unit']}** 延后 `+{c['bestDelaySec']:g}s`（L2 胜率 `{c['deltaPct']:+.1f}% ±{c['ci95HalfPct']:.1f}%`, 显著）"
                for c in recs
            ]
            lines.append(f"- **手动延后显著推荐**（CRN 配对 {os_scan['runs']} 局）：" + "；".join(rec_parts))
        elif os_scan and os_scan.get("candidates"):
            lines.append(
                f"- **自动扫轴结论**（CRN 配对 {os_scan['runs']} 局）：未检出在 95% CI 内显著优于准点释放的延后档位（可在 `--whatif` 中用 `osDelaySec` 配合更高 `--runs` 精测）。"
            )
        lines.append("")
        lines.append("| 我方角色 | 奥义名称 | 释放类型 | 主表初动 / 估算就绪 | 实机首放 | 自动扫轴最佳延后 (L2 胜率Δ) |")
        lines.append("|---|---|---:|---:|---:|---|")
        for r in os_timing:
            t_lbl = "[自动]" if r["autoActivate"] else "[可延后]"
            fc_s = f"{r['firstCool']:g}s / {r['readyEstSec']:g}s"
            if r["observedFirstT"] is not None:
                d_obs = r.get("observedDelayEstSec")
                d_tag = f" (+{d_obs:g}s 疑似延后)" if r.get("appearsManuallyDelayed") else ""
                obs_s = f"{r['observedFirstT']:.1f}s{d_tag}"
            else:
                obs_s = "未施放"
            sc = scan_by_unit.get(r["unit"])
            if r["autoActivate"]:
                sc_s = "自动释放（不可延后）"
            elif sc:
                tag = "推荐·显著" if sc["recommended"] else ("显著负向" if sc["significant"] else "噪声内")
                sc_s = f"+{sc['bestDelaySec']:g}s → `{sc['deltaPct']:+.1f}% ±{sc['ci95HalfPct']:.1f}%` ({tag})"
            else:
                sc_s = "—"
            lines.append(f"| {r['unit']} | {r['skill']} | {t_lbl} | {fc_s} | {obs_s} | {sc_s} |")
        lines.append("")

    if res["optimizations"]:
        lines.append(f"{h_sub} {'9.2' if as_section_9 else '2.'} 分角色 L1 全词条池反事实寻优推荐")
        lines.append("")
        pve_basis_note = "；PvE Boss 模式按**标称含溢出**口径计分（与实机讨伐结算一致）" if env.get("mode") == "pve" else ""
        lines.append(
            f"> *口径说明：L1 基于本场实机逐击记录做确定性反事实重放，当前配装期望输出严格等于本场实测直伤（与 §1 随机仿真口径独立{pve_basis_note}）。*"
        )
        obj_label = {"dps": "最大化期望输出(DPS)", "ehp": "最大化有效生存(EHP/防倒坦)", "balanced": "攻防均衡(前卫副C)"}
        for opt in res["optimizations"]:
            b_ev = opt["baselineEval"]
            b_st = b_ev["stats"]
            cur_s = opt["currentLoadout"].format_label(catalog, compact=True)
            lines.append(
                f"- **{opt['unit']}**（目标：`{obj_label.get(opt['objective'], opt['objective'])}`，搜索组合 `{opt['evaluatedCount']}` 套）"
            )
            lines.append(
                f"  - 当前配装：`{cur_s}` → 期望输出 **{_fmt_num(b_ev['expectedDamage'])}** | 有效生命指数 **{_fmt_num(b_ev['ehpIndex'])}** "
                f"(HP:{_fmt_num(b_st['maxLife'])} ATK:{_fmt_num(b_st['power'])} 会:{b_st['critRate']:.0f}%/{b_st['critDmg']:.0f}% 贯:{b_st['penetration']:.0f}% 避:{b_st['evasion']:.0f}% 速:{b_st['atkSpeed']:.0f})"
            )
            for idx, cand in enumerate(opt["topCandidates"][:3 if as_section_9 else len(opt["topCandidates"])], 1):
                c_ev = cand["eval"]
                c_st = c_ev["stats"]
                c_lbl = cand["loadout"].format_label(catalog, compact=True)
                same_mark = " *(即当前配装)*" if c_lbl == cur_s else ""
                l2_s = ""
                if "l2WinRate" in cand:
                    if l2_cal and not l2_cal.get("calibrated", True):
                        l2_s = " | *L2胜率增量: 未校准(勿据此洗词条)*"
                    else:
                        ci_h = cand.get("l2WinDeltaCi95HalfPct")
                        if ci_h is not None:
                            if ci_h == 0.0 and abs(cand["l2WinDeltaPct"]) < 1e-9:
                                sig_tag = "与基线无差异"
                            elif cand.get("l2WinSignificant"):
                                sig_tag = "显著"
                            else:
                                sig_tag = "噪声内"
                            l2_s = f" | **L2胜率 {cand['l2WinRate'] * 100:.1f}% ({cand['l2WinDeltaPct']:+.1f}% ±{ci_h:.1f}%, {sig_tag})**"
                        else:
                            l2_s = f" | **L2胜率 {cand['l2WinRate'] * 100:.1f}% ({cand['l2WinDeltaPct']:+.1f}%)**"
                conf = cand.get("confidence") or "HIGH"
                conf_badge = _CONFIDENCE_BADGE.get(conf, "")
                diag_codes = cand.get("diagnosticCodes") or []
                code_note = f" `({','.join(diag_codes[:2])})`" if (diag_codes and conf in ("CONFIRM_REQUIRED", "BLOCKED")) else ""
                sc_info = cand.get("swapCost") or {}
                cost_tag = f" `[{sc_info['label']}]`" if sc_info.get("label") and sc_info.get("tier") != "ZERO_CHANGE" else ""
                roi_st = cand.get("roiStatus") or ""
                roi_tag = " `[不建议折腾]`" if roi_st in ("LOW_ROI", "NEGLIGIBLE") else ""
                rank_lbl = f"参考候选 #{idx}" if conf == "BLOCKED" else f"**Top {idx}**"
                lines.append(
                    f"  - {rank_lbl}{conf_badge}{cost_tag}{roi_tag}{code_note}{same_mark}：`{c_lbl}` → 输出 **{_fmt_num(c_ev['expectedDamage'])}** ({cand['dmgDeltaPct']:+.1f}%) | "
                    f"有效生命 **{_fmt_num(c_ev['ehpIndex'])}** ({cand['ehpDeltaPct']:+.1f}%) | "
                    f"面板 HP:{_fmt_num(c_st['maxLife'])}/ATK:{_fmt_num(c_st['power'])}/会:{c_st['critRate']:.0f}%/贯:{c_st['penetration']:.0f}%/避:{c_st['evasion']:.0f}%/速:{c_st['atkSpeed']:.0f}{l2_s}"
                )
                if conf == "CONFIRM_REQUIRED" and cand.get("confirmationPrompt"):
                    lines.append(f"    - *待确认：{cand['confirmationPrompt']}*")
                elif conf == "BLOCKED" and "EVASION_SHIELD_CC_RISK" in diag_codes:
                    lines.append("    - *风险提示（EVASION_SHIELD_CC_RISK）：大幅降低回避会放大护盾受击频次，极易提前破盾吃控并导致 HP<80% 增伤断档，实机输出可能不升反降*")
                if roi_st in ("LOW_ROI", "NEGLIGIBLE") and cand.get("roiNote"):
                    lines.append(f"    - *成本收益评估：{cand['roiNote']}*")
        lines.append("")

    if res["whatifResults"]:
        lines.append(f"{h_sub} {'9.3' if as_section_9 else '3.'} What-if 指定配方对照结果")
        lines.append("")
        for wr in res["whatifResults"]:
            w_mc = wr["mc"]
            wr_s = ""
            if w_mc and mc:
                pd = wr.get("pairedDelta")
                if pd and pd.get("runs", 0) > 0:
                    if pd.get("significant"):
                        sig_tag = "显著"
                    elif pd["runs"] < 200:
                        sig_tag = "runs偏少/置信不足，建议 --runs ≥1000"
                    elif pd["runs"] < 1000:
                        sig_tag = "噪声内，建议 --runs ≥1000"
                    else:
                        sig_tag = "噪声内"
                    wr_s = (
                        f" → **L2 模拟胜率 {w_mc['winRate'] * 100:.1f}% "
                        f"({pd['deltaPct']:+.1f}% ±{pd['ci95HalfPct']:.1f}%, {sig_tag})**，均时长 {w_mc['avgDurationSec']:.1f}s"
                    )
                else:
                    d_wr = (w_mc["winRate"] - mc["winRate"]) * 100.0
                    wr_s = f" → **L2 模拟胜率 {w_mc['winRate'] * 100:.1f}% ({d_wr:+.1f}%, 非配对)**，均时长 {w_mc['avgDurationSec']:.1f}s"
            lines.append(f"- **{wr['label']}**{wr_s}")
            for w_msg in (wr.get("warnings") or []):
                lines.append(f"  - **{w_msg}**")
            for ud in wr["unitDiffs"]:
                os_note = f" | ⏱ {ud['osDelayNote']}" if ud.get("osDelayNote") else ""
                lines.append(
                    f"  - `{ud['unit']}`：`{ud['oldLabel']}` → `{ud['newLabel']}`{os_note} | "
                    f"L1 期望输出 {_fmt_num(ud['oldDmg'])} → **{_fmt_num(ud['newDmg'])}** | "
                    f"有效生命 {_fmt_num(ud['oldEhp'])} → **{_fmt_num(ud['newEhp'])}**"
                )
        lines.append("")

    if not as_section_9:
        lines.append("---")
        lines.append(
            "> *方法论参考：胜率 95% 置信区间与 CRN 配对差值口径参考 SimulationCraft（FightingVariance）；"
            "搜索规模与库存零匹配告警参考 Fribbels HSR Optimizer；区间/概率优先于单点参考 Pokémon 伤害计算器；"
            "代码验证（Verification）与现实回测（Validation）分离参考 Sargent。*"
        )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def serialize_model_json(res, catalog):
    def _clean_mc(m):
        return {k: v for k, v in m.items() if not k.startswith("_")} if isinstance(m, dict) else m

    env_clean = {k: v for k, v in res["environment"].items() if not k.startswith("_")}
    whatif_clean = [
        {**wr, "mc": _clean_mc(wr.get("mc"))}
        for wr in (res.get("whatifResults") or [])
    ]
    l2_cal_clean = (
        {k: v for k, v in res["l2Calibration"].items() if not k.startswith("_")}
        if isinstance(res.get("l2Calibration"), dict) else res.get("l2Calibration")
    )
    out = {
        "schemaVersion": res["schemaVersion"],
        "battleFile": res["battleFile"],
        "quest": res["quest"],
        "observedResult": res.get("observedResult"),
        "observedResultLabel": res.get("observedResultLabel"),
        "hasObservedResult": res.get("hasObservedResult"),
        "durationObserved": res["durationObserved"],
        "elapsedSec": res["elapsedSec"],
        "environment": env_clean,
        "inventory": res.get("inventory"),
        "l2SkippedReason": res.get("l2SkippedReason"),
        "l2Calibration": l2_cal_clean,
        "diagnostics": res.get("diagnostics"),
        "baselineSim": _clean_mc(res["baselineSim"]),
        "backtest": res.get("backtest"),
        "osTiming": res.get("osTiming"),
        "osDelayScan": res.get("osDelayScan"),
        "optimizations": [],
        "l2Verifications": res["l2Verifications"],
        "whatifResults": whatif_clean,
    }
    for opt in res["optimizations"]:
        cands = []
        for c in opt["topCandidates"]:
            st = dict(c["eval"]["stats"])
            st.pop("eff", None)
            entry = {
                "score": round(c["score"], 2),
                "scoreDeltaPct": round(c["scoreDeltaPct"], 2),
                "dmgDeltaPct": round(c["dmgDeltaPct"], 2),
                "ehpDeltaPct": round(c["ehpDeltaPct"], 2),
                "expectedDamage": round(c["eval"]["expectedDamage"], 1),
                "ehpIndex": round(c["eval"]["ehpIndex"], 1),
                "minHpPct": round(c["eval"]["minHpPct"], 1),
                "confidence": c.get("confidence", "HIGH"),
                "diagnosticCodes": c.get("diagnosticCodes") or [],
                "confirmationPrompt": c.get("confirmationPrompt"),
                "loadout": c["loadout"].to_dict(catalog),
                "stats": st,
            }
            if "l2WinRate" in c:
                entry["l2WinRate"] = round(c["l2WinRate"], 4)
                entry["l2WinDeltaPct"] = round(c["l2WinDeltaPct"], 2)
                if "l2WinDeltaCi95HalfPct" in c:
                    entry["l2WinDeltaCi95HalfPct"] = round(c["l2WinDeltaCi95HalfPct"], 2)
                    entry["l2WinSignificant"] = bool(c.get("l2WinSignificant"))
            cands.append(entry)
        opt_entry = {
            "unit": opt["unit"],
            "objective": opt["objective"],
            "evaluatedCount": opt["evaluatedCount"],
            "currentLoadout": opt["currentLoadout"].to_dict(catalog),
            "baselineExpectedDamage": round(opt["baselineEval"]["expectedDamage"], 1),
            "baselineEhpIndex": round(opt["baselineEval"]["ehpIndex"], 1),
            "topCandidates": cands,
        }
        if opt.get("inventory") is not None:
            opt_entry["inventory"] = opt["inventory"]
        out["optimizations"].append(opt_entry)
    return out


# ---------------------------------------------------------------------------
# 7. Offline Self-Test (--selftest)
# ---------------------------------------------------------------------------

def run_selftest():
    with tempfile.TemporaryDirectory(prefix="dpsm_model_st_") as td:
        md_dir = os.path.join(td, "masterdata")
        os.makedirs(md_dir)
        with open(os.path.join(md_dir, "battle_define.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"define": "Parameter_CriticalRateLimit", "value": "50"}]}, f)
        with open(os.path.join(md_dir, "over_skill.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 901, "name": "狙撃", "autoActivate": 0},
                {"id": 902, "name": "自動障壁", "autoActivate": 1},
            ]}, f)
        with open(os.path.join(md_dir, "artifact.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 10010, "seriesId": 1, "grade": 4, "isUnique": False, "name": "帝国騎士の手甲", "text": "会心率+20%、会心ダメージ率+10%", "talents": [{"talentId": 78, "timing": 1, "param": [[20]]}, {"talentId": 80, "timing": 1, "param": [[10]]}]},
                {"id": 10120, "seriesId": 2, "grade": 4, "isUnique": True, "name": "バルザイの偃月刀", "text": "会心率+20%、会心ダメージ率+25%", "talents": [{"talentId": 78, "timing": 1, "param": [[20]]}, {"talentId": 80, "timing": 1, "param": [[25]]}]},
                {"id": 10140, "seriesId": 3, "grade": 4, "isUnique": False, "name": "妖星の刀", "text": "貫通率+25％ 与ダメージ+5%", "talents": [{"talentId": 86, "timing": 1, "param": [[25]]}, {"talentId": 1005, "timing": 1, "param": [[5]]}]},
                {"id": 10030, "seriesId": 4, "grade": 4, "isUnique": False, "name": "時の砂時計", "text": "攻撃速度+25%(同効果は重複しない)、貫通率+5%", "talents": [{"talentId": 26, "timing": 1, "param": [[25]]}, {"talentId": 86, "timing": 1, "param": [[5]]}]},
                {"id": 78, "seriesId": 76, "grade": 3, "isUnique": True, "name": "炎の剣", "text": "与ダメージ+12％", "talents": [{"talentId": 1005, "timing": 1, "param": [[12]]}]},
                {"id": 10060, "seriesId": 49, "grade": 4, "isUnique": True, "name": "クトゥルフの邪神像", "text": "攻撃力+20％、味方全ての攻撃力+10%", "talents": [{"talentId": 6, "timing": 1, "param": [[20]]}, {"talentId": 6, "timing": 1, "param": [[10]]}]},
                {"id": 10110, "seriesId": 36, "grade": 4, "isUnique": False, "name": "腐食の毒薬", "text": "回復率-75% 与ダメージ+20%、現在耐久が80%以上の場合、与ダメージ+5%（前衛のみ）", "talents": [{"talentId": 89, "timing": 1, "param": [[75]]}, {"talentId": 1005, "timing": 1, "param": [[20]]}, {"talentId": 1005, "timing": 1, "param": [[5]]}]},
                {"id": 99, "seriesId": 99, "grade": 3, "isUnique": False, "name": "水晶玉", "text": "戦闘開始時最大耐久9%分のバリアを付与(前衛のみ、同効果は重複しない)", "talents": [{"talentId": 1042, "timing": 1, "param": [[101], [9]]}]},
                {"id": 10070, "seriesId": 70, "grade": 4, "isUnique": False, "name": "色あせた光輪", "text": "5秒毎に最大耐久の5%分回復", "talents": [{"talentId": 1021, "timing": 1, "param": [[5]]}]},
                {"id": 10050, "seriesId": 19, "grade": 4, "isUnique": False, "name": "黄金の蜂蜜酒", "text": "最大耐久+20％、回復率+10%", "talents": [{"talentId": 1, "timing": 1, "param": [[20]]}, {"talentId": 89, "timing": 1, "param": [[10]]}]},
                {"id": 63, "seriesId": 63, "grade": 3, "isUnique": True, "name": "水神クタアト", "text": "水属性の味方全ての最大耐久と攻撃力+10％", "talents": [{"talentId": 1, "timing": 1, "param": [[10]]}, {"talentId": 6, "timing": 1, "param": [[10]]}]},
            ]}, f)
        with open(os.path.join(md_dir, "engraving.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 1, "name": "【破壊】の刻印", "abilityId": 1},
                {"id": 6, "name": "【活力】の刻印", "abilityId": 6},
                {"id": 9, "name": "【霊避】の刻印", "abilityId": 9},
                {"id": 10, "name": "【撃速】の刻印", "abilityId": 10},
                {"id": 12, "name": "【瓦解】の刻印", "abilityId": 12},
                {"id": 13, "name": "【蝶舞】の刻印", "abilityId": 13},
                {"id": 14, "name": "【強獣】の刻印", "abilityId": 14},
            ]}, f)
        with open(os.path.join(md_dir, "engraving_ability.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 1, "entries": [{"level": 5, "text": "攻撃力+30%", "talents": [{"talentId": 6, "param": [[30]]}]}]},
                {"id": 6, "entries": [{"level": 5, "text": "耐久力+30%", "talents": [{"talentId": 1, "param": [[30]]}]}]},
                {"id": 9, "entries": [{"level": 5, "text": "回避率+30%", "talents": [{"talentId": 90, "param": [[30]]}]}]},
                {"id": 10, "entries": [{"level": 5, "text": "攻撃速度+30%(同効果は重複しない)", "talents": [{"talentId": 26, "param": [[30]]}]}]},
                {"id": 12, "entries": [{"level": 5, "text": "貫通率+25%", "talents": [{"talentId": 86, "param": [[25]]}]}]},
                {"id": 13, "entries": [{"level": 5, "text": "攻撃力+20% 回避率+20%", "talents": [{"talentId": 6, "param": [[20]]}, {"talentId": 90, "param": [[20]]}]}]},
                {"id": 14, "entries": [{"level": 5, "text": "攻撃力+20% 耐久+20%", "talents": [{"talentId": 6, "param": [[20]]}, {"talentId": 1, "param": [[20]]}]}]},
            ]}, f)
        with open(os.path.join(md_dir, "engraving_mutate.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 2, "text": "物理与ダメージ+10%", "conditionCategory": 0},
                {"id": 11, "text": "オートスキル1発動中、攻撃に攻撃力の20%の魔法ダメージを追加で与える", "conditionCategory": 0},
                {"id": 16, "text": "攻撃時、攻撃力の10%の貫通ダメージを追加で与える", "conditionCategory": 0},
                {"id": 5, "text": "現在耐久が20%以下の場合、被ダメージ-40%（前衛のみ）", "conditionCategory": 1},
                {"id": 6, "text": "現在耐久が80%以上の場合、与ダメージ+20%（前衛のみ）", "conditionCategory": 1},
                {"id": 28, "text": "耐久が0になると一度だけ最大耐久の30%分を回復し、即復活する（前衛のみ）", "conditionCategory": 1},
            ]}, f)

        cat = ModelCatalog(md_dir)

        # Synthetic high-defense PvP battle fixture
        syn_battle = {
            "version": "1.7.63", "quest": 9999, "duration": 25.0,
            "actors": [
                {
                    "key": 1, "name": "射手主C", "team": 1, "kind": "P", "summon": False,
                    "dealt": 200000, "taken": 0, "hit": 20, "hpPct": [1000] * 25,
                    "profile": {
                        "position": 2, "hitType": 1,
                        "base": {"life": 10000, "power": 10000, "def": 300, "mdef": 200, "atkSpeed": 100, "critDmg": 150},
                        "live": {"maxLife": 100000, "power": 26000, "def": 300, "mdef": 200, "critRate": 20, "critRateNoCap": 20, "critRateLimit": 50, "critDmg": 160, "penetration": 0, "atkSpeed": 130, "healRate": 100, "evasion": 0},
                        "skills": [{"id": 901, "kind": "奥义", "name": "狙撃", "firstCool": 10, "cool": 20, "duration": 8, "desc": "8秒間、攻撃力+100%"}],
                    },
                    "abilities": [
                        {"slot": 9, "slotName": "神器", "id": 10010, "level": 1, "name": "帝国騎士の手甲"},
                        {"slot": 10, "slotName": "刻印", "id": 1, "level": 1, "name": "【破壊】の刻印", "talents": [{"timing": "Status", "p": [30, 0, 0]}]},
                        {"slot": 10, "slotName": "刻印", "id": 2, "level": 1, "name": "物理与ダメージ+10%", "talents": [{"timing": "Attack", "p": [10, 0, 0]}]},
                        {"slot": 10, "slotName": "刻印", "id": 10, "level": 1, "name": "【撃速】の刻印", "talents": [{"timing": "Status", "p": [30, 0, 0]}]},
                    ],
                },
                {
                    "key": 2, "name": "城塞", "team": 1, "kind": "C", "summon": False,
                    "dealt": 0, "taken": 0, "profile": {"position": 1, "live": {"maxLife": 300000, "power": 0, "def": 1000, "mdef": 1000}},
                    "abilities": [],
                },
                {
                    "key": 3, "name": "重甲敵坦", "team": 2, "kind": "P", "summon": False,
                    "dealt": 50000, "taken": 200000, "hit": 5,
                    "profile": {"position": 1, "hitType": 1, "live": {"maxLife": 180000, "power": 8000, "def": 22000, "mdef": 500, "atkSpeed": 100}},
                    "abilities": [],
                },
                {
                    "key": 4, "name": "城塞", "team": 2, "kind": "C", "summon": False,
                    "dealt": 0, "taken": 0, "profile": {"position": 1, "live": {"maxLife": 200000, "power": 0, "def": 1000, "mdef": 1000}},
                    "abilities": [],
                },
            ],
            "events": [
                {
                    "t": 2.0 + i, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 10000, "nominal": 10000,
                    "calc": {"hitType": 1, "attackPower": 26000, "power": 26000, "defense": 22000, "effectiveDefense": 22000, "base": 4000, "takenMult": 1.0, "residual": 1.0},
                }
                for i in range(20)
            ] + [
                {"t": 5.0, "type": "heal", "atkKey": 1, "vicKey": 1, "amount": 10000, "nominal": 10000},
                {"t": 5.03, "type": "dmg", "vicKey": 1, "friendly": True, "amount": 12000, "nominal": 12000, "comp2": "来源 回复反噬"},
            ],
        }

        uc = prepare_unit_l1_cache(syn_battle, syn_battle["actors"][0], cat)
        id_eval = evaluate_loadout_l1(uc, cat, uc["loadout0"])
        identity_ok = abs(id_eval["expectedDamage"] - 200000.0) < 1e-3 and abs(id_eval["stats"]["power"] - 26000.0) < 1e-3

        # Non-stacking ASPD check: dual 【撃速】の刻印 must give +30%, NOT +60%
        dup_eng = Loadout(artifacts=[10010], engravings=[{"id": 10, "level": 5, "mutates": []}, {"id": 10, "level": 5, "mutates": []}])
        dup_st = rebuild_stats(uc["chassis"], cat, dup_eng)
        nostack_ok = abs(dup_st["atkSpeed"] - 130.0) < 1e-3

        # Overlapping main-engraving stat takes max (not sum), while passive + main engraving sum without 50%/70% cap:
        # 55% passive evasion + max(【霊避】30%, 【蝶舞】20%) = 85% evasion (NOT 105% and NOT capped at 70%)
        eva_ch = dict(uc["chassis"], base_eva=55.0)
        eva_eng = Loadout(artifacts=[10010], engravings=[{"id": 9, "level": 5, "mutates": []}, {"id": 13, "level": 5, "mutates": []}])
        eva_st = rebuild_stats(eva_ch, cat, eva_eng)
        uncapped_eva_and_max_ok = abs(eva_st["evasion"] - 85.0) < 1e-3

        # Optimizer checks: no duplicate isUnique artifact, no duplicate main engraving, no vanguard mutate on backline (pos=2)
        opt = optimize_unit_l1(syn_battle, syn_battle["actors"][0], cat, top_k=5)
        best_l = opt["topCandidates"][0]["loadout"]
        no_dup_unique = best_l.artifacts != [10120, 10120]
        no_dup_main_eng = all(
            len({eg["id"] for eg in c["loadout"].engravings}) == len(c["loadout"].engravings)
            for c in opt["topCandidates"]
        )
        no_van_mut_on_backline = all(
            mid not in (5, 28)
            for c in opt["topCandidates"]
            for eg in c["loadout"].engravings
            for mid in eg["mutates"]
        )
        pen_beats_base = opt["topCandidates"][0]["eval"]["expectedDamage"] > 250000.0

        # Environment & L2 reproducibility check
        env = detect_battle_environment(syn_battle)
        env_ok = env["healReversalActive"] and abs(env["healReversalRatio"] - 1.2) < 0.05
        mc1 = run_monte_carlo_l2(syn_battle, cat, env, runs=200, seed=42)
        mc2 = run_monte_carlo_l2(syn_battle, cat, env, runs=200, seed=42)
        seed_repro_ok = (mc1["winRate"] == mc2["winRate"]) and (mc1["avgDurationSec"] == mc2["avgDurationSec"])
        bt = run_backtest(syn_battle, cat, env, runs=200, seed=42, base_mc=mc1)
        backtest_ok = (
            bt["unitsCompared"] >= 1
            and bt["observedTeamDealt"] == 200000.0
            and bt["simTeamDealt"] > 0.0
            and math.isfinite(bt["unitWapePct"])
            and bt["unitMae"] >= 0.0
        )

        # Regression 1: Polluted live.power (with self 30% HP->ATK + ally 4% HP->ATK atkAdd)
        # must strip atkAdd from atk_chassis so 【活力】/【強獣】 beat 【破壊】 on HP-scaling archer
        hp_archer_battle = {
            "version": "1.7.64", "quest": 9999, "duration": 25.0,
            "actors": [
                {
                    "key": 10, "name": "血量射手", "team": 1, "kind": "P", "summon": False,
                    "dealt": 500000, "taken": 0, "hit": 10, "hpPct": [1000] * 25,
                    "profile": {
                        "position": 2, "hitType": 1,
                        "base": {"life": 5320, "power": 2851, "def": 280, "mdef": 170, "atkSpeed": 227, "critDmg": 150},
                        "live": {"maxLife": 107730, "power": 49194, "def": 280, "mdef": 170, "critRate": 40, "critRateNoCap": 40, "critRateLimit": 50, "critDmg": 185, "penetration": 0, "atkSpeed": 454, "healRate": 100, "evasion": 0},
                        "skills": [{"kind": "奥义", "name": "零度", "firstCool": 20, "cool": 30, "duration": 15, "desc": "15秒間、現在耐久の30%分の値を攻撃力に加算"}],
                    },
                    "abilities": [
                        {"slot": 5, "slotName": "潜在", "id": 1, "level": 3, "name": "潜在", "talents": [{"timing": "Status", "type": 1, "p": [25, 0, 0]}, {"timing": "Status", "type": 6, "p": [75, 0, 0]}]},
                        {"slot": 9, "slotName": "神器", "id": 10120, "level": 1, "name": "バルザイの偃月刀"},
                        {"slot": 10, "slotName": "刻印", "id": 10, "level": 1, "name": "【撃速】の刻印", "talents": [{"timing": "Status", "type": 26, "p": [30, 0, 0]}]},
                        {"slot": 10, "slotName": "刻印", "id": 14, "level": 1, "name": "【強獣】の刻印", "talents": [{"timing": "Status", "type": 6, "p": [20, 0, 0]}, {"timing": "Status", "type": 1, "p": [20, 0, 0]}]},
                    ],
                },
                # Duplicate actor key for same unit (must merge hits & not block own isUnique artifact)
                {
                    "key": 11, "name": "血量射手", "team": 1, "kind": "P", "summon": False,
                    "dealt": 50000, "taken": 0, "hit": 1, "hpPct": [1000] * 25,
                    "profile": {"position": 2, "hitType": 1, "live": {"maxLife": 107730, "power": 16875, "def": 280, "mdef": 170, "atkSpeed": 454}},
                    "abilities": [{"slot": 9, "slotName": "神器", "id": 10120, "level": 1, "name": "バルザイの偃月刀"}],
                },
                {"key": 12, "name": "敌坦", "team": 2, "kind": "P", "summon": False, "dealt": 0, "taken": 550000, "profile": {"position": 1, "hitType": 1, "live": {"maxLife": 500000, "power": 5000, "def": 1000, "mdef": 500, "atkSpeed": 100}}, "abilities": []},
                {"key": 13, "name": "城塞", "team": 1, "kind": "C", "summon": False, "dealt": 0, "taken": 0, "profile": {"position": 1, "live": {"maxLife": 300000, "power": 0, "def": 1000, "mdef": 1000}}, "abilities": []},
                {"key": 14, "name": "城塞", "team": 2, "kind": "C", "summon": False, "dealt": 0, "taken": 0, "profile": {"position": 1, "live": {"maxLife": 300000, "power": 0, "def": 1000, "mdef": 1000}}, "abilities": []},
            ],
            "events": [
                {
                    "t": 2.0, "type": "dmg", "atkKey": 11, "vicKey": 12, "source": 0, "amount": 50000, "nominal": 50000,
                    "calc": {"hitType": 1, "attackPower": 16875, "power": 16875, "defense": 1000, "effectiveDefense": 1000, "base": 15875, "takenMult": 1.0,
                             "atkAdd": [{"label": "攻击力加算 Actual+4(/refCurrentLife0)", "byUnit": "モネ", "dPower": 4309}, {"label": "攻击力加算 Actual+100(/refCurrentDefense0)", "origin": "CurrentDefense,CurrentMagicDefense", "byUnit": "モネ", "dPower": 450}]},
                },
            ] + [
                {
                    "t": 6.0 + i, "type": "dmg", "atkKey": 10, "vicKey": 12, "source": 0, "amount": 50000, "nominal": 50000,
                    "calc": {"hitType": 1, "attackPower": 49194, "power": 49194, "defense": 1000, "effectiveDefense": 1000, "base": 48194, "takenMult": 1.0,
                             "atkAdd": [{"label": "攻击力加算 Actual+30(/refCurrentLife0)", "byUnit": "血量射手", "dPower": 32319}, {"label": "攻击力加算 Actual+4(/refCurrentLife0)", "byUnit": "モネ", "dPower": 4309}, {"label": "攻击力加算 Actual+100(/refCurrentDefense0)", "origin": "CurrentDefense,CurrentMagicDefense", "byUnit": "モネ", "dPower": 450}]},
                }
                for i in range(10)
            ] + [
                # Unilateral heal reversal hitting ONLY team 2 (vicTeam=2)
                {"t": 8.0, "type": "heal", "atkKey": 12, "vicKey": 12, "amount": 50000, "nominal": 50000},
                {"t": 8.03, "type": "dmg", "vicKey": 12, "vicTeam": 2, "friendly": True, "amount": 60000, "nominal": 60000, "comp2": "来源 回复反噬"},
            ],
        }
        hp_uc = prepare_unit_l1_cache(hp_archer_battle, hp_archer_battle["actors"][0], cat)
        l_strong = Loadout(artifacts=[10120], engravings=[{"id": 10, "level": 5, "mutates": []}, {"id": 14, "level": 5, "mutates": []}])
        l_destr = Loadout(artifacts=[10120], engravings=[{"id": 10, "level": 5, "mutates": []}, {"id": 1, "level": 5, "mutates": []}])
        l_vital = Loadout(artifacts=[10120], engravings=[{"id": 10, "level": 5, "mutates": []}, {"id": 6, "level": 5, "mutates": []}])
        ev_strong = evaluate_loadout_l1(hp_uc, cat, l_strong)
        ev_destr = evaluate_loadout_l1(hp_uc, cat, l_destr)
        ev_vital = evaluate_loadout_l1(hp_uc, cat, l_vital)
        hp_archer_ok = (
            abs(ev_strong["expectedDamage"] - 550000.0) < 1e-2
            and ev_vital["expectedDamage"] > ev_strong["expectedDamage"] > ev_destr["expectedDamage"]
        )

        # Regression 2: Unilateral heal reversal only applies to victim team (T2), not T1
        hp_env = detect_battle_environment(hp_archer_battle)
        unilateral_rev_ok = (
            hp_env["healReversalHitsByTeam"].get(1, 0) == 0
            and hp_env["healReversalHitsByTeam"].get(2, 0) == 1
            and len(hp_env["healReversalWindowsByTeam"].get(1, [])) == 0
            and len(hp_env["healReversalWindowsByTeam"].get(2, [])) == 1
        )

        # Regression 3: Duplicate (team, name) merged into 1 L2 unit & own isUnique not blocked
        hp_tpl = build_l2_template(hp_archer_battle, cat, hp_env)
        archer_l2_cnt = sum(1 for u in hp_tpl["units"] if u["team"] == 1 and u["name"] == "血量射手")
        dup_merge_ok = (archer_l2_cnt == 1 and abs(hp_uc["direct0"] - 550000.0) < 1e-2)

        # Regression 4: In-battle ASPD takes max only; only Potential ASPD & 【撃速】 (+30%) stack unconditionally
        # hp_archer has baseAS=227 (with 【撃速】+30%) and liveAS=454 (+100% in-battle ASPD):
        # Adding 時の砂時計 (+25% in-battle) must NOT raise atkSpeed above 454, while removing 【撃速】 drops it to 454/1.30
        l_hourglass = Loadout(artifacts=[10030], engravings=[{"id": 10, "level": 5, "mutates": []}, {"id": 14, "level": 5, "mutates": []}])
        l_no_geki = Loadout(artifacts=[10030], engravings=[{"id": 14, "level": 5, "mutates": []}])
        st_hg = rebuild_stats(hp_uc["chassis"], cat, l_hourglass)
        st_ng = rebuild_stats(hp_uc["chassis"], cat, l_no_geki)
        aspd_max_rule_ok = (
            abs(st_hg["atkSpeed"] - 454.0) < 1e-2
            and abs(st_ng["atkSpeed"] - (454.0 / 1.30)) < 1e-2
            and abs(hp_uc["chassis"]["passive_inbattle_aspd"] - 100.0) < 1e-2
        )

        # Regression 5: Paired CRN delta CI, unmodelledDamage flag, and citadel observedResult inference
        pd_sig = _paired_winrate_delta([0] * 100, [1] * 25 + [0] * 75)
        pd_full_sig = _paired_winrate_delta([0] * 50, [1] * 50)
        pd_noise = _paired_winrate_delta([0] * 100, [1, 1] + [0] * 98)
        inf_win = _infer_observed_result({"result": None, "actors": [{"team": 1, "kind": "C", "survival": {"endHpPct": 90.0}}, {"team": 2, "kind": "C", "survival": {"endHpPct": 0.0, "dead": True}}]})
        inf_none = _infer_observed_result({"result": None, "actors": []})
        crn_and_flags_ok = (
            abs(pd_sig["deltaPct"] - 25.0) < 1e-2
            and pd_sig["significant"] is True
            and abs(pd_full_sig["deltaPct"] - 100.0) < 1e-2
            and pd_full_sig["significant"] is True
            and pd_noise["significant"] is False
            and inf_win[0] == "Win(inferred)" and inf_win[1] is True
            and inf_none[1] is False
            and all("modelledDamage" in u and "highError" in u for u in bt["units"])
        )

        # Regression 6 (R117-d): --inventory catalog/candidate matching & zero-match warning
        opt_inv_hit = optimize_unit_l1(syn_battle, syn_battle["actors"][0], cat, inventory={"ownedArtifactIds": [10010, 10030, 10120]})
        opt_inv_miss = optimize_unit_l1(syn_battle, syn_battle["actors"][0], cat, inventory={"ownedArtifactIds": [999001, 999002, 999003]})
        inv_hit = opt_inv_hit.get("inventory") or {}
        inv_miss = opt_inv_miss.get("inventory") or {}
        inv_check_ok = (
            inv_hit.get("requested") == 3
            and inv_hit.get("matchedInCatalog") == 3
            and inv_hit.get("matchedInCandidates") == 3
            and inv_miss.get("requested") == 3
            and inv_miss.get("matchedInCatalog") == 0
            and inv_miss.get("matchedInCandidates") == 0
        )

        # Regression 7 (R117-a/b/c/d/e/g): Markdown & JSON rendering checks
        syn_res = {
            "schemaVersion": "1.1",
            "battleFile": "synthetic_9999.json",
            "battlePath": "synthetic_9999.json",
            "quest": 9999,
            "observedResult": None,
            "observedResultLabel": "无实机胜负对照",
            "hasObservedResult": False,
            "durationObserved": 30.0,
            "elapsedSec": 0.1,
            "environment": env,
            "inventory": inv_miss,
            "baselineSim": {
                "runs": 100, "winRate": 0.10, "lossRate": 0.40, "timeoutRate": 0.50,
                "winRateCi95": [0.05, 0.17], "avgDurationSec": 35.0, "lossReasons": {},
                "unitStats": [
                    {"team": 1, "name": "治疗角色", "modelledDamage": False, "meanDealt": 0.0, "p10Dealt": 0.0, "p90Dealt": 0.0, "collapseRate": 0.1, "meanFirstDeathSec": None, "meanRevivesUsed": 0.0, "meanHealNet": 50000.0, "meanRevLoss": 0.0},
                ],
            },
            "backtest": {
                "runs": 100, "seed": 42, "observedResult": None, "observedResultLabel": "无实机胜负对照",
                "hasObservedResult": False, "simWinRate": 0.10, "observedDurationSec": 30.0, "simDurationSec": 35.0,
                "durationErrorSec": 5.0, "durationRelErrorPct": 16.7, "observedTeamDealt": 150000.0, "simTeamDealt": 100000.0,
                "teamRelErrorPct": -33.3, "unitMae": 0.0, "unitWapePct": 0.0, "unitsInP10P90": 1, "unitsCompared": 1,
                "unmodelledDamageUnits": 1, "unmodelledDamageUnitNames": ["治疗角色"],
                "units": [
                    {"unit": "主力", "modelledDamage": True, "highError": False, "observedDealt": 100000.0, "simMeanDealt": 100000.0, "simP10": 90000.0, "simP90": 110000.0, "absError": 0.0, "relErrorPct": 0.0, "inP10P90": True},
                    {"unit": "治疗角色", "modelledDamage": False, "highError": False, "observedDealt": 50000.0, "simMeanDealt": 0.0, "simP10": 0.0, "simP90": 0.0, "absError": 50000.0, "relErrorPct": -100.0, "inP10P90": False},
                ],
            },
            "optimizations": [
                {
                    **opt_inv_miss,
                    "topCandidates": [
                        {**opt_inv_miss["topCandidates"][0], "l2WinRate": 0.10, "l2WinDeltaPct": 0.0, "l2WinDeltaCi95HalfPct": 0.0, "l2WinSignificant": False}
                    ],
                }
            ],
            "l2Verifications": [],
            "whatifResults": [
                {"label": "配对方案", "unitDiffs": [], "mc": {"winRate": 0.35, "avgDurationSec": 31.0}, "pairedDelta": pd_sig},
                {"label": "回退方案", "unitDiffs": [], "mc": {"winRate": 0.15, "avgDurationSec": 33.0}, "pairedDelta": None},
            ],
        }
        md_full = render_model_markdown(syn_res, cat, as_section_9=False)
        md_sec9 = render_model_markdown(syn_res, cat, as_section_9=True)
        js_syn = serialize_model_json(syn_res, cat)
        render_r117_ok = (
            "无实机胜负对照" in md_full and "模拟真实胜率" not in md_full
            and "无实机胜负对照" in md_sec9
            and "[WARN]" in md_full
            and "未建模直伤(治疗/纯坦)" in md_full and "治疗角色" in md_full
            and "±0.0%, 与基线无差异" in md_full
            and "显著" in md_full and "(+5.0%, 非配对)" in md_full
            and "SimulationCraft" in md_full and "SimulationCraft" not in md_sec9
            and js_syn.get("inventory", {}).get("matchedInCatalog") == 0
            and js_syn["optimizations"][0].get("inventory", {}).get("requested") == 3
        )

        # Regression 8 & 9: Manual OS delay what-if / auto-OS rejection + OS timing summary & delay scan
        os_battle = copy.deepcopy(syn_battle)
        os_battle["actors"].append({
            "key": 5, "name": "自動坦", "team": 1, "kind": "P", "summon": False,
            "dealt": 0, "taken": 10000, "hit": 0,
            "profile": {
                "position": 1, "hitType": 1,
                "base": {"life": 10000, "power": 5000, "def": 1000, "mdef": 1000, "atkSpeed": 100, "critDmg": 150},
                "live": {"maxLife": 120000, "power": 5000, "def": 1000, "mdef": 1000, "critRate": 0, "critRateNoCap": 0, "critRateLimit": 50, "critDmg": 150, "penetration": 0, "atkSpeed": 100, "healRate": 100, "evasion": 0},
                "skills": [{"id": 902, "kind": "奥义", "name": "自動障壁", "firstCool": 8, "cool": 20, "duration": 10, "desc": "自動で発動し、前衛全ての最大耐久が永続で40%上昇"}],
            },
            "abilities": [],
        })
        os_battle["skillTimeline"] = {
            "rows": [
                {"unit": "射手主C", "skill": "狙撃", "kind": "奥义", "t": [16.5]},
                {"unit": "自動坦", "skill": "自動障壁", "kind": "奥义", "t": [8.5]},
            ]
        }
        os_whatif = {
            "recipes": [
                {"label": "手动延后射手奥义", "overrides": [{"unit": "射手主C", "osDelaySec": 6.0}]},
                {"label": "错误延后自动奥义", "overrides": [{"unit": "自動坦", "osDelaySec": 6.0}]},
            ]
        }
        os_res = run_full_model("os_syn.json", os_battle, cat, whatif=os_whatif, runs=30, seed=7, os_delay_scan=True)
        os_md = render_model_markdown(os_res, cat, as_section_9=False)
        os_js = serialize_model_json(os_res, cat)
        wf_man, wf_auto = os_res["whatifResults"][0], os_res["whatifResults"][1]
        os_whatif_ok = (
            "射手主C" in (wf_man.get("osDelays") or {})
            and not (wf_man.get("warnings") or [])
            and "自動坦" not in (wf_auto.get("osDelays") or {})
            and any("[WARN]" in w and "autoActivate=1" in w for w in (wf_auto.get("warnings") or []))
            and wf_auto["pairedDelta"]["deltaPct"] == 0.0
            and "奥义延后+6s" in os_md
        )
        os_t_by_u = {r["unit"]: r for r in (os_res.get("osTiming") or [])}
        os_scan_ok = (
            os_t_by_u.get("射手主C", {}).get("autoActivate") is False
            and os_t_by_u.get("射手主C", {}).get("appearsManuallyDelayed") is True
            and os_t_by_u.get("自動坦", {}).get("autoActivate") is True
            and os_t_by_u.get("自動坦", {}).get("appearsManuallyDelayed") is False
            and bool((os_res.get("osDelayScan") or {}).get("candidates"))
            and all(c["unit"] != "自動坦" for c in (os_res.get("osDelayScan") or {}).get("candidates", []))
            and "奥义释放轴观测与手动延后敏感性" in os_md
            and "[自动]" in os_md and "[可延后]" in os_md
            and isinstance(os_js.get("osTiming"), list) and os_js.get("osDelayScan") is not None
        )

        # Regression 10 & 11 (R118-a): PvE skips L2 by default / suppresses winRate when forced; uncalibrated PvP gate
        pve_battle = copy.deepcopy(syn_battle)
        pve_battle["quest"] = 411001
        pve_battle["result"] = "Lose"
        pve_battle["actors"][2]["kind"] = "Boss"
        pve_battle["actors"] = [a for a in pve_battle["actors"] if a.get("kind") != "C"]
        pve_res_def = run_full_model("pve_411001.json", pve_battle, cat, runs=50, seed=7, force_pve_l2=False)
        pve_md_def = render_model_markdown(pve_res_def, cat, as_section_9=False)
        pve_res_frc = run_full_model("pve_411001.json", pve_battle, cat, runs=20, seed=7, force_pve_l2=True)
        pve_md_frc = render_model_markdown(pve_res_frc, cat, as_section_9=False)
        pve_gate_ok = (
            pve_res_def["baselineSim"] is None
            and pve_res_def["l2SkippedReason"] == "pve_mode"
            and "已默认跳过 L2" in pve_md_def
            and pve_res_frc["baselineSim"] is not None
            and pve_res_frc["l2Calibration"]["winRateSuppressed"] is True
            and "不适用（PvE 模式）" in pve_md_frc
            and "PvE 模式不计 L2 胜率" in pve_md_frc
        )

        uncal_res = copy.deepcopy(syn_res)
        uncal_res["backtest"]["teamRelErrorPct"] = -95.0
        uncal_res["backtest"]["unitsInP10P90"] = 0
        uncal_res["backtest"]["unitsCompared"] = 3
        uncal_md = render_model_markdown(uncal_res, cat, as_section_9=False)
        uncal_gate_ok = (
            "未校准（回测全队偏差 -95.0%" in uncal_md
            and "L2 模拟胜率 `未校准`" in uncal_md
        )

        # Regression 12 & 13: Out-of-battle 【破壊】 multiplies in-battle Rate+% AND 10% pen proc inherits dealtMult+crit+ASPD
        mult_battle = copy.deepcopy(syn_battle)
        mult_battle["actors"][0]["profile"]["live"]["power"] = 13000  # base 10000 * 1.30 (【破壊】)
        mult_battle["actors"][0]["profile"]["live"]["critRate"] = 0
        mult_battle["actors"][0]["profile"]["live"]["critRateNoCap"] = 0
        mult_battle["actors"][0]["profile"]["live"]["critDmg"] = 150
        mult_battle["actors"][0]["abilities"] = [
            {"slot": 10, "slotName": "刻印", "id": 1, "level": 5, "name": "【破壊】の刻印", "talents": [{"timing": "Status", "p": [30, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 16, "level": 1, "name": "攻撃時、攻撃力の10%の貫通ダメージを追加で与える", "talents": [{"timing": "Attack", "p": [10, 0, 0]}]},
        ]
        # 10 normal hits with Rate+400% (atk = 13000 + 52000 = 65000) + 10 pen proc hits (hitType=3, pow=6500)
        mult_battle["events"] = [
            {
                "t": 2.0 + i, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 65000, "nominal": 65000,
                "calc": {
                    "hitType": 1, "attackPower": 65000, "power": 65000, "defense": 0, "effectiveDefense": 0,
                    "base": 65000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0,
                    "atkAdd": [{"rate": 400, "base": 13000, "dPower": 52000, "label": "攻击力加算 Rate+400"}],
                },
            }
            for i in range(10)
        ] + [
            {
                "t": 2.0 + i, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 1, "amount": 6500, "nominal": 6500,
                "calc": {
                    "hitType": 3, "attackPower": 65000, "power": 6500, "defense": 0, "effectiveDefense": 0,
                    "base": 6500, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0,
                    "atkAdd": [{"rate": 400, "base": 13000, "dPower": 52000, "label": "攻击力加算 Rate+400"}],
                },
            }
            for i in range(10)
        ]
        m_uc = prepare_unit_l1_cache(mult_battle, mult_battle["actors"][0], cat)
        ev_m_base = evaluate_loadout_l1(m_uc, cat, m_uc["loadout0"])
        l_no_destr = Loadout(artifacts=[], engravings=[{"id": 6, "level": 5, "mutates": [16]}])  # removes 【破壊】+30%
        ev_m_nod = evaluate_loadout_l1(m_uc, cat, l_no_destr)
        # Removing 【破壊】+30% must drop total damage by exact 1/1.30 (not just 3000/65000!)
        destr_mult_ok = (
            abs(ev_m_base["expectedDamage"] - 715000.0) < 1e-2
            and abs(ev_m_nod["expectedDamage"] - (715000.0 / 1.30)) < 50.0
        )
        # Adding general dealt+5% (妖星の刀) & crit (帝国騎士の手甲 +20%/+10%) must also scale pen proc hits!
        l_pen_boost = Loadout(artifacts=[10010, 10140], engravings=[{"id": 1, "level": 5, "mutates": [16]}])
        ev_m_pb = evaluate_loadout_l1(m_uc, cat, l_pen_boost)
        exp_pb = 715000.0 * 1.05 * (1.0 + 0.20 * 0.60)  # both normal & pen hits get *1.05 dealt & crit +20%@160%
        pen_inherits_ok = abs(ev_m_pb["expectedDamage"] - exp_pb) < 50.0

        # Regression 14: Debuffer class trait (4x50% source=14) inherits #16 pen procs & ASPD cadence
        deb_battle = copy.deepcopy(mult_battle)
        deb_battle["actors"][0]["profile"]["job"] = "デバッファー"
        deb_battle["actors"][0]["profile"]["hitType"] = 2
        deb_battle["actors"][0]["abilities"] = [
            {"slot": 2, "slotName": "职业特性", "id": 12070, "name": "デバッファー", "talents": [{"i": 0, "type": 1093, "timing": "Attack", "p": [1, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 1, "level": 5, "name": "【破壊】の刻印", "talents": [{"timing": "Status", "p": [30, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 10, "level": 5, "name": "【撃速】の刻印", "talents": [{"timing": "Status", "p": [30, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 16, "level": 1, "name": "攻撃時、攻撃力の10%の貫通ダメージを追加で与える", "talents": [{"timing": "Attack", "p": [10, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 16, "level": 1, "name": "攻撃時、攻撃力の10%の貫通ダメージを追加で与える", "talents": [{"timing": "Attack", "p": [10, 0, 0]}]},
        ]
        # 1 attack (100%) + 2 pen procs (20%) + 12 trait ticks (600% = 60,000) = 72,000 total
        deb_battle["events"] = [
            {"t": 2.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 10000, "nominal": 10000,
             "calc": {"hitType": 2, "attackPower": 10000, "power": 10000, "defense": 0, "effectiveDefense": 0, "base": 10000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}},
            {"t": 2.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 1, "amount": 1000, "nominal": 1000,
             "calc": {"hitType": 3, "attackPower": 10000, "power": 1000, "defense": 0, "effectiveDefense": 0, "base": 1000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}},
            {"t": 2.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 1, "amount": 1000, "nominal": 1000,
             "calc": {"hitType": 3, "attackPower": 10000, "power": 1000, "defense": 0, "effectiveDefense": 0, "base": 1000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}},
            {"t": 2.5, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 14, "amount": 60000, "nominal": 60000,
             "calc": {"hitType": 2, "attackPower": 10000, "power": 5000, "defense": 0, "effectiveDefense": 0, "base": 5000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}},
        ]
        d_uc = prepare_unit_l1_cache(deb_battle, deb_battle["actors"][0], cat)
        ev_deb_base = evaluate_loadout_l1(d_uc, cat, d_uc["loadout0"])
        l_deb_nopen = Loadout(artifacts=[], engravings=[{"id": 1, "level": 5, "mutates": []}, {"id": 10, "level": 5, "mutates": []}])
        ev_deb_nopen = evaluate_loadout_l1(d_uc, cat, l_deb_nopen)
        l_deb_nospeed = Loadout(artifacts=[], engravings=[{"id": 1, "level": 5, "mutates": [16]}, {"id": 6, "level": 5, "mutates": [16]}])
        ev_deb_nospeed = evaluate_loadout_l1(d_uc, cat, l_deb_nospeed)
        # Removing 2x pen procs drops 72,000 -> 30,000 (100% + 200%); removing 【撃速】 scales only motion (not fixed 10f wait)
        exp_deb_nospeed_ratio = (d_uc["obsAnimSec"] + d_uc["atkWaitSec"]) / (d_uc["obsAnimSec"] * 1.30 + d_uc["atkWaitSec"])
        debuffer_trait_ok = (
            abs(ev_deb_base["expectedDamage"] - 72000.0) < 1e-2
            and abs(ev_deb_nopen["expectedDamage"] - 30000.0) < 1e-2
            and abs(ev_deb_nospeed["expectedDamage"] - (72000.0 * exp_deb_nospeed_ratio)) < 10.0
            and ev_deb_nospeed["expectedDamage"] > (72000.0 / 1.30)  # sub-linear due to fixed 0.333s wait
        )

        # Regression 15: PvE Boss L1 uses nominal damage (including overflow), whereas PvP uses landed amount
        ov_boss = copy.deepcopy(mult_battle)
        ov_boss["quest"] = 411001
        ov_boss["actors"] = [a for a in ov_boss["actors"] if a.get("kind") != "C"]
        for a in ov_boss["actors"]:
            if a.get("team") == 2:
                a["kind"] = "Boss"
        ov_boss["actors"][0]["abilities"] = []
        ov_boss["events"] = [
            {"t": 2.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 500000, "nominal": 800000,
             "calc": {"hitType": 1, "attackPower": 10000, "power": 10000, "defense": 0, "effectiveDefense": 0, "base": 10000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}}
        ]
        ov_pvp = copy.deepcopy(ov_boss)
        ov_pvp["quest"] = 9999
        for a in ov_pvp["actors"]:
            if a.get("team") == 2:
                a["kind"] = "P"
        uc_ov_boss = prepare_unit_l1_cache(ov_boss, ov_boss["actors"][0], cat)
        uc_ov_pvp = prepare_unit_l1_cache(ov_pvp, ov_pvp["actors"][0], cat)
        ev_ov_boss = evaluate_loadout_l1(uc_ov_boss, cat, uc_ov_boss["loadout0"])
        ev_ov_pvp = evaluate_loadout_l1(uc_ov_pvp, cat, uc_ov_pvp["loadout0"])
        pve_nominal_ok = (
            uc_ov_boss["useNominal"] is True
            and uc_ov_pvp["useNominal"] is False
            and abs(ev_ov_boss["expectedDamage"] - 800000.0) < 1e-2
            and abs(ev_ov_pvp["expectedDamage"] - 500000.0) < 1e-2
        )

        # Regression 16: Debuffer AS1+20% (#11) scales both AS1-proc hits AND AS1-window (+4s trail) 4x50% trait ticks
        as1_deb = copy.deepcopy(deb_battle)
        as1_deb["actors"][0]["profile"]["skills"] = [
            {"id": 701, "kind": "自动1", "name": "体液噴出", "firstCool": 5, "cool": 10, "duration": 5, "desc": "5秒間攻撃力+200%"}
        ]
        as1_deb["skillTimeline"] = {"rows": [{"unit": "射手主C", "kind": "自动1", "skill": "体液噴出", "t": [5.0]}]}
        as1_deb["actors"][0]["abilities"] = [
            {"slot": 2, "slotName": "职业特性", "id": 12070, "name": "デバッファー", "talents": [{"i": 0, "type": 1093, "timing": "Attack", "p": [1, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 1, "level": 5, "name": "【破壊】の刻印", "talents": [{"timing": "Status", "p": [30, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 11, "level": 1, "name": "オートスキル1発動中、攻撃に攻撃力の20%の魔法ダメージを追加で与える", "talents": [{"timing": "Attack", "p": [20, 0, 0]}]},
        ]
        # Inside AS1 (t=6.0): 1 normal hit (10000) + 1 AS1 20% hit (2000) + 4s trailing trait ticks (t=11.5, within 5+5+4=14s): 40000 (20000 normal + 20000 from AS1 20% proc)
        as1_deb["events"] = [
            {"t": 6.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 10000, "nominal": 10000,
             "calc": {"hitType": 2, "attackPower": 10000, "power": 10000, "defense": 0, "effectiveDefense": 0, "base": 10000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}},
            {"t": 6.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 1, "amount": 2000, "nominal": 2000,
             "calc": {"hitType": 2, "attackPower": 10000, "power": 2000, "defense": 0, "effectiveDefense": 0, "base": 2000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}},
            {"t": 11.5, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 14, "amount": 40000, "nominal": 40000,
             "calc": {"hitType": 2, "attackPower": 10000, "power": 5000, "defense": 0, "effectiveDefense": 0, "base": 5000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}},
        ]
        uc_as1 = prepare_unit_l1_cache(as1_deb, as1_deb["actors"][0], cat)
        ev_as1_base = evaluate_loadout_l1(uc_as1, cat, uc_as1["loadout0"])
        l_no_as1 = Loadout(artifacts=[], engravings=[{"id": 1, "level": 5, "mutates": []}])
        ev_as1_rem = evaluate_loadout_l1(uc_as1, cat, l_no_as1)
        # Removing #11 must drop 52,000 -> 30,000 (removes 2,000 direct + half of 40,000 trailing trait ticks!)
        as1_debuffer_ok = (
            abs(ev_as1_base["expectedDamage"] - 52000.0) < 1e-2
            and abs(ev_as1_rem["expectedDamage"] - 30000.0) < 1e-2
        )

        # Regression 17: Attack-speed motion scaling (fixed attackInterval=10f) + normal-attack locks AS1 ("平A卡技能")
        # Slow healer (ASPD=125, anim=2.45s, wait=0.333s) starts heal at t=5.0s -> busy until 7.45s -> AS1 (firstCool=6.0s)
        # is locked by Attacking(4) until ~7.6s; fast healer (ASPD=200, anim=1.53s) finishes by ~6.6s -> fires AS1 ~1.0s earlier!
        lock_battle = copy.deepcopy(syn_battle)
        lock_battle["duration"] = 35.0
        lock_battle["actors"][0]["profile"]["job"] = "ヒーラー"
        lock_battle["actors"][0]["profile"]["live"]["atkSpeed"] = 125
        lock_battle["actors"][0]["profile"]["live"]["maxLife"] = 900000
        lock_battle["actors"][0]["profile"]["skills"] = [
            {"id": 76, "kind": "自动1", "name": "緑炎の生気吸収", "firstCool": 6.0, "cool": 8.0, "duration": 6.0,
             "desc": "発動時、城壁以外の敵と前衛全ての耐久を対象の現在攻撃力の150%分回復し、6秒間、回復と攻撃を行わなくなるが、3秒毎に対象の最大耐久の6%分回復する"},
            {"id": 76, "kind": "奥义", "name": "熱なき不浄炎の噴出", "firstCool": 25.0, "cool": 35.0, "duration": 12.0,
             "desc": "発動時、城壁以外の敵と前衛全ての耐久を対象の現在攻撃力の300%分回復し、12秒間、回復と攻撃を行わなくなるが、3秒毎に対象の最大耐久の8%分回復する"},
        ]
        lock_battle["actors"][0]["abilities"] = []
        # 11 heals over 30s (engageT=5.0s) -> base_iv ~ 2.73s -> base_anim ~ 2.40s + 0.333s fixed wait
        lock_battle["events"] = [
            {"t": 5.0 + i * 2.75, "type": "heal", "atkKey": 1, "vicKey": 1, "source": 8, "amount": 5000, "nominal": 5000}
            for i in range(11)
        ] + [
            {"t": 2.0 + i * 2.0, "type": "dmg", "atkKey": 3, "vicKey": 1, "source": 0, "amount": 1000, "nominal": 1000,
             "calc": {"hitType": 1, "attackPower": 2000, "power": 2000, "defense": 1000, "effectiveDefense": 1000, "base": 1000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}}
            for i in range(15)
        ]
        env_lk = detect_battle_environment(lock_battle)
        tpl_slow = build_l2_template(lock_battle, cat, env_lk)
        # Boost ASPD via 【撃速】 (+30%) + 時の砂時計 (10030, +25% in-battle ASPD)
        fast_l = Loadout(artifacts=[10030], engravings=[{"id": 10, "level": 5, "mutates": []}])
        tpl_fast = build_l2_template(lock_battle, cat, env_lk, loadout_overrides={(1, "射手主C"): fast_l})
        u_slow = next(u for u in tpl_slow["units"] if u["name"] == "射手主C")
        u_fast = next(u for u in tpl_fast["units"] if u["name"] == "射手主C")
        tr_slow = _run_one_mc_trial(tpl_slow, 42, 0)
        tr_fast = _run_one_mc_trial(tpl_fast, 42, 0)
        r_slow = next(x for x in tr_slow["units"] if x["name"] == "射手主C")
        r_fast = next(x for x in tr_fast["units"] if x["name"] == "射手主C")
        aspd_skill_lock_ok = (
            abs(u_slow["atkWaitSec"] - u_fast["atkWaitSec"]) < 1e-6
            and u_fast["atkAnimSec"] < u_slow["atkAnimSec"] - 0.5
            and bool(r_slow["as1CastTimes"]) and bool(r_fast["as1CastTimes"])
            and r_slow["as1LockDelaySec"] > 0.5
            and r_slow["as1CastTimes"][0] > 7.0
            and r_fast["as1CastTimes"][0] < r_slow["as1CastTimes"][0] - 0.3
            and bool(r_slow["osCastTimes"]) and r_slow["osCastTimes"][0] >= 27.8  # 25s firstCool + 3s SkillAutoWaitFrame
        )

        # Regression 18: OverSkill interrupts/cancels active AS1 (StopAutoSkillForPassiveSkill) & blocks AS1 while OS is active
        # Force OS at t=23.5s while AS1 #2 (6s dur) is active around 21-27s -> AS1 must be cancelled & blocked during OS!
        tpl_ov = build_l2_template(lock_battle, cat, env_lk, os_delay_overrides={(1, "射手主C"): {"firstCastSec": 23.0}})
        # Adjust first AS1 to fire at 6s, second around 21.6s -> active until 27.6s; OS at 23.0s cuts it short!
        tr_ov = _run_one_mc_trial(tpl_ov, 42, 0)
        r_ov = next(x for x in tr_ov["units"] if x["name"] == "射手主C")
        # Also verify no AS1 cast occurs inside the 12s OS window [23.0, 35.0]
        os_t0 = r_ov["osCastTimes"][0] if r_ov["osCastTimes"] else 999.0
        os_cancels_as1_ok = (
            r_ov["as1CancelledByOs"] >= 1
            and all(not (os_t0 < ct < os_t0 + 11.9) for ct in r_ov["as1CastTimes"])
        )

        # Regression 19: Artifact %ATK (銀の剣/クトゥルフの邪神像) is additive on panelAtk (calc.atkAdd[].base)
        # even when teammate Rate+10 & HP->ATK & implicit passive %ATK are present -> 炎の剣 beats 邪神像 on ヒメリナ
        add_atk_battle = copy.deepcopy(syn_battle)
        add_atk_battle["actors"][0]["profile"]["base"]["power"] = 2859
        add_atk_battle["actors"][0]["profile"]["live"]["maxLife"] = 88744
        add_atk_battle["actors"][0]["profile"]["live"]["power"] = 43058  # mid-buff snapshot w/ 30% HP->ATK + 325% passive
        add_atk_battle["actors"][0]["profile"]["live"]["critRate"] = 0
        add_atk_battle["actors"][0]["profile"]["live"]["critRateNoCap"] = 0
        add_atk_battle["actors"][0]["profile"]["live"]["penetration"] = 100
        add_atk_battle["actors"][0]["abilities"] = [
            {"slot": 9, "slotName": "神器", "id": 78, "level": 1, "name": "炎の剣"},
            {"slot": 10, "slotName": "刻印", "id": 14, "level": 5, "name": "【強獣】の刻印", "talents": [{"timing": "Status", "p": [20, 20, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 2, "level": 1, "name": "物理与ダメージ+10%", "talents": [{"timing": "Attack", "p": [10, 0, 0]}]},
            {"slot": 10, "slotName": "刻印", "id": 2, "level": 1, "name": "物理与ダメージ+10%", "talents": [{"timing": "Attack", "p": [10, 0, 0]}]},
        ]
        add_atk_battle["events"] = [
            {
                "t": 5.0 + i, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 50000, "nominal": 50000,
                "calc": {
                    "hitType": 1, "attackPower": 43058, "power": 43058, "defense": 0, "effectiveDefense": 0,
                    "base": 43058, "dealtMult": 1.3552, "takenMult": 1.0, "residual": 1.0,
                    "atkAdd": [
                        {"rate": 0, "actual": 26623, "base": 2858.6, "dPower": 26623, "label": "攻击力加算 Actual+30(/refCurrentLife0)"},
                        {"rate": 0, "actual": 3550, "base": 2858.6, "dPower": 3550, "label": "攻击力加算 Actual+4(/refCurrentLife0)"},
                        {"rate": 0, "actual": 450, "base": 2858.6, "dPower": 450, "label": "攻击力加算 Actual+100(/refCurrentDefense0)"},
                        {"rate": 10, "actual": 0, "base": 2858.6, "dPower": 285.9, "label": "攻击力加算 Rate+10"},
                    ],
                },
            }
            for i in range(10)
        ]
        aa_uc = prepare_unit_l1_cache(add_atk_battle, add_atk_battle["actors"][0], cat)
        ev_flame = evaluate_loadout_l1(aa_uc, cat, aa_uc["loadout0"])
        l_cthulhu = Loadout(artifacts=[10060], engravings=[{"id": 14, "level": 5, "mutates": [2, 2]}])
        ev_cthulhu = evaluate_loadout_l1(aa_uc, cat, l_cthulhu)
        # Replacing 炎の剣 (+12% mult) with クトゥルフの邪神像 (+30% ATK on base 2858.6 = +857.6 -> +2.0% ATK) must DROP damage (~-9.1%)!
        expected_ratio_cth = ((43058.0 + 2858.6 * 0.30) / 43058.0) / 1.12
        additive_atk_ok = (
            abs(aa_uc["chassis"]["live0"]["panelAtk"] - 2858.6) < 2.0
            and ev_cthulhu["expectedDamage"] < ev_flame["expectedDamage"] * 0.94
            and abs((ev_cthulhu["expectedDamage"] / ev_flame["expectedDamage"]) - expected_ratio_cth) < 0.015
        )

        # Regression 20: All damage-dealt bonuses stack multiplicatively (not additively)
        brava_l = Loadout(
            artifacts=[10110, 10110],
            engravings=[{"id": 6, "level": 5, "mutates": [6]}, {"id": 9, "level": 5, "mutates": [6]}],
        )
        eff_brava = brava_l.combined_effect(cat, {"position": 1, "tribeId": 1, "attrId": 5, "hitType": 1})
        df_brava = _dealt_factor(eff_brava, 1, 100.0, [], 0)
        eff_him = aa_uc["loadout0"].combined_effect(cat, {"position": 2, "tribeId": 1, "attrId": 3, "hitType": 1})
        df_him = _dealt_factor(eff_him, 1, 100.0, [], 0)
        mult_dealt_ok = (
            abs(df_brava - (1.20 * 1.05 * 1.20 * 1.05 * 1.20 * 1.20)) < 1e-6
            and abs(df_him - (1.12 * 1.10 * 1.10)) < 1e-6
        )

        # Regression 21: L2 intact barrier blocks freezeOnHit & evasion protects barrier
        bar_battle = copy.deepcopy(syn_battle)
        bar_battle["duration"] = 20.0
        bar_battle["actors"][0]["profile"]["position"] = 1
        bar_battle["actors"][0]["profile"]["live"]["maxLife"] = 100000
        bar_battle["actors"][0]["profile"]["live"]["evasion"] = 0
        bar_battle["actors"][0]["abilities"] = [
            {"slot": 9, "slotName": "神器", "id": 99, "level": 1, "name": "水晶玉"},  # 9% start barrier = 9000
        ]
        bar_battle["actors"][2]["profile"]["live"]["power"] = 1000  # small hits (~700 dmg) cannot break 9000 barrier immediately
        bar_battle["actors"][2]["abilities"] = [
            {"slot": 2, "slotName": "特性", "id": 9999, "name": "冰冻测试", "talents": [{"type": 515, "p": [100, 150]}]},
        ]
        bar_battle["events"] = [
            {"t": 2.0, "type": "dmg", "atkKey": 3, "vicKey": 1, "source": 0, "amount": 700, "nominal": 700,
             "calc": {"hitType": 1, "attackPower": 1000, "power": 1000, "defense": 300, "effectiveDefense": 300, "base": 700, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}}
        ]
        env_bar = detect_battle_environment(bar_battle)
        tpl_bar = build_l2_template(bar_battle, cat, env_bar)
        tpl_bar["maxSec"] = 8.0  # only ~2-3 hits (<=2100 dmg < 9000 barrier), so ally stays shielded and must NOT freeze
        u_bar_ally = next(u for u in tpl_bar["units"] if u["name"] == "射手主C")
        u_bar_ally["atkInterval"] = 999.0  # prevent killing enemy
        u_bar_foe = next(u for u in tpl_bar["units"] if u["name"] == "重甲敵坦")
        u_bar_foe["freezeOnHit"] = 1.0
        tr_shielded = _run_one_mc_trial(tpl_bar, 7, 0)
        r_sh = next(x for x in tr_shielded["units"] if x["name"] == "射手主C")
        # Compare against same setup with 0 barrier -> must get frozen!
        tpl_nobar = copy.deepcopy(tpl_bar)
        next(u for u in tpl_nobar["units"] if u["name"] == "射手主C")["startBarPct"] = 0.0
        tr_nobar = _run_one_mc_trial(tpl_nobar, 7, 0)
        r_nb = next(x for x in tr_nobar["units"] if x["name"] == "射手主C")
        barrier_blocks_cc_ok = (r_sh["freezeUntil"] <= 0.0 and r_nb["freezeUntil"] > 0.0)

        # Regression 22: Barrier drains by raw power (ignores dealt/taken/def/crit/arena); evasion preserves it
        tpl_b_mod = copy.deepcopy(tpl_bar)
        u_bm_foe = next(u for u in tpl_b_mod["units"] if u["name"] == "重甲敵坦")
        u_bm_ally = next(u for u in tpl_b_mod["units"] if u["name"] == "射手主C")
        u_bm_foe["dPhys"] = 3.5       # +250% damage-dealt must NOT drain barrier faster
        u_bm_foe["critRateNoCap"] = 100.0
        u_bm_foe["critLimit"] = 100.0
        u_bm_foe["critMult"] = 2.0    # 100% crit must NOT drain barrier faster
        u_bm_ally["tPhys"] = 0.25     # -75% damage-taken must NOT protect barrier
        u_bm_ally["def"] = 900.0      # higher DEF must NOT protect barrier
        tr_b_mod = _run_one_mc_trial(tpl_b_mod, 7, 0)
        r_bm = next(x for x in tr_b_mod["units"] if x["name"] == "射手主C")
        tpl_b_eva = copy.deepcopy(tpl_bar)
        next(u for u in tpl_b_eva["units"] if u["name"] == "射手主C")["evaProb"] = 1.0
        tr_b_eva = _run_one_mc_trial(tpl_b_eva, 7, 0)
        r_be = next(x for x in tr_b_eva["units"] if x["name"] == "射手主C")
        barrier_raw_power_ok = (
            r_sh["barrier"] > 0.0
            and abs(r_sh["barrier"] - r_bm["barrier"]) < 1e-6
            and r_be["barrier"] == 9000.0
            and r_sh["barrier"] < 9000.0
        )

        # Regression 23: L1 +25% ASPD yields strictly sub-linear DPS gain (fixed 10f=0.333s inter-attack wait)
        # Archer with observed 1.20s attack cycle (0.867s motion + 0.333s fixed wait): +25% ASPD -> +16.9%, NOT +25%!
        aspd_sub_battle = copy.deepcopy(syn_battle)
        aspd_sub_battle["actors"][0]["profile"]["live"]["atkSpeed"] = 100
        aspd_sub_battle["actors"][0]["abilities"] = []
        aspd_sub_battle["events"] = [
            {"t": 2.0 + 1.2 * i, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 10000, "nominal": 10000,
             "calc": {"hitType": 1, "attackPower": 10000, "power": 10000, "defense": 0, "effectiveDefense": 0, "base": 10000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}}
            for i in range(10)
        ]
        as_uc = prepare_unit_l1_cache(aspd_sub_battle, aspd_sub_battle["actors"][0], cat)
        ev_as0 = evaluate_loadout_l1(as_uc, cat, as_uc["loadout0"])
        ev_as25 = evaluate_loadout_l1(as_uc, cat, Loadout(artifacts=[10030], engravings=[]))  # 時の砂時計 +25% ASPD
        as25_ratio = ev_as25["expectedDamage"] / max(1.0, ev_as0["expectedDamage"])
        exp_as25_ratio = 1.2 / ((1.2 - 10.0 / 30.0) / 1.25 + 10.0 / 30.0)  # ~1.1688 (+16.9%)
        aspd_sublinear_ok = (
            abs(as25_ratio - exp_as25_ratio) < 1e-3
            and as25_ratio < 1.20
            and as25_ratio > 1.10
        )

        # Regression 24: Overflow HP from temporary teamHpBuff OS (e.g. モネモネ) persists after buff expires
        ovf_battle = copy.deepcopy(bar_battle)
        ovf_battle["actors"][0]["profile"]["position"] = 2  # backline, undamaged
        ovf_battle["actors"][0]["profile"]["live"]["maxLife"] = 100000
        ovf_battle["actors"][0]["abilities"] = []
        ovf_battle["actors"][0]["profile"]["skills"] = [
            {"id": 9901, "kind": "奥义", "name": "溢出测试", "firstCool": 2, "cool": 99, "duration": 5,
             "desc": "5秒間、味方ヴァイス全ての最大耐久+80%"}
        ]
        ovf_battle["actors"][2]["profile"]["live"]["power"] = 0
        tpl_ovf = build_l2_template(ovf_battle, cat, detect_battle_environment(ovf_battle))
        tpl_ovf["maxSec"] = 15.0  # OS fires at ~5s, ends at ~10s; at 15s maxHp returns to 100k but hp stays 180k!
        for uo in tpl_ovf["units"]:
            uo["atkInterval"] = 999.0
        tr_ovf = _run_one_mc_trial(tpl_ovf, 7, 0)
        r_ovf = next(x for x in tr_ovf["units"] if x["name"] == "射手主C")
        overflow_hp_ok = (abs(r_ovf["maxHp"] - 100000.0) < 1.0 and abs(r_ovf["hp"] - 180000.0) < 1.0)

        # Regression 25 (P0-A): L2 deduped median cadence ignores multi-arrow volley & hitType=3 pen-proc inflation
        cad_battle = copy.deepcopy(syn_battle)
        cad_battle["duration"] = 30.0
        cad_battle["actors"][0]["abilities"] = []
        cad_evs = []
        for i in range(6):
            tv = 2.0 + 1.4 * i
            for _ in range(5):  # 5 arrows in one volley
                cad_evs.append({"t": tv, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 5000, "nominal": 5000,
                                "calc": {"hitType": 1, "attackPower": 5000, "power": 5000, "defense": 0, "effectiveDefense": 0, "base": 5000, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}})
                cad_evs.append({"t": tv + 0.03, "type": "dmg", "atkKey": 1, "vicKey": 3, "source": 0, "amount": 500, "nominal": 500,
                                "calc": {"hitType": 3, "attackPower": 5000, "power": 500, "defense": 0, "effectiveDefense": 0, "base": 500, "dealtMult": 1.0, "takenMult": 1.0, "residual": 1.0}})
        cad_battle["events"] = cad_evs
        tpl_cad = build_l2_template(cad_battle, cat, detect_battle_environment(cad_battle))
        u_cad = next(u for u in tpl_cad["units"] if u["name"] == "射手主C")
        dedup_cadence_ok = abs(u_cad["atkInterval"] - 1.4) < 0.05

        # Regression 26 (P0-B + P0-C): PvP Citadel alive-vanguard staircase (-30% x alive vans) + 割り振り round-robin (N=3, T=5 -> 2,2,1)
        wf_battle = copy.deepcopy(bar_battle)
        wf_battle["quest"] = 9999
        wf_battle["duration"] = 20.0
        wf_battle["events"] = []
        wf_battle["actors"] = [
            {
                "key": 1, "team": 1, "kind": "P", "name": "割り振り射手", "dealt": 50000, "taken": 0, "heal": 0,
                "profile": {
                    "unitId": 999, "position": 2, "job": "アーチャー", "tribeId": 1, "attrId": 1, "hitType": 1,
                    "live": {"maxLife": 100000, "power": 10000, "def": 100, "mdef": 100, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0},
                    "skills": [
                        {"id": 9910, "kind": "奥义", "name": "割り振りテスト", "firstCool": 1, "cool": 99, "duration": 20,
                         "desc": "20秒間、攻撃対象数+4（敵に割り振る）"},
                    ],
                },
                "abilities": [],
            },
            {
                "key": 10, "team": 1, "kind": "C", "name": "味方城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 2, "team": 2, "kind": "P", "name": "敵前衛A", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 1, "job": "ガード", "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 3, "team": 2, "kind": "P", "name": "敵前衛B", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 1, "job": "ガード", "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 20, "team": 2, "kind": "C", "name": "敵城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
        ]
        tpl_wf = build_l2_template(wf_battle, cat, detect_battle_environment(wf_battle))
        tpl_wf["arenaScale"] = 1.0
        tpl_wf["maxSec"] = 5.0  # OS fires at 4.0s (firstCool 1 + 3s auto wait); archer fires exactly 1 volley at ~4.2s
        u_wf = next(u for u in tpl_wf["units"] if u["name"] == "割り振り射手")
        u_wf["engageT"] = 4.2
        u_wf["atkAnimSec"] = 2.0
        u_wf["atkWaitSec"] = 2.0
        u_wf["atkInterval"] = 4.0
        tr_wf = _run_one_mc_trial(tpl_wf, 7, 0)
        d_van_a = 500000.0 - next(x for x in tr_wf["units"] if x["name"] == "敵前衛A")["hp"]
        d_van_b = 500000.0 - next(x for x in tr_wf["units"] if x["name"] == "敵前衛B")["hp"]
        d_cit_2v = 500000.0 - next(x for x in tr_wf["units"] if x["name"] == "敵城壁")["hp"]
        # N=3 (2 vans + 1 cit), T=5 -> (2, 2, 1): van A & B each take 2*10000=20000; cit takes 1*10000*(1-0.60)=4000!
        # Also test 3 alive vanguards -> citadel takes 1*10000*0.10 = 1000!
        wf_battle_3v = copy.deepcopy(wf_battle)
        wf_battle_3v["actors"].insert(4, {
            "key": 4, "team": 2, "kind": "P", "name": "敵前衛C", "dealt": 0, "taken": 0, "heal": 0,
            "profile": {"position": 1, "job": "ガード", "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
            "abilities": [],
        })
        tpl_wf3 = build_l2_template(wf_battle_3v, cat, detect_battle_environment(wf_battle_3v))
        tpl_wf3["arenaScale"] = 1.0
        tpl_wf3["maxSec"] = 5.0
        u_wf3 = next(u for u in tpl_wf3["units"] if u["name"] == "割り振り射手")
        u_wf3["engageT"] = 4.2
        u_wf3["atkAnimSec"] = 2.0
        u_wf3["atkWaitSec"] = 2.0
        u_wf3["atkInterval"] = 4.0
        tr_wf3 = _run_one_mc_trial(tpl_wf3, 7, 0)
        d_cit_3v = 500000.0 - next(x for x in tr_wf3["units"] if x["name"] == "敵城壁")["hp"]
        citadel_and_warifuri_ok = (
            abs(d_van_a - 19400.0) < 1.0
            and abs(d_van_b - 19400.0) < 1.0
            and abs(d_cit_2v - 3880.0) < 1.0
            and abs(d_cit_3v - 970.0) < 1.0
        )

        # Regression 27 (P1-A): T.O.W.E.R. type=1038 shortens OS CD on body hits ONLY (not barrier absorbs)
        tw_battle = copy.deepcopy(bar_battle)
        tw_battle["duration"] = 45.0
        tw_battle["actors"][0]["profile"]["position"] = 1
        tw_battle["actors"][0]["profile"]["live"]["maxLife"] = 500000
        tw_battle["actors"][0]["profile"]["skills"] = [
            {"id": 9920, "kind": "奥义", "name": "TOWER奥义", "firstCool": 40, "cool": 40, "duration": 10, "desc": "10秒間、物理防御力+50%"}
        ]
        tw_battle["actors"][0]["abilities"] = [
            {"slot": 6, "slotName": "特性", "id": 81, "name": "被弾CD短縮", "talents": [{"type": 1038, "timing": "BlockIgnoreHeal", "p": [5, 1, 0]}]},
        ]
        tw_battle["actors"][2]["profile"]["live"]["power"] = 1000
        tw_battle["actors"][2]["abilities"] = []
        tpl_tw_body = build_l2_template(tw_battle, cat, detect_battle_environment(tw_battle))
        tpl_tw_body["maxSec"] = 45.0
        u_tw_a = next(u for u in tpl_tw_body["units"] if u["name"] == "射手主C")
        u_tw_a["atkInterval"] = 999.0
        u_tw_f = next(u for u in tpl_tw_body["units"] if u["name"] == "重甲敵坦")
        u_tw_f["engageT"] = 1.0
        u_tw_f["atkAnimSec"] = 0.6
        u_tw_f["atkWaitSec"] = 0.4
        u_tw_f["atkInterval"] = 1.0
        tr_tw_body = _run_one_mc_trial(tpl_tw_body, 7, 0)
        os_t_body = next(x for x in tr_tw_body["units"] if x["name"] == "射手主C")["osCastTimes"][0]
        tpl_tw_shield = copy.deepcopy(tpl_tw_body)
        next(u for u in tpl_tw_shield["units"] if u["name"] == "射手主C")["startBarPct"] = 1.0  # 500k barrier absorbs all 1k hits!
        tr_tw_shield = _run_one_mc_trial(tpl_tw_shield, 7, 0)
        os_t_shield = next(x for x in tr_tw_shield["units"] if x["name"] == "射手主C")["osCastTimes"][0]
        tower_1038_ok = (os_t_body < os_t_shield - 10.0 and abs(os_t_shield - 43.0) < 0.5)

        # Regression 28 (P1-B + P1-C): シャーコット 1.3s OS windup timing race + team-wide frozen vulnerability aura (1.30x)
        wu_battle = copy.deepcopy(wf_battle)
        wu_battle["actors"] = [
            {
                "key": 1, "team": 1, "kind": "P", "name": "シャーコット役", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {
                    "position": 2, "job": "サポーター",
                    "live": {"maxLife": 100000, "power": 0, "def": 100, "mdef": 100, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0},
                    "skills": [
                        {"id": 9930, "kind": "奥义", "name": "永続耐久バリア", "firstCool": 3, "cool": 99, "duration": 0,
                         "desc": "前衛全ての最大耐久が永続で30%上昇し、最大耐久の30%分のバリアを付与"},
                    ],
                },
                "abilities": [],
            },
            {
                "key": 2, "team": 1, "kind": "P", "name": "モネモネ役", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {
                    "position": 2, "job": "サポーター",
                    "live": {"maxLife": 100000, "power": 0, "def": 100, "mdef": 100, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0},
                    "skills": [
                        {"id": 9931, "kind": "自动1", "name": "前衛耐久AS1", "firstCool": 7, "cool": 99, "duration": 10,
                         "desc": "10秒間、前衛全ての最大耐久+28%"},
                    ],
                },
                "abilities": [],
            },
            {
                "key": 3, "team": 1, "kind": "P", "name": "味方前衛", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 1, "job": "ガード", "live": {"maxLife": 100000, "power": 0, "def": 100, "mdef": 100, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 10, "team": 1, "kind": "C", "name": "味方城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 19, "team": 2, "kind": "P", "name": "敵ダミー前衛", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 1, "job": "ガード", "live": {"maxLife": 500000, "power": 0, "def": 100, "mdef": 100, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 20, "team": 2, "kind": "C", "name": "敵城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
        ]
        tpl_wu_fast = build_l2_template(wu_battle, cat, detect_battle_environment(wu_battle))
        tpl_wu_fast["maxSec"] = 10.0  # シャーコット OS casts at 6.0s -> lands at 7.3s; モネモネ AS1 casts at 7.0s -> BEFORE 7.3s!
        tr_wu_fast = _run_one_mc_trial(tpl_wu_fast, 7, 0)
        bar_fast = next(x for x in tr_wu_fast["units"] if x["name"] == "味方前衛")["barrier"]
        tpl_wu_slow = copy.deepcopy(tpl_wu_fast)
        next(u for u in tpl_wu_slow["units"] if u["name"] == "モネモネ役")["skills"][0]["firstCool"] = 8.4  # AFTER 7.3s!
        tr_wu_slow = _run_one_mc_trial(tpl_wu_slow, 7, 0)
        bar_slow = next(x for x in tr_wu_slow["units"] if x["name"] == "味方前衛")["barrier"]
        # Team-wide frozen vulnerability aura (ヒメリナ aura boosts teammate's hit on frozen foe by 1.30x)
        frz_battle = copy.deepcopy(wf_battle)
        frz_battle["actors"] = [
            {
                "key": 1, "team": 1, "kind": "P", "name": "味方アタッカー", "dealt": 10000, "taken": 0, "heal": 0,
                "profile": {"position": 1, "job": "ファイター", "live": {"maxLife": 100000, "power": 10000, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 2, "team": 1, "kind": "P", "name": "凍土オーラ役", "dealt": 1000, "taken": 0, "heal": 0,
                "profile": {"position": 2, "job": "アーチャー", "live": {"maxLife": 100000, "power": 100, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [
                    {"slot": 2, "slotName": "特性", "id": 9940, "name": "極北の永久凍土葬", "desc": "凍結状態の敵の被ダメージ+30%",
                     "talents": [{"type": 515, "p": [100, 150]}, {"type": 1006, "timing": "GiveTalent", "p": [-30]}]},
                ],
            },
            {
                "key": 10, "team": 1, "kind": "C", "name": "味方城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 3, "team": 2, "kind": "P", "name": "凍結的", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 1, "job": "ガード", "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 20, "team": 2, "kind": "C", "name": "敵城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
        ]
        tpl_fa_on = build_l2_template(frz_battle, cat, detect_battle_environment(frz_battle))
        tpl_fa_on["arenaScale"] = 1.0
        tpl_fa_on["maxSec"] = 4.0
        u_fa_h = next(u for u in tpl_fa_on["units"] if u["name"] == "凍土オーラ役")
        u_fa_h["engageT"] = 1.0
        u_fa_h["freezeOnHit"] = 1.0
        u_fa_h["atkAnimSec"] = 5.0
        u_fa_h["atkWaitSec"] = 5.0
        u_fa_h["atkInterval"] = 10.0
        u_fa_a = next(u for u in tpl_fa_on["units"] if u["name"] == "味方アタッカー")
        u_fa_a["engageT"] = 2.0
        u_fa_a["atkAnimSec"] = 5.0
        u_fa_a["atkWaitSec"] = 5.0
        u_fa_a["atkInterval"] = 10.0
        tr_fa_on = _run_one_mc_trial(tpl_fa_on, 7, 0)
        d_fa_on = next(x for x in tr_fa_on["units"] if x["name"] == "味方アタッカー")["dealt"]
        tpl_fa_off = copy.deepcopy(tpl_fa_on)
        next(u for u in tpl_fa_off["units"] if u["name"] == "凍土オーラ役")["teamFrzVuln"] = 1.0
        tr_fa_off = _run_one_mc_trial(tpl_fa_off, 7, 0)
        d_fa_off = next(x for x in tr_fa_off["units"] if x["name"] == "味方アタッカー")["dealt"]
        windup_and_frz_aura_ok = (
            abs(bar_fast - 100000.0 * 1.58 * 0.30) < 5.0
            and abs(bar_slow - 100000.0 * 1.30 * 0.30) < 5.0
            and abs(d_fa_on / max(1.0, d_fa_off) - 1.30) < 1e-4
        )

        # Regression 29 (P2-A + P2-B): L1 reversal-aware periodic heal (-120% full HP / -20% hurt) & barrierDps ignores dealtMult
        p2_battle = copy.deepcopy(aspd_sub_battle)
        p2_battle["duration"] = 10.0
        p2_battle["actors"][0]["profile"]["live"]["maxLife"] = 100000
        p2_battle["actors"][0]["profile"]["live"]["healRate"] = 100
        # Inject a 1.2x heal-reversal window covering t=3.5..7.5s while unit is at full HP (t=5s periodic heal hits reversal!)
        p2_battle["events"] = list(aspd_sub_battle["events"]) + [
            {"t": 4.0, "type": "heal", "atkKey": 2, "vicKey": 1, "amount": 1000, "nominal": 1000},
            {"t": 4.0, "type": "dmg", "friendly": True, "atkKey": 2, "vicKey": 1, "amount": 1200, "nominal": 1200, "comp2": "回复反噬"},
            {"t": 6.0, "type": "heal", "atkKey": 2, "vicKey": 1, "amount": 1000, "nominal": 1000},
            {"t": 6.0, "type": "dmg", "friendly": True, "atkKey": 2, "vicKey": 1, "amount": 1200, "nominal": 1200, "comp2": "回复反噬"},
        ]
        p2_uc = prepare_unit_l1_cache(p2_battle, p2_battle["actors"][0], cat)
        ev_p2_base = evaluate_loadout_l1(p2_uc, cat, Loadout(artifacts=[], engravings=[]))
        # Equip 色あせた光輪 (10070: every 5s heal 5% maxLife -> t=5s hits 1.2x reversal window at full HP -> +6000 rev taken!)
        ev_p2_per = evaluate_loadout_l1(p2_uc, cat, Loadout(artifacts=[10070], engravings=[]))
        ev_p2_flame = evaluate_loadout_l1(p2_uc, cat, Loadout(artifacts=[78], engravings=[]))     # 炎の剣 +12% dealtMult
        ev_p2_aspd = evaluate_loadout_l1(p2_uc, cat, Loadout(artifacts=[10030], engravings=[]))   # 時の砂時計 +25% ASPD
        rev_periodic_ok = (
            abs(p2_uc["revRatio"] - 1.2) < 1e-3
            # t=5s (inside rev window): +1200 heal gain, -6000 rev dmg -> +6000 expectedTaken & minHpPct dips 98.6%->93.8%
            # t=10s (outside rev window): +5000 heal gain -> recovers to 98.8% endHpPct
            and abs((ev_p2_per["expectedTaken"] - ev_p2_base["expectedTaken"]) - 6000.0) < 1.0
            and ev_p2_per["minHpPct"] < ev_p2_base["minHpPct"] - 4.0
            and abs(ev_p2_per["endHpPct"] - 98.8) < 0.2
        )
        barrier_dps_ok = (
            ev_p2_base["barrierDps"] > 0.0
            and abs(ev_p2_flame["barrierDps"] - ev_p2_base["barrierDps"]) < 1e-6  # +12% dealtMult must NOT change barrierDps!
            and ev_p2_flame["expectedDamage"] > ev_p2_base["expectedDamage"] * 1.10
            and ev_p2_aspd["barrierDps"] > ev_p2_base["barrierDps"] * 1.10       # +25% ASPD MUST increase barrierDps!
        )
        p2_rev_and_bar_dps_ok = rev_periodic_ok and barrier_dps_ok

        # Regression 30: Character Passive type=1038 first-OS-CD reduction stacks multiplicatively with gear -10%
        # (シャーコット firstCool=15s, passive [50,1,0]: 0x eng=7.5s, 1x eng=6.75s, 2x eng=6.0s)
        sh_battle = copy.deepcopy(wu_battle)
        sh_a = next(a for a in sh_battle["actors"] if a["name"] == "シャーコット役")
        sh_a["profile"]["skills"][0]["id"] = 902  # autoActivate=1 in synthetic over_skill.json
        sh_a["profile"]["skills"][0]["firstCool"] = 15
        sh_a["abilities"] = [
            {"slot": 5, "slotName": "被动", "id": 9950, "name": "狂乱の芳香破",
             "talents": [{"type": 1038, "timing": "Passive", "p": [50, 1, 0]}]},
        ]
        tpl_sh0 = build_l2_template(sh_battle, cat, detect_battle_environment(sh_battle))
        tpl_sh0["maxSec"] = 12.0
        os_t_sh0 = next(x for x in _run_one_mc_trial(tpl_sh0, 7, 0)["units"] if x["name"] == "シャーコット役")["osCastTimes"][0]
        tpl_sh1 = copy.deepcopy(tpl_sh0)
        next(u for u in tpl_sh1["units"] if u["name"] == "シャーコット役")["eff"]["os_first_cd_pct"] = 10.0
        os_t_sh1 = next(x for x in _run_one_mc_trial(tpl_sh1, 7, 0)["units"] if x["name"] == "シャーコット役")["osCastTimes"][0]
        tpl_sh2 = copy.deepcopy(tpl_sh0)
        next(u for u in tpl_sh2["units"] if u["name"] == "シャーコット役")["eff"]["os_first_cd_pct"] = 20.0
        os_t_sh2 = next(x for x in _run_one_mc_trial(tpl_sh2, 7, 0)["units"] if x["name"] == "シャーコット役")["osCastTimes"][0]
        os_timing_sh = _extract_os_timing_summary(sh_battle, cat)
        sh_ready_est = next(r["readyEstSec"] for r in os_timing_sh if r["unit"] == "シャーコット役")
        passive_1038_ok = (
            abs(sh_ready_est - 7.5) < 0.05
            and abs(os_t_sh0 - 7.6) <= 0.25
            and abs(os_t_sh1 - 6.8) <= 0.25
            and abs(os_t_sh2 - 6.0) <= 0.25
            and os_t_sh2 < os_t_sh1 < os_t_sh0
        )

        # Regression 31: Dynamic skill-driven heal reversal (ネフェスティス type=1094) rewards intact 6+12+6 chain
        # vs 2x -10% OS CD which cuts AS1 #2 short via StopAutoSkillForPassiveSkill and reduces total reversal damage!
        nef_battle = copy.deepcopy(wu_battle)
        nef_battle["actors"] = [
            {
                "key": 1, "team": 1, "kind": "P", "name": "ネフェ役", "dealt": 0, "taken": 0, "heal": 50000,
                "profile": {
                    "position": 2, "job": "ヒーラー",
                    "live": {"maxLife": 100000, "power": 6000, "def": 100, "mdef": 100, "atkSpeed": 150, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0},
                    "skills": [
                        {"id": 9960, "kind": "奥义", "name": "熱なき不浄炎の噴出", "firstCool": 25, "cool": 35, "duration": 12,
                         "desc": "発動時、城壁以外の敵と前衛全ての耐久を対象の現在攻撃力の300%分回復し、12秒間、回復と攻撃を行わなくなるが、3秒毎に対象の最大耐久の8%分回復する"},
                        {"id": 9961, "kind": "自动1", "name": "緑炎の生気吸収", "firstCool": 6, "cool": 8, "duration": 6,
                         "desc": "発動時、城壁以外の敵と前衛全ての耐久を対象の現在攻撃力の150%分回復し、6秒間、回復と攻撃を行わなくなるが、3秒毎に対象の最大耐久の6%分回復する"},
                    ],
                },
                "abilities": [
                    {"slot": 6, "slotName": "潜在", "id": 9962, "name": "ネフェスティス",
                     "talents": [{"type": 1094, "timing": "Block", "p": [120, 0, 0], "cond": "GiveTalent(1)"}]},
                ],
            },
            {
                "key": 10, "team": 1, "kind": "C", "name": "味方城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
            {
                "key": 2, "team": 2, "kind": "P", "name": "敵回復タンク", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 1, "job": "ガード", "live": {"maxLife": 1000000, "power": 0, "def": 100, "mdef": 100, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [
                    {"slot": 9, "slotName": "神器", "id": 10070, "level": 1, "name": "色あせた光輪"},
                ],
            },
            {
                "key": 20, "team": 2, "kind": "C", "name": "敵城壁", "dealt": 0, "taken": 0, "heal": 0,
                "profile": {"position": 3, "live": {"maxLife": 500000, "power": 0, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
                "abilities": [],
            },
        ]
        tpl_nef0 = build_l2_template(nef_battle, cat, detect_battle_environment(nef_battle))
        tpl_nef0["maxSec"] = 48.0  # covers full 6+12+6 first wave (20.8s..46.0s)
        u_nef0 = next(u for u in tpl_nef0["units"] if u["name"] == "ネフェ役")
        u_nef0["engageT"] = 1.0
        u_nef0["atkAnimSec"] = 0.8
        u_nef0["atkWaitSec"] = 0.333
        u_nef0["atkInterval"] = 1.133
        tr_nef0 = _run_one_mc_trial(tpl_nef0, 7, 0)
        rn0 = next(x for x in tr_nef0["units"] if x["name"] == "ネフェ役")
        foe_rev0 = next(x for x in tr_nef0["units"] if x["name"] == "敵回復タンク")["revLoss"]
        tpl_nef20 = copy.deepcopy(tpl_nef0)
        next(u for u in tpl_nef20["units"] if u["name"] == "ネフェ役")["eff"]["os_first_cd_pct"] = 20.0
        tr_nef20 = _run_one_mc_trial(tpl_nef20, 7, 0)
        rn20 = next(x for x in tr_nef20["units"] if x["name"] == "ネフェ役")
        foe_rev20 = next(x for x in tr_nef20["units"] if x["name"] == "敵回復タンク")["revLoss"]
        dynamic_rev_chain_ok = (
            rn0["as1CancelledByOs"] == 0
            and rn20["as1CancelledByOs"] >= 1
            and foe_rev0 > foe_rev20
        )

        # Regression 32: Net heal-reversal contribution strictly subtracts in-reversal landed heals (avoiding 6x inflation)
        rnet_battle = copy.deepcopy(syn_battle)
        rnet_battle["actors"].append({
            "key": 4, "team": 2, "kind": "P", "name": "敵ヒーラー", "dealt": 0, "taken": 0, "heal": 100000,
            "profile": {"position": 2, "job": "ヒーラー", "live": {"maxLife": 50000, "power": 5000, "def": 100, "mdef": 100, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "penetration": 0, "healRate": 100, "evasion": 0}},
            "abilities": [],
        })
        rnet_battle["events"] = [
            # Tick 1 (hurt target, ネフェスティス forced enemy heal logged as atkKey==vicKey=3): +100k heal, -120k rev -> +20k net drop!
            {"t": 10.0, "type": "heal", "atkKey": 3, "vicKey": 3, "amount": 100000, "nominal": 100000},
            {"t": 10.0, "type": "dmg", "friendly": True, "atkKey": None, "vicKey": 3, "amount": 120000, "nominal": 120000, "comp2": "回复反噬"},
            # Tick 2 (full-HP target, forced heal landed=0, nom=100k): +0 heal, -120k rev -> +120k net drop!
            {"t": 13.0, "type": "heal", "atkKey": 3, "vicKey": 3, "amount": 0, "nominal": 100000},
            {"t": 13.0, "type": "dmg", "friendly": True, "atkKey": None, "vicKey": 3, "amount": 120000, "nominal": 120000, "comp2": "回复反噬"},
            # Tick 3 (enemy healer 4 healing enemy tank 3 inside reversal): +50k heal, -60k rev -> +10k net drop + 50k denied healer!
            {"t": 15.0, "type": "heal", "atkKey": 4, "vicKey": 3, "amount": 50000, "nominal": 50000},
            {"t": 15.0, "type": "dmg", "friendly": True, "atkKey": None, "vicKey": 3, "amount": 60000, "nominal": 60000, "comp2": "回复反噬"},
        ]
        env_rnet = detect_battle_environment(rnet_battle)
        rn2 = env_rnet["healReversalNetByTeam"][2]
        # gross=300k, inRevHeal=150k (self/forced=100k, healer=50k), netHpDrop=150k (NOT 300k!)
        net_rev_contrib_ok = (
            abs(rn2["grossRevDmg"] - 300000.0) < 1.0
            and abs(rn2["inRevHealLanded"] - 150000.0) < 1.0
            and abs(rn2["netHpDrop"] - 150000.0) < 1.0
            and abs(rn2["selfOrForcedHealLanded"] - 100000.0) < 1.0
            and abs(rn2["selfOrForcedNetDrop"] - 140000.0) < 1.0
            and abs(rn2["healerHealLanded"] - 50000.0) < 1.0
            and abs(rn2["healerNetDrop"] - 10000.0) < 1.0
        )

        # 43. ク＝ルヴィ kit: passive 20068 dual -40% DR (0.60x Frozen & Petrified), AS1 5s cleanse/immunity, OS AoE + cast pause
        sp_k_as1 = _parse_skill_spec({
            "kind": "自动1", "name": "多次元結晶の終絶", "cool": 9, "firstCool": 5, "duration": 0,
            "desc": "発動時、前衛全ての石化と凍結状態を回復、5秒間無効化する効果を付与する 次回攻撃時のみ攻撃力+900%、3連続回復/攻撃を行う",
        }, 2, catalog=cat)
        sp_k_os = _parse_skill_spec({
            "kind": "奥义", "name": "首なき石塊の脈動", "cool": 25, "firstCool": 20, "duration": 0,
            "desc": "発動時、戦場の敵全てを高確率で8秒間石化または凍結もしくは両状態にし、石化と凍結状態の場合、8秒間被ダメージがそれぞれ40%増加する効果を付与する",
        }, 2, catalog=cat)
        # Verify enemy ク＝ルヴィ passive 20068 reduces incoming damage on frozen target (0.60x vs 1.0x)
        k_base_env = {
            "mode": "pvp", "isPvp": True, "healReversalActive": False, "healReversalRatio": 1.0,
            "healReversalWindows": [], "healReversalWindowsByTeam": {1: [], 2: []}, "medianNonCritResidual": 1.0,
        }
        def _mk_k_unit(key, nm, team, hp, pwr, frz_on_hit=0.0, team_frz_vuln=1.0, team_frz_dr=1.0, team_pet_dr=1.0, skills=None):
            return {
                "key": key, "name": nm, "team": team, "kind": "P", "pos": 1 if pwr > 5000 else 2,
                "hitType": 1, "isHealer": (pwr <= 5000), "maxLife": hp, "power": pwr, "atkRateBase": pwr,
                "osAtkPct": 0.0, "def": 0.0, "mdef": 0.0, "critRate": 0.0, "critRateNoCap": 0.0,
                "critLimit": 50.0, "critMult": 1.5, "penMult": 1.0, "atkSpeed": 150.0,
                "inbattleAspdBase": 0.0, "healRateMult": 1.0, "evaProb": 0.0,
                "eff": {"os_first_cd_pct": 0.0, "periodic_heals": []}, "engageT": 0.2,
                "atkInterval": 1.0, "atkAnimSec": 0.67, "atkWaitSec": 0.33, "normMult": 1.0,
                "skills": list(skills or []), "osDelaySec": 0.0, "osFirstCastSec": None,
                "freezeOnHit": frz_on_hit, "execOnHit": 0.0, "subBase": 0.0, "subOs": 0.0,
                "hitOsCdRedSec": 0.0, "passiveOsFirstCdMult": 1.0,
                "teamFrzVuln": team_frz_vuln, "teamFrzDR": team_frz_dr, "teamPetDR": team_pet_dr,
                "revAuraRatio": 0.0, "revives": [], "dPhys": 1.0, "dMag": 1.0, "dAll": 1.0,
                "dHp80": 1.0, "dFrz": 1.0, "dBlk": 1.0, "tPhys": 1.0, "tMag": 1.0, "tAll": 1.0,
                "tHp50": 1.0, "tHp20": 1.0, "osInvuln": False, "penCopies": 0, "as1Crit3s": 0.0,
                "osCrit3s": 0.0, "osAspd5s": 0.0, "osTeamAspd10s": 0.0, "resBonus": 0.0,
                "comebackSec": 24.0, "startBarPct": 0.0,
            }
        tpl_no_k = {
            "units": [
                _mk_k_unit(1, "FreezeDPS", 1, 5_000_000.0, 20_000.0, frz_on_hit=0.95, team_frz_vuln=1.30),
                _mk_k_unit(2, "EnemyTank", 2, 5_000_000.0, 1_000.0),
            ],
            "maxSec": 20.0, "env": k_base_env, "arenaScale": 1.0,
        }
        tpl_with_k = {
            "units": [
                _mk_k_unit(1, "FreezeDPS", 1, 5_000_000.0, 20_000.0, frz_on_hit=0.95, team_frz_vuln=1.30),
                _mk_k_unit(2, "EnemyTank", 2, 5_000_000.0, 1_000.0),
                _mk_k_unit(3, "EnemyKuruvi", 2, 500_000.0, 100.0, team_frz_dr=0.60, team_pet_dr=0.60, skills=[sp_k_as1]),
            ],
            "maxSec": 20.0, "env": k_base_env, "arenaScale": 1.0,
        }
        r_nok = next(u["dealt"] for u in _run_one_mc_trial(tpl_no_k, 17, 0)["units"] if u["name"] == "FreezeDPS")
        r_wk = next(u["dealt"] for u in _run_one_mc_trial(tpl_with_k, 17, 0)["units"] if u["name"] == "FreezeDPS")
        kuruvi_kit_ok = (
            abs(sp_k_as1["cleanseFrzPetSec"] - 5.0) < 1e-6
            and abs(sp_k_os["aoeFrzPetDur"] - 8.0) < 1e-6
            and abs(sp_k_os["aoeFrzPetVuln"] - 0.40) < 1e-6
            and sp_k_os["castPauseSec"] >= 3.0
            and r_wk < r_nok * 0.85
        )

        # Regression 44: In-battle %HP artifacts dilute additively in PvP 9.0x pool (matches real 1207-009 vs 013)
        # Regression 45: 水神クタアト (ID 63) team-wide Water (+10% HP/ATK) aura transfers when carried by non-Water ally
        hp_aura_battle = {
            "version": "1.7.67", "quest": 9999, "duration": 30.0,
            "actors": [
                {
                    "key": 1, "name": "水主坦", "team": 1, "kind": "P", "summon": False,
                    "dealt": 0, "taken": 100000, "hit": 0, "hpPct": [1000] * 30,
                    "profile": {
                        "position": 1, "attrId": 3, "hitType": 1,
                        "base": {"life": 60031, "power": 5000, "def": 1000, "mdef": 1000, "atkSpeed": 150, "critDmg": 150},
                        "live": {"maxLife": 1242641, "power": 11000, "def": 1000, "mdef": 1000, "critRate": 0, "critDmg": 150, "penetration": 0, "atkSpeed": 150, "healRate": 110, "evasion": 30},
                    },
                    "abilities": [
                        {"slot": 9, "slotName": "神器", "id": 10050, "level": 1, "name": "黄金の蜂蜜酒"},
                        {"slot": 9, "slotName": "神器", "id": 63, "level": 1, "name": "水神クタアト"},
                        {"slot": 10, "slotName": "刻印", "id": 6, "level": 5, "name": "【活力】の刻印", "talents": [{"timing": "Status", "type": 1, "p": [30, 0, 0]}]},
                    ],
                },
                {
                    "key": 2, "name": "水射手", "team": 1, "kind": "P", "summon": False,
                    "dealt": 500000, "taken": 0, "hit": 10, "hpPct": [1000] * 30,
                    "profile": {
                        "position": 2, "attrId": 3, "hitType": 1,
                        "base": {"life": 5775, "power": 2383, "def": 280, "mdef": 170, "atkSpeed": 227, "critDmg": 150},
                        "live": {"maxLife": 96153, "power": 12279, "def": 280, "mdef": 170, "critRate": 40, "critDmg": 185, "penetration": 0, "atkSpeed": 454, "healRate": 100, "evasion": 0},
                    },
                    "abilities": [
                        {"slot": 9, "slotName": "神器", "id": 10120, "level": 1, "name": "バルザイの偃月刀"},
                        {"slot": 9, "slotName": "神器", "id": 10010, "level": 1, "name": "帝国騎士の手甲"},
                        {"slot": 10, "slotName": "刻印", "id": 6, "level": 5, "name": "【活力】の刻印", "talents": [{"timing": "Status", "type": 1, "p": [30, 0, 0]}]},
                    ],
                },
                {
                    "key": 3, "name": "火辅助", "team": 1, "kind": "P", "summon": False,
                    "dealt": 0, "taken": 0, "hit": 0, "hpPct": [1000] * 30,
                    "profile": {
                        "position": 2, "attrId": 2, "hitType": 2,
                        "base": {"life": 7132, "power": 1940, "def": 275, "mdef": 224, "atkSpeed": 162, "critDmg": 150},
                        "live": {"maxLife": 77025, "power": 7060, "def": 275, "mdef": 224, "critRate": 0, "critDmg": 150, "penetration": 0, "atkSpeed": 194, "healRate": 110, "evasion": 0},
                    },
                    "abilities": [
                        {"slot": 9, "slotName": "神器", "id": 10050, "level": 1, "name": "黄金の蜂蜜酒"},
                        {"slot": 9, "slotName": "神器", "id": 10030, "level": 1, "name": "時の砂時計"},
                        {"slot": 10, "slotName": "刻印", "id": 6, "level": 5, "name": "【活力】の刻印", "talents": [{"timing": "Status", "type": 1, "p": [30, 0, 0]}]},
                    ],
                },
            ],
            "events": [],
        }
        uc_arch = prepare_unit_l1_cache(hp_aura_battle, hp_aura_battle["actors"][1], cat)
        uc_tank = prepare_unit_l1_cache(hp_aura_battle, hp_aura_battle["actors"][0], cat)
        uc_fire = prepare_unit_l1_cache(hp_aura_battle, hp_aura_battle["actors"][2], cat)
        # Water archer equips 黄金の蜂蜜酒 x2 (+40% in-battle HP on 1.85x pool -> 2.25/1.85 = +21.62%, ~116,943 NOT 134,614)
        l_arch_mead2 = Loadout(artifacts=[10050, 10050], engravings=uc_arch["loadout0"].engravings)
        st_arch_mead2 = rebuild_stats(uc_arch["chassis"], cat, l_arch_mead2)
        # Main engraving 【活力】(+30%) -> 【破壊】(0% HP) still multiplies panel HP by 1/1.3
        l_arch_no_vit = Loadout(artifacts=[10120, 10010], engravings=[{"id": 1, "level": 5, "mutates": []}])
        st_arch_no_vit = rebuild_stats(uc_arch["chassis"], cat, l_arch_no_vit)
        additive_hp_pool_ok = (
            abs(uc_arch["chassis"]["implicit_inb_hp_pct"] - 75.0) < 0.2
            and abs(st_arch_mead2["maxLife"] - 116943.0) < 25.0
            and abs(st_arch_no_vit["maxLife"] - (96153.0 / 1.3)) < 25.0
        )
        # Transfer 水神クタアト from Water tank -> Fire support (keeping 時の砂時計 on Fire support)
        l_tank_swap = Loadout(artifacts=[10050, 10070], engravings=uc_tank["loadout0"].engravings)
        l_fire_swap = Loadout(artifacts=[63, 10030], engravings=uc_fire["loadout0"].engravings)
        team_after_transfer = {"水主坦": l_tank_swap, "水射手": uc_arch["loadout0"], "火辅助": l_fire_swap}
        st_tank_transfer = rebuild_stats(
            uc_tank["chassis"], cat, l_tank_swap,
            other_team_aura=_other_team_water_aura(team_after_transfer, "水主坦", cat),
        )
        st_arch_transfer = rebuild_stats(
            uc_arch["chassis"], cat, uc_arch["loadout0"],
            other_team_aura=_other_team_water_aura(team_after_transfer, "水射手", cat),
        )
        st_fire_transfer = rebuild_stats(
            uc_fire["chassis"], cat, l_fire_swap,
            other_team_aura=_other_team_water_aura(team_after_transfer, "火辅助", cat),
        )
        # Drop 水神クタアト completely from team -> both Water allies lose 10% in-battle HP & ATK
        no_aura = {"water_hp_pct": 0.0, "water_atk_pct": 0.0}
        st_tank_noaura = rebuild_stats(uc_tank["chassis"], cat, l_tank_swap, other_team_aura=no_aura)
        st_arch_noaura = rebuild_stats(uc_arch["chassis"], cat, uc_arch["loadout0"], other_team_aura=no_aura)
        water_aura_transfer_ok = (
            abs(st_tank_transfer["maxLife"] - 1242641.0) < 25.0
            and abs(st_tank_transfer["atkBase"] - uc_tank["chassis"]["live0"]["atkBase"]) < 1.0
            and abs(st_arch_transfer["maxLife"] - 96153.0) < 25.0
            and abs(st_fire_transfer["maxLife"] - (77025.0 / 1.2)) < 25.0
            and abs(st_tank_noaura["maxLife"] - (1242641.0 * 2.20 / 2.30)) < 50.0
            and abs(st_arch_noaura["maxLife"] - (96153.0 * 1.75 / 1.85)) < 25.0
            and st_tank_noaura["atkBase"] < st_tank_transfer["atkBase"] * 0.95
        )

        # Regression 46: Layer A4 canceling residuals (teamErr=+4.9% but carry +69.1% -> BLOCK uncalibrated)
        bt_cancel = {
            "teamRelErrorPct": 4.9,
            "unitWapePct": 28.6,
            "unitsInP10P90": 2,
            "unitsCompared": 3,
            "observedResult": "win",
            "observedResultLabel": "胜",
            "simWinRate": 0.40,
            "observedDurationSec": 90.0,
            "simDurationSec": 98.0,
            "durationErrorSec": 8.0,
            "units": [
                {"unit": "ブラヴァ", "modelledDamage": True, "observedDealt": 8427000.0, "simMeanDealt": 7228000.0, "relErrorPct": -14.2, "inP10P90": True},
                {"unit": "ヒメリナ・ラリッサ", "modelledDamage": True, "observedDealt": 3075000.0, "simMeanDealt": 5201000.0, "relErrorPct": 69.1, "inP10P90": False},
                {"unit": "レヴナント", "modelledDamage": True, "observedDealt": 639000.0, "simMeanDealt": 486000.0, "relErrorPct": -24.0, "inP10P90": True},
            ],
        }
        cal_cancel = _evaluate_l2_calibration({"mode": "pvp"}, {"winRate": 0.40}, bt_cancel)
        cancel_codes = {d.code for d in (cal_cancel.get("_diagItems") or [])}
        l2_cal_cancel_ok = (
            cal_cancel.get("status") == "uncalibrated"
            and cal_cancel.get("calibrated") is False
            and "L2_CARRY_RESIDUAL_BLOCK" in cancel_codes
        )

        # Regression 47: Layer A2 kit coverage noise suppression (INFO at WAPE=8% vs BLOCK at WAPE=38%)
        cov_battle = {
            "version": "1.7.67", "quest": 9999, "duration": 60.0,
            "actors": [
                {
                    "key": 1, "name": "未知强敌", "team": 2, "kind": "P", "summon": False,
                    "dealt": 500000, "taken": 500000,
                    "profile": {
                        "position": 1, "skills": [
                            {"id": 99901, "kind": "奥义", "name": "绝对无敌", "desc": "10秒間、味方全体が無敵状態になり、被ダメージ-50%"}
                        ]
                    },
                    "abilities": [
                        {"slot": 2, "slotName": "特性", "id": 99902, "name": "未知免伤", "desc": "凍結・石化状態の敵からのダメージ軽減", "talents": [{"type": 1061, "p": [50]}]}
                    ],
                }
            ],
            "skillTimeline": {"rows": [{"unit": "未知强敌", "skill": "绝对无敌", "kind": "奥义", "n": 2, "t": [15.0, 45.0]}]},
        }
        cov_tight = audit_kit_coverage(cov_battle, {"status": "ok", "metrics": {"wapePct": 8.0, "maxCarryAbsRelErrPct": 10.0}}, catalog=cat)
        cov_bad = audit_kit_coverage(cov_battle, {"status": "uncalibrated", "metrics": {"wapePct": 38.0, "maxCarryAbsRelErrPct": 50.0}}, catalog=cat)
        kit_cov_noise_ok = (
            len(cov_tight) == 1 and cov_tight[0].severity == "INFO"
            and len(cov_bad) == 1 and cov_bad[0].severity == "BLOCK"
        )

        # Regression 48: Layer A5 + Layer C tactical timing guardrail (support removing 時の砂時計 -> CONFIRM_REQUIRED)
        tac_battle = {
            "version": "1.7.67", "quest": 9999, "duration": 30.0,
            "actors": [
                {
                    "key": 1, "name": "ネフェスティス", "team": 1, "kind": "P", "summon": False,
                    "dealt": 10000, "taken": 0,
                    "profile": {"position": 2, "skills": [{"id": 1, "kind": "自动1", "name": "反転", "desc": "回復反転を付与"}]},
                    "abilities": [{"slot": 9, "slotName": "神器", "id": 10030, "name": "時の砂時計"}],
                },
                {"key": 2, "name": "主力输出", "team": 1, "kind": "P", "summon": False, "dealt": 2000000, "taken": 0, "profile": {"position": 1}, "abilities": []},
                {"key": 3, "name": "ネフェスティス", "team": 2, "kind": "P", "summon": False, "dealt": 10000, "taken": 0, "profile": {"position": 2}, "abilities": []},
            ],
        }
        tac_opts = [{
            "unit": "ネフェスティス",
            "currentLoadout": Loadout(artifacts=[10050, 10030], engravings=[]),
            "topCandidates": [{"loadout": Loadout(artifacts=[10050, 10050], engravings=[])}],
        }]
        tac_diags, tac_map = audit_tactical_intent_guardrail(tac_opts, tac_battle, cat)
        tac_sum = _summarize_diagnostics(tac_diags)
        _gate_recommendations(tac_opts, tac_sum, cand_diag_map=tac_map)
        tac_cand = tac_opts[0]["topCandidates"][0]
        tactical_guardrail_ok = (
            tac_sum["overallStatus"] == "CONFIRM_NEEDED"
            and tac_cand.get("confidence") == "CONFIRM_REQUIRED"
            and "TACTICAL_TIMING_RISK" in (tac_cand.get("diagnosticCodes") or [])
            and bool(tac_cand.get("confirmationPrompt"))
        )

        # Regression 49: Layer A3 calc residual bias & unexplained takenMult step-drop
        calc_battle = {
            "version": "1.7.67", "quest": 9999, "duration": 20.0,
            "actors": [
                {"key": 1, "name": "我方C", "team": 1, "kind": "P", "summon": False},
                {"key": 2, "name": "敌方坦", "team": 2, "kind": "P", "summon": False},
            ],
            "events": [
                {"t": float(i), "type": "dmg", "atkKey": 1, "vicKey": 2, "amount": 10000, "nominal": 10000,
                 "calc": {"effectId": 101, "theory": 12500, "takenMult": 1.0 if i < 6 else 0.6, "fold": []}}
                for i in range(1, 11)
            ],
        }
        calc_diags = audit_calc_residuals(calc_battle)
        calc_codes = {d.code for d in calc_diags}
        calc_audit_ok = ("CALC_FORMULA_BIAS" in calc_codes and "UNEXPLAINED_TAKEN_MULT_DROP" in calc_codes)

        # Regression 50 (P1.5 Bug 1): healReversalNetByTeam uses real key 'netHpDrop' (298.1w vs 300.3w -> 0 WARN)
        rev_env_ok = {"mode": "pvp", "healReversalActive": True, "healReversalNetByTeam": {2: {"netHpDrop": 2981000.0}}}
        rev_mc_ok = {"winRate": 0.90, "simEnemyNetRevDmg": 3003000.0, "unitStats": []}
        rev_bt_ok = {
            "teamRelErrorPct": -2.2, "unitWapePct": 5.4, "unitsInP10P90": 3, "unitsCompared": 3,
            "observedResult": "win", "observedResultLabel": "胜", "simWinRate": 0.90,
            "observedDurationSec": 37.0, "simDurationSec": 36.1, "durationErrorSec": -0.9,
            "units": [{"unit": "ブラヴァ", "modelledDamage": True, "observedDealt": 4000000.0, "simMeanDealt": 3900000.0, "relErrorPct": -2.5, "inP10P90": True}],
        }
        cal_rev_clean = _evaluate_l2_calibration(rev_env_ok, rev_mc_ok, rev_bt_ok, export_data={"actors": []})
        p15_rev_key_ok = (
            cal_rev_clean.get("status") == "ok"
            and not any(d.code == "L2_MECHANIC_MISMATCH" for d in (cal_rev_clean.get("_diagItems") or []))
        )

        # Regression 51 (P1.5 Bugs 2 & 3): scope=="recommendation" no leak + unit BLOCK does not invert sibling unit Top 1/2 vs Top 3
        g_opts = [
            {
                "unit": "ブラヴァ",
                "topCandidates": [
                    {"loadout": Loadout(artifacts=[10110, 10110]), "l2WinRate": 0.85},
                    {"loadout": Loadout(artifacts=[10110, 10030]), "l2WinRate": 0.90},
                ],
            },
            {
                "unit": "レヴナント",
                "topCandidates": [
                    {"loadout": Loadout(artifacts=[10050, 10050]), "l2WinRate": 0.90},
                    {"loadout": Loadout(artifacts=[10050, 10070])},
                ],
            },
        ]
        g_tac_item = DiagnosticItem(
            code="TACTICAL_TIMING_RISK", severity="WARN", layer="A_TACTICAL", scope="recommendation",
            target="ブラヴァ / 時の砂時計", title="拆沙漏待确认", evidence={}, suspectedCause="时序", userAction="确认",
            affectedUnits=["ブラヴァ"],
        )
        g_other_block = DiagnosticItem(
            code="L2_CARRY_RESIDUAL_BLOCK", severity="BLOCK", layer="A_L2_CAL", scope="unit",
            target="ヒメリナ・ラリッサ", title="主力残差高", evidence={}, suspectedCause="残差", userAction="核查",
            affectedUnits=["ヒメリナ・ラリッサ"],
        )
        g_sum = _summarize_diagnostics([g_tac_item, g_other_block])
        _gate_recommendations(g_opts, g_sum, cand_diag_map={("ブラヴァ", 0): [g_tac_item]})
        p15_gating_ok = (
            "TACTICAL_TIMING_RISK" in g_opts[0]["topCandidates"][0]["diagnosticCodes"]
            and "TACTICAL_TIMING_RISK" not in g_opts[0]["topCandidates"][1]["diagnosticCodes"]
            and g_opts[1]["topCandidates"][0]["confidence"] == "CONFIRM_REQUIRED"
            and "L2_UNCALIBRATED" in g_opts[1]["topCandidates"][0]["diagnosticCodes"]
            and g_opts[1]["topCandidates"][1]["confidence"] == "HIGH"
        )

        # 52. P2-1: [闇惑]モネモネ (AB 88) 4% HP->ATK + 100% DEF/MDEF->ATK cross-teammate dynamic aura
        monemone_act = {
            "key": 91, "name": "[闇惑]モネモネ", "team": 1, "kind": "P",
            "profile": {"unitId": 88, "position": 2, "attrId": 2, "hitType": 2},
            "abilities": [{
                "slot": 2, "slotName": "特性", "id": 88, "name": "闇惑の魔眼",
                "talents": [
                    {"type": 8, "timing": "Passive", "cond": "GiveTalent(1)", "p": [4, 0, 51]},
                    {"type": 8, "timing": "Passive", "cond": "GiveTalent(1)", "p": [100, 0, 53]},
                    {"type": 8, "timing": "Passive", "cond": "GiveTalent(1)", "p": [100, 0, 54]},
                ],
            }],
        }
        tower_m_act = {
            "key": 92, "name": "T.O.W.E.R.typeR", "team": 1, "kind": "P",
            "profile": {
                "unitId": 81, "position": 1, "attrId": 3, "hitType": 1,
                "base": {"life": 60000, "power": 15000, "def": 1000, "mdef": 800, "atkSpeed": 100, "critRate": 0, "critDmg": 150},
                "live": {"maxLife": 1242641, "power": 15000 + int(1242641 * 0.04) + 1000 + 800, "def": 1000, "mdef": 800, "atkSpeed": 100, "critRate": 0, "critRateNoCap": 0, "critDmg": 150, "healRate": 100, "evasion": 0},
            },
            "abilities": [],
        }
        m_aura = _other_team_water_aura({}, "T.O.W.E.R.typeR", cat, team_actors=[monemone_act, tower_m_act])
        lo_m_hp = Loadout(artifacts=[10050, 10050], engravings=[{"id": 6, "level": 5, "mutates": []}])
        lo_m_nohp = Loadout(artifacts=[10120, 10010], engravings=[{"id": 6, "level": 5, "mutates": []}])
        ch_tm = extract_unit_chassis(tower_m_act, cat, lo_m_hp, mode_hp_scale=9.0, other_team_aura=m_aura)
        st_tm_id = rebuild_stats(ch_tm, cat, lo_m_hp, other_team_aura=m_aura)
        st_tm_sw = rebuild_stats(ch_tm, cat, lo_m_nohp, other_team_aura=m_aura)
        d_hp_tm = st_tm_sw["maxLife"] - st_tm_id["maxLife"]
        d_atk_tm = st_tm_sw["power"] - st_tm_id["power"]
        p2_monemone_ok = (
            abs(m_aura.get("hp_to_atk_pct", 0.0) - 4.0) < 1e-6
            and abs(st_tm_id["power"] - tower_m_act["profile"]["live"]["power"]) < 0.01
            and d_hp_tm < -100000.0
            and abs(d_atk_tm - d_hp_tm * 0.04) < 1.0
        )

        # 53. P2-2: ブラヴァ AB 97 (ポリポイド 50% power-split) registry + calc audit exemption + L2 elemental 2.0x
        reg_p2 = get_modeled_registry()
        brava_exp = {
            "quest": 9999, "duration": 20.0,
            "actors": [
                {"key": 1, "name": "ヒメリナ", "team": 1, "kind": "P", "profile": {"unitId": 98, "attrId": 3, "hitType": 1}},
                {"key": 2, "name": "ブラヴァ", "team": 2, "kind": "P", "profile": {"unitId": 97, "attrId": 5, "hitType": 1}},
                {"key": 3, "name": "ポリポイド", "team": 2, "kind": "P", "summon": True, "profile": {"unitId": 30097, "attrId": 5}},
            ],
            "events": [
                {
                    "t": float(i), "type": "dmg", "atkKey": 1, "vicKey": 2,
                    "amount": 9000, "nominal": 9000, "crit": False,
                    "calc": {"hitType": 1, "attackPower": 20000, "defense": 1000, "effectiveDefense": 1000, "base": 19000, "dealtMult": 1.0, "takenMult": 1.0},
                }
                for i in range(1, 15)
            ],
        }
        brava_calc_diags = audit_calc_residuals(brava_exp)
        p2_brava_polypoid_ok = (
            97 in reg_p2["abilityIds"]
            and 88 in reg_p2["abilityIds"]
            and 101 in reg_p2["abilityIds"]
            and not any(d.code == "CALC_FORMULA_BIAS" for d in brava_calc_diags)
            and abs(_attr_advantage_mult(5, 3) - 2.0) < 1e-6
            and abs(_attr_advantage_mult(3, 5) - 1.0) < 1e-6
            and abs(_attr_advantage_mult(2, 4) - 2.0) < 1e-6
        )

        # 54. P2-3: T.O.W.E.R.typeR OS《電脳掌都》 & [護霜]フィロス OS《聖夜の氷華》 parsing & kit coverage
        tower_os_desc = "効果時間無限、最大耐久+150%、スタン・狂気を無効化し、10秒毎にオートスキル1の効果が発動する"
        firos_os_desc = "範囲内の敵に現在攻撃力の700%分の物理ダメージを与え、高確率で5秒間凍結・停止状態にする。自身に最大耐久+90%、攻撃力+300%の効果を15秒間付与"
        sp_tower_os = _parse_skill_spec({
            "kind": "奥义", "name": "電脳掌都", "firstCool": 10.0, "cool": 30.0, "duration": 9999.0,
            "desc": tower_os_desc,
        }, 1)
        sp_firos_os = _parse_skill_spec({
            "kind": "奥义", "name": "聖夜の氷華", "firstCool": 15.0, "cool": 35.0, "duration": 0.0,
            "desc": firos_os_desc,
        }, 1)
        p2_tower_firos_ok = (
            sp_tower_os.get("immuneStunMadness") is True
            and abs(sp_tower_os.get("periodicAs1Sec", 0.0) - 10.0) < 1e-6
            and len(_skill_unmodeled_mechanisms({"kind": "奥义", "name": "電脳掌都", "desc": tower_os_desc}, 1)) == 0
            and abs(sp_firos_os.get("instantDmgMult", 0.0) - 7.0) < 1e-6
            and sp_firos_os.get("freezeStopChance", 0.0) > 0.0
            and abs(sp_firos_os.get("buffDur", 0.0) - 15.0) < 1e-6
            and len(_skill_unmodeled_mechanisms({"kind": "奥义", "name": "聖夜の氷華", "desc": firos_os_desc}, 1)) == 0
        )

        # 55. P2-4: profile.liveStart clean battle-start snapshot preferred over polluted battle-end profile.live
        ls_actor = {
            "key": 95, "name": "ヒメリナ・ラリッサ", "team": 1, "kind": "P",
            "profile": {
                "unitId": 98, "position": 2, "attrId": 3, "hitType": 1,
                "base": {"life": 50000, "power": 12000, "def": 500, "mdef": 500, "atkSpeed": 120, "critRate": 10, "critDmg": 150},
                "live": {"maxLife": 450000, "power": 500000, "def": 500, "mdef": 500, "atkSpeed": 360, "critRate": 10, "critRateNoCap": 10, "critDmg": 150, "healRate": 100, "evasion": 0},
                "liveStart": {"t": 0.55, "maxLife": 450000, "power": 24000, "def": 500, "mdef": 500, "atkSpeed": 180, "critRate": 10, "critRateNoCap": 10, "critDmg": 150, "healRate": 100, "evasion": 0},
            },
            "abilities": [],
        }
        ch_ls = extract_unit_chassis(ls_actor, cat, Loadout(), mode_hp_scale=9.0)
        ls_fallback_actor = copy.deepcopy(ls_actor)
        del ls_fallback_actor["profile"]["liveStart"]
        ch_ls_fb = extract_unit_chassis(ls_fallback_actor, cat, Loadout(), mode_hp_scale=9.0)
        p2_livestart_ok = (
            ch_ls.get("liveSource") == "liveStart"
            and abs(ch_ls["live0"]["power"] - 24000.0) < 0.01
            and abs(ch_ls["live0"]["atkSpeed"] - 180.0) < 0.01
            and ch_ls_fb.get("liveSource") == "live"
            and abs(ch_ls_fb["live0"]["power"] - 500000.0) < 0.01
        )

        # 56. P3-0: Minor-1/2/3 & Nit-1/4 guards (usedEmpTm no double teamAllDR, Polypoid crit exemption, dynamic freezeDur, strict Monemone GC fallback)
        brava_crit_exp = {
            "quest": 9999, "duration": 20.0,
            "actors": [
                {"key": 1, "name": "ヒメリナ", "team": 1, "kind": "P", "profile": {"unitId": 98, "attrId": 3, "hitType": 1}},
                {"key": 2, "name": "ブラヴァ", "team": 2, "kind": "P", "profile": {"unitId": 97, "attrId": 5, "hitType": 1}},
                {"key": 3, "name": "ポリポイド", "team": 2, "kind": "P", "summon": True, "profile": {"unitId": 30097, "attrId": 5}},
            ],
            "events": [
                {
                    "t": float(i), "type": "dmg", "atkKey": 1, "vicKey": 2,
                    "amount": 16650, "nominal": 16650, "crit": True,
                    "calc": {"hitType": 1, "attackPower": 20000, "defense": 1000, "effectiveDefense": 1000, "base": 19000, "dealtMult": 1.0, "takenMult": 1.0, "critDamageRate": 185.0},
                }
                for i in range(1, 15)
            ],
        }
        other_mone = {"key": 99, "name": "モネモネ", "team": 1, "kind": "P", "profile": {"unitId": 999}, "abilities": []}
        other_mone_aura = _extract_team_stat_conv_aura([other_mone])
        # Build tiny synthetic export with GC'd enemy (abilities=[]) + ally シャーコット (unitId=30, teamAllDR=0.85)
        emp_exp = {
            "quest": 1001, "duration": 10.0,
            "actors": [
                {
                    "key": 1, "name": "Attacker", "team": 1, "kind": "P", "dealt": 50000, "taken": 0, "heal": 0,
                    "profile": {
                        "unitId": 1001, "position": 2, "attrId": 1, "hitType": 1,
                        "base": {"life": 100000, "power": 11000, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150},
                        "live": {"maxLife": 100000, "power": 11000, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critRateNoCap": 0, "critDmg": 150, "healRate": 100, "evasion": 0},
                        "skills": [],
                    },
                    "abilities": [],
                },
                {
                    "key": 2, "name": "EmpEnemy", "team": 2, "kind": "P", "dealt": 0, "taken": 50000, "heal": 0,
                    "profile": {
                        "unitId": 1002, "position": 1, "attrId": 1, "hitType": 1,
                        "base": {"life": 500000, "power": 100, "def": 1000, "mdef": 1000, "atkSpeed": 100, "critRate": 0, "critDmg": 150},
                        "live": {"maxLife": 500000, "power": 100, "def": 1000, "mdef": 1000, "atkSpeed": 100, "critRate": 0, "critRateNoCap": 0, "critDmg": 150, "healRate": 100, "evasion": 0},
                        "skills": [],
                    },
                    "abilities": [],
                },
                {
                    "key": 3, "name": "シャーコット", "team": 2, "kind": "P", "dealt": 0, "taken": 0, "heal": 0,
                    "profile": {
                        "unitId": 30, "position": 2, "attrId": 3, "hitType": 2,
                        "base": {"life": 500000, "power": 100, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critDmg": 150},
                        "live": {"maxLife": 500000, "power": 100, "def": 0, "mdef": 0, "atkSpeed": 100, "critRate": 0, "critRateNoCap": 0, "critDmg": 150, "healRate": 100, "evasion": 0},
                        "skills": [],
                    },
                    "abilities": [],
                },
            ],
            "events": [
                {"t": float(i), "type": "dmg", "atkKey": 1, "vicKey": 2, "amount": 8500, "nominal": 8500, "crit": False,
                 "calc": {"hitType": 1, "attackPower": 11000, "defense": 1000, "effectiveDefense": 1000, "base": 10000, "dealtMult": 1.0, "takenMult": 0.85}}
                for i in range(1, 6)
            ],
        }
        tpl_emp_true = build_l2_template(emp_exp, cat, detect_battle_environment(emp_exp))
        tpl_emp_true["maxSec"] = 6.0
        tpl_emp_false = copy.deepcopy(tpl_emp_true)
        u_emp_t = next(u for u in tpl_emp_true["units"] if u["name"] == "EmpEnemy")
        next(u for u in tpl_emp_false["units"] if u["name"] == "EmpEnemy")["usedEmpTm"] = False
        d_emp_true = next(u["dealt"] for u in _run_one_mc_trial(tpl_emp_true, seed=42, trial_idx=0)["units"] if u["name"] == "Attacker")
        d_emp_false = next(u["dealt"] for u in _run_one_mc_trial(tpl_emp_false, seed=42, trial_idx=0)["units"] if u["name"] == "Attacker")
        p3_0_minors_ok = (
            "aoeHitsBackline" not in sp_firos_os
            and abs(sp_firos_os.get("freezeDur", 0.0) - 5.0) < 1e-6
            and not any(d.code == "CALC_FORMULA_BIAS" for d in audit_calc_residuals(brava_crit_exp))
            and other_mone_aura["hp_to_atk_pct"] == 0.0
            and u_emp_t.get("usedEmpTm") is True
            and d_emp_true > 0.0 and d_emp_false > 0.0
            and abs((d_emp_false / d_emp_true) - 0.85) < 0.01
        )

        # 57. v1.7.68 compat: _group_non_summon_actors inherits valid liveStart from duplicate row onto primary combat row
        dup_ls_exp = {
            "actors": [
                {
                    "key": 3, "name": "ブラヴァ", "team": 2, "kind": "P", "summon": False, "dealt": 0, "taken": 0,
                    "profile": {
                        "unitId": 97,
                        "live": {"maxLife": 1094724, "power": 91788},
                        "liveStart": {"t": 1.73, "maxLife": 1094724, "power": 91788},
                    },
                    "abilities": [{"slot": 2, "id": 97}],
                },
                {
                    "key": 32, "name": "ブラヴァ", "team": 2, "kind": "P", "summon": False, "dealt": 5242660, "taken": 0,
                    "profile": {
                        "unitId": 97,
                        "live": {"maxLife": 2079975, "power": 194492},
                    },
                    "abilities": [{"slot": 2, "id": 97}],
                },
            ]
        }
        grp_dup = _group_non_summon_actors(dup_ls_exp)
        grp_brava, grp_keys = grp_dup[0]
        grp_live, grp_src = _pick_clean_live(grp_brava.get("profile"))
        v1768_dup_ls_ok = (
            len(grp_dup) == 1
            and grp_keys == {3, 32}
            and grp_brava.get("dealt") == 5242660
            and grp_src == "liveStart"
            and grp_live.get("maxLife") == 1094724
            and grp_live.get("power") == 91788
        )

        # 58. Post-P2: バルザイの偃月刀 dynamic 1s +5% on-crit critDmg (not flat +2.5%): clean panel + higher uptime at 40% vs 30% crit
        cat.artifacts_by_id[10121] = {
            "id": 10121, "seriesId": 202, "grade": 4, "isUnique": True, "name": "バルザイの偃月刀",
            "text": "会心率+20%\r\n会心ダメージ率+25%、会心時1秒間会心ダメージ率+5%",
            "talents": [
                {"talentId": 78, "timing": 1, "param": [[20]]},
                {"talentId": 80, "timing": 1, "param": [[25]]},
                {"talentId": 1004, "timing": 20, "param": [[1], [30]]},
                {"talentId": 80, "timing": 1, "param": [[5]]},
            ],
        }
        ef_bz = Loadout(artifacts=[10121]).combined_effect(cat, {"position": 2, "tribeId": 1, "attrId": 3, "hitType": 1})
        bz_exp = {
            "quest": 9999, "duration": 20.0,
            "actors": [
                {
                    "key": 1, "name": "ヒメリナ", "team": 1, "kind": "P", "dealt": 200000, "taken": 0,
                    "profile": {
                        "unitId": 98, "position": 2, "tribeId": 1, "attrId": 3, "hitType": 1,
                        "base": {"life": 10000, "power": 2500, "def": 200, "mdef": 200, "atkSpeed": 227, "critRate": 0, "critDmg": 150},
                        "live": {"maxLife": 90000, "power": 12000, "def": 200, "mdef": 200, "atkSpeed": 454, "critRate": 40, "critRateNoCap": 40, "critDmg": 185, "healRate": 100, "evasion": 0},
                    },
                    "abilities": [
                        {"slot": 9, "slotName": "神器", "id": 10121, "level": 1, "name": "バルザイの偃月刀"},
                        {"slot": 9, "slotName": "神器", "id": 10010, "level": 1, "name": "帝国騎士の手甲"},
                    ],
                },
                {"key": 2, "name": "敵前衛", "team": 2, "kind": "P", "dealt": 0, "taken": 200000, "profile": {"unitId": 99, "position": 1, "attrId": 5, "hitType": 1}},
            ],
            "events": [
                {
                    "t": 10.0 + i * 0.25, "type": "dmg", "atkKey": 1, "vicKey": 2, "amount": 10000, "nominal": 10000, "crit": False,
                    "calc": {"hitType": 1, "power": 12000, "attackPower": 12000, "defense": 1000, "effectiveDefense": 1000, "base": 11000, "dealtMult": 1.0, "takenMult": 1.0},
                }
                for i in range(20)
            ],
        }
        uc_bz = prepare_unit_l1_cache(bz_exp, bz_exp["actors"][0], cat)
        lo_bz_hand = Loadout(artifacts=[10121, 10010])
        lo_bz_solo = Loadout(artifacts=[10121])
        ev_bz_id = evaluate_loadout_l1(uc_bz, cat, lo_bz_hand)
        ev_bz_solo = evaluate_loadout_l1(uc_bz, cat, lo_bz_solo)
        # Static-only crit ratio (20%/175% vs 40%/185%): 1.15 / 1.34 = 0.85821; with dynamic 1s +5% critDmg at 4 hits/s,
        # 40% crit has higher proc uptime (87%) than 20% crit (59%), so solo drops MORE than static 0.85821!
        bz_ratio_dyn = ev_bz_solo["expectedDamage"] / max(1.0, ev_bz_id["expectedDamage"])
        barzai_oncrit_1s_ok = (
            abs(ef_bz["crit_dmg"] - 25.0) < 1e-6
            and abs(ef_bz["oncrit_1s_cdmg"] - 5.0) < 1e-6
            and abs(ev_bz_id["expectedDamage"] - 200000.0) < 1.0
            and abs(ev_bz_id["stats"]["critDmg"] - 185.0) < 1e-6
            and bz_ratio_dyn < (1.15 / 1.34) - 0.002
        )

        # 59. Post-P2: EVASION_SHIELD_CC_RISK flags dropping vanguard evasion (65%->35%) under real shield load & HP>=80%
        eva_exp = {
            "quest": 9999, "duration": 88.0,
            "actors": [
                {"key": 5, "name": "ブラヴァ", "team": 1, "kind": "P", "dealt": 6000000, "taken": 0, "profile": {"unitId": 97, "position": 1}},
                {"key": 14, "name": "ブラヴァ", "team": 2, "kind": "P", "dealt": 4800000, "taken": 0, "profile": {"unitId": 97, "position": 1}},
            ],
            "shieldTrace": {"units": [{"key": 5, "name": "ブラヴァ", "absorbed": 987533, "peak": 947736, "lastLife": 512789, "absorbs": []}]},
        }
        lo_ev_cur = Loadout(artifacts=[10110, 10030], engravings=[{"id": 9, "level": 5, "mutates": [6, 25]}, {"id": 6, "level": 5, "mutates": [6, 25]}])
        lo_ev_spd = Loadout(artifacts=[10110, 10030], engravings=[{"id": 10, "level": 5, "mutates": [6, 25]}, {"id": 6, "level": 5, "mutates": [6, 25]}])
        eva_opts = [{
            "unit": "ブラヴァ",
            "objective": "balanced",
            "currentLoadout": lo_ev_cur,
            "baselineEval": {"stats": {"evasion": 65.0, "eff": {"dealt_hp80_van": [20.0, 20.0]}}},
            "shieldObs": {"absorbed": 987533.0, "peak": 947736.0, "lastLife": 512789.0, "breaks": 0},
            "survivalObs": {"deaths": 0, "minHpPct": 100.0},
            "topCandidates": [{
                "loadout": lo_ev_spd,
                "dmgDeltaPct": 21.7,
                "ehpDeltaPct": -46.2,
                "eval": {"stats": {"evasion": 35.0, "eff": {"dealt_hp80_van": [20.0, 20.0]}}},
            }],
        }]
        eva_diags, eva_cmap = audit_tactical_intent_guardrail(eva_opts, eva_exp, cat)
        eva_sum = _summarize_diagnostics(eva_diags)
        _gate_recommendations(eva_opts, eva_sum, cand_diag_map=eva_cmap)
        evasion_shield_cc_guard_ok = (
            any(d.code == "EVASION_SHIELD_CC_RISK" and d.severity == "WARN" for d in eva_diags)
            and eva_opts[0]["topCandidates"][0]["confidence"] == "CONFIRM_REQUIRED"
            and "EVASION_SHIELD_CC_RISK" in (eva_opts[0]["topCandidates"][0].get("diagnosticCodes") or [])
        )

        # 60. Post-P2: Reforge cost tier & LOW_ROI_REFORGE_RISK flag negligible artifact swap (<2%) and 0-death tank engraving reforge
        lo_art_cur = Loadout(artifacts=[10120, 10010], engravings=[{"id": 10, "level": 5, "mutates": [16, 2]}, {"id": 6, "level": 5, "mutates": [16, 2]}])
        lo_art_neg = Loadout(artifacts=[10120, 10050], engravings=[{"id": 10, "level": 5, "mutates": [16, 2]}, {"id": 6, "level": 5, "mutates": [16, 2]}])
        lo_tnk_cur = Loadout(artifacts=[10050, 10050], engravings=[{"id": 9, "level": 5, "mutates": [21, 5]}, {"id": 6, "level": 5, "mutates": [28, 5]}])
        lo_tnk_ref = Loadout(artifacts=[10050, 10050], engravings=[{"id": 9, "level": 5, "mutates": [28, 4]}, {"id": 6, "level": 5, "mutates": [28, 3]}])
        roi_opts = [
            {
                "unit": "ヒメリナ", "objective": "dps", "currentLoadout": lo_art_cur,
                "baselineEval": {"stats": {"evasion": 0.0, "eff": {}}},
                "survivalObs": {"deaths": 0, "minHpPct": 100.0},
                "topCandidates": [{"loadout": lo_art_neg, "dmgDeltaPct": 0.4, "ehpDeltaPct": 0.0, "eval": {"stats": {"evasion": 0.0, "eff": {}}}}],
            },
            {
                "unit": "レヴナント", "objective": "ehp", "currentLoadout": lo_tnk_cur,
                "baselineEval": {"stats": {"evasion": 60.0, "eff": {}}},
                "survivalObs": {"deaths": 0, "minHpPct": 2.3},
                "topCandidates": [{"loadout": lo_tnk_ref, "dmgDeltaPct": 0.0, "ehpDeltaPct": 28.7, "eval": {"stats": {"evasion": 60.0, "eff": {}}}}],
            },
        ]
        roi_diags, _ = audit_tactical_intent_guardrail(roi_opts, {"actors": []}, cat)
        reforge_cost_roi_ok = (
            roi_opts[0]["topCandidates"][0]["swapCost"]["tier"] == "ARTIFACT_ONLY"
            and roi_opts[0]["topCandidates"][0]["roiStatus"] == "NEGLIGIBLE"
            and roi_opts[1]["topCandidates"][0]["swapCost"]["tier"] == "ENGRAVING_REFORGE"
            and roi_opts[1]["topCandidates"][0]["roiStatus"] == "LOW_ROI"
            and sum(1 for d in roi_diags if d.code == "LOW_ROI_REFORGE_RISK") == 2
        )

        # 61. Post-P2: Faction(1) (ルルイエ勢力) checks PlayerData.Faction (factionId==1), NOT CharacterDataBase.Tribe (tribeId==1)
        cat.artifacts_by_id[90] = {
            "id": 90, "seriesId": 90, "grade": 3, "isUnique": True, "name": "ダゴンの邪神像",
            "text": "会心率+10%\r\nルルイエ勢力が装備時に与ダメージ+10%",
            "talents": [
                {"talentId": 78, "timing": 1, "param": [[10]]},
                {"talentId": 1005, "timing": 2, "param": [[10]]},
            ],
        }
        ef_dag_rlyeh = Loadout(artifacts=[90]).combined_effect(cat, {"position": 2, "tribeId": 1, "factionId": 1, "attrId": 3, "hitType": 1})
        ef_dag_arkham = Loadout(artifacts=[90]).combined_effect(cat, {"position": 2, "tribeId": 1, "factionId": 3, "attrId": 3, "hitType": 1})
        ef_dag_legacy = Loadout(artifacts=[90]).combined_effect(cat, {"position": 2, "tribeId": 1, "factionId": 0, "attrId": 3, "hitType": 1})
        faction_dagon_ok = (
            ef_dag_rlyeh["dealt_all"] == [10.0]
            and ef_dag_arkham["dealt_all"] == []
            and ef_dag_legacy["dealt_all"] == []
            and ef_dag_arkham["crit_rate"] == 10.0
        )

        # 62. C1.1 + C3: Masterdata differential sensitivity & static/dynamic isolation contract probe on real masterdata
        real_cat = ModelCatalog(MASTERDATA_DIR) if os.path.isdir(MASTERDATA_DIR) else cat
        md_contract_violations = run_masterdata_contract_audit(real_cat)
        c1_c3_masterdata_ok = (len(md_contract_violations) == 0 and len(real_cat.top_artifacts) >= 1)
        if not c1_c3_masterdata_ok:
            print("  [DEBUG C1.1/C3]", md_contract_violations[:5])

        # 63. H-01: クトゥルフの邪神像 (id=10060) splits self +20% ATK vs team-wide ALL allies +10% ATK aura (non-stacking)
        cat.artifacts_by_id[10060] = {
            "id": 10060, "seriesId": 49, "grade": 4, "isUnique": True, "name": "クトゥルフの邪神像",
            "text": "攻撃力+20％、味方全ての攻撃力+10%\r\n前衛が装備時クトゥルフの化身を付与\r\nチーム内に一つまで",
            "talents": [
                {"talentId": 1012, "timing": 1, "param": [[34001]]},
                {"talentId": 6, "timing": 1, "param": [[20]]},
                {"talentId": 6, "timing": 1, "param": [[10]]},
            ],
        }
        ef_cth_v = cat.artifact_effect(10060, {"position": 1, "factionId": 1, "attrId": 5})
        ef_cth_r = cat.artifact_effect(10060, {"position": 2, "factionId": 1, "attrId": 5})
        cth_team = {"A": Loadout(artifacts=[10060]), "B": Loadout()}
        cth_aura_for_b = _other_team_water_aura(cth_team, "B", cat)
        cth_mate_act = {
            "key": 2, "name": "B", "team": 1, "kind": "P", "dealt": 1000, "taken": 0,
            "profile": {
                "unitId": 2, "position": 2, "factionId": 3, "attrId": 1, "hitType": 1,
                "base": {"life": 10000, "power": 10000, "def": 200, "mdef": 200, "atkSpeed": 100, "critRate": 0, "critDmg": 150},
                "live": {"maxLife": 10000, "power": 11000, "def": 200, "mdef": 200, "atkSpeed": 100, "critRate": 0, "critDmg": 150, "healRate": 100, "evasion": 0},
            },
            "abilities": [],
        }
        ch_cth_b = extract_unit_chassis(cth_mate_act, cat, Loadout(), other_team_aura=cth_aura_for_b)
        st_cth_b_drop = rebuild_stats(ch_cth_b, cat, Loadout(), other_team_aura={"water_hp_pct": 0.0, "water_atk_pct": 0.0, "all_atk_pct": 0.0})
        st_cth_b_equip = rebuild_stats(ch_cth_b, cat, Loadout(artifacts=[10060]), other_team_aura=cth_aura_for_b)
        h01_cthulhu_aura_ok = (
            abs(ef_cth_v["atk_pct"] - 20.0) < 1e-6
            and abs(ef_cth_v["aura_all_atk_pct"] - 10.0) < 1e-6
            and ef_cth_v["incarnation_ids"] == [34001]
            and ef_cth_r["incarnation_ids"] == []
            and abs(cth_aura_for_b["all_atk_pct"] - 10.0) < 1e-6
            and abs(st_cth_b_drop["power"] - 10000.0) < 1.0
            and abs(st_cth_b_equip["power"] - 13000.0) < 1.0
        )

        # 64. H-02: 太古の魔力水晶 (id=10160) & mut_id=19 use unified dynamic shred events (no hardcoded *0.35)
        cat.artifacts_by_id[10160] = {
            "id": 10160, "seriesId": 43, "grade": 4, "isUnique": False, "name": "太古の魔力水晶",
            "text": "魔法攻撃の与ダメージ+10%\r\n攻撃時、1秒間対象の魔法防御-15%",
            "talents": [
                {"talentId": 1005, "timing": 1, "param": [[10]]},
                {"talentId": 17, "timing": 2, "param": [[15], [30]]},
            ],
        }
        cat.mutates[19] = {
            "id": 19, "text": "攻撃した敵の魔法防御が5秒間5%低下", "conditionCategory": 0,
            "talents": [{"talentId": 17, "timing": 2, "param": [[5], [150]]}],
        }
        ef_crys = cat.artifact_effect(10160, {"position": 2, "factionId": 1, "attrId": 3})
        ef_m19 = cat.mutate_effect(19, {"position": 2})
        h02_dynamic_shred_ok = (
            ef_crys["onhit_mdef_shred"] == 0.0
            and ef_crys["onhit_mdef_shred_events"] == [(15.0, 1.0)]
            and ef_crys["dealt_mag"] == [10.0]
            and ef_m19["onhit_mdef_shred"] == 0.0
            and ef_m19["onhit_mdef_shred_events"] == [(5.0, 5.0)]
        )

        # 65. H-03: 色あせた光輪 (id=10170) on rearguard distributes 10s 2% periodic heal aura to vanguard teammates
        cat.artifacts_by_id[10170] = {
            "id": 10170, "seriesId": 64, "grade": 4, "isUnique": True, "name": "色あせた光輪",
            "text": "最大耐久+20％、5秒ごとに最大耐久の6%分の耐久を回復\r\nさらに10秒ごとに味方前衛の耐久を最大耐久の2%分回復\r\nチーム内に一つまで",
            "talents": [
                {"talentId": 1, "timing": 1, "param": [[20]]},
                {"talentId": 1021, "timing": 1, "param": [[6], [101], [0]]},
                {"talentId": 1004, "timing": 1, "param": [[1]]},
                {"talentId": 1021, "timing": 1, "param": [[2], [101], [0]]},
            ],
        }
        ef_halo_rear = cat.artifact_effect(10170, {"position": 2})
        halo_team = {"RearSupp": Loadout(artifacts=[10170]), "VanTank": Loadout()}
        halo_aura_for_van = _other_team_water_aura(halo_team, "VanTank", cat)
        van_heals_eff = _effective_periodic_heals(_empty_effect(), halo_aura_for_van, True)
        rear_heals_eff = _effective_periodic_heals(_empty_effect(), halo_aura_for_van, False)
        h03_halo_aura_ok = (
            ef_halo_rear["periodic_heals"] == [(5.0, 6.0)]
            and ef_halo_rear["aura_van_periodic_heals"] == [(10.0, 2.0)]
            and halo_aura_for_van["van_periodic_heals"] == [(10.0, 2.0)]
            and van_heals_eff == [(10.0, 2.0)]
            and rear_heals_eff == []
        )

        # 66. H-04 + H-06: Fail-closed position=0 & hardened runtime_ab fallback (IsVanguard/HpRate/timing!=Passive/p=99999)
        ef_pois_pos0 = cat.artifact_effect(10110, {})
        ef_pois_pos1 = cat.artifact_effect(10110, {"position": 1})
        rt_ab_bad = {
            "id": 99991, "name": "未知神器",
            "talents": [
                {"type": 6, "timing": "Passive", "cond": "IsVanguard(1)", "p": [25, 0, 0]},
                {"type": 6, "timing": "Passive", "cond": "IsOverSkillActivated(1)", "p": [15, 0, 0]},
                {"type": 78, "timing": "Passive", "cond": "GiveTalent(1)", "p": [99999, 0, 0]},
                {"type": 6, "timing": "Attack", "cond": "", "p": [40, 0, 0]},
                {"type": 1, "timing": "Passive", "cond": "", "p": [12, 0, 0]},
            ],
        }
        ef_rt_rear = cat.artifact_effect(99991, {"position": 2}, runtime_ab=rt_ab_bad)
        ef_rt_van = cat.artifact_effect(99991, {"position": 1}, runtime_ab=rt_ab_bad)
        h04_h06_failclosed_ok = (
            ef_pois_pos0["dealt_all"] == []
            and len(ef_pois_pos1["dealt_all"]) >= 1
            and abs(ef_rt_rear["hp_pct"] - 12.0) < 1e-6
            and ef_rt_rear["atk_pct"] == 0.0
            and ef_rt_rear["crit_rate"] == 0.0
            and abs(ef_rt_van["atk_pct"] - 25.0) < 1e-6
        )

        # 67. C4: L1 cross-dimension guardrails (UNIQUE_ARTIFACT_CONFLICT, HP_SHIELD_BREAK_RISK, HEAL_CUT_SUSTAIN_RISK, TEAM_AURA)
        c4_exp = {
            "quest": 9999, "duration": 60.0,
            "actors": [
                {"key": 1, "name": "前卫主C", "team": 1, "kind": "P", "dealt": 5000000, "taken": 500000, "heal": 800000,
                 "profile": {"unitId": 1, "position": 1},
                 "abilities": [{"slot": 9, "slotName": "神器", "id": 10060, "name": "クトゥルフの邪神像"}]},
                {"key": 2, "name": "队友A", "team": 1, "kind": "P", "dealt": 3000000, "taken": 0,
                 "profile": {"unitId": 2, "position": 2},
                 "abilities": [{"slot": 9, "slotName": "神器", "id": 10121, "name": "バルザイの偃月刀"}]},
            ],
            "shieldTrace": {"units": [{"key": 1, "name": "前卫主C", "absorbed": 450000, "peak": 450000, "lastLife": 50000, "absorbs": []}]},
        }
        c4_opts = [{
            "unit": "前卫主C", "objective": "dps",
            "currentLoadout": Loadout(artifacts=[10060]),
            "baselineEval": {"stats": {"maxLife": 1000000.0, "evasion": 0.0, "healRate": 100.0, "eff": {"dealt_hp80_van": [20.0]}}},
            "shieldObs": {"absorbed": 450000.0, "peak": 450000.0, "lastLife": 50000.0, "breaks": 0},
            "survivalObs": {"deaths": 0, "minHpPct": 85.0},
            "topCandidates": [{
                "loadout": Loadout(artifacts=[10121, 10110]),
                "dmgDeltaPct": 12.0, "ehpDeltaPct": -20.0,
                "eval": {"stats": {"maxLife": 800000.0, "evasion": 0.0, "healRate": 25.0, "eff": {"dealt_hp80_van": [20.0]}}},
            }],
        }]
        c4_diags, _ = audit_tactical_intent_guardrail(c4_opts, c4_exp, cat)
        c4_codes = {d.code for d in c4_diags}
        c4_guardrails_ok = {
            "TEAM_AURA_REMOVAL_RISK",
            "UNIQUE_ARTIFACT_CONFLICT",
            "HP_SHIELD_BREAK_RISK",
            "HEAL_CUT_SUSTAIN_RISK",
        }.issubset(c4_codes)

        checks = [
            ("L1 identity replay exact (0.00% error)", identity_ok),
            ("non-stacking clause enforced (ASPD +30% not +60%)", nostack_ok),
            ("main engraving overlap takes max & evasion uncapped (55+max(30,20)=85%)", uncapped_eva_and_max_ok),
            ("isUnique artifact never duplicated on one unit", no_dup_unique),
            ("same main engraving never duplicated on one unit", no_dup_main_eng),
            ("vanguard-only mutates excluded on backline unit", no_van_mut_on_backline),
            ("penetration build outperforms on high-DEF target", pen_beats_base),
            ("heal reversal ratio 1.20x auto-detected", env_ok),
            ("L2 Monte Carlo seed reproducibility", seed_repro_ok),
            ("L2 backtest computes team/per-unit error metrics", backtest_ok),
            ("HP-scaling archer strips polluted atkAdd (Vitality > StrongBeast > Destruction)", hp_archer_ok),
            ("unilateral heal reversal scoped to victim team only", unilateral_rev_ok),
            ("duplicate (team, name) actor keys merged cleanly", dup_merge_ok),
            ("in-battle ASPD takes max only (only Potential & 【撃速】 stack)", aspd_max_rule_ok),
            ("paired CRN 95% CI, modelledDamage flag, and citadel result inference", crn_and_flags_ok),
            ("inventory artifact matching & zero-match diagnostic", inv_check_ok),
            ("Markdown/JSON rendering for R117-a/b/c/d/e/g", render_r117_ok),
            ("manual OS delay what-if applied & autoActivate=1 OS delay rejected with WARN", os_whatif_ok),
            ("OS timing calibration, auto/manual tagging, and manual OS delay scan", os_scan_ok),
            ("R118-a PvE skips L2 by default and suppresses winRate when forced", pve_gate_ok),
            ("R118-a uncalibrated backtest gate flags untrustworthy PvP winRate", uncal_gate_ok),
            ("out-of-battle 【破壊】%ATK multiplies in-battle Rate+% atkAdd", destr_mult_ok),
            ("10% penetration bonus hits inherit general dealtMult, crit, and ASPD", pen_inherits_ok),
            ("Debuffer 4x50% class trait inherits #16 pen procs and ASPD cadence", debuffer_trait_ok),
            ("PvE Boss L1 uses nominal damage (with overflow); PvP uses landed", pve_nominal_ok),
            ("Debuffer AS1+20% (#11) scales AS1 proc hits and trailing 4x50% trait ticks", as1_debuffer_ok),
            ("ASPD scales Attacking motion (fixed 10f wait) & normal attack locks AS1", aspd_skill_lock_ok),
            ("OverSkill cancels active AS1 (StopAutoSkillForPassiveSkill) & blocks AS1 while active", os_cancels_as1_ok),
            ("artifact %ATK is additive on panelAtk (calc.atkAdd.base) under Rate+% & HP->ATK", additive_atk_ok),
            ("all damage-dealt bonuses stack multiplicatively (2.286144 & 1.3552)", mult_dealt_ok),
            ("L2 intact barrier absorbs damage and blocks status/CC procs", barrier_blocks_cc_ok),
            ("barrier drains by raw power (ignores dealt/taken/def/crit; evasion protects)", barrier_raw_power_ok),
            ("L1 +25% ASPD yields sub-linear DPS gain (+16.9% at 1.2s cycle, not +25%)", aspd_sublinear_ok),
            ("overflow HP from temporary teamHpBuff OS persists after buff expires", overflow_hp_ok),
            ("P0-A: L2 deduped median cadence ignores multi-arrow volley & pen-proc inflation", dedup_cadence_ok),
            ("P0-B/C: PvP Citadel -30%/vanguard staircase & 割り振り round-robin (2,2,1)", citadel_and_warifuri_ok),
            ("P1-A: T.O.W.E.R. type=1038 shortens OS CD on body hits only (not barrier)", tower_1038_ok),
            ("P1-B/C: シャーコット 1.3s OS windup race & team-wide 1.30x frozen vulnerability aura", windup_and_frz_aura_ok),
            ("P2-A/B: L1 reversal-aware periodic heal & barrierDps ignores dealtMult", p2_rev_and_bar_dps_ok),
            ("Passive type=1038 first-OS-CD stacks multiplicatively with gear -10% (7.5s/6.75s/6.0s)", passive_1038_ok),
            ("Dynamic skill-driven reversal (1094) rewards intact 6+12+6 chain over -20% OS CD", dynamic_rev_chain_ok),
            ("Net heal-reversal contribution subtracts forced/in-reversal landed heals (150k not 300k)", net_rev_contrib_ok),
            ("ク＝ルヴィ passive 0.60x Freeze/Petrify DR, AS1 5s cleanse/immunity & OS cast pause", kuruvi_kit_ok),
            ("In-battle %HP artifacts dilute additively in PvP 9.0x pool (96.2k -> 116.9k not 134.6k)", additive_hp_pool_ok),
            ("水神クタアト team-wide Water (+10% HP/ATK) aura transfers via non-Water carrier", water_aura_transfer_ok),
            ("Layer A4: L2 calibration catches canceling carry residual (+69.1% despite +4.9% teamErr)", l2_cal_cancel_ok),
            ("Layer A2: kit coverage noise suppression (INFO at WAPE=8% vs BLOCK at WAPE=38%)", kit_cov_noise_ok),
            ("Layer A5+C: tactical timing guardrail flags support removing 時の砂時計 as CONFIRM_REQUIRED", tactical_guardrail_ok),
            ("Layer A3: calc formula residual bias & unexplained takenMult step-drop detector", calc_audit_ok),
            ("P1.5 Bug 1: healReversalNetByTeam uses netHpDrop (298.1w vs 300.3w -> clean ok)", p15_rev_key_ok),
            ("P1.5 Bugs 2&3: recommendation scope no leak & other-unit BLOCK avoids Top 1/2 vs Top 3 inversion", p15_gating_ok),
            ("P2-1: [闇惑]モネモネ AB 88 cross-teammate 4% HP->ATK dynamic aura scaling", p2_monemone_ok),
            ("P2-2: ブラヴァ AB 97 Polypoid 50% power-split calc audit exemption & L2 2.0x attr advantage", p2_brava_polypoid_ok),
            ("P2-3: T.O.W.E.R.typeR OS《電脳掌都》 & [護霜]フィロス OS《聖夜の氷華》 parsing/coverage", p2_tower_firos_ok),
            ("P2-4: profile.liveStart preferred over polluted battle-end profile.live with fallback", p2_livestart_ok),
            ("P3-0: Minor-1/2/3 & Nit-1/4 (no double teamAllDR on usedEmpTm, Polypoid crit, 5s freezeDur, strict Monemone)", p3_0_minors_ok),
            ("v1.7.68 compat: _group_non_summon_actors inherits liveStart across duplicate actor rows", v1768_dup_ls_ok),
            ("Post-P2: バルザイの偃月刀 dynamic 1s +5% on-crit critDmg scales with crit rate & hit rate", barzai_oncrit_1s_ok),
            ("Post-P2: EVASION_SHIELD_CC_RISK flags vanguard evasion drop under heavy shieldTrace/HP>=80%", evasion_shield_cc_guard_ok),
            ("Post-P2: Reforge cost classification & LOW_ROI_REFORGE_RISK gate low-value swaps", reforge_cost_roi_ok),
            ("Post-P2: Faction(1) checks factionId==1 (Rlyeh) instead of tribeId==1 (prevents non-Rlyeh Dagon leak)", faction_dagon_ok),
            ("C1.1+C3: Masterdata differential sensitivity & static/dynamic isolation contract probe", c1_c3_masterdata_ok),
            ("H-01: クトゥルフの邪神像 splits self +20% ATK vs team-wide +10% ATK aura (non-stacking)", h01_cthulhu_aura_ok),
            ("H-02: 太古の魔力水晶 & mut#19 use unified dynamic shred events (no hardcoded *0.35)", h02_dynamic_shred_ok),
            ("H-03: 色あせた光輪 on rearguard grants 10s 2% periodic heal aura to vanguard teammates", h03_halo_aura_ok),
            ("H-04+H-06: Fail-closed position=0 & hardened runtime_ab fallback (IsVanguard/timing/p>=9000)", h04_h06_failclosed_ok),
            ("C4: L1 cross-dimension guardrails (unique conflict, HP->shield break, heal-cut, team aura)", c4_guardrails_ok),
        ]
        failed = [n for n, ok in checks if not ok]
        for n, ok in checks:
            print(f"  [{'PASS' if ok else 'FAIL'}] {n}")
        print(f"battle_model selftest: {len(checks) - len(failed)}/{len(checks)} PASS")
        return 0 if not failed else 1


# ---------------------------------------------------------------------------
# 8. CLI Entry
# ---------------------------------------------------------------------------

def _list_exports(exports_dir, quest=None):
    pattern = os.path.join(exports_dir, f"battle_{quest}_*.json" if quest is not None else "battle_*.json")
    files = glob.glob(pattern)
    files.sort(key=lambda p: (os.path.getmtime(p), p), reverse=True)
    return files


def _resolve_battle(spec, exports_dir):
    if os.path.isfile(spec):
        return os.path.abspath(spec)
    cand = os.path.join(exports_dir, spec)
    if os.path.isfile(cand):
        return os.path.abspath(cand)
    for p in _list_exports(exports_dir):
        if spec in os.path.basename(p):
            return os.path.abspath(p)
    raise FileNotFoundError(f"battle export not found: {spec}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="DpsMeter offline battle modeler (L1 counterfactual optimizer + L2 Monte Carlo simulator).")
    ap.add_argument("--latest", action="store_true", help="Model the newest non-empty battle export.")
    ap.add_argument("--battle", default="", help="Path, filename, or battleRef ID substring of target export.")
    ap.add_argument("--quest", type=int, default=None, help="Filter --latest to a specific quest ID.")
    ap.add_argument("--unit", default="", help="Target ally unit name substring for deep L1 optimization.")
    ap.add_argument("--objective", default="auto", choices=["auto", "dps", "ehp", "balanced"], help="L1 optimization objective.")
    ap.add_argument("--lock-artifacts", action="store_true", help="Lock equipped artifacts and optimize only engravings + mutates.")
    ap.add_argument("--no-exclude-teammate-unique", action="store_true", help="Allow testing unique artifacts currently worn by teammates.")
    ap.add_argument("--no-os-delay-scan", action="store_true", help="Skip automatic L2 manual Over Skill delay sensitivity scan.")
    ap.add_argument("--force-pve-l2", action="store_true", help="Force L2 simulation on PvE battles (by default PvE runs L1-only because PvE boss HP/win rules differ from PvP).")
    ap.add_argument("--inventory", default="", help="Optional JSON path listing owned artifact IDs/counts.")
    ap.add_argument("--whatif", default="", help="Optional JSON recipe path for explicit A/B modeling.")
    ap.add_argument("--top", type=int, default=5, help="Number of top L1 candidates to output per unit.")
    ap.add_argument("--runs", type=int, default=400, help="Number of L2 Monte Carlo trials (0 for L1-only; default 400 fast preset; 2000 for high-precision PvP).")
    ap.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed for L2 Monte Carlo.")
    ap.add_argument("--exports-dir", default=EXPORTS_DIR, help="Override exports directory.")
    ap.add_argument("--masterdata-dir", default=MASTERDATA_DIR, help="Override masterdata directory.")
    ap.add_argument("--out-md", default="", help="Output Markdown report path.")
    ap.add_argument("--out-json", default="", help="Output structured JSON report path.")
    ap.add_argument("--backtest", action="store_true", help="Run L2 backtest-only accuracy check vs observed battle telemetry.")
    ap.add_argument("--verbose-diag", action="store_true", help="Show INFO-level diagnostic entries in Markdown output.")
    ap.add_argument("--selftest", action="store_true", help="Run offline synthetic self-test.")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

    if args.battle:
        target_path = _resolve_battle(args.battle, args.exports_dir)
    else:
        files = _list_exports(args.exports_dir, quest=args.quest)
        target_path = None
        for p in files:
            try:
                with open(p, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if (d.get("duration") or 0) >= 1.0:
                    target_path = p
                    break
            except Exception:
                continue
        if not target_path:
            print("ERROR: no matching non-empty battle export found.")
            return 1

    with open(target_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    inv = None
    if args.inventory:
        if not os.path.isfile(args.inventory):
            print(f"ERROR: inventory file not found: {args.inventory}")
            return 1
        with open(args.inventory, "r", encoding="utf-8") as f:
            inv = json.load(f)
    elif os.path.isfile(DEFAULT_INVENTORY_PATH):
        with open(DEFAULT_INVENTORY_PATH, "r", encoding="utf-8") as f:
            inv = json.load(f)

    whatif = None
    if args.whatif:
        with open(args.whatif, "r", encoding="utf-8") as f:
            whatif = json.load(f)

    catalog = ModelCatalog(args.masterdata_dir)
    if args.backtest:
        t0 = time.time()
        env = detect_battle_environment(data)
        bt = run_backtest(data, catalog, env, runs=max(1, args.runs), seed=args.seed)
        elapsed = time.time() - t0
        bt_wr_cli = "N/A(pve)" if env["mode"] == "pve" else f"{bt['simWinRate'] * 100:.1f}%"
        print(
            f"BACKTEST OK: quest={data.get('quest')} mode={env['mode']} runs={bt['runs']} "
            f"obsTeam={bt['observedTeamDealt']:.0f} simTeam={bt['simTeamDealt']:.0f} "
            f"teamErr={bt['teamRelErrorPct']:+.1f}% wape={bt['unitWapePct']:.1f}% "
            f"inBand={bt['unitsInP10P90']}/{bt['unitsCompared']} "
            f"durObs={bt['observedDurationSec']:.1f}s durSim={bt['simDurationSec']:.1f}s "
            f"winRate={bt_wr_cli} elapsed={elapsed:.2f}s"
        )
        if args.out_json:
            parent = os.path.dirname(os.path.abspath(args.out_json))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(args.out_json, "w", encoding="utf-8") as f:
                json.dump(bt, f, ensure_ascii=False, indent=2)
        return 0

    res = run_full_model(
        target_path, data, catalog,
        unit_filter=args.unit,
        objective=args.objective,
        lock_artifacts=args.lock_artifacts,
        exclude_teammate_unique=not args.no_exclude_teammate_unique,
        inventory=inv,
        whatif=whatif,
        runs=args.runs,
        seed=args.seed,
        top_k=args.top,
        os_delay_scan=not args.no_os_delay_scan,
        force_pve_l2=args.force_pve_l2,
    )

    md_text = render_model_markdown(res, catalog, as_section_9=False, verbose_diag=args.verbose_diag)
    json_obj = serialize_model_json(res, catalog)

    stem = os.path.splitext(os.path.basename(target_path))[0]
    if not args.out_md or not args.out_json:
        os.makedirs(MODELS_DIR, exist_ok=True)
    out_md = args.out_md or os.path.join(MODELS_DIR, f"model_{stem}.md")
    out_json = args.out_json or os.path.join(MODELS_DIR, f"model_{stem}.json")
    for p in (out_md, out_json):
        parent = os.path.dirname(os.path.abspath(p))
        if parent:
            os.makedirs(parent, exist_ok=True)

    with open(out_md, "w", encoding="utf-8") as f:
        f.write(md_text)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(json_obj, f, ensure_ascii=False, indent=2)

    cal_cli = res.get("l2Calibration") or {}
    if res["baselineSim"]:
        if cal_cli.get("winRateSuppressed"):
            wr_s = " winRate=N/A(pve)"
        elif not cal_cli.get("calibrated", True):
            wr_s = f" winRate=UNCALIBRATED({res['baselineSim']['winRate'] * 100:.1f}%)"
        else:
            wr_s = f" winRate={res['baselineSim']['winRate'] * 100:.1f}%"
    else:
        wr_s = " l2=SKIPPED(pve)" if res.get("l2SkippedReason") == "pve_mode" else ""
    inv_s = res.get("inventory")
    if isinstance(inv_s, dict) and inv_s.get("requested", 0) > 0:
        if inv_s.get("matchedInCatalog", 0) == 0:
            print(
                f"[WARN] inventory ownedArtifactIds: 0/{inv_s['requested']} matched in masterdata catalog; "
                "falling back to current artifacts + engraving/mutate search."
            )
        elif inv_s.get("matchedInCandidates", 0) == 0:
            print(
                f"[WARN] inventory ownedArtifactIds: {inv_s['matchedInCatalog']}/{inv_s['requested']} matched in catalog "
                "but 0 in candidate pool; falling back to current artifacts + engraving/mutate search."
            )
    diag_cli = res.get("diagnostics") or {}
    dc = diag_cli.get("counts") or {}
    diag_s = f" diag={diag_cli.get('overallStatus', 'TRUSTED')}({dc.get('BLOCK', 0)}B/{dc.get('WARN', 0)}W)" if diag_cli else ""
    print(
        f"MODEL OK: quest={res['quest']} mode={res['environment']['mode']} units={len(res['optimizations'])} "
        f"runs={args.runs}{wr_s}{diag_s} elapsed={res['elapsedSec']:.2f}s"
    )
    print(f"  source : {target_path}")
    print(f"  md     : {out_md}")
    print(f"  json   : {out_json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
