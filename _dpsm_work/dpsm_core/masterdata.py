# -*- coding: utf-8 -*-
"""Shared read-only masterdata table helpers (stdlib-only)."""

import json
import os


def read_master_rows(master_dir, name, loaded_list=None):
    if not master_dir:
        return []
    path = os.path.join(master_dir, name + ".json")
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            obj = json.load(f)
        rows = obj.get("rows") if isinstance(obj, dict) else None
        if isinstance(rows, list):
            if loaded_list is not None:
                loaded_list.append(name)
            return rows
    except Exception:
        pass
    return []


def is_auto_over_skill(over_skills, over_skills_by_name, skill_id=None, skill_name="", desc=""):
    row = over_skills.get(skill_id) if isinstance(skill_id, int) else None
    if row is None and skill_name:
        row = over_skills_by_name.get(str(skill_name).strip())
    if row is not None:
        return bool(row.get("autoActivate"))
    return "自動で発動" in str(desc or "")


def is_main_engraving_ab(engravings, ab):
    if not isinstance(ab, dict):
        return False
    name = (ab.get("name") or "").strip()
    ab_id = ab.get("id")
    if name.endswith("の刻印"):
        return True
    if isinstance(ab_id, int) and ab_id in engravings:
        eng_nm = (engravings[ab_id].get("name") or "").strip()
        if not name or name == eng_nm:
            return True
    return False
