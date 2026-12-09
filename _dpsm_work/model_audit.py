# -*- coding: utf-8 -*-
"""
DpsMeter Cross-Battle Model Auditor (Layer B: B1 / B2 / B3 / B4).

Mines natural A/B pairs and same-loadout cross-battle pairs from historical battle exports
to catch silent counterfactual stat scaling errors, unmodeled team-wide auras, L1 damage
ratio discrepancies, and frequently occurring unmodeled high-impact kits.

Strictly offline, pure Python 3.11+ standard library.

USAGE:
    python _dpsm_work/model_audit.py --limit 200 --mode pvp
    python _dpsm_work/model_audit.py --limit 200 --mode pvp --check-l1 --check-corpus-coverage
    python _dpsm_work/model_audit.py --selftest
"""

import argparse
import collections
import datetime
import glob
import json
import os
import re
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
REPO = os.path.dirname(ROOT)
DEFAULT_EXPORTS_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "exports")
DEFAULT_MASTERDATA_DIR = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "masterdata")
DEFAULT_CACHE_PATH = os.path.join(REPO, "BepInEx", "plugins", "DpsMeter", "models", ".model_audit_cache.json")

import battle_model as bm
from dpsm_core import (
    DiagnosticItem,
    render_diagnostics_markdown,
    summarize_diagnostics,
)

CACHE_VERSION = 6

OBS_STATS = (
    ("maxLife", "maxLife", 10.0),
    ("power", "power", 10.0),
    ("def", "def", 10.0),
    ("mdef", "mdef", 10.0),
    ("atkSpeed", "atkSpeed", 1.0),
    ("critRateNoCap", "critRateNoCap", 0.5),
    ("critDmg", "critDmg", 0.5),
    ("evasion", "evasion", 0.5),
    ("healRate", "healRate", 0.5),
)


def _parse_version_tuple(vstr):
    nums = [int(x) for x in re.findall(r"\d+", str(vstr or ""))]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])


def _loadout_to_compact_dict(lo):
    arts = sorted(int(a) for a in (lo.artifacts or ()))
    engs = []
    for e in (lo.engravings or ()):
        engs.append({
            "id": int(e.get("id") or 0),
            "level": int(e.get("level") or 5),
            "mutates": sorted(int(m) for m in (e.get("mutates") or ())),
        })
    engs.sort(key=lambda x: (x["id"], x["level"], tuple(x["mutates"])))
    return {"artifacts": arts, "engravings": engs}


def _compact_dict_to_loadout(d):
    return bm.Loadout(
        artifacts=list(d.get("artifacts") or []),
        engravings=[dict(e) for e in (d.get("engravings") or [])],
    )


def _loadout_fp(ldict):
    return json.dumps(ldict, sort_keys=True, separators=(",", ":"))


def _base_fp(actor_snap, lo, catalog):
    """Fingerprint pre-main-engraving base stats so level-ups are isolated while main-engraving swaps stay pairable."""
    base = actor_snap.get("base") or {}
    if not base or not base.get("life"):
        return None
    ef = lo.combined_effect(catalog, {
        "position": actor_snap.get("position", 2),
        "tribeId": actor_snap.get("tribeId", 0),
        "factionId": actor_snap.get("factionId", 0),
        "attrId": actor_snap.get("attrId", 0),
        "hitType": actor_snap.get("hitType", 1),
    })
    un_hp = float(base.get("life") or 0.0) / max(0.1, 1.0 + ef["main_eng_hp_pct"] / 100.0)
    un_atk = float(base.get("power") or 0.0) / max(0.1, 1.0 + ef["main_eng_atk_pct"] / 100.0)
    un_def = float(base.get("def") or 0.0) / max(0.1, 1.0 + ef["main_eng_def_pct"] / 100.0)
    un_mdef = float(base.get("mdef") or 0.0) / max(0.1, 1.0 + ef["main_eng_mdef_pct"] / 100.0)
    un_aspd = float(base.get("atkSpeed") or 0.0) / max(0.1, 1.0 + ef["main_eng_aspd"] / 100.0)
    # Round to ~0.2% bucket to absorb integer truncation between 【活力】 vs 【破壊】
    def _bkt(v):
        return int(round(v / max(1.0, abs(v) * 0.002))) if v > 0 else 0
    return (
        _bkt(un_hp),
        _bkt(un_atk),
        _bkt(un_def),
        _bkt(un_mdef),
        int(round(un_aspd)),
        int(round(float(base.get("critRate") or 0.0))),
        int(round(float(base.get("critDmg") or 150.0))),
    )


def _has_self_hp_to_atk_skill(actor_snap):
    for sk in (actor_snap.get("skills") or []):
        if "現在耐久の" in str(sk.get("desc") or "") and "攻撃力に加算" in str(sk.get("desc") or ""):
            return True
    return False


def _looks_like_mid_buff_power_snapshot(actor_snap):
    """Detect profile.live.power captured mid-OS/AS1 (e.g. ヒメリナ 30% HP->ATK active during export)."""
    live = actor_snap.get("live") or {}
    base = actor_snap.get("base") or {}
    l_hp = float(live.get("maxLife") or 0.0)
    l_atk = float(live.get("power") or 0.0)
    b_atk = float(base.get("power") or 0.0)
    if _has_self_hp_to_atk_skill(actor_snap) and l_hp > 0.0 and l_atk >= l_hp * 0.25:
        return True
    if b_atk > 0.0 and l_atk >= b_atk * 8.0 and (actor_snap.get("position") or 2) != 1:
        return True
    return False


def _snapshot_from_battle_dict(path, data, catalog, mtime_sec=0.0):
    quest = data.get("quest")
    is_pvp = (quest == 9999)
    mode = "pvp" if is_pvp else "pve"
    ally_actors = []
    enemy_actors = []
    for a, _ in bm._group_non_summon_actors(data):
        if a.get("kind") == "C":
            continue
        prof = a.get("profile") or {}
        base = prof.get("base") or {}
        live, live_src = bm._pick_clean_live(prof)
        lo = bm.extract_actor_loadout(a, catalog)
        compact_lo = _loadout_to_compact_dict(lo)
        slim_abs = []
        for ab in (a.get("abilities") or []):
            slim_abs.append({
                "slot": ab.get("slot"),
                "slotName": ab.get("slotName"),
                "id": ab.get("id"),
                "level": ab.get("level"),
                "name": ab.get("name"),
                "desc": ab.get("desc"),
                "talents": ab.get("talents") or [],
            })
        slim_skills = [
            {
                "id": sk.get("id"),
                "kind": sk.get("kind"),
                "name": sk.get("name"),
                "desc": sk.get("desc"),
                "firstCool": sk.get("firstCool"),
                "cool": sk.get("cool"),
                "duration": sk.get("duration"),
            }
            for sk in (prof.get("skills") or [])
        ]
        rec = {
            "key": a.get("key"),
            "unitId": prof.get("unitId"),
            "name": a.get("name") or f"#{a.get('key')}",
            "team": 1 if a.get("team") == 1 else 2,
            "kind": a.get("kind") or ("P" if a.get("team") == 1 else "E"),
            "position": prof.get("position") or (1 if (a.get("taken") or 0) > 0 else 2),
            "rawPosition": prof.get("position"),
            "attrId": prof.get("attrId", 0),
            "attrName": prof.get("attrName", ""),
            "tribeId": prof.get("tribeId", 0),
            "factionId": int(prof.get("factionId") or 0),
            "factionName": prof.get("factionName", ""),
            "hitType": prof.get("hitType", 1),
            "classId": prof.get("classId"),
            "readErrors": int(prof.get("readErrors") or 0),
            "hasLiveStart": isinstance(prof.get("liveStart"), dict) and float((prof.get("liveStart") or {}).get("maxLife") or 0.0) > 0.0,
            "dealt": float(a.get("dealt") or 0.0),
            "taken": float(a.get("taken") or 0.0),
            "base": dict(base),
            "live": dict(live),
            "liveSource": live_src,
            "loadout": compact_lo,
            "abilities": slim_abs,
            "skills": slim_skills,
        }
        if rec["team"] == 1:
            ally_actors.append(rec)
        else:
            enemy_actors.append(rec)

    tl_rows = [
        {"unit": r.get("unit"), "skill": r.get("skill"), "kind": r.get("kind"), "n": int(r.get("n") or len(r.get("t") or []))}
        for r in ((data.get("skillTimeline") or {}).get("rows") or [])
    ]
    return {
        "file": os.path.basename(path),
        "path": os.path.abspath(path),
        "version": str(data.get("version") or ""),
        "started": str(data.get("started") or ""),
        "quest": quest,
        "mode": mode,
        "duration": float(data.get("duration") or 0.0),
        "mtimeSec": float(mtime_sec),
        "allyActors": ally_actors,
        "enemyActors": enemy_actors,
        "skillTimelineRows": tl_rows,
    }


def _reconstruct_actor_dict(snap_actor):
    return {
        "key": snap_actor.get("key"),
        "name": snap_actor.get("name"),
        "team": snap_actor.get("team", 1),
        "kind": snap_actor.get("kind", "P"),
        "summon": False,
        "dealt": snap_actor.get("dealt", 0.0),
        "taken": snap_actor.get("taken", 0.0),
        "profile": {
            "unitId": snap_actor.get("unitId"),
            "position": snap_actor.get("position", 2),
            "attrId": snap_actor.get("attrId", 0),
            "attrName": snap_actor.get("attrName", ""),
            "tribeId": snap_actor.get("tribeId", 0),
            "factionId": snap_actor.get("factionId", 0),
            "factionName": snap_actor.get("factionName", ""),
            "hitType": snap_actor.get("hitType", 1),
            "base": snap_actor.get("base") or {},
            "live": snap_actor.get("live") or {},
            "skills": snap_actor.get("skills") or [],
        },
        "abilities": snap_actor.get("abilities") or [],
    }


def load_export_snapshots(
    exports_dir,
    catalog,
    limit=200,
    mode="pvp",
    min_version="1.7.62",
    cache_path=DEFAULT_CACHE_PATH,
):
    """Load lightweight battle snapshots with (filename, mtime_ns, size) incremental disk cache."""
    min_ver_t = _parse_version_tuple(min_version) if min_version else (0, 0, 0)
    cache_data = {"cacheVersion": CACHE_VERSION, "entries": {}}
    if cache_path and os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict) and loaded.get("cacheVersion") == CACHE_VERSION:
                cache_data = loaded
        except Exception:
            pass
    entries = cache_data.setdefault("entries", {})

    pattern = os.path.join(exports_dir, "battle_9999_*.json" if mode == "pvp" else "battle_*.json")
    files = glob.glob(pattern)
    files.sort(key=lambda p: (os.path.getmtime(p), p), reverse=True)

    snapshots = []
    cache_dirty = False
    scanned = 0
    for p in files:
        if len(snapshots) >= limit:
            break
        scanned += 1
        try:
            st = os.stat(p)
        except OSError:
            continue
        fname = os.path.basename(p)
        ckey = fname
        centry = entries.get(ckey)
        if (
            isinstance(centry, dict)
            and centry.get("mtime_ns") == st.st_mtime_ns
            and centry.get("size") == st.st_size
            and isinstance(centry.get("snap"), dict)
        ):
            snap = centry["snap"]
        else:
            try:
                with open(p, "r", encoding="utf-8") as f:
                    raw = json.load(f)
            except Exception:
                continue
            snap = _snapshot_from_battle_dict(p, raw, catalog, mtime_sec=st.st_mtime)
            entries[ckey] = {"mtime_ns": st.st_mtime_ns, "size": st.st_size, "snap": snap}
            cache_dirty = True

        if mode != "all" and snap.get("mode") != mode:
            continue
        if _parse_version_tuple(snap.get("version")) < min_ver_t:
            continue
        if not snap.get("allyActors"):
            continue
        snapshots.append(snap)

    if cache_dirty and cache_path:
        try:
            parent = os.path.dirname(os.path.abspath(cache_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache_data, f, ensure_ascii=False)
        except Exception:
            pass
    return snapshots


def _team_loadouts_map(snap):
    out = {}
    for a in snap.get("allyActors") or []:
        out[a["name"]] = _compact_dict_to_loadout(a["loadout"])
    return out


def _art_name(catalog, aid):
    return str((catalog.artifacts_by_id.get(aid) or {}).get("name") or f"art#{aid}")


def _format_loadout_diff(lo_x, lo_y, catalog):
    ax = collections.Counter(lo_x.artifacts or [])
    ay = collections.Counter(lo_y.artifacts or [])
    rem_ids = [aid for aid, c in (ax - ay).items() for _ in range(c)]
    add_ids = [aid for aid, c in (ay - ax).items() for _ in range(c)]
    rem_names = {_art_name(catalog, aid) for aid in rem_ids}
    add_names = {_art_name(catalog, aid) for aid in add_ids}
    overlap_names = rem_names & add_names

    def _lbl(aid):
        nm = _art_name(catalog, aid)
        return f"{nm}#{aid}" if nm in overlap_names else nm

    rem_a = [_lbl(aid) for aid in rem_ids]
    add_a = [_lbl(aid) for aid in add_ids]
    parts = []
    if rem_a or add_a:
        parts.append(f"神器(-{'+'.join(rem_a) or '无'} / +{'+'.join(add_a) or '无'})")
    if lo_x.engravings != lo_y.engravings:
        parts.append("刻印/变异变更")
    return "；".join(parts) or "配装变更"


_INHERENT_VOLATILE_END_STATS = {"atkSpeed", "critRateNoCap", "healRate"}


def _build_p25_live(obs_sub):
    """Aggregate lower-quartile (p25) live stats across identical-loadout battles to strip battle-end temp buffs.

    When a bucket mixes v1.7.68+ `profile.liveStart` captures with legacy battle-end `profile.live` captures,
    prefer the clean `liveStart` subset exclusively so legacy noise cannot pollute the baseline.
    Returns ``(rep_live, intra_volatile, used_live_start)``.
    """
    ls_sub = [item for item in obs_sub if item[1].get("liveSource") == "liveStart"]
    used_live_start = bool(ls_sub)
    work_sub = ls_sub if used_live_start else obs_sub
    rep_live = dict(work_sub[0][1].get("live") or {})
    intra_volatile = set()
    if len(work_sub) < 2:
        return rep_live, intra_volatile, used_live_start
    for live_k, _, abs_floor in OBS_STATS:
        vals = [
            float((a.get("live") or {}).get(live_k))
            for _, a, _, _, _ in work_sub
            if (a.get("live") or {}).get(live_k) is not None
        ]
        if len(vals) < 2:
            continue
        vals.sort()
        p25_idx = max(0, (len(vals) - 1) // 4)
        rep_live[live_k] = vals[p25_idx]
        vmin, vmax = vals[0], vals[-1]
        if (vmax - vmin) >= abs_floor:
            if vmin > 0.0:
                if (vmax - vmin) / vmin > 0.02:
                    intra_volatile.add(live_k)
            elif vmax >= 5.0:
                intra_volatile.add(live_k)
    return rep_live, intra_volatile, used_live_start


_JST_TZ = datetime.timezone(datetime.timedelta(hours=9))
_ARENA_WEEK_RESET_OFFSET = datetime.timedelta(hours=5)


def _arena_week_bucket(snap):
    """Isolate PvP Arena weekly rule rotations (ISO week normalized to JST Monday 05:00 reset) in B1/B2."""
    if snap.get("mode") != "pvp":
        return None
    s = str(snap.get("started") or "").strip()
    dt = None
    if s:
        try:
            dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            dt = None
    if dt is None:
        mt = float(snap.get("mtimeSec") or 0.0)
        if mt > 0.0:
            try:
                dt = datetime.datetime.fromtimestamp(mt, tz=_JST_TZ)
            except Exception:
                dt = None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_JST_TZ)
    else:
        dt = dt.astimezone(_JST_TZ)
    shifted = dt - _ARENA_WEEK_RESET_OFFSET
    iso = shifted.isocalendar()
    return (int(iso[0]), int(iso[1]))


def run_stat_ab_audit(snapshots, catalog, stat_tol=0.02, max_day_gap=14.0):
    """Module B1 (P0 + P1.5 + P2): Natural A/B pairs rebuild_stats check with weekly-rule & volatility isolation."""
    buckets = collections.defaultdict(list)
    for snap in snapshots:
        tmap = _team_loadouts_map(snap)
        mode_scale = 9.0 if snap.get("quest") == 9999 else 1.0
        week_bkt = _arena_week_bucket(snap)
        for a in snap.get("allyActors") or []:
            if not (a.get("base") and a.get("live")):
                continue
            lo = tmap[a["name"]]
            bfp = _base_fp(a, lo, catalog)
            if bfp is None:
                continue
            uid = a.get("unitId") or a["name"]
            # Require identical ally teammate roster + same PvP arena week so team buffs & weekly rule shifts stay isolated
            teammate_roster = tuple(sorted(ta["name"] for ta in (snap.get("allyActors") or []) if ta["name"] != a["name"]))
            buckets[(uid, snap["mode"], week_bkt, bfp, teammate_roster)].append((snap, a, lo, tmap, mode_scale))

    diags = []
    ab_pairs_meta = []
    pairs_tested = 0
    mid_buff_power_skipped = 0
    volatile_downgraded = 0
    live_start_pairs = 0
    gear_stat_errs = collections.defaultdict(list)  # (art_id, stat_name) -> list of signed rel_err_pct

    for bkey, obs_list in buckets.items():
        if len(obs_list) < 2:
            continue
        obs_list.sort(key=lambda x: x[0].get("mtimeSec", 0.0), reverse=True)
        # Group by identical self loadout first; compute intra-bucket volatility ONLY within identical teammate artifacts
        # so unmodeled teammate auras are not mistaken for random battle-end snapshot jitter.
        by_lfp = collections.defaultdict(list)
        for item in obs_list:
            by_lfp[_loadout_fp(item[1]["loadout"])].append(item)
        if len(by_lfp) < 2:
            continue

        def _tm_gear_fp(snap_i, self_nm):
            return tuple(sorted(
                (ta["name"], tuple(sorted((ta.get("loadout") or {}).get("artifacts") or [])))
                for ta in (snap_i.get("allyActors") or [])
                if ta["name"] != self_nm
            ))

        unit_volatile_stats = set()
        lfp_reps = []  # list of (lfp, rep_tuple, rep_live, count, used_live_start)
        for lfp, sub in by_lfp.items():
            sub.sort(key=lambda x: x[0].get("mtimeSec", 0.0), reverse=True)
            by_tmg = collections.defaultdict(list)
            for item in sub:
                by_tmg[_tm_gear_fp(item[0], item[1]["name"])].append(item)
            for tmg_sub in by_tmg.values():
                _, tmg_vol, _ = _build_p25_live(tmg_sub)
                unit_volatile_stats |= tmg_vol
            # Pick the largest (most consistent) teammate-gear subgroup for clean p25 baseline
            main_tmg_sub = max(by_tmg.values(), key=lambda g: (len(g), g[0][0].get("mtimeSec", 0.0)))
            rep_live, _, used_ls = _build_p25_live(main_tmg_sub)
            rep_pool = [x for x in main_tmg_sub if x[1].get("liveSource") == "liveStart"] if used_ls else main_tmg_sub
            p25_hp = float(rep_live.get("maxLife") or 0.0)
            rep_item = min(
                rep_pool,
                key=lambda x: (abs(float((x[1].get("live") or {}).get("maxLife") or 0.0) - p25_hp), -x[0].get("mtimeSec", 0.0)),
            )
            lfp_reps.append((lfp, rep_item, rep_live, len(rep_pool), used_ls))
        lfp_reps.sort(key=lambda x: x[1][0].get("mtimeSec", 0.0), reverse=True)

        seen_lo_pairs = set()
        for i in range(len(lfp_reps)):
            lfp_x, (sx, ax, lox, tmapx, scale_x), rep_live_x, nx, used_ls_x = lfp_reps[i]
            for j in range(i + 1, len(lfp_reps)):
                lfp_y, (sy, ay, loy, tmapy, scale_y), rep_live_y, ny, used_ls_y = lfp_reps[j]
                if abs(sx.get("mtimeSec", 0.0) - sy.get("mtimeSec", 0.0)) > max_day_gap * 86400.0:
                    continue
                dedup_k = (ax["name"], min(lfp_x, lfp_y), max(lfp_x, lfp_y))
                if dedup_k in seen_lo_pairs:
                    continue
                seen_lo_pairs.add(dedup_k)

                other_ax = bm._other_team_water_aura(tmapx, ax["name"], catalog, team_actors=sx.get("allyActors"))
                other_ay = bm._other_team_water_aura(tmapy, ay["name"], catalog, team_actors=sy.get("allyActors"))
                act_x = _reconstruct_actor_dict(ax)
                act_x["profile"]["live"] = dict(rep_live_x)
                ch_x = bm.extract_unit_chassis(
                    act_x, catalog, lox, mode_hp_scale=scale_x, other_team_aura=other_ax,
                )
                pred_y = bm.rebuild_stats(ch_x, catalog, loy, other_team_aura=other_ay)
                live_y = rep_live_y
                pairs_tested += 1

                both_live_start = (used_ls_x and used_ls_y)
                if both_live_start:
                    live_start_pairs += 1
                ax_rep = dict(ax, live=rep_live_x)
                ay_rep = dict(ay, live=rep_live_y)
                skip_power = (not both_live_start) and (
                    _looks_like_mid_buff_power_snapshot(ax_rep) or _looks_like_mid_buff_power_snapshot(ay_rep)
                )
                if skip_power:
                    mid_buff_power_skipped += 1

                mismatches = []
                crit_lim = float(live_y.get("critRateLimit") or catalog.crit_limit_default or 50.0)
                for live_k, pred_k, abs_floor in OBS_STATS:
                    if live_k == "power" and skip_power:
                        continue
                    if live_k == "critRateNoCap" and live_y.get("critRateNoCap") is None:
                        obs_v = float(live_y.get("critRate") or 0.0)
                        pred_v = float(pred_y.get("critRate") or 0.0)
                        if obs_v >= crit_lim - 0.1 or pred_v >= crit_lim - 0.1:
                            continue
                    else:
                        if live_y.get(live_k) is None:
                            continue
                        obs_v = float(live_y.get(live_k) or 0.0)
                        pred_v = float(pred_y.get(pred_k) or 0.0)
                    diff = pred_v - obs_v
                    denom = max(1.0, abs(obs_v))
                    is_vol = (live_k in unit_volatile_stats) or (
                        (not both_live_start) and live_k in _INHERENT_VOLATILE_END_STATS and (nx < 2 or ny < 2)
                    )
                    if not is_vol and live_k in ("maxLife", "power", "def", "mdef", "critRateNoCap", "critDmg", "healRate"):
                        signed_err_pct = (diff / denom) * 100.0
                        arts_x = set(lox.artifacts or ())
                        arts_y = set(loy.artifacts or ())
                        for aid in (arts_y - arts_x):
                            gear_stat_errs[(aid, live_k)].append(signed_err_pct)
                        for aid in (arts_x - arts_y):
                            gear_stat_errs[(aid, live_k)].append(-signed_err_pct)
                    if abs(diff) < abs_floor:
                        continue
                    rel = abs(diff) / denom
                    if rel > stat_tol:
                        mismatches.append({
                            "stat": live_k,
                            "observed": round(obs_v, 2),
                            "predicted": round(pred_v, 2),
                            "relErrPct": round((diff / denom) * 100.0, 2),
                            "volatile": is_vol,
                        })

                ab_pairs_meta.append({
                    "unit": ax["name"],
                    "battleX": sx["file"],
                    "pathX": sx["path"],
                    "battleY": sy["file"],
                    "pathY": sy["path"],
                    "snapX": sx,
                    "snapY": sy,
                    "actorX": ax,
                    "actorY": ay,
                    "loadoutX": lox,
                    "loadoutY": loy,
                    "diffDesc": _format_loadout_diff(lox, loy, catalog),
                    "mismatches": mismatches,
                })

                if mismatches:
                    stable_ms = [m for m in mismatches if not m["volatile"]]
                    vol_ms = [m for m in mismatches if m["volatile"]]
                    diff_s = _format_loadout_diff(lox, loy, catalog)
                    if stable_ms:
                        top_m = max(stable_ms, key=lambda m: abs(m["relErrPct"]))
                        diags.append(DiagnosticItem(
                            code="AB_STAT_FORMULA_ERROR",
                            severity="BLOCK",
                            layer="B_STAT_AB",
                            scope="corpus",
                            target=f"{ax['name']} / {top_m['stat']}",
                            title=f"自然 A/B 换装属性预测误差 {top_m['relErrPct']:+.1f}% ({diff_s})",
                            evidence={
                                "unit": ax["name"],
                                "battlePair": [sx["file"], sy["file"]],
                                "bucketSamples": [nx, ny],
                                "gearDiff": diff_s,
                                "stat": top_m["stat"],
                                "observed": top_m["observed"],
                                "predicted": top_m["predicted"],
                                "relErrPct": top_m["relErrPct"],
                                "allMismatches": [f"{m['stat']}:{m['relErrPct']:+.1f}%" for m in stable_ms[:4]],
                            },
                            suspectedCause="rebuild_stats 对该神器/刻印的加算池、乘算池、非叠加规则或跨队友光环建模与实机不一致",
                            userAction=f"对照 {sx['file']} 与 {sy['file']} 中 {ax['name']} 的 {top_m['stat']} 实测与公式，校准 battle_model.py",
                            affectedUnits=[ax["name"]],
                        ))
                    for vm in vol_ms:
                        volatile_downgraded += 1
                        diags.append(DiagnosticItem(
                            code="AB_STAT_VOLATILE_SNAPSHOT",
                            severity="INFO",
                            layer="B_STAT_AB",
                            scope="corpus",
                            target=f"{ax['name']} / {vm['stat']}",
                            title=f"战终临时 Buff 波动属性偏差 {vm['relErrPct']:+.1f}% ({diff_s})",
                            evidence={
                                "unit": ax["name"],
                                "battlePair": [sx["file"], sy["file"]],
                                "bucketSamples": [nx, ny],
                                "stat": vm["stat"],
                                "observed": vm["observed"],
                                "predicted": vm["predicted"],
                                "relErrPct": vm["relErrPct"],
                                "volatileSnapshot": True,
                            },
                            suspectedCause="该属性在同装同队历史场次中存在战终临时 Buff 波动（如奥义攻速/暴击/永续叠血），已自动降级为 INFO",
                            userAction="如后续插件导出 profile.liveStart，可升级为开局基线精确复核",
                            affectedUnits=[ax["name"]],
                        ))

    # C3: Per-gear systematic residual bias attribution (n >= 5, |median| >= 2.0%, IQR < 1.0%)
    gear_bias_flagged = 0
    for (aid, stat_k), vals in sorted(gear_stat_errs.items()):
        if len(vals) < 5:
            continue
        sv = sorted(vals)
        med = statistics.median(sv)
        q25 = sv[max(0, (len(sv) - 1) // 4)]
        q75 = sv[min(len(sv) - 1, (3 * (len(sv) - 1)) // 4)]
        iqr = q75 - q25
        if abs(med) >= 2.0 and iqr < 1.0:
            gear_bias_flagged += 1
            anm = _art_name(catalog, aid)
            diags.append(DiagnosticItem(
                code="GEAR_RESIDUAL_BIAS",
                severity="WARN",
                layer="B_STAT_AB",
                scope="corpus",
                target=f"{anm}(id={aid}) / {stat_k}",
                title=f"神器【{anm}】在 {stat_k} 上存在系统性残差偏移 {med:+.2f}% (n={len(vals)})",
                evidence={
                    "artifactId": aid,
                    "artifactName": anm,
                    "stat": stat_k,
                    "samples": len(vals),
                    "medianErrPct": round(med, 2),
                    "iqrPct": round(iqr, 2),
                },
                suspectedCause="该装备在多次跨战报换装中呈现稳定同向偏差（低 IQR），疑似动态词条混入静态面板或光环口径有误",
                userAction=f"核查 battle_model.py 中【{anm}】(id={aid}) 对 {stat_k} 的解析逻辑",
            ))

    return diags, ab_pairs_meta, {
        "pairsTested": pairs_tested,
        "liveStartPairs": live_start_pairs,
        "midBuffPowerSkipped": mid_buff_power_skipped,
        "volatileDowngraded": volatile_downgraded,
        "gearBiasFlagged": gear_bias_flagged,
    }


def run_team_aura_audit(snapshots, catalog, aura_tol=0.015, max_day_gap=14.0):
    """Module B2 (P0): Detect unexplained cross-battle live stat drift under identical self loadout & attribute to teammate/artifact changes."""
    buckets = collections.defaultdict(list)
    for snap in snapshots:
        tmap = _team_loadouts_map(snap)
        mode_scale = 9.0 if snap.get("quest") == 9999 else 1.0
        week_bkt = _arena_week_bucket(snap)
        for a in snap.get("allyActors") or []:
            if not (a.get("base") and a.get("live")):
                continue
            lo = tmap[a["name"]]
            bfp = _base_fp(a, lo, catalog)
            if bfp is None:
                continue
            lfp = _loadout_fp(a["loadout"])
            uid = a.get("unitId") or a["name"]
            buckets[(uid, snap["mode"], week_bkt, bfp, lfp)].append((snap, a, lo, tmap, mode_scale))

    def _teammate_features(snap, self_name):
        feats = set()
        for ta in snap.get("allyActors") or []:
            if ta["name"] == self_name:
                continue
            feats.add(f"队友:{ta['name']}")
            for aid in (ta.get("loadout") or {}).get("artifacts") or []:
                feats.add(f"队友神器:{_art_name(catalog, aid)}(id={aid})")
        return feats

    # Track per (stat, feature) drift consistency across all same-loadout pairs
    feature_drift_hits = collections.defaultdict(list)  # (stat, feature) -> list of (pct_delta, unit, attrName, bX, bY)
    feature_total_changes = collections.Counter()       # (stat, feature) -> total same-loadout pairs where feature changed
    drift_events_count = 0

    check_stats = ("maxLife", "power", "def", "mdef", "atkSpeed")
    for bkey, obs_list in buckets.items():
        if len(obs_list) < 2:
            continue
        obs_list.sort(key=lambda x: x[0].get("mtimeSec", 0.0), reverse=True)
        # Cap pair comparisons per bucket to recent 12 battles to keep runtime O(N)
        capped = obs_list[:12]
        for i in range(len(capped)):
            sx, ax, lox, tmapx, scale_x = capped[i]
            fx = _teammate_features(sx, ax["name"])
            other_ax = bm._other_team_water_aura(tmapx, ax["name"], catalog, team_actors=sx.get("allyActors"))
            ch_x = bm.extract_unit_chassis(
                _reconstruct_actor_dict(ax), catalog, lox, mode_hp_scale=scale_x, other_team_aura=other_ax,
            )
            for j in range(i + 1, len(capped)):
                sy, ay, loy, tmapy, _ = capped[j]
                if abs(sx.get("mtimeSec", 0.0) - sy.get("mtimeSec", 0.0)) > max_day_gap * 86400.0:
                    continue
                fy = _teammate_features(sy, ay["name"])
                if fx == fy:
                    continue
                added = fy - fx
                removed = fx - fy
                changed = added | removed
                other_ay = bm._other_team_water_aura(tmapy, ay["name"], catalog, team_actors=sy.get("allyActors"))
                pred_y = bm.rebuild_stats(ch_x, catalog, loy, other_team_aura=other_ay)
                live_x = ax.get("live") or {}
                live_y = ay.get("live") or {}
                skip_power = _looks_like_mid_buff_power_snapshot(ax) or _looks_like_mid_buff_power_snapshot(ay)

                for stat in check_stats:
                    if stat == "power" and skip_power:
                        continue
                    vx = float(live_x.get(stat) or 0.0)
                    vy = float(live_y.get(stat) or 0.0)
                    py = float(pred_y.get(stat) or 0.0)
                    if vx <= 10.0 or vy <= 10.0:
                        continue
                    for feat in changed:
                        feature_total_changes[(stat, feat)] += 1
                    # Unexplained drift = actual live_Y diverges from model pred_Y (which already accounts for modeled auras)
                    unexp_rel = (vy - py) / max(1.0, py)
                    if abs(unexp_rel) <= aura_tol:
                        continue
                    drift_events_count += 1
                    # Positive unexplained drift in Y aligns with features added in Y; negative aligns with features removed in Y
                    aligned_feats = added if unexp_rel > 0 else removed
                    signed_mag = abs(unexp_rel) * 100.0
                    for feat in aligned_feats:
                        feature_drift_hits[(stat, feat)].append((
                            signed_mag,
                            ax["name"],
                            ax.get("attrName") or str(ax.get("attrId") or ""),
                            sx["file"],
                            sy["file"],
                        ))

    diags = []
    for (stat, feat), hits in feature_drift_hits.items():
        # Count distinct battle pairs / affected observations
        distinct_pairs = {(h[1], min(h[3], h[4]), max(h[3], h[4])) for h in hits}
        support = len(distinct_pairs)
        total_chg = max(support, feature_total_changes.get((stat, feat), support))
        precision = support / max(1, total_chg)
        if support < 2 or precision < 0.75:
            continue
        med_mag = statistics.median(h[0] for h in hits)
        aff_units = sorted({h[1] for h in hits})
        aff_attrs = sorted({h[2] for h in hits if h[2]})
        sev = "BLOCK" if (support >= 3 and med_mag >= 5.0) else "WARN"
        diags.append(DiagnosticItem(
            code="SUSPECTED_UNMODELED_TEAM_AURA",
            severity=sev,
            layer="B_AURA",
            scope="corpus",
            target=f"{feat} -> {stat}",
            title=f"疑似未建模团队光环 (+{med_mag:.1f}% {stat}，支持 {support} 组)",
            evidence={
                "feature": feat,
                "stat": stat,
                "medianDriftPct": round(med_mag, 2),
                "support": support,
                "precision": round(precision, 3),
                "affectedAttrs": aff_attrs,
                "samplePair": [hits[0][3], hits[0][4]],
            },
            suspectedCause=f"本人底盘与装备完全不变，但 {feat} 进出队伍时目标 {stat} 稳定漂移约 {med_mag:.1f}%",
            userAction=f"核查 {feat} 是否带有全队/同属性光环效果并在 battle_model.py 中补齐跨队友传导",
            affectedUnits=aff_units,
        ))
    return diags, {"driftEvents": drift_events_count}


def run_l1_ab_audit(ab_pairs_meta, catalog, ratio_tol=0.10, min_hits=10):
    """Module B3 (P1): Cross-battle same-opponent L1 counterfactual per-hit damage ratio check (>10% -> WARN)."""
    diags = []
    pairs_checked = 0
    file_cache = {}

    def _load_full(path):
        if path not in file_cache:
            with open(path, "r", encoding="utf-8") as f:
                file_cache[path] = json.load(f)
        return file_cache[path]

    for pm in ab_pairs_meta:
        sx = pm["snapX"]
        sy = pm["snapY"]
        # Require same enemy roster to avoid comparing e.g. vs ク＝ルヴィ (-40% DR) against a non-ク＝ルヴィ team
        ex_names = {e["name"] for e in (sx.get("enemyActors") or [])}
        ey_names = {e["name"] for e in (sy.get("enemyActors") or [])}
        if ex_names != ey_names:
            continue
        ex_map = {(e.get("unitId") or e["name"]): e for e in (sx.get("enemyActors") or [])}
        ey_map = {(e.get("unitId") or e["name"]): e for e in (sy.get("enemyActors") or [])}
        common_foes = []
        for fid in set(ex_map.keys()) & set(ey_map.keys()):
            dx = float((ex_map[fid].get("live") or {}).get("def") or 0.0)
            dy = float((ey_map[fid].get("live") or {}).get("def") or 0.0)
            mx = float((ex_map[fid].get("live") or {}).get("mdef") or 0.0)
            my = float((ey_map[fid].get("live") or {}).get("mdef") or 0.0)
            if dx > 0 and dy > 0 and abs(dx - dy) / max(dx, dy) > 0.10:
                continue
            if mx > 0 and my > 0 and abs(mx - my) / max(mx, my) > 0.10:
                continue
            common_foes.append(ex_map[fid]["name"])
        if not common_foes:
            continue

        try:
            full_x = _load_full(pm["pathX"])
            full_y = _load_full(pm["pathY"])
        except Exception:
            continue

        uname = pm["unit"]
        foe_set = set(common_foes)

        def _median_hit_vs_foes(full_d):
            akey_set = {a.get("key") for a in (full_d.get("actors") or []) if a.get("team") == 1 and a.get("name") == uname and not a.get("summon")}
            vkey_set = {a.get("key") for a in (full_d.get("actors") or []) if a.get("team") == 2 and a.get("name") in foe_set and not a.get("summon")}
            vals = []
            for ev in (full_d.get("events") or []):
                if ev.get("type") != "dmg" or ev.get("friendly"):
                    continue
                if ev.get("atkKey") in akey_set and ev.get("vicKey") in vkey_set:
                    amt = float(ev.get("amount") or 0.0)
                    if amt >= 50.0:
                        vals.append(amt)
            return vals

        hits_x = _median_hit_vs_foes(full_x)
        hits_y = _median_hit_vs_foes(full_y)
        if len(hits_x) < min_hits or len(hits_y) < min_hits:
            continue

        act_x = next((a for a, _ in bm._group_non_summon_actors(full_x) if a.get("team") == 1 and a.get("name") == uname), None)
        if not act_x:
            continue
        uc_x = bm.prepare_unit_l1_cache(full_x, act_x, catalog)
        ev_x = bm.evaluate_loadout_l1(uc_x, catalog, pm["loadoutX"])
        tmapy = _team_loadouts_map(sy)
        other_ay = bm._other_team_water_aura(tmapy, uname, catalog, team_actors=sy.get("allyActors"))
        ev_y = bm.evaluate_loadout_l1(uc_x, catalog, pm["loadoutY"], other_team_aura=other_ay)
        if ev_x["expectedDamage"] <= 100.0 or ev_y["expectedDamage"] <= 100.0:
            continue

        pred_ratio = ev_y["expectedDamage"] / ev_x["expectedDamage"]
        obs_ratio = statistics.mean(hits_y) / max(1.0, statistics.mean(hits_x))
        rel_diff = (pred_ratio - obs_ratio) / max(1e-6, obs_ratio)
        pairs_checked += 1
        if abs(rel_diff) > ratio_tol:
            diags.append(DiagnosticItem(
                code="AB_L1_DAMAGE_RATIO_ERROR",
                severity="WARN",
                layer="B_L1_AB",
                scope="corpus",
                target=f"{uname} ({pm['diffDesc']})",
                title=f"同对手换装 L1 伤害倍率偏差 {rel_diff * 100:+.1f}% (预测 {pred_ratio:.2f}x vs 实测 {obs_ratio:.2f}x)",
                evidence={
                    "unit": uname,
                    "battlePair": [sx["file"], sy["file"]],
                    "commonFoes": common_foes[:3],
                    "hitsX": len(hits_x),
                    "hitsY": len(hits_y),
                    "predRatio": round(pred_ratio, 3),
                    "obsRatio": round(obs_ratio, 3),
                    "relErrPct": round(rel_diff * 100.0, 1),
                },
                suspectedCause="L1 对该装备组合的暴击/贯通/增伤/攻速或血转攻换算与同对手实机单跳均值存在偏差",
                userAction=f"对照 {sx['file']} 与 {sy['file']} 的单跳伤害分布，核验 {uname} 的 L1 反事实公式",
                affectedUnits=[uname],
            ))
    return diags, {"l1PairsChecked": pairs_checked}


def run_corpus_coverage_audit(snapshots, catalog, top_n=10):
    """Module B4 (P1): Rank most frequent unmodeled high-impact kits across the battle corpus."""
    counts = collections.Counter()
    samples = collections.defaultdict(list)
    details = {}
    probe_cal = {"status": "degraded", "metrics": {"wapePct": 25.0, "maxCarryAbsRelErrPct": 25.0}}

    for snap in snapshots:
        pseudo = {
            "version": snap.get("version"),
            "quest": snap.get("quest"),
            "actors": [_reconstruct_actor_dict(a) for a in (snap.get("allyActors") or []) + (snap.get("enemyActors") or [])],
            "skillTimeline": {"rows": snap.get("skillTimelineRows") or []},
        }
        items = bm.audit_kit_coverage(pseudo, probe_cal, catalog=catalog)
        for it in items:
            key = it.target
            counts[key] += 1
            if len(samples[key]) < 3:
                samples[key].append(snap["file"])
            details[key] = (it.evidence or {}).get("items") or []

    leaderboard = []
    diags = []
    for target, cnt in counts.most_common(top_n):
        row = {
            "target": target,
            "appearances": cnt,
            "unmodeledItems": details.get(target) or [],
            "sampleBattles": samples.get(target) or [],
        }
        leaderboard.append(row)
        diags.append(DiagnosticItem(
            code="CORPUS_UNMODELED_KIT_TOP",
            severity="INFO",
            layer="B_COVERAGE",
            scope="corpus",
            target=target,
            title=f"语料库高频未完全建模角色（出现 {cnt} 场）",
            evidence={"appearances": cnt, "items": row["unmodeledItems"][:3], "samples": row["sampleBattles"]},
            suspectedCause="该角色在近期对局高频出现且含未建模高影响机制",
            userAction=f"按出场频次优先考虑为 {target} 补齐技能/被动建模",
        ))
    return diags, leaderboard


def run_gear_contract_audit(snapshots, catalog):
    """Module B5 (C1.2): Audit runtime 神器/刻印 cond predicates, non-Passive static tids, and sentinel params (>=9000)."""
    diags = []
    unsupported_conds = collections.defaultdict(lambda: {"count": 0, "items": set(), "samples": [], "tids": set(), "timings": set()})
    unhandled_dyn_static = collections.defaultdict(lambda: {"count": 0, "items": set(), "samples": []})
    sentinel_leaks = collections.defaultdict(lambda: {"count": 0, "items": set(), "samples": []})
    gear_talents_scanned = 0
    sentinel_checked = 0

    for snap in (snapshots or ()):
        fname = snap.get("file") or ""
        for a in (snap.get("allyActors") or []) + (snap.get("enemyActors") or []):
            for ab in (a.get("abilities") or []):
                slot_nm = str(ab.get("slotName") or "")
                slot_id = ab.get("slot")
                if slot_nm not in ("神器", "刻印") and slot_id not in (9, 10):
                    continue
                is_art = (slot_nm == "神器" or slot_id == 9)
                slot_label = "神器" if is_art else "刻印"
                item_nm = str(ab.get("name") or f"{slot_label}#{ab.get('id')}")
                ab_id = ab.get("id")
                for t in (ab.get("talents") or []):
                    gear_talents_scanned += 1
                    tid = t.get("type")
                    timing = str(t.get("timing") or "")
                    cond = str(t.get("cond") or "")

                    # 1) Atomic cond predicate coverage against bm.SUPPORTED_GEAR_CONDS
                    if cond:
                        for part in cond.split("+"):
                            m = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", part.strip())
                            if not m:
                                continue
                            pred = m.group(1)
                            if pred not in bm.SUPPORTED_GEAR_CONDS:
                                rec = unsupported_conds[(slot_label, pred)]
                                rec["count"] += 1
                                rec["items"].add(item_nm)
                                if tid is not None:
                                    rec["tids"].add(tid)
                                if timing:
                                    rec["timings"].add(timing)
                                if fname and fname not in rec["samples"] and len(rec["samples"]) < 3:
                                    rec["samples"].append(fname)

                    # 2) Non-Passive static-panel tid isolation check
                    if tid in bm.STATIC_PANEL_TIDS and timing not in ("Passive", "Status", "1", "26", ""):
                        is_isolated = False
                        if is_art:
                            ef_chk = catalog.artifact_effect(ab_id, {"position": 1, "factionId": 1}, runtime_ab=ab)
                            is_isolated = (ab_id in catalog.artifacts_by_id) or all(abs(ef_chk.get(k, 0.0)) < 1e-6 for k in bm.STATIC_PANEL_KEYS)
                        else:
                            norm_nm = " ".join(item_nm.split())
                            mid = catalog.mutates_by_text.get(norm_nm)
                            if mid is not None:
                                ef_m = catalog.mutate_effect(mid, {"position": 1})
                                is_isolated = all(abs(ef_m.get(k, 0.0)) < 1e-6 for k in bm.STATIC_PANEL_KEYS)
                        if not is_isolated:
                            rec = unhandled_dyn_static[(slot_label, tid, timing)]
                            rec["count"] += 1
                            rec["items"].add(item_nm)
                            if fname and fname not in rec["samples"] and len(rec["samples"]) < 3:
                                rec["samples"].append(fname)

                    # 3) Sentinel parameter guard (e.g. p=[99999] on OS +50% crit 3s), excluding tid=1012 incarnation IDs
                    raw_p = t.get("p") or []
                    if raw_p and tid != 1012:
                        try:
                            p0 = float(raw_p[0])
                        except (TypeError, ValueError):
                            p0 = 0.0
                        if abs(p0) >= 9000.0:
                            sentinel_checked += 1
                            leaked = False
                            if is_art:
                                ef_chk = catalog.artifact_effect(ab_id, {"position": 1, "factionId": 1}, runtime_ab=ab)
                                leaked = any(abs(ef_chk.get(k, 0.0)) >= 1000.0 for k in bm.STATIC_PANEL_KEYS)
                            else:
                                norm_nm = " ".join(item_nm.split())
                                mid = catalog.mutates_by_text.get(norm_nm)
                                if mid is not None:
                                    ef_m = catalog.mutate_effect(mid, {"position": 1})
                                    leaked = any(abs(ef_m.get(k, 0.0)) >= 1000.0 for k in bm.STATIC_PANEL_KEYS)
                            if leaked:
                                rec = sentinel_leaks[(slot_label, tid, int(p0))]
                                rec["count"] += 1
                                rec["items"].add(item_nm)
                                if fname and fname not in rec["samples"] and len(rec["samples"]) < 3:
                                    rec["samples"].append(fname)

    for (slot_label, pred), rec in sorted(unsupported_conds.items()):
        diags.append(DiagnosticItem(
            code="UNSUPPORTED_GEAR_COND",
            severity="BLOCK",
            layer="B_CONTRACT",
            scope="corpus",
            target=f"{slot_label} / cond={pred}",
            title=f"实机装备出现未受支持条件谓词 {pred} ({rec['count']} 次)",
            evidence={
                "slot": slot_label,
                "condPredicate": pred,
                "occurrences": rec["count"],
                "items": sorted(rec["items"])[:4],
                "tids": sorted(rec["tids"])[:4],
                "timings": sorted(rec["timings"])[:4],
                "samples": rec["samples"],
            },
            suspectedCause=f"实机战报中出现解析器未接入的装备条件谓词 `{pred}`，可能被静默当成无条件常驻生效",
            userAction=f"在 battle_model.py 中核实并接入 `{pred}` 条件语义后，再将其加入 SUPPORTED_GEAR_CONDS",
        ))

    for (slot_label, tid, timing), rec in sorted(unhandled_dyn_static.items()):
        diags.append(DiagnosticItem(
            code="UNHANDLED_DYNAMIC_STATIC_TID",
            severity="BLOCK",
            layer="B_CONTRACT",
            scope="corpus",
            target=f"{slot_label} / tid={tid}@{timing}",
            title=f"非 Passive 装备词条 tid={tid}({timing}) 未做动态分流",
            evidence={
                "slot": slot_label,
                "tid": tid,
                "timing": timing,
                "occurrences": rec["count"],
                "items": sorted(rec["items"])[:4],
                "samples": rec["samples"],
            },
            suspectedCause="触发型静态属性词条若直接写入静态面板，会污染 extract_unit_chassis 面板反推",
            userAction=f"在 battle_model.py 中为 tid={tid}@{timing} 添加动态分流字段并确保不写入 STATIC_PANEL_KEYS",
        ))

    for (slot_label, tid, p0), rec in sorted(sentinel_leaks.items()):
        diags.append(DiagnosticItem(
            code="SENTINEL_PARAM_LEAK",
            severity="BLOCK",
            layer="B_CONTRACT",
            scope="corpus",
            target=f"{slot_label} / tid={tid} p0={p0}",
            title=f"装备占位参数 p0={p0} 泄漏进入静态面板数值",
            evidence={"slot": slot_label, "tid": tid, "p0": p0, "items": sorted(rec["items"])[:4], "samples": rec["samples"]},
            suspectedCause="异常大占位参数（如 99999）被当成普通百分比直接累加到静态属性",
            userAction="在解析路径中添加 abs(pv) >= 9000 保护或显式映射该条目语义",
        ))

    return diags, {
        "b5GearTalentsScanned": gear_talents_scanned,
        "b5UnsupportedConds": len(unsupported_conds),
        "b5UnhandledDynStatic": len(unhandled_dyn_static),
        "b5SentinelChecked": sentinel_checked,
        "b5SentinelLeaks": len(sentinel_leaks),
    }


def run_profile_integrity_audit(snapshots, masterdata_dir=DEFAULT_MASTERDATA_DIR):
    """Module B6 (C2): Player profile field zero-entropy, masterdata FK domain, liveStart & readErrors audit."""
    diags = []
    unit_fields = {}        # unitId -> dict of latest non-None profile fields
    unit_faction_v70 = {}   # unitId -> factionId (only from v1.7.70+ exports)
    live_start_total = 0
    live_start_missing = 0
    read_error_actors = 0
    read_error_samples = []

    for snap in (snapshots or ()):
        ver_t = _parse_version_tuple(snap.get("version"))
        dur = float(snap.get("duration") or 0.0)
        fname = snap.get("file") or ""
        for a in (snap.get("allyActors") or []) + (snap.get("enemyActors") or []):
            if a.get("kind") != "P":
                continue
            if int(a.get("readErrors") or 0) > 0:
                read_error_actors += 1
                if fname and fname not in read_error_samples and len(read_error_samples) < 3:
                    read_error_samples.append(f"{fname}:{a.get('name')}")
            uid = a.get("unitId")
            if uid is None:
                continue
            if a.get("team") == 1 and ver_t >= (1, 7, 69) and dur > 5.0:
                live_start_total += 1
                if not a.get("hasLiveStart") and a.get("liveSource") != "liveStart":
                    live_start_missing += 1

            rec = unit_fields.setdefault(uid, {})
            for fk in ("tribeId", "attrId", "hitType", "classId"):
                v = a.get(fk)
                if v is not None and fk not in rec:
                    rec[fk] = v
            raw_pos = a.get("rawPosition") if a.get("rawPosition") is not None else a.get("position")
            if raw_pos is not None and "position" not in rec:
                rec["position"] = raw_pos
            if ver_t >= (1, 7, 70):
                unit_faction_v70[uid] = int(a.get("factionId") or 0)

    tribe_valid_ids = set()
    if masterdata_dir:
        tribe_rows = bm._core_read_master_rows(masterdata_dir, "tribe")
        for tr in tribe_rows:
            if isinstance(tr.get("id"), int):
                tribe_valid_ids.add(tr["id"])

    n_units = len(unit_fields)
    zero_entropy_errors = 0
    fk_errors = 0

    def _check_field(field_name, vals_map, valid_domain=None, deprecated=False):
        nonlocal zero_entropy_errors, fk_errors
        vals = [v for v in vals_map.values() if v is not None]
        if len(vals) < 5:
            return
        uniq = set(vals)
        if len(uniq) <= 1:
            if deprecated:
                diags.append(DiagnosticItem(
                    code="PROFILE_DEPRECATED_FIELD_ZERO_ENTROPY",
                    severity="INFO",
                    layer="B_PROFILE",
                    scope="corpus",
                    target=f"profile.{field_name}",
                    title=f"已知废弃字段 profile.{field_name} 全员恒定为 {next(iter(uniq))}",
                    evidence={"field": field_name, "distinctUnits": len(vals), "uniqueValues": sorted(uniq), "deprecated": True},
                    suspectedCause="该字段在游戏底层恒为常量（如 CharacterDataBase.Tribe 恒为 1），已标为废弃禁止用于势力判定",
                    userAction="保持使用 profile.factionId 替代，切勿在解析器中重新引用该字段",
                ))
            else:
                zero_entropy_errors += 1
                diags.append(DiagnosticItem(
                    code="PROFILE_FIELD_ZERO_ENTROPY",
                    severity="BLOCK",
                    layer="B_PROFILE",
                    scope="corpus",
                    target=f"profile.{field_name}",
                    title=f"profile.{field_name} 在 {len(vals)} 名角色上零熵恒定为 {next(iter(uniq))}",
                    evidence={"field": field_name, "distinctUnits": len(vals), "uniqueValues": sorted(uniq)},
                    suspectedCause="C# 侧 IL2CPP 字段读取疑似错读了静态枚举/常量属性或字段偏移失效",
                    userAction=f"立即核查 ActorProfileProbe.cs 对 {field_name} 的读取链与主数据值域",
                ))

        if valid_domain:
            hits = sum(1 for v in vals if v in valid_domain)
            hit_rate = hits / len(vals)
            if hit_rate < 0.95:
                bad_samples = sorted({v for v in vals if v not in valid_domain})[:5]
                if deprecated:
                    diags.append(DiagnosticItem(
                        code="PROFILE_DEPRECATED_FIELD_FK_MISS",
                        severity="INFO",
                        layer="B_PROFILE",
                        scope="corpus",
                        target=f"profile.{field_name}",
                        title=f"已知废弃字段 profile.{field_name} 与主数据外键命中率 {hit_rate*100:.1f}%",
                        evidence={"field": field_name, "distinctUnits": len(vals), "fkHitRate": round(hit_rate, 3), "invalidValues": bad_samples},
                        suspectedCause="该字段值域与 masterdata 字典完全脱节（例如 tribeId=1 不在 tribe.json 60000..60016 中）",
                        userAction="仅作历史观测留档，切勿作为外键关联使用",
                    ))
                else:
                    fk_errors += 1
                    diags.append(DiagnosticItem(
                        code="PROFILE_FK_MISMATCH",
                        severity="BLOCK",
                        layer="B_PROFILE",
                        scope="corpus",
                        target=f"profile.{field_name}",
                        title=f"profile.{field_name} 外键字典命中率仅 {hit_rate*100:.1f}% (<95%)",
                        evidence={"field": field_name, "distinctUnits": len(vals), "fkHitRate": round(hit_rate, 3), "invalidValues": bad_samples},
                        suspectedCause="导出枚举值与游戏主数据/领域枚举定义不一致，可能导致条件判断全面失效",
                        userAction=f"核查 ActorProfileProbe.cs 导出的 {field_name} 枚举映射与 masterdata 字典",
                    ))

    _check_field("tribeId", {u: r.get("tribeId") for u, r in unit_fields.items()}, valid_domain=tribe_valid_ids or None, deprecated=True)
    _check_field("attrId", {u: r.get("attrId") for u, r in unit_fields.items()}, valid_domain={1, 2, 3, 4, 5})
    _check_field("position", {u: r.get("position") for u, r in unit_fields.items()}, valid_domain={1, 2})
    _check_field("hitType", {u: r.get("hitType") for u, r in unit_fields.items()})
    _check_field("classId", {u: r.get("classId") for u, r in unit_fields.items()})
    _check_field("factionId", unit_faction_v70, valid_domain={1, 2, 3, 4, 5})

    if live_start_total >= 5 and (live_start_missing / live_start_total) > 0.05:
        miss_rate = live_start_missing / live_start_total
        diags.append(DiagnosticItem(
            code="PROFILE_LIVESTART_MISSING_RATE",
            severity="WARN",
            layer="B_PROFILE",
            scope="corpus",
            target="profile.liveStart",
            title=f"v1.7.69+ 我方角色 liveStart 缺失率 {miss_rate*100:.1f}% ({live_start_missing}/{live_start_total})",
            evidence={"missing": live_start_missing, "total": live_start_total, "missingRate": round(miss_rate, 3)},
            suspectedCause="部分对局因开场卡顿或晚进场导致未抓到开局基线快照，将回退到战终 live 面板",
            userAction="检查 ActorProfileProbe.cs 的 LiveStart 抓取时机与缓存回填逻辑",
        ))

    if read_error_actors > 0:
        diags.append(DiagnosticItem(
            code="PROFILE_READ_ERRORS",
            severity="WARN",
            layer="B_PROFILE",
            scope="corpus",
            target="profile.readErrors",
            title=f"检测到 {read_error_actors} 条角色 profile 存在 IL2CPP 读取异常",
            evidence={"errorActorCount": read_error_actors, "samples": read_error_samples},
            suspectedCause="游戏更新或对象 GC 导致部分 IL2CPP 属性反射读取抛出异常",
            userAction="查看对应战报 JSON 的 profile.readErrors 并检查插件兼容性",
        ))

    return diags, {
        "b6DistinctPlayers": n_units,
        "b6DistinctPlayersV70": len(unit_faction_v70),
        "b6ZeroEntropyErrors": zero_entropy_errors,
        "b6FkErrors": fk_errors,
        "b6LiveStartMissing": live_start_missing,
        "b6LiveStartTotal": live_start_total,
        "b6ReadErrorActors": read_error_actors,
    }


def render_audit_markdown(report, verbose=False):
    lines = [
        "# DpsMeter 跨战报模型审计报告（Layer B: B1–B6）",
        "",
        f"- **扫描战报数**：`{report['snapshotsLoaded']}` 份（模式 `{report['mode']}`，最低版本 `{report['minVersion']}`，耗时 `{report['elapsedSec']:.2f}s`）",
        f"- **B1 自然 A/B 属性配对**：检验 `{report['stats']['pairsTested']}` 组（跳过中盘加攻快照 `{report['stats']['midBuffPowerSkipped']}` 组，装备系统偏移告警 `{report['stats'].get('gearBiasFlagged', 0)}` 项）",
        f"- **B2 同装跨场漂移事件**：检出 `{report['stats']['driftEvents']}` 次",
    ]
    if report["stats"].get("l1PairsChecked") is not None:
        lines.append(f"- **B3 同对手 L1 伤害倍率配对**：检验 `{report['stats']['l1PairsChecked']}` 组")
    if report["stats"].get("b5GearTalentsScanned") is not None:
        lines.append(
            f"- **B5 Runtime 装备契约审计**：扫描 `{report['stats']['b5GearTalentsScanned']}` 条装备词条"
            f"（未支持 cond `{report['stats']['b5UnsupportedConds']}` / 未分流动态静态 tid `{report['stats']['b5UnhandledDynStatic']}` / 占位参数泄漏 `{report['stats']['b5SentinelLeaks']}`）"
        )
    if report["stats"].get("b6DistinctPlayers") is not None:
        lines.append(
            f"- **B6 Profile 零熵与外键体检**：去重 Player `{report['stats']['b6DistinctPlayers']}` 名"
            f"（v1.7.70+ `{report['stats']['b6DistinctPlayersV70']}` 名；零熵错误 `{report['stats']['b6ZeroEntropyErrors']}` / 外键错误 `{report['stats']['b6FkErrors']}`）"
        )
    lines.append("")
    lines.append(render_diagnostics_markdown(report["diagnostics"], max_display=10, verbose=verbose).rstrip())
    lines.append("")

    if report.get("coverageLeaderboard"):
        lines.append("## 语料库高频未完全建模机制 Top-10（B4）")
        lines.append("")
        lines.append("| 排名 | 目标角色 | 出现场次 | 未完全建模机制摘要 |")
        lines.append("|---:|---|---:|---|")
        for idx, r in enumerate(report["coverageLeaderboard"], 1):
            its = "；".join(r["unmodeledItems"][:3])
            lines.append(f"| {idx} | {r['target']} | {r['appearances']} | {its} |")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def run_selftest():
    with tempfile.TemporaryDirectory(prefix="dpsm_audit_st_") as td:
        md_dir = os.path.join(td, "masterdata")
        os.makedirs(md_dir)
        with open(os.path.join(md_dir, "battle_define.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"define": "Parameter_CriticalRateLimit", "value": "50"}]}, f)
        with open(os.path.join(md_dir, "over_skill.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": []}, f)
        with open(os.path.join(md_dir, "artifact.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [
                {"id": 10010, "seriesId": 1, "grade": 4, "isUnique": False, "name": "帝国騎士の手甲", "text": "会心率+20%、会心ダメージ率+10%", "talents": [{"talentId": 78, "timing": 1, "param": [[20]]}, {"talentId": 80, "timing": 1, "param": [[10]]}]},
                {"id": 10120, "seriesId": 2, "grade": 4, "isUnique": True, "name": "バルザイの偃月刀", "text": "会心率+20%、会心ダメージ率+25%", "talents": [{"talentId": 78, "timing": 1, "param": [[20]]}, {"talentId": 80, "timing": 1, "param": [[25]]}]},
                {"id": 10050, "seriesId": 19, "grade": 4, "isUnique": False, "name": "黄金の蜂蜜酒", "text": "最大耐久+20％、回復率+10%", "talents": [{"talentId": 1, "timing": 1, "param": [[20]]}, {"talentId": 89, "timing": 1, "param": [[10]]}]},
                {"id": 9901, "seriesId": 990, "grade": 3, "isUnique": True, "name": "未知光环之杯", "text": "特殊效果", "talents": []},
            ]}, f)
        with open(os.path.join(md_dir, "engraving.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"id": 6, "name": "【活力】の刻印", "abilityId": 6}]}, f)
        with open(os.path.join(md_dir, "engraving_ability.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"id": 6, "level": 5, "talents": [{"talentId": 1, "timing": 1, "param": [[30]]}]}]}, f)
        with open(os.path.join(md_dir, "engraving_mutate.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": []}, f)

        cat = bm.ModelCatalog(md_dir)
        exp_dir = os.path.join(td, "exports")
        os.makedirs(exp_dir)
        now_t = time.time()

        def _mk_battle(fname, arch_arts, arch_live_hp, arch_crit, arch_cdmg, ally_extra_art=None, foe_dmg=10000, arch_dmg=10000):
            actors = [
                {
                    "key": 1, "name": "水射手", "team": 1, "kind": "P", "summon": False, "dealt": arch_dmg * 12, "taken": 0,
                    "profile": {
                        "unitId": 101, "position": 2, "attrId": 3, "attrName": "水", "hitType": 1,
                        "base": {"life": 5775, "power": 2383, "def": 280, "mdef": 170, "critRate": 0, "critDmg": 150, "atkSpeed": 227},
                        "live": {"maxLife": arch_live_hp, "power": 12000, "def": 280, "mdef": 170, "critRate": arch_crit, "critRateNoCap": arch_crit, "critRateLimit": 50, "critDmg": arch_cdmg, "atkSpeed": 227, "healRate": 100 + (20 if 10050 in arch_arts else 0), "evasion": 0},
                        "skills": [],
                    },
                    "abilities": [
                        {"slot": 9, "slotName": "神器", "id": aid, "level": 1, "name": _art_name(cat, aid)} for aid in arch_arts
                    ] + [{"slot": 10, "slotName": "刻印", "id": 6, "level": 5, "name": "【活力】の刻印"}],
                },
                {
                    "key": 2, "name": "队友A", "team": 1, "kind": "P", "summon": False, "dealt": 0, "taken": 0,
                    "profile": {
                        "unitId": 102, "position": 2, "attrId": 2, "attrName": "火", "hitType": 2,
                        "base": {"life": 7000, "power": 2000, "def": 200, "mdef": 200, "critRate": 0, "critDmg": 150, "atkSpeed": 150},
                        "live": {"maxLife": 63000, "power": 4000, "def": 200, "mdef": 200, "critRate": 0, "critRateNoCap": 0, "critDmg": 150, "atkSpeed": 150, "healRate": 100, "evasion": 0},
                        "skills": [],
                    },
                    "abilities": ([{"slot": 9, "slotName": "神器", "id": ally_extra_art, "level": 1, "name": _art_name(cat, ally_extra_art)}] if ally_extra_art else []),
                },
                {
                    "key": 3, "name": "敌强控", "team": 2, "kind": "P", "summon": False, "dealt": 0, "taken": arch_dmg * 12,
                    "profile": {
                        "unitId": 201, "position": 1, "attrId": 5, "hitType": 1,
                        "base": {"life": 50000, "power": 5000, "def": 1000, "mdef": 500, "critRate": 0, "critDmg": 150, "atkSpeed": 100},
                        "live": {"maxLife": 900000, "power": 10000, "def": 1000, "mdef": 500, "critRate": 0, "critRateNoCap": 0, "critDmg": 150, "atkSpeed": 100, "healRate": 100, "evasion": 0},
                        "skills": [{"id": 88801, "kind": "奥义", "name": "无敌壁垒", "desc": "10秒間、味方全体が無敵状態になり、被ダメージ-50%"}],
                    },
                    "abilities": [],
                },
            ]
            events = [
                {"t": float(i), "type": "dmg", "atkKey": 1, "vicKey": 3, "amount": arch_dmg, "nominal": arch_dmg,
                 "calc": {"hitType": 1, "attackPower": 12000, "power": 12000, "defense": 1000, "effectiveDefense": 1000, "base": 11000, "dealtMult": 1.0, "takenMult": 1.0}}
                for i in range(1, 13)
            ]
            p = os.path.join(exp_dir, fname)
            with open(p, "w", encoding="utf-8") as f:
                json.dump({
                    "version": "1.7.67", "quest": 9999, "duration": 30.0,
                    "actors": actors, "events": events,
                    "skillTimeline": {"rows": [{"unit": "敌强控", "skill": "无敌壁垒", "kind": "奥义", "n": 1, "t": [15.0]}]},
                }, f)
            os.utime(p, (now_t, now_t))
            return p

        # 1) Good A/B pair (exact additive HP 96153 -> 116943) + Bad A/B pair (buggy 134614 -> BLOCK!)
        _mk_battle("battle_9999_20261208_100001.json", [10120, 10010], 96153, 40, 185, arch_dmg=15000)
        _mk_battle("battle_9999_20261208_100002.json", [10050, 10050], 134614, 0, 150, arch_dmg=15000)
        # 2) Same-loadout aura drift across 3 pairs with 未知光环之杯 (+10% HP)
        _mk_battle("battle_9999_20261208_100003.json", [10120, 10010], 105768, 40, 185, ally_extra_art=9901, arch_dmg=15000)
        _mk_battle("battle_9999_20261208_100004.json", [10120, 10010], 96153, 40, 185, ally_extra_art=None, arch_dmg=15000)
        _mk_battle("battle_9999_20261208_100005.json", [10120, 10010], 105768, 40, 185, ally_extra_art=9901, arch_dmg=15000)

        cache_f = os.path.join(td, "audit_cache.json")
        snaps1 = load_export_snapshots(exp_dir, cat, limit=20, mode="pvp", min_version="1.7.62", cache_path=cache_f)
        snaps2 = load_export_snapshots(exp_dir, cat, limit=20, mode="pvp", min_version="1.7.62", cache_path=cache_f)
        cache_ok = (len(snaps1) == 5 and len(snaps2) == 5 and os.path.isfile(cache_f))

        d_b1, ab_meta, _ = run_stat_ab_audit(snaps1, cat, stat_tol=0.02)
        b1_ok = any(d.code == "AB_STAT_FORMULA_ERROR" and d.severity == "BLOCK" for d in d_b1)

        d_b2, _ = run_team_aura_audit(snaps1, cat, aura_tol=0.015)
        b2_ok = any(d.code == "SUSPECTED_UNMODELED_TEAM_AURA" and "未知光环之杯" in d.target for d in d_b2)

        d_b3, _ = run_l1_ab_audit(ab_meta, cat, ratio_tol=0.10, min_hits=10)
        b3_ok = any(d.code == "AB_L1_DAMAGE_RATIO_ERROR" and d.severity == "WARN" for d in d_b3)

        d_b4, lb = run_corpus_coverage_audit(snaps1, cat, top_n=5)
        b4_ok = (len(lb) >= 1 and "敌强控" in lb[0]["target"] and lb[0]["appearances"] == 5)

        # 3) P1.5: Intra-bucket atkSpeed volatility (300 vs 360 in identical loadout) downgrades atkSpeed mismatch to INFO while maxLife stays BLOCK
        p_vol1 = _mk_battle("battle_9999_20261208_100006.json", [10050, 10050], 134614, 0, 150, arch_dmg=15000)
        p_vol2 = _mk_battle("battle_9999_20261208_100007.json", [10050, 10050], 134614, 0, 150, arch_dmg=15000)
        for p_v, spd_v in ((p_vol1, 300), (p_vol2, 360)):
            with open(p_v, "r", encoding="utf-8") as f:
                dv = json.load(f)
            dv["actors"][0]["profile"]["live"]["atkSpeed"] = spd_v
            with open(p_v, "w", encoding="utf-8") as f:
                json.dump(dv, f)
        # Also remove the earlier non-volatile 100002 so the [10050, 10050] bucket has p25=300 (diverging from 227) & spread 300..360
        os.remove(os.path.join(exp_dir, "battle_9999_20261208_100002.json"))
        snaps_v = load_export_snapshots(exp_dir, cat, limit=20, mode="pvp", min_version="1.7.62", cache_path="")
        d_b1_v, _, st_b1_v = run_stat_ab_audit(snaps_v, cat, stat_tol=0.02)
        b1_vol_ok = (
            any(d.code == "AB_STAT_VOLATILE_SNAPSHOT" and d.severity == "INFO" and "atkSpeed" in d.target for d in d_b1_v)
            and not any(d.code == "AB_STAT_FORMULA_ERROR" and d.severity == "BLOCK" and "atkSpeed" in d.target for d in d_b1_v)
            and any(d.code == "AB_STAT_FORMULA_ERROR" and d.severity == "BLOCK" for d in d_b1_v)
        )

        # 4) P2-1: PvP ISO-week Arena bucket isolation prevents cross-week rule shifts from false-blocking
        p_wk1 = _mk_battle("battle_9999_20261206_100001.json", [10120, 10010], 96153, 40, 185, arch_dmg=15000)
        p_wk2 = _mk_battle("battle_9999_20261207_100002.json", [10050, 10050], 116943, 0, 150, arch_dmg=15000)
        for p_w, dt_s, spd_w in ((p_wk1, "2026-12-06T10:00:01+08:00", 227), (p_wk2, "2026-12-07T10:00:02+08:00", 454)):
            with open(p_w, "r", encoding="utf-8") as f:
                dw = json.load(f)
            dw["started"] = dt_s
            dw["actors"][0]["profile"]["live"]["atkSpeed"] = spd_w
            with open(p_w, "w", encoding="utf-8") as f:
                json.dump(dw, f)
        snaps_wk = [
            _snapshot_from_battle_dict(p_wk1, json.load(open(p_wk1, encoding="utf-8")), cat, mtime_sec=now_t - 86400),
            _snapshot_from_battle_dict(p_wk2, json.load(open(p_wk2, encoding="utf-8")), cat, mtime_sec=now_t),
        ]
        d_wk, _, st_wk = run_stat_ab_audit(snaps_wk, cat, stat_tol=0.02)
        b1_week_ok = (st_wk["pairsTested"] == 0 and len(d_wk) == 0)

        # 5) P2-4: profile.liveStart cleanly overrides polluted battle-end profile.live
        p_ls1 = _mk_battle("battle_9999_20261208_110001.json", [10120, 10010], 96153, 40, 185, arch_dmg=15000)
        p_ls2 = _mk_battle("battle_9999_20261208_110002.json", [10050, 10050], 116943, 0, 150, arch_dmg=15000)
        for p_l, clean_hp, clean_cr, clean_cd, clean_hr in ((p_ls1, 96153, 40, 185, 100), (p_ls2, 116943, 0, 150, 80)):
            with open(p_l, "r", encoding="utf-8") as f:
                dl = json.load(f)
            dl["version"] = "1.7.68"
            dl["started"] = "2026-12-08T11:00:01+08:00"
            dl["actors"][0]["profile"]["liveStart"] = {
                "t": 0.55, "maxLife": clean_hp, "power": 12000, "def": 280, "mdef": 170,
                "critRate": clean_cr, "critRateNoCap": clean_cr, "critDmg": clean_cd,
                "atkSpeed": 227, "healRate": clean_hr, "evasion": 0,
            }
            # Pollute battle-end profile.live heavily; liveStart must win
            dl["actors"][0]["profile"]["live"]["power"] = 999999
            dl["actors"][0]["profile"]["live"]["atkSpeed"] = 499
            with open(p_l, "w", encoding="utf-8") as f:
                json.dump(dl, f)
        snaps_ls = [
            _snapshot_from_battle_dict(p_ls1, json.load(open(p_ls1, encoding="utf-8")), cat, mtime_sec=now_t - 60),
            _snapshot_from_battle_dict(p_ls2, json.load(open(p_ls2, encoding="utf-8")), cat, mtime_sec=now_t),
        ]
        d_ls, _, st_ls = run_stat_ab_audit(snaps_ls, cat, stat_tol=0.02)
        b1_livestart_ok = (
            all(s["allyActors"][0].get("liveSource") == "liveStart" for s in snaps_ls)
            and st_ls["pairsTested"] == 1
            and st_ls["liveStartPairs"] == 1
            and len(d_ls) == 0
        )

        # 6) P3-0: Minor-4 JST Monday 05:00 reset boundary & Minor-5 mixed liveStart + legacy live bucket purity
        bkt_sun_late_utc = _arena_week_bucket({"mode": "pvp", "started": "2026-12-06T18:30:00Z"})         # Mon 03:30 JST -> W49
        bkt_mon_early_jst = _arena_week_bucket({"mode": "pvp", "started": "2026-12-07T04:55:00+09:00"})   # Mon 04:55 JST -> W49
        bkt_mon_after_jst = _arena_week_bucket({"mode": "pvp", "started": "2026-12-07T05:05:00+09:00"})   # Mon 05:05 JST -> W50
        p_leg = _mk_battle("battle_9999_20261208_105900.json", [10050, 10050], 116943, 0, 150, arch_dmg=15000)
        with open(p_leg, "r", encoding="utf-8") as f:
            dlg = json.load(f)
        dlg["version"] = "1.7.67"
        dlg["started"] = "2026-12-08T10:59:00+08:00"
        dlg["actors"][0]["profile"]["live"]["power"] = 999999
        dlg["actors"][0]["profile"]["live"]["atkSpeed"] = 499
        with open(p_leg, "w", encoding="utf-8") as f:
            json.dump(dlg, f)
        snap_leg = _snapshot_from_battle_dict(p_leg, json.load(open(p_leg, encoding="utf-8")), cat, mtime_sec=now_t - 120)
        d_mix, _, st_mix = run_stat_ab_audit([snap_leg, snaps_ls[0], snaps_ls[1]], cat, stat_tol=0.02)
        b1_p3_0_ok = (
            bkt_sun_late_utc == (2026, 49)
            and bkt_mon_early_jst == (2026, 49)
            and bkt_mon_after_jst == (2026, 50)
            and st_mix["pairsTested"] == 1
            and st_mix["liveStartPairs"] == 1
            and len(d_mix) == 0
        )

        # 7) B5 (C1.2): Detect unsupported gear cond predicate while clean supported conds & sentinel p=[99999] pass
        b5_clean_snaps = [{
            "file": "b5_clean.json", "version": "1.7.70", "duration": 30.0,
            "allyActors": [{
                "name": "测试者", "team": 1, "kind": "P", "unitId": 1,
                "abilities": [
                    {"slot": 9, "slotName": "神器", "id": 10120, "name": "バルザイの偃月刀",
                     "talents": [{"type": 80, "timing": "Passive", "cond": "GiveTalent(1)", "p": [5, 0, 0]}]},
                    {"slot": 10, "slotName": "刻印", "id": 99, "name": "オーバースキル発動時から3秒間、会心率+50%",
                     "talents": [{"type": 78, "timing": "Passive", "cond": "GiveTalent(1)", "p": [99999, 0, 0]}]},
                ],
            }],
            "enemyActors": [],
        }]
        b5_dirty_snaps = [{
            "file": "b5_dirty.json", "version": "1.7.70", "duration": 30.0,
            "allyActors": [{
                "name": "测试者", "team": 1, "kind": "P", "unitId": 1,
                "abilities": [
                    {"slot": 9, "slotName": "神器", "id": 88888, "name": "未来新神器",
                     "talents": [{"type": 1005, "timing": "Attack", "cond": "WeatherRain(1)", "p": [30, 0, 0]}]},
                ],
            }],
            "enemyActors": [],
        }]
        d_b5_clean, st_b5_clean = run_gear_contract_audit(b5_clean_snaps, cat)
        d_b5_dirty, st_b5_dirty = run_gear_contract_audit(b5_dirty_snaps, cat)
        b5_ok = (
            len(d_b5_clean) == 0
            and st_b5_clean["b5SentinelChecked"] == 1
            and st_b5_clean["b5SentinelLeaks"] == 0
            and any(d.code == "UNSUPPORTED_GEAR_COND" and d.severity == "BLOCK" and "WeatherRain" in d.target for d in d_b5_dirty)
        )

        # 8) B6 (C2): Zero-entropy & FK domain audit flags deprecated tribeId as INFO, broken factionId as BLOCK, healthy v1.7.70 as clean
        with open(os.path.join(md_dir, "tribe.json"), "w", encoding="utf-8") as f:
            json.dump({"rows": [{"id": 60000, "name": "神"}, {"id": 60001, "name": "人"}]}, f)
        b6_healthy_snaps = [{
            "file": "b6_ok.json", "version": "1.7.70", "duration": 30.0,
            "allyActors": [
                {"name": f"U{i}", "team": 1, "kind": "P", "unitId": 100 + i, "position": 1 if i < 2 else 2, "rawPosition": 1 if i < 2 else 2,
                 "attrId": (i % 5) + 1, "tribeId": 1, "factionId": (i % 4) + 1, "hitType": (i % 2) + 1, "classId": 1000 + i,
                 "readErrors": 0, "hasLiveStart": True, "liveSource": "liveStart"}
                for i in range(6)
            ],
            "enemyActors": [],
        }]
        b6_bad_faction_snaps = [{
            "file": "b6_bad.json", "version": "1.7.70", "duration": 30.0,
            "allyActors": [
                {"name": f"U{i}", "team": 1, "kind": "P", "unitId": 200 + i, "position": 1 if i < 2 else 2, "rawPosition": 1 if i < 2 else 2,
                 "attrId": (i % 5) + 1, "tribeId": 1, "factionId": 99, "hitType": (i % 2) + 1, "classId": 1000 + i,
                 "readErrors": 0, "hasLiveStart": True, "liveSource": "liveStart"}
                for i in range(6)
            ],
            "enemyActors": [],
        }]
        d_b6_ok, st_b6_ok = run_profile_integrity_audit(b6_healthy_snaps, masterdata_dir=md_dir)
        d_b6_bad, st_b6_bad = run_profile_integrity_audit(b6_bad_faction_snaps, masterdata_dir=md_dir)
        b6_ok = (
            st_b6_ok["b6ZeroEntropyErrors"] == 0
            and st_b6_ok["b6FkErrors"] == 0
            and not any(d.severity == "BLOCK" for d in d_b6_ok)
            and any(d.code == "PROFILE_DEPRECATED_FIELD_ZERO_ENTROPY" and d.severity == "INFO" for d in d_b6_ok)
            and any(d.code == "PROFILE_DEPRECATED_FIELD_FK_MISS" and d.severity == "INFO" for d in d_b6_ok)
            and any(d.code == "PROFILE_FIELD_ZERO_ENTROPY" and d.severity == "BLOCK" and "factionId" in d.target for d in d_b6_bad)
            and any(d.code == "PROFILE_FK_MISMATCH" and d.severity == "BLOCK" and "factionId" in d.target for d in d_b6_bad)
        )

        checks = [
            ("B-Cache: lightweight snapshot cache roundtrip", cache_ok),
            ("B1: natural A/B rebuild_stats catches >2% HP scaling mismatch as BLOCK", b1_ok),
            ("B1-P1.5: intra-bucket volatile atkSpeed downgraded to INFO while stable maxLife stays BLOCK", b1_vol_ok),
            ("B1-P2: PvP ISO-week Arena bucket isolation prevents cross-week false BLOCK", b1_week_ok),
            ("B1-P2: profile.liveStart overrides polluted battle-end live snapshot cleanly", b1_livestart_ok),
            ("B1-P3-0: JST Monday 05:00 reset bucket & mixed liveStart/legacy bucket purity", b1_p3_0_ok),
            ("B2: same-loadout cross-battle drift discovers unmodeled teammate aura artifact", b2_ok),
            ("B3: same-opponent L1 counterfactual damage ratio mismatch flagged as WARN", b3_ok),
            ("B4: corpus coverage leaderboard ranks frequent unmodeled high-impact kits", b4_ok),
            ("B5 (C1.2): runtime gear cond coverage catches unsupported predicate & passes sentinel p=99999", b5_ok),
            ("B6 (C2): profile zero-entropy & FK audit marks tribeId INFO and blocks broken factionId", b6_ok),
        ]
        failed = [n for n, ok in checks if not ok]
        for n, ok in checks:
            print(f"  [{'PASS' if ok else 'FAIL'}] {n}")
        print(f"model_audit selftest: {len(checks) - len(failed)}/{len(checks)} PASS")
        return 0 if not failed else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="DpsMeter cross-battle model auditor (Layer B: B1/B2/B3/B4).")
    ap.add_argument("--exports-dir", default=DEFAULT_EXPORTS_DIR, help="Directory containing battle_*.json exports.")
    ap.add_argument("--masterdata-dir", default=DEFAULT_MASTERDATA_DIR, help="Masterdata directory.")
    ap.add_argument("--limit", type=int, default=200, help="Maximum recent exports to audit.")
    ap.add_argument("--mode", default="pvp", choices=["pvp", "pve", "all"], help="Battle mode filter.")
    ap.add_argument("--min-version", default="1.7.62", help="Minimum export schema version.")
    ap.add_argument("--stat-tol", type=float, default=0.02, help="Relative error threshold for B1 stat audit (default 0.02 = 2%).")
    ap.add_argument("--aura-tol", type=float, default=0.015, help="Relative drift threshold for B2 aura audit (default 0.015 = 1.5%).")
    ap.add_argument("--l1-tol", type=float, default=0.10, help="Relative error threshold for B3 L1 damage ratio audit (default 0.10 = 10%).")
    ap.add_argument("--check-l1", action="store_true", help="Enable B3 same-opponent L1 counterfactual damage ratio audit.")
    ap.add_argument("--check-corpus-coverage", action="store_true", help="Enable B4 corpus unmodeled-kit leaderboard.")
    ap.add_argument("--cache", default=DEFAULT_CACHE_PATH, help="Snapshot cache JSON path (pass '' to disable).")
    ap.add_argument("--out-json", default="", help="Optional output JSON report path.")
    ap.add_argument("--out-md", default="", help="Optional output Markdown report path.")
    ap.add_argument("--verbose-diag", action="store_true", help="Show INFO-level diagnostic entries in Markdown.")
    ap.add_argument("--selftest", action="store_true", help="Run offline synthetic self-test.")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

    t0 = time.time()
    catalog = bm.ModelCatalog(args.masterdata_dir)
    snapshots = load_export_snapshots(
        args.exports_dir, catalog,
        limit=args.limit, mode=args.mode, min_version=args.min_version,
        cache_path=args.cache,
    )

    all_diags = []
    d_b1, ab_meta, st_b1 = run_stat_ab_audit(snapshots, catalog, stat_tol=args.stat_tol)
    all_diags.extend(d_b1)
    d_b2, st_b2 = run_team_aura_audit(snapshots, catalog, aura_tol=args.aura_tol)
    all_diags.extend(d_b2)
    d_b5, st_b5 = run_gear_contract_audit(snapshots, catalog)
    all_diags.extend(d_b5)
    d_b6, st_b6 = run_profile_integrity_audit(snapshots, masterdata_dir=args.masterdata_dir)
    all_diags.extend(d_b6)

    st_b3 = {}
    if args.check_l1:
        d_b3, st_b3 = run_l1_ab_audit(ab_meta, catalog, ratio_tol=args.l1_tol)
        all_diags.extend(d_b3)

    cov_lb = []
    if args.check_corpus_coverage:
        d_b4, cov_lb = run_corpus_coverage_audit(snapshots, catalog, top_n=10)
        all_diags.extend(d_b4)

    diag_summary = summarize_diagnostics(all_diags)
    elapsed = time.time() - t0
    report = {
        "schemaVersion": "1.1",
        "exportsDir": os.path.abspath(args.exports_dir),
        "mode": args.mode,
        "minVersion": args.min_version,
        "snapshotsLoaded": len(snapshots),
        "elapsedSec": round(elapsed, 2),
        "stats": {**st_b1, **st_b2, **st_b3, **st_b5, **st_b6},
        "diagnostics": diag_summary,
        "coverageLeaderboard": cov_lb,
    }
    md_text = render_audit_markdown(report, verbose=args.verbose_diag)

    if args.out_json:
        parent = os.path.dirname(os.path.abspath(args.out_json))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.out_json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    if args.out_md:
        parent = os.path.dirname(os.path.abspath(args.out_md))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.out_md, "w", encoding="utf-8") as f:
            f.write(md_text)

    dc = diag_summary["counts"]
    print(
        f"AUDIT OK: snaps={len(snapshots)} abPairs={st_b1['pairsTested']} driftEvents={st_b2['driftEvents']} "
        f"status={diag_summary['overallStatus']}({dc['BLOCK']}B/{dc['WARN']}W/{dc['INFO']}I) elapsed={elapsed:.2f}s"
    )
    if args.out_md:
        print(f"  md   : {os.path.abspath(args.out_md)}")
    if args.out_json:
        print(f"  json : {os.path.abspath(args.out_json)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
