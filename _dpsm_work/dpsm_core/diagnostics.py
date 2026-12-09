# -*- coding: utf-8 -*-
"""Unified diagnostic schema, deduplication, Markdown rendering, and confidence gating."""

from dataclasses import dataclass, field, asdict
from typing import Any

SEVERITY_ORDER = {"BLOCK": 3, "WARN": 2, "INFO": 1}

CONFIDENCE_BADGE = {
    "HIGH": "",
    "MEDIUM": " `[中置信]`",
    "CONFIRM_REQUIRED": " `[待确认]`",
    "BLOCKED": " `[已拦截/待核查]`",
}


@dataclass
class DiagnosticItem:
    code: str                 # e.g. "L2_CARRY_RESIDUAL_BLOCK", "UNMODELED_HIGH_IMPACT_KIT"
    severity: str             # "BLOCK" | "WARN" | "INFO"
    layer: str                # "A_BASE_LIVE" | "A_COVERAGE" | "A_CALC" | "A_L2_CAL" | "A_TACTICAL" | "B_STAT_AB" | "B_AURA" | "B_L1_AB" | "B_COVERAGE"
    scope: str                # "battle" | "unit" | "recommendation" | "corpus"
    target: str               # e.g. "ク＝ルヴィ (enemy)", "ネフェスティス / 時の砂時計"
    title: str                # concise Chinese summary (<= 40 chars)
    evidence: dict[str, Any]  # structured evidence
    suspectedCause: str       # suspected root cause
    userAction: str           # concrete confirmation or follow-up action
    affectedUnits: list[str] = field(default_factory=list)


def _to_item_dict(it: Any) -> dict[str, Any]:
    if isinstance(it, DiagnosticItem):
        return asdict(it)
    if isinstance(it, dict):
        return dict(it)
    raise TypeError(f"Unsupported diagnostic item type: {type(it)!r}")


def summarize_diagnostics(items: list[Any]) -> dict[str, Any]:
    """Deduplicate by (code, target), keep highest severity, sort, and compute overallStatus."""
    dedup: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in (items or []):
        d = _to_item_dict(raw)
        sev = str(d.get("severity") or "INFO").upper()
        if sev not in SEVERITY_ORDER:
            sev = "INFO"
        d["severity"] = sev
        key = (str(d.get("code") or ""), str(d.get("target") or ""))
        prev = dedup.get(key)
        if prev is None or SEVERITY_ORDER[sev] > SEVERITY_ORDER[prev["severity"]]:
            dedup[key] = d
        elif SEVERITY_ORDER[sev] == SEVERITY_ORDER[prev["severity"]]:
            # Merge affectedUnits without losing detail
            merged_units = list(dict.fromkeys((prev.get("affectedUnits") or []) + (d.get("affectedUnits") or [])))
            prev["affectedUnits"] = merged_units

    sorted_items = sorted(
        dedup.values(),
        key=lambda x: (-SEVERITY_ORDER.get(x["severity"], 0), str(x.get("layer") or ""), str(x.get("code") or ""), str(x.get("target") or "")),
    )
    counts = {"BLOCK": 0, "WARN": 0, "INFO": 0}
    for it in sorted_items:
        counts[it["severity"]] = counts.get(it["severity"], 0) + 1

    if counts["BLOCK"] > 0:
        overall = "UNTRUSTED"
    elif counts["WARN"] > 0:
        overall = "CONFIRM_NEEDED"
    else:
        overall = "TRUSTED"

    return {
        "overallStatus": overall,
        "counts": counts,
        "items": sorted_items,
    }


def _fmt_evidence_brief(ev: dict[str, Any]) -> str:
    if not isinstance(ev, dict) or not ev:
        return ""
    parts = []
    for k, v in ev.items():
        if v is None or v == "" or v == []:
            continue
        if isinstance(v, float):
            parts.append(f"{k}={v:.2f}")
        elif isinstance(v, list):
            preview = ", ".join(str(x) for x in v[:4])
            if len(v) > 4:
                preview += f" (+{len(v) - 4})"
            parts.append(f"{k}=[{preview}]")
        else:
            parts.append(f"{k}={v}")
        if len(parts) >= 6:
            break
    return "；".join(parts)


def render_diagnostics_markdown(
    diag_summary: dict[str, Any],
    max_display: int = 5,
    verbose: bool = False,
    heading: str = "## 疑似错估项 / 待确认项",
) -> str:
    """Render concise Markdown diagnostics: 1-line PASS when clean, compact cards when issues exist."""
    if not isinstance(diag_summary, dict):
        return ""
    counts = diag_summary.get("counts") or {"BLOCK": 0, "WARN": 0, "INFO": 0}
    n_block = int(counts.get("BLOCK", 0))
    n_warn = int(counts.get("WARN", 0))
    n_info = int(counts.get("INFO", 0))
    overall = str(diag_summary.get("overallStatus") or "TRUSTED")
    items = diag_summary.get("items") or []

    if n_block == 0 and n_warn == 0 and not verbose:
        info_note = f" / {n_info} INFO（加 `--verbose-diag` 查看）" if n_info > 0 else ""
        return f"> **模型自检**: `PASS` (0 BLOCK / 0 WARN{info_note})\n"

    visible = [it for it in items if verbose or it.get("severity") in ("BLOCK", "WARN")]
    if not visible:
        return "> **模型自检**: `PASS` (0 BLOCK / 0 WARN)\n"

    status_badge = {
        "UNTRUSTED": "`UNTRUSTED`（存在拦截级错估风险，以下推荐已降级/取消 Top-1 自动标示）",
        "CONFIRM_NEEDED": "`CONFIRM_NEEDED`（存在待确认风险项，采纳推荐前请核对）",
        "TRUSTED": "`PASS`",
    }.get(overall, f"`{overall}`")

    lines = [
        heading,
        "",
        f"> **模型自检状态**: {status_badge} — **{n_block} BLOCK** / **{n_warn} WARN** / {n_info} INFO",
        "",
    ]
    shown = visible[:max(1, int(max_display))]
    for it in shown:
        sev = it.get("severity", "INFO")
        code = it.get("code", "")
        target = it.get("target", "")
        title = it.get("title", "")
        ev_s = _fmt_evidence_brief(it.get("evidence") or {})
        cause = it.get("suspectedCause", "")
        act = it.get("userAction", "")
        lines.append(f"- **`[{sev}]` `{code}`** | **{target}** — {title}")
        if ev_s:
            lines.append(f"  - 证据：`{ev_s}`")
        if cause:
            lines.append(f"  - 疑似根因：{cause}")
        if act:
            lines.append(f"  - 待确认动作：{act}")
    hidden = len(visible) - len(shown)
    if hidden > 0:
        lines.append(f"- *...其余 {hidden} 条见 JSON `diagnostics.items`（或加 `--verbose-diag` 查看全量）*")
    lines.append("")
    return "\n".join(lines)


def gate_recommendations(
    opt_results: list[dict[str, Any]],
    diag_summary: dict[str, Any],
    cand_diag_map: dict[tuple[str, int], list[DiagnosticItem]] | None = None,
) -> None:
    """Attach confidence, diagnosticCodes, and confirmationPrompt to each optimization candidate in-place."""
    if not opt_results:
        return
    overall = str((diag_summary or {}).get("overallStatus") or "TRUSTED")
    all_items = (diag_summary or {}).get("items") or []
    cand_diag_map = cand_diag_map or {}

    blocked_units: set[str] = set()
    warned_units: set[str] = set()
    battle_block_codes: list[str] = []
    battle_warn_codes: list[str] = []
    unit_block_codes: dict[str, list[str]] = {}
    unit_warn_codes: dict[str, list[str]] = {}

    for it in all_items:
        sev = it.get("severity")
        code = str(it.get("code") or "")
        scope = str(it.get("scope") or "")
        if scope == "recommendation":
            # Per-candidate warnings bind strictly via cand_diag_map, never leaking to sibling candidates
            continue
        aff = list(it.get("affectedUnits") or [])
        if sev == "BLOCK":
            if scope == "battle":
                battle_block_codes.append(code)
            for u in aff:
                blocked_units.add(u)
                unit_block_codes.setdefault(u, []).append(code)
        elif sev == "WARN":
            if scope == "battle":
                battle_warn_codes.append(code)
            for u in aff:
                warned_units.add(u)
                unit_warn_codes.setdefault(u, []).append(code)

    for opt in opt_results:
        uname = str(opt.get("unit") or "")
        for idx, cand in enumerate(opt.get("topCandidates") or []):
            rec_diags = [_to_item_dict(d) for d in (cand_diag_map.get((uname, idx)) or [])]
            rec_codes = [str(d.get("code") or "") for d in rec_diags]
            has_tactical_or_aura = any(
                c in ("TACTICAL_TIMING_RISK", "TEAM_AURA_REMOVAL_RISK", "EVASION_SHIELD_CC_RISK") for c in rec_codes
            )
            has_l2 = ("l2WinRate" in cand)
            codes: list[str] = []
            prompts: list[str] = []

            if uname in blocked_units or bool(battle_block_codes):
                conf = "BLOCKED"
                codes.extend(unit_block_codes.get(uname, []))
                codes.extend(battle_block_codes)
                codes.extend(rec_codes)
                prompts.append("当前模型回测/机制覆盖存在拦截级错估风险，建议先核查顶部告警项再决定是否换装")
            elif has_tactical_or_aura or uname in warned_units or (overall == "UNTRUSTED" and has_l2):
                conf = "CONFIRM_REQUIRED"
                codes.extend(rec_codes)
                codes.extend(unit_warn_codes.get(uname, []))
                if overall == "UNTRUSTED" and has_l2 and not battle_block_codes and uname not in blocked_units:
                    codes.append("L2_UNCALIBRATED")
                    prompts.append("L2 胜率受其他主力回测失真影响，请以 L1 指标为准")
                for d in rec_diags:
                    ua = str(d.get("userAction") or "")
                    if ua:
                        prompts.append(ua)
                if not prompts and uname in warned_units:
                    prompts.append(f"{uname} 存在残差/机制告警，换装前请结合实机表现复核")
            elif bool(battle_warn_codes):
                conf = "MEDIUM"
                codes.extend(battle_warn_codes[:2])
                codes.extend(rec_codes)
            else:
                conf = "HIGH"
                codes.extend(rec_codes)

            cand["confidence"] = conf
            cand["diagnosticCodes"] = list(dict.fromkeys(c for c in codes if c))
            cand["confirmationPrompt"] = "；".join(dict.fromkeys(prompts)) if prompts else None
