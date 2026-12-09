# -*- coding: utf-8 -*-
"""
DpsMeter AI Battle Digest & Manual Evaluation CLI (P1).

Turns one or more raw DpsMeter battle JSON exports (often 6-33 MB) plus dumped
masterdata into a compact, high-signal Markdown report (~10-25 KB) tailored for
post-battle AI evaluation and loadout/team optimization.

Strictly MANUAL trigger:
  - By default (no --eval), performs ZERO network I/O and writes a self-contained
    Markdown digest (+ optional Windows clipboard copy via --clip) that can be
    pasted directly into any AI chat.
  - Only when the user explicitly passes --eval does it call a configured
    OpenAI-compatible API endpoint (from BepInEx/config/dpsmeter_ai.local.json
    or DPSM_AI_* env vars) and save the AI review beside the digest.

Stdout is ASCII-only (Windows GBK safe). Chinese text is written to UTF-8 files.

USAGE:
    python _dpsm_work/battle_digest.py --latest
    python _dpsm_work/battle_digest.py --latest --compare-prev --clip
    python _dpsm_work/battle_digest.py --quest 411001 --compare-prev
    python _dpsm_work/battle_digest.py --battle path/to/battle.json --compare path/to/base.json
    python _dpsm_work/battle_digest.py --latest --eval
    python _dpsm_work/battle_digest.py --init-ai-config
    python _dpsm_work/battle_digest.py --selftest
"""

import argparse
import collections
import glob
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
REPO = os.path.dirname(ROOT)
EXPORTS_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "exports")
MASTERDATA_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "masterdata")
DIGESTS_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "digests")
AI_CONFIG_PATH = os.path.join(REPO, "BepInEx", "config", "dpsmeter_ai.local.json")

from dpsm_core import (
    compute_heal_reversal_net as _compute_heal_reversal_net,
    fmt_num as _fmt_num,
    format_reversal_net_summary as _format_reversal_net_summary,
    is_auto_over_skill as _core_is_auto_over_skill,
    read_master_rows as _core_read_master_rows,
)

SLOT_PRIORITY = {
    "神器": 1,
    "刻印": 2,
    "专用武器": 3,
    "潜在": 4,
    "觉醒": 5,
    "职业特性": 6,
    "皮肤": 7,
    "技能": 8,
}

HIT_TYPE_LABEL = {
    0: "未知",
    1: "物理",
    2: "魔法",
    3: "贯通/特殊",
}

DEF_TYPE_LABEL = {
    0: "无",
    1: "物理防",
    2: "魔法防",
}

PASSIVE_TIMING_WORDS = (
    "常時", "常驻", "編成時", "编成时", "出撃時", "出击时", "配置時", "配置时",
    "Status", "Passive", "Always", "Initial", "None",
)


# ---------------------------------------------------------------------------
# Masterdata lookup (read-only, graceful degrade if tables are missing)
# ---------------------------------------------------------------------------

class MasterLookup:
    def __init__(self, master_dir):
        self.master_dir = master_dir
        self.quests = {}
        self.chapters = {}
        self.boss_quests = {}
        self.attributes = {}
        self.artifacts = {}
        self.abilities = {}
        self.engravings = {}
        self.engraving_abilities = {}
        self.engraving_mutates = {}
        self.equipments = {}
        self.tribes = {}
        self.jobs = {}
        self.over_skills = {}
        self.over_skills_by_name = {}
        self.loaded_tables = []
        self._load_all()

    def _read_rows(self, name):
        return _core_read_master_rows(self.master_dir, name, loaded_list=self.loaded_tables)

    def _load_all(self):
        if not self.master_dir or not os.path.isdir(self.master_dir):
            return
        for r in self._read_rows("quest"):
            if isinstance(r.get("id"), int):
                self.quests[r["id"]] = r
        for r in self._read_rows("quest_chapter"):
            if isinstance(r.get("id"), int):
                self.chapters[r["id"]] = r
        for r in self._read_rows("boss_quest"):
            if isinstance(r.get("questId"), int):
                self.boss_quests[r["questId"]] = r
        for r in self._read_rows("attribute"):
            if isinstance(r.get("id"), int):
                self.attributes[r["id"]] = r.get("name") or str(r["id"])
        for r in self._read_rows("artifact"):
            if isinstance(r.get("id"), int):
                self.artifacts[r["id"]] = r
        for r in self._read_rows("ability"):
            if isinstance(r.get("id"), int):
                self.abilities[r["id"]] = r
        for r in self._read_rows("engraving"):
            if isinstance(r.get("abilityId"), int):
                self.engravings[r["abilityId"]] = r
        for r in self._read_rows("engraving_ability"):
            if isinstance(r.get("id"), int):
                self.engraving_abilities[r["id"]] = r
        for r in self._read_rows("engraving_mutate"):
            if isinstance(r.get("id"), int):
                self.engraving_mutates[r["id"]] = r
        for r in self._read_rows("equipment"):
            if r.get("item_id"):
                self.equipments[str(r["item_id"])] = r
            if isinstance(r.get("id"), int):
                self.equipments[r["id"]] = r
        for r in self._read_rows("tribe"):
            if isinstance(r.get("id"), int):
                self.tribes[r["id"]] = r.get("tribe") or str(r["id"])
        for r in self._read_rows("job"):
            if isinstance(r.get("id"), int):
                self.jobs[r["id"]] = r
        for r in self._read_rows("over_skill"):
            if isinstance(r.get("id"), int):
                self.over_skills[r["id"]] = r
            nm = (r.get("name") or "").strip()
            if nm and nm not in self.over_skills_by_name:
                self.over_skills_by_name[nm] = r

    def is_auto_over_skill(self, skill_id=None, skill_name="", desc=""):
        return _core_is_auto_over_skill(self.over_skills, self.over_skills_by_name, skill_id, skill_name, desc)

    def is_main_engraving(self, ab):
        if not isinstance(ab, dict):
            return False
        name = (ab.get("name") or "").strip()
        ab_id = ab.get("id")
        if name.endswith("の刻印"):
            return True
        if ab_id in self.engravings and name and name == (self.engravings[ab_id].get("name") or "").strip():
            return True
        if ab_id in self.engraving_mutates and name and name == (self.engraving_mutates[ab_id].get("text") or "").strip():
            return False
        tals = ab.get("talents") or []
        if tals and all(str(t.get("timing") or "") in ("Status", "26") for t in tals):
            return True
        return False

    def resolve_main_engraving(self, ab=None, fallback_id=None, fallback_level=0):
        ab_id = ab.get("id") if isinstance(ab, dict) else fallback_id
        raw_lv = (ab.get("level") if isinstance(ab, dict) else fallback_level) or 1
        p0 = None
        if isinstance(ab, dict):
            tals = ab.get("talents") or []
            if tals and isinstance(tals[0].get("p"), list) and tals[0]["p"]:
                p0 = tals[0]["p"][0]
        ea = self.engraving_abilities.get(ab_id)
        if ea and isinstance(ea.get("entries"), list) and ea["entries"]:
            entries = ea["entries"]
            if p0 is not None:
                for idx, entry in enumerate(entries):
                    etals = entry.get("talents") or []
                    if etals:
                        param = etals[0].get("param")
                        if isinstance(param, list) and param and isinstance(param[0], list) and param[0]:
                            if param[0][0] == p0:
                                lv = entry.get("level") or (idx + 1)
                                txt = " ".join(str(entry.get("text") or "").split())
                                return lv, txt
            idx = max(0, min(len(entries) - 1, raw_lv - 1))
            entry = entries[idx]
            if isinstance(entry, dict):
                lv = entry.get("level") or (idx + 1)
                txt = " ".join(str(entry.get("text") or "").split())
                return lv, txt
        if isinstance(ab, dict):
            parts = []
            for t in ab.get("talents") or []:
                tn = t.get("typeName") or ""
                pv = (t.get("p") or [None])[0]
                if tn and pv is not None:
                    parts.append(f"{tn}{pv}")
            return raw_lv, " ".join(parts)
        return raw_lv, ""

    def format_engraving_groups(self, abilities, compact=False):
        eng_abs = [
            ab for ab in (abilities or [])
            if (ab.get("slotName") == "刻印" or ab.get("slot") == 10)
        ]
        if not eng_abs:
            return []
        groups = []
        orphan_muts = []
        for ab in eng_abs:
            name = (ab.get("name") or f"#{ab.get('id')}").strip()
            if self.is_main_engraving(ab):
                lv, txt = self.resolve_main_engraving(ab)
                groups.append({"name": name, "lv": lv, "text": txt, "muts": []})
            else:
                if groups:
                    groups[-1]["muts"].append(name)
                else:
                    orphan_muts.append(name)
        out = []
        for g in groups:
            if compact:
                short_main = g["name"].replace("の刻印", "")
                head = f"{short_main}Lv{g['lv']}"
                if g["muts"]:
                    m_txt = "/".join(m.replace("（前衛のみ）", "(前)") for m in g["muts"])
                    out.append(f"{head}[{m_txt}]")
                else:
                    out.append(head)
            else:
                eff = f":{g['text']}" if g["text"] else ""
                head = f"{g['name']}(Lv{g['lv']}{eff})"
                if g["muts"]:
                    out.append(f"{head} + 变异[{'; '.join(g['muts'])}]")
                else:
                    out.append(head)
        if orphan_muts:
            if compact:
                out.append("变异[" + "/".join(m.replace("（前衛のみ）", "(前)") for m in orphan_muts) + "]")
            else:
                out.append("变异[" + "; ".join(orphan_muts) + "]")
        return out

    def render_engraving_pool_lines(self):
        if not self.engraving_abilities and not self.engraving_mutates:
            return []
        lines = []
        lines.append("### 5.1 刻印系统规则与全词条池参考（主数据）")
        lines.append("")
        lines.append(
            "- **装备规则**：每名角色最多装备 **2 枚不同种类的主刻印**（同种主刻印只能佩戴一个，且两枚主刻印若存在同种属性加成则**只取最高值、不叠加**；强化等级 Lv1–Lv5），"
            "每枚主刻印附带 **2 条互不相同的变异副词条**（共最多 4 条副词条；两枚主刻印之间的同种变异副词条可正常叠加）。"
            "**攻速特殊规则**：角色局内只能吃到最高的那个攻速乘区（神器/变异副词条/局内攻速 Buff 彼此冲突只取最高），唯二能无冲突叠加的攻速乘区只有 **潜能中的攻速** 和 **`【撃速】の刻印` (+30%)**。"
        )
        if self.engraving_abilities:
            main_items = []
            for ab_id in sorted(self.engraving_abilities):
                ename = ((self.engravings.get(ab_id) or {}).get("name") or f"刻印#{ab_id}").strip()
                entries = self.engraving_abilities[ab_id].get("entries") or []
                if entries:
                    t1 = " ".join(str(entries[0].get("text") or "").split())
                    t5 = " ".join(str(entries[-1].get("text") or "").split())
                    lv_max = entries[-1].get("level", len(entries))
                    main_items.append(f"`#{ab_id}` {ename}(Lv1:{t1} → Lv{lv_max}:{t5})")
            if main_items:
                lines.append(f"- **主刻印池（共 {len(main_items)} 种）**：" + "；".join(main_items))
        if self.engraving_mutates:
            van_items = []
            all_items = []
            for m_id in sorted(self.engraving_mutates):
                r = self.engraving_mutates[m_id]
                txt = " ".join(str(r.get("text") or "").split())
                if r.get("conditionCategory") == 1:
                    van_items.append(f"`#{m_id}` {txt}")
                else:
                    all_items.append(f"`#{m_id}` {txt}")
            if van_items:
                lines.append(f"- **变异副词条·前衛限定（共 {len(van_items)} 种）**：" + "；".join(van_items))
            if all_items:
                lines.append(f"- **变异副词条·前後衛通用（共 {len(all_items)} 种）**：" + "；".join(all_items))
        lines.append("")
        return lines

    def ability_text(self, slot_name, abil_id, level=0, ab_obj=None):
        row = None
        if slot_name == "神器":
            row = self.artifacts.get(abil_id)
        elif slot_name == "刻印":
            if ab_obj is not None and not self.is_main_engraving(ab_obj):
                row = self.engraving_mutates.get(abil_id)
            elif ab_obj is not None or abil_id in self.engraving_abilities:
                _, txt = self.resolve_main_engraving(ab_obj, fallback_id=abil_id, fallback_level=level)
                return txt
            else:
                row = self.engraving_mutates.get(abil_id)
        if row is None and slot_name != "刻印":
            row = self.abilities.get(abil_id)
        if not isinstance(row, dict):
            return ""
        txt = row.get("text") or ""
        return " ".join(str(txt).split())

    def quest_label(self, quest_id):
        q = self.quests.get(quest_id)
        if not q:
            return f"Quest #{quest_id}"
        name = (q.get("name") or "").strip()
        code = (q.get("code") or "").strip()
        ch = self.chapters.get(q.get("chapter"))
        ch_name = ((ch.get("title") or ch.get("name") or "").strip()) if ch else ""
        parts = []
        if ch_name:
            parts.append(ch_name)
        if code:
            parts.append(code)
        if name:
            parts.append(name)
        label = " / ".join(parts) if parts else f"Quest #{quest_id}"
        extras = []
        adv_attr = q.get("advantageAttributeId")
        if adv_attr and adv_attr in self.attributes:
            extras.append(f"推荐属性:{self.attributes[adv_attr]}")
        adv_def = q.get("advantageDefenseType")
        if adv_def and adv_def in DEF_TYPE_LABEL and adv_def != 0:
            extras.append(f"敌防倾向:{DEF_TYPE_LABEL[adv_def]}")
        ep = (q.get("enemyTotalPower") or "").strip()
        if ep:
            extras.append(f"参考战力:{ep}")
        if extras:
            return f"{label} ({', '.join(extras)})"
        return label


# ---------------------------------------------------------------------------
# Export discovery & multi-wave run grouping
# ---------------------------------------------------------------------------

def list_exports(exports_dir, quest=None):
    pattern = os.path.join(exports_dir, f"battle_{quest}_*.json" if quest is not None else "battle_*.json")
    files = glob.glob(pattern)
    files.sort(key=lambda p: (os.path.getmtime(p), p), reverse=True)
    return files


def resolve_battle_path(spec, exports_dir):
    if os.path.isfile(spec):
        return os.path.abspath(spec)
    cand = os.path.join(exports_dir, spec)
    if os.path.isfile(cand):
        return os.path.abspath(cand)
    # Match by battleRef id suffix or substring
    for p in list_exports(exports_dir):
        if spec in os.path.basename(p):
            return os.path.abspath(p)
    raise FileNotFoundError(f"battle export not found: {spec}")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def find_run_siblings(primary_path, primary_data, exports_dir):
    run_info = primary_data.get("run") or {}
    run_id = run_info.get("id")
    quest = primary_data.get("quest")
    if run_id is None or quest is None:
        return [(primary_path, primary_data)]
    base_mtime = os.path.getmtime(primary_path)
    siblings = []
    # Only inspect nearby exports of the same quest within +/- 20 min to stay fast
    for p in list_exports(exports_dir, quest=quest):
        if os.path.abspath(p) == os.path.abspath(primary_path):
            siblings.append((p, primary_data))
            continue
        if abs(os.path.getmtime(p) - base_mtime) > 1200:
            continue
        try:
            d = load_json(p)
        except Exception:
            continue
        r = d.get("run") or {}
        if r.get("id") == run_id and d.get("quest") == quest:
            siblings.append((p, d))
    siblings.sort(key=lambda item: ((item[1].get("run") or {}).get("seq", 0), item[1].get("started", ""), item[0]))
    return siblings


def find_previous_battle(current_paths, quest, exports_dir, min_duration=1.0):
    excluded = {os.path.abspath(p) for p in current_paths}
    cur_oldest_mtime = min(os.path.getmtime(p) for p in current_paths)
    for p in list_exports(exports_dir, quest=quest):
        ap = os.path.abspath(p)
        if ap in excluded:
            continue
        if os.path.getmtime(ap) >= cur_oldest_mtime:
            continue
        try:
            d = load_json(ap)
        except Exception:
            continue
        if (d.get("duration") or 0) >= min_duration and ((d.get("totals") or {}).get("dealt", 0) > 0):
            return ap, d
    return None, None


# ---------------------------------------------------------------------------
# Deterministic analytics over one export (or a merged multi-wave run)
# ---------------------------------------------------------------------------

def _fmt_pct(num, den):
    if not den:
        return "-"
    return f"{(num * 100.0 / den):.1f}%"


def _safe_mean(vals):
    return sum(vals) / len(vals) if vals else None


def _actor_survival_view(actor, duration):
    sv = actor.get("survival")
    if isinstance(sv, dict):
        return {
            "minHpPct": sv.get("minHpPct"),
            "endHpPct": sv.get("endHpPct"),
            "dead": bool(sv.get("dead")),
            "deathCount": int(sv.get("deathCount") or 0),
            "deathTime": sv.get("deathTime"),
            "source": "survival",
        }
    # Fallback for pre-P2 exports: infer from per-second hpPct (stored in 0.1% units, 0..1000).
    # Pre-P2 plugins only sampled hpPct for allies (team == 1); enemy arrays are placeholders.
    hp_arr = actor.get("hpPct") or []
    if hp_arr and actor.get("team") == 1 and len(hp_arr) > 1:
        pcts = [x / 10.0 for x in hp_arr]
        min_p = min(pcts)
        end_p = pcts[-1]
        death_t = None
        for idx, val in enumerate(pcts):
            if val <= 0.0:
                death_t = float(idx)
                break
        return {
            "minHpPct": min_p,
            "endHpPct": end_p,
            "dead": end_p <= 0.0,
            "deathCount": 1 if death_t is not None else 0,
            "deathTime": death_t,
            "source": "hpPct-inferred",
        }
    return {
        "minHpPct": None,
        "endHpPct": None,
        "dead": False,
        "deathCount": 0,
        "deathTime": None,
        "source": "none",
    }


def _classify_hit_crit(ev):
    """Return (is_crit, crit_mult, source) where source is 'obs', 'inf', or 'none'.

    Prefers real runtime crit telemetry (critObserved in 1/2 or crit==True from v1.7.65+);
    for legacy exports where critObserved==0, infers from nominal/theory (avoiding Boss HP-bar
    overflow clamping on residual = applied/theory).
    """
    calc = ev.get("calc") if isinstance(ev.get("calc"), dict) else {}
    cd_raw = calc.get("critDamageRate")
    cd_mult = (float(cd_raw) / 100.0) if isinstance(cd_raw, (int, float)) and cd_raw > 100 else 1.5

    co = int(ev.get("critObserved") or 0)
    if co in (1, 2):
        is_c = (co == 2)
        return is_c, (cd_mult if is_c else 1.0), "obs"
    if ev.get("crit") is True:
        return True, cd_mult, "obs"

    theory = calc.get("theory")
    nom = ev.get("nominal")
    if nom is None:
        nom = ev.get("amount")
    crit_rate = calc.get("critRate")
    if (
        isinstance(theory, (int, float)) and theory > 0
        and isinstance(nom, (int, float)) and nom > 0
        and cd_mult > 1.05
        and (crit_rate is None or crit_rate > 0)
    ):
        ratio = float(nom) / float(theory)
        if max(1.35, cd_mult * 0.85) <= ratio <= cd_mult * 1.25:
            return True, cd_mult, "inf"
        if 0.70 <= ratio <= 1.25:
            return False, 1.0, "inf"
    return False, 1.0, "none"


def _collect_event_metrics(events, ally_keys, actor_by_key=None):
    """Per-attacker formula & crit/defense/multiplier breakdown + 20s buckets from events[]."""
    by_atk = collections.defaultdict(lambda: {
        "crit_yes": 0,
        "crit_obs": 0,
        "crit_inf_yes": 0,
        "crit_inf_obs": 0,
        "powers": [],
        "def_ratios": [],
        "dealt_mults": [],
        "taken_mults": [],
        "crit_dmgs": [],
        "attr_mults": [],
        "residuals": [],
        "nominal_sum": 0,
        "amount_sum": 0,
        "no_crit_nom_sum": 0.0,
        "crit_bonus_nom_sum": 0.0,
        "overflow_sum": 0,
        "overflow_hits": 0,
        "min_guarantee_hits": 0,
        "calc_hits": 0,
        "hit_count": 0,
        "fold_kinds": collections.Counter(),
        "skill_kind_nom": collections.Counter(),
    })
    buckets_20s = {}
    crit_src_counts = collections.Counter()

    for ev in events:
        if ev.get("type") != "dmg":
            continue
        if ev.get("friendly"):
            continue
        ak = ev.get("atkKey")
        if ak is None or ak not in ally_keys:
            continue
        st = by_atk[ak]
        amt = int(ev.get("amount") or 0)
        nom = int(ev.get("nominal") or amt)
        st["amount_sum"] += amt
        st["nominal_sum"] += nom
        st["hit_count"] += 1
        if nom > amt:
            st["overflow_sum"] += (nom - amt)
            st["overflow_hits"] += 1

        skind = ev.get("skillKind")
        if skind:
            st["skill_kind_nom"][skind] += nom

        is_c, c_mult, c_src = _classify_hit_crit(ev)
        crit_src_counts[c_src] += 1
        if c_src == "obs":
            st["crit_obs"] += 1
            if is_c:
                st["crit_yes"] += 1
        elif c_src == "inf":
            st["crit_inf_obs"] += 1
            if is_c:
                st["crit_inf_yes"] += 1

        no_crit_nom = (nom / c_mult) if (is_c and c_mult > 1.0) else float(nom)
        crit_bonus_nom = float(nom) - no_crit_nom
        st["no_crit_nom_sum"] += no_crit_nom
        st["crit_bonus_nom_sum"] += crit_bonus_nom

        t_val = float(ev.get("t") or 0.0)
        b_start = int(max(0.0, t_val) // 20) * 20
        bk = buckets_20s.get(b_start)
        if bk is None:
            bk = {"nom": 0.0, "noCrit": 0.0, "critBonus": 0.0, "hits": 0, "byUnit": collections.Counter()}
            buckets_20s[b_start] = bk
        bk["nom"] += nom
        bk["noCrit"] += no_crit_nom
        bk["critBonus"] += crit_bonus_nom
        bk["hits"] += 1
        uname = ev.get("attacker") or ((actor_by_key or {}).get(ak) or {}).get("name") or f"#{ak}"
        bk["byUnit"][uname] += no_crit_nom

        calc = ev.get("calc")
        if isinstance(calc, dict):
            st["calc_hits"] += 1
            pw = calc.get("power")
            if isinstance(pw, (int, float)) and pw > 0:
                st["powers"].append(pw)
                ed = calc.get("effectiveDefense")
                if isinstance(ed, (int, float)) and ed >= 0:
                    st["def_ratios"].append(min(1.0, ed / pw))
                base = calc.get("base")
                if isinstance(base, (int, float)) and base <= pw * 0.055:
                    st["min_guarantee_hits"] += 1
            dm = calc.get("dealtMult")
            if isinstance(dm, (int, float)) and dm > 0:
                st["dealt_mults"].append(dm)
            tm = calc.get("takenMult")
            if isinstance(tm, (int, float)) and tm > 0:
                st["taken_mults"].append(tm)
            cd = calc.get("critDamageRate")
            if isinstance(cd, (int, float)) and cd > 0:
                st["crit_dmgs"].append(cd)
            am = calc.get("attrMult")
            if isinstance(am, (int, float)) and am > 0:
                st["attr_mults"].append(am)
            res = calc.get("residual")
            if isinstance(res, (int, float)) and res > 0:
                st["residuals"].append(res)
            for fstep in calc.get("fold") or []:
                if isinstance(fstep, dict):
                    k = fstep.get("kind") or "?"
                    st["fold_kinds"][k] += 1
    return by_atk, buckets_20s, crit_src_counts


def _fold_label_matches_status(label, st_name):
    """True if a calc.fold label describes a conditional bonus tied to status `st_name`."""
    if not label or st_name not in label:
        return False
    # Avoid false match on artifact names like [腐食の毒薬] when st_name == '毒'
    return any(
        tok in label
        for tok in (f"{st_name}状態", f"{st_name}/", f"/{st_name}", f"{st_name}と", f"と{st_name}", f"{st_name}・", f"・{st_name}")
    )


def _analyze_status_and_block_gaps(events, ally_keys, enemy_actors, duration):
    """Compute damage-weighted uptime, >=0.4s gap windows, and non-crit team damage lost
    for key ailments (毒/凍結/火傷) and frontline block-granted vulnerability (vicGiveApplied).
    """
    boss_keys = {a.get("key") for a in enemy_actors if a.get("kind") == "Boss"}
    # Detect enemy team-wide status-gated damage reduction passives (e.g. ク＝ルヴィ 多面体素粒子の噴出 id=20068:
    # -40% damage taken while Frozen / -40% while Petrified) so gap-loss computes NET multiplier instead of
    # over-reporting raw attacker-side +30% freeze bonus as a positive "loss" when net factor is < 1.0.
    enemy_status_dr = {}
    for ea in (enemy_actors or []):
        for ab in ea.get("abilities") or []:
            if (ab.get("slotName") in ("神器", "刻印")) or (ab.get("slot") in (9, 10)):
                continue
            ab_id = ab.get("id")
            ab_txt = str(ab.get("name") or "") + str(ab.get("desc") or "")
            for tl in ab.get("talents") or []:
                if tl.get("type") == 1006:
                    pv = float((tl.get("p") or [0])[0])
                    cond = str(tl.get("cond") or "")
                    if pv > 0.0 and (ab_id == 20068 or "多面体" in ab_txt or (("凍結" in ab_txt or "石化" in ab_txt) and "GiveTalent" in cond)):
                        dr_fac = max(0.10, 1.0 - pv / 100.0)
                        if ab_id == 20068 or "凍結" in ab_txt or "GiveTalent(2)" in cond:
                            enemy_status_dr["凍結"] = min(enemy_status_dr.get("凍結", 1.0), dr_fac)
                        if ab_id == 20068 or "石化" in ab_txt or "GiveTalent(1)" in cond:
                            enemy_status_dr["石化"] = min(enemy_status_dr.get("石化", 1.0), dr_fac)
    hits = []
    seen_statuses = set()
    give_samples = []  # (vicGiveApplied, give_mult)
    # Per-(status, atkKey) observed conditional multiplier samples from calc.fold
    status_mult_samples = collections.defaultdict(lambda: collections.defaultdict(list))

    for ev in events:
        if ev.get("type") != "dmg" or ev.get("friendly"):
            continue
        ak = ev.get("atkKey")
        if ak is None or ak not in ally_keys:
            continue
        vk = ev.get("vicKey")
        if boss_keys and vk not in boss_keys:
            continue
        calc = ev.get("calc")
        if not isinstance(calc, dict):
            continue
        t = float(ev.get("t") or 0.0)
        nom = float(ev.get("nominal") or ev.get("amount") or 0.0)
        if nom <= 0:
            continue
        is_c, c_mult, _ = _classify_hit_crit(ev)
        no_crit = (nom / c_mult) if (is_c and c_mult > 1.0) else nom
        vsts = set(calc.get("victimStatuses") or [])
        seen_statuses.update(vsts)
        vg = int(calc.get("vicGiveApplied") or 0)

        # Extract exact multipliers from calc.fold for active statuses & block-granted debuffs
        fold = calc.get("fold") or []
        if vsts and fold:
            for st_name in vsts:
                if st_name not in ("毒", "凍結", "火傷"):
                    continue
                m_st = 1.0
                for fs in fold:
                    if not isinstance(fs, dict):
                        continue
                    lbl = str(fs.get("label") or "")
                    if not _fold_label_matches_status(lbl, st_name):
                        continue
                    fac = float(fs.get("factor") or 1.0)
                    if fac <= 1.0:
                        continue
                    if "それぞれ" in lbl:
                        pm = re.search(r"\+(\d+(?:\.\d+)?)[%％]", lbl)
                        if pm:
                            m_st *= (1.0 + float(pm.group(1)) / 100.0)
                        else:
                            n_act = max(1, sum(1 for s0 in ("毒", "凍結", "火傷") if s0 in vsts and _fold_label_matches_status(lbl, s0)))
                            m_st *= (fac ** (1.0 / n_act))
                    else:
                        m_st *= fac
                if m_st > 1.001:
                    status_mult_samples[st_name][ak].append(m_st)

        if vg > 0:
            g_mult = 1.0
            for fs in fold:
                if isinstance(fs, dict) and fs.get("side") == "vic" and "(赋予)" in str(fs.get("label") or ""):
                    fac = float(fs.get("factor") or 1.0)
                    if fac > 1.0:
                        g_mult *= fac
            if g_mult <= 1.001:
                g_mult = 1.1 ** vg
            give_samples.append((vg, g_mult))

        hits.append((t, ak, no_crit, vsts, vg))

    if len(hits) < 10:
        return []
    hits.sort(key=lambda x: x[0])

    # Median per-attacker multiplier for each status
    status_atk_mult = {}
    for st_name, by_a in status_mult_samples.items():
        status_atk_mult[st_name] = {ak: statistics.median(vals) for ak, vals in by_a.items() if vals}

    results = []

    def _eval_condition(cond_name, pred_fn, mult_fn):
        first_idx = next((i for i, h in enumerate(hits) if pred_fn(h)), None)
        if first_idx is None:
            return None
        first_t = hits[first_idx][0]
        tail = hits[first_idx:]
        tot_nc = 0.0
        cov_nc = 0.0
        cov_hits = 0
        total_lost = 0.0
        gaps = []
        in_gap = False
        g_start = 0.0
        g_end = 0.0
        g_hits = 0
        g_nc = 0.0
        g_lost = 0.0

        def _flush_gap():
            nonlocal in_gap, g_start, g_end, g_hits, g_nc, g_lost
            if in_gap:
                gdur = max(0.0, g_end - g_start)
                if gdur >= 0.4 or g_hits >= 5:
                    gaps.append({
                        "start": g_start,
                        "end": g_end,
                        "dur": gdur,
                        "hits": g_hits,
                        "noCritDmg": g_nc,
                        "lost": g_lost,
                    })
            in_gap = False
            g_hits = 0
            g_nc = 0.0
            g_lost = 0.0

        for h in tail:
            t, ak, nc, vsts, vg = h
            tot_nc += nc
            if pred_fn(h):
                cov_nc += nc
                cov_hits += 1
                _flush_gap()
            else:
                m_extra = max(0.0, mult_fn(h) - 1.0)
                lost_h = nc * m_extra
                total_lost += lost_h
                if not in_gap:
                    in_gap = True
                    g_start = t
                g_end = t
                g_hits += 1
                g_nc += nc
                g_lost += lost_h
        _flush_gap()
        gaps.sort(key=lambda g: (g["lost"], g["dur"]), reverse=True)
        return {
            "name": cond_name,
            "firstT": first_t,
            "dmgUptime": (cov_nc / tot_nc) if tot_nc > 0 else 0.0,
            "hitUptime": (cov_hits / len(tail)) if tail else 0.0,
            "totalLost": total_lost,
            "gapCount": len(gaps),
            "gaps": gaps[:4],
        }

    for st_name in ("毒", "凍結", "火傷"):
        if st_name not in seen_statuses:
            continue
        m_map = status_atk_mult.get(st_name) or {}
        dr_fac = enemy_status_dr.get(st_name, 1.0)
        cond_lbl = f"{st_name}(敌反制×{dr_fac:.2f})" if dr_fac < 0.999 else st_name
        row = _eval_condition(
            cond_lbl,
            lambda h, s=st_name: s in h[3],
            lambda h, mm=m_map, dr=dr_fac: mm.get(h[1], 1.0) * dr,
        )
        if row:
            row["enemyCounterDR"] = dr_fac
            results.append(row)

    if len(give_samples) >= 5:
        max_vg = max(vg for vg, _ in give_samples)
        full_mults = [gm for vg, gm in give_samples if vg == max_vg]
        full_give_mult = statistics.median(full_mults) if full_mults else (1.1 ** max_vg)
        row_g = _eval_condition(
            f"阻挡赋予易伤(×{full_give_mult:.2f})",
            lambda h: h[4] > 0,
            lambda h, fm=full_give_mult: fm,
        )
        if row_g:
            row_g["canonical"] = "阻挡赋予易伤"
            results.append(row_g)

    return results


def _detect_swallowed_as1(skill_rows):
    """Detect abnormally long gaps between consecutive AS1 casts (e.g. swallowed by an overlapping OS)."""
    by_unit = collections.defaultdict(lambda: {"as1": [], "os": [], "as1_skill": ""})
    for sr in skill_rows or []:
        u = sr.get("unit") or ""
        if not u:
            continue
        kind = sr.get("kind") or ""
        ts = sorted(float(x) for x in (sr.get("t") or []) if x is not None)
        if kind == "自动1" and ts:
            by_unit[u]["as1"].extend(ts)
            if not by_unit[u]["as1_skill"]:
                by_unit[u]["as1_skill"] = sr.get("skill") or "AS1"
        elif kind == "奥义" and ts:
            by_unit[u]["os"].extend(ts)

    alerts = []
    for u, info in by_unit.items():
        as1_ts = sorted(info["as1"])
        os_ts = sorted(info["os"])
        if len(as1_ts) < 3:
            continue
        gaps = [as1_ts[i + 1] - as1_ts[i] for i in range(len(as1_ts) - 1)]
        med = statistics.median(gaps)
        if med <= 0.5:
            continue
        thresh = max(med * 1.7, med + 4.0)
        for i, g in enumerate(gaps):
            if g >= thresh:
                t0, t1 = as1_ts[i], as1_ts[i + 1]
                os_in = [ot for ot in os_ts if (t0 + 0.3) <= ot <= (t1 - 0.3)]
                alerts.append({
                    "unit": u,
                    "skill": info["as1_skill"],
                    "start": t0,
                    "end": t1,
                    "gap": g,
                    "medianGap": med,
                    "osInGap": os_in,
                    "swallowedByOs": bool(os_in),
                })
    alerts.sort(key=lambda x: (not x["swallowedByOs"], -x["gap"]))
    return alerts


def _analyze_burst_alignment(events, ally_rows, skill_rows, duration):
    """Analyze top carry OS burst windows: non-crit output, avg ATK/DM/TM, and status coverage."""
    os_by_unit = {}
    for sr in skill_rows or []:
        if sr.get("kind") == "奥义" and (sr.get("t") or []):
            u = sr.get("unit") or ""
            os_by_unit[u] = {
                "skill": sr.get("skill") or "奥义",
                "t": sorted(float(x) for x in sr["t"] if x is not None),
            }
    if not os_by_unit:
        return []

    # Group non-summon ally keys by unit name & pick top 2 carries by nominal/direct who cast OS
    unit_keys = collections.defaultdict(set)
    unit_score = collections.defaultdict(float)
    unit_os_dur = {}
    for r in ally_rows:
        if r["summon"]:
            continue
        u = r["name"]
        if u not in os_by_unit:
            continue
        unit_keys[u].add(r["key"])
        unit_score[u] += r.get("nominal", r["direct"])
        prof = r.get("profile") or {}
        for sk in prof.get("skills") or []:
            if sk.get("kind") == "奥义" and (sk.get("duration") or 0) > 0:
                unit_os_dur[u] = max(3.0, min(25.0, float(sk["duration"])))

    top_carries = sorted(unit_keys.keys(), key=lambda u: unit_score[u], reverse=True)[:2]
    if not top_carries:
        return []

    out = []
    for u in top_carries:
        ks = unit_keys[u]
        os_info = os_by_unit[u]
        os_dur = unit_os_dur.get(u, 12.0)
        u_evs = [
            ev for ev in events
            if ev.get("type") == "dmg" and not ev.get("friendly") and ev.get("atkKey") in ks
        ]
        if not u_evs:
            continue
        wins = []
        for idx, t0 in enumerate(os_info["t"]):
            t1 = min(duration, t0 + os_dur)
            if idx + 1 < len(os_info["t"]):
                t1 = min(t1, os_info["t"][idx + 1] - 0.05)
            w_nom = 0.0
            w_nc = 0.0
            w_hits = 0
            atks, dms, tms = [], [], []
            st_cnt = collections.Counter()
            for ev in u_evs:
                tv = float(ev.get("t") or 0.0)
                if not (t0 <= tv <= t1):
                    continue
                nom = float(ev.get("nominal") or ev.get("amount") or 0.0)
                is_c, c_mult, _ = _classify_hit_crit(ev)
                w_nom += nom
                w_nc += (nom / c_mult) if (is_c and c_mult > 1.0) else nom
                w_hits += 1
                calc = ev.get("calc") or {}
                ap = calc.get("attackPower") or calc.get("power")
                if isinstance(ap, (int, float)) and ap > 0:
                    atks.append(float(ap))
                dm = calc.get("dealtMult")
                if isinstance(dm, (int, float)) and dm > 0:
                    dms.append(float(dm))
                tm = calc.get("takenMult")
                if isinstance(tm, (int, float)) and tm > 0:
                    tms.append(float(tm))
                for s0 in calc.get("victimStatuses") or []:
                    st_cnt[s0] += 1
            if w_hits == 0:
                continue
            wins.append({
                "start": t0,
                "end": t1,
                "hits": w_hits,
                "nom": w_nom,
                "noCrit": w_nc,
                "avgAtk": _safe_mean(atks),
                "avgDM": _safe_mean(dms),
                "avgTM": _safe_mean(tms),
                "statusPct": {s: st_cnt[s] * 100.0 / w_hits for s in ("毒", "凍結", "火傷") if st_cnt[s] > 0},
                "lowAtk": False,
            })
        if len(wins) >= 2:
            valid_atks = [w["avgAtk"] for w in wins if w["avgAtk"] is not None]
            if valid_atks:
                best_atk = max(valid_atks)
                for w in wins:
                    if w["avgAtk"] is not None and w["avgAtk"] < best_atk * 0.80:
                        w["lowAtk"] = True
        if wins:
            out.append({"unit": u, "skill": os_info["skill"], "osDur": os_dur, "windows": wins})
    return out


def _detect_dead_talents(actor, master):
    """Find equipped abilities whose trigger-type talents never activated (delta == 0)."""
    used_triples = set()
    used_pairs_noslot = set()
    for t in actor.get("talents") or []:
        if (t.get("delta") or 0) > 0 or (t.get("prop") or 0) > 0 or (t.get("agg") or 0) > 0:
            tslot = t.get("slot")
            if tslot is not None:
                used_triples.add((tslot, t.get("abilityId"), t.get("i")))
            else:
                used_pairs_noslot.add((t.get("abilityId"), t.get("i")))

    dead = []
    for ab in actor.get("abilities") or []:
        slot_name = ab.get("slotName") or f"slot{ab.get('slot')}"
        if slot_name not in ("神器", "刻印", "专用武器", "潜在"):
            continue
        ab_slot = ab.get("slot")
        ab_id = ab.get("id")
        ab_name = ab.get("name") or f"#{ab_id}"
        is_eng_mut = (slot_name == "刻印" and not master.is_main_engraving(ab))
        talents = ab.get("talents") or []
        if not talents:
            continue
        trigger_total = 0
        trigger_zero = 0
        zero_conds = []
        for t in talents:
            timing = str(t.get("timing") or "")
            cond = str(t.get("cond") or "")
            # Always-on passive stat/modifier without condition, or GiveTalent effects transferred
            # to targets/enemies (whose runtime counters live on the target, not the caster), never
            # increment caster actor.talents[] counters and must not false-alarm as dead talents.
            is_passive_only = (any(w in timing for w in PASSIVE_TIMING_WORDS) and not cond) or ("GiveTalent" in cond)
            if is_passive_only:
                continue
            trigger_total += 1
            activated = (
                (ab_slot, ab_id, t.get("i")) in used_triples
                or (ab_id, t.get("i")) in used_pairs_noslot
            )
            if not activated:
                trigger_zero += 1
                if cond:
                    zero_conds.append(cond)
                elif timing:
                    zero_conds.append(timing)
        if trigger_total > 0 and trigger_zero == trigger_total:
            ab_txt = master.ability_text(slot_name, ab_id, ab.get("level", 0), ab_obj=ab)[:90]
            if ab_txt == str(ab_name).strip():
                ab_txt = ""
            cond_set = sorted(set(zero_conds))[:3]
            sv_a = actor.get("survival") or {}
            a_deaths = int(sv_a.get("deathCount") or (1 if sv_a.get("dead") else 0))
            a_min_hp = sv_a.get("minHpPct")
            ab_tids = {t.get("type") for t in (ab.get("talents") or []) if t.get("type") is not None}
            safety_note = ""
            if cond_set and all(c == "Dead" for c in cond_set) and a_deaths == 0:
                safety_note = "保底生存词条(本场0退场，若已有即复活先拦住归0则不会走到退场回归；非必洗废词条)"
            elif 1041 in ab_tids and a_deaths == 0:
                safety_note = "保底即复活词条(本场0阵亡未触发复活，属生存保险；非必洗废词条)"
            elif cond_set and all(c.startswith("HpRate(") for c in cond_set) and a_min_hp is not None:
                m_thr = re.search(r"HpRate\((\d+)\)", cond_set[0])
                if m_thr and float(a_min_hp) > float(m_thr.group(1)):
                    safety_note = f"保底生存词条(本场最低血{float(a_min_hp):.0f}%未触及≤{m_thr.group(1)}%阈值；非必洗废词条)"
            dead.append({
                "slot": slot_name,
                "name": ab_name,
                "id": ab_id,
                "level": ab.get("level", 0),
                "isMutate": is_eng_mut,
                "conds": cond_set,
                "text": ab_txt,
                "isSafetyNet": bool(safety_note),
                "safetyNote": safety_note,
            })
    return dead


def _parse_ver_tuple(vstr):
    nums = [int(x) for x in re.findall(r"\d+", str(vstr or ""))]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])


def check_export_integrity(data):
    """C5: Single-export IL2CPP health gate (duplicate Player rows, ghost-row spikes, readErrors, missing liveStart)."""
    issues = []
    if not isinstance(data, dict):
        return issues
    actors = data.get("actors") or []
    dur = float(data.get("duration") or 0.0)
    ver_t = _parse_ver_tuple(data.get("version"))

    # 1) DUP_PLAYER_ACTOR: same (team, unitId) appearing >= 2 times on non-summon kind=="P"
    player_counts = collections.defaultdict(list)
    for a in actors:
        if a.get("kind") != "P" or a.get("summon"):
            continue
        prof = a.get("profile") or {}
        uid = prof.get("unitId")
        if uid is None:
            continue
        team = a.get("team")
        player_counts[(team, uid)].append(str(a.get("name") or f"#{a.get('key')}"))
    dups = [(k, v) for k, v in sorted(player_counts.items()) if len(v) >= 2]
    if dups:
        sample_s = ", ".join(f"T{t}:uid{uid}({names[0]})×{len(names)}" for (t, uid), names in dups[:4])
        issues.append({
            "code": "DUP_PLAYER_ACTOR",
            "severity": "ERROR",
            "detail": f"同队重复 Player 记录 {len(dups)} 组（{sample_s}）",
        })

    # 2) GHOST_ROW_SPIKE: non-citadel actors with D=0 & T=0 & H=0 & Shield=0 ratio > 25% and count >= 3
    shield_abs_by_key = {}
    st_blk = data.get("shieldTrace")
    if isinstance(st_blk, dict):
        for su in (st_blk.get("units") or []):
            k = su.get("key")
            if k is not None:
                shield_abs_by_key[k] = max(shield_abs_by_key.get(k, 0.0), float(su.get("absorbed") or 0.0))
    non_cit = [a for a in actors if a.get("kind") != "C"]
    ghost_rows = [
        a for a in non_cit
        if float(a.get("dealt") or 0.0) <= 0.0
        and float(a.get("taken") or 0.0) <= 0.0
        and float(a.get("heal") or 0.0) <= 0.0
        and float(a.get("healingGiven") or 0.0) <= 0.0
        and shield_abs_by_key.get(a.get("key"), 0.0) <= 0.0
    ]
    if non_cit and len(ghost_rows) >= 3 and (len(ghost_rows) / len(non_cit)) > 0.25:
        issues.append({
            "code": "GHOST_ROW_SPIKE",
            "severity": "ERROR",
            "detail": f"全零幽灵行异常偏高 {len(ghost_rows)}/{len(non_cit)} ({len(ghost_rows)/len(non_cit)*100:.0f}%)",
        })

    # 3) PROFILE_READ_ERRORS: any non-summon Player actor profile.readErrors > 0
    err_actors = [
        str(a.get("name") or f"#{a.get('key')}")
        for a in actors
        if a.get("kind") == "P" and not a.get("summon")
        and int((a.get("profile") or {}).get("readErrors") or 0) > 0
    ]
    if err_actors:
        issues.append({
            "code": "PROFILE_READ_ERRORS",
            "severity": "WARN",
            "detail": f"存在 {len(err_actors)} 条 profile.readErrors ({', '.join(err_actors[:4])})",
        })

    # 4) LIVESTART_MISSING: version >= 1.7.69, duration > 5.0s, any ally non-summon Player missing liveStart
    if ver_t >= (1, 7, 69) and dur > 5.0:
        ally_ls = {}
        ally_nm = {}
        for a in actors:
            if a.get("team") != 1 or a.get("kind") != "P" or a.get("summon"):
                continue
            prof = a.get("profile") or {}
            uid = prof.get("unitId") or a.get("name") or a.get("key")
            ls = prof.get("liveStart")
            has_ls = isinstance(ls, dict) and float(ls.get("maxLife") or 0.0) > 0.0
            ally_ls[uid] = ally_ls.get(uid, False) or has_ls
            ally_nm[uid] = str(a.get("name") or f"#{uid}")
        missing_ls = [ally_nm[u] for u, ok in ally_ls.items() if not ok]
        if missing_ls:
            issues.append({
                "code": "LIVESTART_MISSING",
                "severity": "WARN",
                "detail": f"我方 {len(missing_ls)} 名主战角色缺失开局 liveStart ({', '.join(missing_ls[:4])})",
            })

    return issues


def _peak_burst_windows(actors, duration, win_sec=5, top_n=3):
    ally_actors = [a for a in actors if a.get("team") == 1 and not a.get("summon")]
    max_s = max((len(a.get("perSecDamage") or []) for a in ally_actors), default=0)
    if max_s == 0:
        return []
    sec_tot = [0] * max_s
    for a in ally_actors:
        arr = a.get("perSecDamage") or []
        for i, v in enumerate(arr):
            sec_tot[i] += int(v or 0)
    total_dmg = sum(sec_tot)
    if total_dmg <= 0:
        return []
    # Greedy non-overlapping windows
    picked = []
    used = [False] * max_s
    w = min(win_sec, max_s)
    for _ in range(top_n):
        best_sum = 0
        best_start = -1
        for s in range(0, max_s - w + 1):
            if any(used[s:s + w]):
                continue
            cur = sum(sec_tot[s:s + w])
            if cur > best_sum:
                best_sum = cur
                best_start = s
        if best_start < 0 or best_sum <= 0:
            break
        for i in range(best_start, best_start + w):
            used[i] = True
        picked.append({
            "start": best_start,
            "end": best_start + w,
            "damage": best_sum,
            "share": best_sum / total_dmg,
        })
    picked.sort(key=lambda x: x["start"])
    return picked


def analyze_single(path, data, master):
    actors = data.get("actors") or []
    events = data.get("events") or []
    duration = float(data.get("duration") or 0.0)
    quest = data.get("quest")
    totals = data.get("totals") or {}
    rec = data.get("reconcile") or {}
    contrib = data.get("contribution") or {}
    taken_sec = data.get("takenBreakdown") or {}
    skill_tl = data.get("skillTimeline") or {}
    overflow = data.get("overflowCensus") or {}
    shield_tr = data.get("shieldTrace") or {}
    enemy_shield_tr = data.get("enemyShieldTrace") or {}
    hp_tr = data.get("hpTrace") or {}
    live_range = data.get("liveRange") or {}

    actor_by_key = {a.get("key"): a for a in actors}
    ally_actors = [a for a in actors if a.get("team") == 1]
    enemy_actors = [a for a in actors if a.get("team") != 1]
    ally_keys = {a.get("key") for a in ally_actors}
    is_pve_boss = any(a.get("kind") == "Boss" for a in enemy_actors) and not any(
        a.get("kind") == "P" for a in enemy_actors
    )

    ev_metrics, buckets_20s, crit_src_counts = _collect_event_metrics(events, ally_keys, actor_by_key=actor_by_key)

    # Taken position map
    taken_pos = {}
    taken_by_key = {}
    for ta in taken_sec.get("actors") or []:
        taken_pos[ta.get("key")] = ta.get("positionLabel") or ""
        taken_by_key[ta.get("key")] = ta

    # Contribution map
    contrib_by_key = {}
    for ca in contrib.get("actors") or []:
        contrib_by_key[ca.get("key")] = ca
    contrib_total = float(contrib.get("totalDamage") or 0.0)

    # Build unified ally rows
    ally_rows = []
    for a in ally_actors:
        k = a.get("key")
        ca = contrib_by_key.get(k) or {}
        em = ev_metrics.get(k) or {}
        sv = _actor_survival_view(a, duration)
        prof = a.get("profile") if isinstance(a.get("profile"), dict) else None

        pos_label = taken_pos.get(k, "")
        if not pos_label and prof:
            pcode = prof.get("position")
            pos_label = "前衛" if pcode == 1 else ("後衛" if pcode == 2 else "")

        direct = float(ca.get("directDamage", a.get("dealt") or 0))
        total_credit = float(ca.get("totalCredit", direct))
        base_credit = float(ca.get("baseCredit", direct))
        self_credit = float(ca.get("selfRuleCredit", 0.0))
        assist_credit = float(ca.get("assistCredit", 0.0))
        recv_assist = float(ca.get("receivedAssist", 0.0))
        share = (total_credit / contrib_total) if contrib_total > 0 else 0.0

        crit_obs = em.get("crit_obs", 0)
        crit_inf_obs = em.get("crit_inf_obs", 0)
        if crit_obs > 0:
            crit_rate = em.get("crit_yes", 0) / crit_obs
            crit_src = "obs"
            crit_n = crit_obs
        elif crit_inf_obs >= 10:
            crit_rate = em.get("crit_inf_yes", 0) / crit_inf_obs
            crit_src = "inf"
            crit_n = crit_inf_obs
        else:
            crit_rate = None
            crit_src = "none"
            crit_n = 0
        avg_def_ratio = _safe_mean(em.get("def_ratios") or [])
        avg_dealt_m = _safe_mean(em.get("dealt_mults") or [])
        avg_taken_m = _safe_mean(em.get("taken_mults") or [])
        avg_crit_dmg = _safe_mean(em.get("crit_dmgs") or [])
        avg_attr_m = _safe_mean(em.get("attr_mults") or [])
        avg_power = _safe_mean(em.get("powers") or [])
        nom_sum = em.get("nominal_sum", 0)
        ov_sum = em.get("overflow_sum", 0)
        ov_ratio = (ov_sum / nom_sum) if nom_sum > 0 else 0.0
        nominal_direct = direct + ov_sum
        no_crit_nom = em.get("no_crit_nom_sum", 0.0) if nom_sum > 0 else nominal_direct
        crit_bonus_nom = em.get("crit_bonus_nom_sum", 0.0) if nom_sum > 0 else 0.0
        min_g_hits = em.get("min_guarantee_hits", 0)
        calc_hits = em.get("calc_hits", 0)

        # Bottleneck flags (deterministic, evidence-backed)
        flags = []
        if sv["deathTime"] is not None and duration > 5.0 and sv["deathTime"] < duration * 0.8:
            flags.append(f"早亡({sv['deathTime']:.1f}s)")
        elif sv["minHpPct"] is not None and sv["minHpPct"] < 25.0 and not sv["dead"]:
            flags.append(f"濒死(最低HP {sv['minHpPct']:.0f}%)")
        if direct > 0 and crit_n >= 10 and crit_rate is not None and crit_rate < 0.25:
            flags.append(f"低暴击({crit_rate * 100:.0f}%)")
        if avg_def_ratio is not None and avg_def_ratio >= 0.30:
            flags.append(f"高防减免({avg_def_ratio * 100:.0f}%)")
        if calc_hits >= 10 and (min_g_hits / calc_hits) >= 0.20:
            flags.append(f"保底刮痧({min_g_hits}/{calc_hits}击)")
        # PvE Raid Boss official final score counts overflow (nominal), so do not warn on PvE Boss overflow
        if (not is_pve_boss) and ov_sum > 0 and ov_ratio >= 0.15:
            flags.append(f"高溢出({ov_ratio * 100:.0f}%)")
        if (a.get("friendly") or 0) > 0 and (a.get("friendly") or 0) > max(10000, direct * 0.05):
            flags.append(f"友伤/反转({_fmt_num(a.get('friendly'))})")

        dead_talents = _detect_dead_talents(a, master)
        non_safety_dead = [dt for dt in dead_talents if not dt.get("isSafetyNet")]
        if non_safety_dead:
            flags.append(f"0触发词条×{len(non_safety_dead)}")

        ally_rows.append({
            "key": k,
            "name": a.get("name") or f"#{k}",
            "kind": a.get("kind") or "?",
            "summon": bool(a.get("summon")),
            "pos": pos_label or "-",
            "direct": direct,
            "nominal": nominal_direct,
            "noCritNom": no_crit_nom,
            "critBonusNom": crit_bonus_nom,
            "dps": (nominal_direct if is_pve_boss else direct) / duration if duration > 0.5 else 0.0,
            "base": base_credit,
            "self": self_credit,
            "assist": assist_credit,
            "recv": recv_assist,
            "total": total_credit,
            "share": share,
            "hits": int(a.get("hit") or em.get("hit_count", 0) or 0),
            "evHits": int(em.get("hit_count", 0)),
            "maxHit": int(a.get("maxHit") or 0),
            "taken": int(a.get("taken") or 0),
            "healGiven": int(a.get("healingGiven") or 0),
            "healTaken": int(a.get("healingTaken") or 0),
            "friendly": int(a.get("friendly") or 0),
            "critRate": crit_rate,
            "critObs": crit_n,
            "critSource": crit_src,
            "avgPower": avg_power,
            "avgDefRatio": avg_def_ratio,
            "avgDealtMult": avg_dealt_m,
            "avgTakenMult": avg_taken_m,
            "avgCritDmg": avg_crit_dmg,
            "avgAttrMult": avg_attr_m,
            "ovRatio": ov_ratio,
            "ovSum": ov_sum,
            "skillKindNom": dict(em.get("skill_kind_nom") or {}),
            "survival": sv,
            "profile": prof,
            "abilities": a.get("abilities") or [],
            "talents": a.get("talents") or [],
            "deadTalents": dead_talents,
            "flags": flags,
        })

    ally_rows.sort(key=lambda r: (r["total"], r["direct"], r["taken"]), reverse=True)

    # Enemy summary
    enemy_rows = []
    for a in enemy_actors:
        sv = _actor_survival_view(a, duration)
        prof = a.get("profile") if isinstance(a.get("profile"), dict) else None
        enemy_rows.append({
            "key": a.get("key"),
            "name": a.get("name") or f"#{a.get('key')}",
            "kind": a.get("kind") or "E",
            "dealt": int(a.get("dealt") or 0),
            "taken": int(a.get("taken") or 0),
            "hits": int(a.get("hit") or 0),
            "maxHit": int(a.get("maxHit") or 0),
            "healGiven": int(a.get("healingGiven") or 0),
            "healTaken": int(a.get("healingTaken") or 0),
            "survival": sv,
            "profile": prof,
            "abilities": a.get("abilities") or [],
        })
    enemy_rows.sort(key=lambda r: (r["kind"] == "Boss", r["taken"], r["dealt"]), reverse=True)

    # Reconcile confidence
    rec_exact = int(rec.get("exact") or 0)
    rec_approx = int(rec.get("approx") or 0)
    rec_unexp = int(rec.get("unexplained") or 0)
    rec_total = rec_exact + rec_approx + rec_unexp

    # Top links & rules
    links = sorted(contrib.get("links") or [], key=lambda x: x.get("amount", 0), reverse=True)
    rules = sorted(contrib.get("rules") or [], key=lambda x: x.get("damageEquivalent", 0), reverse=True)

    # Peak burst windows, status/block gap-loss, swallowed-AS1, and carry OS burst alignment
    bursts = _peak_burst_windows(actors, duration)
    skill_rows = skill_tl.get("rows") or []
    enemy_skill_rows = skill_tl.get("enemyRows") or []
    status_gaps = _analyze_status_and_block_gaps(events, ally_keys, enemy_actors, duration)
    swallowed_as1 = _detect_swallowed_as1(skill_rows)
    burst_align = _analyze_burst_alignment(events, ally_rows, skill_rows, duration)

    ally_ov_sum = sum(em.get("overflow_sum", 0) for em in ev_metrics.values())
    nominal_dealt = int(totals.get("dealt") or 0) + int(ally_ov_sum)
    total_no_crit_nom = sum(em.get("no_crit_nom_sum", 0.0) for em in ev_metrics.values())
    total_crit_bonus_nom = sum(em.get("crit_bonus_nom_sum", 0.0) for em in ev_metrics.values())
    total_ev_nom = sum(em.get("nominal_sum", 0) for em in ev_metrics.values())

    # Team healing totals & enemy->ally hitType (physical/magical/penetration) breakdown from events
    team_heal = {1: 0, 2: 0}
    actor_ht_by_key = {a.get("key"): ((a.get("profile") or {}).get("hitType") or 0) for a in actors}
    actor_team_by_key = {a.get("key"): a.get("team") for a in actors}
    enemy_ht_totals = collections.defaultdict(int)       # ht_bucket -> nominal
    enemy_ht_hits = collections.defaultdict(int)         # ht_bucket -> hits
    vic_ht_totals = collections.defaultdict(lambda: collections.defaultdict(int))  # vicName -> {ht_bucket: nominal}

    def _ht_bucket(ht):
        if ht in (1, 5):
            return "phys"
        if ht == 2:
            return "mag"
        if ht == 3:
            return "pen"
        return "other"

    for ev in events:
        etype = ev.get("type")
        if etype == "heal":
            vt = ev.get("vicTeam")
            if vt in team_heal:
                team_heal[vt] += int(ev.get("amount") or 0)
        elif etype == "dmg" and not ev.get("friendly"):
            at = ev.get("atkTeam") or actor_team_by_key.get(ev.get("atkKey"))
            vt = ev.get("vicTeam") or actor_team_by_key.get(ev.get("vicKey"))
            if at == 2 and vt == 1:
                calc = ev.get("calc") or {}
                ht = calc.get("hitType")
                if ht is None:
                    ht = ev.get("calcHitType")
                if ht is None:
                    ht = actor_ht_by_key.get(ev.get("atkKey"), 0)
                bk = _ht_bucket(ht)
                amt = int(ev.get("nominal") or ev.get("amount") or 0)
                if amt > 0:
                    enemy_ht_totals[bk] += amt
                    enemy_ht_hits[bk] += 1
                    vname = ev.get("victim") or (actor_by_key.get(ev.get("vicKey")) or {}).get("name") or f"#{ev.get('vicKey')}"
                    vic_ht_totals[vname][bk] += amt

    rev_info = _compute_heal_reversal_net(events, actors)
    rev_net_by_team = rev_info["netByTeam"]
    rev_casters_by_team = rev_info["castersByTeam"]
    export_integrity_issues = check_export_integrity(data)

    return {
        "path": path,
        "file": os.path.basename(path),
        "version": data.get("version") or "?",
        "battleId": (data.get("battleRef") or {}).get("id") or os.path.basename(path),
        "quest": quest,
        "questLabel": master.quest_label(quest),
        "result": data.get("result") or "None",
        "started": data.get("started") or "",
        "duration": duration,
        "run": data.get("run") or {},
        "totals": totals,
        "reconcile": {
            "exact": rec_exact,
            "approx": rec_approx,
            "unexplained": rec_unexp,
            "total": rec_total,
            "fitPct": ((rec_exact + rec_approx) * 100.0 / rec_total) if rec_total else None,
        },
        "overflow": overflow,
        "contribMethod": contrib.get("method") or "none",
        "contribSchema": contrib.get("schemaVersion") or "none",
        "contribCoverage": (contrib.get("coverage") or {}),
        "allyRows": ally_rows,
        "enemyRows": enemy_rows,
        "actorByKey": actor_by_key,
        "links": links,
        "rules": rules,
        "takenBreakdown": taken_sec,
        "skillRows": skill_rows,
        "enemySkillRows": enemy_skill_rows,
        "attemptRows": skill_tl.get("attemptRows") or [],
        "bursts": bursts,
        "shieldTrace": shield_tr,
        "enemyShieldTrace": enemy_shield_tr,
        "hpTrace": hp_tr,
        "liveRange": live_range,
        "teamHeal": team_heal,
        "healReversalNetByTeam": rev_net_by_team,
        "revCastersByTeam": rev_casters_by_team,
        "enemyHitTypeTotals": dict(enemy_ht_totals),
        "enemyHitTypeHits": dict(enemy_ht_hits),
        "vicHitTypeTotals": {k: dict(v) for k, v in vic_ht_totals.items()},
        "isPveBoss": is_pve_boss,
        "nominalDealt": nominal_dealt,
        "allyOverflowSum": int(ally_ov_sum),
        "totalEvNom": int(total_ev_nom),
        "totalNoCritNom": total_no_crit_nom,
        "totalCritBonusNom": total_crit_bonus_nom,
        "critSrcCounts": dict(crit_src_counts),
        "buckets20s": buckets_20s,
        "statusGaps": status_gaps,
        "swallowedAs1": swallowed_as1,
        "burstAlign": burst_align,
        "exportIntegrityIssues": export_integrity_issues,
    }


def _actor_build_signature(ally_rows, master=None):
    """Map actor name -> dict of equipped items/abilities for A/B diff.

    Aggregates duplicate non-summon actor keys sharing the same name (e.g. mid-battle
    re-instantiation) so totals/direct/assist/taken are summed rather than overwritten.
    """
    sig = {}
    for r in ally_rows:
        if r["summon"]:
            continue
        name = r["name"]
        ab_set = {}
        for ab in r["abilities"]:
            sn = ab.get("slotName") or f"slot{ab.get('slot')}"
            if sn == "刻印" and master is not None:
                ab_name = (ab.get("name") or "#" + str(ab.get("id"))).strip()
                if master.is_main_engraving(ab):
                    lv, txt = master.resolve_main_engraving(ab)
                    eff = f":{txt}" if txt else ""
                    label = f"{ab_name}(Lv{lv}{eff})"
                else:
                    label = f"[变异]{ab_name}"
                ab_set.setdefault(sn, []).append(label)
            elif sn in ("神器", "刻印", "专用武器", "皮肤"):
                label = f"{ab.get('name') or '#' + str(ab.get('id'))}(Lv{ab.get('level', 0)})"
                ab_set.setdefault(sn, []).append(label)
        for sn in ab_set:
            ab_set[sn].sort()
        eq_list = []
        if r["profile"] and isinstance(r["profile"].get("equips"), list):
            for eq in r["profile"]["equips"]:
                eq_list.append(f"{eq.get('name') or eq.get('itemId')}(P+{eq.get('power', 0)})")
            eq_list.sort()
        weight = (1 if ab_set else 0, r["direct"] + r["taken"] + r["total"])
        if name not in sig:
            sig[name] = {
                "abilities": ab_set,
                "equips": eq_list,
                "total": r["total"],
                "direct": r["direct"],
                "nominal": r.get("nominal", r["direct"]),
                "noCritNom": r.get("noCritNom", r.get("nominal", r["direct"])),
                "critBonusNom": r.get("critBonusNom", 0.0),
                "hits": r.get("evHits") or r.get("hits") or 0,
                "avgPower": r.get("avgPower"),
                "avgDealtMult": r.get("avgDealtMult"),
                "avgTakenMult": r.get("avgTakenMult"),
                "critRate": r.get("critRate"),
                "assist": r["assist"],
                "taken": r["taken"],
                "dps": r["dps"],
                "survival": r["survival"],
                "_primaryWeight": weight,
            }
        else:
            prev = sig[name]
            prev["total"] += r["total"]
            prev["direct"] += r["direct"]
            prev["nominal"] += r.get("nominal", r["direct"])
            prev["noCritNom"] += r.get("noCritNom", r.get("nominal", r["direct"]))
            prev["critBonusNom"] += r.get("critBonusNom", 0.0)
            prev["hits"] += (r.get("evHits") or r.get("hits") or 0)
            prev["assist"] += r["assist"]
            prev["taken"] += r["taken"]
            prev["dps"] += r["dps"]
            if weight > prev["_primaryWeight"]:
                prev["abilities"] = ab_set
                prev["equips"] = eq_list
                prev["survival"] = r["survival"]
                prev["avgPower"] = r.get("avgPower")
                prev["avgDealtMult"] = r.get("avgDealtMult")
                prev["avgTakenMult"] = r.get("avgTakenMult")
                prev["critRate"] = r.get("critRate")
                prev["_primaryWeight"] = weight
    return sig


def build_ab_diff_lines(cur, base, master=None):
    lines = []
    lines.append("## 8. A/B 对比（当前 vs 基线）")
    lines.append("")
    lines.append(f"- **当前场**：`{cur['file']}`（{cur['result']}，{cur['duration']:.1f}s，v{cur['version']}）")
    lines.append(f"- **基线场**：`{base['file']}`（{base['result']}，{base['duration']:.1f}s，v{base['version']}）")

    c_dealt = (cur["totals"].get("dealt") or 0)
    b_dealt = (base["totals"].get("dealt") or 0)
    c_nom = cur.get("nominalDealt", c_dealt)
    b_nom = base.get("nominalDealt", b_dealt)
    is_pve_cmp = bool(cur.get("isPveBoss") or base.get("isPveBoss"))
    c_dps = (c_nom if is_pve_cmp else c_dealt) / cur["duration"] if cur["duration"] > 0.5 else 0
    b_dps = (b_nom if is_pve_cmp else b_dealt) / base["duration"] if base["duration"] > 0.5 else 0
    c_taken = (cur["totals"].get("taken") or 0)
    b_taken = (base["totals"].get("taken") or 0)
    d_pct = ((c_dealt - b_dealt) * 100.0 / b_dealt) if b_dealt else 0.0
    nom_pct = ((c_nom - b_nom) * 100.0 / b_nom) if b_nom else 0.0
    dps_pct = ((c_dps - b_dps) * 100.0 / b_dps) if b_dps else 0.0
    t_pct = ((c_taken - b_taken) * 100.0 / b_taken) if b_taken else 0.0
    lines.append(
        f"- **总输出**：{_fmt_num(b_dealt)} -> **{_fmt_num(c_dealt)}** ({d_pct:+.1f}%) | "
        f"**团队 DPS**：{_fmt_num(b_dps)}/s -> **{_fmt_num(c_dps)}/s** ({dps_pct:+.1f}%) | "
        f"**总承伤**：{_fmt_num(b_taken)} -> {_fmt_num(c_taken)} ({t_pct:+.1f}%)"
    )
    if is_pve_cmp or c_nom != c_dealt or b_nom != b_dealt:
        pve_tag = "（PvE Boss 计分口径，含溢出）" if is_pve_cmp else "（含溢出）"
        lines.append(
            f"- **标称总伤{pve_tag}**：{_fmt_num(b_nom)} -> **{_fmt_num(c_nom)}** ({nom_pct:+.1f}%，差值 {c_nom - b_nom:+,.0f})"
        )

    # Non-crit base vs crit RNG decomposition
    c_ev_nom = cur.get("totalEvNom", 0)
    b_ev_nom = base.get("totalEvNom", 0)
    if c_ev_nom > 0 and b_ev_nom > 0:
        c_nc = cur.get("totalNoCritNom", 0.0)
        b_nc = base.get("totalNoCritNom", 0.0)
        c_cb = cur.get("totalCritBonusNom", 0.0)
        b_cb = base.get("totalCritBonusNom", 0.0)
        d_ev = c_ev_nom - b_ev_nom
        d_nc = c_nc - b_nc
        d_cb = c_cb - b_cb
        c_obs = (cur.get("critSrcCounts") or {}).get("obs", 0)
        b_obs = (base.get("critSrcCounts") or {}).get("obs", 0)
        src_note = "实测暴击" if (c_obs > 0 and b_obs > 0) else "名义/理论推算暴击"
        lines.append(
            f"- **直伤差值拆解（{src_note}）**：标称直伤差 **{d_ev:+,.0f}** = "
            f"**非暴击基准 {d_nc:+,.0f}**（{_fmt_num(b_nc)} → {_fmt_num(c_nc)}） + "
            f"**暴击浮动 {d_cb:+,.0f}**（{_fmt_num(b_cb)} → {_fmt_num(c_cb)}）"
        )

    csig = _actor_build_signature(cur["allyRows"], master=master)
    bsig = _actor_build_signature(base["allyRows"], master=master)
    added = sorted(set(csig) - set(bsig))
    removed = sorted(set(bsig) - set(csig))
    if added or removed:
        lines.append(f"- **阵容变化**：新增 `{', '.join(added) or '无'}` / 移除 `{', '.join(removed) or '无'}`")
    else:
        lines.append("- **阵容变化**：完全同阵容")

    # Build diffs on shared actors
    equip_diffs = []
    for name in sorted(set(csig) & set(bsig)):
        ca, ba = csig[name]["abilities"], bsig[name]["abilities"]
        diffs = []
        for sn in sorted(set(ca) | set(ba)):
            if ca.get(sn) != ba.get(sn):
                b_txt = "+".join(ba.get(sn) or ["无"])
                c_txt = "+".join(ca.get(sn) or ["无"])
                diffs.append(f"{sn}: {b_txt} -> {c_txt}")
        if csig[name]["equips"] != bsig[name]["equips"]:
            diffs.append(f"装备: {','.join(bsig[name]['equips']) or '无'} -> {','.join(csig[name]['equips']) or '无'}")
        if diffs:
            equip_diffs.append(f"  - **{name}**：{'；'.join(diffs)}")
    if equip_diffs:
        lines.append("- **配装变更**：")
        lines.extend(equip_diffs)
    else:
        lines.append("- **配装变更**：未检测到神器/刻印/专武/装备槽位变化")

    lines.append("")
    lines.append("| 角色 | 基线总贡献 | 当前总贡献 | 贡献变化 | 直伤变化 | 辅助变化 | 承伤变化 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    all_names = sorted(set(csig) | set(bsig), key=lambda n: csig.get(n, {}).get("total", 0), reverse=True)
    for n in all_names:
        c = csig.get(n)
        b = bsig.get(n)
        bt = b["total"] if b else 0
        ct = c["total"] if c else 0
        dt = ct - bt
        dd = (c["direct"] if c else 0) - (b["direct"] if b else 0)
        da = (c["assist"] if c else 0) - (b["assist"] if b else 0)
        dk = (c["taken"] if c else 0) - (b["taken"] if b else 0)
        pct_s = f" ({dt * 100.0 / bt:+.1f}%)" if bt > 0 else (" (新)" if not b else (" (撤)" if not c else ""))
        lines.append(
            f"| {n} | {_fmt_num(bt)} | {_fmt_num(ct)} | {dt:+,.0f}{pct_s} | {dd:+,.0f} | {da:+,.0f} | {dk:+,.0f} |"
        )
    lines.append("")

    # Per-unit non-crit vs crit & formula mean decomposition
    shared_non_trivial = [
        n for n in (set(csig) & set(bsig))
        if (csig[n]["nominal"] > 0 or bsig[n]["nominal"] > 0) and (csig[n]["hits"] > 0 or bsig[n]["hits"] > 0)
    ]
    if shared_non_trivial:
        shared_non_trivial.sort(key=lambda n: abs(csig[n]["nominal"] - bsig[n]["nominal"]), reverse=True)
        lines.append("### 8.1 核心输出位非暴击/暴击与乘区变化拆解")
        lines.append("")
        lines.append("| 角色 | Δ标称直伤 | Δ非暴击基准 | Δ暴击浮动 | 命中数变化 | 均攻变化 | 均增伤变化 | 均易伤变化 |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
        for n in shared_non_trivial[:8]:
            c, b = csig[n], bsig[n]
            d_n = c["nominal"] - b["nominal"]
            d_nc = c["noCritNom"] - b["noCritNom"]
            d_cb = c["critBonusNom"] - b["critBonusNom"]
            h_s = f"{b['hits']}→{c['hits']} ({c['hits'] - b['hits']:+d})"
            ap_s = f"{_fmt_num(b['avgPower'])}→{_fmt_num(c['avgPower'])}" if (b["avgPower"] and c["avgPower"]) else "-"
            dm_s = f"×{b['avgDealtMult']:.2f}→×{c['avgDealtMult']:.2f}" if (b["avgDealtMult"] and c["avgDealtMult"]) else "-"
            tm_s = f"×{b['avgTakenMult']:.2f}→×{c['avgTakenMult']:.2f}" if (b["avgTakenMult"] and c["avgTakenMult"]) else "-"
            lines.append(
                f"| {n} | {d_n:+,.0f} | {d_nc:+,.0f} | {d_cb:+,.0f} | {h_s} | {ap_s} | {dm_s} | {tm_s} |"
            )
        lines.append("")

    # 20s bucket non-crit attribution
    cbk = cur.get("buckets20s") or {}
    bbk = base.get("buckets20s") or {}
    all_b = sorted(set(cbk) | set(bbk))
    if all_b and c_ev_nom > 0 and b_ev_nom > 0:
        lines.append("### 8.2 20 秒分段非暴击基准归因")
        lines.append("")
        lines.append("| 时段 | 基线非暴 | 当前非暴 | Δ非暴击基准 | Δ暴击浮动 | 本段最大变动角色（Δ非暴） |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for bs in all_b:
            c0 = cbk.get(bs) or {"noCrit": 0.0, "critBonus": 0.0, "byUnit": {}}
            b0 = bbk.get(bs) or {"noCrit": 0.0, "critBonus": 0.0, "byUnit": {}}
            d_nc = c0["noCrit"] - b0["noCrit"]
            d_cb = c0["critBonus"] - b0["critBonus"]
            u_all = set(c0["byUnit"]) | set(b0["byUnit"])
            u_diffs = sorted(
                ((u, c0["byUnit"].get(u, 0.0) - b0["byUnit"].get(u, 0.0)) for u in u_all),
                key=lambda x: abs(x[1]),
                reverse=True,
            )[:2]
            top_u = "、".join(f"{u}({dv:+,.0f})" for u, dv in u_diffs if abs(dv) >= 1000) or "-"
            lines.append(
                f"| `{bs}s–{bs + 20}s` | {_fmt_num(b0['noCrit'])} | {_fmt_num(c0['noCrit'])} | {d_nc:+,.0f} | {d_cb:+,.0f} | {top_u} |"
            )
        lines.append("")

    # Status / block gap-loss delta
    c_sg = {(g.get("canonical") or g["name"]): g for g in (cur.get("statusGaps") or [])}
    b_sg = {(g.get("canonical") or g["name"]): g for g in (base.get("statusGaps") or [])}
    shared_sg = [k for k in ("毒", "凍結", "火傷", "阻挡赋予易伤") if k in c_sg or k in b_sg]
    if shared_sg:
        sg_parts = []
        for k in shared_sg:
            cg = c_sg.get(k)
            bg = b_sg.get(k)
            cu = f"{cg['dmgUptime'] * 100:.1f}%" if cg else "-"
            bu = f"{bg['dmgUptime'] * 100:.1f}%" if bg else "-"
            cl = cg["totalLost"] if cg else 0.0
            bl = bg["totalLost"] if bg else 0.0
            dl = cl - bl
            sg_parts.append(f"**{k}** 覆盖率 {bu}→{cu}（断档损失 {_fmt_num(bl)}→{_fmt_num(cl)}，Δ{dl:+,.0f}）")
        lines.append("- **异常/阻挡断档损失对比**：" + "；".join(sg_parts))
        lines.append("")

    return lines


def render_digest_markdown(primary, waves, master, baseline=None):
    lines = []
    # Prompt header for AI assistant
    lines.append("# DpsMeter 战后 AI 评价与配装/配队分析简报")
    lines.append("")
    lines.append("> **给 AI 的分析任务说明**：请基于下方从《邪神戦記 ルルイエ少女隊X》实机采集并确定性预计算的战斗数据，从以下 5 个维度给出具体、可验证的评价与优化建议：")
    lines.append("> 1. **战局核心瓶颈判断**（输出不足 / 生存崩盘 / 乘区失衡 / 轴不对齐，给出数据依据）；")
    lines.append("> 2. **输出与乘区优化**（指出暴击率、防减/贯通、攻增/易伤稀释、高溢出与 0 触发死词条的具体角色）；")
    lines.append("> 3. **配装调整建议**（针对神器、刻印、专武、白值装备提出替换方向）；")
    lines.append("> 4. **配队与拐链协同**（评估辅助拐量性价比、前卫承压与治疗/护盾缺口、站位或换人思路）；")
    lines.append("> 5. **下一场 A/B 验证实验**（给出 1-2 个最小改动对照方案及预期指标变化）。")
    lines.append("> *注意：数据中的会心率上限通常为 50%；PvE 讨伐 Boss 结算伤害按标称（含溢出）口径计分，无需压溢出；PvP/普通本按实际落地口径；回复反转（如 120%）机制为“先按实际缺血量回复（受最大HP封顶）、再按名义治疗量×反转倍率扣血”，未过量奶时净损血仅约 20%，满血过量奶时最高净损 120%。请不要臆造未出现在报告中的数值。*")
    lines.append("")

    # C5: Single-export IL2CPP health gate banner (zero output on clean exports)
    integrity_issues = primary.get("exportIntegrityIssues") or []
    if integrity_issues:
        summary_s = "；".join(f"`[{it['severity']}:{it['code']}]` {it['detail']}" for it in integrity_issues)
        lines.append(f"> **[导出健康度告警]** {summary_s}（离线建模/统计可能受影响，请核查插件导出质量）")
        lines.append("")

    # 1. Overview
    lines.append("## 1. 战局概览")
    lines.append("")
    t = primary["totals"]
    dur = primary["duration"]
    dealt = t.get("dealt") or 0
    taken = t.get("taken") or 0
    heal = t.get("healingGiven") or t.get("healing") or 0
    unattr = t.get("unattributedDamage") or 0
    rec = primary["reconcile"]
    fit_s = f"{rec['fitPct']:.1f}% ({rec['exact']}+{rec['approx']}/{rec['total']})" if rec["fitPct"] is not None else "N/A"
    cov = primary["contribCoverage"]
    cov_ratio = cov.get("analysisDamageCoverage")
    cov_s = f"{cov_ratio * 100:.1f}%" if isinstance(cov_ratio, (int, float)) else "N/A"

    lines.append(f"- **关卡**：{primary['questLabel']}（ID `{primary['quest']}`）")
    lines.append(f"- **结果 / 时长**：`{primary['result']}` / **{dur:.2f}s**（开战 `{primary['started']}`，插件 `v{primary['version']}`，文件 `{primary['file']}`）")
    nom_dealt = primary.get("nominalDealt", dealt)
    is_pve_boss = bool(primary.get("isPveBoss"))
    if is_pve_boss and nom_dealt > dealt:
        lines.append(
            f"- **团队汇总**：标称总伤(含溢出，PvE Boss 结算口径) **{_fmt_num(nom_dealt)}**（DPS {_fmt_num(nom_dealt / dur if dur > 0.5 else 0)}/s；落地 {_fmt_num(dealt)}）| "
            f"总承伤 **{_fmt_num(taken)}** | 总治疗 **{_fmt_num(heal)}** | 未归属 {_fmt_num(unattr)}"
        )
    else:
        lines.append(
            f"- **团队汇总**：总输出 **{_fmt_num(dealt)}**（DPS {_fmt_num(dealt / dur if dur > 0.5 else 0)}/s）| "
            f"总承伤 **{_fmt_num(taken)}** | 总治疗 **{_fmt_num(heal)}** | 未归属 {_fmt_num(unattr)}"
        )
    ov = primary["overflow"]
    if isinstance(ov, dict) and (ov.get("oversized") or 0) > 0:
        ov_nom = ov.get("nominal") or 0
        ov_land = ov.get("landed") or 0
        ov_waste = max(0, ov_nom - ov_land)
        ov_note = "（PvE Boss 结算计入溢出，无须压溢出）" if is_pve_boss else ""
        lines.append(
            f"- **溢出统计**：{ov.get('oversized')} 次溢出命中，落地 {_fmt_num(ov_land)} / 游戏名义 {_fmt_num(ov_nom)}（溢出 {_fmt_num(ov_waste)}，{_fmt_pct(ov_waste, ov_nom)}）{ov_note}"
        )
    lines.append(f"- **数据可信度**：公式对账拟合 **{fit_s}** | 归因覆盖率 **{cov_s}**（方法 `{primary['contribMethod']}` / schema `{primary['contribSchema']}`）")
    rev_net_map = primary.get("healReversalNetByTeam") or {}
    rev_casters = primary.get("revCastersByTeam") or {}
    rn_s = _format_reversal_net_summary(rev_net_map, rev_casters)
    if rn_s:
        lines.append("- **回复反转净伤害贡献（扣除强奶/窗内实奶）**：" + rn_s)

    if len(waves) > 1:
        tot_dur = sum(w["duration"] for w in waves)
        tot_dealt = sum((w["totals"].get("dealt") or 0) for w in waves)
        tot_taken = sum((w["totals"].get("taken") or 0) for w in waves)
        lines.append(
            f"- **多波次 Run 合并**（`run.id={primary['run'].get('id')}`，共 {len(waves)} 波）："
            f"累计时长 **{tot_dur:.1f}s**，累计输出 **{_fmt_num(tot_dealt)}**，累计承伤 **{_fmt_num(tot_taken)}**（下方详细诊断聚焦主波次 `seq={primary['run'].get('seq')}`）"
        )
        wave_brief = " | ".join(
            f"W{w['run'].get('seq', i)}:{w['duration']:.1f}s/{_fmt_num(w['totals'].get('dealt', 0))}/{w['result']}"
            for i, w in enumerate(waves)
        )
        lines.append(f"  - 各波次：{wave_brief}")
    lines.append("")

    # 2. Ally contribution & survival matrix
    lines.append("## 2. 我方贡献、生存与瓶颈诊断")
    lines.append("")
    lines.append("| 角色 | 站位 | 总贡献 | 占比 | 基础 | 自拐 | 辅助拐出 | 受拐 | 直伤(DPS) | 实测暴击 | 承伤/治疗 | 生存(低HP/终HP/阵亡) | 自动告警 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for r in primary["allyRows"]:
        if r["total"] <= 0 and r["direct"] <= 0 and r["taken"] <= 0 and r["healGiven"] <= 0:
            continue
        name = r["name"] + ("(召)" if r["summon"] else "")
        if r["critRate"] is not None:
            c_tag = "推" if r.get("critSource") == "inf" else str(r["critObs"])
            crit_s = f"{'~' if r.get('critSource') == 'inf' else ''}{r['critRate'] * 100:.1f}%({c_tag})"
        else:
            crit_s = "-"
        direct_disp = r.get("nominal", r["direct"]) if is_pve_boss else r["direct"]
        sv = r["survival"]
        if sv["minHpPct"] is not None:
            sv_s = f"{sv['minHpPct']:.0f}%/{sv['endHpPct']:.0f}%"
            if sv["deathTime"] is not None:
                sv_s += f"/亡@{sv['deathTime']:.1f}s"
                if sv["deathCount"] > 1:
                    sv_s += f"×{sv['deathCount']}"
        else:
            sv_s = "-"
        flags_s = "、".join(r["flags"]) if r["flags"] else "-"
        lines.append(
            f"| {name} | {r['pos']} | {_fmt_num(r['total'])} | {r['share'] * 100:.1f}% | "
            f"{_fmt_num(r['base'])} | {_fmt_num(r['self'])} | {_fmt_num(r['assist'])} | {_fmt_num(r['recv'])} | "
            f"{_fmt_num(direct_disp)}({_fmt_num(r['dps'])}/s) | {crit_s} | {_fmt_num(r['taken'])}/{_fmt_num(r['healGiven'])} | "
            f"{sv_s} | {flags_s} |"
        )
    rn_t2 = (primary.get("healReversalNetByTeam") or {}).get(2)
    if rn_t2 and rn_t2.get("hits", 0) > 0:
        c1_names = "、".join((primary.get("revCastersByTeam") or {}).get(1) or ["回复反转位"])
        top_vics = sorted((rn_t2.get("byVictim") or {}).items(), key=lambda x: -x[1]["netHpDrop"])[:3]
        vic_s = "，".join(f"{vn} 净{_fmt_num(vb['netHpDrop'])}(反噬{_fmt_num(vb['grossRevDmg'])}−奶{_fmt_num(vb['inRevHealLanded'])})" for vn, vb in top_vics)
        lines.append("")
        lines.append(
            f"> *回复反转净贡献补充（**{c1_names}**，未计入上表常规直伤）：对敌表面反噬 {_fmt_num(rn_t2['grossRevDmg'])}，"
            f"扣除反转窗内实奶 {_fmt_num(rn_t2['inRevHealLanded'])}（强奶/自回 {_fmt_num(rn_t2['selfOrForcedHealLanded'])} + 敌奶位 {_fmt_num(rn_t2['healerHealLanded'])}）后，"
            f"**真实血条净掉血 {_fmt_num(rn_t2['netHpDrop'])}**（另禁疗抵消敌方奶位 {_fmt_num(rn_t2['healerHealLanded'])}）。"
            f"分目标：{vic_s}。评估伤害贡献请以真实净掉血为准，勿直接取表面反噬总量。*"
        )
    lines.append("")

    # 3. Multiplier & formula dilution profile
    lines.append("## 3. 输出乘区与面板剖析")
    lines.append("")
    lines.append("| 角色 | 均攻(Calc) | 防减占比 | 均增伤 | 均易伤 | 均暴伤 | 均属倍 | 溢出率 | 战前面板(P2) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in primary["allyRows"]:
        if r["direct"] <= 0 and not r["profile"]:
            continue
        pw_s = _fmt_num(r["avgPower"]) if r["avgPower"] is not None else "-"
        dr_s = f"{r['avgDefRatio'] * 100:.1f}%" if r["avgDefRatio"] is not None else "-"
        dm_s = f"×{r['avgDealtMult']:.2f}" if r["avgDealtMult"] is not None else "-"
        tm_s = f"×{r['avgTakenMult']:.2f}" if r["avgTakenMult"] is not None else "-"
        cd_s = f"{r['avgCritDmg']:.0f}%" if r["avgCritDmg"] is not None else "-"
        am_s = f"×{r['avgAttrMult']:.2f}" if r["avgAttrMult"] is not None else "-"
        ov_s = f"{r['ovRatio'] * 100:.1f}%" if r["ovSum"] > 0 else "0%"
        p = r["profile"]
        if p:
            lv = p.get("live") or {}
            ht = HIT_TYPE_LABEL.get(p.get("hitType", 0), "?")
            attr = p.get("attrName") or ""
            job = p.get("job") or ""
            prof_s = (
                f"Lv{p.get('level', 0)} {attr}{ht} {job} "
                f"HP:{_fmt_num(lv.get('maxLife'))} ATK:{_fmt_num(lv.get('power'))} "
                f"物/魔防:{lv.get('def', 0)}/{lv.get('mdef', 0)} "
                f"会:{lv.get('critRate', 0)}%/{lv.get('critDmg', 0)}% 贯:{lv.get('penetration', 0)}%"
            ).strip()
        else:
            prof_s = "(旧版导出无战前面板)"
        lines.append(f"| {r['name']} | {pw_s} | {dr_s} | {dm_s} | {tm_s} | {cd_s} | {am_s} | {ov_s} | {prof_s} |")
    lines.append("")

    # 4. Synergy links & top rules
    lines.append("## 4. 辅助拐链与 Top 规则贡献")
    lines.append("")
    if primary["links"]:
        link_parts = []
        ak_map = primary["actorByKey"]
        for lk in primary["links"][:10]:
            fn = (ak_map.get(lk.get("fromKey")) or {}).get("name") or f"#{lk.get('fromKey')}"
            tn = (ak_map.get(lk.get("toKey")) or {}).get("name") or f"#{lk.get('toKey')}"
            link_parts.append(f"{fn} → {tn}: **{_fmt_num(lk.get('amount'))}** ({lk.get('hits')}击)")
        lines.append("- **核心拐链**：" + "；".join(link_parts))
    if primary["rules"]:
        lines.append("- **Top 10 伤害等效规则**：")
        for rl in primary["rules"][:10]:
            lines.append(
                f"  - `{rl.get('ownerName') or '?'}` · **{rl.get('ruleName')}** (`{rl.get('kind')}/{rl.get('side')}`): "
                f"**{_fmt_num(rl.get('damageEquivalent'))}**（{rl.get('hits')}击）"
            )
    lines.append("")

    # 5. Loadout & Dead-talent check
    lines.append("## 5. 配装快照与 0 触发词条检测")
    lines.append("")
    any_dead = False
    for r in primary["allyRows"]:
        if r["summon"]:
            continue
        slots = collections.defaultdict(list)
        eng_groups = master.format_engraving_groups(r["abilities"], compact=False)
        if eng_groups:
            slots["刻印"] = eng_groups
        for ab in r["abilities"]:
            sn = ab.get("slotName") or f"slot{ab.get('slot')}"
            if sn in ("神器", "专用武器", "潜在"):
                slots[sn].append(f"{ab.get('name') or '#' + str(ab.get('id'))}(Lv{ab.get('level', 0)})")
        slot_txt = " | ".join(
            f"{sn}: {' / '.join(slots[sn]) if sn == '刻印' else ', '.join(slots[sn])}"
            for sn in sorted(slots, key=lambda x: SLOT_PRIORITY.get(x, 99))
        )
        eq_txt = ""
        if r["profile"] and r["profile"].get("equips"):
            eq_items = [
                f"{e.get('name') or e.get('itemId')}(攻+{e.get('power', 0)}/血+{e.get('life', 0)})"
                for e in r["profile"]["equips"]
            ]
            eq_txt = " | 白值装备: " + ", ".join(eq_items)
        if slot_txt or eq_txt:
            lines.append(f"- **{r['name']}**：{slot_txt}{eq_txt}")
        if r["deadTalents"]:
            any_dead = True
            for dt in r["deadTalents"]:
                lv_tag = "[变异]" if dt.get("isMutate") else f"(Lv{dt['level']})"
                cond_s = f" 条件[{','.join(dt['conds'])}]" if dt["conds"] else ""
                desc_s = f" — {dt['text']}" if dt["text"] else ""
                if dt.get("isSafetyNet"):
                    lines.append(f"  - [本场未触发·保底词条] `{dt['slot']}` **{dt['name']}**{lv_tag}{cond_s} — {dt['safetyNote']}")
                else:
                    lines.append(f"  - [0触发告警] `{dt['slot']}` **{dt['name']}**{lv_tag}{cond_s}{desc_s}")
    if not any_dead:
        lines.append("- 未检出触发型神器/刻印/专武/潜在 0 触发告警。")
    lines.append("")
    lines.extend(master.render_engraving_pool_lines())

    # 6. Enemy & Survival / Taken breakdown
    lines.append("## 6. 敌方画像与承伤/生存诊断")
    lines.append("")
    if primary["enemyRows"]:
        lines.append("- **主要敌方目标**：")
        for er in primary["enemyRows"][:6]:
            sv = er["survival"]
            hp_s = ""
            if sv["endHpPct"] is not None:
                hp_s = f" | 终局HP:{sv['endHpPct']:.1f}%" + (f" (击破@{sv['deathTime']:.1f}s)" if sv["deathTime"] is not None else "")
            p = er["profile"]
            p_s = ""
            if p:
                lv = p.get("live") or {}
                p_s = f" | 面板HP:{_fmt_num(lv.get('maxLife'))} 攻:{_fmt_num(lv.get('power'))} 物/魔防:{lv.get('def', 0)}/{lv.get('mdef', 0)}"
            lines.append(f"  - `{er['kind']}` **{er['name']}**：承受 {_fmt_num(er['taken'])} / 造成 {_fmt_num(er['dealt'])}（最高单击 {_fmt_num(er['maxHit'])}）{hp_s}{p_s}")

    # Live resistance movement on enemies/boss
    lr_units = (primary["liveRange"] or {}).get("units") or []
    moved_lines = []
    for u in lr_units[:6]:
        slots = u.get("slots") or []
        if slots:
            s_txt = ", ".join(f"{s.get('name')}:{s.get('min')}..{s.get('max')}" for s in slots[:6])
            moved_lines.append(f"{u.get('unit')}: {s_txt}")
    if moved_lines:
        lines.append("- **实战异常抗性波动**：" + " | ".join(moved_lines))

    # Enemy physical / magical / penetration damage composition (enemy -> ally)
    e_ht = primary.get("enemyHitTypeTotals") or {}
    e_ht_tot = sum(e_ht.values())
    if e_ht_tot > 0:
        ht_labels = [("phys", "物理"), ("mag", "魔法"), ("pen", "贯通追伤"), ("other", "其他")]
        ht_parts = [
            f"{lbl} **{_fmt_pct(e_ht[k], e_ht_tot)}**({_fmt_num(e_ht[k])})"
            for k, lbl in ht_labels if e_ht.get(k, 0) > 0
        ]
        lines.append(f"- **敌方伤害类型构成（敌→我名义伤害 {_fmt_num(e_ht_tot)}）**：" + " | ".join(ht_parts))

    # Taken breakdown top victims
    vic_ht_map = primary.get("vicHitTypeTotals") or {}
    tb_actors = sorted(
        [a for a in (primary["takenBreakdown"].get("actors") or []) if a.get("ally")],
        key=lambda x: x.get("nominal", 0),
        reverse=True,
    )
    if tb_actors:
        lines.append("- **我方受击大头（按游戏名义承伤）**：")
        for ta in tb_actors[:6]:
            if (ta.get("nominal") or 0) <= 0:
                continue
            by_atk = sorted(ta.get("byAttacker") or [], key=lambda x: x.get("amount", 0), reverse=True)[:3]
            atk_s = ", ".join(f"{x.get('name')}:{_fmt_num(x.get('amount'))}" for x in by_atk)
            ff_s = f"（含友伤/反转 {_fmt_num(ta.get('friendly'))}）" if (ta.get("friendly") or 0) > 0 else ""
            vht = vic_ht_map.get(ta.get("name")) or {}
            vht_tot = sum(vht.values())
            ht_s = ""
            if vht_tot > 0:
                vp = [f"{lbl}{vht[k] * 100.0 / vht_tot:.0f}%" for k, lbl in (("phys", "物"), ("mag", "魔"), ("pen", "贯")) if vht.get(k, 0) > 0]
                if vp:
                    ht_s = f" [{'/'.join(vp)}]"
            lines.append(
                f"  - **{ta.get('name')}**({ta.get('positionLabel') or '?'})：承伤 {_fmt_num(ta.get('taken'))} / 名义 {_fmt_num(ta.get('nominal'))}{ht_s}{ff_s}"
                + (f" — 主要来源：{atk_s}" if atk_s else "")
            )

    # Shield / HP trace brief (ally + v1.7.66 optional enemyShieldTrace)
    for sh_key, sh_lbl in (("shieldTrace", "我方护盾观测"), ("enemyShieldTrace", "敌方护盾观测")):
        sh_units = (primary.get(sh_key) or {}).get("units") or []
        sh_active = [u for u in sh_units if (u.get("samples") or 0) > 0 and ((u.get("peak") or u.get("max") or 0) > 0 or (u.get("absorbed") or 0) > 0)]
        if sh_active:
            tot_abs = sum(int(u.get("absorbed") or 0) for u in sh_active)
            sh_parts = []
            for u in sorted(sh_active, key=lambda x: -(int(x.get("absorbed") or 0) or int(x.get("peak") or x.get("max") or 0)))[:6]:
                pk = u.get("peak") or u.get("max") or 0
                ab = u.get("absorbed") or 0
                sh_parts.append(f"{u.get('name')}(吸{_fmt_num(ab)}/峰{_fmt_num(pk)})" if ab > 0 else f"{u.get('name')}(峰{_fmt_num(pk)})")
            lines.append(f"- **{sh_lbl}**（合计吸收 {_fmt_num(tot_abs)}）：" + "；".join(sh_parts))

    # 6.1 Status & Block Uptime / Gap-Loss Table
    sg_rows = primary.get("statusGaps") or []
    if sg_rows:
        lines.append("")
        lines.append("### 6.1 异常状态与阻挡易伤覆盖率及断档损失")
        lines.append("")
        lines.append("| 条件 | 首次生效 | 伤害加权覆盖率 | 命中覆盖率 | 断档总损失(非暴) | 主要断档窗口（时长 / 损失） |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for g in sg_rows:
            g_parts = []
            for w in g.get("gaps") or []:
                w_loss = _fmt_num(w["lost"]) if w["lost"] > 0 else f"{w['hits']}击"
                g_parts.append(f"`{w['start']:.1f}–{w['end']:.1f}s`({w['dur']:.1f}s/{w_loss})")
            g_str = "；".join(g_parts) or "全程无≥0.4s断档"
            lost_s = _fmt_num(g["totalLost"]) if g["totalLost"] > 0 else "-"
            lines.append(
                f"| {g['name']} | {g['firstT']:.1f}s | {g['dmgUptime'] * 100:.1f}% | {g['hitUptime'] * 100:.1f}% | {lost_s} | {g_str} |"
            )
    lines.append("")

    # 7. Skill timeline, skill kit descriptions & burst windows
    lines.append("## 7. 技能轴、技能机制与峰值爆发窗口")
    lines.append("")
    if primary["bursts"]:
        lines.append("- **团队 5 秒峰值爆发窗口**：")
        for b in primary["bursts"]:
            aligned = []
            for sr in primary["skillRows"]:
                stamps = sr.get("t") or []
                hit_t = [t0 for t0 in stamps if (b["start"] - 3.0) <= t0 <= b["end"]]
                if hit_t:
                    aligned.append(f"{sr.get('unit')}.{sr.get('skill')}@{hit_t[0]:.1f}s")
            al_s = "；窗口前后技能：" + ", ".join(aligned[:6]) if aligned else ""
            lines.append(f"  - `{b['start']}s–{b['end']}s`：输出 **{_fmt_num(b['damage'])}**（占全队 {b['share'] * 100:.1f}%）{al_s}")

    # Swallowed-AS1 / abnormal AS1 gap detector
    sw_alerts = primary.get("swallowedAs1") or []
    if sw_alerts:
        lines.append("- **AS1 异常断档 / 吞技能告警**：")
        for sa in sw_alerts[:6]:
            if sa["swallowedByOs"]:
                os_s = ", ".join(f"{t:.1f}s" for t in sa["osInGap"])
                cause = f"疑似被同角色奥义({os_s})覆盖/吞掉 AS1"
            else:
                cause = "间隔异常拉长（疑似受控/倒地/延后）"
            lines.append(
                f"  - [AS1断档] **{sa['unit']}** `{sa['skill']}`：`{sa['start']:.1f}s → {sa['end']:.1f}s`"
                f"（间隔 **{sa['gap']:.1f}s** vs 中位 {sa['medianGap']:.1f}s；{cause}）"
            )

    # Top carry OS burst-window alignment diagnostic
    ba_rows = primary.get("burstAlign") or []
    if ba_rows:
        lines.append("- **主力奥义爆发窗口对齐诊断**：")
        for ba in ba_rows:
            w_parts = []
            for idx, w in enumerate(ba["windows"], 1):
                atk_s = f"均攻{_fmt_num(w['avgAtk'])}" if w["avgAtk"] is not None else ""
                tm_s = f"易伤×{w['avgTM']:.2f}" if w["avgTM"] is not None else ""
                st_s = "/".join(f"{k}{v:.0f}%" for k, v in (w.get("statusPct") or {}).items())
                warn_s = " ⚠低攻错轴" if w.get("lowAtk") else ""
                meta = " ".join(x for x in (atk_s, tm_s, st_s) if x)
                w_parts.append(f"第{idx}轮`{w['start']:.1f}–{w['end']:.1f}s` 非暴**{_fmt_num(w['noCrit'])}**({w['hits']}击 {meta}){warn_s}")
            lines.append(f"  - **{ba['unit']}** `{ba['skill']}`（窗口 {ba['osDur']:.0f}s）：" + "；".join(w_parts))

    def _fmt_skill_tl_rows(rows, heading):
        if not rows:
            return
        lines.append(f"- **{heading}**：")
        for sr in sorted(rows, key=lambda x: (x.get("kind") == "奥义", x.get("n", 0)), reverse=True)[:16]:
            stamps = ", ".join(f"{x:.1f}s" for x in (sr.get("t") or [])[:6])
            if len(sr.get("t") or []) > 6:
                stamps += ", ..."
            tries = sr.get("tries") or 0
            try_s = f" / 尝试{tries}次" if tries > (sr.get("n") or 0) else ""
            desc = " ".join(str(sr.get("desc") or "").split())
            desc_s = f" — {desc[:160]}" if desc else ""
            kind_lbl = sr.get("kind") or ""
            if kind_lbl == "奥义":
                is_auto_os = master.is_auto_over_skill(sr.get("id"), sr.get("skill") or "", desc)
                kind_lbl = "奥义·自动" if is_auto_os else "奥义·可延后"
            lines.append(
                f"  - `{sr.get('unit')}` [{kind_lbl}] **{sr.get('skill')}**（CD {sr.get('cool', 0):.0f}s）："
                f"施放 {sr.get('n', 0)} 次{try_s} [{stamps}]{desc_s}"
            )

    _fmt_skill_tl_rows(primary["skillRows"], "我方技能施放轴与效果")
    _fmt_skill_tl_rows(primary.get("enemySkillRows") or [], "敌方技能施放轴与效果（PvP）")

    # Complete skill kit snapshot from P2 profile.skills[] (captures uncast skills & enemy skills too)
    kit_seen = set()
    kit_lines = []
    for side_tag, rows_list in (("我方", primary["allyRows"]), ("敌方", primary["enemyRows"])):
        for r in rows_list:
            p = r.get("profile")
            if not isinstance(p, dict):
                continue
            sk_list = p.get("skills") or []
            if not sk_list:
                continue
            dedup_unit = (side_tag, r["name"])
            if dedup_unit in kit_seen:
                continue
            kit_seen.add(dedup_unit)
            parts = []
            for sk in sk_list:
                desc = " ".join(str(sk.get("desc") or "").split())
                fc = sk.get("firstCool") or 0
                cd = sk.get("cool") or 0
                dur_s = sk.get("duration") or 0
                meta = f"Lv{sk.get('level', 0)} 初动{fc:g}s/CD{cd:g}s" + (f"/持续{dur_s:g}s" if dur_s else "")
                k_lbl = sk.get("kind") or ""
                if k_lbl == "奥义":
                    is_auto_os = master.is_auto_over_skill(sk.get("id"), sk.get("name") or "", desc)
                    k_lbl = "奥义·自动" if is_auto_os else "奥义·可延后"
                parts.append(f"[{k_lbl}] **{sk.get('name')}**({meta}): {desc[:200]}")
            if parts:
                kit_lines.append(f"  - `{side_tag}` **{r['name']}**：" + "；".join(parts))
    if kit_lines:
        lines.append("- **双方角色完整技能组快照（含未发动技能，P2）**：")
        lines.append("  - *奥义释放规则：`[奥义·自动]` 由系统到点自动释放，不可手动延后；`[奥义·可延后]` 可在实机中手动延后释放时机（用于对齐爆发/血量 Buff 或避开回复反转窗口）。*")
        lines.extend(kit_lines[:20])
    lines.append("")

    # PvP bilateral mirror/versus comparison when enemy side fields Player units
    pvp_enemies = [e for e in primary["enemyRows"] if e.get("kind") == "P"]
    if pvp_enemies:
        t1_dealt = sum(r["direct"] for r in primary["allyRows"])
        t2_dealt = sum(e["dealt"] for e in primary["enemyRows"])
        th = primary.get("teamHeal") or {1: 0, 2: 0}
        lines.append("## 7.5 敌我双边对比（PvP 镜像/对抗视图）")
        lines.append("")
        lines.append(
            f"- **双边汇总**：我方直伤 **{_fmt_num(t1_dealt)}** / 实治 **{_fmt_num(th.get(1, 0))}** "
            f"vs 敌方直伤 **{_fmt_num(t2_dealt)}** / 实治 **{_fmt_num(th.get(2, 0))}**"
        )
        ally_by_name = {}
        for r in primary["allyRows"]:
            if r["summon"]:
                continue
            nm = r["name"]
            w = r["direct"] + r["taken"] + r["healGiven"]
            if nm not in ally_by_name:
                ally_by_name[nm] = dict(r, _w=w)
            else:
                prev = ally_by_name[nm]
                if w > prev["_w"]:
                    merged = dict(r, _w=w)
                    merged["direct"] += prev["direct"]
                    merged["taken"] += prev["taken"]
                    merged["healGiven"] += prev["healGiven"]
                    merged["total"] += prev["total"]
                    ally_by_name[nm] = merged
                else:
                    prev["direct"] += r["direct"]
                    prev["taken"] += r["taken"]
                    prev["healGiven"] += r["healGiven"]
                    prev["total"] += r["total"]
        enemy_by_name = {}
        for e in primary["enemyRows"]:
            nm = e["name"]
            w = e["dealt"] + e["taken"] + e["healGiven"]
            if nm not in enemy_by_name:
                enemy_by_name[nm] = dict(e, _w=w)
            else:
                prev = enemy_by_name[nm]
                if w > prev["_w"]:
                    merged = dict(e, _w=w)
                    merged["dealt"] += prev["dealt"]
                    merged["taken"] += prev["taken"]
                    merged["healGiven"] += prev["healGiven"]
                    enemy_by_name[nm] = merged
                else:
                    prev["dealt"] += e["dealt"]
                    prev["taken"] += e["taken"]
                    prev["healGiven"] += e["healGiven"]

        def _brief_side(row, is_ally):
            if not row:
                return "-"
            p = row.get("profile") or {}
            lv = p.get("live") or {}
            sv = row.get("survival") or {}
            dealt_v = row["direct"] if is_ally else row["dealt"]
            abs_list = row.get("abilities") or []
            arts = [ab.get("name") for ab in abs_list if (ab.get("slotName") == "神器" or ab.get("slot") == 9)]
            engs = master.format_engraving_groups(abs_list, compact=True)
            if not abs_list and sv.get("dead"):
                gear_s = "配装:(阵亡早于结算未采到)"
            else:
                art_s = "+".join(arts[:2]) if arts else "无"
                eng_s = " + ".join(engs) if engs else "无"
                gear_s = f"神器[{art_s}] 刻印[{eng_s}]"
            lv_s = f"Lv{p.get('level', 0)} HP{_fmt_num(lv.get('maxLife'))}/ATK{_fmt_num(lv.get('power'))}" if p else ""
            sv_s = f"亡@{sv['deathTime']:.1f}s" if sv.get("deathTime") is not None else (f"终HP{sv['endHpPct']:.0f}%" if sv.get("endHpPct") is not None else "")
            return f"{lv_s} 伤{_fmt_num(dealt_v)}/治{_fmt_num(row.get('healGiven', 0))} {sv_s} {gear_s}".strip()

        lines.append("| 角色 | 我方（面板/伤治/生存/神器/刻印） | 敌方（面板/伤治/生存/神器/刻印） |")
        lines.append("|---|---|---|")
        shared_names = sorted(set(ally_by_name) | set(enemy_by_name), key=lambda n: (n in ally_by_name and n in enemy_by_name, ally_by_name.get(n, {}).get("total", 0)), reverse=True)
        for n in shared_names:
            lines.append(f"| {n} | {_brief_side(ally_by_name.get(n), True)} | {_brief_side(enemy_by_name.get(n), False)} |")
        lines.append("")
        enemy_gear_lines = []
        for n in shared_names:
            er = enemy_by_name.get(n)
            if not er or er.get("kind") != "P":
                continue
            abs_list = er.get("abilities") or []
            if not abs_list:
                if (er.get("survival") or {}).get("dead"):
                    enemy_gear_lines.append(f"  - **{n}**：(角色于结算前阵亡回收，未采到神器/刻印快照)")
                continue
            e_slots = collections.defaultdict(list)
            e_eng = master.format_engraving_groups(abs_list, compact=False)
            if e_eng:
                e_slots["刻印"] = e_eng
            for ab in abs_list:
                sn = ab.get("slotName") or f"slot{ab.get('slot')}"
                if sn in ("神器", "专用武器", "潜在"):
                    e_slots[sn].append(f"{ab.get('name') or '#' + str(ab.get('id'))}(Lv{ab.get('level', 0)})")
            if e_slots:
                s_txt = " | ".join(
                    f"{sn}: {' / '.join(e_slots[sn]) if sn == '刻印' else ', '.join(e_slots[sn])}"
                    for sn in sorted(e_slots, key=lambda x: SLOT_PRIORITY.get(x, 99))
                )
                enemy_gear_lines.append(f"  - **{n}**：{s_txt}")
        if enemy_gear_lines:
            lines.append("- **敌方详细配装快照（PvP）**：")
            lines.extend(enemy_gear_lines)
            lines.append("")

    # 8. Optional A/B diff
    if baseline is not None:
        lines.extend(build_ab_diff_lines(primary, baseline, master=master))

    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Manual-only AI evaluation (strictly opt-in via --eval)
# ---------------------------------------------------------------------------

def init_ai_config(path=AI_CONFIG_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.isfile(path):
        print(f"AI config already exists: {path}")
        return 0
    template = {
        "api_url": "https://api.openai.com/v1/chat/completions",
        "api_key": "REPLACE_WITH_YOUR_API_KEY",
        "model": "gpt-4o-mini",
        "temperature": 0.3,
        "max_tokens": 2200,
        "timeout_sec": 120,
        "system_prompt": (
            "你是《邪神戦記 ルルイエ少女隊X》的战斗数据分析与配装/配队顾问。"
            "严格基于用户提供的 DpsMeter 战报数据做定量分析，不要编造未出现的数值或角色机制。"
            "输出简洁、结构化、可直接照做的中文建议。"
        ),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(template, f, ensure_ascii=False, indent=2)
    print(f"Wrote AI config template (gitignored): {path}")
    print("Fill in api_url / api_key / model (or set DPSM_AI_API_URL / DPSM_AI_API_KEY / DPSM_AI_MODEL), then re-run with --eval.")
    return 0


def load_ai_config(path=AI_CONFIG_PATH):
    cfg = {}
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    api_url = os.environ.get("DPSM_AI_API_URL") or cfg.get("api_url") or ""
    api_key = os.environ.get("DPSM_AI_API_KEY") or cfg.get("api_key") or ""
    model = os.environ.get("DPSM_AI_MODEL") or cfg.get("model") or ""
    if not api_url or not model or api_key in ("", "REPLACE_WITH_YOUR_API_KEY"):
        return None
    return {
        "api_url": api_url,
        "api_key": api_key,
        "model": model,
        "temperature": float(cfg.get("temperature", 0.3)),
        "max_tokens": int(cfg.get("max_tokens", 2200)),
        "timeout_sec": int(cfg.get("timeout_sec", 120)),
        "system_prompt": cfg.get("system_prompt") or (
            "你是《邪神戦記 ルルイエ少女隊X》的战斗数据分析与配装/配队顾问。"
            "请严格基于提供的 DpsMeter 战报给出中文评价与可验证的配装/配队建议。"
        ),
    }


def call_openai_compatible(cfg, digest_md):
    payload = {
        "model": cfg["model"],
        "temperature": cfg["temperature"],
        "max_tokens": cfg["max_tokens"],
        "messages": [
            {"role": "system", "content": cfg["system_prompt"]},
            {"role": "user", "content": digest_md},
        ],
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg['api_key']}",
    }
    req = urllib.request.Request(cfg["api_url"], data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=cfg["timeout_sec"]) as resp:
        raw = resp.read().decode("utf-8")
    obj = json.loads(raw)
    choices = obj.get("choices") or []
    if not choices:
        raise RuntimeError("API response contained no choices")
    msg = choices[0].get("message") or {}
    content = msg.get("content") or ""
    usage = obj.get("usage") or {}
    return content, usage


def copy_to_windows_clipboard(text):
    try:
        p = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value ([Console]::In.ReadToEnd())"],
            input=text.encode("utf-8"),
            capture_output=True,
            timeout=10,
        )
        return p.returncode == 0
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Self-test (offline, synthetic exports + masterdata, zero network)
# ---------------------------------------------------------------------------

def run_selftest():
    with tempfile.TemporaryDirectory(prefix="dpsm_digest_st_") as td:
        exp_dir = os.path.join(td, "exports")
        md_dir = os.path.join(td, "masterdata")
        os.makedirs(exp_dir)
        os.makedirs(md_dir)

        with open(os.path.join(md_dir, "quest.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"id": 411001, "code": "BOSS-1", "name": "ショゴス討伐", "chapter": 1, "advantageAttributeId": 2, "advantageDefenseType": 1, "enemyTotalPower": "500000"}]}, f)
        with open(os.path.join(md_dir, "attribute.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"id": 2, "name": "水"}]}, f)
        with open(os.path.join(md_dir, "artifact.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"id": 9001, "name": "凍結の聖杯", "text": "凍結状態の敵への与ダメージ+30%"}]}, f)
        with open(os.path.join(md_dir, "engraving.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 5, "name": "【会心】の刻印", "abilityId": 5},
                {"id": 6, "name": "【活力】の刻印", "abilityId": 6},
            ]}, f)
        with open(os.path.join(md_dir, "engraving_ability.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 5, "entries": [
                    {"id": 5, "level": 1, "text": "会心率+3% 会心ダメージ率+3%", "talents": [{"talentId": 78, "timing": 26, "param": [[3]]}]},
                    {"id": 5, "level": 5, "text": "会心率+15% 会心ダメージ率+15%", "talents": [{"talentId": 78, "timing": 26, "param": [[15]]}]},
                ]},
                {"id": 6, "entries": [
                    {"id": 6, "level": 1, "text": "耐久力+10%", "talents": [{"talentId": 1, "timing": 26, "param": [[10]]}]},
                    {"id": 6, "level": 5, "text": "耐久力+30%", "talents": [{"talentId": 1, "timing": 26, "param": [[30]]}]},
                ]},
            ]}, f)
        with open(os.path.join(md_dir, "engraving_mutate.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 5, "text": "現在耐久が20%以下の場合、被ダメージ-40%（前衛のみ）", "conditionCategory": 1},
                {"id": 28, "text": "耐久が0になると一度だけ最大耐久の30%分を回復し、即復活する（前衛のみ）", "conditionCategory": 1},
                {"id": 16, "text": "攻撃時、攻撃力の10%の貫通ダメージを追加で与える", "conditionCategory": 0},
            ]}, f)
        with open(os.path.join(md_dir, "over_skill.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 501, "name": "氷結斬", "autoActivate": 0},
                {"id": 502, "name": "破防领域", "autoActivate": 1},
            ]}, f)

        base_exp = {
            "version": "1.7.63",
            "quest": 411001,
            "duration": 30.0,
            "result": "Lose",
            "started": "2026-11-24T20:00:00",
            "run": {"id": 10, "seq": 0},
            "battleRef": {"id": "B-BASE-001"},
            "totals": {"dealt": 1000000, "taken": 500000, "healingGiven": 120000, "unattributedDamage": 0},
            "reconcile": {"exact": 90, "approx": 8, "unexplained": 2},
            "overflowCensus": {"oversized": 2, "nominal": 1200000, "landed": 1000000},
            "contribution": {
                "schemaVersion": "1.2",
                "method": "log-share/2",
                "totalDamage": 1000000.0,
                "coverage": {"analysisDamageCoverage": 1.0},
                "actors": [
                    {"key": 1, "name": "主C", "directDamage": 800000, "baseCredit": 400000, "selfRuleCredit": 200000, "assistCredit": 0, "totalCredit": 600000, "receivedAssist": 200000},
                    {"key": 2, "name": "辅助", "directDamage": 200000, "baseCredit": 150000, "selfRuleCredit": 50000, "assistCredit": 200000, "totalCredit": 400000, "receivedAssist": 0},
                ],
                "links": [{"fromKey": 2, "toKey": 1, "amount": 200000, "hits": 20}],
                "rules": [{"ownerName": "辅助", "ruleName": "被伤害+50%", "kind": "given", "side": "vic", "damageEquivalent": 200000, "hits": 20}],
            },
            "takenBreakdown": {
                "actors": [{"key": 1, "name": "主C", "ally": True, "positionLabel": "前衛", "taken": 500000, "nominal": 500000, "friendly": 0, "byAttacker": [{"name": "ショゴス", "amount": 500000}]}]
            },
            "skillTimeline": {
                "rows": [
                    {"unit": "辅助", "skill": "破防领域", "kind": "奥义", "cool": 20.0, "n": 1, "t": [10.0], "tries": 1, "desc": "敵全体の防御力-30%"},
                    {"unit": "主C", "skill": "氷結斬", "kind": "奥义", "cool": 30.0, "n": 1, "t": [20.0], "tries": 1, "desc": "凍結状態の敵に与ダメ+50%"},
                    {"unit": "主C", "skill": "連斬", "kind": "自动1", "cool": 8.0, "n": 4, "t": [2.0, 10.0, 28.0, 36.0], "tries": 4, "desc": "連続斬撃"},
                ],
                "enemyRows": [{"unit": "敵主C", "skill": "暗黒斬", "kind": "奥义", "cool": 25.0, "n": 1, "t": [18.5], "tries": 0, "desc": "単体に高倍率ダメージ"}],
            },
            "actors": [
                {
                    "key": 1, "name": "主C", "team": 1, "kind": "P", "summon": False,
                    "dealt": 800000, "taken": 500000, "healingGiven": 0, "healingTaken": 120000, "hit": 20, "maxHit": 80000,
                    "perSecDamage": [0] * 10 + [80000] * 10 + [0] * 10,
                    "survival": {"minHpPct": 0.0, "endHpPct": 0.0, "dead": True, "deathCount": 1, "deathTime": 14.5},
                    "profile": {
                        "unitId": 101, "level": 90, "hitType": 1, "attrName": "水", "job": "剣士", "position": 1,
                        "live": {"maxLife": 20000, "power": 12000, "def": 1500, "mdef": 900, "critRate": 15, "critDmg": 150, "penetration": 0},
                        "equips": [{"id": 1, "itemId": "eq1", "name": "鉄剣", "power": 200, "life": 500}],
                        "skills": [{"id": 501, "type": 2, "kind": "奥义", "name": "氷結斬", "level": 3, "firstCool": 15, "cool": 30, "duration": 10, "desc": "凍結状態の敵に与ダメ+50%"}],
                    },
                    "abilities": [
                        {
                            "slot": 5, "slotName": "神器", "id": 9001, "level": 5, "name": "凍結の聖杯",
                            "talents": [{"i": 0, "type": 1005, "timing": "攻撃時", "cond": "IsFrozen"}],
                        },
                        {
                            "slot": 10, "slotName": "刻印", "id": 5, "level": 1, "name": "【会心】の刻印",
                            "talents": [{"i": 0, "type": 78, "timing": "Status", "p": [15, 0, 0]}],
                        },
                        {
                            "slot": 10, "slotName": "刻印", "id": 5, "level": 1, "name": "現在耐久が20%以下の場合、被ダメージ-40%（前衛のみ）",
                            "talents": [{"i": 0, "type": 1006, "timing": "Block", "p": [40, 0, 0], "cond": "HpRate(20)"}],
                        },
                        {
                            "slot": 10, "slotName": "刻印", "id": 26, "level": 1, "name": "ブロックしている敵の被ダメージ+10%（前衛のみ）",
                            "talents": [
                                {"i": 0, "type": 1004, "timing": "Passive", "p": [1, 0, 0]},
                                {"i": 1, "type": 1006, "timing": "Block", "p": [-10, 0, 0], "cond": "GiveTalent(1)"},
                            ],
                        },
                    ],
                    "talents": [],
                },
                {
                    "key": 2, "name": "辅助", "team": 1, "kind": "P", "summon": False,
                    "dealt": 200000, "taken": 0, "healingGiven": 120000, "healingTaken": 0, "hit": 10, "maxHit": 25000,
                    "perSecDamage": [20000] * 10,
                    "survival": {"minHpPct": 100.0, "endHpPct": 100.0, "dead": False, "deathCount": 0},
                    "abilities": [], "talents": [],
                },
                {
                    "key": 3, "name": "ショゴス", "team": 2, "kind": "Boss", "summon": False,
                    "dealt": 500000, "taken": 1000000, "hit": 12, "maxHit": 95000,
                    "survival": {"minHpPct": 22.5, "endHpPct": 22.5, "dead": False, "deathCount": 0},
                    "abilities": [], "talents": [],
                },
            ],
            "events": [
                {
                    "t": 11.0 + i * 0.5, "type": "dmg", "atkKey": 1, "vicKey": 3, "amount": 40000, "nominal": 50000,
                    "critObserved": 1,
                    "calc": {
                        "power": 20000, "attackPower": 20000, "effectiveDefense": 8000, "base": 12000,
                        "dealtMult": 2.0, "takenMult": 1.5, "critDamageRate": 150, "attrMult": 1.3,
                        "theory": 50000, "residual": 1.0,
                        "victimStatuses": ["毒"] if i < 6 or i >= 10 else [],
                        "vicGiveApplied": 2 if i < 8 else 0,
                        "fold": (
                            [{"side": "atk", "kind": "text", "factor": 1.15, "label": "[毒の短剣] 毒状態の敵に対して与ダメージ+15％"}]
                            if (i < 6 or i >= 10) else []
                        ) + (
                            [{"side": "vic", "kind": "given", "factor": 1.1, "label": "被伤害+10%(赋予)"}, {"side": "vic", "kind": "given", "factor": 1.1, "label": "被伤害+10%(赋予)"}]
                            if i < 8 else []
                        ),
                    },
                }
                for i in range(12)
            ] + [
                {"t": 22.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "amount": 60000, "nominal": 75000, "critObserved": 2,
                 "calc": {"power": 20000, "attackPower": 20000, "effectiveDefense": 8000, "base": 12000, "dealtMult": 2.0, "takenMult": 1.5, "critDamageRate": 150, "attrMult": 1.3, "theory": 50000, "residual": 1.5, "victimStatuses": ["毒"], "vicGiveApplied": 2, "fold": []}},
                {"t": 12.0, "type": "dmg", "atkKey": 3, "vicKey": 1, "atkTeam": 2, "vicTeam": 1, "victim": "主C", "amount": 300000, "nominal": 300000, "calc": {"hitType": 1}},
                {"t": 13.0, "type": "dmg", "atkKey": 3, "vicKey": 1, "atkTeam": 2, "vicTeam": 1, "victim": "主C", "amount": 200000, "nominal": 200000, "calc": {"hitType": 2}},
            ],
        }

        cur_exp = json.loads(json.dumps(base_exp))
        cur_exp["result"] = "Win"
        cur_exp["battleRef"] = {"id": "B-CUR-002"}
        cur_exp["totals"]["dealt"] = 1400000
        cur_exp["contribution"]["totalDamage"] = 1400000.0
        cur_exp["contribution"]["actors"][0]["directDamage"] = 1150000
        cur_exp["contribution"]["actors"][0]["totalCredit"] = 900000
        cur_exp["actors"][0]["dealt"] = 1150000
        cur_exp["actors"][0]["survival"] = {"minHpPct": 42.0, "endHpPct": 85.0, "dead": False, "deathCount": 0}
        cur_exp["actors"][0]["abilities"][0]["name"] = "貫通の聖杯"
        cur_exp["actors"][0]["abilities"][2] = {
            "slot": 10, "slotName": "刻印", "id": 16, "level": 1, "name": "攻撃時、攻撃力の10%の貫通ダメージを追加で与える",
            "talents": [{"i": 0, "type": 1069, "timing": "Attack", "p": [10, 3, 0]}],
        }
        cur_exp["actors"][0]["talents"] = [
            {"slot": 5, "abilityId": 9001, "i": 0, "delta": 12},
            {"slot": 10, "abilityId": 16, "i": 0, "delta": 12},
        ]
        cur_exp["actors"].append({
            "key": 4, "name": "主C", "team": 2, "kind": "P", "summon": False,
            "dealt": 300000, "taken": 400000, "hit": 8, "maxHit": 60000,
            "survival": {"minHpPct": 0.0, "endHpPct": 0.0, "dead": True, "deathCount": 1, "deathTime": 25.0},
            "abilities": [
                {"slot": 10, "slotName": "刻印", "id": 6, "level": 1, "name": "【活力】の刻印", "talents": [{"i": 0, "type": 1, "timing": "Status", "p": [30, 0, 0]}]},
                {"slot": 10, "slotName": "刻印", "id": 28, "level": 1, "name": "耐久が0になると一度だけ最大耐久の30%分を回復し、即復活する（前衛のみ）", "talents": [{"i": 0, "type": 1041, "timing": "Passive", "p": [30, 0, 0]}]},
            ],
            "talents": [],
        })
        # Duplicate ally key sharing same name (mid-battle re-instantiation) must sum, not overwrite
        cur_exp["actors"].append({
            "key": 5, "name": "主C", "team": 1, "kind": "P", "summon": False,
            "dealt": 50000, "taken": 0, "hit": 2, "maxHit": 25000,
            "survival": {"minHpPct": 100.0, "endHpPct": 100.0, "dead": False, "deathCount": 0},
            "abilities": [],
            "talents": [],
        })
        cur_exp["contribution"]["actors"].append({
            "key": 5, "name": "主C", "directDamage": 50000, "baseDamage": 50000, "selfAdded": 0, "assistAdded": 0, "receivedAssist": 0, "totalCredit": 50000,
        })

        p_base = os.path.join(exp_dir, "battle_411001_20261124_200000__B-BASE-001.json")
        p_cur = os.path.join(exp_dir, "battle_411001_20261124_201000__B-CUR-002.json")
        with open(p_base, "w", encoding="utf-8") as f:
            json.dump(base_exp, f)
        with open(p_cur, "w", encoding="utf-8") as f:
            json.dump(cur_exp, f)

        master = MasterLookup(md_dir)
        a_base = analyze_single(p_base, base_exp, master)
        a_cur = analyze_single(p_cur, cur_exp, master)
        md_base = render_digest_markdown(a_base, [a_base], master)
        md_cur = render_digest_markdown(a_cur, [a_cur], master, baseline=a_base)

        # Synthetic heal-reversal net-contribution check (ネフェスティス forced enemy heal must be subtracted!)
        rev_exp = json.loads(json.dumps(cur_exp))
        rev_exp["actors"].append({
            "key": 6, "name": "ネフェスティス", "team": 1, "kind": "P", "summon": False,
            "dealt": 0, "taken": 0, "healingGiven": 10000, "hit": 0, "maxHit": 0,
            "survival": {"minHpPct": 100.0, "endHpPct": 100.0, "dead": False, "deathCount": 0},
            "abilities": [{"slot": 6, "slotName": "潜在", "id": 996, "level": 1, "name": "ネフェスティス",
                           "talents": [{"i": 0, "type": 1094, "timing": "Block", "p": [120, 0, 0]}]}],
            "talents": [],
        })
        rev_exp["events"] = list(rev_exp["events"]) + [
            {"t": 10.0, "type": "heal", "atkKey": 4, "vicKey": 4, "vicTeam": 2, "amount": 100000, "nominal": 100000},
            {"t": 10.0, "type": "dmg", "friendly": True, "atkKey": None, "vicKey": 4, "vicTeam": 2, "victim": "主C", "amount": 120000, "nominal": 120000, "comp2": "回复反噬"},
            {"t": 13.0, "type": "heal", "atkKey": 4, "vicKey": 4, "vicTeam": 2, "amount": 0, "nominal": 100000},
            {"t": 13.0, "type": "dmg", "friendly": True, "atkKey": None, "vicKey": 4, "vicTeam": 2, "victim": "主C", "amount": 120000, "nominal": 120000, "comp2": "回复反噬"},
            {"t": 15.0, "type": "heal", "atkKey": 3, "vicKey": 4, "vicTeam": 2, "amount": 50000, "nominal": 50000},
            {"t": 15.0, "type": "dmg", "friendly": True, "atkKey": None, "vicKey": 4, "vicTeam": 2, "victim": "主C", "amount": 60000, "nominal": 60000, "comp2": "回复反噬"},
        ]
        a_rev = analyze_single(p_cur, rev_exp, master)
        md_rev = render_digest_markdown(a_rev, [a_rev], master)
        rn2_d = a_rev["healReversalNetByTeam"][2]
        net_rev_digest_ok = (
            abs(rn2_d["grossRevDmg"] - 300000.0) < 1.0
            and abs(rn2_d["inRevHealLanded"] - 150000.0) < 1.0
            and abs(rn2_d["netHpDrop"] - 150000.0) < 1.0
            and "真实净掉血 **15.0万**" in md_rev
            and "回复反转净贡献补充（**ネフェスティス**" in md_rev
        )

        # 26. Enemy status-DR counter (e.g. ク＝ルヴィ id=20068 -40% on Frozen) scales freeze gap-loss to net (0.78 -> 0 loss)
        ctr_doc = json.loads(json.dumps(cur_exp))
        ctr_doc["actors"].append({
            "key": 99, "name": "敵ク＝ルヴィ", "team": 2, "kind": "P", "dealt": 0, "taken": 0,
            "abilities": [{
                "slot": 4, "slotName": "被动", "id": 20068, "name": "多面体素粒子の噴出",
                "talents": [
                    {"type": 1006, "p": [40, 0, 0], "cond": "GiveTalent(1)"},
                    {"type": 1006, "p": [40, 0, 0], "cond": "GiveTalent(2)"},
                ],
            }],
        })
        ctr_doc["events"] = [
            {
                "t": 2.0 + i * 2.0, "type": "dmg", "atkKey": 1, "vicKey": 3, "amount": 100000, "nominal": 100000,
                "calc": {
                    "victimStatuses": ["凍結"] if i < 4 else [],
                    "fold": ([{"side": "vic", "kind": "global", "factor": 1.30, "label": "[極北の永久凍土葬] 凍結状態の敵全ての被ダメージ+30%"}] if i < 4 else []),
                },
            }
            for i in range(12)
        ]
        ctr_doc["enemyShieldTrace"] = {
            "schemaVersion": "1.1", "method": "sampled-barrier/1", "sampledUnits": 1, "blindUnits": [],
            "units": [{"key": 2, "name": "敵ボス", "samples": 4, "peak": 500000, "absorbed": 300000}],
        }
        a_ctr = analyze_single(p_cur, ctr_doc, master)
        md_ctr = render_digest_markdown(a_ctr, [a_ctr], master)
        frz_rows_ctr = [g for g in a_ctr["statusGaps"] if "凍結" in g["name"]]
        enemy_frz_counter_ok = (
            len(frz_rows_ctr) == 1
            and abs(frz_rows_ctr[0]["totalLost"]) < 1e-6
            and "凍結(敌反制×0.60)" in md_ctr
            and "敌方护盾观测" in md_ctr
        )

        # 27. Safety-net Dead / HpRate(20) on 0-death high-HP ally labeled [本场未触发·保底词条] (not [0触发告警])
        sn_doc = json.loads(json.dumps(ctr_doc))
        sn_doc["actors"][0]["survival"] = {"minHpPct": 95.0, "endHpPct": 100.0, "dead": False, "deathCount": 0}
        sn_doc["actors"][0]["abilities"] = [
            {"slot": 10, "slotName": "刻印", "id": 21, "level": 1, "name": "初回復帰時間が50%短縮（前衛のみ）",
             "talents": [{"i": 0, "type": 1042, "timing": "Dead", "p": [50, 0, 0], "cond": "Dead"}]},
            {"slot": 10, "slotName": "刻印", "id": 5, "level": 1, "name": "現在耐久が20%以下の場合、被ダメージ-40%（前衛のみ）",
             "talents": [{"i": 0, "type": 1006, "timing": "Block", "p": [40, 0, 0], "cond": "HpRate(20)"}]},
        ]
        sn_doc["actors"][0]["talents"] = []
        a_sn = analyze_single(p_cur, sn_doc, master)
        md_sn = render_digest_markdown(a_sn, [a_sn], master)
        safety_net_ok = (
            "[本场未触发·保底词条]" in md_sn
            and "[0触发告警]" not in md_sn
            and "0触发词条×" not in md_sn
        )

        # 28. C5: Export integrity health gate catches v1.7.68 duplicate ghost rows & stays silent on clean v1.7.70 export
        ghost_doc = {
            "version": "1.7.68", "quest": 9999, "duration": 30.0, "result": "Win",
            "actors": [
                {"key": 1, "name": "ブラヴァ", "team": 1, "kind": "P", "summon": False, "dealt": 500000, "taken": 100000, "profile": {"unitId": 97}},
                {"key": 2, "name": "ブラヴァ", "team": 1, "kind": "P", "summon": False, "dealt": 0, "taken": 0, "profile": {"unitId": 97}},
                {"key": 3, "name": "幽灵A", "team": 1, "kind": "P", "summon": False, "dealt": 0, "taken": 0, "profile": {"unitId": 98}},
                {"key": 4, "name": "幽灵B", "team": 2, "kind": "P", "summon": False, "dealt": 0, "taken": 0, "profile": {"unitId": 99, "readErrors": 2}},
            ],
            "events": [],
        }
        clean_v70_doc = {
            "version": "1.7.70", "quest": 9999, "duration": 30.0, "result": "Win",
            "actors": [
                {"key": 1, "name": "ブラヴァ", "team": 1, "kind": "P", "summon": False, "dealt": 500000, "taken": 100000,
                 "profile": {"unitId": 97, "liveStart": {"maxLife": 1000000, "power": 90000}}},
                {"key": 2, "name": "ヒメリナ", "team": 1, "kind": "P", "summon": False, "dealt": 800000, "taken": 0,
                 "profile": {"unitId": 98, "liveStart": {"maxLife": 120000, "power": 25000}}},
                {"key": 3, "name": "敵前衛", "team": 2, "kind": "P", "summon": False, "dealt": 300000, "taken": 1300000, "profile": {"unitId": 50}},
            ],
            "events": [],
        }
        g_issues = check_export_integrity(ghost_doc)
        g_codes = {it["code"] for it in g_issues}
        c_issues = check_export_integrity(clean_v70_doc)
        a_ghost = analyze_single(p_cur, ghost_doc, master)
        md_ghost = render_digest_markdown(a_ghost, [a_ghost], master)
        a_clean70 = analyze_single(p_cur, clean_v70_doc, master)
        md_clean70 = render_digest_markdown(a_clean70, [a_clean70], master)
        c5_integrity_ok = (
            {"DUP_PLAYER_ACTOR", "GHOST_ROW_SPIKE", "PROFILE_READ_ERRORS"}.issubset(g_codes)
            and "[导出健康度告警]" in md_ghost
            and len(c_issues) == 0
            and "[导出健康度告警]" not in md_clean70
        )

        checks = [
            ("quest resolved from master", "ショゴス討伐" in md_base and "推荐属性:水" in md_base),
            ("dead talent flagged on base", "[0触发告警]" in md_base and "凍結の聖杯" in md_base),
            ("early death flagged on base", "早亡(14.5s)" in md_base),
            ("high defense ratio flagged", "高防减免(40%)" in md_base),
            ("low crit rate flagged", "低暴击(8%)" in md_base),
            ("PvE Boss suppresses high overflow alarm & shows nominal", "高溢出(" not in md_base and "标称总伤(含溢出，PvE Boss 结算口径)" in md_base),
            ("non-Boss PvP still flags high overflow", "高溢出(20%)" in md_cur),
            ("status & block gap-loss table rendered", "6.1 异常状态与阻挡易伤覆盖率及断档损失" in md_base and "| 毒 |" in md_base and "阻挡赋予易伤(×1.21)" in md_base),
            ("swallowed-AS1 alert detected when OS overlaps long AS1 gap", "[AS1断档]" in md_base and "疑似被同角色奥义(20.0s)覆盖/吞掉 AS1" in md_base),
            ("carry OS burst-window alignment rendered", "主力奥义爆发窗口对齐诊断" in md_base and "氷結斬" in md_base),
            ("AB diff decomposes non-crit vs crit and 20s buckets", "直伤差值拆解（实测暴击）" in md_cur and "8.1 核心输出位非暴击/暴击与乘区变化拆解" in md_cur and "8.2 20 秒分段非暴击基准归因" in md_cur),
            ("P2 profile rendered", "鉄剣" in md_base and "ATK:1.2万" in md_base),
            ("skill desc & kit rendered", "敵全体の防御力-30%" in md_base and "氷結斬" in md_base and "凍結状態の敵に与ダメ+50%" in md_base),
            ("enemy skill timeline rendered", "敵主C" in md_base and "暗黒斬" in md_base and "18.5s" in md_base),
            ("main engraving true Lv5 inferred", "【会心】の刻印(Lv5:会心率+15% 会心ダメージ率+15%)" in md_base),
            ("no slot=10 ID collision on mutate id=5", "**現在耐久が20%以下の場合、被ダメージ-40%（前衛のみ）**[变异]" in md_base and "— 会心率+3%" not in md_base),
            ("engraving pool reference rendered", "5.1 刻印系统规则与全词条池参考" in md_base and "前衛限定" in md_base),
            ("enemy engravings rendered in PvP view", "【活力】Lv5" in md_cur and "敌方详细配装快照（PvP）" in md_cur),
            ("dead talent cleared when activated", "[0触发告警]" not in md_cur),
            ("AB diff shows delta and loadout swap", "A/B 对比" in md_cur and "凍結の聖杯(Lv5) -> 貫通の聖杯(Lv5)" in md_cur and "+40.0%" in md_cur and "[变异]攻撃時、攻撃力の10%の貫通ダメージを追加で与える" in md_cur),
            ("duplicate ally keys summed in AB diff (not overwritten)", "| 主C | 60.0万 | 95.0万 | +350,000 (+58.3%) | +400,000 |" in md_cur),
            ("enemy physical/magical hitType breakdown rendered", "敌方伤害类型构成" in md_base and "物理 **60.0%**" in md_base and "魔法 **40.0%**" in md_base and "[物60%/魔40%]" in md_base),
            ("over_skill auto/manual tags rendered", "[奥义·自动] **破防领域**" in md_base and "[奥义·可延后] **氷結斬**" in md_base),
            ("GiveTalent block debuff not false-flagged as dead talent", "ブロックしている敵の被ダメージ+10%（前衛のみ）**[变异] 条件[GiveTalent" not in md_base),
            ("net heal-reversal contribution subtracts forced/in-reversal landed heals (150k not 300k)", net_rev_digest_ok),
            ("enemy ク＝ルヴィ -40% freeze DR counter zeroes fake freeze gap-loss & renders enemyShieldTrace", enemy_frz_counter_ok),
            ("safety-net Dead/HpRate(20) on 0-death high-HP ally labeled [本场未触发·保底词条]", safety_net_ok),
            ("C5: export integrity gate catches duplicate/ghost/readErrors and stays silent on clean v1.7.70", c5_integrity_ok),
        ]
        failed = [name for name, ok in checks if not ok]
        for name, ok in checks:
            print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
        print(f"battle_digest selftest: {len(checks) - len(failed)}/{len(checks)} PASS")
        return 0 if not failed else 1


# ---------------------------------------------------------------------------
# CLI entry
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate compact AI battle digest and optionally run manual AI evaluation.")
    ap.add_argument("--latest", action="store_true", help="Analyze the newest battle export (default when --battle omitted).")
    ap.add_argument("--battle", default="", help="Path, filename, or battleRef ID substring of the target export.")
    ap.add_argument("--quest", type=int, default=None, help="Filter --latest to a specific quest ID.")
    ap.add_argument("--no-merge-run", action="store_true", help="Do not scan/summarize sibling waves sharing run.id.")
    ap.add_argument("--compare", default="", help="Explicit baseline export path/ID for A/B diff.")
    ap.add_argument("--compare-prev", action="store_true", help="Compare against the previous non-trivial battle on the same quest.")
    ap.add_argument("--exports-dir", default=EXPORTS_DIR, help="Override exports directory.")
    ap.add_argument("--masterdata-dir", default=MASTERDATA_DIR, help="Override masterdata directory.")
    ap.add_argument("--out", default="", help="Output Markdown path (default: BepInEx/plugins/DpsMeter/digests/digest_*.md).")
    ap.add_argument("--with-model", action="store_true", help="Append Section 9 (L1 gear optimization + L2 Monte Carlo win-rate simulation) via battle_model.")
    ap.add_argument("--model-runs", type=int, default=1000, help="Number of L2 Monte Carlo trials when --with-model is enabled.")
    ap.add_argument("--clip", action="store_true", help="Also copy generated Markdown digest to Windows clipboard.")
    ap.add_argument("--eval", action="store_true", help="Manually trigger one AI API evaluation for this digest (opt-in).")
    ap.add_argument("--ai-config", default=AI_CONFIG_PATH, help="Path to local AI API config JSON.")
    ap.add_argument("--init-ai-config", action="store_true", help="Create a gitignored AI API config template and exit.")
    ap.add_argument("--selftest", action="store_true", help="Run offline synthetic self-test.")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()
    if args.init_ai_config:
        return init_ai_config(args.ai_config)

    if args.battle:
        target_path = resolve_battle_path(args.battle, args.exports_dir)
    else:
        files = list_exports(args.exports_dir, quest=args.quest)
        if not files:
            print("ERROR: no matching battle exports found.")
            return 1
        target_path = files[0]

    master = MasterLookup(args.masterdata_dir)
    primary_data = load_json(target_path)
    if args.no_merge_run:
        wave_pairs = [(target_path, primary_data)]
    else:
        wave_pairs = find_run_siblings(target_path, primary_data, args.exports_dir)

    waves = [analyze_single(p, d, master) for p, d in wave_pairs]
    # Pick the wave with the largest dealt damage as primary if primary_path was a 0s shell
    primary = next((w for w in waves if os.path.abspath(w["path"]) == os.path.abspath(target_path)), waves[-1])
    if primary["duration"] < 0.5 and len(waves) > 1:
        primary = max(waves, key=lambda w: ((w["totals"].get("dealt") or 0), w["duration"]))

    baseline = None
    if args.compare:
        base_path = resolve_battle_path(args.compare, args.exports_dir)
        baseline = analyze_single(base_path, load_json(base_path), master)
    elif args.compare_prev:
        base_path, base_data = find_previous_battle([p for p, _ in wave_pairs], primary["quest"], args.exports_dir)
        if base_path and base_data:
            baseline = analyze_single(base_path, base_data, master)
        else:
            print("NOTE: no previous non-trivial export found on the same quest for --compare-prev.")

    md = render_digest_markdown(primary, waves, master, baseline=baseline)

    if args.with_model:
        if ROOT not in sys.path:
            sys.path.insert(0, ROOT)
        import battle_model
        cat = battle_model.ModelCatalog(args.masterdata_dir)
        primary_raw = next((d for p, d in wave_pairs if os.path.abspath(p) == os.path.abspath(primary["path"])), primary_data)
        m_res = battle_model.run_full_model(primary["path"], primary_raw, cat, runs=args.model_runs)
        md = md.rstrip() + "\n\n" + battle_model.render_model_markdown(m_res, cat, as_section_9=True)

    out_path = args.out
    if not out_path:
        os.makedirs(DIGESTS_DIR, exist_ok=True)
        stem = os.path.splitext(primary["file"])[0]
        out_path = os.path.join(DIGESTS_DIR, f"digest_{stem}.md")
    else:
        parent = os.path.dirname(os.path.abspath(out_path))
        if parent:
            os.makedirs(parent, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(md)

    raw_kb = os.path.getsize(primary["path"]) / 1024.0
    out_kb = os.path.getsize(out_path) / 1024.0
    print(
        f"DIGEST OK: quest={primary['quest']} result={primary['result']} dur={primary['duration']:.1f}s "
        f"waves={len(waves)} raw={raw_kb:.1f}KB -> digest={out_kb:.1f}KB"
    )
    print(f"  source : {primary['path']}")
    if baseline:
        print(f"  compare: {baseline['path']}")
    print(f"  output : {out_path}")

    if args.clip:
        ok = copy_to_windows_clipboard(md)
        print(f"  clip   : {'COPIED' if ok else 'FAILED'}")

    if args.eval:
        cfg = load_ai_config(args.ai_config)
        if not cfg:
            print(f"EVAL BLOCKED: AI config missing or placeholder key at {args.ai_config}")
            print("Run `python _dpsm_work/battle_digest.py --init-ai-config` or set DPSM_AI_API_URL / DPSM_AI_API_KEY / DPSM_AI_MODEL.")
            return 2
        try:
            review_text, usage = call_openai_compatible(cfg, md)
        except urllib.error.HTTPError as e:
            print(f"EVAL HTTP ERROR: {e.code} {e.reason}")
            return 1
        except Exception as e:
            print(f"EVAL ERROR: {type(e).__name__}: {e}")
            return 1
        review_path = os.path.splitext(out_path)[0] + "_review.md"
        with open(review_path, "w", encoding="utf-8") as f:
            f.write(f"# AI 战后评价 ({cfg['model']})\n\n")
            f.write(f"- 战报来源：`{os.path.basename(out_path)}`\n\n")
            f.write(review_text.strip() + "\n")
        tok_s = ""
        if isinstance(usage, dict) and usage:
            tok_s = f" tokens={usage.get('prompt_tokens', '?')}+{usage.get('completion_tokens', '?')}"
        print(f"EVAL OK: model={cfg['model']}{tok_s}")
        print(f"  review : {review_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
