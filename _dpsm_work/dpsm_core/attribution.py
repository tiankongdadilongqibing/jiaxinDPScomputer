# -*- coding: utf-8 -*-
"""Shared battle attribution helpers: exact 1-to-1 net heal-reversal pairing & formatting."""

import collections

from .fmt import fmt_num


def compute_heal_reversal_net(events, actors):
    """Pair each heal-reversal dmg event 1-to-1 with its same-frame landed heal (<= 0.15s).

    Strictly subtracts forced/in-reversal landed heals from gross reversal damage so
    reversal casters (e.g. ネフェスティス) are evaluated on true net HP drop rather than
    inflated gross reversal totals (which include the +100% forced enemy heal they created).
    """
    actor_team_by_key = {
        a.get("key"): (1 if a.get("team") == 1 else 2)
        for a in (actors or [])
        if a.get("key") is not None
    }
    actor_name_by_key = {
        a.get("key"): (a.get("name") or f"#{a.get('key')}")
        for a in (actors or [])
        if a.get("key") is not None
    }

    heals_by_vic = collections.defaultdict(list)
    for ev in (events or []):
        if ev.get("type") == "heal":
            heals_by_vic[ev.get("vicKey")].append([
                float(ev.get("t") or 0.0),
                float(ev.get("amount") or 0.0),
                float(ev.get("nominal") or ev.get("amount") or 0.0),
                ev.get("atkKey"),
                False,
            ])

    rev_times = []
    rev_times_by_team = {1: [], 2: []}
    rev_ratios = []
    rev_net_by_team = {
        tm: {
            "hits": 0,
            "grossRevDmg": 0.0,
            "inRevHealLanded": 0.0,
            "netHpDrop": 0.0,
            "selfOrForcedHealLanded": 0.0,
            "selfOrForcedNetDrop": 0.0,
            "healerHealLanded": 0.0,
            "healerNetDrop": 0.0,
            "byVictim": {},
        }
        for tm in (1, 2)
    }

    for ev in (events or []):
        if ev.get("type") == "dmg" and (ev.get("friendly") or "回复反噬" in str(ev.get("comp2") or "")):
            t_ev = float(ev.get("t") or 0.0)
            rev_times.append(t_ev)
            vk = ev.get("vicKey")
            vt = ev.get("vicTeam")
            if vt not in (1, 2):
                vt = actor_team_by_key.get(vk, 1)
            if vt not in (1, 2):
                vt = 1
            rev_times_by_team[vt].append(t_ev)
            rev_landed = float(ev.get("amount") or 0.0)
            rev_nom = float(ev.get("nominal") or rev_landed or 0.0)

            cand_heals = [h for h in heals_by_vic.get(vk, []) if (not h[4]) and abs(h[0] - t_ev) <= 0.15]
            best_h = None
            if cand_heals:
                best_h = min(
                    cand_heals,
                    key=lambda h: (
                        abs(h[0] - t_ev),
                        abs((rev_nom / h[2]) - 1.2) if (h[2] > 0.0 and rev_nom > 0.0) else 99.0,
                    ),
                )
                best_h[4] = True
                if best_h[2] > 0.0 and rev_nom > 0.0 and 0.5 <= (rev_nom / best_h[2]) <= 2.5:
                    rev_ratios.append(round(rev_nom / best_h[2], 2))

            h_landed = best_h[1] if best_h is not None else 0.0
            h_atk = best_h[3] if best_h is not None else None
            net_drop = rev_landed - h_landed
            rn = rev_net_by_team[vt]
            rn["hits"] += 1
            rn["grossRevDmg"] += rev_landed
            rn["inRevHealLanded"] += h_landed
            rn["netHpDrop"] += net_drop
            if best_h is not None:
                h_atk_tm = actor_team_by_key.get(h_atk)
                if h_atk == vk or h_atk_tm != vt:
                    rn["selfOrForcedHealLanded"] += h_landed
                    rn["selfOrForcedNetDrop"] += net_drop
                else:
                    rn["healerHealLanded"] += h_landed
                    rn["healerNetDrop"] += net_drop

            vnm = ev.get("victim") or actor_name_by_key.get(vk, f"#{vk}")
            vb = rn["byVictim"].setdefault(
                vnm, {"hits": 0, "grossRevDmg": 0.0, "inRevHealLanded": 0.0, "netHpDrop": 0.0}
            )
            vb["hits"] += 1
            vb["grossRevDmg"] += rev_landed
            vb["inRevHealLanded"] += h_landed
            vb["netHpDrop"] += net_drop

    for tm in (1, 2):
        rn = rev_net_by_team[tm]
        for fk in (
            "grossRevDmg",
            "inRevHealLanded",
            "netHpDrop",
            "selfOrForcedHealLanded",
            "selfOrForcedNetDrop",
            "healerHealLanded",
            "healerNetDrop",
        ):
            rn[fk] = round(rn[fk], 1)
        for vb in rn["byVictim"].values():
            for fk in ("grossRevDmg", "inRevHealLanded", "netHpDrop"):
                vb[fk] = round(vb[fk], 1)

    rev_casters_by_team = {1: [], 2: []}
    for a in (actors or []):
        tm = a.get("team")
        if tm not in (1, 2):
            continue
        has_1094 = any(
            t.get("type") == 1094
            for ab in (a.get("abilities") or [])
            for t in (ab.get("talents") or [])
        )
        nm = a.get("name") or ""
        if (has_1094 or "ネフェスティス" in nm) and nm and nm not in rev_casters_by_team[tm]:
            rev_casters_by_team[tm].append(nm)

    return {
        "revTimes": rev_times,
        "revTimesByTeam": rev_times_by_team,
        "revRatios": rev_ratios,
        "netByTeam": rev_net_by_team,
        "castersByTeam": rev_casters_by_team,
    }


def format_reversal_net_summary(rev_net_map, rev_casters=None):
    """Render concise Markdown summary string for net heal-reversal damage contribution."""
    if not rev_net_map:
        return ""
    rev_casters = rev_casters or {}
    parts = []
    for vt, caster_tm, lbl in ((2, 1, "我方→敌方"), (1, 2, "敌方→我方")):
        rn = rev_net_map.get(vt) or rev_net_map.get(str(vt))
        if not rn or rn.get("hits", 0) <= 0:
            continue
        c_names = "/".join(rev_casters.get(caster_tm) or rev_casters.get(str(caster_tm)) or [])
        c_tag = f"[{c_names}]" if c_names else ""
        parts.append(
            f"{lbl}{c_tag}真实净掉血 **{fmt_num(rn['netHpDrop'])}**"
            f"（表面反噬 {fmt_num(rn['grossRevDmg'])} − 窗内实奶 {fmt_num(rn['inRevHealLanded'])}"
            f"［强奶/自回 {fmt_num(rn['selfOrForcedHealLanded'])} + 奶位 {fmt_num(rn['healerHealLanded'])}］"
            f"，另禁疗抵消奶位 {fmt_num(rn['healerHealLanded'])}）"
        )
    return "；".join(parts)
