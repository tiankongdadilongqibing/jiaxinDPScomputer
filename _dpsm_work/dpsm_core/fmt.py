# -*- coding: utf-8 -*-
"""Shared number formatting and statistical helpers (stdlib-only)."""

import math


def fmt_num(v):
    if v is None:
        return "-"
    av = abs(v)
    if av >= 100_000_000:
        return f"{v / 100_000_000:.2f}亿"
    if av >= 10_000:
        return f"{v / 10_000:.1f}万"
    return f"{int(round(v)):,}"


def fmt_signed(v):
    if v is None:
        return "-"
    av = abs(v)
    sign = "+" if v >= 0 else "-"
    if av >= 100_000_000:
        return f"{sign}{av / 100_000_000:.2f}亿"
    if av >= 10_000:
        return f"{sign}{av / 10_000:.1f}万"
    return f"{sign}{int(round(av)):,}"


def fmt_pct(num, den):
    if not den:
        return "0.0%"
    return f"{num * 100.0 / den:.1f}%"


def wilson_ci95(wins, n):
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959964
    p = wins / float(n)
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))
