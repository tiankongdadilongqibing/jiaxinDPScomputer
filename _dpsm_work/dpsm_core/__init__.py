# -*- coding: utf-8 -*-
"""Shared stdlib-only core helpers for DpsMeter offline tools (battle_digest, battle_model, etc.)."""

from .fmt import fmt_num, fmt_pct, fmt_signed, wilson_ci95
from .masterdata import is_auto_over_skill, is_main_engraving_ab, read_master_rows
from .attribution import compute_heal_reversal_net, format_reversal_net_summary
from .diagnostics import (
    SEVERITY_ORDER,
    CONFIDENCE_BADGE,
    DiagnosticItem,
    summarize_diagnostics,
    render_diagnostics_markdown,
    gate_recommendations,
)

__all__ = [
    "fmt_num",
    "fmt_pct",
    "fmt_signed",
    "wilson_ci95",
    "read_master_rows",
    "is_auto_over_skill",
    "is_main_engraving_ab",
    "compute_heal_reversal_net",
    "format_reversal_net_summary",
    "SEVERITY_ORDER",
    "CONFIDENCE_BADGE",
    "DiagnosticItem",
    "summarize_diagnostics",
    "render_diagnostics_markdown",
    "gate_recommendations",
]
