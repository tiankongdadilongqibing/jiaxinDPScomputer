# -*- coding: utf-8 -*-
"""RF1 negative control: the behaviour suite must be able to go RED. See REFACTOR-PLAN section 6.

A gate nobody has seen fail is not a gate. This driver mutates a TEMP COPY of `src` (never the real
sources), rebuilds the SAME BehaviorTests project against it via -p:SrcRoot, and requires the named
case to fail. Three rules make it a real check rather than a ritual:

  1. a mutation whose `find` text does not occur EXACTLY once is a driver failure -- a rename that
     silently stops matching must not look like a passing control;
  2. the expected case must appear as `FAIL <group>/<label>` in the output, not merely "some failure";
  3. `comment-only-control` changes PROSE only and must leave the suite GREEN, which is what proves the
     red results come from behaviour and not from "we rebuilt something".

Usage: python negative_control.py [--list] [--only NAME]... [--changed] [--workers N] [--selftest] [--keep]
ASCII-only stdout (GBK console).
"""
from __future__ import print_function
import argparse, concurrent.futures, io, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(HERE, "..", "src")
PROJ = os.path.join(HERE, "BehaviorTests", "BehaviorTests.csproj")
EXE = os.path.join(HERE, "BehaviorTests", "bin", "Release", "net6.0", "BehaviorTests.exe")


def _find_dotnet():
    cands = [os.environ.get("DPSM_DOTNET"), r"D:\dmmplayer\dotnet-sdk6\dotnet.exe", shutil.which("dotnet")]
    for cand in cands:
        if not cand or not os.path.isfile(cand):
            continue
        if os.path.isdir(os.path.join(os.path.dirname(cand), "sdk")):
            return cand
    for cand in cands:
        if cand and os.path.isfile(cand):
            return cand
    return r"D:\dmmplayer\dotnet-sdk6\dotnet.exe"


DOTNET = _find_dotnet()

MUTATIONS = [
    dict(name="clock-paused-fills-combat", file="Model/BattleSession.cs",
         find="\t\tif (!paused) CombatSeconds += dt;",
         repl="\t\tCombatSeconds += dt;",
         expect="clock/advance/paused-delta-does-not-move-combat"),
    dict(name="window-constant-0.45", file="Model/BattleSession.cs",
         find="public const double HitMatchSeconds = 0.35;",
         repl="public const double HitMatchSeconds = 0.45;",
         expect="window/constants/hit-match-window-is-0.35s"),
    dict(name="window-no-exact-preference", file="Model/BattleSession.cs",
         find="\t\t\tif (hitRecord.Damage == damage || hitRecord.Damage == nominal)",
         repl="\t\t\tif (false && (hitRecord.Damage == damage || hitRecord.Damage == nominal))",
         expect="window/candidate-order/an-exact-match-beats-an-earlier-pair"),
    dict(name="window-expiry-uses-greater-equal", file="Model/BattleSession.cs",
         find="\t\t\tif (now - hitRecord.T > HitMatchSeconds) continue;",
         repl="\t\t\tif (now - hitRecord.T >= HitMatchSeconds) continue;",
         expect="window/expiry-boundary/exactly-at-the-window-still-matches (>)"),
    dict(name="reset-keys-restart-at-2", file="Model/BattleSession.cs",
         find="\t\t_nextActorKey = 1;\n\t\tPendingHits.Clear();",
         repl="\t\t_nextActorKey = 2;\n\t\tPendingHits.Clear();",
         expect="session/reset/reset-restarts-actor-keys-at-1"),
    dict(name="reset-clears-the-clock", file="Model/BattleSession.cs",
         find="\t\tTimingStarted = false;\n\t\tEvents.Clear();",
         repl="\t\tTimingStarted = false;\n\t\tActiveSeconds = 0.0;\n\t\tEvents.Clear();",
         expect="session/reset/reset-KEEPS-the-battle-clock"),
    dict(name="series-merge-window-0.4", file="Model/ActorStats.cs",
         find="if (t - last.T < 0.04)",
         repl="if (t - last.T < 0.4)",
         expect="series/damage-curve/a-sample-at-exactly-0.04s-is-appended"),
    # RF5a: the code moved to Policy/ContributionCachePolicy.cs, so the mutation follows it; the
    # expectation stays on the FACADE-level case, which is what proves the extraction kept the rule.
    dict(name="cache-ignores-event-count", file="Policy/ContributionCachePolicy.cs",
         find="\t\t\t|| cachedEvents != currentEvents",
         repl="\t\t\t|| false",
         expect="cache/live-recompute/a-new-event-recomputes-immediately (NOT a one-second throttle)"),
    dict(name="cache-refresh-10s", file="Policy/ContributionCachePolicy.cs",
         find="\tpublic const double RefreshSeconds = 1.0;",
         repl="\tpublic const double RefreshSeconds = 10.0;",
         expect="cache/time-clause/one-second-past-the-refresh-recomputes"),
    # ---- RF3: the extracted pure policies. Each mutation edits ONE threshold or ONE branch of a policy
    # and must redden the case that pins it; before RF3 these numbers were literals inside Aggregator, so
    # no mutation could reach them at all.
    dict(name="policy-clamp-1s", file="Policy/BattleClockPolicy.cs",
         find="public const double MaxFrameDelta = 0.25;",
         repl="public const double MaxFrameDelta = 1.0;",
         expect="policy/clock-clamp/a-stall-is-capped-at-the-bound"),
    dict(name="policy-units-40", file="Policy/BattleClockPolicy.cs",
         find="public const double DefaultUnitsPerGameSecond = 30.0;",
         repl="public const double DefaultUnitsPerGameSecond = 40.0;",
         expect="policy/clock-units/nothing-configured-falls-back"),
    dict(name="policy-source-fallback-real", file="Policy/BattleClockPolicy.cs",
         find="return legacyUsesGameTime ? \"engine\" : \"game\";",
         repl="return legacyUsesGameTime ? \"engine\" : \"real\";",
         expect="policy/clock-source/empty-config-defaults-to-game"),
    dict(name="policy-run-join-3s", file="Policy/SessionTransitionPolicy.cs",
         find="public const double RunJoinSeconds = 2.0;",
         repl="public const double RunJoinSeconds = 3.0;",
         expect="policy/run-grouping/run-join-window-is-2s"),
    dict(name="policy-resume-6s", file="Policy/SessionTransitionPolicy.cs",
         find="public const double ResumeWindowSeconds = 5.0;",
         repl="public const double ResumeWindowSeconds = 6.0;",
         expect="policy/resume-gate/resume-window-is-5s"),
    dict(name="policy-next-run-adds-two", file="Policy/SessionTransitionPolicy.cs",
         find="\t\tif (continues) runSeq++;",
         repl="        if (continues) runSeq += 2;",
         expect="policy/run-grouping/continuing-advances-the-sequence"),
    dict(name="policy-blind-0.09", file="Policy/AttributionPolicy.cs",
         find="public const double LiveBlindAge = 0.08;",
         repl="public const double LiveBlindAge = 0.09;",
         expect="policy/live-pair/live-blind-age"),
    dict(name="policy-fifo-0.70", file="Policy/AttributionPolicy.cs",
         find="public const double FifoWindow = 0.60;",
         repl="public const double FifoWindow = 0.70;",
         expect="policy/live-pair/fifo-window"),
    dict(name="policy-dmg-nominal-guard", file="Policy/AttributionPolicy.cs",
         find="return candidateDamage == damage || (nominal > 0 && candidateDamage == nominal);",
         repl="return candidateDamage == damage || (candidateDamage == nominal);",
         expect="policy/dmg-match/a-zero-nominal-never-matches"),
    dict(name="policy-pair-label-fifo", file="Policy/AttributionPolicy.cs",
         find="\t\t\tcase PairKind.Fifo: return \"fifo\";",
         repl="            case PairKind.Fifo: return \"FIFO\";",
         expect="policy/pair-label/fifo"),
    # ---- RF4: the cross-session state family, and RF3b's idle rule ----
    dict(name="continuity-clear-remembered-end", file="Runtime/SessionContinuity.cs",
         find="\t\tHasEnded = true;",
         repl="\t\tHasEnded = false;",
         expect="runtime/continuity-run-marker/an-idle-close-continues-the-run"),
    dict(name="continuity-keep-expired-session", file="Runtime/SessionContinuity.cs",
         find="\t\tif (gate == ResumeGate.WindowExpired) LastClosed = null;",
         repl="\t\tif (false) LastClosed = null;",
         expect="runtime/continuity-resume/an-expired-window-forgets-the-session"),
    dict(name="continuity-gap-always-reported", file="Runtime/SessionContinuity.cs",
         find="\t\t\tRunGap = continues ? runGap : -1.0,",
         repl="\t\t\tRunGap = runGap,",
         expect="runtime/continuity-run-marker/a-new-run-carries-no-gap"),
    dict(name="continuity-forget-on-gate", file="Runtime/SessionContinuity.cs",
         find="\t\tif (gate == ResumeGate.WindowExpired) LastClosed = null;\n\t\treturn gate;",
         repl="\t\tLastClosed = null;\n\t\treturn gate;",
         expect="runtime/continuity-resume/an-unknown-actor-leaves-the-session-remembered"),
    dict(name="idle-rule-ignores-pause", file="Policy/SessionTransitionPolicy.cs",
         find="\t\treturn !paused && eventCount > 0 && idleCombatSeconds > idleSeconds;",
         repl="\t\treturn eventCount > 0 && idleCombatSeconds > idleSeconds;",
         expect="policy/idle-rule/a-paused-frame-never-closes"),
    dict(name="idle-seconds-10", file="Policy/SessionTransitionPolicy.cs",
         find="\tpublic const double IdleSeconds = 8.0;",
         repl="\tpublic const double IdleSeconds = 10.0;",
         expect="policy/idle-rule/idle-seconds-is-8"),
    # ---- RF4 family 2: the battle-wide rule classifier ----
    dict(name="globalrule-drop-alle-gate", file="Policy/GlobalRuleClassifier.cs",
         find="\t\t\tif (clause.IndexOf(\"全て\", StringComparison.Ordinal) < 0\n\t\t\t\t&& clause.IndexOf(\"すべて\", StringComparison.Ordinal) < 0) return shape;",
         repl="\t\t\tif (false) return shape;",
         expect="globalrule/rejections/a-clause-without-alle-is-not-battle-wide"),
    dict(name="globalrule-drop-enemy-hp-gate", file="Policy/GlobalRuleClassifier.cs",
         find="\t\t\tif (clause.IndexOf(\"ブロック\", StringComparison.Ordinal) >= 0) return shape;\n\t\t\tif (clause.IndexOf(\"耐久\", StringComparison.Ordinal) >= 0\n\t\t\t\t|| clause.IndexOf(\"HP\", StringComparison.Ordinal) >= 0) return shape;",
         repl="\t\t\tif (clause.IndexOf(\"ブロック\", StringComparison.Ordinal) >= 0) return shape;",
         expect="globalrule/contracts/an-hp-gated-clause-never-parses-a-factor"),
    dict(name="globalrule-drop-ally-hp-gate", file="Policy/GlobalRuleClassifier.cs",
         find="\t\telse\n\t\t{\n\t\t\tif (clause.IndexOf(\"耐久\", StringComparison.Ordinal) >= 0\n\t\t\t\t|| clause.IndexOf(\"HP\", StringComparison.Ordinal) >= 0) return shape;\n\t\t}",
         repl="\t\telse\n\t\t{\n\t\t}",
         expect="globalrule/rejections/an-hp-conditional-ally-clause-stays-local"),
    dict(name="globalrule-always-taken-keyword", file="Policy/GlobalRuleClassifier.cs",
         find="\t\tdouble f = parseFactor(clause, enemyShape ? \"被ダメージ\" : \"与ダメージ\");",
         repl="\t\tdouble f = parseFactor(clause, \"被ダメージ\");",
         expect="globalrule/contracts/an-ally-clause-asks-for-the-dealt-keyword"),
    dict(name="globalrule-magic-precedence", file="Policy/GlobalRuleClassifier.cs",
         find="\t\tshape.MagicOnly = magic && !phys;",
         repl="\t\tshape.MagicOnly = magic;",
         expect="globalrule/classification/both-attributes-means-neither-restriction-magic"),
    dict(name="globalrule-per-status-any", file="Policy/GlobalRuleClassifier.cs",
         find="\t\tshape.PerStatus = clause.IndexOf(\"それぞれ\", StringComparison.Ordinal) >= 0;",
         repl="\t\tshape.PerStatus = clause.IndexOf(\"味方\", StringComparison.Ordinal) >= 0;",
         expect="globalrule/classification/the-ally-buff-is-not-per-status"),
    dict(name="globalrule-empty-memo-ignores-name", file="Policy/GlobalRuleClassifier.cs",
         find="\t\tbool sameEmptyMemo = f.EntryCount == 0 && f.HasNameMemo && f.NameMemoOwner == f.CurrentName;",
         repl="\t\tbool sameEmptyMemo = f.EntryCount == 0;",
         expect="globalrule/registry-facts/an-empty-entry-with-another-name-is-rescanned"),
    dict(name="globalrule-valve-500", file="Policy/GlobalRuleClassifier.cs",
         find="\tpublic const int ReclaimThreshold = 400;",
         repl="\tpublic const int ReclaimThreshold = 500;",
         expect="globalrule/registry-valve/reclaim-threshold-is-400"),
    # ---- RF4c: the battle-wide rule registry container ----
    dict(name="registry-reclaim-spares-dead", file="Runtime/GlobalRuleRegistry.cs",
         find="\t\t\t\t\tif (isOwnerAlive(list[i])) { alive = true; break; }",
         repl="\t\t\t\t\tif (true) { alive = true; break; }",
         expect="runtime/global-registry-reclaim/reclaim-drops-exactly-the-dead-owner"),
    dict(name="registry-empty-memo-survives", file="Runtime/GlobalRuleRegistry.cs",
         find="\t\t\tif (!alive) dead.Add(kv.Key);",
         repl="\t\t\tif (!alive && list != null && list.Count > 0) dead.Add(kv.Key);",
         expect="runtime/global-registry-reclaim/an-empty-memo-is-dropped-even-for-a-live-owner"),
    dict(name="registry-reclaim-keeps-name", file="Runtime/GlobalRuleRegistry.cs",
         find="\t\t\t_rules.Remove(dead[i]);\n\t\t\t_ownerName.Remove(dead[i]);",
         repl="\t\t\t_rules.Remove(dead[i]);",
         expect="runtime/global-registry-reclaim/the-dead-owner-name-is-forgotten"),
    dict(name="registry-clearall-keeps-names", file="Runtime/GlobalRuleRegistry.cs",
         find="\t\t_rules.Clear();\n\t\t_ownerName.Clear();",
         repl="\t\t_rules.Clear();",
         expect="runtime/global-registry-clear/clear-all-forgets-the-names-too"),
    dict(name="registry-set-stores-a-copy", file="Runtime/GlobalRuleRegistry.cs",
         find="\t\t_rules[key] = rules;",
         repl="\t\t_rules[key] = new List<TRule>();",
         expect="runtime/global-registry/try-get-returns-the-same-list"),
    # ---- RF5: the contribution cache policy ----
    dict(name="cache-refresh-2s", file="Policy/ContributionCachePolicy.cs",
         find="\tpublic const double RefreshSeconds = 1.0;",
         repl="\tpublic const double RefreshSeconds = 2.0;",
         expect="policy/cache/refresh-seconds-is-1"),
    dict(name="cache-stale-drops-session-clause", file="Policy/ContributionCachePolicy.cs",
         find="\t\treturn !sameSession",
         repl="\t\treturn false",
         expect="policy/cache/a-different-session-is-stale"),
    dict(name="cache-stale-drops-count-clause", file="Policy/ContributionCachePolicy.cs",
         find="\t\t\t|| cachedEvents != currentEvents",
         repl="\t\t\t|| false",
         expect="policy/cache/a-changed-event-count-is-stale"),
    dict(name="cache-stale-drops-folds-clause", file="Policy/ContributionCachePolicy.cs",
         find="\t\t\t|| cachedUsedFolds != useFolds",
         repl="\t\t\t|| false",
         expect="policy/cache/the-folds-clause-fires-if-it-is-ever-reached"),
    dict(name="cache-refresh-includes-boundary", file="Policy/ContributionCachePolicy.cs",
         find="\t\t\t|| now - cachedAt > refreshSeconds;",
         repl="\t\t\t|| now - cachedAt >= refreshSeconds;",
         expect="policy/cache/elapsed-exactly-at-the-refresh-is-not-stale"),
    dict(name="cache-select-always-none", file="Policy/ContributionCachePolicy.cs",
         find="\t\treturn hasCache ? ViewSource.History : ViewSource.None;",
         repl="\t\treturn ViewSource.None;",
         expect="policy/cache-source/no-battle-with-a-cache-is-history"),
    dict(name="cache-history-reason-text", file="Policy/ContributionCachePolicy.cs",
         find="\t\t\tcase CacheUnavailable.HistoryNone: return \"暂无战斗数据\";",
         repl="\t\t\tcase CacheUnavailable.HistoryNone: return \"暂无战斗数据。\";",
         expect="policy/cache-reason/history-with-folds-on-says-no-data"),
    # ---- RF4 apply side: copies and the per-status factor ----
    dict(name="apply-magic-hit-drops-both", file="Policy/GlobalRuleApplyPolicy.cs",
         find="\t\treturn hitType == HitTypeMagic || hitType == HitTypeBoth;",
         repl="\t\treturn hitType == HitTypeMagic;",
         expect="policy/globalrule-apply/a-both-hit-satisfies-both"),
    dict(name="apply-phys-hit-drops-both", file="Policy/GlobalRuleApplyPolicy.cs",
         find="\t\treturn hitType == HitTypePhys || hitType == HitTypeBoth;",
         repl="\t\treturn hitType == HitTypePhys;",
         expect="policy/globalrule-apply/a-both-hit-satisfies-both"),
    dict(name="apply-copies-ignores-the-no-status-case", file="Policy/GlobalRuleApplyPolicy.cs",
         find="\t\tif (tokenCount == 0) return 1;",
         repl="\t\tif (false) return 1;",
         expect="policy/globalrule-copies/a-clause-without-statuses-fires-once"),
    dict(name="apply-factor-ignores-per-status", file="Policy/GlobalRuleApplyPolicy.cs",
         find="\t\tif (copies > 1 && perStatus)",
         repl="\t\tif (copies > 1)",
         expect="policy/globalrule-factor/without-per-status-three-statuses-still-apply-once"),
    dict(name="apply-factor-uses-pow", file="Policy/GlobalRuleApplyPolicy.cs",
         find="\t\t	double acc = 1.0;\n\t\t\tfor (int h = 0; h < copies; h++) acc *= factor;\n\t\t\treturn acc;",
         repl="\t\t\treturn System.Math.Pow(factor, copies);",
         expect="policy/globalrule-factor/the-repeated-product-is-not-a-pow"),
    dict(name="apply-hit-type-phys-3", file="Policy/GlobalRuleApplyPolicy.cs",
         find="\tpublic const int HitTypePhys = 1;",
         repl="\tpublic const int HitTypePhys = 3;",
         expect="policy/globalrule-apply/hit-type-phys-is-1"),
    # ---- RF4 third family: the per-battle counters and their transitions ----
    dict(name="counters-start-keeps-event-count", file="Runtime/BattleRuntimeCounters.cs",
         find="\t\tEventCount = 0;\n\t\tAbsorbedTotal = 0L;",
         repl="\t\tAbsorbedTotal = 0L;",
         expect="runtime/counters/a-new-session-zeroes-the-event-count"),
    dict(name="counters-start-keeps-summary-throttle", file="Runtime/BattleRuntimeCounters.cs",
         find="\t\tLastSummaryLog = 0.0;\n\t\tLastTimeLog = 0.0;",
         repl="\t\tLastTimeLog = 0.0;",
         expect="runtime/counters/a-new-session-zeroes-the-summary-throttle"),
    # R72 re-anchored: OnSessionStart grew the origin-hold lines after the throttles, and OnManualReset
    # grew `OriginHeld.Clear()` -- the anchors follow the new bodies (the rules under test are unchanged).
    dict(name="counters-start-clears-the-stamp", file="Runtime/BattleRuntimeCounters.cs",
         find="\t\tLastTimeLog = 0.0;\n\t\tOriginHeld.Clear();",
         repl="\t\tLastTimeLog = 0.0;\n\t\tOriginHeld.Clear();\n\t\tGameTimeAtStart = 0;",
         expect="runtime/counters/a-new-session-leaves-the-start-stamp-to-the-facade"),
    dict(name="counters-manual-reset-clears-nothing", file="Runtime/BattleRuntimeCounters.cs",
         find="\tpublic void OnManualReset()\n\t{\n\t\tEventCount = 0;\n\t\tOriginHeld.Clear();\n\t}",
         repl="\tpublic void OnManualReset()\n\t{\n\t\tOriginHeld.Clear();\n\t}",
         expect="runtime/counters/a-manual-reset-drops-the-event-count"),
    dict(name="counters-manual-reset-clears-more", file="Runtime/BattleRuntimeCounters.cs",
         find="\tpublic void OnManualReset()\n\t{\n\t\tEventCount = 0;\n\t\tOriginHeld.Clear();\n\t}",
         repl="\tpublic void OnManualReset()\n\t{\n\t\tEventCount = 0;\n\t\tOriginHeld.Clear();\n\t\tHitDetailProduced = 0;\n\t}",
         expect="runtime/counters/a-manual-reset-keeps-the-detail-produced"),
    # R62 (A) added HitMatchRejected, so the family was 13 fields; R72 added the origin hold queue, its
    # overflow flag and the replayed count, so it is 16 and this mutation adds the 17th.
    dict(name="counters-seventeenth-field", file="Runtime/BattleRuntimeCounters.cs",
         find="\tpublic int GameTimeAtStart;",
         repl="\tpublic int GameTimeAtStart;\n\tpublic int ExtraCounter;",
         expect="runtime/counters-shape/the-family-has-sixteen-members"),
    # ---- RF5b: the display formatter ----
    dict(name="format-dispwidth-all-wide", file="Ui/DisplayFormat.cs",
         find="\t\treturn wide ? 2 : 1;",
         repl="\t\treturn 2;",
         expect="display/width/ascii-is-one-column-per-character"),
    dict(name="format-cell-drops-normalisation", file="Ui/DisplayFormat.cs",
         find="\t\treturn string.IsNullOrEmpty(s) ? \"\" : s.Replace('\\u00D7', 'x');",
         repl="\t\treturn string.IsNullOrEmpty(s) ? \"\" : s;",
         expect="display/cell/the-multiplication-sign-becomes-an-ascii-x"),
    dict(name="format-fit-cuts-surrogates", file="Ui/DisplayFormat.cs",
         find="\t\tif (i > 0 && char.IsHighSurrogate(s[i - 1])) i--;   // never cut a surrogate pair in half\n",
         repl="",
         expect="display/fit/an-astral-string-is-not-cut-mid-pair"),
    dict(name="format-amt-never-falls-back", file="Ui/DisplayFormat.cs",
         find="\t\tif (DispWidth(full) <= width) return PadL(full, width);",
         repl="\t\tif (true) return PadL(full, width);",
         expect="display/amount/a-13-column-amount-falls-back-to-M"),
    dict(name="format-fmt-no-nan-guard", file="Ui/DisplayFormat.cs",
         find="\t\tif (double.IsNaN(v) || double.IsInfinity(v)) v = 0.0;\n\t\treturn v.ToString(\"N0\"",
         repl="\t\treturn v.ToString(\"N0\"",
         expect="display/numbers/fmt-of-nan-is-zero"),
    dict(name="format-pct-three-decimals", file="Ui/DisplayFormat.cs",
         find="\t\treturn v.ToString(\"F2\"",
         repl="\t\treturn v.ToString(\"F3\"",
         expect="display/numbers/pct-is-two-decimals"),
    # ---- RF5c: the column definition ----
    dict(name="columns-t1-total-12", file="Ui/ContributionColumns.cs",
         find="\tpublic const int T1Total = 11;",
         repl="\tpublic const int T1Total = 12;",
         expect="columns/spec/t1-widths"),
    dict(name="columns-t1-align-flip", file="Ui/ContributionColumns.cs",
         find="C(\"占比\", T1Share, true)",
         repl="C(\"占比\", T1Share, false)",
         expect="columns/spec/t1-alignment"),
    dict(name="columns-header-ignores-align", file="Ui/ContributionColumns.cs",
         find="\t\t\tsb.Append(cols[i].Right ? DisplayFormat.PadL(cols[i].Label, cols[i].Width)\n\t\t\t                         : DisplayFormat.PadR(cols[i].Label, cols[i].Width));",
         repl="\t\t\tsb.Append(DisplayFormat.PadR(cols[i].Label, cols[i].Width));",
         expect="columns/header/each-t1-slice-is-its-padded-label"),
    dict(name="columns-totals-fills-share", file="Ui/ContributionColumns.cs",
         find="\t\t     + DisplayFormat.PadL(\"\", T1Share)",
         repl="\t\t     + DisplayFormat.PadL(\"x\", T1Share)",
         expect="columns/totals/the-totals-row-verbatim"),
    dict(name="columns-line-width-84", file="Ui/ContributionColumns.cs",
         find="\tpublic const int T1LineWidth = 94;",
         repl="\tpublic const int T1LineWidth = 93;",
         expect="columns/spec/t1-line-width-is-94"),
    # ---- RF5d: the data-row builders ----
    dict(name="rows-t3-arrow-width", file="Ui/ContributionColumns.cs",
         find="\t\t     + DisplayFormat.PadR(\"→\", T3Arrow)",
         repl="\t\t     + DisplayFormat.PadR(\"→\", T3Hits)",
         expect="columns/rows/a-typical-t3-row-is-53-wide"),
    dict(name="rows-t1-share-width", file="Ui/ContributionColumns.cs",
         find="\t\t     + DisplayFormat.PadL(DisplayFormat.Pct(sharePct), T1Share)",
         repl="\t\t     + DisplayFormat.PadL(DisplayFormat.Pct(sharePct), T1Total)",
         expect="columns/rows/a-typical-t1-row-is-94-wide"),
    dict(name="rows-t1-marker-outside-fit", file="Ui/ContributionColumns.cs",
         find="DisplayFormat.PadR(DisplayFormat.Fit(DisplayFormat.Cell(name) + (summon ? \"*\" : \"\"), T1Name), T1Name)",
         repl="DisplayFormat.PadR(DisplayFormat.Fit(DisplayFormat.Cell(name), T1Name), T1Name) + (summon ? \"*\" : \"\")",
         expect="columns/rows/a-long-name-is-cut-to-the-column-with-the-mark"),
    dict(name="rows-t2-rule-no-fit", file="Ui/ContributionColumns.cs",
         find="DisplayFormat.PadR(DisplayFormat.Fit(DisplayFormat.Cell(rule), T2Rule), T2Rule)",
         repl="DisplayFormat.PadR(DisplayFormat.Cell(rule), T2Rule)",
         expect="columns/rows/a-long-rule-name-is-cut-to-22"),
    # ---- RF5e: the IMGUI fallback's contribution lines ----
    dict(name="fallback-actor-drops-the-summon-marker", file="Ui/FallbackText.cs",
         find="(summon ? \"[使魔]\" : \"\")",
         repl="\"\"",
         expect="fallback/contribution/the-summon-marker-is-a-suffix"),
    dict(name="fallback-actor-swaps-assist-and-received", file="Ui/FallbackText.cs",
         find="\t\t     + \"  他人因你 \" + DisplayFormat.Fmt(assist)\n\t\t     + \"  被队友分走 \" + DisplayFormat.Fmt(received)\n",
         repl="\t\t     + \"  他人因你 \" + DisplayFormat.Fmt(received)\n\t\t     + \"  被队友分走 \" + DisplayFormat.Fmt(assist)\n",
         expect="fallback/contribution/the-actor-line-is-verbatim"),
    dict(name="fallback-totals-drops-the-percent", file="Ui/FallbackText.cs",
         find="\t\t     + \"   未归因 \" + DisplayFormat.Fmt(unattributed) + \"(\" + DisplayFormat.Pct(unattrPct) + \")\"",
         repl="\t\t     + \"   未归因 \" + DisplayFormat.Fmt(unattributed) + \"(\" + DisplayFormat.Fmt(unattrPct) + \")\"",
         expect="fallback/contribution/the-totals-line-is-verbatim"),
    # ---- RF6a: the master-data official-name rule ----
    dict(name="masterdata-select-ignores-signature", file="Policy/MasterDataLabelPolicy.cs",
         find="\t\t\tif (c.Signature != liveSignature) continue;",
         repl="\t\t\tif (false) continue;",
         expect="policy/masterdata-select/the-base-engraving-resolves-by-its-signature"),
    dict(name="masterdata-signature-unsorted", file="Policy/MasterDataLabelPolicy.cs",
         find="\t\tids.Sort();",
         repl="",
         expect="policy/masterdata-signature/the-order-of-the-talents-does-not-matter"),
    dict(name="masterdata-empty-name-is-no-candidate", file="Policy/MasterDataLabelPolicy.cs",
         find="\t\tmiss = (distinct == 0) ? LabelMiss.NoCandidate : LabelMiss.Ambiguous;",
         repl="\t\tmiss = LabelMiss.NoCandidate;",
         expect="policy/masterdata-select/and-it-counts-as-ambiguous-not-as-no-candidate"),
    dict(name="masterdata-signature-joins-with-dash", file="Policy/MasterDataLabelPolicy.cs",
         find="\t\t\tif (i > 0) sb.Append(',');",
         repl="\t\t\tif (i > 0) sb.Append('-');",
         expect="policy/masterdata-signature/talents-are-sorted-and-joined"),
    # ---- RF3c: the composition chain's tolerances ----
    dict(name="comptol-tight-1pct", file="Policy/CompositionTolerancePolicy.cs",
         find="\tpublic const double TightRate = 0.005;",
         repl="\tpublic const double TightRate = 0.01;",
         expect="policy/composition-tolerance/tight-rate-is-5-permille"),
    dict(name="comptol-loose-below-tight", file="Policy/CompositionTolerancePolicy.cs",
         find="\tpublic const double LooseRate = 0.02;",
         repl="\tpublic const double LooseRate = 0.002;",
         expect="policy/composition-tolerance/the-truth-pass-is-tighter-than-the-display-pass"),
    dict(name="comptol-crit-max-not-shared", file="Policy/CompositionTolerancePolicy.cs",
         find="\tpublic static double CritDeltaMax { get { return BattleClockPolicy.MaxFrameDelta; } }",
         repl="\tpublic static double CritDeltaMax { get { return 0.30; } }",
         expect="policy/composition-tolerance/the-crit-upper-bound-is-the-clocks-frame-delta"),
    dict(name="comptol-crit-min-exclusive", file="Policy/CompositionTolerancePolicy.cs",
         find="\t\treturn !(dt < CritDeltaMin || dt > CritDeltaMax);",
         repl="\t\treturn !(dt <= CritDeltaMin || dt > CritDeltaMax);",
         expect="policy/composition-crit-window/exactly-at-the-minimum-is-usable"),
    # ---- RF4f: the per-battle activity ring ----
    dict(name="calclog-cap-128", file="Runtime/CalcActivityLog.cs",
         find="\tpublic const int Max = 64;",
         repl="\tpublic const int Max = 128;",
         expect="runtime/calc-activity-log/the-cap-is-64"),
    dict(name="calclog-drops-the-newest", file="Runtime/CalcActivityLog.cs",
         find="\t\twhile (_items.Count > Max) _items.RemoveAt(0);",
         repl="\t\twhile (_items.Count > Max) _items.RemoveAt(_items.Count - 1);",
         expect="runtime/calc-activity-log/and-drops-the-oldest"),
    dict(name="calclog-add-does-not-trim", file="Runtime/CalcActivityLog.cs",
         find="\t\t_items.Add(item);\n\t\twhile (_items.Count > Max) _items.RemoveAt(0);",
         repl="\t\t_items.Add(item);",
         expect="runtime/calc-activity-log/one-more-add-keeps-the-count-at-the-cap"),
    # ---- RF5f: the contribution row model ----
    dict(name="rowmodel-sums-only-the-shown", file="Ui/ContributionRowModel.cs",
         find="\t\t\tv.SumBase += a.Base;\n\t\t\tv.SumSelf += a.Self;\n\t\t\tv.SumAssist += a.Assist;\n\t\t\tv.SumReceived += a.Received;\n\t\t\tv.SumFriendly += a.Friendly;\n\t\t\tif (a.Total <= 0.0 && a.Direct <= 0.0) continue;",
         repl="\t\t\tif (a.Total <= 0.0 && a.Direct <= 0.0) continue;\n\t\t\tv.SumBase += a.Base;\n\t\t\tv.SumSelf += a.Self;\n\t\t\tv.SumAssist += a.Assist;\n\t\t\tv.SumReceived += a.Received;\n\t\t\tv.SumFriendly += a.Friendly;",
         expect="rowmodel/contribution/the-received-sum-covers-the-unshown-actor"),
    dict(name="rowmodel-share-from-direct", file="Ui/ContributionRowModel.cs",
         find="\t\t\t\tShare = total > 0.0 ? 100.0 * a.Total / total : 0.0,",
         repl="\t\t\t\tShare = total > 0.0 ? 100.0 * a.Direct / total : 0.0,",
         expect="rowmodel/contribution/the-share-is-a-percent-of-the-given-total"),
    dict(name="rowmodel-shows-everything", file="Ui/ContributionRowModel.cs",
         find="\t\t\tif (a.Total <= 0.0 && a.Direct <= 0.0) continue;",
         repl="",
         expect="rowmodel/contribution/only-contributing-actors-are-shown"),
    # ---- RF5g: the rule / link tables ----
    dict(name="rowmodel-rules-limit-13", file="Ui/ContributionRowModel.cs",
         find="\tpublic const int ShownLimit = 12;",
         repl="\tpublic const int ShownLimit = 13;",
         expect="rowmodel/rules/the-shown-limit-is-12"),
    dict(name="rowmodel-rules-keep-zero-damage", file="Ui/ContributionRowModel.cs",
         find="\t\t\tif (rr == null || rr.Damage <= 0.0) continue;",
         repl="\t\t\tif (rr == null) continue;",
         expect="rowmodel/rules/a-zero-equivalent-rule-is-not-shown"),
    dict(name="rowmodel-link-name-drops-the-hash", file="Ui/ContributionRowModel.cs",
         find="\t\treturn \"#\" + key;",
         repl="\t\treturn key.ToString();",
         expect="rowmodel/links/an-unknown-endpoint-becomes-a-hash-key"),
    # ---- RF4g: the attack snapshot ----
    dict(name="snapshot-valid-ignores-the-calc", file="Runtime/AttackSnapshot.cs",
         find="public bool Valid { get { return Calc != null && At >= 0.0; } }",
         repl="public bool Valid { get { return At >= 0.0; } }",
         expect="runtime/attack-snapshot/a-null-calc-with-a-stamp-is-not-valid"),
    dict(name="snapshot-clear-keeps-the-stamp", file="Runtime/AttackSnapshot.cs",
         find="\t\tCalc = null;\n\t\tAt = -1.0;",
         repl="\t\tCalc = null;",
         expect="runtime/attack-snapshot/clear-resets-the-stamp"),
    dict(name="snapshot-sentinel-zero", file="Runtime/AttackSnapshot.cs",
         find="public double At = -1.0;",
         repl="public double At = 0.0;",
         expect="runtime/attack-snapshot/and-its-stamp-is-the-minus-one-sentinel"),
    # ---- RF4h: the process-level history ring ----
    dict(name="history-inserts-at-the-back", file="Runtime/BattleHistoryRing.cs",
         find="\t\thistory.Insert(0, summary);",
         repl="\t\thistory.Add(summary);",
         expect="runtime/history-ring/the-newest-is-at-the-front"),
    dict(name="history-trims-the-front", file="Runtime/BattleHistoryRing.cs",
         find="\t\twhile (history.Count > max) history.RemoveAt(history.Count - 1);",
         repl="\t\twhile (history.Count > max) history.RemoveAt(0);",
         expect="runtime/history-ring/the-oldest-was-dropped"),
    dict(name="history-cap-21", file="Runtime/BattleHistoryRing.cs",
         find="\tpublic const int Max = 20;",
         repl="\tpublic const int Max = 21;",
         expect="runtime/history-ring/the-cap-is-20"),
    # ---- RF5h: the no-separator whole-number formatter ----
    dict(name="whole-adds-separators", file="Ui/DisplayFormat.cs",
         find="\t\treturn v.ToString(\"F0\", System.Globalization.CultureInfo.InvariantCulture);",
         repl="\t\treturn v.ToString(\"N0\", System.Globalization.CultureInfo.InvariantCulture);",
         expect="format/whole/and-no-thousands-separators"),
    # ---- round 41: the cache decisions ----
    dict(name="cache-ignores-the-generation", file="Policy/ContributionCachePolicy.cs",
         find="\t\t\t|| cachedGeneration != currentGeneration\n",
         repl="",
         expect="cache/generation/a-new-generation-is-stale-even-with-the-same-event-count"),
    dict(name="cache-throttle-not-strict", file="Policy/ContributionCachePolicy.cs",
         find="\t\t\t|| now - cachedAt > refreshSeconds;",
         repl="\t\t\t|| now - cachedAt >= refreshSeconds;",
         expect="cache/throttle/exactly-at-one-second-is-still-reused (strict >)"),
    # ---- R52: the evidence-extraction flow (trigger key, retention) and the unresolved-fold census ----
    # Each one edits ONE clause of the new code and must redden the case that pins it. The census ones are
    # the important half: they are what stops "the census is only a report" from being a comment.
    dict(name="extract-key-f13-enabled", file="Policy/ExtractPolicy.cs",
         find="&& n >= 1 && n <= 12)",
         repl="&& n >= 1 && n <= 13)",
         expect="extract/key/f13-is-not-a-key (off)"),
    dict(name="extract-retention-drops-the-newest", file="Policy/ExtractPolicy.cs",
         find="for (int i = 0; i < drop; i++) outl.Add(sorted[i]);",
         repl="for (int i = sorted.Count - drop; i < sorted.Count; i++) outl.Add(sorted[i]);",
         expect="extract/retention/the-OLDEST-is-dropped-first (never the newest)"),
    dict(name="extract-retention-keeps-nothing", file="Policy/ExtractPolicy.cs",
         find="keep < MinKeep ? MinKeep :",
         repl="keep < 0 ? 0 :",
         expect="extract/retention/keeping-zero-is-clamped-to-one (never delete everything)"),
    dict(name="extract-sanitise-drops-unknown-characters", file="Policy/ExtractPolicy.cs",
         find="if (sb.Length > 0 && sb[sb.Length - 1] != '-') sb.Append('-');",
         repl="",
         expect="extract/bundle-name/separators-become-dashes"),
    dict(name="census-grant-key-cut-at-the-second-slash", file="Output/Contribution.cs",
         find="return origin.Substring(slash + 1);",
         repl="int slash2 = origin.IndexOf('/', slash + 1);\n\t\tif (slash2 < 0) return null;\n\t\treturn origin.Substring(slash + 1, slash2 - slash - 1);",
         expect="extract/census/a-unique-holding-actor-gives-a-unique-verdict"),
    dict(name="census-picks-the-first-of-many-carriers", file="Output/Contribution.cs",
         find="else if (cand.Count == 1)",
         repl="else if (cand.Count >= 1)",
         expect="extract/census/two-holding-actors-give-an-ambiguous-verdict"),
    dict(name="census-groups-copies-of-one-rule", file="Output/Contribution.cs",
         find="(f.Origin ?? \"\") + \"|\" + (f.Label ?? \"\")",
         repl="(f.Label ?? \"\")",
         expect="extract/census/two-copies-at-different-list-indexes-are-two-groups"),
    dict(name="census-victim-top-tie-reversed", file="Output/Contribution.cs",
         find="string.CompareOrdinal(x.Key, y.Key)",
         repl="string.CompareOrdinal(y.Key, x.Key)",
         expect="extract/census/a-victim-name-tie-is-broken-by-ordinal-order"),
    # R54: the granted-channel split and its on-screen labels.
    dict(name="given-branch-collapses-one-into-ambiguous", file="Output/Contribution.cs",
         find='if (holders.Count == 1) { reason = "given_carrier_one"; return null; }',
         repl='if (holders.Count == 1) { reason = "given_carrier_ambiguous"; return null; }',
         expect="extract/given-reasons/one-roster-holder-says-given_carrier_one"),
    dict(name="reason-label-swaps-the-one-candidate-text", file="Ui/FallbackText.cs",
         find='case "given_carrier_one":       return "阻挡增伤(唯一候选,未确认)";',
         repl='case "given_carrier_one":       return "阻挡增伤(多个候选,未确认)";',
         expect="extract/reason-labels/the-one-candidate-case-says-so"),
    dict(name="extract-source-prefers-the-stale-snapshot", file="Policy/ExtractPolicy.cs",
         find="\t\tif (liveAvailable) return BundleSource.Live;",
         repl="\t\tif (rememberedAvailable) return BundleSource.LastFinalised;",
         expect="extract/source/live-beats-the-snapshot (the live session is the more recent truth)"),
    dict(name="census-credits-the-unattributed-share-too", file="Output/Contribution.cs",
         find="\t\t\t\t\tst.Unattributed += share;",
         repl="\t\t\t\t\tst.Unattributed += share;\n\t\t\t\t\tac.Self += share;",
         expect="extract/census/nor-the-credited-amount"),
    # R55 (user request): the pending 「阻挡增伤」 table -- the granted pool drawn with the character
    # table's geometry. Each mutation edits ONE clause of the new model/caption and must redden the case
    # that pins it; the filter and the sort are the two that would silently mislead if they drifted.
    dict(name="pending-includes-every-unresolved-group", file="Ui/ContributionRowModel.cs",
         find="\t\t\tif (u == null || string.IsNullOrEmpty(u.CarrierVerdict)) continue;",
         repl="\t\t\tif (u == null) continue;",
         expect="extract/pending/but-only-the-granted-carriers-pool-reaches-the-pending-table"),
    dict(name="pending-splits-one-candidate-into-per-group-rows", file="Ui/ContributionRowModel.cs",
         find='\t\t\t\tid = "u|" + name;',
         repl='\t\t\t\tid = "u|" + name + "|" + u.Origin;',
         expect="extract/pending/two-copies-sharing-one-holder-are-ONE-row"),
    dict(name="pending-renames-the-ambiguous-caption", file="Ui/ContributionRowModel.cs",
         find='public const string AmbiguousNamePrefix = "候选";',
         repl='public const string AmbiguousNamePrefix = "候选者";',
         expect="extract/pending/and-it-carries-the-count-not-a-picked-name"),
    dict(name="pending-sorts-lightest-first", file="Ui/ContributionRowModel.cs",
         find="\t\t\t? (x.Amount < y.Amount ? 1 : -1)",
         repl="\t\t\t? (x.Amount < y.Amount ? -1 : 1)",
         expect="extract/pending/the-heavier-pool-is-printed-first-even-against-the-alphabet"),
    dict(name="pending-note-hides-the-ambiguous-candidates", file="Ui/FallbackText.cs",
         find="\t\tif (t == null || t.Ambiguous == null || t.Ambiguous.Count == 0) return note;",
         repl="\t\tif (t == null || t.Ambiguous == null || t.Ambiguous.Count >= 0) return note;",
         expect="extract/pending/the-note-lists-the-ambiguous-candidates"),
    dict(name="pending-relabels-the-fold-column-as-hits", file="Ui/ContributionColumns.cs",
         find='\t\tcols[cols.Length - 1].Label = "折叠";',
         repl='\t\tcols[cols.Length - 1].Label = "命中";',
         expect="extract/pending/the-last-column-is-relabelled-folds"),
    dict(name="pending-prints-a-zero-instead-of-a-dash", file="Ui/ContributionColumns.cs",
         find='\t\treturn DisplayFormat.PadL("-", width);',
         repl='\t\treturn DisplayFormat.PadL("0", width);',
         expect="extract/pending/the-five-inapplicable-credit-columns-print-a-dash (not a zero)"),
    # ---- R56: the battle reference (format, lifecycle, launch namespace, collision handling) ----
    # Each entry edits ONE clause of the contract and must redden the case that pins it. The export-side
    # clauses (ExportService/Overlay) are NOT reachable from this offline suite by construction, and that
    # limitation is stated in the round record rather than papered over with a mutation that cannot bite.
    dict(name="bref-sequence-pads-to-two", file="Policy/BattleRefPolicy.cs",
         find="\t\twhile (digits.Length < MinSequenceDigits) digits = \"0\" + digits;",
         repl="\t\twhile (digits.Length < 2) digits = \"0\" + digits;",
         expect="bref/format/the-short-tag-is-hash-padded-to-three"),
    dict(name="bref-end-without-a-result-is-final", file="Policy/BattleRefPolicy.cs",
         find="\t\treturn (end && hasResult) ? StateFinal : StateProvisional;",
         repl="\t\treturn end ? StateFinal : StateProvisional;",
         expect="bref/format/an-end-WITHOUT-a-result-is-only-provisional"),
    dict(name="bref-parse-accepts-sequence-zero", file="Policy/BattleRefPolicy.cs",
         find="\t\tif (value <= 0) return false;",
         repl="\t\tif (value < 0) return false;",
         expect="bref/format/sequence-zero-is-not-an-id"),
    dict(name="bref-file-name-drops-the-id", file="Policy/BattleRefPolicy.cs",
         find="\t\t\t+ (string.IsNullOrEmpty(id) ? \"\" : \"__\" + id) + \".json\";",
         repl="\t\t\t+ \".json\";",
         expect="bref/format/the-file-name-keeps-the-quest-in-its-historical-position"),
    dict(name="bref-copy-text-invents-a-hash", file="Policy/BattleRefPolicy.cs",
         find="\t\tsb.Append(\"sha256: \").Append(string.IsNullOrEmpty(sha256) ? \"(\u5c1a\u65e0\u53ef\u5206\u6790\u6587\u4ef6)\" : sha256.ToLowerInvariant()).Append('\\n');",
         repl="\t\tsb.Append(\"sha256: \").Append(sha256 == null ? \"\" : sha256.ToLowerInvariant()).Append('\\n');",
         expect="bref/format/and-it-does-NOT-invent-a-hash"),
    dict(name="bref-registry-never-advances", file="Runtime/BattleRefRegistry.cs",
         find="\tpublic int NextSequence() { return ++_seq; }",
         repl="\tpublic int NextSequence() { return _seq; }",
         expect="bref/registry/the-second-allocation-increments"),
    dict(name="bref-registry-ignores-a-collision", file="Runtime/BattleRefRegistry.cs",
         find="\t\t\tif (idExists == null || !idExists(id))",
         repl="\t\t\tif (true)",
         expect="bref/registry/a-colliding-candidate-is-probed-then-regenerated (the probe runs twice)"),
    dict(name="bref-resume-keeps-the-revision", file="Runtime/BattleRefRegistry.cs",
         find="\t\tr.CloseReason = \"\";\n\t\tr.Revision++;",
         repl="\t\tr.CloseReason = \"\";",
         expect="bref/registry/and-moves-the-revision (the provisional snapshot is stale)"),
    dict(name="bref-export-rebinds-on-every-copy", file="Runtime/BattleRefRegistry.cs",
         find="\t\tif (string.IsNullOrEmpty(r.ExportPath) || string.Equals(r.ExportPath, path, StringComparison.Ordinal))",
         repl="\t\tif (true)",
         expect="bref/registry/a-later-COPY-can-not-move-the-identity (the bundle is rotated away)"),
    dict(name="bref-view-reuses-the-live-identity", file="Model/BattleSession.cs",
         find="\t\tv.Ref = (b.Ref == null) ? null : b.Ref.Clone();",
         repl="\t\tv.Ref = b.Ref;",
         expect="bref/lifecycle/the-view-holds-a-COPY (a view must not be able to move the live identity)"),
    # ---- R60 (1.7.12): the same-team (self-damage) split of a character own hits ----
    # The split is DERIVED data, so these mutations are about it not silently becoming a second source of
    # truth: one moves the bucket, one double-counts the hits, one drops the new column from the
    # definition, one stops the footer sum, and one prints the wrong number in the fallback.
    dict(name="friendly-split-lands-in-hostile", file="Output/Contribution.cs",
         find="\t\t\t\tst.SelfTeamDamage += hit.Damage;",
         repl="\t\t\t\tst.SelfTeamDamage += 0.0;",
         expect="extract/friendly-split/the-session-ledger-counts-the-same-team-amount"),
    dict(name="friendly-hits-counted-twice", file="Output/Contribution.cs",
         find="fc.Friendly += hit.Damage;\n\t\t\t\t\tfc.FriendlyHits++;",
         repl="fc.Friendly += hit.Damage;\n\t\t\t\t\tfc.FriendlyHits += 2;",
         expect="extract/friendly-split/and-it-is-one-hit"),
    dict(name="same-team-reenters-the-pool", file="Output/Contribution.cs",
         find="\t\t\t\t\tfc.FriendlyHits++;\n\t\t\t\t}\n\t\t\t\tcontinue;\n\t\t\t}",
         repl="\t\t\t\t\tfc.FriendlyHits++;\n\t\t\t\t}\n\t\t\t}",
         expect="extract/friendly-split/direct-is-the-enemy-hit-only"),
    dict(name="friendly-column-width-off-by-one", file="Ui/ContributionColumns.cs",
         find="\tpublic const int T1Friendly = 9;",
         repl="\tpublic const int T1Friendly = 8;",
         expect="columns/spec/t1-widths"),
    dict(name="friendly-sum-drops-the-unshown-actor", file="Ui/ContributionRowModel.cs",
         find="\t\t\tv.SumFriendly += a.Friendly;",
         repl="\t\t\tv.SumFriendly += 0.0;",
         expect="rowmodel/contribution/the-friendly-sum-covers-the-unshown-actor"),
    dict(name="fallback-prints-received-as-self-damage", file="Ui/FallbackText.cs",
         find="+ \"  自伤 \" + DisplayFormat.Fmt(friendly);",
         repl="+ \"  自伤 \" + DisplayFormat.Fmt(received);",
         expect="fallback/contribution/the-actor-line-is-verbatim"),
    # ---- R62 (A): a damage-detail figure that belongs to ANOTHER hit must be rejected, not relabelled.
    # The predicate is the whole decision; each mutation removes one of its four guards and must redden the
    # case that pins it (measured defect it answers: D7F-009 factId 127 / D7F-010 factId 173).
    dict(name="pair-reject-accepts-every-type", file="Policy/AttributionPolicy.cs",
         find="		return recordHitType != compHitType;",
         repl="		return true;",
         expect="policy/record-contradiction/the-same-hit-type-does-not"),
    dict(name="pair-reject-ignores-composition-trust", file="Policy/AttributionPolicy.cs",
         find="		if (!compValid || !compTrusted) return false;",
         repl="		if (false) return false;",
         expect="policy/record-contradiction/an-untrusted-composition-never-rejects"),
    dict(name="pair-reject-treats-unreadable-as-a-value", file="Policy/AttributionPolicy.cs",
         find="		if (recordHitType < 0 || compHitType < 0) return false;",
         repl="		if (recordHitType < -99 || compHitType < -99) return false;",
         expect="policy/record-contradiction/an-unreadable-record-type-cannot-contradict"),
    dict(name="pair-reject-reason-code-is-2", file="Policy/AttributionPolicy.cs",
         find="	public const int HitMatchRejected = 3;",
         repl="	public const int HitMatchRejected = 2;",
         expect="policy/record-contradiction/the-rejected-reason-code-is-3"),
    dict(name="pair-reject-counter-survives-a-new-session", file="Runtime/BattleRuntimeCounters.cs",
         find="\t\tHitMatchRejected = 0;\n",
         repl="\t\tHitMatchRejected = 1;\n",
         expect="runtime/counters/a-new-session-zeroes-the-rejected"),
    # ---- R63's two `skill-cooldown-*` mutations were DELETED in R65, together with the policy they
    # mutated: `Policy/SkillCooldownPolicy.cs` published the auto-skill cooldown x30, and a live battle
    # falsified its premise (`Skill.CoolTimeFrame` equals the master value verbatim on 9 of 9 auto skills).
    # A mutation can only guard code that exists, and keeping a mutant for a deleted false rule would be a
    # gate on nothing.
    # ---- R64/R65: the auto-skill charge/cadence arithmetic. The probe can only be read in a live battle,
    # so the executable half is these conversions -- and each mutation removes one of the things the round
    # claims: that the charge must be DIVIDED by the measured rate before it can be compared with the
    # master's own numbers, that a counter which ran BACKWARDS is a reset and not a small positive rate,
    # and that the median must not be dragged onto IntervalSeconds' own "no interval" sentinel.
    dict(name="autoskill-charge-forgets-the-clock", file="Policy/AutoSkillCadencePolicy.cs",
         find="		double v = units / unitsPerSecond;",
         repl="		double v = units;",
         expect="policy/autoskill-cadence/the-measured-240-unit-charge-is-8-game-seconds"),
    dict(name="autoskill-rate-clamps-a-backwards-counter", file="Policy/AutoSkillCadencePolicy.cs",
         find="		if (double.IsNaN(v) || double.IsInfinity(v)) return 0.0;\n		return v;\n	}\n\n	/// <summary>\n	/// How many seconds a charge of `units`",
         repl="		if (double.IsNaN(v) || double.IsInfinity(v)) return 0.0;\n		return (v < 0.0) ? 0.0 : v;\n	}\n\n	/// <summary>\n	/// How many seconds a charge of `units`",
         expect="policy/autoskill-cadence/a-counter-that-ran-backwards-keeps-its-sign"),
    dict(name="autoskill-median-keeps-the-sentinel", file="Policy/AutoSkillCadencePolicy.cs",
         find="			if (double.IsNaN(v) || v <= 0.0) continue;",
         repl="			if (double.IsNaN(v)) continue;",
         expect="policy/autoskill-cadence/a-duplicate-record-does-not-drag-the-median"),
    dict(name="autoskill-median-sorts-the-callers-array", file="Policy/AutoSkillCadencePolicy.cs",
         find="		double[] copy = new double[values.Length];",
         repl="		double[] copy = values;",
         expect="policy/autoskill-cadence/the-median-does-not-reorder-the-callers-array"),
    # ---- R66: the 技能时间表. The probe and the overlay's row plumbing need the IL2CPP/Unity surface and
    # are NOT in the behaviour suite's compile list (see REFACTOR-BATCH-R66 section 5), so what these
    # mutations guard is the executable half: the fold (R69: the skill's own cooldown), the battle-clock
    # axis, the deterministic order, the median, and every marker that keeps the table from being a silent
    # truncation.
    # R69 re-anchored this one: the fold threshold is no longer the constant. Making FoldSeconds ignore the
    # cooldown restores EXACTLY the shipped R66/R67 defect (one activation published as several, which is
    # how a 99-second skill read as `med=4.97s`).
    dict(name="skilltimeline-fold-ignores-the-cooldown", file="Policy/SkillTimelinePolicy.cs",
         find="\t\tif (double.IsNaN(cool) || double.IsInfinity(cool) || cool < MergeSeconds) return MergeSeconds;\n\t\treturn cool;",
         repl="\t\treturn MergeSeconds;",
         expect="policy/skill-timeline/calls-inside-one-cooldown-are-one-activation"),
    dict(name="skilltimeline-a-double-report-is-listed-twice", file="Policy/SkillTimelinePolicy.cs",
         find="\tinternal const double MergeSeconds = 0.25;",
         repl="\tinternal const double MergeSeconds = 0.05;",
         expect="policy/skill-timeline/a-double-report-is-one-stamp"),
    # R69: the threshold must travel with the stamp that STARTED the cluster; reading it from the incoming
    # row lets a later call re-open a cluster that is still inside the first call's cooldown.
    dict(name="skilltimeline-fold-reads-the-incoming-row", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tif (n > 0 && (e.Active - g.Stamps[n - 1]) < g.StampFold[n - 1])",
         repl="\t\t\tif (n > 0 && (e.Active - g.Stamps[n - 1]) < FoldSeconds(e))",
         expect="policy/skill-timeline/the-fold-follows-the-stamp-that-started-the-cluster"),
    # R69: an unreadable cooldown must degrade to the FLOOR, not to "fold nothing" and not to NaN.
    dict(name="skilltimeline-nan-cooldown-folds-nothing", file="Policy/SkillTimelinePolicy.cs",
         find="\t\tif (double.IsNaN(cool) || double.IsInfinity(cool) || cool < MergeSeconds) return MergeSeconds;",
         repl="\t\tif (double.IsNaN(cool)) return 0.0;\n\t\tif (double.IsInfinity(cool) || cool < MergeSeconds) return MergeSeconds;",
         expect="policy/skill-timeline/a-nan-cooldown-falls-back-to-the-floor"),
    # R69 re-anchored: the comparer is a named method now (`CompareGroups`), two tabs in, because
    # `ApplyAttempts` has to sort with the same order.
    dict(name="skilltimeline-rows-lose-their-order", file="Policy/SkillTimelinePolicy.cs",
         find="\t\tint c = string.CompareOrdinal(a.Unit, b.Unit);\n\t\tif (c != 0) return c;\n\t\tc = KindRank(a.Type).CompareTo(KindRank(b.Type));\n\t\tif (c != 0) return c;\n\t\treturn string.CompareOrdinal(a.Skill, b.Skill);",
         repl="\t\treturn 0;",
         expect="policy/skill-timeline/groups-are-ordered-by-unit-then-kind"),
    dict(name="skilltimeline-median-drops-the-last-gap", file="Policy/SkillTimelinePolicy.cs",
         find="\t\tfor (int i = 1; i < g.Stamps.Count; i++)",
         repl="\t\tfor (int i = 1; i < g.Stamps.Count - 1; i++)",
         expect="policy/skill-timeline/the-median-gap-of-9-10-11-is-10"),
    dict(name="skilltimeline-keeps-a-nan-clock-row", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tif (double.IsNaN(e.Active) || double.IsInfinity(e.Active)) continue;",
         repl="\t\t\tif (false) continue;",
         expect="policy/skill-timeline/a-nan-clock-is-dropped"),
    dict(name="skilltimeline-keeps-a-row-without-a-unit", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tif (string.IsNullOrEmpty(e.Unit) || string.IsNullOrEmpty(e.Skill)) continue;",
         repl="\t\t\tif (string.IsNullOrEmpty(e.Skill)) continue;",
         expect="policy/skill-timeline/a-row-without-a-unit-is-dropped"),
    dict(name="skilltimeline-over-skill-ranks-last", file="Policy/SkillTimelinePolicy.cs",
         find="\t\tif (type == 2) return 0;",
         repl="\t\tif (type == 2) return 9;",
         expect="policy/skill-timeline/the-over-skill-ranks-first"),
    dict(name="skilltimeline-channels-lose-the-first-seen-order", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tif (!string.IsNullOrEmpty(e.Channel) && !g.Channels.Contains(e.Channel)) g.Channels.Add(e.Channel);",
         repl="\t\t\tif (!string.IsNullOrEmpty(e.Channel) && !g.Channels.Contains(e.Channel)) g.Channels.Insert(0, e.Channel);",
         expect="policy/skill-timeline/a-row-keeps-the-first-seen-channel-first"),
    # R69 re-anchored (R70): the first line no longer prints a `+N`, so this now shortens the first line's
    # stamp field by one -- which silently pushes a stamp onto a continuation line.
    dict(name="skilltimeline-first-line-prints-one-less-stamp", file="Ui/SkillTimelineText.cs",
         find="\t\tint firstShown = (n < MaxStamps) ? n : MaxStamps;",
         repl="\t\tint firstShown = (n < MaxStamps) ? n : MaxStamps - 1;",
         expect="ui/skill-timeline-text/the-first-line-prints-the-first-nine-stamps"),
    # R67: the burst mark is `并N条M格` now (R66's `x(N+1)` read as "N in one cell" and was false for 3 of
    # the 5 marked rows in the first live battle); the anchor moved with it.
    dict(name="skilltimeline-burst-marker-hides-its-count", file="Ui/SkillTimelineText.cs",
         find="\t\tif (g.Merged > 0)\n",
         repl="\t\tif (false)\n",
         expect="ui/skill-timeline-text/a-row-marks-a-folded-burst"),
    dict(name="skilltimeline-multiplicity-not-counted", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\t\tg.Multiplicity[n - 1]++;",
         repl="\t\t\t\t;",
         expect="policy/skill-timeline/each-cell-keeps-its-own-multiplicity"),
    dict(name="skilltimeline-burst-cells-count-rows-not-cells", file="Ui/SkillTimelineText.cs",
         find="\t\t\t\t.Append(g.BurstCells.ToString(CultureInfo.InvariantCulture)).Append(\"\u683c \");",
         repl="\t\t\t\t.Append((g.Merged + 1).ToString(CultureInfo.InvariantCulture)).Append(\"\u683c \");",
         expect="ui/skill-timeline-text/two-folds-in-two-cells-print-both-numbers"),
    dict(name="skilltimeline-stamp-cell-back-to-five-columns", file="Ui/SkillTimelineText.cs",
         find="\tinternal const int StampW = 6;",
         repl="\tinternal const int StampW = 5;",
         expect="ui/skill-timeline-text/three-digit-stamps-never-run-together"),
    dict(name="skilltimeline-skl-rows-counted-as-cmd", file="Ui/SkillTimelineText.cs",
         find="\t\t\t\tif (e.Channel == SkillTimelineEvent.ChannelSkillCommand) skl++;",
         repl="\t\t\t\tif (false) skl++;",
         expect="ui/skill-timeline-text/skl-rows-are-counted-in-their-own-channel"),
    dict(name="skilltimeline-truncation-hides-the-tail", file="Ui/SkillTimelineText.cs",
         find="\t\tif (groups.Count > shown)",
         repl="\t\tif (false)",
         expect="ui/skill-timeline-text/the-truncated-tail-is-reported"),
    # R69: the 奥义/特殊 warning now watches the ONE live channel (`skl`); the R66/R67 pair of mutations that
    # leaned on the deleted `rec` channel became these two.
    dict(name="skilltimeline-skill-warning-always-on", file="Ui/SkillTimelineText.cs",
         find="\t\tif (skl == 0)",
         repl="\t\tif (skl >= 0)",
         expect="ui/skill-timeline-text/a-skill-command-channel-with-rows-does-not-warn"),
    # R69: an attempt-only page must NOT claim that nothing was observed -- that is the difference between
    # "the skill never fired" and "the probe saw nothing", and it is the case the new attempt rows exist for.
    dict(name="skilltimeline-attempt-only-page-claims-nothing-happened", file="Ui/SkillTimelineText.cs",
         find="\t\tif (cmd + skl + tries == 0)",
         repl="\t\tif (cmd + skl == 0)",
         expect="ui/skill-timeline-text/an-attempt-only-page-does-not-claim-nothing-was-observed"),
    # R69: the four new text/policy behaviours of this round.
    dict(name="skilltimeline-tail-drops-the-attempt-count", file="Ui/SkillTimelineText.cs",
         find="\t\tif (g.Attempts > 0)\n",
         repl="\t\tif (false)\n",
         expect="ui/skill-timeline-text/an-attempt-count-is-printed-on-its-own-row"),
    dict(name="skilltimeline-summary-hides-the-attempts", file="Ui/SkillTimelineText.cs",
         find="+ \" 条发动 + 试触发 \"\n\t\t\t+ tries.ToString(CultureInfo.InvariantCulture) + \" 条(未计入) -> \"",
         repl="+ \" 条发动 -> \"",
         expect="ui/skill-timeline-text/the-summary-line-counts-the-attempts"),
    dict(name="skilltimeline-tail-width-shrunk-back", file="Ui/SkillTimelineText.cs",
         find="\tinternal const int TailW = 33;",
         repl="\tinternal const int TailW = 25;",
         expect="ui/skill-timeline-text/the-line-width-is-pinned"),
    dict(name="skilltimeline-attempts-not-summed-onto-the-row", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tg.Attempts += a.Count;",
         repl="\t\t\tg.Attempts = a.Count;",
         expect="policy/skill-attempts/attempts-are-summed-onto-the-row"),
    dict(name="skilltimeline-attempt-rows-keep-the-arrival-order", file="Policy/SkillTimelinePolicy.cs",
         find="\t\tif (added) groups.Sort(CompareGroups);",
         repl="\t\tif (false) groups.Sort(CompareGroups);",
         expect="policy/skill-attempts/attempt-rows-are-inserted-in-the-tables-order"),
    dict(name="skilltimeline-attempt-zero-count-opens-a-row", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tif (a == null || a.Count <= 0) continue;",
         repl="\t\t\tif (a == null || a.Count < 0) continue;",
         expect="policy/skill-attempts/a-malformed-attempt-tally-adds-no-row"),
    # R69: the verdict itself. Charging is the state of a call that did NOT execute the skill, so treating it
    # as an activation restores the exact defect the user's screenshot exposed.
    dict(name="skillactivation-charge-counts-as-an-activation", file="Policy/SkillActivationPolicy.cs",
         find="\t\treturn string.Equals(status, StatusUsing, System.StringComparison.Ordinal);",
         repl="\t\treturn string.Equals(status, StatusUsing, System.StringComparison.Ordinal)\n\t\t\t|| string.Equals(status, StatusCharge, System.StringComparison.Ordinal);",
         expect="policy/skill-activation/charge-is-not-an-activation"),
    dict(name="skillactivation-unknown-status-fails-open", file="Policy/SkillActivationPolicy.cs",
         find="\t\treturn string.Equals(status, StatusUsing, System.StringComparison.Ordinal);",
         repl="\t\treturn status != null;",
         expect="policy/skill-activation/an-unknown-status-is-neither"),
    # ---- R70: whose skills are on the page, and a row that grows downwards ----
    # The user's report was that the enemy's skills were on a page titled 我方; only the `skl` route applied
    # the team test, so this mutation re-creates the leak at the one place all three routes now share.
    dict(name="skillside-enemy-counts-as-ours", file="Policy/SkillSidePolicy.cs",
         find="\t\treturn team == OurTeam;",
         repl="\t\treturn team >= OurTeam;",
         expect="policy/skill-side/team-two-is-not-ours"),
    dict(name="skilltimeline-continuation-carries-one-less-stamp", file="Ui/SkillTimelineText.cs",
         find="\t\tget { return (LineWidth - Indent) / StampW; }",
         repl="\t\tget { return (LineWidth - Indent) / StampW - 1; }",
         expect="ui/skill-timeline-text/a-continuation-line-carries-fourteen-stamps"),
    dict(name="skilltimeline-row-takes-unbounded-lines", file="Ui/SkillTimelineText.cs",
         find="\tinternal const int MaxStampLines = 3;",
         repl="\tinternal const int MaxStampLines = 99;",
         expect="ui/skill-timeline-text/a-row-may-take-three-continuation-lines"),
    # The R66/R67 defect, re-created: the wrap stops stating what it dropped.
    dict(name="skilltimeline-wrap-hides-what-it-dropped", file="Ui/SkillTimelineText.cs",
         find="\t\t\t\tif (lastAllowed) { take = cap - 1; overflow = true; }",
         repl="\t\t\t\tif (lastAllowed) { take = cap; overflow = false; }",
         expect="ui/skill-timeline-text/the-fifty-second-stamp-is-reported-as-plus-two"),
    dict(name="skilltimeline-continuation-misaligned", file="Ui/SkillTimelineText.cs",
         find="\t\t\tcsb.Append(' ', Indent);",
         repl="\t\t\tcsb.Append(\"  \");",
         expect="ui/skill-timeline-text/a-continuation-line-starts-under-the-stamp-column"),
    dict(name="skilltimeline-channel-line-hides-the-foreign-drops", file="Ui/SkillTimelineText.cs",
         find="\t\tif (foreignDropped > 0)",
         repl="\t\tif (false)",
         expect="ui/skill-timeline-text/the-channel-line-reports-the-non-ally-drops"),
    # ---- R71: the battle clock's ORIGIN (the ~0.9 s the plugin used to lose at the start of a battle) ----
    dict(name="clockcalib-lag-has-the-wrong-sign", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tlag = (firstCoolFrames - waitFrames) / unitsPerSecond - activeSeconds;",
         repl="\t\tlag = (waitFrames - firstCoolFrames) / unitsPerSecond - activeSeconds;",
         expect="policy/battle-clock-calibration/a-first-charge-slot-measures-the-lag"),
    dict(name="clockcalib-accepts-an-impossible-counter", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tif (waitFrames < 0 || waitFrames > firstCoolFrames) return LagReason.WaitOutOfRange;",
         repl="\t\tif (waitFrames < 0) return LagReason.WaitOutOfRange;",
         expect="policy/battle-clock-calibration/a-counter-above-its-first-charge-is-refused"),
    dict(name="clockcalib-keeps-out-of-range-samples", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\t\tif (v < -MaxAheadSeconds || v > MaxLagSeconds) continue;",
         repl="\t\t\tif (false) continue;",
         expect="policy/battle-clock-calibration/samples-beyond-the-max-lag-are-dropped-before-the-median"),
    dict(name="clockcalib-accepts-a-single-sample", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\tinternal const int MinSamples = 2;",
         repl="\tinternal const int MinSamples = 1;",
         expect="policy/battle-clock-calibration/one-sample-is-not-enough"),
    dict(name="clockcalib-rebases-after-an-event", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tif (eventsRecorded != 0) return false;",
         repl="\t\tif (false) return false;",
         expect="policy/battle-clock-calibration/the-shift-is-refused-after-an-event"),
    dict(name="clockcalib-rebases-outside-the-window", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tif (double.IsNaN(activeSeconds) || activeSeconds < 0.0 || activeSeconds > WindowSeconds) return false;\n\t\tif (double.IsNaN(lag)) return false;",
         repl="\t\tif (double.IsNaN(activeSeconds) || activeSeconds < 0.0 || activeSeconds > 100.0) return false;\n\t\tif (double.IsNaN(lag)) return false;",
         expect="policy/battle-clock-calibration/the-shift-is-refused-outside-the-window"),
    dict(name="clockcalib-shifts-by-a-sub-noise-lag", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\treturn (med >= MinLagSeconds) ? med : 0.0;",
         repl="\t\treturn med;",
         expect="policy/battle-clock-calibration/a-sub-noise-lag-is-not-a-shift"),
    # ---- R74: the calibration got its UNITS and its REASONS back ----
    # R71/R72 read `Skill.FirstCoolTime` (SECONDS) and compared it with the counter (UNITS), so every slot was
    # refused in every frame and the shift was never applied once. These mutations keep that defect and every
    # other refusal shape from coming back silently.
    dict(name="clockcalib-ignores-the-frame-field", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tif (firstCoolTimeFrame > 0) return firstCoolTimeFrame;",
         repl="\t\tif (false) return firstCoolTimeFrame;",
         expect="policy/battle-clock-calibration/the-frame-field-wins-over-the-seconds-property"),
    dict(name="clockcalib-truncates-the-fallback", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\treturn (int)(frames + 0.5);",
         repl="\t\treturn (int)frames;",
         expect="policy/battle-clock-calibration/the-fallback-rounds-to-the-nearest-unit"),
    dict(name="clockcalib-fallback-route-not-reported", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tusedFallback = true;",
         repl="\t\tusedFallback = false;",
         expect="policy/battle-clock-calibration/the-seconds-property-is-only-a-fallback"),
    dict(name="clockcalib-missing-first-charge-is-usable", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tif (firstCoolFrames <= 0) return LagReason.NoFirstCool;",
         repl="\t\tif (firstCoolFrames <= 0) return LagReason.Usable;",
         expect="policy/battle-clock-calibration/the-reason-of-a-missing-first-charge"),
    dict(name="clockcalib-names-the-units-refusal-window", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tif (unitsPerSecond <= 1.0) return LagReason.BadUnits;",
         repl="\t\tif (unitsPerSecond <= 1.0) return LagReason.OutOfWindow;",
         expect="policy/battle-clock-calibration/the-reason-of-unknown-units"),
    # ---- R74: the line that replaced the structurally-useless `samples=0` ----
    dict(name="clocklagdiag-files-a-reason-wrongly", file="Policy/ClockLagDiagnostics.cs",
         find="\t\t\tcase BattleClockCalibrationPolicy.LagReason.WaitOutOfRange: RejWaitOutOfRange++; break;",
         repl="\t\t\tcase BattleClockCalibrationPolicy.LagReason.WaitOutOfRange: RejNoFirstCool++; break;",
         expect="policy/clock-lag-diagnostics/a-filled-report-pins-every-bucket"),
    dict(name="clocklagdiag-hides-an-unreadable-reading", file="Policy/ClockLagDiagnostics.cs",
         find="\t\treturn (v == int.MinValue) ? \"?\" : v.ToString(CultureInfo.InvariantCulture);",
         repl="\t\treturn v.ToString(CultureInfo.InvariantCulture);",
         expect="policy/clock-lag-diagnostics/an-unreadable-reading-prints-as-a-question-mark"),
    dict(name="clocklagdiag-clear-keeps-the-triple", file="Policy/ClockLagDiagnostics.cs",
         find="\t\tHasFirstTriple = false;",
         repl="\t\t// HasFirstTriple = false;",
         expect="policy/clock-lag-diagnostics/clear-drops-the-stored-triple"),
    dict(name="skilltimeline-origin-line-hidden", file="Ui/SkillTimelineText.cs",
         find="\t\tif (clockOriginShift > 0.0)\n",
         repl="\t\tif (false)\n",
         expect="ui/skill-timeline-text/the-page-states-the-shifted-origin"),
    # R70 re-anchored: the row style is a local now (`GroupLines` builds the first line and the
    # continuations, which must share it), so the mutation makes every row the ordinary (non-highlighted)
    # style -- the 奥义 row loses the "look here" colour.
    dict(name="skilltimeline-over-row-loses-its-highlight", file="Ui/SkillTimelineText.cs",
         find="\t\t\t: TimelineLineStyle.Header;",
         repl="\t\t\t: TimelineLineStyle.Row;",
         expect="ui/skill-timeline-text/an-over-skill-row-is-highlighted"),
    dict(name="skilltimeline-channel-line-drops-its-label", file="Ui/SkillTimelineText.cs",
         find="\t\t\t+ \" \u6761 / skl(\u5965\u4e49\u7279\u6b8a\u547d\u4ee4) \" + skl.ToString(CultureInfo.InvariantCulture)",
         repl="\t\t\t+ \" \u6761 / skl \" + skl.ToString(CultureInfo.InvariantCulture)",
         expect="ui/skill-timeline-text/the-channel-line-names-the-two-live-channels"),
    # ---- R72: the HOLD that makes R71's origin shift land ----
    # The user's report was "the activation times are still earlier than the initial cooldown, nothing
    # changed": the shift was refused because the game stamps its opening damage before the probe can read
    # the auto-skill counters. These mutations break the pieces that make the held event come out on the
    # corrected axis. (The frame ORDER -- the attempt at session creation -- is facade code that this suite
    # cannot compile; its evidence is the [CLOCK] line of the next battle and the acceptance run.)
    dict(name="clockhold-holds-after-the-decision", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\tif (originDecided) return false;\n\t\tif (heldCount < 0) return false;",
         repl="\t\tif (heldCount < 0) return false;",
         expect="policy/clock-origin-hold/a-decided-origin-holds-nothing"),
    dict(name="clockhold-holds-past-the-cap", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\treturn heldCount < MaxHeld;",
         repl="\t\treturn true;",
         expect="policy/clock-origin-hold/the-cap-stops-the-hold"),
    dict(name="clockhold-never-reports-an-overflow", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\treturn heldCount >= MaxHeld;",
         repl="\t\treturn false;",
         expect="policy/clock-origin-hold/a-full-hold-is-an-overflow"),
    dict(name="clockhold-replays-without-the-lag", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\tif (double.IsNaN(lag) || lag < 0.0) lag = 0.0;\n\t\treturn arrivalSeconds + lag;",
         repl="\t\treturn arrivalSeconds;",
         expect="policy/clock-origin-hold/a-held-event-replays-at-arrival-plus-the-lag"),
    dict(name="clockhold-rounds-the-second-bucket", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\treturn (int)seconds;",
         repl="\t\treturn (int)System.Math.Round(seconds);",
         expect="policy/clock-origin-hold/a-fraction-truncates-down"),
    dict(name="clockhold-accepts-a-negative-clock", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\tif (double.IsNaN(seconds) || seconds < 0.0) return -1;",
         repl="\t\tif (double.IsNaN(seconds)) return -1;",
         expect="policy/clock-origin-hold/a-negative-clock-has-no-bucket"),
    dict(name="clockhold-shifts-by-double-the-lag", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\treturn stamp + lag;",
         repl="\t\treturn stamp + lag + lag;",
         expect="policy/clock-origin-hold/a-stamp-moves-by-the-decided-lag"),
    dict(name="clockhold-shifts-by-a-negative-lag", file="Policy/ClockOriginHoldPolicy.cs",
         find="\t\tif (double.IsNaN(lag) || lag <= 0.0) return stamp;",
         repl="\t\tif (double.IsNaN(lag)) return stamp;",
         expect="policy/clock-origin-hold/a-negative-lag-moves-nothing"),
    dict(name="clockorigin-forgets-the-no-pause-clock", file="Model/BattleSession.cs",
         find="\t\tActiveSeconds += lag;\n\t\tCombatSeconds += lag;",
         repl="\t\tActiveSeconds += lag;",
         expect="runtime/clock-origin/and-the-no-pause-clock"),
    dict(name="clockorigin-forgets-the-pending-damage-figures", file="Model/BattleSession.cs",
         find="\t\t\tif (h != null) h.T = ClockOriginHoldPolicy.Shift(h.T, lag);",
         repl="\t\t\tif (h != null) { }",
         expect="runtime/clock-origin/and-the-pending-damage-figure-moves-with-it"),
    dict(name="clockorigin-invents-silence", file="Model/BattleSession.cs",
         find="\t\tif (LastEventCombat >= 0.0) LastEventCombat += lag;",
         repl="\t\tif (false) LastEventCombat += lag;",
         expect="runtime/clock-origin/a-shift-does-not-invent-silence"),
    dict(name="clockhold-survives-a-new-battle", file="Runtime/BattleRuntimeCounters.cs",
         find="\t\tOriginHeld.Clear();\n\t\tOriginHoldOverflowed = false;",
         repl="\t\tOriginHoldOverflowed = false;",
         expect="runtime/clock-origin-counter/a-new-battle-starts-with-an-empty-hold"),
    dict(name="clockhold-survives-f9", file="Runtime/BattleRuntimeCounters.cs",
         find="\t\tEventCount = 0;\n\t\tOriginHeld.Clear();\n\t}",
         repl="\t\tEventCount = 0;\n\t}",
         expect="runtime/clock-origin-counter/f9-drops-the-held-events"),
    dict(name="clockcalib-rebases-after-a-hold-overflow", file="Policy/BattleClockCalibrationPolicy.cs",
         find="\t\tif (holdOverflowed) return false;",
         repl="\t\tif (false) return false;",
         expect="policy/battle-clock-calibration/a-hold-overflow-refuses-the-shift"),
    # ---- R76: the OVERSIZED hit, judged from the measured law `res == max(0, nominal - lifeBefore)`.
    # The two ways this can silently go wrong are (a) the LIFE READING losing its veto, so a hit that landed in
    # full is filed as a withholding again -- which is exactly what R75's `Masked` bucket did to 790 rows -- and
    # (b) the oversized split being published without the victim's own life movement vouching for it. The
    # remaining mutations attack the two refusals that are supposed to stay apart, and the carrier readings
    # being consulted on hits the law already explains.
    # The R75 REGRESSION itself: a hit whose life moved by the WHOLE nominal -- i.e. one that landed in full --
    # filed as a withholding. This is the exact failure the measured law replaced.
    dict(name="absorb-full-application-called-withholding", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\tif (drop == o.Nominal) return AbsorbVerdict.None;",
         repl="\t\tif (drop == o.Nominal) return AbsorbVerdict.WithheldNoReturn;",
         expect="policy/absorb-classify/a-hit-that-landed-in-full-is-not-withheld"),
    dict(name="absorb-fixed-pool-called-corroborated", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tif (lifeDrop == 0) return AbsorbVerdict.OversizedPool;",
         repl="\t\t\tif (lifeDrop == 0) return AbsorbVerdict.Oversized;",
         expect="policy/absorb-classify/an-oversized-hit-on-a-fixed-pool-is-labelled-separately"),
    dict(name="absorb-oversized-unreadable-life-called-corroborated", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tif (!o.LifeReadable) return AbsorbVerdict.OversizedUnreadable;",
         repl="\t\t\tif (!o.LifeReadable) return AbsorbVerdict.Oversized;",
         expect="policy/absorb-classify/an-oversized-hit-with-an-unreadable-life-is-not-corroborated"),
    dict(name="absorb-unreadable-life-called-none", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\tif (!o.LifeReadable) return AbsorbVerdict.LifeUnreadable;",
         repl="\t\tif (!o.LifeReadable) return AbsorbVerdict.None;",
         expect="policy/absorb-classify/an-unreadable-life-is-not-a-withheld-hit"),
    dict(name="absorb-oversized-sums-cover-only-the-corroborated", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tOversizedLandedTotal += o.Landed();",
         repl="\t\t\tif (v == AbsorbVerdict.Oversized) OversizedLandedTotal += o.Landed();",
         expect="policy/absorb-classify/the-oversized-sums-cover-every-oversized-bucket"),
    dict(name="absorb-first-quad-keeps-the-last-not-the-first", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tif (!HasFirst)",
         repl="\t\t\tif (true)",
         expect="policy/absorb-classify/the-first-quad-is-the-first-oversized-hit"),
    dict(name="absorb-key-rows-share-the-ordinary-cap", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tif (KeyRows >= maxKeyRows) { KeyDropped++; return false; }",
         repl="\t\t\tif (Rows >= maxRows) { KeyDropped++; return false; }",
         expect="policy/absorb-classify/a-key-row-is-written-past-the-ordinary-cap"),
    dict(name="absorb-takeover-outranks-fixed-damage", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\tif (o.FixedDamageSeen) return AbsorbVerdict.FixedDamage;\n\t\tif (o.TakeOverSeen) return AbsorbVerdict.TakeOver;",
         repl="\t\tif (o.TakeOverSeen) return AbsorbVerdict.TakeOver;\n\t\tif (o.FixedDamageSeen) return AbsorbVerdict.FixedDamage;",
         expect="policy/absorb-classify/a-fixed-damage-reading-outranks-a-takeover"),
    dict(name="absorb-invents-a-barrier-when-unreadable", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tif (!o.BarrierReadable)\n\t\t\t{\n\t\t\t\treturn AbsorbVerdict.Unreadable;\n\t\t\t}",
         repl="\t\t\tif (!o.BarrierReadable)\n\t\t\t{\n\t\t\t\treturn AbsorbVerdict.Barrier;\n\t\t\t}",
         expect="policy/absorb-classify/an-active-barrier-that-could-not-be-read-is-not-a-carrier"),
    dict(name="absorb-names-the-pool-as-a-barrier", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tif (moved > 0L) return AbsorbVerdict.BarrierShort;",
         repl="\t\t\tif (moved > 0L) return AbsorbVerdict.Barrier;",
         expect="policy/absorb-classify/a-barrier-that-moved-by-less-is-a-pool"),
    dict(name="absorb-ignores-the-barrier-polarity", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tif (moved < 0L) moved = -moved;",
         repl="\t\t\tif (false && moved < 0L) moved = -moved;",
         expect="policy/absorb-classify/the-barrier-lifes-polarity-does-not-decide-the-verdict"),
    dict(name="absorb-only-oversized-counts-as-key", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tcase AbsorbVerdict.OversizedPool:\n\t\t\tcase AbsorbVerdict.OversizedPartial:",
         repl="\t\t\tcase AbsorbVerdict.None:\n\t\t\tcase AbsorbVerdict.OversizedPartial:",
         expect="policy/absorb-classify/only-the-oversized-and-carrier-verdicts-are-key"),
    # ---- R77: the two REPORT-LAYER defects the first 1.7.26 battle exposed. Neither changes a judgement or a
    # published number; both make the `[ABSPROBE] sum` line lie about itself. (a) `ovz=<count>/<amounts>` took
    # the count from the corroborated bucket and the amounts from all four oversized buckets, so a battle with
    # no corroborated hit printed a count of ZERO beside 6,500,000. (b) `None` had no counter at all, so 5,489
    # calls against 5,470 counted buckets left 19 calls readable only by subtraction. The mutations below
    # re-introduce each defect, and one more that lets a `None` the life reading never measured be counted as a
    # whole application.
    # (a-i) the defect at its SOURCE: the corroborated triple's AMOUNTS take in all four oversized buckets
    # while its COUNT keeps counting only the corroborated one -- exactly the shape R76 printed, where a count
    # of zero sat beside 6,500,000.
    dict(name="absorb-ovz-triple-amounts-cover-every-bucket", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tOversizedAll++;\n\t\t\tOversizedLandedTotal += o.Landed();\n\t\t\tOversizedOverflowTotal += o.Overflow();",
         repl="\t\t\tOversizedAll++;\n\t\t\tOversizedLandedTotal += o.Landed();\n\t\t\tOversizedOverflowTotal += o.Overflow();\n\t\t\tOversizedLanded += o.Landed();\n\t\t\tOversizedOverflow += o.Overflow();",
         expect="policy/absorb-classify/the-oversized-triple-covers-only-the-corroborated-bucket"),
    # (a-ii) the same defect at the RENDERER: print the all-bucket totals beside the corroborated count. A
    # rendering swap is caught by the case that pins the whole line, which is why that case still exists.
    dict(name="absorb-ovz-triple-rendered-from-the-all-buckets", file="Policy/AbsorbClassifyPolicy.cs",
         find=".Append('/').Append(OversizedLanded.ToString(CultureInfo.InvariantCulture))",
         repl=".Append('/').Append(OversizedLandedTotal.ToString(CultureInfo.InvariantCulture))",
         expect="policy/absorb-classify/a-filled-report-pins-every-bucket"),
    dict(name="absorb-none-bucket-not-counted", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\tcase AbsorbVerdict.None:\n\t\t\t\tNone++;\n\t\t\t\tif (IsMeasuredFullApplication(o)) FullLanded++;\n\t\t\t\tbreak;",
         repl="\t\t\tcase AbsorbVerdict.None:\n\t\t\t\tif (IsMeasuredFullApplication(o)) FullLanded++;\n\t\t\t\tbreak;",
         expect="policy/absorb-classify/every-call-lands-in-exactly-one-bucket"),
    dict(name="absorb-every-none-counts-as-a-whole-application", file="Policy/AbsorbClassifyPolicy.cs",
         find="\t\t\t\tif (IsMeasuredFullApplication(o)) FullLanded++;",
         repl="\t\t\t\tFullLanded++;",
         expect="policy/absorb-classify/only-the-measured-whole-application-counts-as-full"),
    # ---- R78: the WORDS. This round moved no number, so the only thing a mutation can break here is a
    # sentence -- and a sentence that mislabels a quantity is precisely the defect R78 fixes. One mutation per
    # defect: the game's own value called "实际伤害" again, the printed residual read from the overflow (the
    # ×0.242 "mechanism" no game rule has), the mutual exclusion that hid the ×1.5 crit on exactly the rows
    # whose nominal exceeded the remaining Life, the old word 被吸收 leaking onto a shape whose numbers do not
    # support it, a deciding verdict silently losing its sentence, and a note quoting the wrong quantity.
    dict(name="wording-normal-hit-called-actual-damage", file="Policy/AbsorbWording.cs",
         find='if (absorbed <= 0) return " · 游戏口径 " + N(published);',
         repl='if (absorbed <= 0) return " · 实际伤害 " + N(published);',
         expect="policy/absorb-wording/a-hit-with-no-overflow-is-named-as-the-game-value"),
    dict(name="wording-residual-read-from-the-overflow", file="Policy/AbsorbWording.cs",
         find="\t\treturn (long)published + absorbed;",
         repl="\t\treturn (long)published;",
         expect="policy/absorb-wording/an-oversized-crit-row-prints-the-split-and-the-crit-together"),
    dict(name="wording-residual-hidden-on-an-oversized-row", file="Policy/AbsorbWording.cs",
         find='\t\tif (theory <= 0) return "";',
         repl='\t\tif (theory <= 0 || absorbed > 0) return "";',
         expect="policy/absorb-wording/an-oversized-crit-row-prints-the-split-and-the-crit-together"),
    dict(name="wording-old-word-leaks-onto-a-pool", file="Policy/AbsorbWording.cs",
         find='非吸收。";',
         repl='即被吸收。";',
         expect="policy/absorb-wording/the-old-word-is-used-by-exactly-one-shape"),
    dict(name="wording-pool-loses-its-sentence", file="Policy/AbsorbWording.cs",
         find='\t\tstring head = "verdict=" + AbsorbClassifyPolicy.Name(v) + " ⇒ ";',
         repl='\t\tif (v == AbsorbVerdict.OversizedPool) return null;\n\t\tstring head = "verdict=" + AbsorbClassifyPolicy.Name(v) + " ⇒ ";',
         expect="policy/absorb-wording/every-decided-verdict-gets-a-note"),
    dict(name="wording-oversized-note-quotes-the-nominal", file="Policy/AbsorbWording.cs",
         find='一致;" + N(o.Overflow())',
         repl='一致;" + N(o.Nominal)',
         expect="policy/absorb-wording/an-oversized-note-quotes-the-life-drop-it-was-checked-against"),
    # ---- R79: the INCOMING split (per victim instead of per attacker). It publishes no amount the session had
    # not already recorded, so the thing to break is the PARTITION: a dimension that stops summing to the
    # victim's nominal, the two amounts that deliberately belong to no attacker bucket (same-team damage and
    # hits whose attacker could not be resolved -- dropping them would silently shrink 受击), the first-write
    # rule of the position snapshot, the marker that says which rows were resolved by the fallback, and the
    # page that carries all of it (its geometry and the one sentence that keeps 超出 out of 被吸收).
    dict(name="taken-residual-drops-the-published", file="Policy/TakenBreakdownPolicy.cs",
         find="\t\ta.Residual = a.Nominal - a.Taken;",
         repl="\t\ta.Residual = a.Nominal;",
         expect="policy/taken-breakdown/the-residual-is-nominal-minus-published"),
    # R80 removed the 64-bucket fold outright, so the folding control and the victim-cap control that stood
    # beside it have no target left. What replaced them is the per-victim bucket INDEX (the thing that makes
    # an uncapped list affordable at all) and the page's own promise that no victim is withheld.
    dict(name="taken-bucket-index-never-reuses-a-bucket", file="Policy/TakenBreakdownPolicy.cs",
         find="\t\tif (!index.TryGetValue(key, out at))",
         repl="\t\tif (true)",
         expect="policy/taken-breakdown/a-repeated-key-still-merges-into-one-bucket"),
    dict(name="taken-friendly-damage-credited-to-the-attacker", file="Policy/TakenBreakdownPolicy.cs",
         find="\t\tif (h.Friendly)\n\t\t{",
         repl="\t\tif (false)\n\t\t{",
         expect="policy/taken-breakdown/friendly-damage-is-its-own-total"),
    dict(name="taken-unknown-attacker-credited-to-key-zero", file="Policy/TakenBreakdownPolicy.cs",
         find="\t\telse if (AttackerUnknown(h))",
         repl="\t\telse if (false)",
         expect="policy/taken-breakdown/an-unknown-attacker-is-counted-as-unknown"),
    dict(name="taken-later-unreadable-position-overwrites", file="Policy/TakenBreakdownPolicy.cs",
         find="\t\tif (h.Position != 0) a.Position = h.Position;",
         repl="\t\ta.Position = h.Position;",
         expect="policy/taken-breakdown/a-later-unreadable-position-keeps-the-first-read"),
    dict(name="taken-quality-marker-loses-its-word", file="Policy/TakenBreakdownPolicy.cs",
         find='b.Quality = b.AuthoritativeHits >= b.Hits ? "" : "近似 " + b.AuthoritativeHits + "/" + b.Hits;',
         repl='b.Quality = b.AuthoritativeHits >= b.Hits ? "" : "" + b.AuthoritativeHits + "/" + b.Hits;',
         expect="policy/taken-breakdown/a-best-effort-attacker-bucket-says-so"),
    dict(name="taken-every-hit-claims-an-exact-match", file="Policy/TakenBreakdownPolicy.cs",
         find="\t\tbool record = h.HitMatch == 1;",
         repl="\t\tbool record = true;",
         expect="policy/taken-breakdown/a-label-without-a-value-exact-record-is-marked"),
    dict(name="taken-page-drops-the-denial", file="Ui/TakenPageText.cs",
         find=",不是被吸收\"",
         repl=",即被吸收\"",
         expect="ui/taken-page/and-that-one-mention-is-the-denial"),
    dict(name="taken-page-vanguard-filter-always-off", file="Ui/TakenPageText.cs",
         find="\t\t\tif (!vanguardOnly || a.Position == 1) mine.Add(a);",
         repl="\t\t\tif (true) mine.Add(a);",
         expect="ui/taken-page/the-victim-list-follows-the-front-filter"),
    dict(name="taken-page-row-widens-by-one", file="Ui/TakenColumns.cs",
         find="\tpublic const int T1Position = 8;",
         repl="\tpublic const int T1Position = 9;",
         expect="ui/taken-page/the-victim-row-width-is-pinned"),
    # R84 turned the victim rows into a LIST above a single-character table, so "every victim stays
    # reachable" now lives in the list's own entry loop (the loop this mutation used to land on is now
    # SelectedIndex's key lookup, i.e. a different and much narrower defect).
    dict(name="taken-character-list-drops-the-last-name", file="Ui/TakenPageText.cs",
         find="\t\t\tfor (int i = start; i < end; i++)",
         repl="\t\t\tfor (int i = start; i < end - 1; i++)",
         expect="ui/taken-page/the-character-list-offers-one-entry-per-character"),
    dict(name="taken-sub-header-drops-the-bucket-count", file="Ui/TakenColumns.cs",
         find="return \"  - \" + label + \"  \" + DisplayFormat.Num(count) + \" 项\";",
         repl="return \"  - \" + label;",
         expect="ui/taken-page/the-sub-header-states-the-bucket-count"),
    dict(name="taken-subtable-total-loses-its-sum", file="Ui/TakenPageText.cs",
         find="\t\t\tAdd(lines, TakenColumns.BRow(bk.Name, bk.Amount, bk.Hits, Share(bk.Amount, nominal),\n\t\t\t                             !string.IsNullOrEmpty(bk.Quality)), TakenLineStyle.Row);\n\t\t}\n\t\tAdd(lines, TakenColumns.BTotal(\"合计\", sum, hits), TakenLineStyle.Dim);",
         repl="\t\t\tAdd(lines, TakenColumns.BRow(bk.Name, bk.Amount, bk.Hits, Share(bk.Amount, nominal),\n\t\t\t                             !string.IsNullOrEmpty(bk.Quality)), TakenLineStyle.Row);\n\t\t}\n\t\tAdd(lines, TakenColumns.BTotal(\"合计\", 0, hits), TakenLineStyle.Dim);",
         expect="ui/taken-page/the-attacker-subtable-totals-the-victims-nominal"),
    # R80's export fixes. The first one reproduces R79's defect exactly (a value written without its
    # surrounding quotes), so it proves the new parse-back case would have caught it; the second removes the
    # finished-battle fallback that the whole round exists to add.
    dict(name="taken-export-writes-unquoted-names-again", file="Output/TakenSession.cs",
         find='sb.Append("\\"name\\":\\"").Append(JsonText.Str(a.Name)).Append("\\",");',
         repl='sb.Append("\\"name\\":").Append(JsonText.Str(a.Name)).Append(",");',
         expect="export/taken-section/the-section-parses-as-json"),
    dict(name="taken-finished-battle-window-dropped", file="Output/TakenSession.cs",
         find="\t\tif (s == null && Aggregator.History.Count > 0)",
         repl="\t\tif (false && Aggregator.History.Count > 0)",
         expect="export/taken-section/a-finished-battle-is-still-readable"),
    # ---- R81: the sub-table LABEL rows carry a section tag, which the renderer turns into six different
    # bright colours (R80 removed the folding, so a victim with 300 attackers makes a page hundreds of rows
    # long and the label is its only landmark). Two ways this can rot: the tag never reaches the label row at
    # all -- every section keeps the same grey, i.e. the state the user reported -- or two sections end up
    # with ONE value, which paints two dimensions the same colour.
    dict(name="taken-section-tag-dropped", file="Ui/TakenPageText.cs",
         find="\t\tAdd(lines, TakenColumns.BSubHeader(label, buckets.Count), TakenLineStyle.Dim, block);",
         repl="\t\tAdd(lines, TakenColumns.BSubHeader(label, buckets.Count), TakenLineStyle.Dim);",
         expect="ui/taken-page/the-attacker-label-row-carries-its-section"),
    dict(name="taken-sections-share-one-tag", file="Ui/TakenPageText.cs",
         find="\t\t\tAddBuckets(lines, \"属性(eDamageCalcType)\", a.ByHitType, a.Nominal, TakenBlock.Attr);",
         repl="\t\t\tAddBuckets(lines, \"属性(eDamageCalcType)\", a.ByHitType, a.Nominal, TakenBlock.HitType);",
         expect="ui/taken-page/the-hit-type-label-row-carries-its-section"),
    dict(name="taken-status-label-mis-tagged", file="Ui/TakenPageText.cs",
         find="\t\tAdd(lines, TakenColumns.BSubHeader(\"状态(异常/付与者)\", list.Count), TakenLineStyle.Dim,\n\t\t    TakenBlock.Status);",
         repl="\t\tAdd(lines, TakenColumns.BSubHeader(\"状态(异常/付与者)\", list.Count), TakenLineStyle.Dim,\n\t\t    TakenBlock.Attacker);",
         expect="ui/taken-page/the-status-label-row-carries-its-section"),
    dict(name="taken-two-tags-share-a-value", file="Ui/TakenPageText.cs",
         find="\tStatus = 5,\n\tOther = 6,",
         repl="\tStatus = 4,\n\tOther = 6,",
         expect="ui/taken-page/the-six-sections-plus-none-are-seven-distinct-tags"),
    dict(name="taken-bucket-rows-get-tagged-too", file="Ui/TakenPageText.cs",
         find="\t\t\tAdd(lines, TakenColumns.BRow(bk.Name, bk.Amount, bk.Hits, Share(bk.Amount, nominal),\n\t\t\t                             !string.IsNullOrEmpty(bk.Quality)), TakenLineStyle.Row);",
         repl="\t\t\tAdd(lines, TakenColumns.BRow(bk.Name, bk.Amount, bk.Hits, Share(bk.Amount, nominal),\n\t\t\t                             !string.IsNullOrEmpty(bk.Quality)), TakenLineStyle.Row, block);",
         expect="ui/taken-page/only-the-section-label-rows-are-tagged"),
    # ---- R82: the hotkey bars gained a mouse route. The enum is named after KEYS and the bar text is the
    # literal it replaced, so there are exactly two ways this can rot: an entry stops naming its key (the
    # click then does nothing / does the wrong thing), or the entry's own text drifts from what the panel
    # used to print. The last one is the width fallback the first un-measured frame relies on.
    dict(name="hotkey-bar-taken-entry-loses-its-key", file="Ui/HotkeyBarText.cs",
         find='\t\t\tKey("F3返回  ", HotkeyAction.KeyF3),',
         repl='\t\t\tPlain("F3返回  "),',
         expect="ui/hotkey-bar/the-taken-bar-offers-return-filter-and-ends"),
    dict(name="hotkey-bar-shift-entry-loses-its-modifier", file="Ui/HotkeyBarText.cs",
         find='\t\t\tKey("Shift+F3 " + (vanguardOnly ? "只看前衛(开)" : "只看前衛") + "  ", HotkeyAction.KeyF3Shift),',
         repl='\t\t\tKey("Shift+F3 " + (vanguardOnly ? "只看前衛(开)" : "只看前衛") + "  ", HotkeyAction.KeyF3),',
         expect="ui/hotkey-bar/the-taken-bar-offers-return-filter-and-ends"),
    dict(name="hotkey-bar-detail-row-drops-return", file="Ui/HotkeyBarText.cs",
         find='\t\t\tKey("F6返回", HotkeyAction.KeyF6),',
         repl='\t\t\tPlain("F6返回"),',
         expect="ui/hotkey-bar/the-detail-row-offers-paging-filter-perspective-and-character"),
    dict(name="hotkey-bar-idle-entry-text-changed", file="Ui/HotkeyBarText.cs",
         find='\t\t\tKey("F10 图表  ", HotkeyAction.KeyF10),',
         repl='\t\t\tKey("F10 圖表  ", HotkeyAction.KeyF10),',
         expect="ui/hotkey-bar/the-idle-roster-bar-keeps-its-exact-text"),
    dict(name="hotkey-bar-cjk-measured-narrower-than-ascii", file="Ui/HotkeyBarText.cs",
         find="\t\treturn ascii * 0.56f * fontSize + wide * 1.0f * fontSize;",
         repl="\t\treturn ascii * 0.56f * fontSize + wide * 0.2f * fontSize;",
         expect="ui/hotkey-bar/the-width-estimate-counts-a-cjk-glyph-wider-than-ascii"),
    # ---- R83: the 受击来源拆分 table's two share columns and the amount column's label. `100.00%` is seven
    # display columns wide and PadL adds nothing to a cell that is already full, so the first two mutations
    # render the percentage's leading digit straight against the hit count again (`2` + `100.00%` used to read
    # as `2100.00%`). The third restores the currency word the user reported as wrong for a damage amount.
    dict(name="taken-bucket-share-cell-narrowed-to-7", file="Ui/TakenColumns.cs",
         find="\tpublic const int BShare = 8;",
         repl="\tpublic const int BShare = 7;",
         expect="ui/taken-page/a-full-bucket-share-cell-carries-its-own-padding"),
    dict(name="taken-victim-share-cell-narrowed-to-7", file="Ui/TakenColumns.cs",
         find="\tpublic const int T1Share = 8;",
         repl="\tpublic const int T1Share = 7;",
         expect="ui/taken-page/a-full-victim-share-cell-carries-its-own-padding"),
    dict(name="taken-amount-column-called-money-again", file="Ui/TakenColumns.cs",
         find='C("伤害", BAmount, true)',
         repl='C("金额", BAmount, true)',
         expect="ui/taken-page/the-bucket-amount-column-is-not-labelled-money"),
    # ---- R84: the 受击来源拆分 page shows ONE character, chosen from the 角色 list above the table. The four
    # mutations break the list's four load-bearing properties: which entry says it is on screen, what an
    # unknown key falls back to, that the page's own total row is the TEAM's total (a bare 合计 above a single
    # character's block would read as that character's own total), and how many names fit on a row.
    dict(name="taken-character-list-drops-the-selected-marker", file="Ui/HotkeyBarText.cs",
         find='\t\treturn new HotkeySeg((selected ? "▶ " : "  ") + (name ?? "") + "  ", HotkeyAction.TakenActor, index);',
         repl='\t\treturn new HotkeySeg((name ?? "") + "  ", HotkeyAction.TakenActor, index);',
         expect="ui/taken-page/the-character-list-marks-the-character-on-screen"),
    dict(name="taken-selection-falls-back-to-the-last", file="Ui/TakenPageText.cs",
         find='\t\treturn 0;',
         repl='\t\treturn mine.Count - 1;',
         expect="ui/taken-page/an-unknown-selection-shows-the-first-character"),
    dict(name="taken-totals-row-called-just-total", file="Ui/TakenPageText.cs",
         find='TakenColumns.T1TotalsLine("全队合计", allyNominal, allyTaken, allyResidual, allyHits)',
         repl='TakenColumns.T1TotalsLine("合计", allyNominal, allyTaken, allyResidual, allyHits)',
         expect="ui/taken-page/the-totals-row-is-labelled-as-the-teams-total"),
    dict(name="taken-character-list-wraps-at-fifty", file="Ui/HotkeyBarText.cs",
         find='\tpublic const int TakenActorPerRow = 5;',
         repl='\tpublic const int TakenActorPerRow = 50;',
         expect="ui/taken-page/the-character-list-wraps-after-five-names"),
    # ---- R85: the F6 detail view's second perspective (承伤明细). The page swaps the two ENDS of every
    # damage event, so each mutation breaks the swap in exactly one place: the subject verdict ignores the
    # side, the counterparty key ignores the side, the named 未知来源 bucket degrades to the raw "?", the
    # two words that tell the reader which side is on screen are swapped, and the bar's F2 entry loses its
    # direction. The key/matcher agreement is covered by the same predicate the page calls, which is why
    # breaking the key reddens a case rather than silently offering an unmatched filter.
    dict(name="detail-subject-ignores-the-perspective", file="Ui/DetailPerspective.cs",
         find="\t\tif (taken)\n\t\t{\n\t\t\tif (e.Victim != whoName) return false;",
         repl="\t\tif (false)\n\t\t{\n\t\t\tif (e.Victim != whoName) return false;",
         expect="ui/detail-perspective/the-taken-subject-is-the-victim"),
    dict(name="detail-counterparty-ignores-the-perspective", file="Ui/DetailPerspective.cs",
         find='\t\treturn taken ? (SourceName(e) + "#" + e.AttackerTeam) : (e.Victim + "#" + e.VictimTeam);',
         repl='\t\treturn (e.Victim + "#" + e.VictimTeam);',
         expect="ui/detail-perspective/the-counterparty-is-the-target-when-dealt-and-the-source-when-taken"),
    dict(name="detail-unknown-source-degrades-to-a-question-mark", file="Ui/DetailPerspective.cs",
         find='\t\treturn (string.IsNullOrEmpty(e.Attacker) || e.Attacker == "?") ? UnknownSource : e.Attacker;',
         repl='\t\treturn e.Attacker;',
         expect="ui/detail-perspective/an-unresolvable-attacker-is-named-not-dropped"),
    dict(name="detail-filter-word-swapped", file="Ui/DetailPerspective.cs",
         find='\tpublic static string FilterWord(bool taken) { return taken ? "来源" : "目标"; }',
         repl='\tpublic static string FilterWord(bool taken) { return taken ? "目标" : "来源"; }',
         expect="ui/detail-perspective/the-filter-word-names-the-counterparty"),
    dict(name="detail-bar-f2-entry-loses-its-direction", file="Ui/HotkeyBarText.cs",
         find='\t\t\tKey(taken ? "F2 看输出  " : "F2 看承伤  ", HotkeyAction.KeyF2),',
         repl='\t\t\tKey("F2 看承伤  ", HotkeyAction.KeyF2),',
         expect="ui/hotkey-bar/the-taken-detail-key-row-names-the-other-side"),
    # R86: 承伤明细 must list only the units that actually took damage. The page registers every ally
    # actor first and accumulates afterwards, so the defect is exactly "the list is not filtered by the
    # tally" -- making the predicate unconditional puts the zero-record characters back on the page.
    # R97 widened the same line (a unit whose shield ate everything has no 受击 event either), so the find
    # is the WIDENED text; the R97 entry below removes only the shield term.
    dict(name="detail-taken-list-keeps-units-with-no-record", file="Ui/DetailPerspective.cs",
         find='\t\treturn !taken || eventCount > 0 || shieldAbsorbCount > 0;',
         repl='\t\treturn true;',
         expect="ui/detail-perspective/the-taken-list-drops-units-that-never-took-damage"),
    # R87 (方案A): the self-addend census. Each mutation breaks exactly ONE of the things that cannot be
    # read off the code, and the case it reddens is the one that holds it to the corpus: the talent-type
    # table, the reference-code table, the P2==0 rule that keeps a declaration matching its own runtime
    # item, the team scope that makes the match decidable in a mirror battle, and the writer's quotes.
    dict(name="atkadd-declare-type-table-calls-actual-a-rate", file="Policy/AtkAddDeclarePolicy.cs",
         find='\t\tif (talentType == 8) return "Actual";',
         repl='\t\tif (talentType == 8) return "Rate";',
         expect="atkadd/self-declared/a-declared-triple-and-its-runtime-item-produce-the-same-key"),
    dict(name="atkadd-declare-ref-table-swaps-life-and-power", file="Policy/AtkAddDeclarePolicy.cs",
         find='\t\t\tcase 51: return "CurrentLife";',
         repl='\t\t\tcase 51: return "CurrentPower";',
         expect="atkadd/self-declared/the-reference-code-table-maps-the-four-measured-codes"),
    dict(name="atkadd-declare-lets-p1-be-the-ref-param-without-a-reference",
         file="Policy/AtkAddDeclarePolicy.cs",
         find='\t\tint rp = (p2 == 0) ? 0 : p1;',
         repl='\t\tint rp = p1;',
         expect="atkadd/self-declared/a-declaration-without-a-reference-ignores-its-p1"),
    dict(name="atkadd-census-ignores-the-team-scope", file="Policy/AtkAddCensusPolicy.cs",
         find='\t\t\t\t\tif (cand[j].Team == holder.Team) { n++; uniq = cand[j]; }',
         repl='\t\t\t\t\tif (true) { n++; uniq = cand[j]; }',
         expect="atkadd/self-declared/a-declarer-of-the-other-team-does-not-count"),
    dict(name="atkadd-census-json-drops-the-quotes-on-a-name", file="Policy/AtkAddCensusPolicy.cs",
         find='\t\t\tsb.Append(",\\"name\\":\\"").Append(JsonText.Str(g.Name)).Append(\'"\');',
         repl='\t\t\tsb.Append(",\\"name\\":").Append(JsonText.Str(g.Name));',
         expect="atkadd/self-declared/the-census-json-is-parseable-and-quotes-its-strings"),
    # R88: the attack-power probe's bounded store. Two budgets and the bytes; each mutation breaks exactly
    # one of them, and the case it reddens is the one that holds it. A probe whose sample silently became
    # all one unit, or whose rows drifted from the counter describing them, would answer the wrong question
    # convincingly -- which is worse than answering none.
    dict(name="atkadd-probe-ignores-the-per-signature-budget", file="Model/AtkAddProbe.cs",
         find="\t\tif (_rows.Count >= MaxRows || seen >= MaxPerSig) { Dropped++; return; }",
         repl="\t\tif (_rows.Count >= MaxRows) { Dropped++; return; }",
         expect="atkadd/probe/one-signature-cannot-fill-the-sample"),
    dict(name="atkadd-probe-ignores-the-row-budget", file="Model/AtkAddProbe.cs",
         find="\t\tif (_rows.Count >= MaxRows || seen >= MaxPerSig) { Dropped++; return; }",
         repl="\t\tif (seen >= MaxPerSig) { Dropped++; return; }",
         expect="atkadd/probe/the-row-budget-caps-the-sample"),
    dict(name="atkadd-probe-json-drops-the-quotes-on-a-name", file="Model/AtkAddProbe.cs",
         find='\t\t\tsb.Append(",\\"atk\\":\\"").Append(JsonText.Str(r.Atk)).Append(\'"\');',
         repl='\t\t\tsb.Append(",\\"atk\\":").Append(JsonText.Str(r.Atk));',
         expect="atkadd/probe/the-probe-json-is-parseable"),
    dict(name="atkadd-grant-charges-the-declared-value-not-the-reference", file="Model/AtkAddFold.cs",
         find='\t\t\t\tif (it.RefValue >= 0) eff = (int)System.Math.Round(it.Value / 100.0 * it.RefValue);',
         repl='\t\t\t\tif (it.RefValue >= 0) eff = it.Value;',
         expect="atkadd/grant/and-the-charge-is-the-resolved-value-not-the-declared-one"),
    dict(name="atkadd-grant-lets-the-owner-verdict-stand", file="Model/AtkAddFold.cs",
         find='\t\t\tif (isSelf && holderDeclares) { SelfValues++; selfKeys.Add(k); continue; }',
         repl='\t\t\tif (isSelf) { SelfValues++; selfKeys.Add(k); continue; }',
         expect="atkadd/grant/an-addend-the-holder-does-not-declare-is-emitted"),
    dict(name="atkadd-grant-matcher-drops-the-team-scope", file="Policy/AtkAddGrantPolicy.cs",
         find='\t\t\t\tif (l[j].Team != team) continue;',
         repl='\t\t\t\tif (false) continue;',
         expect="atkadd/grant-match/a-mirrored-declaration-resolves-to-the-holders-own-team"),
    dict(name="atkadd-grant-matcher-picks-when-two-units-declare", file="Policy/AtkAddGrantPolicy.cs",
         find='\t\t\t\telse if (foundKey != l[j].Key) return null;   // ambiguous within the team',
         repl='\t\t\t\telse if (false) return null;',
         expect="atkadd/grant-match/two-declarers-on-one-team-resolve-to-nobody"),
    # ---- R90: 回復反転 reports NO attacker, so its hit reaches the contribution core with AttackerKey == 0
    # and Friendly == true. The two mutations break the two halves of the fix: classifying same-team damage by
    # "was anyone named" (which moves it into the unidentified-ENEMY pool and breaks the ledger identity
    # `totalsDealt == analyzable + outsideTeam + selfTeam`), and falling back to the victim's own key when
    # nobody was named (which reproduces exactly the 自伤 the user reported).
    dict(name="selfref-same-team-classified-by-named-attacker", file="Output/Contribution.cs",
         find="\t\t\tif (hit.Friendly)\n\t\t\t{",
         repl="\t\t\tif (hit.Friendly && named)\n\t\t\t{",
         expect="extract/self-ref/and-it-is-NOT-filed-as-an-unknown-ENEMY-attacker"),
    dict(name="selfref-unnamed-falls-back-to-the-victim", file="Output/Contribution.cs",
         find="\t\t\tbool named = hit.AttackerKey != 0 && ix.Team.TryGetValue(hit.AttackerKey, out attacker);",
         repl="\t\t\tbool named = ix.Team.TryGetValue(hit.AttackerKey != 0 ? hit.AttackerKey : hit.VictimKey, out attacker);",
         expect="extract/self-ref/a-reversal-with-no-attacker-credits-the-victim-with-no-self-damage"),
    # ---- R91: R90's first attempt only dropped the owner==VICTIM self-reference; the teammate half is the
    # same defect (回復反転 names the HEALER as the owner). The mutation makes a same-team owner count as an
    # attacker again -- i.e. reproduces exactly the 自伤 the user re-reported.
    dict(name="owner-fallback-same-team-counts-as-an-attacker", file="Policy/AttributionPolicy.cs",
         find="\t\treturn ownerTeam == victimTeam;",
         repl="\t\treturn ownerTeam != victimTeam;",
         expect="policy/owner-fallback/an-owner-on-the-victims-team-is-not-an-attacker"),
    # ---- R92: two GRANTED addends of one hit used to share ONE fold row, and the matcher deliberately
    # takes the single key that RESOLVES -- so whichever giver the row was handed to also collected the
    # other addend's magnitude (measured on the live corpus: 1,795/1,801/1,807 rows, up to 4.5% of a unit's
    # fold mass). The three mutations re-merge the two groups, split a teammate's pair (inventing givers the
    # game already named), and read a declared addend as if it were a grant.
    dict(name="atkadd-grant-split-merges-back-into-one-row", file="Model/AtkAddFold.cs",
         find='\t\t\tstring gk = own;\n\t\t\tif (isSelf)\n\t\t\t{\n\t\t\t\tstring rkOf;',
         repl='\t\t\tstring gk = own;\n\t\t\tif (false)\n\t\t\t{\n\t\t\t\tstring rkOf;',
         expect="atkadd/grant-split/a-grant-and-the-holders-own-addend-become-two-rows"),
    dict(name="atkadd-grant-split-also-cuts-a-teammates-pair", file="Model/AtkAddFold.cs",
         find='\t\t\tstring gk = own;\n\t\t\tif (isSelf)\n\t\t\t{\n\t\t\t\tstring rkOf;',
         repl='\t\t\tstring gk = own;\n\t\t\tif (true)\n\t\t\t{\n\t\t\t\tstring rkOf;',
         expect="atkadd/grant-split/a-teammates-two-addends-still-form-one-row"),
    dict(name="atkadd-grant-split-reads-a-declared-addend-as-a-grant", file="Model/AtkAddFold.cs",
         find='\t\t\tif (holderDecl.TryGetValue(k, out hdv)) holderDeclares = hdv;',
         repl='\t\t\tholderDeclares = true;',
         expect="atkadd/grant-split/a-declared-holder-addend-leaves-the-grant-as-the-only-row"),
    # The split's own load-bearing details: without the key in the origin two granted rows of one holder
    # collapse into one exported rule line again (the defect one level up); a counter that fires on every
    # item stops meaning "nothing could tell"; and the fallback count must be a fresh assignment each
    # settle (accumulating it doubles on the second call, and losing the no-grant reset makes a grant-free
    # session report the previous one's number).
    dict(name="atkadd-grant-split-drops-the-key-from-the-origin", file="Model/AtkAddFold.cs",
         find='\t\t\trow.Origin = Kind + "#" + own\n\t\t\t\t+ ((granted && row.DeclKeys.Length > 0) ? "|" + row.DeclKeys : "");',
         repl='\t\t\trow.Origin = Kind + "#" + own\n\t\t\t\t+ "";',
         expect="atkadd/grant-split/and-a-granted-row-names-its-key-in-the-origin"),
    dict(name="atkadd-ref-unmodelled-counts-every-item", file="Model/AtkAddFold.cs",
         find='\t\t\tif (refUnmodelled && holderDecls != null && rk.Length > 0 && !holderDecls.Contains(rk))\n\t\t\t\tSelfBecauseRefUnmodelled++;',
         repl='\t\t\tif (true)\n\t\t\t\tSelfBecauseRefUnmodelled++;',
         expect="atkadd/ref-unmodelled/a-modelled-reference-is-not-counted-as-unmodelled"),
    dict(name="atkadd-grant-fallback-not-counted", file="Output/ContributionSession.cs",
         find='\t\t\t\tif (who == null) fellBack++;',
         repl='\t\t\t\tif (who == null) { }',
         expect="atkadd/grant-fallback/a-grant-nobody-declares-is-counted-as-a-fallback"),
    dict(name="atkadd-grant-fallback-accumulates-over-settles", file="Output/ContributionSession.cs",
         find='\t\tAtkAddFold.GrantFellBackToHolder = fellBack;',
         repl='\t\tAtkAddFold.GrantFellBackToHolder = fellBack + 1;',
         expect="atkadd/grant-fallback/and-settling-the-same-session-twice-does-not-double-it"),
    dict(name="atkadd-grant-fallback-keeps-stale-count-with-no-grant", file="Output/ContributionSession.cs",
         find='\t\tif (!any) { AtkAddFold.GrantFellBackToHolder = 0; return; }',
         repl='\t\tif (!any) return;',
         expect="atkadd/grant-fallback/a-session-with-no-grant-reads-zero-not-the-last-count"),
    # ---- R94: the 承伤明细 page's 护盾 column ----------------------------------------------------------
    # The remaining バリア value is a TIMER sample, so the renderer leans on three verdicts that a comment
    # cannot hold: "no shield" must not read as "a shield worth 0", a spent-but-ACTIVE shield must print its
    # zero, and a unit that never carried one must get no digest at all.
    dict(name="shield-lookup-reports-a-spent-shield-as-still-up", file="Model/ShieldTrace.cs",
         find='\t\tif (!s.Active) return null;\n\t\treturn s.Life;',
         repl='\t\treturn s.Life;',
         expect="ui/shield-trace/an-initial-off-reading-is-not-a-shield"),
    dict(name="shield-suffix-hides-a-spent-but-active-shield", file="Ui/DetailPerspective.cs",
         find='\t\tif (!life.HasValue) return "";\n\t\treturn "   护盾 余 " + life.Value.ToString("N0", CultureInfo.InvariantCulture);',
         repl='\t\tif (!life.HasValue || life.Value == 0) return "";\n\t\treturn "   护盾 余 " + life.Value.ToString("N0", CultureInfo.InvariantCulture);',
         expect="ui/shield-trace/a-spent-but-active-shield-prints-its-zero"),
    dict(name="shield-digest-claims-a-shield-for-a-unit-that-never-had-one", file="Ui/DetailPerspective.cs",
         find='\t\tif (!everActive) return "";\n',
         repl='',
         expect="ui/shield-trace/a-unit-that-never-carried-a-shield-gets-no-digest"),
    # ---- R95: the 护盾吸收 records --------------------------------------------------------------------
    # The drop in the sampled shield value is the ONLY record a fully-absorbed attack leaves, so the three
    # verdicts it rests on are exactly the ones a wrong implementation would get wrong: a re-grant (a RISE)
    # is not a hit, an UNREADABLE reading must not be booked as the whole shield being eaten, and a drop
    # that turns the shield off cannot be asserted to be an absorption (it may be an expiry).
    dict(name="shield-rise-recorded-as-a-hit", file="Model/ShieldTrace.cs",
         find='\t\tif (_have && _prevActive && _prevLife > life)',
         repl='\t\tif (_have && _prevActive && _prevLife != life)',
         expect="ui/shield-trace/a-refresh-while-the-shield-is-up-is-not-a-hit"),
    dict(name="shield-unreadable-reading-becomes-an-absorption", file="Model/ShieldTrace.cs",
         find='\t\tif (!readable)\n\t\t{\n\t\t\tUnreadable++;\n\t\t\treturn;\n\t\t}\n',
         repl='',
         expect="ui/shield-trace/an-unreadable-reading-is-never-an-absorption"),
    dict(name="shield-ended-drop-asserted-as-absorbed", file="Model/ShieldTrace.cs",
         find='\t\t\ta.Kind = active ? AbsorbKind.Absorbed : AbsorbKind.Ended;',
         repl='\t\t\ta.Kind = AbsorbKind.Absorbed;',
         expect="ui/shield-trace/a-drop-that-turns-the-shield-off-is-flagged-not-asserted"),
    # R95a: the block was paged with the per-hit list above it, which showed a PART of the absorbs (12 hit
    # -> 3 rows on page 1) and, for a unit whose drops all fell on a later page, nothing at all.
    dict(name="shield-absorb-block-shows-only-one-row", file="Ui/DetailPerspective.cs",
         find='\t\treturn total < AbsorbMaxRows ? total : AbsorbMaxRows;',
         repl='\t\treturn total > 0 ? 1 : 0;',
         expect="ui/shield-trace/every-observed-absorb-is-shown-up-to-the-cap"),
    # ---- R100: the block is the shield TIMELINE, not only the drops ------------------------------------
    # The page printed the falls and nothing else, so a shield granted at t=2.9 s and first hit at t=78.6 s
    # read as a shield that had existed for the last 21 s. Each of these is a way the fix can be wrong while
    # still looking right: the rises are collected but the rows say "护盾" without saying 授予, the merged
    # order puts the grant AFTER the hit that spends it, only the FIRST grant is kept, the "nothing changed
    # for 43 s" annotation is printed even though a failed reading could have hidden a change, and a unit
    # whose shield was granted but never hit still gets no block at all.
    # R111 repair: R105 moved the TIME to the front of the row, so the old find text ('"   护盾 授予 "')
    # occurs 0 times and the driver reported it as a failure. The find now follows the row's current shape
    # (time + "  " + idx + ". 护盾 授予 " + life) and drops the 授予 word itself, which is what the case
    # pins.
    dict(name="shield-grant-rows-hidden", file="Ui/DetailPerspective.cs",
         find='". 护盾 授予 "',
         repl='". 护盾 "',
         expect="ui/shield-timeline/a-grant-row-prints-the-value-and-the-stretch-that-follows"),
    dict(name="shield-timeline-prints-grants-last", file="Ui/DetailPerspective.cs",
         find='\t\t\tif (ai >= an || (gi < gn && grants[gi].T <= absorbs[ai].T))',
         repl='\t\t\tif (ai >= an || (gi < gn && grants[gi].T >= absorbs[ai].T))',
         expect="ui/shield-timeline/the-block-merges-both-lists-in-time-order"),
    dict(name="shield-grant-not-recorded-on-a-rise", file="Model/ShieldTrace.cs",
         find='\t\tif (active && (!_have || !_prevActive || life > _prevLife))',
         repl='\t\tif (active && !_have)',
         expect="ui/shield-timeline/a-top-up-while-the-shield-is-up-is-a-second-grant"),
    dict(name="shield-idle-gap-printed-when-readings-failed", file="Ui/DetailPerspective.cs",
         find='\t\tif (readingsIntact)',
         repl='\t\tif (true)',
         expect="ui/shield-timeline/a-failed-reading-anywhere-in-the-battle-suppresses-every-idle-annotation"),
    dict(name="shield-block-hidden-for-a-grant-only-unit", file="Ui/DetailPerspective.cs",
         find='\t\treturn grantCount + absorbCount > 0;',
         repl='\t\treturn absorbCount > 0;',
         expect="ui/shield-timeline/the-block-is-shown-for-a-shield-that-was-granted-and-never-hit"),
    # ---- R96: the per-page 返回 slots -----------------------------------------------------------------
    # Four pages shared one "where did I come from" field, so opening any of them from the detail page made
    # the detail page's own 返回 target point at itself -- the button ran `View = Detail`, the page it was
    # leaving. The store is per page, and a slot holding the page's own view is refused rather than honoured.
    dict(name="page-return-slots-are-shared", file="Ui/PageReturn.cs",
         find='\t\t_slots[page] = current;',
         repl='\t\t_slots["shared"] = current;',
         expect="ui/page-return/a-remembered-page-returns-to-where-it-was-opened-from"),
    dict(name="page-return-ignores-the-own-view-guard", file="Ui/PageReturn.cs",
         find='\t\tif (EqualityComparer<T>.Default.Equals(value, own)) return fallback;',
         repl='\t\tif (false) return fallback;',
         expect="ui/page-return/a-slot-holding-the-pages-own-view-is-refused"),
    # R97: a unit whose shield ate every attack has no 受击 event either, so the R86 rule alone would drop
    # exactly the units the shield was protecting.
    dict(name="detail-listable-ignores-the-shield-tally", file="Ui/DetailPerspective.cs",
         find='\t\treturn !taken || eventCount > 0 || shieldAbsorbCount > 0;',
         repl='\t\treturn !taken || eventCount > 0;',
         expect="ui/detail-perspective/a-unit-whose-shield-ate-everything-is-still-listed"),
    # R98: the per-entry VALUE of the 增益 text. Each of these is a way the annotation can be wrong while
    # still looking right: a number on an entry that has none, a value on the NEIGHBOURING entry, a flat
    # reading of an unresolved reference presented as a measurement, and 0 standing in for "no value".
    dict(name="atkadd-value-attached-by-position", file="Policy/AtkAddValuePolicy.cs",
         find='\t\t\tint idx = (pieceItem != null && i < pieceItem.Count) ? pieceItem[i] : -1;',
         repl='\t\t\tint idx = i;',
         expect="atkadd/value/each-piece-takes-its-own-entries-value"),
    dict(name="atkadd-value-unresolved-reference-printed-as-measured", file="Policy/AtkAddValuePolicy.cs",
         find='\t\treturn Approx + Signed(delta) + (refUnresolved ? RefUnresolved : "");',
         repl='\t\treturn Approx + Signed(delta);',
         expect="atkadd/value/an-unresolved-reference-prints-its-value-with-the-marker"),
    dict(name="atkadd-value-ellipsis-takes-a-separator", file="Policy/AtkAddValuePolicy.cs",
         find='\t\t\tif (string.Equals(p, Ellipsis, StringComparison.Ordinal)) { sb.Append(Ellipsis); continue; }',
         repl='\t\t\tif (string.Equals(p, Ellipsis, StringComparison.Ordinal)) { if (n > 0) sb.Append(Sep); sb.Append(Ellipsis); continue; }',
         expect="atkadd/value/a-truncated-list-keeps-its-ellipsis-tight-and-unannotated"),
    dict(name="atkadd-value-refused-hit-reports-zero", file="Model/AtkAddFold.cs",
         find='\t\t\tif (items != null) for (int i = 0; i < items.Count; i++) itemValues.Add(AtkAddValuePolicy.NoValue);',
         repl='\t\t\tif (items != null) for (int i = 0; i < items.Count; i++) itemValues.Add(0);',
         expect="atkadd/value/and-every-entry-is-marked-unvalued-not-zero"),
    # R99: the shield column. Each of these is a way the timeline can lose a hit while still looking
    # complete -- a failed read standing in for a reading, a cadence too coarse to tell two hits apart, and
    # the two counters in the file that a report would be checked against.
    dict(name="shield-failed-read-stored-as-an-observation", file="Model/ShieldTrace.cs",
         find='\t\tif (!readable)\n\t\t{\n\t\t\tUnreadable++;\n\t\t\treturn;\n\t\t}',
         repl='\t\tif (readable && !readable)\n\t\t{\n\t\t\tUnreadable++;\n\t\t\treturn;\n\t\t}',
         expect="ui/shield-trace/a-failed-read-does-not-swallow-the-next-real-drop"),
    dict(name="shield-active-cadence-not-faster-than-idle", file="Model/ShieldTrace.cs",
         find='\tpublic const int ActiveIntervalMs = 50;',
         repl='\tpublic const int ActiveIntervalMs = 200;',
         expect="ui/shield-trace/the-sampler-runs-faster-while-a-shield-is-up-than-while-none-is"),
    dict(name="shield-absorbed-total-not-the-sum-of-the-drops", file="Output/ShieldTraceWriter.cs",
         find='\t\t  .Append(",\\"absorbed\\":").Append(t.AbsorbedTotal.ToString(CultureInfo.InvariantCulture))',
         repl='\t\t  .Append(",\\"absorbed\\":").Append((t.AbsorbedTotal + 1).ToString(CultureInfo.InvariantCulture))',
         expect="ui/shield-trace/one-unit-is-written-with-its-counters-and-its-drops"),
    dict(name="shield-section-writes-the-wrong-sample-counter", file="Output/ShieldTraceWriter.cs",
         find='\t\t  .Append(",\\"samples\\":").Append(t.Count.ToString(CultureInfo.InvariantCulture))',
         repl='\t\t  .Append(",\\"samples\\":").Append(t.Dropped.ToString(CultureInfo.InvariantCulture))',
         expect="ui/shield-trace/one-unit-is-written-with-its-counters-and-its-drops"),
    # R99a: the two ways the file can hide a unit the sampler never managed to read.
    dict(name="shield-blind-units-dropped-from-the-file", file="Output/ShieldTraceWriter.cs",
         find='\t\t\t\tif (b == null) continue;',
         repl='\t\t\t\tif (b != null) continue;',
         expect="ui/shield-trace/a-unit-that-could-not-be-read-is-named-not-omitted"),
    dict(name="shield-party-size-not-written", file="Output/ShieldTraceWriter.cs",
         find='\t\t  .Append(",\\"sampledUnits\\":").Append((sampledUnits < 0 ? 0 : sampledUnits).ToString(CultureInfo.InvariantCulture))',
         repl='\t\t  .Append(",\\"sampledUnits\\":").Append((sampledUnits + 1).ToString(CultureInfo.InvariantCulture))',
         expect="ui/shield-trace/the-party-size-is-stated-beside-the-unit-list"),
    # R101: `PairTrusted` now has three roads to "yes" and the R62 gate reads it, so each road that can be
    # dropped or widened while the panel keeps printing a confident pairing gets its own control.
    dict(name="pair-trust-drops-the-corroboration-clause", file="Model/CalcBreakdown.cs",
         find='\t\tget { return Pair == "live-same" || Pair == "value" || (Pair == "live-age" && PairCorroborated); }',
         repl='\t\tget { return Pair == "live-same" || Pair == "value"; }',
         expect="policy/pair-trust/a-corroborated-live-age-pairing-is-trusted"),
    dict(name="pair-trust-trusts-an-uncorroborated-live-age", file="Model/CalcBreakdown.cs",
         find='\t\tget { return Pair == "live-same" || Pair == "value" || (Pair == "live-age" && PairCorroborated); }',
         repl='\t\tget { return Pair == "live-same" || Pair == "value" || Pair == "live-age"; }',
         expect="policy/pair-trust/an-uncorroborated-live-age-pairing-is-not"),
    dict(name="pair-trust-trusts-fifo-with-corroboration", file="Model/CalcBreakdown.cs",
         find='\t\tget { return Pair == "live-same" || Pair == "value" || (Pair == "live-age" && PairCorroborated); }',
         repl='\t\tget { return Pair == "live-same" || Pair == "value" || ((Pair == "live-age" || Pair == "fifo") && PairCorroborated); }',
         expect="policy/pair-trust/fifo-is-not-trusted-even-with-the-flag-set"),
    dict(name="comment-only-control", file="Model/BattleSession.cs",
         find="/// <summary>Advance the clock by one frame's REAL seconds (already stall-clamped by the caller).",
         repl="/// <summary>Advance the clock by one frame's REAL seconds (already stall-clamped by the caller) [prose].",
         expect=None),
    # ---- R102 (步骤 C): the two pure halves of a victim's GRANTED 被伤害 chain ----
    dict(name="given-cond-applies-drops-null", file="Policy/GivenConditionPolicy.cs",
         find="\t\treturn !holds.HasValue || holds.Value;",
         repl="\t\treturn holds.HasValue && holds.Value;",
         expect="policy/given-cond-applies/null-verdict-keeps-the-entry (fail-open)"),
    dict(name="given-sub-tier-picks-smallest", file="Policy/GivenConditionPolicy.cs",
         find="\t\t\tif (active[i] && ps[i] > best) best = ps[i];",
         repl="\t\t\tif (active[i] && ps[i] < best) best = ps[i];",
         expect="policy/given-sub-tier/all-three-active-takes-90"),
    dict(name="given-sub-factor-flips-sign", file="Policy/GivenConditionPolicy.cs",
         find="\t\treturn 1.0 - tier / 100.0;",
         repl="\t\treturn 1.0 + tier / 100.0;",
         expect="policy/given-sub-factor/tier-30-is-0.70"),
    dict(name="given-sub-scope-accepts-every-kind", file="Policy/GivenConditionPolicy.cs",
         find="\t\treturn kind == \"C\";",
         repl="\t\treturn true;",
         expect="policy/given-sub-scope/player-kind-is-out-of-scope"),
    # ---- R103: the max-HP trace + the merged 承伤明细 timeline ----
    dict(name="hp-trace-unchanged-is-recorded", file="Model/HpTrace.cs",
         find="\t\tif (max == _lastMax) return;",
         repl="\t\tif (false) return;",
         expect="policy/hp-trace/an-unchanged-reading-is-not-a-change"),
    dict(name="maxhp-line-drops-the-plus-sign", file="Ui/DetailPerspective.cs",
         find="\t\t\t+ \"   (\" + (d >= 0 ? \"+\" : \"\") + d.ToString(\"N0\", CultureInfo.InvariantCulture) + \")\";",
         repl="\t\t\t+ \"   (\" + d.ToString(\"N0\", CultureInfo.InvariantCulture) + \")\";",
         expect="ui/detail-timeline/maxhp-line-rise"),
    # R105: the 护盾时间线 rows must LEAD with the change instant. Reverting to the ordinal-first shape is a
    # one-token edit that keeps every number intact, so only a dedicated order assertion can catch it.
    dict(name="shield-row-puts-the-ordinal-first", file="Ui/DetailPerspective.cs",
         find="\t\treturn time + \"  \" + idx + \". 护盾 授予 \"",
         repl="\t\treturn idx + \". \" + time + \"   护盾 授予 \"",
         expect="ui/shield-timeline/the-change-time-leads-the-row"),
    # R107: the published reconciliationGap must NOT subtract the same-team bucket -- `totals.dealt` is the
    # game's own sum over actors and a 回復反転 hit has no attacker, so the game books it in `totals.taken`
    # only. Putting it back is a one-token edit that leaves every other number intact.
    dict(name="ledger-gap-subtracts-self-team", file="Output/Contribution.cs",
         find="\t\t\treturn TotalsDealt - (Analyzable + OutsideTeamDamage);",
         repl="\t\t\treturn TotalsDealt - (Analyzable + OutsideTeamDamage + SelfTeamDamage);",
         expect="export/contribution-ledger/self-team-damage-alone-creates-no-gap"),
    # R108: the exported ratio must pair with the attack the chain PRINTS. Returning the raw
    # `power / liveAttack` (what the code did before) is the 38.6%-of-corpus inconsistency.
    dict(name="calc-ratio-keeps-the-raw-read", file="Policy/CalcRatePolicy.cs",
         find="\t\treturn (double)power / shownAttack;",
         repl="\t\treturn fallback;",
         expect="export/calc-rate/the-ratio-pairs-with-the-attack-we-print"),
    # R108: the detached signature needs TWO distinct reads. Accepting one makes every ordinary hit
    # "locked", which would pin the basis of self-consistent hits to a single reading.
    dict(name="pow-locked-on-one-read", file="Policy/CalcRatePolicy.cs",
         find="\t\treturn distinctAttackReads >= 2;",
         repl="\t\treturn distinctAttackReads >= 1;",
         expect="export/calc-rate/one-read-is-not-locked"),
    # R110: the actor row must carry the unattributed part of what it dealt. Dropping the accumulation
    # leaves `direct` larger than base+self+received by exactly the pool -- the 131/647 defect.
    dict(name="actor-row-drops-the-unattributed-part", file="Output/Contribution.cs",
         find="\t\t\t\t\tac.Unattributed += share;",
         repl="\t\t\t\t\tac.Unattributed += 0.0;",
         expect="extract/census/the-row-records-the-unresolved-part"),
    # ---- R101 (1.7.61): the export's `skillTimeline` section ----
    # The stamps already existed; what is new is that they reach a FILE. These mutations are about the file
    # staying evidence: the fold tally must survive, the description must be escaped, the counters must be
    # clamped, an attempt-only row must keep its tally, and the fold itself must not be skipped.
    dict(name="skilltimeline-writer-drops-the-fold-tally", file="Output/SkillTimelineWriter.cs",
         find="\t\tsb.Append(\"],\\\"merged\\\":\").Append(g.Merged.ToString(CultureInfo.InvariantCulture))",
         repl="\t\tsb.Append(\"],\\\"merged\\\":\").Append(0.ToString(CultureInfo.InvariantCulture))",
         expect="policy/skill-timeline-export/the-row-carries-the-fold-tally-and-the-raw-count"),
    dict(name="skilltimeline-writer-emits-a-raw-line-break", file="Output/SkillTimelineWriter.cs",
         find="\t\tsb.Append(\"],\\\"desc\\\":\\\"\").Append(JsonText.Str(g.Desc)).Append(\"\\\"}\");",
         repl="\t\tsb.Append(\"],\\\"desc\\\":\\\"\").Append(g.Desc).Append(\"\\\"}\");",
         expect="policy/skill-timeline-export/a-line-break-inside-a-description-is-escaped-not-emitted-raw"),
    dict(name="skilltimeline-writer-keeps-a-negative-counter", file="Output/SkillTimelineWriter.cs",
         find="\t\t  .Append(\"\\\",\\\"cmd\\\":\").Append(Math.Max(0, cmd).ToString(CultureInfo.InvariantCulture))",
         repl="\t\t  .Append(\"\\\",\\\"cmd\\\":\").Append(cmd.ToString(CultureInfo.InvariantCulture))",
         expect="policy/skill-timeline-export/negative-counters-are-clamped-to-zero"),
    dict(name="skilltimeline-attempt-row-loses-its-tally", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tg.Attempts += a.Count;",
         repl="\t\t\tg.Attempts += 0;",
         expect="policy/skill-timeline-export/an-attempt-only-row-has-no-stamp-but-keeps-its-tally"),
    dict(name="skilltimeline-fold-skips-the-cooldown-test", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tif (n > 0 && (e.Active - g.Stamps[n - 1]) < g.StampFold[n - 1])",
         repl="\t\t\tif (false)",
         expect="policy/skill-timeline-export/the-fold-is-counted-and-not-hidden"),
    dict(name="skilltimeline-description-is-never-filled-in-later", file="Policy/SkillTimelinePolicy.cs",
         find="\t\t\tif (string.IsNullOrEmpty(g.Desc) && !string.IsNullOrEmpty(e.Desc)) g.Desc = e.Desc;",
         repl="\t\t\tif (false) g.Desc = e.Desc;",
         expect="policy/skill-timeline-export/a-later-reading-fills-a-description-the-first-call-could-not-give"),
    # ---- R114 (2026-11-16): the three amounts a hit can carry, and the probe fields the duplicate-copy
    # decision is read from. The published amount is what every total books, so each of these three
    # definitions must be pinned by a case that fails when it is replaced by a neighbouring one.
    dict(name="overflow-landed-is-the-overflow", file="Policy/OverflowAccountingPolicy.cs",
         find="\t\tlong d = (long)nominal - result;",
         repl="\t\tlong d = (long)result;",
         expect="policy/overflow-accounting/an-oversized-hit-settles-for-nominal-minus-the-overflow"),
    dict(name="overflow-withheld-never-fires", file="Policy/OverflowAccountingPolicy.cs",
         find="\t\treturn nominal > 0 && result >= nominal;",
         repl="\t\treturn false;",
         expect="policy/overflow-accounting/a-return-at-or-above-the-nominal-is-withheld"),
    dict(name="overflow-published-returns-raw-overflow", file="Policy/OverflowAccountingPolicy.cs",
         find="\t\treturn result > 0 ? Landed(nominal, result) : nominal;",
         repl="\t\treturn result > 0 ? result : nominal;",
         expect="policy/overflow-accounting/an-oversized-hit-publishes-nominal-minus-the-overflow"),
    # R113 fix (1.7.63): dedupe duplicate granted copies across different give indices while keeping
    # same-gi stacking and unreadable-gi fail-open.
    dict(name="given-dup-copy-skips-same-gi", file="Policy/GivenConditionPolicy.cs",
         find="\t\treturn firstGiveIndex >= 0 && currentGiveIndex >= 0 && firstGiveIndex != currentGiveIndex;",
         repl="\t\treturn firstGiveIndex >= 0 && currentGiveIndex >= 0;",
         expect="policy/given-dup-copy/same-give-index-still-stacks"),
    dict(name="given-dup-copy-never-skips-diff-gi", file="Policy/GivenConditionPolicy.cs",
         find="\t\treturn firstGiveIndex >= 0 && currentGiveIndex >= 0 && firstGiveIndex != currentGiveIndex;",
         repl="\t\treturn false;",
         expect="policy/given-dup-copy/different-give-index-is-a-duplicate-copy"),
    dict(name="given-dup-copy-drops-unreadable-gi", file="Policy/GivenConditionPolicy.cs",
         find="\t\treturn firstGiveIndex >= 0 && currentGiveIndex >= 0 && firstGiveIndex != currentGiveIndex;",
         repl="\t\treturn firstGiveIndex != currentGiveIndex;",
         expect="policy/given-dup-copy/unreadable-first-give-index-is-fail-open"),
    # R113: the granted step's probe keys are the ONLY place the duplicate 被伤害-50% key can come from, so
    # deleting them has to redden the case that pins the bytes rather than silently shipping a shapeless row.
    dict(name="giventstep-without-its-copy-identity", file="Model/FoldStep.cs",
         find="\t\tif (GiveIndex >= 0) sb.Append(\",\\\"gi\\\":\").Append(GiveIndex);",
         repl="\t\tif (false) sb.Append(\",\\\"gi\\\":\").Append(GiveIndex);",
         expect="model/fold-step/a-given-step-carries-its-copy-index-condition-and-identity"),
    # P2 (build & survival snapshot): survival state transitions & JSON writer escaping must not drift.
    dict(name="actor-survival-overwrites-first-death-time", file="Model/ActorProfile.cs",
         find="\t\t\tif (s.FirstDeathTime < 0.0)\n\t\t\t\ts.FirstDeathTime = activeSeconds < 0.0 ? 0.0 : activeSeconds;",
         repl="\t\t\tif (true)\n\t\t\t\ts.FirstDeathTime = activeSeconds < 0.0 ? 0.0 : activeSeconds;",
         expect="policy/actor-survival/revive-and-second-death-increments-count-keeps-first-time"),
    dict(name="actor-survival-counts-every-dead-frame", file="Model/ActorProfile.cs",
         find="\t\tif (deadNow && !s.CurrentlyDead)",
         repl="\t\tif (deadNow)",
         expect="policy/actor-survival/zero-life-stamps-first-death-time-once"),
    dict(name="actor-profile-writer-skips-equip-escaping", file="Model/ActorProfile.cs",
         find="\t\t\t  .Append(\",\\\"name\\\":\\\"\").Append(JsonText.Str(eq.Name ?? \"\")).Append('\"')",
         repl="\t\t\t  .Append(\",\\\"name\\\":\\\"\").Append(eq.Name ?? \"\").Append('\"')",
         expect="export/actor-profile/profile-json-round-trips-stats-and-equips"),
    dict(name="actor-profile-writer-skips-skill-desc-escaping", file="Model/ActorProfile.cs",
         find="\t\t\t\tsb.Append(\",\\\"desc\\\":\\\"\").Append(JsonText.Str(sk.Desc ?? \"\")).Append(\"\\\"}\");",
         repl="\t\t\t\tsb.Append(\",\\\"desc\\\":\\\"\").Append(sk.Desc ?? \"\").Append(\"\\\"}\");",
         expect="export/actor-profile/profile-json-round-trips-skill-kit-and-escapes-desc"),
    dict(name="skilltimeline-writer-drops-enemy-rows", file="Output/SkillTimelineWriter.cs",
         find="\t\tif (enemyRows != null && enemyRows.Count > 0)",
         repl="\t\tif (false)",
         expect="export/actor-profile/skilltimeline-emits-and-escapes-enemy-rows-when-present"),
    # R116 (1.7.64): legacy counterfactual + post-hit heal/revive corroboration must not drift.
    dict(name="overflow-legacy-published-returns-landed", file="Policy/OverflowAccountingPolicy.cs",
         find="\tpublic static long LegacyPublished(int nominal, int result)\n\t{\n\t\treturn result > 0 ? result : nominal;\n\t}",
         repl="\tpublic static long LegacyPublished(int nominal, int result)\n\t{\n\t\treturn result > 0 ? Landed(nominal, result) : nominal;\n\t}",
         expect="policy/overflow-accounting/legacy-published-returns-overflow-on-oversized-hit"),
    dict(name="overflow-life-healed-treats-equal-as-healed", file="Policy/OverflowAccountingPolicy.cs",
         find="\t\treturn lifeAfter > lifeBefore;",
         repl="\t\treturn lifeAfter >= lifeBefore;",
         expect="policy/overflow-accounting/life-after-at-or-below-before-is-not-healed"),
    dict(name="overflow-corroborates-oversized-ignores-instant-heal", file="Policy/OverflowAccountingPolicy.cs",
         find="\t\tif (LifeHealedAfter(lifeBefore, lifeAfter))\n\t\t\treturn lifeBefore >= 0 && Landed(nominal, result) == lifeBefore;",
         repl="\t\tif (false)\n\t\t\treturn lifeBefore >= 0 && Landed(nominal, result) == lifeBefore;",
         expect="policy/overflow-accounting/oversized-hit-with-instant-heal-corroborates-when-landed-equals-life-before"),
]

def _bump_mtime(path, min_ts=None):
    st = os.stat(path)
    nxt = max(time.time(), st.st_mtime, (min_ts or 0.0)) + 2.0
    os.utime(path, (nxt, nxt))
    return nxt


def _build_and_run_isolated(proj_path, srcroot, no_restore):
    pdir = os.path.dirname(proj_path)
    bl = os.path.join(pdir, "build.txt")
    rl = os.path.join(pdir, "run.txt")
    # R116: disable MSBuild node reuse (`-nr:false`) so worker processes don't leak persistent
    # MSBuild nodes, while keeping Roslyn shared compilation for fast (~90s) 354-mutant throughput.
    cmd = [
        DOTNET, "build", proj_path, "-c", "Release", "-v", "quiet",
        "-nr:false",
        "-p:SrcRoot=" + srcroot,
    ]
    if no_restore:
        cmd.append("--no-restore")
    with io.open(bl, "w", encoding="utf-8") as fh:
        rc = subprocess.call(cmd, cwd=pdir, stdout=fh, stderr=subprocess.STDOUT)
    if rc != 0:
        return False, -1, io.open(bl, encoding="utf-8", errors="replace").read()
    exe = os.path.join(pdir, "bin", "Release", "net6.0", "BehaviorTests.exe")
    with io.open(rl, "w", encoding="utf-8") as fh:
        code = subprocess.call([exe, "--quiet"], cwd=pdir, stdout=fh, stderr=subprocess.STDOUT)
    return True, code, io.open(rl, encoding="utf-8", errors="replace").read()


def _persist_build_log(mut_name, out):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", mut_name)
    path = os.path.join(tempfile.gettempdir(), "dpsm_negctl_builderr_%s_%d.log" % (safe, os.getpid()))
    try:
        io.open(path, "w", encoding="utf-8").write(out or "")
        return path
    except Exception:
        return None


def _eval_verdict(mut, detail, ok, code, out, build_log_path=None):
    expect = mut.get("expect")
    lines = []
    # R52 FIX. Every branch used to print and then fall through to "return 0", so the summary line
    # ("N failure(s) of M") only ever counted a mutation that failed to APPLY, and the pipeline's exit
    # code said "clean" while the transcript said "did not bite". A gate whose counter cannot see its own
    # failures is exactly the defect this project keeps hunting, so each branch now returns 1 and
    # --selftest proves it with a mutation that applies, compiles and changes nothing.
    verdict = 0
    if not ok:
        # R116: report build errors with their own tag (`[BUILD-ERR]`) and preserved log path so an
        # infrastructure/compiler failure is never confused with a mutation that failed to bite.
        lines.append("  [BUILD-ERR] %-27s build FAILED against the mutated copy (a mutant must still compile)" % mut["name"])
        tail = " | ".join(out.strip().splitlines()[-3:])[:200]
        if tail:
            lines.append("         " + tail)
        if build_log_path:
            lines.append("         log=" + build_log_path)
        verdict = 1
    elif expect is None:
        if code == 0:
            lines.append("  [PASS] %-32s prose-only mutation stays GREEN (%s)" % (mut["name"], detail))
        else:
            lines.append("  [FAIL] %-32s prose-only mutation turned the suite RED (the suite is not reading behaviour)" % mut["name"])
            lines.append("         " + " | ".join(l for l in out.splitlines() if l.startswith("FAIL"))[:300])
            verdict = 1
    else:
        reds = [l for l in out.splitlines() if l.startswith("FAIL ")]
        hit = any(("FAIL " + expect) in l for l in reds)
        if code != 0 and hit:
            lines.append("  [PASS] %-32s -> %s went red" % (mut["name"], expect))
        elif code == 0:
            lines.append("  [FAIL] %-32s suite stayed GREEN; %s did not bite" % (mut["name"], expect))
            verdict = 1
        else:
            lines.append("  [FAIL] %-32s went red on the WRONG case (wanted %s)" % (mut["name"], expect))
            lines.append("         reds: " + " | ".join(reds)[:300])
            verdict = 1
    m = re.search(r"behavior tests: cases=(\d+) failed=(\d+) pinned=(\d+)", out)
    if m:
        lines.append("         cases=%s failed=%s pinned=%s" % (m.group(1), m.group(2), m.group(3)))
    return verdict, lines


def _run_worker_batch(args):
    """Run a slice of mutations inside ONE isolated workspace (one src+test copy + incremental builds)."""
    worker_dir, indexed_muts, keep = args
    src_copy = os.path.join(worker_dir, "src")
    bt_src = os.path.dirname(PROJ)
    bt_copy = os.path.join(worker_dir, "BehaviorTests")
    proj_copy = os.path.join(bt_copy, "BehaviorTests.csproj")
    results = []
    try:
        if os.path.isdir(worker_dir):
            shutil.rmtree(worker_dir, ignore_errors=True)
        os.makedirs(worker_dir)
        # R116: use `shutil.copy` (NOT `copy2`) so copied temp sources receive fresh mtime=now.
        # Preserving old source mtimes (months old) caused Windows %TEMP% cleaners to sweep
        # .cs files out from under long-running workers mid-batch (CSC error CS2001).
        shutil.copytree(SRC, src_copy, copy_function=shutil.copy, ignore=shutil.ignore_patterns("bin", "obj", "__pycache__"))
        shutil.copytree(bt_src, bt_copy, copy_function=shutil.copy, ignore=shutil.ignore_patterns("bin", "obj", "__pycache__"))
        # Warm build once (performs restore into this worker's isolated BehaviorTests/obj)
        warm_cmd = [
            DOTNET, "build", proj_copy, "-c", "Release", "-v", "quiet",
            "-nr:false",
            "-p:SrcRoot=" + src_copy,
        ]
        warm_log = os.path.join(bt_copy, "warm.txt")
        with io.open(warm_log, "w", encoding="utf-8") as fh:
            warm_rc = subprocess.call(warm_cmd, cwd=bt_copy, stdout=fh, stderr=subprocess.STDOUT)
        warmed = (warm_rc == 0)
        ts_floor = time.time()
        for idx, mut in indexed_muts:
            rel_path = mut["file"].replace("/", os.sep)
            orig_p = os.path.join(SRC, rel_path)
            work_p = os.path.join(src_copy, rel_path)
            if not os.path.isfile(orig_p) or not os.path.isfile(work_p):
                results.append((idx, 1, ["  [FAIL] %-32s mutation target missing: %s" % (mut["name"], mut["file"])]))
                continue
            orig_text = io.open(orig_p, encoding="utf-8").read()
            n = orig_text.count(mut["find"])
            if n != 1:
                results.append((idx, 1, ["  [FAIL] %-32s find text occurs %d times (need exactly 1)" % (mut["name"], n)]))
                continue
            detail = "replaced 1 occurrence in " + mut["file"]
            io.open(work_p, "w", encoding="utf-8", newline="").write(orig_text.replace(mut["find"], mut["repl"]))
            ts_floor = _bump_mtime(work_p, ts_floor)
            ok, code, out = _build_and_run_isolated(proj_copy, src_copy, no_restore=warmed)
            # R116: if an incremental build fails (e.g. transient file/restore hiccup), retry once with full restore
            # before classifying as [BUILD-ERR], and persist the failing log so root cause is never lost.
            if not ok:
                time.sleep(0.2)
                ok, code, out = _build_and_run_isolated(proj_copy, src_copy, no_restore=False)
            log_path = _persist_build_log(mut["name"], out) if not ok else None
            verdict, lines = _eval_verdict(mut, detail, ok, code, out, build_log_path=log_path)
            results.append((idx, verdict, lines))
            if not keep:
                io.open(work_p, "w", encoding="utf-8", newline="").write(orig_text)
                ts_floor = _bump_mtime(work_p, ts_floor)
    finally:
        if not keep:
            shutil.rmtree(worker_dir, ignore_errors=True)
    return results


def _changed_src_files():
    """Return set of src-relative posix paths changed in git working tree/index."""
    out = set()
    try:
        raw = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, stderr=subprocess.STDOUT)
        for line in raw.decode("utf-8", "replace").splitlines():
            p = line[3:].strip().replace("\\", "/")
            if " -> " in p:
                p = p.split(" -> ", 1)[1].strip()
            if p.startswith("_dpsm_work/src/"):
                out.add(p[len("_dpsm_work/src/"):])
    except Exception:
        pass
    return out


def run_batch(picks, workers, keep):
    if not picks:
        return 0
    n_workers = max(1, min(workers, len(picks)))
    if keep:
        n_workers = 1
    pid = os.getpid()
    buckets = [[] for _ in range(n_workers)]
    for idx, mut in enumerate(picks):
        buckets[idx % n_workers].append((idx, mut))
    jobs = [
        (os.path.join(tempfile.gettempdir(), "dpsm_negctl_w%d_%d" % (pid, w)), buckets[w], keep)
        for w in range(n_workers)
    ]
    all_res = []
    if n_workers == 1:
        all_res.extend(_run_worker_batch(jobs[0]))
    else:
        with concurrent.futures.ProcessPoolExecutor(max_workers=n_workers) as pool:
            for chunk in pool.map(_run_worker_batch, jobs):
                all_res.extend(chunk)
    all_res.sort(key=lambda x: x[0])
    bad = 0
    for _idx, verdict, lines in all_res:
        for l in lines:
            print(l)
        bad += verdict
    return bad


def main():
    default_workers = max(1, min(os.cpu_count() or 4, 6))
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--changed", action="store_true",
                    help="run only mutations targeting src files modified in git status")
    ap.add_argument("--workers", type=int, default=default_workers,
                    help="parallel worker processes (default: %d)" % default_workers)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="prove the driver itself can say no")
    a = ap.parse_args()
    if a.list:
        for m in MUTATIONS:
            print("%-32s %-40s %s" % (m["name"], m["file"], m.get("expect") or "(must stay green)"))
        return 0
    if not os.path.isfile(DOTNET):
        print("BLOCK: dotnet not found at " + DOTNET)
        return 1
    if not os.path.isfile(EXE):
        print("BLOCK: build the behavior suite first: dotnet build " + PROJ)
        return 1
    sel = [m for m in MUTATIONS if m["name"] == "comment-only-control"]
    bogus = dict(name="selftest-bogus-find", file="Model/BattleSession.cs",
                 find="this text does not exist anywhere", repl="x", expect=None)
    # R52: a mutation that APPLIES and COMPILES but changes no behaviour. Before the counter fix it was
    # indistinguishable from a passing control; now it must be counted as a failure, which is what proves
    # the summary line can see "did not bite".
    noop = dict(name="selftest-noop-mutation", file="Model/BattleSession.cs",
                find="public const double HitMatchSeconds = 0.35;",
                repl="public const double HitMatchSeconds = 0.35 ;",
                expect="window/constants/hit-match-window-is-0.35s")
    if a.selftest:
        print("negative-control driver selftest (3 case(s)):")
        cases = [
            ("a mutation whose find text does not match is a DRIVER failure",
             run_batch([bogus], 1, a.keep) == 1),
            ("a prose-only mutation stays GREEN", run_batch([sel[0]], 1, a.keep) == 0),
            ("a mutation that applies but does not bite is COUNTED as a failure",
             run_batch([noop], 1, a.keep) == 1),
        ]
        bad = 0
        for label, ok in cases:
            print("  [%s] %s" % ("PASS" if ok else "FAIL", label))
            if not ok:
                bad += 1
        print("driver selftest: %d case(s), %d failed" % (len(cases), bad))
        return 1 if bad else 0
    picks = [m for m in MUTATIONS if not a.only or m["name"] in a.only]
    if a.changed:
        changed = _changed_src_files()
        picks = [m for m in picks if m["file"] in changed or m["name"] == "comment-only-control"]
        print("negative control (--changed): %d modified src file(s) -> %d mutation(s)"
              % (len(changed), len(picks)))
    if not picks:
        print("BLOCK: --only/--changed matched no mutation")
        return 1
    t0 = time.time()
    n_workers = max(1, min(a.workers, len(picks)))
    print("negative control: %d mutation(s), %d worker(s), isolated temp copies of src (the real sources are never modified)"
          % (len(picks), n_workers))
    bad = run_batch(picks, n_workers, a.keep)
    print("negative control: %d failure(s) of %d (%.1fs)" % (bad, len(picks), time.time() - t0))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
