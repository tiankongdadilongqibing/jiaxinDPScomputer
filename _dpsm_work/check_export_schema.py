# -*- coding: utf-8 -*-
"""
DpsMeter export schema checker + coverage reporter  (1.5.2)

WHY THIS EXISTS
---------------
The export has no schema test. `Output/JsonCheck.cs` (1.5.0) verifies at export time that the document
is structurally valid JSON, but nothing verifies that the KEYS a reader depends on are actually there --
and a key that silently disappears is exactly how a script starts returning None instead of a number.
`_dpsm_work/v135_probe.py` was already reading `schemaVersion` / `pluginVersion`, two keys that have
never existed, and printing None without complaining.

So this script is the other half: given an export, it checks the keys (and their types) that the
analysis depends on, and it reports COVERAGE for the fields that are emitted only when they apply.
Running it is the first thing to do with a new export.

USAGE
    python check_export_schema.py [export.json ...]
    python check_export_schema.py --selftest        # prove the checker can reject

No argument: the newest export under BepInEx/plugins/DpsMeter/exports is used.
Writes a UTF-8 report to _dpsm_work/export_schema_report.txt (override with --report PATH) and
prints ASCII-only summary lines
(this console is GBK -- printing CJK to stdout mangles it).
"""

import glob
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)
EXPORTS = os.path.join(REPO, 'BepInEx', 'plugins', 'DpsMeter', 'exports')
REPORT = os.path.join(ROOT, 'export_schema_report.txt')

# ---------------------------------------------------------------------------------------------
# What each version guarantees. "required" keys must exist for an export that DECLARES that version;
# "optional" keys may be absent (they are emitted only when the condition applies) but must have the
# declared type when present.
# ---------------------------------------------------------------------------------------------

# always present, since the version noted
ROOT_REQUIRED = [
    ('app', str, '0.9.0'), ('version', str, '0.9.0'), ('quest', int, '0.9.0'),
    ('duration', float, '0.9.0'), ('result', str, '0.9.0'), ('totals', dict, '0.9.0'),
    ('actors', list, '0.9.0'), ('events', list, '0.9.0'),
    ('statusAudit', dict, '0.9.0'), ('rosterAudit', dict, '0.9.0'),
    ('reconcile', dict, '1.3.0'), ('run', dict, '1.3.3'), ('forensics', dict, '1.4.0'),
    ('unattributedByVictim', dict, '0.9.0'),
    # 1.5.0
    ('hitDetail', dict, '1.5.0'), ('timeline', dict, '1.5.0'), ('facts', dict, '1.5.0'),
    ('factCoverage', dict, '1.5.0'), ('giveTypeList', list, '1.5.0'), ('resistMaster', dict, '1.5.0'),
    ('statusValues', list, '1.5.0'), ('layout', dict, '1.5.0'), ('liveRange', dict, '1.5.0'),
    ('subParams', dict, '1.5.0'), ('params', dict, '1.5.0'), ('statsRows', dict, '1.5.0'),
    # 1.7.2 (阶段 G): the OWNER of every applied parameter, i.e. the missing input for attributing a
    # flat/percent 攻击力 addition granted by a teammate (it is not a fold, so the model credits nobody).
    ('paramOwners', dict, '1.7.2'),
    # 1.7.4 (阶段 G): the counters of the per-hit attack-power attribution -- the audit of the REFUSALS.
    ('atkAdd', dict, '1.7.4'),
    # 1.7.12: the settings that change the MEANING of numbers already in this file (today: does
    # totals.dealt include same-team damage?). A file that does not state them cannot be read alone.
    ('config', dict, '1.7.12'),
    # 1.7.29 (R79): the incoming side of the same events, split per victim (受击来源拆分). The F3 page reads
    # it, and it is the only place the two amounts that belong to no attacker bucket are stated. A file that
    # stops writing it takes the whole analyse-incoming story with it, so it is REQUIRED from 1.7.29 on --
    # every export written before this round keeps validating (the section is optional when absent).
    ('takenBreakdown', dict, '1.7.29'),
    # R99 (1.7.50): the sampled バリア (shield) timeline. It publishes NO damage -- but it is the only
    # durable record of a value that otherwise exists solely in memory, and `RuntimeLog.Init()` deletes the
    # runtime log at every launch, so without it a "the shield column missed some" report can never be
    # checked against the battle it is about. REQUIRED from 1.7.50 on; every earlier export stays valid
    # (optional when absent). The per-unit keys are checked below, because a section whose counters were
    # renamed would otherwise agree with a sampler that had gone blind.
    ('shieldTrace', dict, '1.7.50'),
    # R103 (1.7.56): the sampled max-HP (耐久) timeline. Same rationale as shieldTrace: the game emits no
    # event when a 耐久 buff lands, so the change lives only in an in-memory timeline and RuntimeLog.Init()
    # deletes the log at every launch. REQUIRED from 1.7.56 on; every earlier export stays valid (optional
    # when absent). The per-unit keys are checked below.
    ('hpTrace', dict, '1.7.56'),
    # R101 (1.7.61): the 技能时间表 (skill activation timeline) as data. It publishes no damage -- but the
    # activation stamps otherwise exist only in memory and as TEXT in the runtime log, and
    # RuntimeLog.Init() deletes that log at every launch, so "when did it fire, relative to the buffs" was
    # unanswerable for a finished battle. REQUIRED from 1.7.61 on; every earlier export stays valid (the
    # section is optional when absent). The row identities are checked below.
    ('skillTimeline', dict, '1.7.61'),
    # R114 (1.7.62): the overflow census -- every damage call's published amount, the game's nominal and
    # the landed part (`nominal - overflow`), with the Life movement that corroborates them. It moves no
    # published number, but it is the ONLY durable record of the three definitions being comparable, and
    # the decision R76/R78 deferred is made from these sums. REQUIRED from 1.7.62 on; every earlier export
    # stays valid (optional when absent).
    ('overflowCensus', dict, '1.7.62'),
    # R113 (1.7.62): duplicate granted-talent copy counters (`hits`/`sameGi`/`diffGi`/`unreadGi`, plus
    # `skipped` from 1.7.63). REQUIRED from 1.7.62 on; validated whenever present.
    ('givenCopies', dict, '1.7.62'),
]

# 1.7.12: the config block. Version-gated by ROOT_REQUIRED, so every older export stays valid.
CONFIG_KEYS = [
    ('filterFriendlyFire', bool, '1.7.12'),
]

ATKADD_KEYS = [
    ('hits', int), ('emitted', int), ('selfValues', int), ('skippedGuard', int),
    ('skippedCollision', int), ('skippedUnowned', int), ('skippedOwnerNull', int),
    ('skippedNegative', int), ('skippedType', int),
]

# 1.7.8 (P1-A): the self determination moved from name equality to the actor key, so these counters say
# WHY a value counted as self and whether the name fallback was needed. Required only for plugin >= 1.7.8,
# so every older export still validates. They also carry a real identity, asserted below.
ATKADD_KEYS_178 = [
    ('selfByKey', int), ('selfByNameFallback', int), ('nameCollision', int), ('ownerUnknown', int),
]

# R92: the two counters of the granted-row split. The plugin now keys a GRANTED fold by owner + runtime
# key, so a granted row can no longer answer for several addends at once; these two say how often the
# matcher still had to fall back to the holder and how many items an unmodelled reference held in the
# holder's own credit. Required only for plugin >= 1.7.42 -- every export up to 1.7.41 (the whole frozen
# corpus) carries neither key and must validate unchanged -- but validated WHENEVER PRESENT, like
# paramOwners, so an export that carries them is checked even when its version stamp is older. The two
# bounds below are what make them evidence rather than decoration: a fallback is one EMITTED row, and a
# self value is exactly what selfValues counts.
ATKADD_KEYS_1742 = [
    ('grantFellBackToHolder', int), ('selfBecauseRefUnmodelled', int),
]

# R87 (方案A): the self-addend census -- WHERE the attack-power addends the fold classified as the holder's
# own came from, answered from the loadout as a CANDIDATE list. Required only for plugin >= 1.7.37, so every
# older export still validates unchanged. The three list fields are declared here for presence/type and the
# two identities are asserted separately below; they are the reason the section is checkable at all.
ATKADD_SELFDECLARED_KEYS_1737 = [
    ('entries', int), ('values', int), ('dupKeyEntries', int), ('matched', int),
    ('ambiguous', int), ('undeclared', int), ('noHolder', int),
    ('givers', list), ('ambiguousItems', list), ('undeclaredItems', list),
]

# R88: the attack-power PROBE -- the attacker's 耐久/物防/魔防 read at BOTH the attack-START snapshot and
# the hit, next to the published 攻击力 and the addend list. Required only for plugin >= 1.7.38. Two
# identities, both flat: hits == kept + dropped (so "the sample is empty" and "the sample is full" can
# never look alike) and kept == len(rows) (so the budget counter cannot drift from the rows it describes).
ATKADD_PROBE_KEYS_1738 = [
    ('hits', int), ('kept', int), ('dropped', int), ('snapMiss', int), ('liveMiss', int),
    ('maxPerSig', int), ('rows', list),
]

# reconcile keys, with the version that introduced them
RECON_REQUIRED = [
    ('dmgEvents', int, '1.3.0'), ('withCalc', int, '1.3.0'), ('exact', int, '1.3.0'),
    ('exactWithCrit', int, '1.3.9'), ('critInferred', int, '1.3.9'), ('approx', int, '1.3.0'),
    ('unexplained', int, '1.3.0'), ('theoryExceeds', int, '1.3.1'), ('absorbed', int, '1.2.x'),
    ('distinctResiduals', int, '1.3.0'), ('approxTolerance', (int, float), '1.3.0'),
    ('critInferredTolerance', (int, float), '1.3.10'), ('byPair', dict, '1.3.0'),
    ('byTenthExact', list, '1.3.0'), ('byTenthTotal', list, '1.3.0'), ('topResidual', list, '1.3.0'),
    # 1.5.0 (A3): the crit question decomposed
    ('critObserved', int, '1.5.0'), ('critObservedYes', int, '1.5.0'), ('critAgree', int, '1.5.0'),
    ('critInferredButDenied', int, '1.5.0'), ('critObservedButUnexplained', int, '1.5.0'),
]

HITDETAIL_KEYS = [
    ('produced', int), ('trimmed', int), ('errors', int),
    ('matchExact', int), ('matchPair', int), ('matchNone', int),
]

# R62 (1.7.14, A): the damage-detail channel's new self-report -- figures that WERE paired and then
# REJECTED because the composition that describes the hit read a different m_hitType (AttributionPolicy.
# RecordContradictsComposition). Required exactly from 1.7.14 on: every older export never had it, and
# "nothing was available" (matchNone) must stay distinguishable from "what was available was another
# hit's figure" (matchRejected).
HITDETAIL_KEYS_1714 = [('matchRejected', int)]

TIMELINE_KEYS = [
    ('observed', int), ('units', int), ('rowCount', int), ('rowsDropped', int),
    ('statusChanges', int), ('resistChanges', int), ('notCharacter', int),
    ('nullStatus', int), ('nullResistance', int), ('errors', int),
    ('resistSlots', list), ('statusFlags', list), ('rows', list),
]

FACTS_KEYS = [
    ('observed', int), ('classes', int), ('maxClasses', int), ('liveClasses', int),
    ('maxLiveClasses', int), ('classesOverflow', int), ('liveSkipped', int),
    ('stateUnreadable', int), ('errors', int), ('items', list),
]

# 1.7.2 (阶段 G): every entry of a unit's applied-parameter dictionary with its OWNER.
PARAMOWNERS_KEYS = [
    ('reads', int), ('errors', int), ('firstError', str), ('units', int),
    ('entriesSeen', int), ('entryReads', int), ('entriesDropped', int), ('budgetCapped', int),
    ('ownerNull', int), ('ownerSelf', int), ('ownerOther', int), ('keyOwnerNull', int),
    ('ownerErrors', int), ('crossChecked', int), ('mismatch', int), ('distinctOwners', int),
    ('maxEntriesPerRead', int), ('maxUnionRows', int), ('maxEntryReadsPerBattle', int),
    ('unionOverflow', int), ('rows', list),
]

# The row is (unit, target, type, value, ...) plus the OWNER, which is deliberately allowed to be null:
# "the game never populates Owner" is a RESULT this channel must be able to report, not an error. The
# two owner fields must still be PRESENT, because a missing field is indistinguishable from "not read".
# Added in the 1.7.2 rev2 walk and therefore present only from that build on: type-checked when
# present, never required -- requiring them would reject the first 1.7.2 export, which is a real file on
# disk that must stay readable. (Same lesson as the version-gated ROOT_REQUIRED list.)
PARAMOWNERS_OPTIONAL = [
    ('entriesTotal', int), ('ownerGetters', int),
]

PARAMOWNERS_ROW_KEYS = [
    ('unit', str), ('tgt', str), ('ty', str), ('val', int), ('vTgt', str), ('vTy', str),
    ('ref', str), ('firstT', (int, float)), ('lastT', (int, float)), ('seen', int),
]

# per-event keys emitted only when they apply
EVENT_OPTIONAL = [
    ('source', int), ('crit', bool), ('nominal', int), ('healCalc', bool), ('reversal', bool),
    ('atkTeam', int), ('vicTeam', int), ('friendly', bool),
    ('comp', str), ('comp2', str), ('comp3', str), ('comp4', str),
    ('statusDelta', str), ('inflicted', str), ('applier', str), ('triggers', list), ('calc', dict),
    # 1.5.0
    ('critObserved', int), ('hitMatch', int), ('calcHitType', int), ('calcEffectId', int),
    ('atkKey', int), ('vicKey', int), ('factId', int),
    # 1.5.2: the figure the matched damage-detail record carried. `hitMatch` is a verdict; without this
    # field the verdict could not be audited (5181/5220 best-effort on the 1.5.1 battle while the same
    # hits' independent `calc.theory` equalled `amount` exactly).
    ('hitValue', int),
    # 1.7.65: active skill state of the attacker at hit time ("as1"|"as2"|"os"|"sp"|"bom_sp"|"bom_as"|"normal").
    ('skillKind', str),
]

CALC_OPTIONAL = [
    # 1.7.4 (阶段 G): the givers of this hit extra attack power, in the full fold vocabulary.
    ('atkAdd', list),
    ('effectId', int), ('hitType', int), ('attackPower', int), ('power', int), ('ratio', (int, float)),
    ('base', int), ('attrMult', (int, float)), ('dealtMult', (int, float)), ('takenMult', (int, float)),
    ('knownMult', (int, float)), ('theory', int), ('applied', int), ('residual', (int, float)),
    ('defense', int), ('defenseKind', str), ('penetration', int), ('effectiveDefense', int),
    ('minRule', bool), ('absorbed', int), ('critRate', int), ('critDamageRate', int),
    ('vicBlocking', int), ('vicUnitBlocking', int), ('vicBlockCount', int),
    ('vicExtra', int), ('vicExtraText', str), ('vicBuffs', int), ('vicGive', int),
    ('vicGiveApplied', int), ('vicGiveText', str), ('madnessRatio', int), ('madnessOn', bool),
    # 1.7.9: whether the General/GivenTalent switch folded the granted 被伤害 entries on THIS hit. Present
    # only from 1.7.9 on; checked for type whenever it IS present, like every other optional per-hit key.
    ('givenFoldOn', bool),
    ('pair', str), ('pairTrusted', bool), ('pairCorroborated', bool), ('valueMatches', bool),
    # R108: the detached (脱手) signature -- `powLocked` = the same 计算威力 was read with >1 attack value,
    # `powReads` = how many distinct values. Both omitted in the ordinary case, so absence is not an error.
    ('powLocked', bool), ('powReads', int),
    # 1.5.0 (A1/A5)
    ('fold', list), ('cancel', list), ('responsibility', int), ('maxAbsorbed', int), ('foldDropped', int),
]

FACT_ITEM_KEYS = [
    ('id', int), ('hits', int), ('atk', int), ('vic', int), ('eff', int), ('ht', int),
    ('pair', str), ('known', (int, float)), ('resid', (int, float)),
]

# 1.5.2: the components the SIGNATURE is built from. `atk`/`vic` above are the representative INSTANCE
# (the one the class's single live read came from) and stopped being the identity in 1.5.2 -- a
# per-instance key was 1232 of the 1485 signatures and served no rule. Kept in their own list so the
# requirement is gated: a 1.5.0/1.5.1 export legitimately has no such key, and a checker that demanded
# one would flag the whole archive.
FACT_ITEM_KEYS_152 = [
    ('atkName', str), ('vicName', str), ('atkTeam', int), ('vicTeam', int),
]

FOLD_STEP_KEYS = [
    ('side', str), ('kind', str), ('origin', str), ('factor', (int, float)), ('label', str),
]

CANCEL_STEP_KEYS = [('origin', str), ('value', (int, float)), ('by', str), ('label', str)]

# ---------------------------------------------------------------------------------------------
# Phase E contribution section (optional; present from the version that ships it, absent in 1.5.5).
# An OPTIONAL section is still checked whenever it IS present: a reader that silently reads None out
# of a malformed contribution block is exactly the failure this file exists to prevent. Field names
# follow PROJECT-DIRECTION-AND-IMPLEMENTATION-PLAN section 5-E.
# ---------------------------------------------------------------------------------------------
CONTRIBUTION_REQUIRED = [
    ('schemaVersion', str), ('method', str), ('damageBasis', str),
    ('totalDamage', (int, float)), ('attributedDamage', (int, float)),
    ('unattributedDamage', (int, float)), ('coverage', dict),
    ('actors', list), ('rules', list), ('links', list),
]

# 1.7.11: receivedAssist is REQUIRED, not optional. The F5 table's new 被队友分走 column prints it, and
# the identity 直接打出 = 自身 + 被队友分走 (added below) needs it; a serializer that stopped writing it
# would otherwise make the column read as a measured 0. Every one of the 15 sections on disk has it.
# 1.7.12: the same-team split. Optional on disk (every section written before 1.7.12 lacks it) but
# validated whenever present -- see the identity check in _check_contribution.
CONTRIBUTION_ACTOR_OPTIONAL = [('friendly', (int, float)), ('friendlyHits', int), ('hostileDamage', (int, float)),
                               # R110: the part of directDamage no fold owner could take (see the identity below).
                               ('unattributedCredit', (int, float))]

CONTRIBUTION_ACTOR_KEYS = [
    ('key', int), ('name', str),
    ('directDamage', (int, float)), ('baseCredit', (int, float)),
    ('selfRuleCredit', (int, float)), ('assistCredit', (int, float)),
    ('receivedAssist', (int, float)), ('totalCredit', (int, float)),
]

CONTRIBUTION_RULE_KEYS = [
    ('ruleName', str), ('kind', str), ('side', str),
    ('hits', int), ('damageEquivalent', (int, float)),
]

CONTRIBUTION_LINK_KEYS = [('fromKey', int), ('toKey', int), ('amount', (int, float)), ('hits', int)]

CONTRIBUTION_COVERAGE_KEYS = [('creditedShare', (int, float)), ('unattributedShare', (int, float))]

# 1.7.8 (P0-B): schemaVersion 1.1. totalDamage changed MEANING (it is analyzableDealt now, not
# analyzableDealt + unattributed), so the new keys below are required only for plugin versions that
# write 1.1 -- every 1.0 file already on disk keeps validating under the legacy identity.
# None is a legal VALUE for the three ratios: their denominator can legitimately be undefined, and
# "not applicable" must never be published as a measured 0.
CONTRIB_SCHEMA_110 = (1, 1)      # the SECTION's own schemaVersion, which is the contract identity
CONTRIB_PLUGIN_110 = (1, 7, 8)   # fallback only, for a section that does not declare a version
COVERAGE_KEYS_110 = [
    ('excludedDamage', (int, float)),
    ('analysisDamageCoverage', (int, float, type(None))),
    ('creditCoverageWithinAnalyzed', (int, float, type(None))),
    ('overallAttributedCoverage', (int, float, type(None))),
]
LEDGER_KEYS = [
    ('totalsDealt', (int, float, type(None))), ('events', int), ('analyzableHits', int),
    ('outsideTeamHits', int), ('outsideTeamDealt', (int, float)),
    ('unknownAttackerHits', int), ('unknownAttackerDealt', (int, float)),
    ('eventSumAll', (int, float)), ('reconciliationGap', (int, float, type(None))),
]

# 1.7.13 (R61, schema 1.2): same-team damage (the ENEMY's 回復反転 / self-damage) left the analysed
# pool, so the ledger carries a THIRD bucket and the two identities gain a term. Required exactly when
# the section declares 1.2; every 1.0/1.1 section keeps validating under the old pair.
LEDGER_KEYS_120 = [('selfTeamHits', int), ('selfTeamDealt', (int, float))]
CONTRIB_SCHEMA_120 = (1, 2)
CONTRIB_PLUGIN_120 = (1, 7, 13)

# ---------------------------------------------------------------------------------------------
# R79 (1.7.29) takenBreakdown: the INCOMING side of the same events, split per VICTIM. It publishes no
# amount the session had not already recorded -- every number in it is `events[].nominal` and
# `events[].amount` re-partitioned -- so the thing worth checking here is not a total but the PARTITION:
# five dimensions (source, hit type, effect, attacker, status) that must each sum to the victim's nominal,
# plus the two amounts that deliberately belong to NO attacker bucket (same-team damage and hits whose
# attacker could not be resolved). Validated whenever present, like contribution, so a pre-R79 export
# still validates and a R79 export cannot silently lose the block.
# ---------------------------------------------------------------------------------------------
TAKEN_REQUIRED = [
    ('schemaVersion', str), ('method', str), ('basis', str),
    ('hits', int), ('nominal', (int, float)), ('taken', (int, float)), ('residual', (int, float)),
    ('friendly', (int, float)), ('friendlyHits', int),
    ('unknown', (int, float)), ('unknownHits', int), ('actors', list),
]

TAKEN_ACTOR_KEYS = [
    ('key', int), ('name', str), ('team', int), ('ally', bool), ('position', int),
    ('hits', int), ('nominal', (int, float)), ('taken', (int, float)), ('residual', (int, float)),
    ('friendly', (int, float)), ('friendlyHits', int),
    ('unknown', (int, float)), ('unknownHits', int),
    ('bySource', list), ('byHitType', list), ('byAttacker', list), ('byEffect', list), ('byStatus', list),
]

# ---------------------------------------------------------------------------------------------
# R99 (1.7.50) shieldTrace: the SAMPLED バリア timeline. Unlike every other section this one is not a
# re-partition of the events -- a shield that nullifies an attack stops it before the character's damage
# entry point runs, so the value exists ONLY as a timeline, and the timeline existed only in memory until
# this section was added (the runtime log is deleted at every launch). It publishes no damage, so the thing
# worth checking is not a total but the AUDIT: the two counters that make a gap visible, and the identity
# that ties the unit's absorbed total to the list of drops it is made of. A section whose counters were
# renamed, or whose `units` array quietly vanished, would agree with a sampler that had gone blind.
# ---------------------------------------------------------------------------------------------
SHIELD_REQUIRED = [
    ('schemaVersion', str), ('method', str), ('activeIntervalMs', int), ('idleIntervalMs', int),
    ('units', list),
]

# R99a (section schemaVersion 1.1, plugin 1.7.51): the party size and the units the sampler could NEVER
# read. Gated on the SECTION's own version, exactly like takenBreakdown's 1.1 -- the 1.7.50 exports are
# already on disk and must keep validating, and a reader must be able to tell from the file alone which
# contract it was written under.
SHIELD_REQUIRED_110 = [('sampledUnits', int), ('blindUnits', list)]

SHIELD_SCHEMAS = ('1.0', '1.1')
SHIELD_SCHEMA_110 = (1, 1)
SHIELD_PLUGIN_110 = (1, 7, 51)

# R99a: the allies the sampler could NEVER read. Named rather than counted, because the read goes through
# `TryCast<Character>` and there is no second route (`BattleObject` has no `Barrier`), so the name is the
# only thing that lets a reader check the claim against the party list in the same file.
SHIELD_BLIND_KEYS = [('key', int), ('name', str), ('kind', str)]

SHIELD_UNIT_KEYS = [
    ('key', int), ('name', str), ('samples', int), ('unreadable', int), ('dropped', int),
    ('everActive', bool), ('peak', int), ('lastActive', bool), ('lastLife', int),
    ('absorbed', int), ('absorbs', list),
]

SHIELD_ABSORB_KEYS = [('t', (int, float)), ('amount', int), ('kind', str), ('gap', (int, float))]

SHIELD_KINDS = ('absorbed', 'ended')

SHIELD_METHOD = 'sampled-barrier/1'

# R102 (diagnostic): giveTalentRaw -- the RAW entries of each victim's `m_giveTalentData`, captured per hit
# beside the fold they produced. Added to answer why the 城塞's -60% granted 被伤害 entry is multiplied by
# the chain but not by the game. It publishes no damage, so the thing worth checking is the AUDIT: the
# counters that make a truncated sample visible, plus two identities that keep the file self-consistent --
# `victims == len(units)`, and per unit `sum(variant.n) <= captures` (a variant cannot have been seen more
# times than its list was read). Optional when absent: the section is diagnostic and every export written
# before it stays valid.
GIVERAW_REQUIRED = [
    ('schemaVersion', str), ('method', str),
    ('reads', int), ('errors', int), ('entryReadErrors', int),
    ('victims', int), ('victimsDropped', int), ('variantsDropped', int), ('entriesDropped', int),
    ('maxVictims', int), ('maxEntriesPerVictim', int), ('units', list),
]
GIVERAW_METHOD = 'raw-give-list/1'
GIVERAW_UNIT_KEYS = [('name', str), ('team', int), ('captures', int), ('variants', list)]
GIVERAW_VARIANT_KEYS = [('n', int), ('firstT', (int, float)), ('lastT', (int, float)), ('entries', list)]
# R102e/f columns added as the probe learned more. They are OPTIONAL (a pre-R102e/f export that still has
# the section must keep validating -- the contract follows the data), but type-checked whenever present.
GIVERAW_VARIANT_OPTIONAL = [('raw', int)]
# Every field the probe reads, one per column: the four the fold uses (ty/p0..p2) plus the ones it does NOT
# (`give`, `del`, the trigger timing `tt`, the range `rng`, the AbilityTalent id `tid`, the activation
# counter `act`, `Talent.IsGiven` `giv`, the give index `gidx`) -- those extra columns ARE the point.
GIVERAW_ENTRY_KEYS = [
    ('i', int), ('ty', int), ('p0', int), ('p1', int), ('p2', int),
    ('give', bool), ('del', bool), ('tt', int), ('rng', int), ('tid', int),
    ('act', int), ('giv', bool), ('gidx', int),
    # R102b: the fields that could gate application but the fold never reads (`cond` is the prime suspect).
    ('cond', str), ('tac', int), ('abk', bool), ('rself', bool), ('mrange', bool), ('srange', bool),
    ('p3', int), ('apb', bool), ('play', bool), ('ask', int),
]
# R102e: `craw` = `cond` WITH the comparison operator + distinction number that `CondText` drops.
# R102f: `chk` = the GAME'S OWN verdict `InvokingCondition.Check(victim,null)`, `lim` = `CheckLimit(TalentData)`.
# All three are OPTIONAL (pre-R102e/f exports keep validating) but type-checked when present.
# R102j: `own` = the GIVER of this entry (`GiveTalentData.ownerAction` -> `TalentAction.Character` name),
# `ocraw` = that giver's own activate condition (`TalentAction.m_activateCondition`).
GIVERAW_ENTRY_OPTIONAL = [('craw', str), ('chk', bool), ('lim', bool), ('own', str), ('ocraw', str)]
# R102m: the same-team 伤害代偿 carriers (the -30%/-60% is substituted by an ALLY, so the victim's own list
# cannot show it). `p` is the 1060 param (30/60), `active` = that talent's condition (`IsOverSkillActivated`)
# at scan time. Optional like the other R102 columns; validated whenever present.
GIVERAW_SHARE_KEYS = [('name', str), ('team', int), ('p', int), ('active', bool), ('n', int),
                      ('firstT', (int, float)), ('lastT', (int, float))]
# R102n: the same timeline, signature-deduped, so a hit can be aligned to the 1060 tier in force at that moment.
GIVERAW_SHARETL_KEYS = [('n', int), ('firstT', (int, float)), ('lastT', (int, float)), ('sig', str)]

TAKEN_BUCKET_KEYS = [
    ('key', int), ('name', str), ('amount', (int, float)), ('hits', int), ('quality', str),
]

TAKEN_STATUS_KEYS = [
    ('status', str), ('applier', str), ('amount', (int, float)), ('hits', int),
]

# The position snapshot's closed vocabulary: 0 = the native read failed (the object was already gone),
# 1 = 前衛, 2 = 後衛. Anything else means a reader is inventing a position.
TAKEN_POSITIONS = (0, 1, 2)

# R80 (1.7.30): the SAME section with no bucket cap -- a dimension lists every bucket instead of folding
# its tail at 64. The shape is unchanged, so this is a version claim, not a new vocabulary: 1.0 means "a
# dimension may end in a folded 其余 row", 1.1 means "it cannot". A 1.1 section inside an older export is
# tolerated (a file is judged by the contract it declares), but a 1.7.30 export still claiming 1.0 is a
# rejection -- an R80 reader that sees 1.0 must not assume the rows add up to the victim's nominal.
TAKEN_SCHEMA_110 = (1, 1)
TAKEN_PLUGIN_110 = (1, 7, 30)
TAKEN_SCHEMAS = ('1.0', '1.1')


def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _check_fold_sides(d, ver, problems):
    """R62 (C): the fold list carries the SIDE of every factor; 1.7.14 made the two summary doubles agree
    with it (battle-wide EnemyTakes rules used to be multiplied into dealtMult). Verified offline BEFORE
    shipping by replaying the corpus with the factor moved: dealtMult == prod(atk steps) and
    takenMult == prod(vic steps) on all 197,533 fold-carrying hits of the live 82 exports, so this is an
    identity and not a hope. Version-gated (<= 1.7.13 bucketed it the other way on purpose) and skipped
    when the per-hit fold cap dropped a step."""
    if ver < (1, 7, 14):
        return
    for i, e in enumerate(d.get('events') or []):
        if not isinstance(e, dict):
            continue
        c = e.get('calc')
        if not isinstance(c, dict):
            continue
        folds = c.get('fold')
        if not isinstance(folds, list) or not folds or c.get('foldDropped'):
            continue
        dm, tm = c.get('dealtMult'), c.get('takenMult')
        if not (_isnum(dm) and _isnum(tm)):
            continue
        pa = pv = 1.0
        for st in folds:
            if not isinstance(st, dict) or not _isnum(st.get('factor')):
                continue
            if st.get('side') == 'atk':
                pa *= float(st['factor'])
            elif st.get('side') == 'vic':
                pv *= float(st['factor'])
        tol = 6e-4 * (abs(pa) + abs(pv)) + 1e-3
        if abs(float(dm) - pa) > tol:
            problems.append('events[%d].calc.dealtMult(%.4f) != prod(atk folds)(%.4f) [since 1.7.14]'
                            % (i, dm, pa))
        if abs(float(tm) - pv) > tol:
            problems.append('events[%d].calc.takenMult(%.4f) != prod(vic folds)(%.4f) [since 1.7.14]'
                            % (i, tm, pv))

# Absolute floor for the SUM identities. The plugin may emit integer-rounded values, and the three
# numbers in "attributed + unattributed = total" are rounded independently, so the worst-case gap is
# 1.5 units; 2.0 accepts that while still catching a real accounting bug (the self-test pins both
# directions: a 1.0-unit rounding gap must pass, a 100-unit gap must fail).
CONTRIB_TOL_ABS = 2.0
CONTRIB_TOL_REL = 1e-6


def _close(a, b):
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(a - b) <= max(CONTRIB_TOL_ABS, CONTRIB_TOL_REL * max(abs(a), abs(b)))


def _check_contribution(d, problems, cov):
    """Optional-section validation + the two value identities of the contribution model."""
    sec = d.get('contribution')
    if sec is None:
        cov['contribution'] = 'absent (pre-Phase-E export)'
        return
    if not isinstance(sec, dict):
        problems.append('contribution is not an object')
        return
    if 'error' in sec:
        problems.append('contribution reported an internal error (the export itself is intact): %s'
                        % str(sec.get('error'))[:200])
    for name, typ in CONTRIBUTION_REQUIRED:
        if name not in sec:
            problems.append('contribution.%s missing' % name)
        elif not isinstance(sec[name], typ):
            problems.append('contribution.%s type=%s want=%s'
                            % (name, type(sec[name]).__name__, _tname(typ)))
    cov['contribution.schemaVersion'] = sec.get('schemaVersion')
    cov['contribution.actors'] = len(sec.get('actors') or []) if isinstance(sec.get('actors'), list) else '?'
    cov['contribution.rules'] = len(sec.get('rules') or []) if isinstance(sec.get('rules'), list) else '?'
    cov['contribution.links'] = len(sec.get('links') or []) if isinstance(sec.get('links'), list) else '?'
    # value identity. Schema 1.1 defines totalDamage = analyzableDealt and keeps the real conservation
    # law, attributed + unattributed == analyzableDealt. The 1.0 form (attributed+unattributed==total)
    # only held because unattributed was 0 in every export that carried the section; a 1.1 file with a
    # non-zero unattributed pool MUST NOT be judged by it.
    # Key the gate on the SECTION's schemaVersion, not on the plugin version: the section is what carries
    # the contract, and a mismatch between the two must not be able to switch the checks off silently.
    # (A negative control caught exactly that: a 1.1 section inside a 1.7.6 file skipped every check.)
    _sec_ver = sec.get('schemaVersion')
    is_110 = (_ver_tuple(_sec_ver) >= CONTRIB_SCHEMA_110) if _sec_ver else \
        (_ver_tuple(d.get('version')) >= CONTRIB_PLUGIN_110)
    # R61 (1.7.13): schema 1.2 takes the same-team bucket out of analyzableDealt. Keyed on the SECTION
    # version with the plugin version as fallback, exactly like 1.1 above.
    is_120 = (_ver_tuple(_sec_ver) >= CONTRIB_SCHEMA_120) if _sec_ver else \
        (_ver_tuple(d.get('version')) >= CONTRIB_PLUGIN_120)
    tot, att, un = sec.get('totalDamage'), sec.get('attributedDamage'), sec.get('unattributedDamage')
    _cv0 = sec.get('coverage') if isinstance(sec.get('coverage'), dict) else {}
    if is_110:
        _az0 = _cv0.get('analyzableDealt')
        if _isnum(tot) and _isnum(_az0) and not _close(tot, _az0):
            problems.append('contribution.totalDamage(%.0f) != analyzableDealt(%.0f) [schema 1.1]'
                            % (tot, _az0))
        if _isnum(att) and _isnum(un) and _isnum(_az0) and not _close(att + un, _az0):
            problems.append('contribution identity broken [schema 1.1]: attributed(%.0f)+unattributed(%.0f) '
                            '!= analyzableDealt(%.0f)' % (att, un, _az0))
    elif _isnum(tot) and _isnum(att) and _isnum(un) and not _close(att + un, tot):
        problems.append('contribution identity broken: attributed(%.0f)+unattributed(%.0f) != total(%.0f)'
                        % (att, un, tot))
    cov['contribution.totalDamage'] = tot
    cov['contribution.attributedDamage'] = att
    cov['contribution.unattributedDamage'] = un
    # share identity
    cv = sec.get('coverage')
    if isinstance(cv, dict):
        for k, t in CONTRIBUTION_COVERAGE_KEYS:
            if k not in cv:
                problems.append('contribution.coverage.%s missing' % k)
            elif not isinstance(cv[k], t):
                problems.append('contribution.coverage.%s type=%s' % (k, type(cv[k]).__name__))
        cs, us = cv.get('creditedShare'), cv.get('unattributedShare')
        # P0-B: with an EMPTY analysed pool there is no share to add up to 1 -- the plugin writes 0/0
        # there, and "not applicable" must not be reported as a broken identity (schema 1.1).
        _az_share = cv.get('analyzableDealt')
        _share_applies = (not is_110) or (_isnum(_az_share) and _az_share > 0)
        if _share_applies and _isnum(cs) and _isnum(us) and abs(cs + us - 1.0) > 1e-6:
            problems.append('contribution share identity broken: credited+unattributed = %.9f' % (cs + us))
        cov['contribution.creditedShare'] = cs
        if is_110:
            _check_coverage_110(d, sec, cv, att, problems, cov, is_120)
    # per-entry shapes + per-actor value identity (first offender per list only: one bug, one line)
    actor_spec = list(CONTRIBUTION_ACTOR_KEYS)
    if is_120:
        # 1.2: the excluded same-team amount is part of the contract, not an optional extra.
        actor_spec += [('friendly', (int, float)), ('friendlyHits', int)]
    for key, spec in (('actors', actor_spec), ('rules', CONTRIBUTION_RULE_KEYS),
                      ('links', CONTRIBUTION_LINK_KEYS)):
        rows = sec.get(key)
        if not isinstance(rows, list) or not rows:
            continue
        bad = set()
        for row in rows:
            if not isinstance(row, dict):
                problems.append('contribution.%s[] entry is not an object' % key)
                break
            for k, t in spec:
                if k not in row:
                    if k not in bad:
                        bad.add(k)
                        problems.append('contribution.%s[] entry missing %s' % (key, k))
                elif not isinstance(row[k], t):
                    if k not in bad:
                        bad.add(k)
                        problems.append('contribution.%s[].%s type=%s' % (key, k, type(row[k]).__name__))
        if key == 'actors':
            for row in rows:
                if not isinstance(row, dict):
                    break
                b, s_, a, tc = (row.get('baseCredit'), row.get('selfRuleCredit'),
                                row.get('assistCredit'), row.get('totalCredit'))
                if all(isinstance(x, (int, float)) for x in (b, s_, a, tc)) and not _close(b + s_ + a, tc):
                    problems.append('contribution.actors[key=%s] identity broken: base+self+assist(%.0f) != total(%.0f)'
                                    % (row.get('key'), b + s_ + a, tc))
                    break
                # 1.7.12/schema 1.2: 直接打出 = 自身(基础+自身规则) + 被队友分走. R62 GATED IT ON is_120:
                # MEASURED 2026-10-06 over the live corpus, 49 of the 271 actor rows in 1.7.11 sections
                # violate it (up to 4%), while all 337 rows of the 1.2 sections satisfy it exactly. The
                # 1.1 form cannot hold in general: `directDamage` is what the actor dealt, and the part of
                # it taken by a TEAMMATE's rule is not on this row at all (it lands in that teammate's
                # `assistCredit`), so the identity only closed on the 17 sections it was measured on.
                # The identity that IS true for every version is checked just above: base+self+assist == total.
                dv, rv = row.get('directDamage'), row.get('receivedAssist')
                # R110: the row's own identity has FOUR terms, not three. `directDamage` is everything this
                # actor dealt; a fold share whose owner cannot be resolved is credited to NOBODY (it lands in
                # the section's unattributedDamage) but it is still part of what the actor dealt. MEASURED
                # 2026-10-20: 131 of 647 rows failed the three-term form, and in every file checked the sum
                # of those per-actor gaps equalled `unattributedDamage` EXACTLY (e.g. -17,136,268.8 vs
                # 17,136,268.8) -- i.e. the missing term WAS that pool. From 1.7.60 the row carries
                # `unattributedCredit`; older rows omit it (absence means 0), so there the check degrades to
                # the bound that is true for every version: credits can never EXCEED the damage dealt.
                uc = row.get('unattributedCredit')
                if is_120 and all(isinstance(x, (int, float)) for x in (b, s_, dv, rv)):
                    _uc = uc if isinstance(uc, (int, float)) else 0.0
                    if uc is not None or _ver_tuple(d.get('version', '0')) >= (1, 7, 60):
                        if not _close(b + s_ + rv + _uc, dv):
                            problems.append('contribution.actors[key=%s] identity broken: '
                                            'base+self+received+unattributed(%.0f) != direct(%.0f)'
                                            % (row.get('key'), b + s_ + rv + _uc, dv))
                            break
                    elif b + s_ + rv > dv + max(1.0, abs(dv) * 1e-6):
                        problems.append('contribution.actors[key=%s] credits exceed the damage: '
                                        'base+self+received(%.0f) > direct(%.0f)'
                                        % (row.get('key'), b + s_ + rv, dv))
                        break
                # 1.7.12: the same-team split of the actor's own hits. The three fields are OPTIONAL on
                # disk (the sections written before 1.7.12 do not carry them), so a missing field is not a
                # problem -- but a present one must be well typed and must CLOSE, or the new 自伤 column
                # and the JSON reader would be trusted to a number nothing checks.
                if not is_120:
                    for k, ty in CONTRIBUTION_ACTOR_OPTIONAL:
                        if k in row and not isinstance(row[k], ty):
                            problems.append('contribution.actors[].%s type=%s want=%s'
                                            % (k, type(row[k]).__name__, _tname(ty)))
                            break
                    else:
                        fr, ho = row.get('friendly'), row.get('hostileDamage')
                        if all(isinstance(x, (int, float)) for x in (fr, ho, dv)) and not _close(fr + ho, dv):
                            problems.append('contribution.actors[key=%s] identity broken: friendly+hostile(%.0f) != direct(%.0f)'
                                            % (row.get('key'), fr + ho, dv))
                            break
                # R62: NOT an identity under 1.2. `hits` is the actor's IN-POOL (enemy-facing) hits and
                # `friendlyHits` the same-team hits the contract EXCLUDES, i.e. two DISJOINT buckets, so
                # more same-team hits than in-pool hits is normal. MEASURED 2026-10-06 over the live
                # 103-export corpus: 26 real rows violate the old rule (1.7.13 x17, 1.7.15 x9; e.g. 24
                # same-team hits against 10 in-pool hits), all of them in the training ground. Kept for
                # <= 1.1 sections, where `hits` counted EVERY hit -- which is what it was measured on.
                fh, hh = row.get('friendlyHits'), row.get('hits')
                if (not is_120 and isinstance(fh, int) and not isinstance(fh, bool) and isinstance(hh, int)
                        and not isinstance(hh, bool) and fh > hh):
                    problems.append('contribution.actors[key=%s] friendlyHits(%d) > hits(%d)'
                                    % (row.get('key'), fh, hh))
                    break
            # R62: the two AGGREGATE identities that ARE true for 1.2 -- the per-actor rows PARTITION the
            # ledger's analysed pool. MEASURED 2026-10-06 on all 38 real 1.2 sections of the live corpus:
            # 0 mismatches for both. `friendlyHits` is deliberately NOT summed against
            # ledger.selfTeamHits: the ledger also counts same-team hits whose attacker is outside the
            # analysed pool (measured 61 vs 88 on one battle), so that sum is not an identity.
            if is_120:
                _led = sec.get('damageLedger') or {}
                _sh = 0
                _sd = 0.0
                _sh_ok = True
                for row in rows:
                    if not isinstance(row, dict):
                        _sh_ok = False
                        break
                    h = row.get('hits')
                    if isinstance(h, int) and not isinstance(h, bool):
                        _sh += h
                    else:
                        _sh_ok = False
                    dv_ = row.get('directDamage')
                    if isinstance(dv_, (int, float)) and not isinstance(dv_, bool):
                        _sd += dv_
                    else:
                        _sh_ok = False
                if _sh_ok and isinstance(_led.get('analyzableHits'), int) and _sh != _led['analyzableHits']:
                    problems.append('contribution actor hits sum(%d) != damageLedger.analyzableHits(%d) [schema 1.2]'
                                    % (_sh, _led['analyzableHits']))
                if _sh_ok and _isnum(_led.get('analyzableDealt')) and abs(_sd - float(_led['analyzableDealt'])) > CONTRIB_TOL_ABS:
                    problems.append('contribution actor directDamage sum(%.0f) != damageLedger.analyzableDealt(%.0f) [schema 1.2]'
                                    % (_sd, _led['analyzableDealt']))
                # R110: the rows must ALSO partition `coverage.analyzableDealt` -- every point of the analysed
                # pool was dealt by exactly one row. Checked separately because a section may omit
                # `damageLedger.analyzableDealt` (the selftest fixture does), and then the form above never
                # runs; MEASURED 2026-10-20: 30/30 live 1.2 sections close exactly on this one.
                _az_cov = (sec.get('coverage') or {}).get('analyzableDealt')
                if _sh_ok and _isnum(_az_cov) and abs(_sd - float(_az_cov)) > max(CONTRIB_TOL_ABS, abs(float(_az_cov)) * 1e-6):
                    problems.append('contribution actor directDamage sum(%.0f) != coverage.analyzableDealt(%.0f) [schema 1.2]'
                                    % (_sd, _az_cov))



def _check_coverage_110(d, sec, cv, attributed, problems, cov, is_120=False):
    """Schema 1.1 (P0-B): the coverage set, the damage ledger and the three ratios they publish.

    The ledger is deliberately THREE separate numbers (review NEXT-STEPS 0.3): excludedDamage is the
    model's own exclusion (an unresolvable attacker), outsideTeamDealt is out of scope by design, and
    reconciliationGap is what no bucket explains. The checker therefore asserts the two identities that
    make the split meaningful -- and it asserts them separately, so merging the buckets into one figure
    cannot pass by accident.
    """
    for k, t in COVERAGE_KEYS_110:
        if k not in cv:
            problems.append('contribution.coverage.%s missing [schema 1.1]' % k)
        elif not isinstance(cv[k], t):
            problems.append('contribution.coverage.%s type=%s' % (k, type(cv[k]).__name__))
    az = cv.get('analyzableDealt')
    led = sec.get('damageLedger')
    if not isinstance(led, dict):
        problems.append('contribution.damageLedger missing [schema 1.1]')
        return
    for k, t in LEDGER_KEYS:
        if k not in led:
            problems.append('contribution.damageLedger.%s missing' % k)
        elif not isinstance(led[k], t):
            problems.append('contribution.damageLedger.%s type=%s' % (k, type(led[k]).__name__))
    if is_120:
        # R61: the same-team bucket is what keeps the exclusion visible; it is required in 1.2.
        for k, t in LEDGER_KEYS_120:
            if k not in led:
                problems.append('contribution.damageLedger.%s missing [schema 1.2]' % k)
            elif not isinstance(led[k], t):
                problems.append('contribution.damageLedger.%s type=%s' % (k, type(led[k]).__name__))
    td = led.get('totalsDealt')
    out_d = led.get('outsideTeamDealt')
    unk_d = led.get('unknownAttackerDealt')
    exc = cv.get('excludedDamage')
    # excludedDamage must BE the unresolvable-attacker pool, not a merged bucket
    if _isnum(exc) and _isnum(unk_d) and not _close(exc, unk_d):
        problems.append('contribution.coverage.excludedDamage(%.0f) != damageLedger.unknownAttackerDealt(%.0f):'
                        ' excludedDamage must not be merged with out-of-scope damage' % (exc, unk_d))
    # totals.dealt is the game's own sum over actors: it covers both sides, but not the unroutable pool.
    # This compares TWO independent accumulators (per-event amounts here, per-actor DamageDealt in the
    # export), so the tolerance scales with the battle: measured on 1.7.6 battle_411001_20261004_115417
    # the difference is EXACTLY 0 (190,889,625 + 94,717 == 190,984,342), and 0.001% still catches a
    # dropped or double-counted bucket (which moves ~0.05% of a 200M battle, i.e. ~95,000 units).
    st_d = led.get('selfTeamDealt') if is_120 else 0.0
    # R107: totalsDealt is the game's own totals.dealt, which sums DamageDealt over the actors. A 回復反転
    # hit has no attacker, so the game never books it as dealt by anyone -- it appears in totals.taken only.
    # Subtracting selfTeam here (what R61 did) reported a gap that WAS the bucket: MEASURED 2026-10-18 on
    # quest 9999 (battle_9999_20261018_141957) analyzable 4,493,843 + outsideTeam 4,406,566 = 8,900,409 =
    # totals.dealt exactly, while selfTeam 1,837,481 made the sum 10,737,890 = totals.taken exactly.
    if _isnum(az) and _isnum(out_d) and _isnum(td):
        _ledger_tol = max(CONTRIB_TOL_ABS, 1e-5 * abs(td))
        _sum = az + out_d
        if abs(_sum - td) > _ledger_tol:
            problems.append('contribution ledger identity broken: analyzable(%.0f)+outsideTeam(%.0f) != totalsDealt(%.0f)'
                            % (az, out_d, td))
        else:
            # The published gap is DERIVED from these same buckets, so a non-zero gap next to a closing
            # identity means the producer subtracted something the total never contained (R107's bug).
            _gap = led.get('reconciliationGap')
            if _isnum(_gap) and abs(_gap) > _ledger_tol:
                problems.append('contribution ledger: reconciliationGap(%.0f) is not 0 while '
                                'analyzable+outsideTeam == totalsDealt(%.0f)' % (_gap, td))
        cov['contribution.ledgerDelta'] = _sum - td
    root_un = (d.get('totals') or {}).get('unattributedDamage')
    if _isnum(unk_d) and _isnum(root_un) and not _close(unk_d, root_un):
        problems.append('contribution ledger: unknownAttackerDealt(%.0f) != totals.unattributedDamage(%.0f)'
                        % (unk_d, root_un))
    ev, ah, oh, uh = led.get('events'), led.get('analyzableHits'), led.get('outsideTeamHits'), led.get('unknownAttackerHits')
    sh = led.get('selfTeamHits') if is_120 else 0
    _hit_ok = all(isinstance(x, int) and not isinstance(x, bool) for x in (ev, ah, oh, uh)) and \
        (not is_120 or (isinstance(sh, int) and not isinstance(sh, bool)))
    if _hit_ok and ev != ah + oh + uh + (sh if is_120 else 0):
        problems.append('contribution ledger hit identity broken: events(%d) != analyzable(%d)+outsideTeam(%d)+unknown(%d)%s'
                        % (ev, ah, oh, uh, ('+selfTeam(%d)' % sh) if is_120 else ''))
    # 1.7.9: tie the ledger's whole-event census to a KPI the GAME computes itself. Every other ledger
    # identity here compares numbers this plugin derived from the same event list, so a ledger that
    # quietly stopped covering part of the battle could keep them all self-consistent; totals.taken comes
    # from the game's own accounting and closes that hole. MEASURED 2026-10-04: totals.taken ==
    # totals.dealt + totals.unattributedDamage in 29/29 corpus exports, and damageLedger.eventSumAll ==
    # totals.taken in all 3 exports that carry a ledger. Both exact, so the tolerance is the same
    # battle-scaled one used above rather than a new knob.
    root_totals = d.get('totals') or {}
    tk = root_totals.get('taken')
    rd, ru = root_totals.get('dealt'), root_totals.get('unattributedDamage')
    # R107: same-team (回復反転) damage is TAKEN but never DEALT -- the effect has no attacker, so the
    # game books it in totals.taken only. It therefore belongs on the right-hand side.
    # MEASURED 2026-10-18 (quest 9999): taken 10,737,890 == dealt 8,900,409 + selfTeam 1,837,481 + 0.
    _taken_self = st_d if _isnum(st_d) else 0.0
    if _isnum(tk) and _isnum(rd) and _isnum(ru) and not _close(tk, rd + ru + _taken_self):
        problems.append('totals identity broken: taken(%.0f) != dealt(%.0f)+unattributedDamage(%.0f)%s'
                        % (tk, rd, ru, ('+selfTeam(%.0f)' % _taken_self) if _taken_self else ''))
    esum = led.get('eventSumAll')
    if _isnum(esum) and _isnum(tk):
        _esum_tol = max(CONTRIB_TOL_ABS, 1e-5 * abs(tk))
        if abs(esum - tk) > _esum_tol:
            problems.append('contribution ledger: eventSumAll(%.0f) != totals.taken(%.0f): the ledger must '
                            'account for exactly the damage the game itself reports as taken' % (esum, tk))
        cov['contribution.ledgerVsGameTaken'] = esum - tk
    for key, num_, den_, want_desc in (
            ('analysisDamageCoverage', az, td, 'analyzableDealt/totalsDealt'),
            ('creditCoverageWithinAnalyzed', attributed, az, 'attributedDamage/analyzableDealt'),
            ('overallAttributedCoverage', attributed, td, 'attributedDamage/totalsDealt')):
        got = cv.get(key)
        if _isnum(got) and _isnum(num_) and _isnum(den_) and den_:
            want = float(num_) / float(den_)
            if abs(got - want) > max(1e-4, 1e-4 * abs(want)):
                problems.append('contribution.coverage.%s = %.6f but %s = %.6f' % (key, got, want_desc, want))
        elif got is None and _isnum(den_) and den_:
            problems.append('contribution.coverage.%s is null but its denominator is known' % key)
    cov['contribution.analysisDamageCoverage'] = cv.get('analysisDamageCoverage')
    cov['contribution.damageLedger.gap'] = led.get('reconciliationGap')


def _taken_bucket_sum(rows):
    """Sum of a dimension's bucket amounts, or None if a row is malformed (the type check already said so)."""
    total = 0
    for row in rows:
        if not isinstance(row, dict) or not _isnum(row.get('amount')):
            return None
        total += row['amount']
    return total


def _check_taken(d, problems, cov):
    """Optional-section validation + the partition identities of the R79 incoming damage split."""
    sec = d.get('takenBreakdown')
    if sec is None:
        cov['takenBreakdown'] = 'absent (pre-R79 export)'
        return
    if not isinstance(sec, dict):
        problems.append('takenBreakdown is not an object')
        return
    if 'error' in sec:
        problems.append('takenBreakdown reported an internal error (the export itself is intact): %s'
                        % str(sec.get('error'))[:200])
    for name, typ in TAKEN_REQUIRED:
        if name not in sec:
            problems.append('takenBreakdown.%s missing' % name)
        elif not isinstance(sec[name], typ):
            problems.append('takenBreakdown.%s type=%s want=%s'
                            % (name, type(sec[name]).__name__, _tname(typ)))
    # The contract travels IN the section, so a reader never has to know which round wrote the file.
    if sec.get('method') != 'by-event/1':
        problems.append('takenBreakdown.method=%r (want by-event/1)' % (sec.get('method'),))
    if sec.get('basis') != 'nominal':
        problems.append('takenBreakdown.basis=%r (want nominal: the split runs over the game-invoked '
                        'nominal, not over the published taken)' % (sec.get('basis'),))
    cov['takenBreakdown.schemaVersion'] = sec.get('schemaVersion')
    # R80 (1.7.30): the section stops folding a dimension's tail at 64 buckets, which changes what the
    # rows MEAN -- before, a dimension could end in a 其余 row and a reader had to treat the list as
    # partial; after, every bucket is present. Keyed on the section's own version (the contract travels
    # with the data), with the plugin version as the fallback for a section that omits the claim.
    _tsec_ver = sec.get('schemaVersion')
    if isinstance(_tsec_ver, str) and _tsec_ver not in TAKEN_SCHEMAS:
        problems.append('takenBreakdown.schemaVersion=%r is not one of %s' % (_tsec_ver, list(TAKEN_SCHEMAS)))
    else:
        _t110 = (_ver_tuple(_tsec_ver) >= TAKEN_SCHEMA_110) if _tsec_ver else \
            (_ver_tuple(d.get('version', '0')) >= TAKEN_PLUGIN_110)
        if not _t110 and _ver_tuple(d.get('version', '0')) >= TAKEN_PLUGIN_110:
            problems.append('takenBreakdown.schemaVersion=%r but a %s export must declare 1.1: an R80 '
                            'reader must not assume a dimension is complete'
                            % (_tsec_ver, d.get('version')))
    cov['takenBreakdown.hits'] = sec.get('hits')
    cov['takenBreakdown.nominal'] = sec.get('nominal')

    nominal, taken, residual = sec.get('nominal'), sec.get('taken'), sec.get('residual')
    if _isnum(nominal) and _isnum(taken) and _isnum(residual) and not _close(nominal, taken + residual):
        problems.append('takenBreakdown identity broken: taken(%.0f)+residual(%.0f) != nominal(%.0f)'
                        % (taken, residual, nominal))

    actors = sec.get('actors')
    if not isinstance(actors, list):
        actors = []
    cov['takenBreakdown.actors'] = len(actors)
    sums = {'nominal': 0.0, 'taken': 0.0, 'residual': 0.0, 'friendly': 0.0, 'unknown': 0.0, 'hits': 0}
    for i, a in enumerate(actors):
        if not isinstance(a, dict):
            problems.append('takenBreakdown.actors[%d] is not an object' % i)
            continue
        for k, t in TAKEN_ACTOR_KEYS:
            if k not in a:
                problems.append('takenBreakdown.actors[%d] missing %s' % (i, k))
            elif not isinstance(a[k], t):
                problems.append('takenBreakdown.actors[%d].%s type=%s want=%s'
                                % (i, k, type(a[k]).__name__, _tname(t)))
        if a.get('position') not in TAKEN_POSITIONS:
            problems.append('takenBreakdown.actors[%d].position=%r is not one of %s'
                            % (i, a.get('position'), list(TAKEN_POSITIONS)))
        for k in ('nominal', 'taken', 'residual', 'friendly', 'unknown'):
            if _isnum(a.get(k)):
                sums[k] += a[k]
        if isinstance(a.get('hits'), int):
            sums['hits'] += a['hits']
        if isinstance(a.get('friendlyHits'), int) and isinstance(a.get('hits'), int) \
                and a['friendlyHits'] > a['hits']:
            problems.append('takenBreakdown.actors[%d] friendlyHits(%d) > hits(%d)'
                            % (i, a['friendlyHits'], a['hits']))
        if isinstance(a.get('unknownHits'), int) and isinstance(a.get('hits'), int) \
                and a['unknownHits'] > a['hits']:
            problems.append('takenBreakdown.actors[%d] unknownHits(%d) > hits(%d)'
                            % (i, a['unknownHits'], a['hits']))
        if _isnum(a.get('nominal')) and _isnum(a.get('taken')) and _isnum(a.get('residual')) \
                and not _close(a['nominal'], a['taken'] + a['residual']):
            problems.append('takenBreakdown.actors[%d] identity broken: taken(%.0f)+residual(%.0f) '
                            '!= nominal(%.0f)' % (i, a['taken'], a['residual'], a['nominal']))
        if _isnum(a.get('nominal')):
            for dim in ('bySource', 'byHitType', 'byEffect'):
                rows = a.get(dim)
                if not isinstance(rows, list):
                    continue
                sub = _taken_bucket_sum(rows)
                if sub is not None and not _close(a['nominal'], sub):
                    problems.append('takenBreakdown.actors[%d].%s sums to %.0f but the victim nominal is '
                                    '%.0f: the partition must cover the whole victim total'
                                    % (i, dim, sub, a['nominal']))
            rows = a.get('byAttacker')
            if isinstance(rows, list):
                sub = _taken_bucket_sum(rows)
                if sub is not None and _isnum(a.get('friendly')) and _isnum(a.get('unknown')) \
                        and not _close(a['nominal'], sub + a['friendly'] + a['unknown']):
                    problems.append('takenBreakdown.actors[%d]: byAttacker(%.0f)+friendly(%.0f)+unknown(%.0f)'
                                    ' != nominal(%.0f)'
                                    % (i, sub, a['friendly'], a['unknown'], a['nominal']))
        for dim, keys in (('bySource', TAKEN_BUCKET_KEYS), ('byHitType', TAKEN_BUCKET_KEYS),
                          ('byAttacker', TAKEN_BUCKET_KEYS), ('byEffect', TAKEN_BUCKET_KEYS),
                          ('byStatus', TAKEN_STATUS_KEYS)):
            rows = a.get(dim)
            if not isinstance(rows, list):
                continue
            for j, row in enumerate(rows):
                if not isinstance(row, dict):
                    problems.append('takenBreakdown.actors[%d].%s[%d] is not an object' % (i, dim, j))
                    continue
                for k, t in keys:
                    if k not in row:
                        problems.append('takenBreakdown.actors[%d].%s[%d] missing %s' % (i, dim, j, k))
                    elif not isinstance(row[k], t):
                        problems.append('takenBreakdown.actors[%d].%s[%d].%s type=%s'
                                        % (i, dim, j, k, type(row[k]).__name__))
                # The quality marker is a contract, not decoration: "" means every hit in this bucket was
                # resolved from the objects themselves; anything else is a best-effort fallback count.
                if dim != 'byStatus' and isinstance(row.get('quality'), str) and row['quality'] \
                        and not row['quality'].startswith('近似 '):
                    problems.append('takenBreakdown.actors[%d].%s[%d].quality=%r (want "" or 近似 a/h)'
                                    % (i, dim, j, row['quality']))
    for k in ('nominal', 'taken', 'residual', 'friendly', 'unknown'):
        if _isnum(sec.get(k)) and not _close(sec[k], sums[k]):
            problems.append('takenBreakdown.%s(%.0f) != sum over actors(%.0f)' % (k, sec[k], sums[k]))
    if isinstance(sec.get('hits'), int) and sec['hits'] != sums['hits']:
        problems.append('takenBreakdown.hits(%d) != sum over actors(%d)' % (sec['hits'], sums['hits']))
    if isinstance(sec.get('friendlyHits'), int) and isinstance(sec.get('unknownHits'), int):
        cov['takenBreakdown.friendlyHits'] = sec['friendlyHits']
        cov['takenBreakdown.unknownHits'] = sec['unknownHits']


# R103 (1.7.56): the sampled max-HP (耐久) timeline. Like shieldTrace it publishes no damage -- it is the
# only durable record of a max-HP change (the game emits no event for a 耐久 buff), and the runtime log is
# deleted at every launch, so without it "why did this HP% jump" can never be checked after the fact.
HP_REQUIRED = [('schemaVersion', str), ('method', str), ('intervalMs', int), ('sampledUnits', int),
               ('units', list)]
HP_METHOD = 'sampled-maxlife/1'
HP_UNIT_KEYS = [('key', int), ('name', str), ('firstMax', int), ('lastMax', int), ('unreadable', int),
                ('dropped', int), ('changes', list)]
HP_CHANGE_KEYS = [('t', (int, float)), ('from', int), ('to', int), ('delta', int)]


def _check_hp(d, problems, cov):
    """Optional-section validation for the R103 sampled max-HP (耐久) timeline."""
    sec = d.get('hpTrace')
    if sec is None:
        cov['hpTrace'] = 'absent (pre-R103 export)'
        return
    if not isinstance(sec, dict):
        problems.append('hpTrace is not an object')
        return
    if 'error' in sec:
        problems.append('hpTrace reported an internal error (the export itself is intact): %s'
                        % str(sec.get('error'))[:200])
    for name, typ in HP_REQUIRED:
        if name not in sec:
            problems.append('hpTrace.%s missing' % name)
        elif not isinstance(sec[name], typ):
            problems.append('hpTrace.%s type=%s want=%s' % (name, type(sec[name]).__name__, _tname(typ)))
    if sec.get('method') != HP_METHOD:
        problems.append('hpTrace.method=%r (want %s)' % (sec.get('method'), HP_METHOD))
    cov['hpTrace.schemaVersion'] = sec.get('schemaVersion')
    v = sec.get('intervalMs')
    if isinstance(v, int) and not isinstance(v, bool) and v <= 0:
        problems.append('hpTrace.intervalMs=%r must be positive' % v)
    units = sec.get('units')
    if not isinstance(units, list):
        units = []
    cov['hpTrace.units'] = len(units)
    total_changes = 0
    for i, u in enumerate(units):
        if not isinstance(u, dict):
            problems.append('hpTrace.units[%d] is not an object' % i)
            continue
        for k, t in HP_UNIT_KEYS:
            if k not in u:
                problems.append('hpTrace.units[%d] missing %s' % (i, k))
            elif not _typ_ok(u[k], t):
                problems.append('hpTrace.units[%d].%s type=%s want=%s'
                                % (i, k, type(u[k]).__name__, _tname(t)))
        for k in ('unreadable', 'dropped'):
            v = u.get(k)
            if isinstance(v, int) and not isinstance(v, bool) and v < 0:
                problems.append('hpTrace.units[%d].%s=%d is negative' % (i, k, v))
        chs = u.get('changes')
        if not isinstance(chs, list):
            chs = []
        total_changes += len(chs)
        for j, c in enumerate(chs):
            if not isinstance(c, dict):
                problems.append('hpTrace.units[%d].changes[%d] is not an object' % (i, j))
                continue
            for k, t in HP_CHANGE_KEYS:
                if k not in c:
                    problems.append('hpTrace.units[%d].changes[%d] missing %s' % (i, j, k))
                elif not _typ_ok(c[k], t):
                    problems.append('hpTrace.units[%d].changes[%d].%s type=%s want=%s'
                                    % (i, j, k, type(c[k]).__name__, _tname(t)))
            # The delta must be the signed difference the two maxima state -- a writer that recorded a
            # change but mis-signed it would otherwise agree with a broken timeline.
            fr, to, de = c.get('from'), c.get('to'), c.get('delta')
            if (isinstance(fr, int) and isinstance(to, int) and isinstance(de, int)
                    and not isinstance(fr, bool) and not isinstance(to, bool) and not isinstance(de, bool)
                    and de != to - fr):
                problems.append('hpTrace.units[%d].changes[%d] delta(%s) != to-from(%s)'
                                % (i, j, de, to - fr))
    cov['hpTrace.changes'] = total_changes


# R101 (1.7.61): the 技能时间表 (skill activation timeline) as data. This one is not about a missing value:
# the activation stamps already existed, but only as an in-memory list and as TEXT in the runtime log, and
# RuntimeLog.Init() deletes that log at every launch -- MEASURED 2026-11-01: a 2,462-hit export carried
# `atkAddProbe`, `hpTrace`, `shieldTrace` and no row saying WHEN any skill fired, so a timing question about
# a finished battle could only be answered by reverse-engineering the attack-power ladder. The section is
# AUDIT ONLY (it publishes no damage), and these checks exist so a file can be read as evidence:
#   * `n` must equal the length of `t` -- a count that disagrees with its own array is a writing bug;
#   * `n + merged` must equal `events` -- the fold is never hidden, so a row that swallowed activations has
#     to say how many, and no activation may vanish between the counter and the stamps;
#   * `cells` counts the stamps that absorbed a fold, so it can never exceed `merged` (nor `n`);
#   * consecutive stamps are at least their skill's own cooldown apart by construction (the fold's floor is
#     0.25 s), so they must be STRICTLY ascending -- two stamps at the same instant would mean the fold did
#     not run on a real activation;
#   * every attempt row must have a row with the same identity and the row's `tries` must equal the attempt
#     count: the tallies are attached to the rows by the same policy call the panel makes, so a mismatch
#     means the file says "25 failed tries" and the timeline claims none of them.
SKILLTL_REQUIRED = [('schemaVersion', str), ('method', str), ('cmd', int), ('skl', int), ('tries', int),
                    ('foreign', int), ('dropped', int), ('droppedAttemptRows', int),
                    ('clockShift', (int, float)), ('rows', list), ('attemptRows', list)]
SKILLTL_METHOD = 'skill-activation/1'
SKILLTL_ROW_KEYS = [('unit', str), ('skill', str), ('kind', str), ('type', int), ('cool', (int, float)),
                    ('n', int), ('t', list), ('merged', int), ('events', int), ('cells', int),
                    ('tries', int), ('med', (int, float)), ('ch', list), ('desc', str)]
SKILLTL_ATTEMPT_KEYS = [('unit', str), ('skill', str), ('kind', str), ('type', int), ('count', int)]
SKILLTL_COUNTERS = ('cmd', 'skl', 'tries', 'foreign', 'dropped', 'droppedAttemptRows')
SKILLTL_KIND = {0: '技能', 1: '特殊', 2: '奥义', 3: '自动1', 4: '自动2'}
#: The writer cuts `desc` at `SkillTimelineProbe.DescChars`; a longer string means the cut was bypassed.
SKILLTL_DESC_CHARS = 160


# ---------------------------------------------------------------------------------------------
# R114 (1.7.62): the overflow census.
#
# WHY IT IS A FILE CONTRACT AND NOT A LOG LINE. The question it exists for ("should a hit's damage be
# the overflow, the nominal, or the landed part?") is decided from SUMS, and the sums are the only place
# the three definitions can be compared. A writer that mislabels one of them, or that counts a call twice,
# would produce a file that agrees with itself and disagrees with every battle. So the identities below are
# asserted, not eyeballed:
#   * `oversized <= calls`, `withheld <= oversized` -- a bucket can never exceed its parent;
#   * `landedCorroborated`/`nominalCorroborated` <= `lifeReadable` -- the corroboration counts a subset;
#   * `lifeMismatch <= oversized` -- only oversized calls can mismatch;
#   * the total `landed <= nominal` (landed is `nominal - result`, floored at 0, per call);
#   * every row's `landed` equals `max(0, nominal - result)`, and a row that carries both Life readings
#     must have `lifeDrop == lifeBefore - lifeAfter` (the row is the spot-check of the sums).
# ---------------------------------------------------------------------------------------------
OVZ_REQUIRED = [('schemaVersion', str), ('method', str), ('enabled', bool), ('calls', int),
                ('oversized', int), ('withheld', int), ('published', int), ('nominal', int),
                ('result', int), ('landed', int), ('lifeReadable', int), ('lifeDrop', int),
                ('landedCorroborated', int), ('nominalCorroborated', int), ('lifeMismatch', int),
                ('rowsDropped', int), ('maxRows', int), ('rows', list)]
OVZ_METHOD = 'published-vs-landed/1'
OVZ_METHODS = ('published-vs-landed/1', 'published-vs-landed/2')
OVZ_OPTIONAL_V2 = [('legacyPublished', int), ('lifeHealed', int)]
OVZ_ROW_REQUIRED = [('t', (int, float)), ('victim', str), ('nominal', int), ('result', int),
                    ('landed', int)]
OVZ_ROW_OPTIONAL = [('lifeBefore', (int, type(None))), ('lifeAfter', (int, type(None))),
                    ('lifeDrop', int)]


def _check_overflow_census(d, problems, cov):
    sec = d.get('overflowCensus')
    if sec is None:
        cov['overflowCensus'] = 'absent (pre-R114 export)'
        return
    if not isinstance(sec, dict):
        problems.append('overflowCensus is not an object')
        return
    if 'error' in sec:
        problems.append('overflowCensus reported an internal error (the export itself is intact): %s'
                        % str(sec.get('error'))[:200])
    for name, typ in OVZ_REQUIRED:
        if name not in sec:
            problems.append('overflowCensus.%s missing' % name)
        elif not _typ_ok(sec[name], typ):
            problems.append('overflowCensus.%s type=%s want=%s'
                            % (name, type(sec[name]).__name__, _tname(typ)))
    method = sec.get('method')
    if method not in OVZ_METHODS:
        problems.append('overflowCensus.method=%r (want one of %s)' % (method, list(OVZ_METHODS)))
    cov['overflowCensus.schemaVersion'] = sec.get('schemaVersion')
    cov['overflowCensus.method'] = method
    is_v2 = (method == 'published-vs-landed/2') or (_ver_tuple(d.get('version', '0')) >= (1, 7, 64))
    for name, typ in OVZ_OPTIONAL_V2:
        if name not in sec:
            if is_v2:
                problems.append('overflowCensus.%s missing (required in published-vs-landed/2 / >=1.7.64)' % name)
        elif not _typ_ok(sec[name], typ):
            problems.append('overflowCensus.%s type=%s want=%s'
                            % (name, type(sec[name]).__name__, _tname(typ)))
    for k in ('calls', 'oversized', 'withheld', 'published', 'legacyPublished', 'nominal', 'result', 'landed',
              'lifeReadable', 'landedCorroborated', 'nominalCorroborated',
              'lifeMismatch', 'lifeHealed', 'rowsDropped', 'maxRows'):
        v = sec.get(k)
        if isinstance(v, int) and not isinstance(v, bool) and v < 0:
            problems.append('overflowCensus.%s=%d is negative' % (k, v))
    def _n(k):
        v = sec.get(k)
        return v if isinstance(v, int) and not isinstance(v, bool) else None
    calls, over = _n('calls'), _n('oversized')
    if None not in (calls, over) and over > calls:
        problems.append('overflowCensus.oversized=%d > calls=%d' % (over, calls))
    if None not in (over, _n('withheld')) and _n('withheld') > over:
        problems.append('overflowCensus.withheld=%d > oversized=%d' % (_n('withheld'), over))
    if None not in (over, _n('lifeMismatch')) and _n('lifeMismatch') > over:
        problems.append('overflowCensus.lifeMismatch=%d > oversized=%d' % (_n('lifeMismatch'), over))
    for k in ('landedCorroborated', 'nominalCorroborated', 'lifeHealed'):
        if None not in (_n(k), _n('lifeReadable')) and _n(k) > _n('lifeReadable'):
            problems.append('overflowCensus.%s=%d > lifeReadable=%d' % (k, _n(k), _n('lifeReadable')))
    if None not in (_n('landed'), _n('nominal')) and _n('landed') > _n('nominal'):
        problems.append('overflowCensus.landed=%d > nominal=%d (landed is a floor of nominal-result)'
                        % (_n('landed'), _n('nominal')))
    if is_v2 and None not in (_n('published'), _n('landed')) and _n('published') != _n('landed'):
        problems.append('overflowCensus.published=%d != landed=%d in published-vs-landed/2'
                        % (_n('published'), _n('landed')))

    rows = sec.get('rows')
    if not isinstance(rows, list):
        problems.append('overflowCensus.rows is not a list')
        rows = []
    cov['overflowCensus.rows'] = len(rows)
    mx = _n('maxRows')
    if mx is not None and len(rows) > mx:
        problems.append('overflowCensus has %d rows but maxRows=%d' % (len(rows), mx))
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            problems.append('overflowCensus.rows[%d] is not an object' % i)
            continue
        for k, t in OVZ_ROW_REQUIRED:
            if k not in r:
                problems.append('overflowCensus.rows[%d] missing %s' % (i, k))
            elif not _typ_ok(r[k], t):
                problems.append('overflowCensus.rows[%d].%s type=%s want=%s'
                                % (i, k, type(r[k]).__name__, _tname(t)))
        for k, t in OVZ_ROW_OPTIONAL:
            if k in r and not _typ_ok(r[k], t):
                problems.append('overflowCensus.rows[%d].%s type=%s want=%s'
                                % (i, k, type(r[k]).__name__, _tname(t)))
        nom, res, landed = r.get('nominal'), r.get('result'), r.get('landed')
        if all(isinstance(x, int) and not isinstance(x, bool) for x in (nom, res, landed)):
            want = nom - res if nom - res > 0 else 0
            if landed != want:
                problems.append('overflowCensus.rows[%d].landed=%d but max(0, nominal-result)=%d'
                                % (i, landed, want))
        lb, la = r.get('lifeBefore'), r.get('lifeAfter')
        if isinstance(lb, int) and isinstance(la, int) and isinstance(r.get('lifeDrop'), int):
            if r['lifeDrop'] != lb - la:
                problems.append('overflowCensus.rows[%d].lifeDrop=%d but lifeBefore-lifeAfter=%d'
                                % (i, r['lifeDrop'], lb - la))


def _ovz_fixture():
    """One oversized hit (the measured ショゴス one) plus one call that fits."""
    return {
        'schemaVersion': '1.0', 'method': OVZ_METHOD, 'enabled': True,
        'calls': 2, 'oversized': 1, 'withheld': 0,
        'published': 76015 + 397575, 'nominal': 576015 + 397575, 'result': 76015,
        'landed': 500000 + 397575, 'lifeReadable': 2, 'lifeDrop': 500000 + 397575,
        'landedCorroborated': 2, 'nominalCorroborated': 1, 'lifeMismatch': 0,
        'rowsDropped': 0, 'maxRows': 256,
        'rows': [{'t': 27.57, 'victim': 'ショゴス', 'nominal': 576015, 'result': 76015,
                  'lifeBefore': 500000, 'lifeAfter': 500000, 'landed': 500000, 'lifeDrop': 0}],
    }


def _check_skilltl_rows(rows, label, problems):
    """Shared row validator for both skillTimeline.rows and skillTimeline.enemyRows."""
    by_ident = {}
    stamps_total = 0
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            problems.append('%s[%d] is not an object' % (label, i))
            continue
        for k, t in SKILLTL_ROW_KEYS:
            if k not in r:
                problems.append('%s[%d] missing %s' % (label, i, k))
            elif not _typ_ok(r[k], t):
                problems.append('%s[%d].%s type=%s want=%s'
                                % (label, i, k, type(r[k]).__name__, _tname(t)))
        ident = (r.get('unit'), r.get('skill'), r.get('type'))
        if ident in by_ident:
            problems.append('%s[%d] repeats identity %r (%s[%d]): the panel groups by it'
                            % (label, i, ident, label, by_ident[ident]))
        else:
            by_ident[ident] = i
        want_kind = SKILLTL_KIND.get(r.get('type'))
        if want_kind is not None and r.get('kind') != want_kind:
            problems.append('%s[%d].kind=%r but type=%r means %r'
                            % (label, i, r.get('kind'), r.get('type'), want_kind))
        for k in ('n', 'merged', 'cells', 'events', 'tries', 'cool', 'med'):
            v = r.get(k)
            if _isnum(v) and v < 0:
                problems.append('%s[%d].%s=%s is negative' % (label, i, k, v))
        stamps = r.get('t')
        if not isinstance(stamps, list):
            stamps = []
        stamps_total += len(stamps)
        n, merged, events, cells = r.get('n'), r.get('merged'), r.get('events'), r.get('cells')
        if isinstance(n, int) and not isinstance(n, bool):
            if n != len(stamps):
                problems.append('%s[%d].n=%d but t has %d stamps' % (label, i, n, len(stamps)))
            if isinstance(merged, int) and not isinstance(merged, bool) \
                    and isinstance(events, int) and not isinstance(events, bool) \
                    and n + merged != events:
                problems.append('%s[%d] %d stamps + %d folded != %d events: an activation '
                                'went missing between the counter and the stamps' % (label, i, n, merged, events))
            if isinstance(cells, int) and not isinstance(cells, bool):
                if cells > n:
                    problems.append('%s[%d].cells=%d > stamps(%d)' % (label, i, cells, n))
                if isinstance(merged, int) and not isinstance(merged, bool) and cells > merged:
                    problems.append('%s[%d].cells=%d > merged(%d): a cell claims a fold '
                                    'that the tally says never happened' % (label, i, cells, merged))
            if n == 0 and not (isinstance(r.get('tries'), int) and r.get('tries', 0) > 0):
                problems.append('%s[%d] has no stamps and no attempts: an empty row is '
                                'not a finding' % (label, i))
        prev = None
        for j, t in enumerate(stamps):
            if not _isnum(t):
                problems.append('%s[%d].t[%d] type=%s' % (label, i, j, type(t).__name__))
                continue
            if t < 0:
                problems.append('%s[%d].t[%d]=%s is negative' % (label, i, j, t))
            if prev is not None and not (t > prev):
                problems.append('%s[%d].t[%d]=%s is not after %s: the fold must keep '
                                'consecutive stamps at least one cooldown apart' % (label, i, j, t, prev))
            prev = t
        if isinstance(n, int) and not isinstance(n, bool):
            med = r.get('med')
            if n >= 2 and _isnum(med) and not med > 0:
                problems.append('%s[%d].med=%s with %d stamps: a median gap of zero means '
                                'the fold published the same instant twice' % (label, i, med, n))
            if n < 2 and _isnum(med) and med != 0:
                problems.append('%s[%d].med=%s with %d stamps (a single stamp has no gap)'
                                % (label, i, med, n))
        desc = r.get('desc')
        if isinstance(desc, str):
            if len(desc) > SKILLTL_DESC_CHARS:
                problems.append('%s[%d].desc is %d chars (the writer cuts at %d)'
                                % (label, i, len(desc), SKILLTL_DESC_CHARS))
            if '\n' in desc or '\r' in desc:
                problems.append('%s[%d].desc contains a raw line break (the writer folds '
                                'them to spaces)' % (label, i))
    return by_ident, stamps_total


def _check_skill_timeline(d, problems, cov):
    """Optional-section validation for the R101 技能时间表 (skill activation) section."""
    sec = d.get('skillTimeline')
    if sec is None:
        cov['skillTimeline'] = 'absent (pre-R101 export)'
        return
    if not isinstance(sec, dict):
        problems.append('skillTimeline is not an object')
        return
    if 'error' in sec:
        problems.append('skillTimeline reported an internal error (the export itself is intact): %s'
                        % str(sec.get('error'))[:200])
    for name, typ in SKILLTL_REQUIRED:
        if name not in sec:
            problems.append('skillTimeline.%s missing' % name)
        elif not _typ_ok(sec[name], typ):
            problems.append('skillTimeline.%s type=%s want=%s'
                            % (name, type(sec[name]).__name__, _tname(typ)))
    if sec.get('method') != SKILLTL_METHOD:
        problems.append('skillTimeline.method=%r (want %s)' % (sec.get('method'), SKILLTL_METHOD))
    cov['skillTimeline.schemaVersion'] = sec.get('schemaVersion')
    for k in SKILLTL_COUNTERS:
        v = sec.get(k)
        if isinstance(v, int) and not isinstance(v, bool) and v < 0:
            problems.append('skillTimeline.%s=%d is negative' % (k, v))
    sh = sec.get('clockShift')
    if _isnum(sh) and sh != sh:  # NaN
        problems.append('skillTimeline.clockShift is NaN')

    rows = sec.get('rows')
    if not isinstance(rows, list):
        rows = []
    cov['skillTimeline.rows'] = len(rows)
    by_ident, stamps_total = _check_skilltl_rows(rows, 'skillTimeline.rows', problems)
    cov['skillTimeline.stamps'] = stamps_total

    # P2 (1.7.63): optional enemyRows[], emitted ONLY when non-empty (SkillTimelineWriter.cs).
    if 'enemyRows' in sec:
        erows = sec.get('enemyRows')
        if not isinstance(erows, list):
            problems.append('skillTimeline.enemyRows is not a list')
        elif len(erows) == 0:
            problems.append('skillTimeline.enemyRows is empty (writer omits enemyRows when no enemy cast was recorded)')
        else:
            cov['skillTimeline.enemyRows'] = len(erows)
            _, estamps = _check_skilltl_rows(erows, 'skillTimeline.enemyRows', problems)
            cov['skillTimeline.enemyStamps'] = estamps

    attempts = sec.get('attemptRows')
    if not isinstance(attempts, list):
        attempts = []
    cov['skillTimeline.attemptRows'] = len(attempts)
    seen = {}
    for i, a in enumerate(attempts):
        if not isinstance(a, dict):
            problems.append('skillTimeline.attemptRows[%d] is not an object' % i)
            continue
        for k, t in SKILLTL_ATTEMPT_KEYS:
            if k not in a:
                problems.append('skillTimeline.attemptRows[%d] missing %s' % (i, k))
            elif not _typ_ok(a[k], t):
                problems.append('skillTimeline.attemptRows[%d].%s type=%s want=%s'
                                % (i, k, type(a[k]).__name__, _tname(t)))
        cnt = a.get('count')
        if isinstance(cnt, int) and not isinstance(cnt, bool) and cnt < 1:
            problems.append('skillTimeline.attemptRows[%d].count=%d: the writer never publishes a row '
                            'with no attempts' % (i, cnt))
        ident = (a.get('unit'), a.get('skill'), a.get('type'))
        if ident in seen:
            problems.append('skillTimeline.attemptRows[%d] repeats identity %r (attemptRows[%d])'
                            % (i, ident, seen[ident]))
            continue
        seen[ident] = i
        # Every attempt row must be attached to a row, with the SAME count: the tallies are attached by the
        # policy call the panel also makes, so a mismatch means this file disagrees with the screen.
        if ident not in by_ident:
            problems.append('skillTimeline.attemptRows[%d] %r has no row: an attempt tally must be attached '
                            'to the row it belongs to' % (i, ident))
            continue
        row = rows[by_ident[ident]]
        if isinstance(cnt, int) and not isinstance(cnt, bool) and isinstance(row.get('tries'), int) \
                and not isinstance(row.get('tries'), bool) and row['tries'] != cnt:
            problems.append('skillTimeline.attemptRows[%d] count=%d but rows[%d].tries=%d'
                            % (i, cnt, by_ident[ident], row['tries']))


def _check_shield(d, problems, cov):
    """Optional-section validation for the R99 sampled バリア (shield) timeline."""
    _check_shield_section(d, 'shieldTrace', problems, cov, 'absent (pre-R99 export)')
    _check_shield_section(d, 'enemyShieldTrace', problems, cov, 'absent (PvE or pre-1.7.66 export)')


def _check_shield_section(d, key, problems, cov, absent_note):
    """Shared validation for `shieldTrace` (ally) and optional `enemyShieldTrace` (1.7.66 PvP enemy)."""
    sec = d.get(key)
    if sec is None:
        cov[key] = absent_note
        return
    if not isinstance(sec, dict):
        problems.append('%s is not an object' % key)
        return
    if 'error' in sec:
        problems.append('%s reported an internal error (the export itself is intact): %s'
                        % (key, str(sec.get('error'))[:200]))
    for name, typ in SHIELD_REQUIRED:
        if name not in sec:
            problems.append('%s.%s missing' % (key, name))
        elif not isinstance(sec[name], typ):
            problems.append('%s.%s type=%s want=%s'
                            % (key, name, type(sec[name]).__name__, _tname(typ)))
    if sec.get('method') != SHIELD_METHOD:
        problems.append('%s.method=%r (want %s)' % (key, sec.get('method'), SHIELD_METHOD))
    cov['%s.schemaVersion' % key] = sec.get('schemaVersion')
    _ssec = sec.get('schemaVersion')
    if isinstance(_ssec, str) and _ssec not in SHIELD_SCHEMAS:
        problems.append('%s.schemaVersion=%r is not one of %s' % (key, _ssec, list(SHIELD_SCHEMAS)))
    else:
        _s110 = (_ver_tuple(_ssec) >= SHIELD_SCHEMA_110) if _ssec else \
            (_ver_tuple(d.get('version', '0')) >= SHIELD_PLUGIN_110)
        if _s110:
            for name, typ in SHIELD_REQUIRED_110:
                if name not in sec:
                    problems.append('%s.%s missing (a %s section must state the party size and '
                                    'the units it could not read)' % (key, name, _ssec or 'current'))
                elif not isinstance(sec[name], typ):
                    problems.append('%s.%s type=%s want=%s'
                                    % (key, name, type(sec[name]).__name__, _tname(typ)))
        elif _ver_tuple(d.get('version', '0')) >= SHIELD_PLUGIN_110:
            problems.append('%s.schemaVersion=%r but a %s export must declare 1.1: without '
                            '`sampledUnits`/`blindUnits` a short unit list cannot be told apart from a '
                            'sampler that could not read part of the party'
                            % (key, _ssec, d.get('version')))
    # The cadence travels with the data: a reader deciding whether two hits COULD have been told apart
    # needs the interval that produced the file, not the interval the current build happens to use.
    for k in ('activeIntervalMs', 'idleIntervalMs'):
        v = sec.get(k)
        if isinstance(v, int) and not isinstance(v, bool) and v <= 0:
            problems.append('%s.%s=%r must be positive' % (key, k, v))
    ai, ii = sec.get('activeIntervalMs'), sec.get('idleIntervalMs')
    if isinstance(ai, int) and isinstance(ii, int) and ai > ii:
        problems.append('%s.activeIntervalMs(%d) > idleIntervalMs(%d): the sampler must run at '
                        'least as fast while a shield is up as while none is' % (key, ai, ii))

    units = sec.get('units')
    if not isinstance(units, list):
        units = []
    cov['%s.units' % key] = len(units)
    total_absorbs = 0
    for i, u in enumerate(units):
        if not isinstance(u, dict):
            problems.append('%s.units[%d] is not an object' % (key, i))
            continue
        for k, t in SHIELD_UNIT_KEYS:
            if k not in u:
                problems.append('%s.units[%d] missing %s' % (key, i, k))
            elif not _typ_ok(u[k], t):
                problems.append('%s.units[%d].%s type=%s want=%s'
                                % (key, i, k, type(u[k]).__name__, _tname(t)))
        for k in ('samples', 'unreadable', 'dropped', 'peak', 'lastLife', 'absorbed'):
            v = u.get(k)
            if isinstance(v, int) and not isinstance(v, bool) and v < 0:
                problems.append('%s.units[%d].%s=%d is negative' % (key, i, k, v))
        ab = u.get('absorbs')
        if not isinstance(ab, list):
            ab = []
        # The identity: `absorbed` is the running total of exactly these drops, so a truncated list (or a
        # total rounded somewhere else) surfaces here instead of being believed.
        s = 0
        for j, a in enumerate(ab):
            if not isinstance(a, dict):
                problems.append('%s.units[%d].absorbs[%d] is not an object' % (key, i, j))
                continue
            for k, t in SHIELD_ABSORB_KEYS:
                if k not in a:
                    problems.append('%s.units[%d].absorbs[%d] missing %s' % (key, i, j, k))
                elif not _typ_ok(a[k], t):
                    problems.append('%s.units[%d].absorbs[%d].%s type=%s want=%s'
                                    % (key, i, j, k, type(a[k]).__name__, _tname(t)))
            if a.get('kind') not in SHIELD_KINDS:
                problems.append('%s.units[%d].absorbs[%d].kind=%r is not one of %s'
                                % (key, i, j, a.get('kind'), list(SHIELD_KINDS)))
            amt = a.get('amount')
            if _isnum(amt):
                if amt <= 0:
                    problems.append('%s.units[%d].absorbs[%d].amount=%.0f must be positive '
                                    '(a rise is a re-grant, never a hit)' % (key, i, j, amt))
                s += amt
        if _isnum(u.get('absorbed')) and s and abs(u['absorbed'] - s) > 0.5:
            problems.append('%s.units[%d] identity broken: absorbed(%s) != sum(absorbs.amount)(%s)'
                            % (key, i, u['absorbed'], s))
        if ab and isinstance(u.get('samples'), int) and u['samples'] < 1:
            problems.append('%s.units[%d] lists %d absorbs with 0 samples: a drop needs a sample '
                            'to be seen' % (key, i, len(ab)))
        total_absorbs += len(ab)
    cov['%s.absorbs' % key] = total_absorbs

    # R99a: `sampledUnits` is the party the sampler looked at, so it must cover every unit that produced a
    # reading -- a section whose unit list outgrew its own sampled count was assembled from two sources.
    su = sec.get('sampledUnits')
    if isinstance(su, int) and not isinstance(su, bool) and su < len(units):
        problems.append('%s.sampledUnits=%d < units(%d): every traced unit was sampled'
                        % (key, su, len(units)))
    blind = sec.get('blindUnits')
    if not isinstance(blind, list):
        blind = []
    cov['%s.blindUnits' % key] = len(blind)
    seen_keys = set()
    for i, b in enumerate(blind):
        if not isinstance(b, dict):
            problems.append('%s.blindUnits[%d] is not an object' % (key, i))
            continue
        for k, t in SHIELD_BLIND_KEYS:
            if k not in b:
                problems.append('%s.blindUnits[%d] missing %s' % (key, i, k))
            elif not _typ_ok(b[k], t):
                problems.append('%s.blindUnits[%d].%s type=%s want=%s'
                                % (key, i, k, type(b[k]).__name__, _tname(t)))
        # A unit cannot be both traced and blind: a reading is what ends the blindness.
        if b.get('key') in seen_keys:
            problems.append('%s.blindUnits[%d] repeats key %r' % (key, i, b.get('key')))
        seen_keys.add(b.get('key'))
    for i, u in enumerate(units):
        if isinstance(u, dict) and u.get('key') in seen_keys:
            problems.append('%s.units[%d].key=%r is also listed as blind: a unit that produced a '
                            'reading is not blind' % (key, i, u.get('key')))


def _check_give_raw(d, problems, cov):
    """Optional-section validation for the R102 raw granted-talent dump (giveTalentRaw)."""
    sec = d.get('giveTalentRaw')
    if sec is None:
        cov['giveTalentRaw'] = 'absent (pre-R102 export)'
        return
    if not isinstance(sec, dict):
        problems.append('giveTalentRaw is not an object')
        return
    for name, typ in GIVERAW_REQUIRED:
        if name not in sec:
            problems.append('giveTalentRaw.%s missing' % name)
        elif not _typ_ok(sec[name], typ):
            problems.append('giveTalentRaw.%s type=%s want=%s'
                            % (name, type(sec[name]).__name__, _tname(typ)))
    if sec.get('method') != GIVERAW_METHOD:
        problems.append('giveTalentRaw.method=%r (want %s)' % (sec.get('method'), GIVERAW_METHOD))
    cov['giveTalentRaw.schemaVersion'] = sec.get('schemaVersion')
    units = sec.get('units')
    if not isinstance(units, list):
        units = []
    cov['giveTalentRaw.units'] = len(units)
    if isinstance(sec.get('victims'), int) and not isinstance(sec.get('victims'), bool) \
            and sec['victims'] != len(units):
        problems.append('giveTalentRaw.victims(%d) != len(units)(%d): the header count and the array '
                        'disagree' % (sec['victims'], len(units)))
    for i, u in enumerate(units):
        if not isinstance(u, dict):
            problems.append('giveTalentRaw.units[%d] is not an object' % i)
            continue
        for k, t in GIVERAW_UNIT_KEYS:
            if k not in u:
                problems.append('giveTalentRaw.units[%d] missing %s' % (i, k))
            elif not _typ_ok(u[k], t):
                problems.append('giveTalentRaw.units[%d].%s type=%s want=%s'
                                % (i, k, type(u[k]).__name__, _tname(t)))
        vs = u.get('variants')
        if not isinstance(vs, list):
            continue
        seen = 0
        for k, va in enumerate(vs):
            if not isinstance(va, dict):
                problems.append('giveTalentRaw.units[%d].variants[%d] is not an object' % (i, k))
                continue
            for kk, tt in GIVERAW_VARIANT_KEYS:
                if kk not in va:
                    problems.append('giveTalentRaw.units[%d].variants[%d] missing %s' % (i, k, kk))
                elif not _typ_ok(va[kk], tt):
                    problems.append('giveTalentRaw.units[%d].variants[%d].%s type=%s want=%s'
                                    % (i, k, kk, type(va[kk]).__name__, _tname(tt)))
            for kk, tt in GIVERAW_VARIANT_OPTIONAL:
                if kk in va and not _typ_ok(va[kk], tt):
                    problems.append('giveTalentRaw.units[%d].variants[%d].%s type=%s want=%s'
                                    % (i, k, kk, type(va[kk]).__name__, _tname(tt)))
            if isinstance(va.get('n'), int) and not isinstance(va.get('n'), bool):
                seen += va['n']
            ents = va.get('entries')
            if not isinstance(ents, list):
                continue
            for j, en in enumerate(ents):
                if not isinstance(en, dict):
                    problems.append('giveTalentRaw.units[%d].variants[%d].entries[%d] is not an object'
                                    % (i, k, j))
                    continue
                for kk, tt in GIVERAW_ENTRY_KEYS:
                    if kk not in en:
                        problems.append('giveTalentRaw.units[%d].variants[%d].entries[%d] missing %s'
                                        % (i, k, j, kk))
                    elif not _typ_ok(en[kk], tt):
                        problems.append('giveTalentRaw.units[%d].variants[%d].entries[%d].%s type=%s want=%s'
                                        % (i, k, j, kk, type(en[kk]).__name__, _tname(tt)))
                for kk, tt in GIVERAW_ENTRY_OPTIONAL:
                    if kk in en and not _typ_ok(en[kk], tt):
                        problems.append('giveTalentRaw.units[%d].variants[%d].entries[%d].%s type=%s want=%s'
                                        % (i, k, j, kk, type(en[kk]).__name__, _tname(tt)))
        cap = u.get('captures')
        if isinstance(cap, int) and not isinstance(cap, bool) and seen > cap:
            problems.append('giveTalentRaw.units[%d]: sum(variant.n)(%d) > captures(%d) -- a variant '
                            'cannot have been seen more times than its list was read' % (i, seen, cap))
    # R102m: the same-team 伤害代偿 carriers (optional; validated whenever present).
    shares = sec.get('shares')
    if shares is not None:
        if not isinstance(shares, list):
            problems.append('giveTalentRaw.shares is not an array')
        else:
            cov['giveTalentRaw.shares'] = len(shares)
            for i, sh in enumerate(shares):
                if not isinstance(sh, dict):
                    problems.append('giveTalentRaw.shares[%d] is not an object' % i)
                    continue
                for k, t in GIVERAW_SHARE_KEYS:
                    if k not in sh:
                        problems.append('giveTalentRaw.shares[%d] missing %s' % (i, k))
                    elif not _typ_ok(sh[k], t):
                        problems.append('giveTalentRaw.shares[%d].%s type=%s want=%s'
                                        % (i, k, type(sh[k]).__name__, _tname(t)))
    # R102n: the signature-deduped same-team 1060 timeline (optional; validated whenever present).
    stl = sec.get('shareTimeline')
    if stl is not None:
        if not isinstance(stl, list):
            problems.append('giveTalentRaw.shareTimeline is not an array')
        else:
            cov['giveTalentRaw.shareTimeline'] = len(stl)
            for i, v in enumerate(stl):
                if not isinstance(v, dict):
                    problems.append('giveTalentRaw.shareTimeline[%d] is not an object' % i)
                    continue
                for k, t in GIVERAW_SHARETL_KEYS:
                    if k not in v:
                        problems.append('giveTalentRaw.shareTimeline[%d] missing %s' % (i, k))
                    elif not _typ_ok(v[k], t):
                        problems.append('giveTalentRaw.shareTimeline[%d].%s type=%s want=%s'
                                        % (i, k, type(v[k]).__name__, _tname(t)))
    # R116 (1.7.64): GivenShareRegistry tracked vs global fallback scan counters.
    ver = _ver_tuple(d.get('version', '0'))
    for k in ('shareTrackedScans', 'shareFallbackScans'):
        if k not in sec:
            if ver >= (1, 7, 64):
                problems.append('giveTalentRaw.%s missing (since 1.7.64)' % k)
        elif not _typ_ok(sec[k], int):
            problems.append('giveTalentRaw.%s type=%s want=int' % (k, type(sec[k]).__name__))
        elif sec[k] < 0:
            problems.append('giveTalentRaw.%s=%d is negative' % (k, sec[k]))


# R113/P2 (1.7.62-1.7.63): givenCopies + actors[].survival + actors[].profile contracts.
GIVEN_COPIES_REQUIRED = [('hits', int), ('sameGi', int), ('diffGi', int), ('unreadGi', int)]
ACTOR_SURVIVAL_REQUIRED = [('minHpPct', (int, float)), ('endHpPct', (int, float)),
                           ('dead', bool), ('deathCount', int)]
ACTOR_SURVIVAL_OPTIONAL = [('endLife', int), ('endMaxLife', int), ('deathTime', (int, float))]
ACTOR_PROFILE_REQUIRED = [('unitId', int), ('level', int), ('maxLevel', int), ('rarity', int),
                          ('hitType', int), ('position', int), ('base', dict), ('live', dict),
                          ('equips', list)]
ACTOR_PROFILE_OPTIONAL = [('rank', int), ('classId', int), ('job', str), ('tribeId', int),
                          ('attrId', int), ('attrName', str), ('awaking', bool),
                          ('skillLv', int), ('spSkillLv', int), ('skills', list),
                          ('statusResist', list), ('readErrors', int)]
ACTOR_PROFILE_BASE_KEYS = [('life', int), ('power', int), ('def', int), ('mdef', int),
                           ('critRate', int), ('critDmg', int), ('penetration', int), ('range', int),
                           ('atkSpeed', int), ('atkInterval', int), ('atkCount', int),
                           ('targetNum', int), ('blockNum', int)]
ACTOR_PROFILE_LIVE_KEYS = [('maxLife', int), ('power', int), ('def', int), ('mdef', int),
                           ('critRate', int), ('critRateNoCap', int), ('critRateLimit', int),
                           ('critDmg', int), ('penetration', int), ('atkSpeed', int),
                           ('healRate', int), ('evasion', int), ('skillCharge', int),
                           ('overCharge', int)]
ACTOR_EQUIP_KEYS = [('id', int), ('itemId', str), ('name', str), ('rarity', int),
                    ('life', int), ('power', int), ('def', int), ('mdef', int),
                    ('range', int), ('atkSpeed', int), ('atkInterval', int)]
ACTOR_SKILL_KEYS = [('id', int), ('type', int), ('kind', str), ('name', str), ('level', int),
                    ('firstCool', (int, float)), ('cool', (int, float)), ('duration', (int, float)),
                    ('range', int), ('stock', int), ('desc', str)]


def _check_given_copies(d, ver, problems, missing, cov):
    """R113 (1.7.62+) duplicate granted-talent copy counters (`givenCopies`, plus `skipped` since 1.7.63)."""
    sec = d.get('givenCopies')
    if sec is None:
        cov['givenCopies'] = 'absent (pre-1.7.62 export)'
        return
    if not isinstance(sec, dict):
        problems.append('givenCopies is not an object')
        return
    for k, typ in GIVEN_COPIES_REQUIRED:
        if k not in sec:
            problems.append('givenCopies.%s missing' % k)
        elif not _typ_ok(sec[k], typ):
            problems.append('givenCopies.%s type=%s want=%s' % (k, type(sec[k]).__name__, _tname(typ)))
        elif sec[k] < 0:
            problems.append('givenCopies.%s=%d is negative' % (k, sec[k]))
    if 'skipped' not in sec:
        if ver >= (1, 7, 63):
            missing.append('givenCopies.skipped (since 1.7.63)')
    elif not _typ_ok(sec['skipped'], int):
        problems.append('givenCopies.skipped type=%s want=int' % type(sec['skipped']).__name__)
    elif sec['skipped'] < 0:
        problems.append('givenCopies.skipped=%d is negative' % sec['skipped'])
    else:
        dg = sec.get('diffGi')
        if isinstance(dg, int) and not isinstance(dg, bool) and sec['skipped'] > dg:
            problems.append('givenCopies.skipped=%d > diffGi=%d (only diff-gi copies can be skipped)'
                            % (sec['skipped'], dg))
    cov['givenCopies.hits'] = sec.get('hits')
    if 'skipped' in sec:
        cov['givenCopies.skipped'] = sec.get('skipped')


def _check_actors_extras(d, problems, cov):
    """P2 (1.7.63+): validate optional actors[].survival and actors[].profile whenever present.
    Both writers omit the key completely when unobserved/uncaptured, so an empty `{}` is rejected."""
    actors = d.get('actors')
    if not isinstance(actors, list):
        return
    n_surv = 0
    n_prof = 0
    for i, a in enumerate(actors):
        if not isinstance(a, dict):
            continue
        if 'survival' in a:
            sv = a['survival']
            if not isinstance(sv, dict):
                problems.append('actors[%d].survival is not an object' % i)
            else:
                n_surv += 1
                if not sv:
                    problems.append('actors[%d].survival is empty (unobserved survival must be omitted)' % i)
                for k, typ in ACTOR_SURVIVAL_REQUIRED:
                    if k not in sv:
                        problems.append('actors[%d].survival.%s missing' % (i, k))
                    elif not _typ_ok(sv[k], typ):
                        problems.append('actors[%d].survival.%s type=%s want=%s'
                                        % (i, k, type(sv[k]).__name__, _tname(typ)))
                for k, typ in ACTOR_SURVIVAL_OPTIONAL:
                    if k in sv and not _typ_ok(sv[k], typ):
                        problems.append('actors[%d].survival.%s type=%s want=%s'
                                        % (i, k, type(sv[k]).__name__, _tname(typ)))
                for pk in ('minHpPct', 'endHpPct'):
                    pv = sv.get(pk)
                    if _isnum(pv) and (pv < 0.0 or pv > 100.0):
                        problems.append('actors[%d].survival.%s=%s outside 0..100' % (i, pk, pv))
                dc = sv.get('deathCount')
                if isinstance(dc, int) and not isinstance(dc, bool):
                    if dc < 0:
                        problems.append('actors[%d].survival.deathCount=%d is negative' % (i, dc))
                    if sv.get('dead') is True and dc < 1:
                        problems.append('actors[%d].survival.dead=true but deathCount=%d' % (i, dc))
                    if 'deathTime' in sv and dc < 1:
                        problems.append('actors[%d].survival.deathTime present but deathCount=%d' % (i, dc))
                if 'deathTime' in sv and _isnum(sv['deathTime']) and sv['deathTime'] < 0:
                    problems.append('actors[%d].survival.deathTime=%s is negative' % (i, sv['deathTime']))
                if 'endLife' in sv and isinstance(sv['endLife'], int) and not isinstance(sv['endLife'], bool) and sv['endLife'] < 0:
                    problems.append('actors[%d].survival.endLife=%d is negative' % (i, sv['endLife']))
                if 'endMaxLife' in sv and isinstance(sv['endMaxLife'], int) and not isinstance(sv['endMaxLife'], bool):
                    if sv['endMaxLife'] <= 0:
                        problems.append('actors[%d].survival.endMaxLife=%d must be > 0' % (i, sv['endMaxLife']))
                    elif _isnum(sv.get('minHpPct')) and _isnum(sv.get('endHpPct')) and sv['minHpPct'] > sv['endHpPct'] + 0.15:
                        problems.append('actors[%d].survival.minHpPct(%.1f) > endHpPct(%.1f)'
                                        % (i, sv['minHpPct'], sv['endHpPct']))
        if 'profile' in a:
            pr = a['profile']
            if not isinstance(pr, dict):
                problems.append('actors[%d].profile is not an object' % i)
            else:
                n_prof += 1
                if not pr:
                    problems.append('actors[%d].profile is empty (uncaptured profile must be omitted)' % i)
                for k, typ in ACTOR_PROFILE_REQUIRED:
                    if k not in pr:
                        problems.append('actors[%d].profile.%s missing' % (i, k))
                    elif not _typ_ok(pr[k], typ):
                        problems.append('actors[%d].profile.%s type=%s want=%s'
                                        % (i, k, type(pr[k]).__name__, _tname(typ)))
                for k, typ in ACTOR_PROFILE_OPTIONAL:
                    if k in pr and not _typ_ok(pr[k], typ):
                        problems.append('actors[%d].profile.%s type=%s want=%s'
                                        % (i, k, type(pr[k]).__name__, _tname(typ)))
                if isinstance(pr.get('base'), dict):
                    for k, typ in ACTOR_PROFILE_BASE_KEYS:
                        if k not in pr['base']:
                            problems.append('actors[%d].profile.base.%s missing' % (i, k))
                        elif not _typ_ok(pr['base'][k], typ):
                            problems.append('actors[%d].profile.base.%s type=%s want=%s'
                                            % (i, k, type(pr['base'][k]).__name__, _tname(typ)))
                if isinstance(pr.get('live'), dict):
                    for k, typ in ACTOR_PROFILE_LIVE_KEYS:
                        if k not in pr['live']:
                            problems.append('actors[%d].profile.live.%s missing' % (i, k))
                        elif not _typ_ok(pr['live'][k], typ):
                            problems.append('actors[%d].profile.live.%s type=%s want=%s'
                                            % (i, k, type(pr['live'][k]).__name__, _tname(typ)))
                if isinstance(pr.get('equips'), list):
                    for j, eq in enumerate(pr['equips']):
                        if not isinstance(eq, dict):
                            problems.append('actors[%d].profile.equips[%d] is not an object' % (i, j))
                            continue
                        for k, typ in ACTOR_EQUIP_KEYS:
                            if k not in eq:
                                problems.append('actors[%d].profile.equips[%d].%s missing' % (i, j, k))
                            elif not _typ_ok(eq[k], typ):
                                problems.append('actors[%d].profile.equips[%d].%s type=%s want=%s'
                                                % (i, j, k, type(eq[k]).__name__, _tname(typ)))
                if 'skills' in pr and isinstance(pr['skills'], list):
                    if len(pr['skills']) == 0:
                        problems.append('actors[%d].profile.skills is empty (writer omits skills when none captured)' % i)
                    for j, sk in enumerate(pr['skills']):
                        if not isinstance(sk, dict):
                            problems.append('actors[%d].profile.skills[%d] is not an object' % (i, j))
                            continue
                        for k, typ in ACTOR_SKILL_KEYS:
                            if k not in sk:
                                problems.append('actors[%d].profile.skills[%d].%s missing' % (i, j, k))
                            elif not _typ_ok(sk[k], typ):
                                problems.append('actors[%d].profile.skills[%d].%s type=%s want=%s'
                                                % (i, j, k, type(sk[k]).__name__, _tname(typ)))
                        if 'overCharge' in sk and not _typ_ok(sk['overCharge'], bool):
                            problems.append('actors[%d].profile.skills[%d].overCharge type=%s want=bool'
                                            % (i, j, type(sk['overCharge']).__name__))
    if n_surv:
        cov['actors.withSurvival'] = n_surv
    if n_prof:
        cov['actors.withProfile'] = n_prof


def _ver_tuple(v):
    try:
        parts = str(v).split('.')
        while len(parts) < 3:
            parts.append('0')
        return tuple(int(''.join(ch for ch in p if ch.isdigit()) or 0) for p in parts[:3])
    except Exception:
        return (0, 0, 0)


def _tname(t):
    if isinstance(t, tuple):
        return '|'.join(x.__name__ for x in t)
    return t.__name__


def _typ_ok(v, t):
    """isinstance, with the one correction Python forces on a JSON validator: `bool` IS an `int`, so a bare
    isinstance lets `true` pass as a count and lets a count pass as a flag. A flag is only a flag where a
    flag is expected. (The R99 shieldTrace checker needs both directions: `samples` must not accept `true`,
    and `everActive` must not reject `true`.)"""
    if not isinstance(v, t):
        return False
    if isinstance(v, bool):
        return (t is bool) or (isinstance(t, tuple) and bool in t)
    return True


def _check_keys(where, obj, spec, ver, problems, missing_required):
    for name, typ, since in spec:
        if _ver_tuple(since) > ver:
            continue                      # not guaranteed for this version
        if name not in obj:
            missing_required.append('%s.%s (since %s)' % (where, name, since))
            continue
        if not isinstance(obj[name], typ):
            problems.append('%s.%s type=%s want=%s' % (where, name, type(obj[name]).__name__, _tname(typ)))


def check_export(d, name='<mem>'):
    """Returns (problems, missing_required, coverage). All lists/dicts of plain Python types."""
    problems, missing, cov = [], [], {}
    if not isinstance(d, dict):
        return ['root is not an object'], ['root'], cov

    ver = _ver_tuple(d.get('version', '0'))
    cov['version'] = d.get('version', '?')
    _check_keys('root', d, ROOT_REQUIRED, ver, problems, missing)

    if 'config' in d and isinstance(d['config'], dict):
        _check_keys('config', d['config'], CONFIG_KEYS, ver, problems, missing)
    if 'reconcile' in d and isinstance(d['reconcile'], dict):
        _check_keys('reconcile', d['reconcile'], RECON_REQUIRED, ver, problems, missing)
    if ver >= (1, 5, 0):
        for key, spec in (('hitDetail', HITDETAIL_KEYS), ('timeline', TIMELINE_KEYS), ('facts', FACTS_KEYS)):
            if key in d and isinstance(d[key], dict):
                for k, t in spec:
                    if k not in d[key]:
                        missing.append('%s.%s' % (key, k))
                    elif not isinstance(d[key][k], t):
                        problems.append('%s.%s type=%s want=%s' % (key, k, type(d[key][k]).__name__, _tname(t)))
        # R62 (1.7.14): version-gated, so the whole pre-R62 archive keeps validating unchanged.
        if ver >= (1, 7, 14) and 'hitDetail' in d and isinstance(d['hitDetail'], dict):
            for k, t in HITDETAIL_KEYS_1714:
                if k not in d['hitDetail']:
                    missing.append('hitDetail.%s (since 1.7.14)' % k)
                elif not isinstance(d['hitDetail'][k], t):
                    problems.append('hitDetail.%s type=%s want=%s'
                                    % (k, type(d['hitDetail'][k]).__name__, _tname(t)))

    # 1.7.2 (阶段 G) paramOwners: validated whenever it is present, not only when the version requires
    # it, so an export that carries the section is checked even if its version stamp is older.
    if ver >= (1, 7, 4) and 'atkAdd' in d and isinstance(d['atkAdd'], dict):
        for k, ty in ATKADD_KEYS:
            if k not in d['atkAdd']:
                missing.append('atkAdd.%s' % k)
            elif not isinstance(d['atkAdd'][k], ty):
                problems.append('atkAdd.%s type=%s want=%s'
                                % (k, type(d['atkAdd'][k]).__name__, _tname(ty)))
        # 1.7.8 (P1-A): the four self-attribution counters, plus the identity they exist to carry. The
        # identity is what makes them usable: selfByKey + selfByNameFallback must PARTITION selfValues,
        # otherwise a value counted as self through neither path would be invisible.
        if ver >= (1, 7, 8):
            for k, ty in ATKADD_KEYS_178:
                if k not in d['atkAdd']:
                    missing.append('atkAdd.%s (since 1.7.8)' % k)
                elif not isinstance(d['atkAdd'][k], ty):
                    problems.append('atkAdd.%s type=%s want=%s'
                                    % (k, type(d['atkAdd'][k]).__name__, _tname(ty)))
            sv, sk, sn = (d['atkAdd'].get('selfValues'), d['atkAdd'].get('selfByKey'),
                          d['atkAdd'].get('selfByNameFallback'))
            if all(isinstance(x, int) and not isinstance(x, bool) for x in (sv, sk, sn)) \
                    and sv != sk + sn:
                problems.append('atkAdd self identity broken: selfValues(%d) != selfByKey(%d) + '
                                'selfByNameFallback(%d)' % (sv, sk, sn))
        # R92: the granted-row split's counters (see ATKADD_KEYS_1742).
        for k, ty in ATKADD_KEYS_1742:
            if k not in d['atkAdd']:
                if ver >= (1, 7, 42):
                    missing.append('atkAdd.%s (since 1.7.42)' % k)
            elif not isinstance(d['atkAdd'][k], ty):
                problems.append('atkAdd.%s type=%s want=%s'
                                % (k, type(d['atkAdd'][k]).__name__, _tname(ty)))
        fb, ru = d['atkAdd'].get('grantFellBackToHolder'), d['atkAdd'].get('selfBecauseRefUnmodelled')
        em, sv = d['atkAdd'].get('emitted'), d['atkAdd'].get('selfValues')
        if isinstance(fb, int) and not isinstance(fb, bool) and isinstance(em, int) \
                and not isinstance(em, bool) and fb > em:
            problems.append('atkAdd.grantFellBackToHolder(%d) exceeds atkAdd.emitted(%d)' % (fb, em))
        if isinstance(ru, int) and not isinstance(ru, bool) and isinstance(sv, int) \
                and not isinstance(sv, bool) and ru > sv:
            problems.append('atkAdd.selfBecauseRefUnmodelled(%d) exceeds atkAdd.selfValues(%d)' % (ru, sv))
        # R87 (方案A): the self-addend census. Two identities, both flat, and both the reason the section
        # can be reconciled rather than merely read:
        #   entries == values + dupKeyEntries     (the reference dimension can only SPLIT a fold key)
        #   entries == matched + ambiguous + undeclared + noHolder
        # plus the one cross-section check that makes it evidence: `values` IS atkAdd.selfValues, so the two
        # can only disagree if they were taken from different states of the battle.
        if ver >= (1, 7, 37):
            sd = d['atkAdd'].get('selfDeclared')
            if not isinstance(sd, dict):
                missing.append('atkAdd.selfDeclared (since 1.7.37)')
            else:
                for k, ty in ATKADD_SELFDECLARED_KEYS_1737:
                    if k not in sd:
                        missing.append('atkAdd.selfDeclared.%s (since 1.7.37)' % k)
                    elif not isinstance(sd[k], ty):
                        problems.append('atkAdd.selfDeclared.%s type=%s want=%s'
                                        % (k, type(sd[k]).__name__, _tname(ty)))
                nums = [sd.get(x) for x in ('entries', 'values', 'dupKeyEntries', 'matched',
                                            'ambiguous', 'undeclared', 'noHolder')]
                if all(isinstance(x, int) and not isinstance(x, bool) for x in nums):
                    ent, val, dup, mat, amb, und, noh = nums
                    if ent != val + dup:
                        problems.append('atkAdd.selfDeclared entries identity broken: entries(%d) != '
                                        'values(%d) + dupKeyEntries(%d)' % (ent, val, dup))
                    if ent != mat + amb + und + noh:
                        problems.append('atkAdd.selfDeclared bucket identity broken: entries(%d) != '
                                        'matched(%d) + ambiguous(%d) + undeclared(%d) + noHolder(%d)'
                                        % (ent, mat, amb, und, noh))
                    if dup < 0:
                        problems.append('atkAdd.selfDeclared.dupKeyEntries(%d) is negative' % dup)
                if isinstance(sd.get('values'), int) and not isinstance(sd.get('values'), bool) \
                        and isinstance(d['atkAdd'].get('selfValues'), int) \
                        and not isinstance(d['atkAdd'].get('selfValues'), bool) \
                        and sd['values'] != d['atkAdd']['selfValues']:
                    problems.append('atkAdd.selfDeclared.values(%d) != atkAdd.selfValues(%d)'
                                    % (sd['values'], d['atkAdd']['selfValues']))
    # R88: the attack-power probe. Validated whenever present AND required from 1.7.38; the two identities
    # are what make the bounded sample honest -- without them an empty sample and a full one look alike.
    if 'atkAddProbe' in d and isinstance(d['atkAddProbe'], dict):
        p = d['atkAddProbe']
        for k, ty in ATKADD_PROBE_KEYS_1738:
            if k not in p:
                missing.append('atkAddProbe.%s' % k)
            elif not isinstance(p[k], ty):
                problems.append('atkAddProbe.%s type=%s want=%s'
                                % (k, type(p[k]).__name__, _tname(ty)))
        nums = [p.get(x) for x in ('hits', 'kept', 'dropped')]
        if all(isinstance(x, int) and not isinstance(x, bool) for x in nums):
            hits, kept, dropped = nums
            if hits != kept + dropped:
                problems.append('atkAddProbe identity broken: hits(%d) != kept(%d) + dropped(%d)'
                                % (hits, kept, dropped))
            if isinstance(p.get('rows'), list) and kept != len(p['rows']):
                problems.append('atkAddProbe.kept(%d) != len(rows)(%d)' % (kept, len(p['rows'])))
    elif ver >= (1, 7, 38):
        missing.append('atkAddProbe (since 1.7.38)')
    if 'paramOwners' in d and isinstance(d['paramOwners'], dict):
        # 2-tuple spec on purpose: the section is validated whenever present, so an export that
        # carries it is checked even when its version stamp predates the requirement.
        for k, ty in PARAMOWNERS_KEYS:
            if k not in d['paramOwners']:
                missing.append('paramOwners.%s' % k)
            elif not isinstance(d['paramOwners'][k], ty):
                problems.append('paramOwners.%s type=%s want=%s'
                                % (k, type(d['paramOwners'][k]).__name__, _tname(ty)))
        for k, ty in PARAMOWNERS_OPTIONAL:
            if k in d['paramOwners'] and not isinstance(d['paramOwners'][k], ty):
                problems.append('paramOwners.%s type=%s want=%s'
                                % (k, type(d['paramOwners'][k]).__name__, _tname(ty)))
        rows = d['paramOwners'].get('rows')
        if isinstance(rows, list):
            for i, row in enumerate(rows):
                if i >= 8:                       # bounded: the shape is uniform, 8 rows prove it
                    break
                if not isinstance(row, dict):
                    problems.append('paramOwners.rows[%d] is not an object' % i)
                    continue
                for k, t in PARAMOWNERS_ROW_KEYS:
                    if k not in row:
                        missing.append('paramOwners.rows[%d].%s' % (i, k))
                    elif not isinstance(row[k], t):
                        problems.append('paramOwners.rows[%d].%s type=%s want=%s'
                                        % (i, k, type(row[k]).__name__, _tname(t)))
                for k in ('owner', 'keyOwner'):
                    if k not in row:
                        missing.append('paramOwners.rows[%d].%s' % (i, k))
                    elif row[k] is not None and not isinstance(row[k], str):
                        problems.append('paramOwners.rows[%d].%s type=%s want=str|None'
                                        % (i, k, type(row[k]).__name__))

    ev = d.get('events') or []
    cov['events'] = len(ev)
    if ev:
        # key coverage over the whole event array (a key present in zero events is a dead channel)
        cnt = {}
        for e in ev:
            for k in e:
                cnt[k] = cnt.get(k, 0) + 1
        for k in ('factId', 'critObserved', 'hitMatch', 'atkKey', 'vicKey', 'calc'):
            cov['ev.' + k] = cnt.get(k, 0)
        # type check on the first event that has each optional key
        seen = set()
        for e in ev:
            for k, t in EVENT_OPTIONAL:
                if k in e and k not in seen:
                    seen.add(k)
                    if not isinstance(e[k], t):
                        problems.append('event.%s type=%s want=%s' % (k, type(e[k]).__name__, _tname(t)))
        # calc object: key COVERAGE over every calc-bearing event (a key present in only a few hits is a
        # different fact from one present in all of them), plus type checks. Only the FIRST violation per
        # key is reported -- a wrong type in 5,485 events is one bug, not 5,485 lines.
        calc_seen = {}
        calc_bad = set()
        calc_identity_bad = False
        shape_done = set()
        for e in ev:
            c = e.get('calc')
            if not isinstance(c, dict):
                continue
            for k in c:
                calc_seen[k] = calc_seen.get(k, 0) + 1
            for k, t in CALC_OPTIONAL:
                if k in c and k not in calc_bad and not isinstance(c[k], t):
                    calc_bad.add(k)
                    problems.append('calc.%s type=%s want=%s (first hit t=%s)'
                                    % (k, type(c[k]).__name__, _tname(t), e.get('t')))
            # R108: the exported triple must not contradict itself -- `ratio` is DEFINED as power/attackPower
            # (CalcRatePolicy), and before R108 the RAW ratio was written next to the CORRECTED attack, which
            # broke this on 18,214 of 47,149 corpus hits (38.6%). Gated on the version that fixed it so the
            # historical exports stay readable; reported once per file.
            if not calc_identity_bad and _ver_tuple(d.get('version', '0')) >= (1, 7, 59):
                _ap, _rt, _pw = c.get('attackPower'), c.get('ratio'), c.get('power')
                if _isnum(_ap) and _isnum(_rt) and _isnum(_pw) and _ap > 0 and _pw > 0:
                    # `ratio` is written with TWO decimals (CalcReconcile: ToString("F2")), so the largest
                    # honest gap is attackPower*0.005 plus the final rounding step -- measured 1.7.59:
                    # 3,784/7,574 = 0.49960 -> "0.50" -> 7,574*0.50 = 3,787 (a 3-unit gap that is pure
                    # rounding, not a contradiction).
                    _calc_tol = max(2.0, _pw * 1e-4, _ap * 0.005 + 1.0)
                    if abs(_ap * _rt - _pw) > _calc_tol:
                        calc_identity_bad = True
                        problems.append('calc identity broken: attackPower(%d)*ratio(%.2f)=%.1f != power(%d)'
                                        ' (first hit t=%s)' % (_ap, _rt, _ap * _rt, _pw, e.get('t')))
            # entry SHAPE of the 1.5.0 provenance lists: pinned on the first non-empty one
            for listKey, spec in (('fold', FOLD_STEP_KEYS), ('cancel', CANCEL_STEP_KEYS), ('atkAdd', FOLD_STEP_KEYS)):
                if listKey in shape_done:
                    continue
                lst = c.get(listKey)
                if not isinstance(lst, list) or not lst:
                    continue
                shape_done.add(listKey)
                for st in lst:
                    for k, t in spec:
                        if k not in st:
                            problems.append('calc.%s[] entry missing %s' % (listKey, k))
                        elif not isinstance(st[k], t):
                            problems.append('calc.%s[].%s type=%s' % (listKey, k, type(st[k]).__name__))
                    # 1.7.4: unlike fold/cancel, byUnit is NOT optional on an atkAdd entry -- the
                    # whole point of the channel is WHO gets the credit, and a missing giver would silently
                    # route the share back to the attacker (the bug this channel exists to fix).
                    if listKey == 'atkAdd' and 'byUnit' not in st:
                        problems.append('calc.atkAdd[] entry missing byUnit (no giver)')
            # 1.5.4: byUnit is conditional (only given/madness folds carry it, and only when the
            # giver/applier resolved); type-check it wherever present, on EVERY list (the shape pin
            # above deliberately samples only the first non-empty one).
            for lk2 in ('fold', 'cancel'):
                lst2 = c.get(lk2)
                if isinstance(lst2, list):
                    for st2 in lst2:
                        if isinstance(st2, dict) and 'byUnit' in st2 and not isinstance(st2['byUnit'], str):
                            problems.append('calc.%s[].byUnit type=%s' % (lk2, type(st2['byUnit']).__name__))
            # R113 probe (1.7.62): the granted step's own copy identity (give index / condition text /
            # two object pointers). OPTIONAL, but when written they must have the right shape: the
            # duplicate-copy decision is read from exactly these bytes, so a string where an int belongs
            # would make the decision look made from data while it was not.
            fl3 = c.get('fold')
            if isinstance(fl3, list):
                for st3 in fl3:
                    if not isinstance(st3, dict):
                        continue
                    if 'gi' in st3 and not (isinstance(st3['gi'], int) and not isinstance(st3['gi'], bool)):
                        problems.append('calc.fold[].gi type=%s' % type(st3['gi']).__name__)
                    if 'cond' in st3 and not isinstance(st3['cond'], str):
                        problems.append('calc.fold[].cond type=%s' % type(st3['cond']).__name__)
                    for k3 in ('tptr', 'tdptr'):
                        if k3 in st3 and not (isinstance(st3[k3], int) and not isinstance(st3[k3], bool)):
                            problems.append('calc.fold[].%s type=%s' % (k3, type(st3[k3]).__name__))
        for k in sorted(calc_seen):
            cov['calc.' + k] = calc_seen[k]

    # facts items (1.5.0)
    facts = d.get('facts') or {}
    items = facts.get('items') if isinstance(facts, dict) else None
    cov['facts.classes'] = len(items or [])
    if items:
        spec = list(FACT_ITEM_KEYS)
        if ver >= (1, 5, 2):
            spec += FACT_ITEM_KEYS_152
        for k, t in spec:
            if k not in items[0]:
                problems.append('facts.items[0] missing %s' % k)
            elif not isinstance(items[0][k], t):
                problems.append('facts.items[0].%s type=%s' % (k, type(items[0][k]).__name__))
        live = sum(1 for it in items if it.get('state'))
        cov['facts.liveClasses'] = live
        cov['facts.hitsSum'] = sum(it.get('hits', 0) for it in items)
    fc = d.get('factCoverage') or {}
    if isinstance(fc, dict):
        cov['factCoverage.dmg'] = fc.get('dmg')
        cov['factCoverage.withFact'] = fc.get('withFact')
        cov['factCoverage.withLiveState'] = fc.get('withLiveState')

    tm = d.get('timeline') or {}
    if isinstance(tm, dict):
        cov['timeline.rowCount'] = tm.get('rowCount')
        cov['timeline.resistChanges'] = tm.get('resistChanges')
        cov['timeline.statusChanges'] = tm.get('statusChanges')

    hd = d.get('hitDetail') or {}
    if isinstance(hd, dict):
        for k in ('produced', 'matchExact', 'matchPair', 'matchNone', 'matchRejected'):
            cov['hitDetail.' + k] = hd.get(k)

    # R62 (C): the fold sides vs the two summary doubles, for exports that claim 1.7.14 or later.
    _check_fold_sides(d, ver, problems)

    # Phase E: optional contribution section (validated whenever present)
    _check_contribution(d, problems, cov)

    # R79: optional incoming-side section (validated whenever present, like contribution)
    _check_taken(d, problems, cov)

    # R99: the sampled shield timeline (validated whenever present)
    _check_shield(d, problems, cov)
    _check_hp(d, problems, cov)
    # R101: the 技能时间表 (skill activation) timeline (validated whenever present)
    _check_skill_timeline(d, problems, cov)
    # R114: the overflow census (published / nominal / landed per damage call)
    _check_overflow_census(d, problems, cov)

    # R102: the raw granted-talent dump (validated whenever present)
    _check_give_raw(d, problems, cov)
    # R113/P2: duplicate granted-copy counters + actors[].survival + actors[].profile
    _check_given_copies(d, ver, problems, missing, cov)
    _check_actors_extras(d, problems, cov)

    return problems, missing, cov


def report(paths):
    out = []
    total_bad = 0
    for p in paths:
        try:
            d = json.load(io.open(p, encoding='utf-8'))
        except Exception as ex:
            out.append('FILE %s UNREADABLE: %s' % (os.path.basename(p), ex))
            total_bad += 1
            continue
        probs, missing, cov = check_export(d, os.path.basename(p))
        out.append('=' * 100)
        out.append('FILE %s   version=%s' % (os.path.basename(p), cov.get('version')))
        out.append('  missing required : %s' % ('none' if not missing else '; '.join(missing)))
        out.append('  type problems    : %s' % ('none' if not probs else '; '.join(probs)))
        out.append('  coverage         :')
        for k in sorted(cov):
            out.append('      %-28s %s' % (k, cov[k]))
        bad = len(missing) + len(probs)
        total_bad += bad
        out.append('  VERDICT          : %s' % ('OK' if bad == 0 else '%d PROBLEM(S)' % bad))
    out.append('=' * 100)
    out.append('TOTAL PROBLEMS: %d' % total_bad)
    io.open(REPORT, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    return total_bad


# ---------------------------------------------------------------------------------------------
# self-test: a checker that has never been shown to REJECT anything is not a checker. This builds a
# minimal 1.5.0-shaped export, then breaks it in four specific ways and requires each to be caught.
# ---------------------------------------------------------------------------------------------

def _fixture(version='1.5.2'):
    ev = {
        't': 1.0, 'type': 'dmg', 'victim': 'v', 'attacker': 'a', 'amount': 100, 'nominal': 100,
        'source': 1, 'crit': False, 'atkTeam': 1, 'vicTeam': 2,
        'atkKey': 1, 'vicKey': 2, 'factId': 1, 'critObserved': 1, 'hitMatch': 1, 'hitValue': 100,
        'calc': {
            'effectId': 1, 'hitType': 1, 'theory': 100, 'applied': 100, 'residual': 1.0,
            'pair': 'live-same', 'pairTrusted': True, 'valueMatches': True,
            'fold': [{'side': 'atk', 'kind': 'text', 'origin': 'text#1/2/c1', 'factor': 1.15, 'label': 'x'}],
            'cancel': [{'origin': 'given#0/1006/-15', 'value': 1.15, 'by': 'global#1/0', 'label': 'y'}],
            'responsibility': 1, 'maxAbsorbed': 5,
        },
    }
    d = {
        'app': 'DpsMeter', 'version': version, 'quest': 1, 'duration': 1.0, 'result': 'Win',
        'totals': {}, 'actors': [], 'events': [ev],
        'statusAudit': {}, 'rosterAudit': {}, 'unattributedByVictim': {},
        'reconcile': {
            'dmgEvents': 1, 'withCalc': 1, 'exact': 1, 'exactWithCrit': 1, 'critInferred': 0,
            'critObserved': 1, 'critObservedYes': 0, 'critAgree': 0, 'critInferredButDenied': 0,
            'critObservedButUnexplained': 0,
            'approx': 0, 'unexplained': 0, 'theoryExceeds': 0, 'absorbed': 0, 'distinctResiduals': 1,
            'approxTolerance': 0.05, 'critInferredTolerance': 0.002, 'byPair': {},
            'byTenthExact': [0] * 10, 'byTenthTotal': [1] + [0] * 9, 'topResidual': [],
        },
        'run': {}, 'forensics': {},
        'hitDetail': {'produced': 1, 'trimmed': 0, 'errors': 0, 'matchExact': 1, 'matchPair': 0, 'matchNone': 0},
        'timeline': {'observed': 1, 'units': 1, 'rowCount': 0, 'rowsDropped': 0, 'statusChanges': 0,
                     'resistChanges': 0, 'notCharacter': 0, 'nullStatus': 0, 'nullResistance': 0,
                     'errors': 0, 'resistSlots': ['毒'], 'statusFlags': ['毒'], 'rows': []},
        'facts': {'observed': 1, 'classes': 1, 'maxClasses': 2400, 'liveClasses': 1, 'maxLiveClasses': 900,
                  'classesOverflow': 0, 'liveSkipped': 0, 'stateUnreadable': 0, 'errors': 0,
                  'items': [{'id': 1, 'hits': 1, 'atk': 1, 'vic': 2, 'eff': 1, 'ht': 1,
                             'pair': 'live-same', 'known': 1.0, 'resid': 1.0, 'state': 's',
                             'atkName': 'a', 'vicName': 'v', 'atkTeam': 1, 'vicTeam': 2}]},
        'factCoverage': {'dmg': 1, 'withFact': 1, 'withLiveState': 1},
        'giveTypeList': [], 'resistMaster': {}, 'statusValues': [], 'layout': {},
        'liveRange': {}, 'subParams': {}, 'params': {}, 'statsRows': {},
    }
    return d


def _contrib_fixture():
    """A minimal but faithful contribution section (shape + both value identities)."""
    return {
        'schemaVersion': '0.1-draft', 'method': 'log-share/1', 'damageBasis': 'dealt',
        'totalDamage': 3000, 'attributedDamage': 3000, 'unattributedDamage': 0,
        'coverage': {'creditedShare': 1.0, 'unattributedShare': 0.0, 'analyzableDealt': 3000,
                     'hits': 1, 'byUnitGiven': [1, 1], 'byUnitMadness': [0, 0]},
        'actors': [{'key': 1, 'name': 'Alpha', 'directDamage': 3000, 'baseCredit': 2000,
                    'selfRuleCredit': 0, 'assistCredit': 0, 'receivedAssist': 1000, 'totalCredit': 2000},
                   {'key': 2, 'name': 'Beta', 'directDamage': 0, 'baseCredit': 0,
                    'selfRuleCredit': 0, 'assistCredit': 1000, 'receivedAssist': 0, 'totalCredit': 1000}],
        'rules': [{'ruleName': 'x', 'kind': 'given', 'side': 'vic', 'hits': 1, 'damageEquivalent': 1000}],
        'links': [{'fromKey': 2, 'toKey': 1, 'amount': 1000, 'hits': 1}],
    }


def _contrib_fixture_178():
    """The P0-B ACCEPTANCE SAMPLE, verbatim from CONTRIBUTION-REVIEW-NEXT-STEPS.md Agent P0-B:

        totals.dealt=1000, analyzableDealt=600, unattributedCredit=100, excludedDamage=400,
        attributedDamage=500  ->  totalDamage=600, analysisDamageCoverage=60%,
        creditCoverageWithinAnalyzed=83.333...%, overallAttributedCoverage=50%.

    The ledger is filled so that the two identities hold exactly: analyzable+outsideTeam == totalsDealt
    and unknownAttackerDealt == totals.unattributedDamage. If either identity were merged or dropped,
    the matching REJECTS case below fails.
    """
    return {
        'schemaVersion': '1.1', 'producer': 'plugin', 'method': 'log-share/1', 'damageBasis': 'dealt',
        'totalDamage': 600, 'attributedDamage': 500, 'unattributedDamage': 100,
        'coverage': {
            'creditedShare': 500.0 / 600.0, 'unattributedShare': 100.0 / 600.0,
            'analyzableDealt': 600, 'excludedDamage': 400,
            'analysisDamageCoverage': 0.6, 'creditCoverageWithinAnalyzed': 500.0 / 600.0,
            'overallAttributedCoverage': 0.5, 'hits': 5,
        },
        'damageLedger': {
            'totalsDealt': 1000, 'events': 10, 'analyzableHits': 5, 'outsideTeamHits': 3,
            'outsideTeamDealt': 400, 'unknownAttackerHits': 2, 'unknownAttackerDealt': 400,
            'eventSumAll': 1400, 'reconciliationGap': 0,
        },
        'actors': [{'key': 1, 'name': 'Alpha', 'directDamage': 600, 'baseCredit': 500,
                    'selfRuleCredit': 0, 'assistCredit': 0, 'receivedAssist': 100, 'totalCredit': 500}],
        'rules': [{'ruleName': 'x', 'kind': 'given', 'side': 'vic', 'hits': 1, 'damageEquivalent': 500}],
        'links': [{'fromKey': 1, 'toKey': 1, 'amount': 500, 'hits': 1}],
    }


def _contrib_fixture_120():
    """R61: the same acceptance sample one contract step later. Same-team damage (the enemy 回復反転
    channel, which schema 1.1 still counted inside analyzableDealt) is now OUT of the pool and carried by
    the ledger's third bucket:
        totalsDealt 800 = analyzable 400 + outsideTeam 400 (the game's dealt -- selfTeam is NOT in it)
        events 10 = analyzableHits 4 + outsideTeamHits 3 + unknownAttackerHits 2 + selfTeamHits 1
        eventSumAll 1400 = 400 + 400 + 200 + 400  (== totals.taken; selfTeam 200 lands HERE)
        attributed 300 + unattributed 100 == analyzable 400
    """
    return {
        'schemaVersion': '1.2', 'producer': 'plugin', 'method': 'log-share/1', 'damageBasis': 'dealt',
        'totalDamage': 400, 'attributedDamage': 300, 'unattributedDamage': 100,
        'coverage': {
            'creditedShare': 0.75, 'unattributedShare': 0.25, 'analyzableDealt': 400,
            'excludedDamage': 400, 'analysisDamageCoverage': 0.5,
            'creditCoverageWithinAnalyzed': 0.75, 'overallAttributedCoverage': 0.375, 'hits': 4,
        },
        'damageLedger': {
            'totalsDealt': 800, 'events': 10, 'analyzableHits': 4, 'outsideTeamHits': 3,
            'outsideTeamDealt': 400, 'unknownAttackerHits': 2, 'unknownAttackerDealt': 400,
            'selfTeamHits': 1, 'selfTeamDealt': 200, 'eventSumAll': 1400, 'reconciliationGap': 0,
        },
        # R62: `hits` must PARTITION the ledger (sum(actor.hits) == analyzableHits == 4) -- the fixture
        # claimed 5 while the ledger it ships said 4, which the new aggregate identity caught.
        'actors': [{'key': 1, 'name': 'Alpha', 'directDamage': 400, 'baseCredit': 300,
                    'selfRuleCredit': 0, 'assistCredit': 0, 'receivedAssist': 100, 'totalCredit': 300,
                    'friendly': 200, 'friendlyHits': 1, 'hits': 4}],
        'rules': [{'ruleName': 'x', 'kind': 'given', 'side': 'vic', 'hits': 1, 'damageEquivalent': 300}],
        'links': [{'fromKey': 1, 'toKey': 1, 'amount': 300, 'hits': 1}],
    }


def _fixture_113():
    """A 1.7.13 export: every version-gated block, including the 1.2 contract and the config echo."""
    d = _fixture_178()
    d['version'] = '1.7.13'
    d['config'] = {'filterFriendlyFire': False}
    d['contribution'] = _contrib_fixture_120()
    # R107: under schema 1.2 the same-team bucket is OUT of analyzableDealt, so the game's dealt is
    # analyzable 400 + outsideTeam 400 = 800, and taken closes as dealt 800 + selfTeam 200 + unattributed
    # 400 = 1400 (== eventSumAll). The 1.1 numbers in _fixture_178 do not apply here.
    d['totals']['dealt'] = 800
    d['totals']['taken'] = 1400
    return d


def _fixture_114():
    """A 1.7.14 export: 1.7.13 plus the damage-detail channel's REJECTED-figure counter (R62 A)."""
    d = _fixture_113()
    d['version'] = '1.7.14'
    d['hitDetail']['matchRejected'] = 0
    return d


def _taken_base():
    """A 1.7.30 export: everything the round gates require (paramOwners 1.7.2, atkAdd 1.7.4, config
    1.7.12, hitDetail.matchRejected 1.7.14) so a case can only fail on the thing it is about."""
    d = _fixture_114()
    d['version'] = '1.7.30'
    return d


def _taken_fixture(version='1.1'):
    """A faithful R80 takenBreakdown section: two victims and every partition identity satisfied.

    Victim 1 (ally, position 1, key 1) took 300 nominal in two hits -- 200 from a resolvable attacker
    and 100 of same-team damage -- of which 240 landed. Victim 2 (enemy, position unreadable, key 2)
    has no resolvable attacker at all, which is the case that must NOT be folded into a unit bucket.
    Section totals: hits 3, nominal 350, taken 240, residual 110, friendly 100, unknown 50.

    `version` defaults to 1.1 (R80): no dimension is capped, so the bucket lists are complete.
    """
    return {
        'schemaVersion': version, 'method': 'by-event/1', 'basis': 'nominal',
        'hits': 3, 'nominal': 350, 'taken': 240, 'residual': 110,
        'friendly': 100, 'friendlyHits': 1, 'unknown': 50, 'unknownHits': 1,
        'actors': [
            {'key': 1, 'name': 'Alpha', 'team': 1, 'ally': True, 'position': 1, 'hits': 2,
             'nominal': 300, 'taken': 240, 'residual': 60, 'friendly': 100, 'friendlyHits': 1,
             'unknown': 0, 'unknownHits': 0,
             'bySource': [{'key': 2, 'name': 'DOT', 'amount': 100, 'hits': 1, 'quality': ''},
                          {'key': 1, 'name': 'DirectAttack', 'amount': 200, 'hits': 1, 'quality': ''}],
             'byHitType': [{'key': 1, 'name': 'Physical', 'amount': 300, 'hits': 2,
                            'quality': '近似 1/2'}],
             'byAttacker': [{'key': 9, 'name': 'Beta', 'amount': 200, 'hits': 1, 'quality': ''}],
             'byEffect': [{'key': 77, 'name': 'effect77', 'amount': 300, 'hits': 2, 'quality': ''}],
             'byStatus': [{'status': 'poison', 'applier': 'Gamma', 'amount': 100, 'hits': 1}]},
            {'key': 2, 'name': 'Bravo', 'team': 2, 'ally': False, 'position': 0, 'hits': 1,
             'nominal': 50, 'taken': 0, 'residual': 50, 'friendly': 0, 'friendlyHits': 0,
             'unknown': 50, 'unknownHits': 1,
             'bySource': [{'key': 11, 'name': 'Drain', 'amount': 50, 'hits': 1, 'quality': ''}],
             'byHitType': [{'key': -1, 'name': 'unidentified', 'amount': 50, 'hits': 1, 'quality': ''}],
             'byAttacker': [],
             'byEffect': [{'key': 0, 'name': 'unidentified', 'amount': 50, 'hits': 1, 'quality': ''}],
             'byStatus': []}],
    }


def _fixture_178():
    """A 1.7.8 export carries every version-gated block (paramOwners 1.7.2, atkAdd 1.7.4, ledger 1.7.8)."""
    d = _fixture('1.7.8')
    d['paramOwners'] = _paramowners_fixture()
    d['atkAdd'] = _atkadd_fixture()
    d['totals']['dealt'] = 1000
    d['totals']['unattributedDamage'] = 400
    # 1.7.9: the game's own taken accumulator, consistent with dealt+unattributed (1000 + 400) and with
    # the fixture ledger's eventSumAll (1400). The checker ties all three together. R107: the 1.2 variant
    # (_fixture_113) rewrites dealt/taken, because there selfTeam is a separate bucket that `dealt` omits.
    d['totals']['taken'] = 1400
    d['contribution'] = _contrib_fixture_178()
    return d


def _fixture_174():
    """A 1.7.4 fixture must satisfy BOTH version-gated requirements: paramOwners (1.7.2) and, unless the
    case deliberately omits it, atkAdd (1.7.4)."""
    d = _fixture('1.7.4')
    d['paramOwners'] = _paramowners_fixture()
    return d


def _atkadd_fixture():
    """The attribution counters: nine refusal counters, the emitted total, and (1.7.8/P1-A) the four
    self-attribution counters with their partition identity selfValues == selfByKey + selfByNameFallback.
    The extra keys are harmless for the 1.7.4 cases, which only require the older set."""
    return {'hits': 5475, 'emitted': 5391, 'selfValues': 7, 'skippedGuard': 131,
            'skippedCollision': 807, 'skippedUnowned': 0, 'skippedOwnerNull': 0,
            'skippedNegative': 0, 'skippedType': 0,
            'selfByKey': 5, 'selfByNameFallback': 2, 'nameCollision': 1, 'ownerUnknown': 2}


def _paramowners_fixture():
    """A minimal 阶段 G section: one applied 攻击力 entry whose giver IS named, plus the second owner
    side left null, because recording both sides is the point of the channel."""
    return {
        'reads': 24, 'errors': 0, 'firstError': '', 'units': 12,
        'entriesSeen': 96, 'entryReads': 96, 'entriesDropped': 0, 'budgetCapped': 0,
        'ownerNull': 0, 'ownerSelf': 40, 'ownerOther': 56, 'keyOwnerNull': 96,
        'ownerErrors': 0, 'crossChecked': 56, 'mismatch': 0, 'distinctOwners': 8,
        'maxEntriesPerRead': 64, 'maxUnionRows': 1024, 'maxEntryReadsPerBattle': 20000,
        'unionOverflow': 0,
        'rows': [{'unit': '-1|Alpha', 'owner': 'Lunaris', 'keyOwner': None, 'tgt': 'ATK',
                  'ty': 'Actual', 'val': 300, 'vTgt': 'ATK', 'vTy': 'Actual',
                  'ref': '/refExistenceTime3000', 'firstT': 1.0, 'lastT': 60.0, 'seen': 24}],
    }


def _hp_fixture():
    return {
        'schemaVersion': '1.0', 'method': 'sampled-maxlife/1', 'intervalMs': 200, 'sampledUnits': 1,
        'units': [{'key': 3, 'name': '城塞', 'firstMax': 1000, 'lastMax': 1400, 'unreadable': 0,
                   'dropped': 0,
                   'changes': [{'t': 1.6, 'from': 1000, 'to': 1400, 'delta': 400}]}],
    }


def _skilltl_fixture():
    """R101: a well-formed skillTimeline section -- the shape a 401002-like battle produces: one 奥义 row
    with a folded burst, and one 自動1 row that was only ever TRIED (25 calls, never executed) and therefore
    carries no stamp at all."""
    return {
        'schemaVersion': '1.0', 'method': 'skill-activation/1',
        'cmd': 41, 'skl': 1, 'tries': 25, 'foreign': 0, 'dropped': 0, 'droppedAttemptRows': 0,
        'clockShift': 0.9,
        'rows': [
            {'unit': 'ルナリス', 'skill': '水神クタアト', 'kind': '奥义', 'type': 2, 'cool': 40.0,
             'n': 2, 't': [16.90, 65.20], 'merged': 1, 'events': 3, 'cells': 1, 'tries': 0,
             'med': 48.30, 'ch': ['skl'], 'desc': '敵1体に攻撃力×5のダメージを与える'},
            {'unit': 'ルナリス', 'skill': '古代の加護', 'kind': '自动1', 'type': 3, 'cool': 20.0,
             'n': 0, 't': [], 'merged': 0, 'events': 0, 'cells': 0, 'tries': 25,
             'med': 0.0, 'ch': ['cmd'], 'desc': ''},
        ],
        'attemptRows': [
            {'unit': 'ルナリス', 'skill': '古代の加護', 'kind': '自动1', 'type': 3, 'count': 25},
        ],
    }


def _giveraw_fixture():
    """R102: a well-formed giveTalentRaw section -- the 城塞 case (three 被伤害 entries) that motivated it."""
    return {
        'schemaVersion': '1.0', 'method': 'raw-give-list/1',
        'reads': 24, 'errors': 0, 'entryReadErrors': 0,
        'chkError': '', 'shareScans': 5, 'shareErrors': 0,
        'victims': 1, 'victimsDropped': 0, 'variantsDropped': 0, 'entriesDropped': 0,
        'maxVictims': 48, 'maxEntriesPerVictim': 16,
        'shares': [{'name': 'T.O.W.E.R.typeR', 'team': 1, 'p': 30, 'active': True,
                    'n': 5, 'firstT': 5.0, 'lastT': 27.0}],
        'shareTimeline': [{'n': 40, 'firstT': 2.0, 'lastT': 89.73,
                           'sig': 'T.O.W.E.R.typeR|1|30|1;T.O.W.E.R.typeR|1|60|0'}],
        'units': [{
            'name': '城塞', 'team': 2, 'captures': 6,
            'variants': [{
                'n': 6, 'raw': 3, 'firstT': 5.87, 'lastT': 21.27,
                'entries': [
                    {'i': 0, 'ty': 1006, 'p0': 30, 'p1': 0, 'p2': 0, 'give': True, 'del': False,
                     'tt': 3, 'rng': 1, 'tid': 1006, 'act': 2, 'giv': False, 'gidx': 0,
                     'cond': '', 'craw': 't2032/n1/oGreaterOrEqual/d1;t40000/n1/o/d1',
                     'chk': True, 'lim': True, 'own': 'ホルテウス', 'ocraw': 't2044/n0/o/d-1',
                     'tac': 2, 'abk': False, 'rself': False, 'mrange': False, 'srange': False,
                     'p3': 0, 'apb': False, 'play': True, 'ask': -1},
                    {'i': 1, 'ty': 1006, 'p0': 60, 'p1': 0, 'p2': 0, 'give': True, 'del': False,
                     'tt': 1, 'rng': 1, 'tid': 1006, 'act': 0, 'giv': False, 'gidx': 1,
                     'cond': 'IsFrozen', 'craw': 't3/n1/oGreater/d1',
                     'chk': False, 'lim': True,
                     'tac': 0, 'abk': False, 'rself': False, 'mrange': False, 'srange': False,
                     'p3': 0, 'apb': False, 'play': True, 'ask': -1},
                    {'i': 2, 'ty': 1006, 'p0': 90, 'p1': 0, 'p2': 0, 'give': True, 'del': False,
                     'tt': 3, 'rng': 1, 'tid': 1006, 'act': 2, 'giv': False, 'gidx': 2,
                     'cond': '', 'craw': 't2032/n3/oGreaterOrEqual/d3;t40000/n5/o/d5',
                     'chk': True, 'lim': True,
                     'tac': 2, 'abk': False, 'rself': False, 'mrange': False, 'srange': False,
                     'p3': 0, 'apb': False, 'play': True, 'ask': -1},
                ],
            }],
        }],
    }


def selftest():
    cases = []
    good = _fixture()
    cases.append(('accepts a well-formed 1.5.2 export', good, 0))

    # 1.5.2 gating: a 1.5.1 export has no facts identity keys and MUST still be accepted. Without this
    # case the new requirement would flag the entire archive while the self-test stayed green.
    old = _fixture('1.5.1')
    for k in ('atkName', 'vicName', 'atkTeam', 'vicTeam'):
        old['facts']['items'][0].pop(k, None)
    old['events'][0].pop('hitValue', None)
    cases.append(('accepts a 1.5.1 export without the 1.5.2 keys', old, 0))

    legacy = _fixture('1.4.0')
    for k in ('hitDetail', 'timeline', 'facts', 'factCoverage', 'giveTypeList', 'resistMaster',
              'statusValues', 'layout', 'liveRange', 'subParams', 'params', 'statsRows', 'paramOwners'):
        legacy.pop(k, None)
    for k in ('critObserved', 'critObservedYes', 'critAgree', 'critInferredButDenied',
              'critObservedButUnexplained'):
        legacy['reconcile'].pop(k, None)
    cases.append(('accepts a 1.4.0 export without the 1.5.0 keys', legacy, 0))

    miss = _fixture()
    miss.pop('facts')
    cases.append(('REJECTS a 1.5.0 export missing a root key', miss, 1))

    wrong = _fixture()
    wrong['events'][0]['factId'] = 'one'
    cases.append(('REJECTS a wrong event field type', wrong, 1))

    fold = _fixture()
    fold['events'][0]['calc']['fold'] = [{'side': 'atk', 'origin': 'o'}]
    cases.append(('REJECTS a fold entry missing its factor', fold, 1))

    ver = _fixture()
    ver['version'] = '1.5.0'
    ver['reconcile']['critInferredTolerance'] = 'x'
    cases.append(('REJECTS a wrong reconcile field type', ver, 1))

    # 1.5.2: the two new requirements must be shown to REJECT, not just to accept -- a checker that has
    # never been seen to say no is not a checker (the same lesson the 1.5.0 self-test was written for).
    noname = _fixture()
    noname['facts']['items'][0].pop('atkName')
    cases.append(('REJECTS a fact item without its 1.5.2 identity', noname, 1))

    badhit = _fixture()
    badhit['events'][0]['hitValue'] = 'x'
    cases.append(('REJECTS a non-integer hitValue', badhit, 1))

    # Phase E contribution section: present -> validated; absent -> accepted (1.5.5 archive stays green)
    c_ok = _fixture()
    c_ok['contribution'] = _contrib_fixture()
    cases.append(('accepts a well-formed contribution section', c_ok, 0))

    c_nokey = _fixture()
    c_nokey['contribution'] = _contrib_fixture()
    c_nokey['contribution'].pop('method')
    cases.append(('REJECTS a contribution section missing method', c_nokey, 1))

    c_badtype = _fixture()
    c_badtype['contribution'] = _contrib_fixture()
    c_badtype['contribution']['actors'][0]['totalCredit'] = 'many'
    cases.append(('REJECTS a non-numeric actor credit', c_badtype, 1))

    c_tot = _fixture()
    c_tot['contribution'] = _contrib_fixture()
    c_tot['contribution']['attributedDamage'] = 2900.0
    cases.append(('REJECTS a broken attributed+unattributed=total identity', c_tot, 1))

    # ... and the tolerance must not be so tight that independent integer rounding trips it
    c_round = _fixture()
    c_round['contribution'] = _contrib_fixture()
    c_round['contribution']['attributedDamage'] = 2999.0
    c_round['contribution']['unattributedDamage'] = 1.0
    cases.append(('accepts a 1-unit rounding gap in the totals identity', c_round, 0))

    # R102 giveTalentRaw: present -> validated; absent -> accepted (the whole pre-R102 archive stays green).
    g_ok = _fixture()
    g_ok['giveTalentRaw'] = _giveraw_fixture()
    cases.append(('accepts a well-formed giveTalentRaw section', g_ok, 0))

    g_noentry = _fixture()
    g_noentry['giveTalentRaw'] = _giveraw_fixture()
    g_noentry['giveTalentRaw']['units'][0]['variants'][0]['entries'][0].pop('tt')
    cases.append(('REJECTS a giveTalentRaw entry missing its trigger-timing column', g_noentry, 1))

    g_mismatch = _fixture()
    g_mismatch['giveTalentRaw'] = _giveraw_fixture()
    g_mismatch['giveTalentRaw']['victims'] = 2
    cases.append(('REJECTS a giveTalentRaw victims/units mismatch', g_mismatch, 1))

    g_cap = _fixture()
    g_cap['giveTalentRaw'] = _giveraw_fixture()
    g_cap['giveTalentRaw']['units'][0]['captures'] = 1
    cases.append(('REJECTS a giveTalentRaw variant seen more times than the list was read', g_cap, 1))

    g_flag = _fixture()
    g_flag['giveTalentRaw'] = _giveraw_fixture()
    g_flag['giveTalentRaw']['units'][0]['variants'][0]['entries'][0]['give'] = 1
    cases.append(('REJECTS a giveTalentRaw count where a flag belongs', g_flag, 1))

    # R102e/f: `craw`/`chk`/`lim` (entry) and `raw` (variant) are OPTIONAL -- a pre-R102e/f export that
    # still has the section must keep validating, so their ABSENCE is accepted but a WRONG TYPE is not.
    g_opt_absent = _fixture()
    g_opt_absent['giveTalentRaw'] = _giveraw_fixture()
    for k in ('craw', 'chk', 'lim'):
        g_opt_absent['giveTalentRaw']['units'][0]['variants'][0]['entries'][0].pop(k)
    g_opt_absent['giveTalentRaw']['units'][0]['variants'][0].pop('raw')
    cases.append(('accepts a giveTalentRaw entry/variant without the optional R102e/f columns', g_opt_absent, 0))

    g_badcraw = _fixture()
    g_badcraw['giveTalentRaw'] = _giveraw_fixture()
    g_badcraw['giveTalentRaw']['units'][0]['variants'][0]['entries'][0]['craw'] = 5
    cases.append(('REJECTS a giveTalentRaw condition-operator column of the wrong type', g_badcraw, 1))

    g_badchk = _fixture()
    g_badchk['giveTalentRaw'] = _giveraw_fixture()
    g_badchk['giveTalentRaw']['units'][0]['variants'][0]['entries'][0]['chk'] = 1
    cases.append(('REJECTS a giveTalentRaw game-verdict column of the wrong type', g_badchk, 1))

    g_badraw = _fixture()
    g_badraw['giveTalentRaw'] = _giveraw_fixture()
    g_badraw['giveTalentRaw']['units'][0]['variants'][0]['raw'] = 'x'
    cases.append(('REJECTS a giveTalentRaw raw list count of the wrong type', g_badraw, 1))

    g_badown = _fixture()
    g_badown['giveTalentRaw'] = _giveraw_fixture()
    g_badown['giveTalentRaw']['units'][0]['variants'][0]['entries'][0]['own'] = 7
    cases.append(('REJECTS a giveTalentRaw giver column of the wrong type', g_badown, 1))

    g_badshare = _fixture()
    g_badshare['giveTalentRaw'] = _giveraw_fixture()
    g_badshare['giveTalentRaw']['shares'][0]['p'] = 'x'
    cases.append(('REJECTS a giveTalentRaw share entry of the wrong type', g_badshare, 1))

    g_badstl = _fixture()
    g_badstl['giveTalentRaw'] = _giveraw_fixture()
    g_badstl['giveTalentRaw']['shareTimeline'][0]['sig'] = 3
    cases.append(('REJECTS a giveTalentRaw share-timeline signature of the wrong type', g_badstl, 1))

    hp_ok = _fixture()
    hp_ok['hpTrace'] = _hp_fixture()
    cases.append(('accepts a well-formed hpTrace section', hp_ok, 0))

    hp_bad = _fixture()
    hp_bad['hpTrace'] = _hp_fixture()
    hp_bad['hpTrace']['units'][0]['changes'][0]['delta'] = 999
    cases.append(('REJECTS an hpTrace change whose delta contradicts from/to', hp_bad, 1))

    stl_ok = _fixture()
    stl_ok['skillTimeline'] = _skilltl_fixture()
    cases.append(('accepts a well-formed skillTimeline section', stl_ok, 0))

    stl_n = _fixture()
    stl_n['skillTimeline'] = _skilltl_fixture()
    stl_n['skillTimeline']['rows'][0]['n'] = 3
    cases.append(('REJECTS a skillTimeline row whose n disagrees with its stamp list', stl_n, 1))

    stl_ev = _fixture()
    stl_ev['skillTimeline'] = _skilltl_fixture()
    stl_ev['skillTimeline']['rows'][0]['merged'] = 0
    cases.append(('REJECTS a skillTimeline row where stamps+merged != events', stl_ev, 1))

    stl_ord = _fixture()
    stl_ord['skillTimeline'] = _skilltl_fixture()
    stl_ord['skillTimeline']['rows'][0]['t'] = [65.20, 65.20]
    cases.append(('REJECTS two skillTimeline stamps at the same instant', stl_ord, 1))

    stl_cells = _fixture()
    stl_cells['skillTimeline'] = _skilltl_fixture()
    stl_cells['skillTimeline']['rows'][0]['cells'] = 2
    cases.append(('REJECTS a skillTimeline cell count above its merged tally', stl_cells, 1))

    stl_orphan = _fixture()
    stl_orphan['skillTimeline'] = _skilltl_fixture()
    stl_orphan['skillTimeline']['attemptRows'][0]['skill'] = '別のスキル'
    cases.append(('REJECTS a skillTimeline attempt row with no row to attach to', stl_orphan, 1))

    stl_tries = _fixture()
    stl_tries['skillTimeline'] = _skilltl_fixture()
    stl_tries['skillTimeline']['rows'][1]['tries'] = 5
    cases.append(('REJECTS a skillTimeline row whose tries disagree with its attempt row', stl_tries, 1))

    stl_desc = _fixture()
    stl_desc['skillTimeline'] = _skilltl_fixture()
    stl_desc['skillTimeline']['rows'][0]['desc'] = 'あ' * 200
    cases.append(('REJECTS a skillTimeline description longer than the writer cut', stl_desc, 1))

    stl_kind = _fixture()
    stl_kind['skillTimeline'] = _skilltl_fixture()
    stl_kind['skillTimeline']['rows'][0]['kind'] = '自動1'
    cases.append(('REJECTS a skillTimeline kind label that contradicts its type', stl_kind, 1))

    ovz_ok = _fixture()
    ovz_ok['overflowCensus'] = _ovz_fixture()
    cases.append(('accepts a well-formed overflowCensus section', ovz_ok, 0))

    ovz_landed = _fixture()
    ovz_landed['overflowCensus'] = _ovz_fixture()
    ovz_landed['overflowCensus']['rows'][0]['landed'] = 76015
    cases.append(('REJECTS an overflowCensus row whose landed is the overflow', ovz_landed, 1))

    ovz_calls = _fixture()
    ovz_calls['overflowCensus'] = _ovz_fixture()
    ovz_calls['overflowCensus']['oversized'] = 3
    cases.append(('REJECTS an overflowCensus whose oversized exceeds its calls', ovz_calls, 1))

    # R116 (1.7.64): published-vs-landed/2 adds legacyPublished + lifeHealed and pins published == landed.
    ovz_v2_ok = _fixture()
    ovz_v2_ok['overflowCensus'] = _ovz_fixture()
    ovz_v2_ok['overflowCensus'].update({
        'schemaVersion': '1.1', 'method': 'published-vs-landed/2',
        'published': 500000 + 397575, 'legacyPublished': 76015 + 397575, 'lifeHealed': 1,
    })
    cases.append(('accepts a well-formed published-vs-landed/2 overflowCensus', ovz_v2_ok, 0))

    ovz_v2_no_legacy = _fixture()
    ovz_v2_no_legacy['overflowCensus'] = _ovz_fixture()
    ovz_v2_no_legacy['overflowCensus'].update({
        'schemaVersion': '1.1', 'method': 'published-vs-landed/2',
        'published': 500000 + 397575,
    })
    cases.append(('REJECTS published-vs-landed/2 without legacyPublished/lifeHealed', ovz_v2_no_legacy, 1))

    ovz_v2_healed = _fixture()
    ovz_v2_healed['overflowCensus'] = _ovz_fixture()
    ovz_v2_healed['overflowCensus'].update({
        'schemaVersion': '1.1', 'method': 'published-vs-landed/2',
        'published': 500000 + 397575, 'legacyPublished': 76015 + 397575, 'lifeHealed': 5,
    })
    cases.append(('REJECTS overflowCensus.lifeHealed exceeding lifeReadable', ovz_v2_healed, 1))

    # R113/P2 (1.7.63): givenCopies.skipped, actors[].survival, actors[].profile, skillTimeline.enemyRows.
    gc_ok = _fixture()
    gc_ok['givenCopies'] = {'hits': 5, 'sameGi': 3, 'diffGi': 2, 'unreadGi': 0, 'skipped': 2}
    cases.append(('accepts well-formed givenCopies with skipped <= diffGi', gc_ok, 0))

    gc_bad = _fixture()
    gc_bad['givenCopies'] = {'hits': 5, 'sameGi': 3, 'diffGi': 1, 'unreadGi': 0, 'skipped': 2}
    cases.append(('REJECTS givenCopies.skipped exceeding diffGi', gc_bad, 1))

    gc_type = _fixture()
    gc_type['givenCopies'] = {'hits': 5, 'sameGi': 3, 'diffGi': 2, 'unreadGi': 0, 'skipped': True}
    cases.append(('REJECTS boolean givenCopies.skipped', gc_type, 1))

    def _sample_profile():
        return {
            'unitId': 101, 'level': 90, 'maxLevel': 90, 'rarity': 5, 'hitType': 1, 'position': 2,
            'base': {'life': 10000, 'power': 5000, 'def': 300, 'mdef': 200, 'critRate': 10, 'critDmg': 150,
                     'penetration': 0, 'range': 300, 'atkSpeed': 100, 'atkInterval': 60, 'atkCount': 1,
                     'targetNum': 1, 'blockNum': 1},
            'live': {'maxLife': 50000, 'power': 12000, 'def': 500, 'mdef': 400, 'critRate': 30,
                     'critRateNoCap': 30, 'critRateLimit': 50, 'critDmg': 160, 'penetration': 15,
                     'atkSpeed': 120, 'healRate': 100, 'evasion': 10, 'skillCharge': 100, 'overCharge': 100},
            'equips': [{'id': 1, 'itemId': 'eq1', 'name': 'Sword', 'rarity': 4, 'life': 100, 'power': 200,
                        'def': 0, 'mdef': 0, 'range': 0, 'atkSpeed': 0, 'atkInterval': 0}],
            'skills': [{'id': 10, 'type': 2, 'kind': '奥义', 'name': 'Burst', 'level': 5, 'firstCool': 10.0,
                        'cool': 20.0, 'duration': 8.0, 'range': 300, 'stock': 1, 'desc': 'boom'}],
        }

    act_ok = _fixture()
    act_ok['actors'] = [{
        'key': 1, 'name': 'Alpha', 'team': 1,
        'survival': {'minHpPct': 12.5, 'endHpPct': 45.0, 'endLife': 22500, 'endMaxLife': 50000,
                     'dead': False, 'deathCount': 1, 'deathTime': 14.2},
        'profile': _sample_profile(),
    }]
    cases.append(('accepts well-formed actors[].survival and actors[].profile', act_ok, 0))

    act_empty_surv = _fixture()
    act_empty_surv['actors'] = [{'key': 1, 'name': 'Alpha', 'team': 1, 'survival': {}}]
    cases.append(('REJECTS empty actors[].survival (unobserved must be omitted)', act_empty_surv, 1))

    act_bad_surv = _fixture()
    act_bad_surv['actors'] = [{'key': 1, 'name': 'Alpha', 'team': 1,
                               'survival': {'minHpPct': 10.0, 'endHpPct': 50.0, 'dead': False,
                                            'deathCount': 0, 'deathTime': 12.0}}]
    cases.append(('REJECTS actors[].survival.deathTime when deathCount is 0', act_bad_surv, 1))

    act_empty_prof = _fixture()
    act_empty_prof['actors'] = [{'key': 1, 'name': 'Alpha', 'team': 1, 'profile': {}}]
    cases.append(('REJECTS empty actors[].profile (uncaptured must be omitted)', act_empty_prof, 1))

    act_empty_skills = _fixture()
    act_empty_skills['actors'] = [{'key': 1, 'name': 'Alpha', 'team': 1,
                                   'profile': dict(_sample_profile(), skills=[])}]
    cases.append(('REJECTS empty actors[].profile.skills (must be omitted when empty)', act_empty_skills, 1))

    stl_enemy_ok = _fixture()
    stl_enemy_ok['skillTimeline'] = _skilltl_fixture()
    stl_enemy_ok['skillTimeline']['enemyRows'] = [dict(stl_enemy_ok['skillTimeline']['rows'][0], unit='EnemyA')]
    cases.append(('accepts well-formed skillTimeline.enemyRows', stl_enemy_ok, 0))

    stl_enemy_empty = _fixture()
    stl_enemy_empty['skillTimeline'] = _skilltl_fixture()
    stl_enemy_empty['skillTimeline']['enemyRows'] = []
    cases.append(('REJECTS empty skillTimeline.enemyRows (must be omitted when empty)', stl_enemy_empty, 1))

    stl_enemy_bad = _fixture()
    stl_enemy_bad['skillTimeline'] = _skilltl_fixture()
    stl_enemy_bad['skillTimeline']['enemyRows'] = [dict(stl_enemy_bad['skillTimeline']['rows'][0], unit='EnemyA', n=9)]
    cases.append(('REJECTS skillTimeline.enemyRows row whose n disagrees with stamps', stl_enemy_bad, 1))

    gtr_scans_bad = _fixture()
    gtr_scans_bad['giveTalentRaw'] = {
        'schemaVersion': '1.0', 'method': 'raw-give-list/1', 'reads': 1, 'errors': 0, 'entryReadErrors': 0,
        'chkError': '', 'shareScans': 1, 'shareErrors': 0, 'shareTrackedScans': -1, 'shareFallbackScans': 0,
        'victims': 0, 'victimsDropped': 0, 'variantsDropped': 0, 'entriesDropped': 0,
        'maxVictims': 64, 'maxEntriesPerVictim': 64, 'units': [],
    }
    cases.append(('REJECTS negative giveTalentRaw.shareTrackedScans', gtr_scans_bad, 1))

    c_actor = _fixture()
    c_actor['contribution'] = _contrib_fixture()
    c_actor['contribution']['actors'][1]['assistCredit'] = 1.0
    cases.append(('REJECTS a broken per-actor base+self+assist=total identity', c_actor, 1))

    # 1.7.12/1.2: the regrouped F5 row prints 自身 and 被队友分走; the guard must reject a row whose
    # own-hit ledger does not close, or the column would be decoration. R62 moved this control onto the
    # 1.2 fixture: the identity is only asserted for is_120 (49 of the 271 REAL 1.7.11 rows break it).
    c_own = _fixture_113()
    c_own['contribution']['actors'][0]['receivedAssist'] = 1500.0
    cases.append(('REJECTS a broken per-actor base+self+received=direct identity (1.2)', c_own, 1))

    c_norecv = _fixture()
    c_norecv['contribution'] = _contrib_fixture()
    c_norecv['contribution']['actors'][0].pop('receivedAssist')
    cases.append(('REJECTS an actor without receivedAssist', c_norecv, 1))

    c_share = _fixture()
    c_share['contribution'] = _contrib_fixture()
    c_share['contribution']['coverage']['unattributedShare'] = 0.2
    cases.append(('REJECTS a broken credited+unattributed share identity', c_share, 1))

    # the degradation stub (an internal error) must be LOUD, not silently accepted as zeroes
    c_err = _fixture()
    c_err['contribution'] = {'schemaVersion': '1.0', 'method': 'log-share/1', 'damageBasis': 'dealt',
                             'error': 'NullReferenceException: boom'}
    cases.append(('REJECTS a degraded contribution error stub', c_err, 1))

    # 1.7.9's per-hit givenFoldOn is OPTIONAL (older exports cannot carry it), so the accept case must
    # not be a bare fixture: a 1.7.2+ version demands paramOwners and a 1.7.4+ version demands atkAdd, and
    # those unrelated misses would make the case fail for the wrong reason. _fixture_178() is the
    # complete 1.7.8 document, which is the right base for "the field is accepted when present".
    pb_taken = _fixture_178()
    pb_taken['contribution']['damageLedger']['eventSumAll'] = 9999
    cases.append(('REJECTS a ledger that disagrees with the game\'s totals.taken', pb_taken, 1))

    pb_taken2 = _fixture_178()
    pb_taken2['totals']['taken'] = 12345
    cases.append(('REJECTS totals.taken != dealt+unattributedDamage', pb_taken2, 1))

    c_gfo_ok = _fixture_178()
    c_gfo_ok['events'][0]['calc']['givenFoldOn'] = True
    cases.append(('accepts a per-hit givenFoldOn', c_gfo_ok, 0))

    c_gfo_bad = _fixture_178()
    c_gfo_bad['events'][0]['calc']['givenFoldOn'] = 'yes'
    cases.append(('REJECTS a non-boolean per-hit givenFoldOn', c_gfo_bad, 1))

    c_old = _fixture('1.5.1')
    for k in ('atkName', 'vicName', 'atkTeam', 'vicTeam'):
        c_old['facts']['items'][0].pop(k, None)
    c_old['events'][0].pop('hitValue', None)
    cases.append(('accepts a 1.5.1 export with no contribution section', c_old, 0))

    # ---- R79 (1.7.29) takenBreakdown, extended by R80 (1.7.30). The section is REQUIRED from 1.7.29 on
    # and merely optional before it, and every identity it states is a claim the page reads aloud: the
    # victim total must survive being split five ways, and the attacker dimension plus the two
    # unbucketed amounts must reconstruct it. A file that breaks one of those must be caught here,
    # because on the page it would look like a plausible number. R80 added the schema claim itself: 1.1
    # means "no dimension is capped", so an R80 export still calling itself 1.0 must be rejected.
    t_ok = _taken_base()
    t_ok['takenBreakdown'] = _taken_fixture()
    cases.append(('accepts a well-formed 1.7.30 takenBreakdown section (schema 1.1)', t_ok, 0))

    t_old = _fixture_114()
    t_old['takenBreakdown'] = _taken_fixture()
    cases.append(('accepts a 1.7.28 export carrying takenBreakdown (pre-R79 shape check only)',
                  t_old, 0))

    t_10 = _taken_base()
    t_10['version'] = '1.7.29'
    t_10['takenBreakdown'] = _taken_fixture('1.0')
    cases.append(('accepts a 1.7.29 export whose section still declares the capped 1.0 shape', t_10, 0))

    t_abs = _taken_base()
    cases.append(('REJECTS a 1.7.30 export without takenBreakdown', t_abs, 1))

    t_cap = _taken_base()
    t_cap['takenBreakdown'] = _taken_fixture('1.0')
    cases.append(('REJECTS a 1.7.30 export that still claims the capped 1.0 shape', t_cap, 1))

    t_sv = _taken_base()
    t_sv['takenBreakdown'] = _taken_fixture('2.0')
    cases.append(('REJECTS a takenBreakdown schemaVersion outside the vocabulary', t_sv, 1))

    t_src = _taken_base()
    t_src['takenBreakdown'] = _taken_fixture()
    t_src['takenBreakdown']['actors'][0]['bySource'][0]['amount'] = 1
    cases.append(('REJECTS a bySource that does not sum to the victim nominal', t_src, 1))

    t_atk = _taken_base()
    t_atk['takenBreakdown'] = _taken_fixture()
    t_atk['takenBreakdown']['actors'][0]['byAttacker'][0]['amount'] = 100
    cases.append(('REJECTS a victim whose byAttacker+friendly+unknown != nominal', t_atk, 1))

    t_id = _taken_base()
    t_id['takenBreakdown'] = _taken_fixture()
    t_id['takenBreakdown']['taken'] = 100
    cases.append(('REJECTS a section whose taken+residual != nominal', t_id, 1))

    t_pos = _taken_base()
    t_pos['takenBreakdown'] = _taken_fixture()
    t_pos['takenBreakdown']['actors'][1]['position'] = 3
    cases.append(('REJECTS a position outside 0/1/2 (the game has two rows, plus unreadable)',
                  t_pos, 1))

    t_q = _taken_base()
    t_q['takenBreakdown'] = _taken_fixture()
    t_q['takenBreakdown']['actors'][0]['bySource'][0]['quality'] = '0/1'
    cases.append(('REJECTS a quality marker that is neither "" nor 近似 a/h', t_q, 1))

    t_m = _taken_base()
    t_m['takenBreakdown'] = _taken_fixture()
    t_m['takenBreakdown']['method'] = 'log-share/1'
    cases.append(('REJECTS a takenBreakdown built by the wrong method', t_m, 1))

    t_b = _taken_base()
    t_b['takenBreakdown'] = _taken_fixture()
    t_b['takenBreakdown']['basis'] = 'dealt'
    cases.append(('REJECTS a takenBreakdown over the wrong basis', t_b, 1))

    t_err = _taken_base()
    t_err['takenBreakdown'] = {'schemaVersion': '1.1', 'method': 'by-event/1', 'basis': 'nominal',
                               'error': 'NullReferenceException: boom'}
    cases.append(('REJECTS a degraded takenBreakdown error stub', t_err, 1))

    # 1.7.2 (阶段 G) paramOwners. The requirement is version-gated, and the owner is allowed to be NULL,
    # because "the game never fills Owner" is a RESULT this channel must be able to report -- while a
    # wrong type, a missing counter or a row without its owner FIELD must all be rejected.
    p_ok = _fixture('1.7.2')
    p_ok['paramOwners'] = _paramowners_fixture()
    cases.append(('accepts a well-formed 1.7.2 paramOwners section', p_ok, 0))

    p_abs = _fixture('1.7.2')
    cases.append(('REJECTS a 1.7.2 export without paramOwners', p_abs, 1))

    p_old = _fixture('1.7.1')
    p_old['paramOwners'] = _paramowners_fixture()
    cases.append(('accepts a 1.7.1 export carrying paramOwners', p_old, 0))

    p_type = _fixture('1.7.2')
    p_type['paramOwners'] = _paramowners_fixture()
    p_type['paramOwners']['entryReads'] = 'x'
    cases.append(('REJECTS a wrong paramOwners counter type', p_type, 1))

    p_row = _fixture('1.7.2')
    p_row['paramOwners'] = _paramowners_fixture()
    p_row['paramOwners']['rows'][0].pop('val')
    cases.append(('REJECTS a paramOwners row without its value', p_row, 1))

    p_field = _fixture('1.7.2')
    p_field['paramOwners'] = _paramowners_fixture()
    p_field['paramOwners']['rows'][0].pop('owner')
    cases.append(('REJECTS a paramOwners row without an owner field', p_field, 1))

    p_v2 = _fixture('1.7.2')
    p_v2['paramOwners'] = _paramowners_fixture()
    p_v2['paramOwners']['entriesTotal'] = 24447
    p_v2['paramOwners']['ownerGetters'] = 15539
    cases.append(('accepts a rev2 paramOwners section with the scan counters', p_v2, 0))

    p_v2bad = _fixture('1.7.2')
    p_v2bad['paramOwners'] = _paramowners_fixture()
    p_v2bad['paramOwners']['entriesTotal'] = 'many'
    cases.append(('REJECTS a wrong optional paramOwners counter type', p_v2bad, 1))

    a_ok = _fixture_174()
    a_ok['atkAdd'] = _atkadd_fixture()
    cases.append(('accepts a well-formed 1.7.4 atkAdd counter block', a_ok, 0))

    a_abs = _fixture_174()
    cases.append(('REJECTS a 1.7.4 export without the atkAdd counters', a_abs, 1))

    a_type = _fixture_174()
    a_type['atkAdd'] = _atkadd_fixture()
    a_type['atkAdd']['emitted'] = 'x'
    cases.append(('REJECTS a wrong atkAdd counter type', a_type, 1))

    a_nogiver = _fixture_174()
    a_nogiver['atkAdd'] = _atkadd_fixture()
    a_nogiver['events'][0]['calc']['atkAdd'] = [{'side': 'atk', 'kind': 'atkadd', 'origin': 'atkadd#x',
                                                'label': 'l', 'factor': 1.2}]
    cases.append(('REJECTS an atkAdd fold without a giver', a_nogiver, 1))

    # ---- P1-A (1.7.8): the self counters and their partition identity
    s_ok = _fixture('1.7.8')
    s_ok['paramOwners'] = _paramowners_fixture()
    s_ok['atkAdd'] = _atkadd_fixture()
    cases.append(('accepts the 1.7.8 self-attribution counters', s_ok, 0))

    s_missing = _fixture('1.7.8')
    s_missing['paramOwners'] = _paramowners_fixture()
    s_missing['atkAdd'] = _atkadd_fixture()
    s_missing['atkAdd'].pop('selfByKey')
    cases.append(('REJECTS a 1.7.8 export without selfByKey', s_missing, 1))

    s_identity = _fixture('1.7.8')
    s_identity['paramOwners'] = _paramowners_fixture()
    s_identity['atkAdd'] = _atkadd_fixture()
    s_identity['atkAdd']['selfValues'] = 9   # 5 + 2 != 9
    cases.append(('REJECTS a broken selfValues == selfByKey + selfByNameFallback', s_identity, 1))

    # R92: the granted-row split's counters are validated whenever present, so the bound can be shown to
    # REJECT on an export that is otherwise complete for its version -- a checker that has never said no
    # is not a checker.
    a_1742 = _fixture('1.7.8')
    a_1742['paramOwners'] = _paramowners_fixture()
    a_1742['atkAdd'] = _atkadd_fixture()
    a_1742['atkAdd']['grantFellBackToHolder'] = a_1742['atkAdd']['emitted'] + 1
    a_1742['atkAdd']['selfBecauseRefUnmodelled'] = a_1742['atkAdd']['selfValues'] + 1
    cases.append(('REJECTS an atkAdd fallback counter above the rows it counts', a_1742, 1))

    a_1742_ok = _fixture('1.7.8')
    a_1742_ok['paramOwners'] = _paramowners_fixture()
    a_1742_ok['atkAdd'] = _atkadd_fixture()
    a_1742_ok['atkAdd']['grantFellBackToHolder'] = 3
    a_1742_ok['atkAdd']['selfBecauseRefUnmodelled'] = 2
    cases.append(('accepts the R92 counters inside their bounds', a_1742_ok, 0))

    a_fold = _fixture_174()
    a_fold['atkAdd'] = _atkadd_fixture()
    a_fold['events'][0]['calc']['atkAdd'] = [{'side': 'atk', 'kind': 'atkadd', 'origin': 'atkadd#x',
                                              'label': 'l', 'factor': 1.2, 'byUnit': 'x'}]
    cases.append(('accepts a well-formed atkAdd fold', a_fold, 0))

    p_null = _fixture('1.7.2')
    p_null['paramOwners'] = _paramowners_fixture()
    p_null['paramOwners']['rows'][0]['owner'] = None
    p_null['paramOwners']['ownerNull'] = 1
    cases.append(('accepts a row whose owner is unreadable (a reportable result)', p_null, 0))

    # ---- P0-B (1.7.8) schema 1.1: the acceptance sample of the review, and one REJECT case per way the
    # ledger can be mis-built. Every one of these failed before the fix in the sense that the OLD checker
    # accepted the old (double-counting) totalDamage convention -- the 1.1 cases below pin the new one.
    cases.append(('accepts the 1.7.8 schema 1.1 acceptance sample (P0-B)', _fixture_178(), 0))

    pb_old = _fixture_178()
    pb_old['contribution']['totalDamage'] = 700   # = analyzable + unattributed, the pre-1.7.8 convention
    cases.append(('REJECTS the pre-1.7.8 totalDamage convention (analyzable+unattributed)', pb_old, 1))

    pb_conserve = _fixture_178()
    pb_conserve['contribution']['unattributedDamage'] = 200  # 500+200 != 600
    cases.append(('REJECTS a 1.1 file where attributed+unattributed != analyzableDealt', pb_conserve, 1))

    pb_noled = _fixture_178()
    pb_noled['contribution'].pop('damageLedger')
    cases.append(('REJECTS a 1.1 file with no damageLedger', pb_noled, 1))

    pb_merge = _fixture_178()
    pb_merge['contribution']['coverage']['excludedDamage'] = 800  # merged with the out-of-scope bucket
    cases.append(('REJECTS excludedDamage that was merged with out-of-scope damage', pb_merge, 1))

    pb_ratio = _fixture_178()
    pb_ratio['contribution']['coverage']['analysisDamageCoverage'] = 0.5
    cases.append(('REJECTS a wrong analysisDamageCoverage', pb_ratio, 1))

    pb_gap = _fixture_178()
    pb_gap['contribution']['damageLedger']['outsideTeamDealt'] = 100  # 600+100 != 1000
    cases.append(('REJECTS a broken ledger identity (analyzable+outsideTeam != totalsDealt)', pb_gap, 1))

    pb_unroutable = _fixture_178()
    pb_unroutable['totals']['unattributedDamage'] = 999
    cases.append(('REJECTS unknownAttackerDealt that disagrees with totals.unattributedDamage', pb_unroutable, 1))

    pb_hits = _fixture_178()
    pb_hits['contribution']['damageLedger']['events'] = 11
    cases.append(('REJECTS a broken ledger hit identity', pb_hits, 1))

    pb_null = _fixture_178()
    pb_null['contribution']['coverage']['analysisDamageCoverage'] = None  # denominator IS known
    cases.append(('REJECTS a null ratio whose denominator is known', pb_null, 1))

    pb_zero = _fixture_178()
    pb_zero['totals']['dealt'] = 0
    pb_zero['totals']['unattributedDamage'] = 0
    pb_zero['totals']['taken'] = 0   # the game-side accumulator of an empty battle, same as dealt/unattributed
    c0 = pb_zero['contribution']
    c0['totalDamage'] = 0; c0['attributedDamage'] = 0; c0['unattributedDamage'] = 0
    c0['coverage'].update({'creditedShare': 0.0, 'unattributedShare': 0.0, 'analyzableDealt': 0,
                           'excludedDamage': 0, 'analysisDamageCoverage': None,
                           'creditCoverageWithinAnalyzed': None, 'overallAttributedCoverage': None,
                           'hits': 0})
    c0['damageLedger'].update({'totalsDealt': 0, 'events': 0, 'analyzableHits': 0, 'outsideTeamHits': 0,
                               'outsideTeamDealt': 0, 'unknownAttackerHits': 0, 'unknownAttackerDealt': 0,
                               'eventSumAll': 0, 'reconciliationGap': 0})
    c0['actors'] = []
    cases.append(('accepts an empty battle (ratios null, zero denominators)', pb_zero, 0))

    # the ledger identity compares two independent accumulators, so a 1-unit drift on a 500M battle must
    # be ACCEPTED (a tighter check would reject real files); a dropped bucket must still be caught.
    pb_drift = _fixture_178()
    _c = pb_drift['contribution']
    _c['coverage'].update({'analyzableDealt': 300000000, 'analysisDamageCoverage': 0.6,
                           'overallAttributedCoverage': 0.5})
    _c['totalDamage'] = 300000000
    _c['attributedDamage'] = 250000000
    _c['unattributedDamage'] = 50000000
    _c['coverage']['creditCoverageWithinAnalyzed'] = 250000000.0 / 300000000.0
    _c['coverage']['creditedShare'] = 250000000.0 / 300000000.0
    _c['coverage']['unattributedShare'] = 50000000.0 / 300000000.0
    _c['damageLedger'].update({'totalsDealt': 500000000, 'outsideTeamDealt': 199999999})
    cases.append(('accepts a 1-unit ledger drift on a 500M battle', pb_drift, 0))

    pb_drop = _fixture_178()
    pb_drop['contribution']['damageLedger']['outsideTeamDealt'] = 0   # the whole bucket dropped
    cases.append(('REJECTS a dropped outside-team bucket on a 1e4 battle', pb_drop, 1))

    # 1.7.12: the same-team split. Present -> type-checked and its identity asserted; absent -> accepted
    # (the whole pre-1.7.12 archive must stay green).
    f_ok = _fixture_178()
    f_ok['contribution']['actors'][0].update({'friendly': 150.0, 'friendlyHits': 2,
                                              'hostileDamage': 450.0, 'hits': 5})
    cases.append(('accepts an actor with a closing friendly+hostile split', f_ok, 0))

    f_bad = _fixture_178()
    f_bad['contribution']['actors'][0].update({'friendly': 150.0, 'friendlyHits': 2,
                                               'hostileDamage': 1000.0, 'hits': 5})
    cases.append(('REJECTS an actor whose friendly+hostile != direct', f_bad, 1))

    f_hits = _fixture_178()
    f_hits['contribution']['actors'][0].update({'friendly': 150.0, 'friendlyHits': 9,
                                                'hostileDamage': 450.0, 'hits': 5})
    cases.append(('REJECTS friendlyHits above the actor hits', f_hits, 1))

    f_type = _fixture_178()
    f_type['contribution']['actors'][0]['friendly'] = 'many'
    cases.append(('REJECTS a non-numeric actor friendly', f_type, 1))

    # 1.7.12 root config: the settings that change the meaning of existing numbers must be stated by the
    # file itself, and the requirement is version-gated so the archive stays valid.
    cfg_ok = _fixture_178()
    cfg_ok['version'] = '1.7.12'
    cfg_ok['config'] = {'filterFriendlyFire': True}
    cases.append(('accepts a 1.7.12 export stating filterFriendlyFire', cfg_ok, 0))

    cfg_abs = _fixture_178()
    cfg_abs['version'] = '1.7.12'
    cases.append(('REJECTS a 1.7.12 export without its config block', cfg_abs, 1))

    cfg_type = _fixture_178()
    cfg_type['version'] = '1.7.12'
    cfg_type['config'] = {'filterFriendlyFire': 'yes'}
    cases.append(('REJECTS a non-boolean filterFriendlyFire', cfg_type, 1))

    # ---- R61 (schema 1.2): same-team damage left the analysed pool ----
    c12 = _fixture_113()
    cases.append(('accepts a well-formed 1.2 section (selfTeam bucket in the ledger)', c12, 0))

    c12_noledger = _fixture_113()
    c12_noledger['contribution']['damageLedger'].pop('selfTeamDealt')
    cases.append(('REJECTS a 1.2 ledger without the selfTeam bucket', c12_noledger, 1))

    c12_ident = _fixture_113()
    c12_ident['contribution']['damageLedger']['selfTeamDealt'] = 10
    cases.append(('REJECTS a 1.2 ledger whose buckets do not reach totalsDealt', c12_ident, 1))

    c12_hits = _fixture_113()
    c12_hits['contribution']['damageLedger']['selfTeamHits'] = 7
    cases.append(('REJECTS a 1.2 ledger whose hit buckets do not reach events', c12_hits, 1))

    c12_actor = _fixture_113()
    c12_actor['contribution']['actors'][0].pop('friendly')
    cases.append(('REJECTS a 1.2 actor without the excluded same-team amount', c12_actor, 1))

    # ---- R62 (1.7.14, A): the damage-detail channel's rejected-figure counter ----
    # The requirement is version-gated, so the whole pre-R62 archive keeps validating; a 1.7.14 file that
    # omits the counter is REJECTED rather than read as "nothing was ever rejected".
    c14 = _fixture_114()
    cases.append(('accepts a 1.7.14 export carrying hitDetail.matchRejected', c14, 0))

    c14_abs = _fixture_114()
    del c14_abs['hitDetail']['matchRejected']
    cases.append(('REJECTS a 1.7.14 export without hitDetail.matchRejected', c14_abs, 1))

    c14_type = _fixture_114()
    c14_type['hitDetail']['matchRejected'] = 'two'
    cases.append(('REJECTS a non-integer hitDetail.matchRejected', c14_type, 1))

    # ---- R62 (C): the fold list's SIDES and the two summary multipliers must agree ----
    c14_fold_ok = _fixture_114()
    c14_fold_ok['events'][0]['calc']['dealtMult'] = 1.15
    c14_fold_ok['events'][0]['calc']['takenMult'] = 1.0
    cases.append(('accepts a 1.7.14 calc whose fold sides match dealtMult/takenMult', c14_fold_ok, 0))

    c14_fold_bad = _fixture_114()
    c14_fold_bad['events'][0]['calc']['dealtMult'] = 1.0
    c14_fold_bad['events'][0]['calc']['takenMult'] = 1.15
    cases.append(('REJECTS a 1.7.14 calc whose fold sides do not match the multipliers', c14_fold_bad, 1))

    # A <= 1.7.13 export keeps validating: the old bucketing is not a defect of those files.
    old_fold = _fixture_113()
    old_fold['events'][0]['calc']['dealtMult'] = 1.15
    old_fold['events'][0]['calc']['takenMult'] = 1.0
    cases.append(('accepts a 1.7.13 calc with the pre-R62 bucketing', old_fold, 0))

    # ---- R62: two actor rules that REAL data falsified, and the identities that replace them ----
    # (1) friendlyHits vs hits: under 1.2 they are DISJOINT buckets (in-pool vs excluded same-team), so
    # more same-team hits than in-pool hits is normal -- 26 real rows in the live corpus (1.7.13/1.7.15).
    f_ok12 = _fixture_113()
    f_ok12['contribution']['actors'][0].update({'friendly': 900.0, 'friendlyHits': 9})
    cases.append(('accepts a 1.2 actor with more same-team hits than in-pool hits', f_ok12, 0))
    # ... while the <= 1.1 contract still forbids it (that is where `hits` counted every hit).
    f_bad11 = _fixture_178()
    f_bad11['contribution']['actors'][0].update({'friendly': 900.0, 'friendlyHits': 9, 'hits': 5})
    cases.append(('REJECTS a 1.1 actor whose friendlyHits exceed its hits', f_bad11, 1))
    # (2) the per-actor rows must PARTITION the analysed pool: sum(hits) == ledger.analyzableHits
    # (measured 0 mismatches on all 38 real 1.2 sections) -- the fixture itself used to break it.
    sum_bad = _fixture_113()
    sum_bad['contribution']['actors'][0]['hits'] = 9
    cases.append(('REJECTS a 1.2 section whose actor hits do not sum to the ledger', sum_bad, 1))
    sum_bad2 = _fixture_113()
    sum_bad2['contribution']['actors'][0]['directDamage'] = 999
    cases.append(('REJECTS a 1.2 section whose directDamage does not sum to analyzableDealt', sum_bad2, 1))
    # (3) base+self+received == direct is a 1.2 identity only; 49 of the 271 real 1.7.11 rows break it.
    old11 = _fixture_178()
    old11['contribution']['actors'][0]['directDamage'] = 900
    cases.append(('accepts a 1.1 actor whose directDamage the old formula cannot close', old11, 0))

    # ---- 1.7.66 (P0-A.3): optional enemyShieldTrace (PvP enemy Player barrier timeline) ----
    est_ok = _fixture_114()
    est_ok['enemyShieldTrace'] = {
        'schemaVersion': '1.1', 'method': SHIELD_METHOD,
        'activeIntervalMs': 50, 'idleIntervalMs': 200,
        'sampledUnits': 1, 'blindUnits': [],
        'units': [{
            'key': 2001, 'name': 'EnemyUnit', 'samples': 2, 'unreadable': 0, 'dropped': 0,
            'peak': 5000, 'lastLife': 2000, 'lastActive': True, 'everActive': True, 'absorbed': 3000,
            'absorbs': [{'t': 1.5, 'amount': 3000, 'kind': 'absorbed', 'gap': 0.2}],
        }],
    }
    cases.append(('accepts a well-formed optional enemyShieldTrace', est_ok, 0))

    est_bad = _fixture_114()
    est_bad['enemyShieldTrace'] = {'schemaVersion': '1.1', 'method': SHIELD_METHOD}
    cases.append(('REJECTS a malformed enemyShieldTrace missing required keys', est_bad, 1))

    out = []
    fails = 0
    for label, doc, want_bad in cases:
        probs, missing, cov = check_export(doc)
        got = len(probs) + len(missing)
        ok = (got > 0) if want_bad else (got == 0)
        if not ok:
            fails += 1
        out.append('%-4s %-52s caught=%d%s' % ('PASS' if ok else 'FAIL', label, got,
                                               ('  [' + '; '.join((probs + missing)[:3]) + ']') if got else ''))
    io.open(os.path.join(ROOT, 'export_schema_selftest.txt'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('selftest cases=%d failed=%d' % (len(cases), fails))
    for line in out:
        print(line.encode('ascii', 'replace').decode('ascii'))
    return fails


def main(argv):
    global REPORT
    if '--selftest' in argv:
        return 1 if selftest() else 0
    argv = list(argv)
    # RF0 section 5.4 (output isolation): the report used to be written to a FIXED path inside
    # _dpsm_work, so an acceptance batch rewrote a file outside its own directory. --report lets the
    # caller send it into the batch archive; the default is unchanged for standalone use.
    if '--report' in argv:
        i = argv.index('--report')
        if i + 1 >= len(argv):
            print('--report needs a path')
            return 2
        REPORT = os.path.abspath(argv[i + 1])
        del argv[i:i + 2]
    paths = [a for a in argv[1:] if not a.startswith('--')]
    if not paths:
        allf = sorted(glob.glob(os.path.join(EXPORTS, '*.json')), key=os.path.getmtime)
        if not allf:
            print('no exports at %s (cleared 2026-10-03; re-run after the next battle)' % EXPORTS)
            return 0
        paths = [allf[-1]]
    bad = report(paths)
    print('checked %d file(s), problems=%d, report=%s' % (len(paths), bad, REPORT))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
