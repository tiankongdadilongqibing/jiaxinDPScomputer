using System;

namespace BehaviorTests;

internal static class Program
{
	/// <summary>Pinned case total. Deleting a case, or dropping a whole group from Main, fails the run.
	/// R66: 1002 -> 1076 (+74: 47 in policy/skill-timeline, 27 in ui/skill-timeline-text).
	/// R67: 1076 -> 1090 (+14: burst multiplicity/cells, wider stamp cells, the skl channel).
	/// R69: 1090 -> 1140 (+50: +16 policy/skill-timeline for the cooldown fold, +14 policy/skill-activation
	/// for the Using verdict, +18 policy/skill-attempts for the attempt tallies and their rows, +2 for the
	/// whole-page width pin, and the rewritten page cases -- the deleted `rec` channel cases are inside that
	/// delta).
	/// R71: 1171 -> 1205 (+34: +31 policy/battle-clock-calibration for the origin shift -- the lag arithmetic
	/// from the charge counters, its bounds, the median, the one-origin-per-battle rule -- plus 3 for the
	/// page's origin line).
	/// R72: 1205 -> 1254 (+49: +48 for the hold that makes the shift LAND -- policy/clock-origin-hold 33,
	/// runtime/clock-origin 11, runtime/clock-origin-counter 4 -- plus 1 case for the hold-overflow refusal
	/// in policy/battle-clock-calibration, and the counters-shape pin moved from 13 to 16 members, which is
	/// a rename rather than a new case).
	/// R75: 1275 -> 1298 (+23 for policy/absorb-classify: what withheld part of a hit, the decision order that
	/// names an OBSERVED carrier, and the rule that an unobserved or unreadable one is never named).
	/// R76: 1298 -> 1307 (+9 net: the group was rewritten around the measured law
	/// `res == max(0, nominal - lifeBefore)` -- the OVERSIZED hit became its own family with its own split
	/// (`landed`/`overflow`), the life reading got the veto that removes R75's false `Masked` bucket, and the
	/// two-tier row budget that keeps the deciding rows out of `dropped` is pinned here).
	/// R78: 1307 -> 1328 (+21 for policy/absorb-wording: the two published labels renamed for what R76 measured
	/// them to be, the printed residual read from the game's own value with the `×0.242` counterfactual pinned,
	/// the non-exclusion of the split and the residual on one row, and the `[ABSPROBE] note` sentences).
	/// R81: 1460 -> 1469 (+9 in ui/taken-page: each of the six sub-tables' LABEL row carries its own section
	/// tag -- the thing the renderer turns into six different bright colours so a hundreds-of-rows page can be
	/// scanned by section -- plus the two guard cases that no bucket row is tagged and that the six sections
	/// plus "no section" are seven distinct values, a case that goes red if a tag value is copy-pasted).
	/// R82: 1469 -> 1499 (+30 in ui/hotkey-bar: every bar's text pinned byte-for-byte against the literal
	/// it replaced, the ordered list of what a click on that bar does, the rule that a page title and a
	/// separator are NOT clickable, and the width fallback the first un-measured frame uses).
	/// R83: 1499 -> 1506 (+7 in ui/taken-page: the share columns are 8 wide, so a full `100.00%` -- seven
	/// columns, and `PadL` never shrinks a full cell -- keeps a space of its own instead of being rendered
	/// against the hit count as `2100.00%`; plus the amount column's label, which may say 伤害 and not 金额).
	/// R84: 1506 -> 1526 (+20 in ui/taken-page: the page prints ONE character, picked by clicking a name in a
	/// 角色 list above the table -- the list must offer every character with its own position, mark the one on
	/// screen, wrap at five names, fall back to the first entry for an unknown key, and the whole-team total
	/// row must stay labelled as the whole team's).
	/// R85: 1526 -> 1544 (+16 in ui/detail-perspective: the F6 detail view gained the 承伤明细 perspective, so
	/// the subject/counterparty verdicts, the named 未知来源 bucket, the key/matcher agreement of the F7 filter
	/// and the three words that name the side on screen are executed rather than eyeballed; +2 in ui/hotkey-bar
	/// for the F2 entry and its label in both directions).
	/// R86: 1544 -> 1546 (+2 in ui/detail-perspective: 承伤明细 lists only the units that actually took damage.
	/// The page registers every ally actor of the session before it accumulates anything, so a unit the battle
	/// never touched used to enter the F11/F12 rotation as a zero row whose body could only print
	/// "(该角色本场没有受击事件)"; the list verdict is now pure and pinned in both directions -- dropped on the
	/// taken side, kept on the dealt side, where a unit that dealt nothing IS a real answer).
	/// R87: 1546 -> 1576 (+30 in atkadd/self-declared: 方案A, the census of the addends the fold classified as
	/// the holder's own. The two mapping tables it rests on cannot be read off the code -- they were MEASURED
	/// against abilities whose printed name states the same fact -- and the team scope is the whole reason the
	/// match is decidable in a mirror battle. Both are executed here, together with the two identities the
	/// guard asserts and the writer's bytes, which R80 taught us to parse back rather than trust).
	/// R88: 1576 -> 1600 (+24 in atkadd/probe: the attack-power probe's bounded store. The sampling rule
	/// (a row budget AND a per-signature budget, so a sample can never become all one unit), the -1 vs 0
	/// distinction for unreadable stats, the reset, and the writer's bytes -- which R80 taught us to parse
	/// back rather than trust).
	/// R89: 1600 -> 1629 (+29 in atkadd/grant + atkadd/grant-match: the charge a REFERENCED addend really
	/// carries (a coefficient times a live stat, not a flat number -- the probe measured 1.00..1.02 per unit
	/// of the referenced stat within one signature), the verdict that separates a team-wide grant from a
	/// real self-buff (the holder's own loadout), and the team-scoped matcher that names the declarer, which
	/// is the only thing that makes a mirror battle decidable).
	/// R90: 1629 -> 1639 (+10 in extract/self-ref: 回復反転 reports no attacker, so the hit reaches the
	/// contribution core with AttackerKey == 0 and Friendly == true. The cases pin that the victim is NOT
	/// credited with a 自伤 it never performed, that the hit stays in selfTeam* (and out of unknownAttacker,
	/// which is what keeps `totalsDealt == analyzable + outsideTeam + selfTeam` exact), and that a NAMED
	/// same-team attacker keeps publishing its amount).
	/// R91: 1639 -> 1645 (+6 in policy/owner-fallback: R90 only dropped the owner==VICTIM self-reference,
	/// and the user's re-test showed the teammate half is the same defect -- 回復反転 names the HEALER as
	/// the owner, so a same-team owner is never an attacker either. The verdict that decides this is now a
	/// pure policy the suite executes, with the two cases that must NOT change (an owner on the other team
	/// is the summon case the fallback exists for; a missing owner is the calc-source route)).
	/// R92: 1645 -> 1672 (+19 in the new atkadd/grant-split group, +4 in atkadd/ref-unmodelled, +4 in
	/// atkadd/grant-fallback: two GRANTED addends the same hit carries used to
	/// collapse into ONE fold row whose DeclKeys held every key, and the matcher -- which deliberately
	/// takes the single key that resolves -- then handed that whole row (every key, every magnitude) to
	/// the one giver it named. A fold row now answers for exactly one runtime key, so a match can only
	/// move the addend it actually resolved; the grouping of items the game labelled with a TEAMMATE is
	/// untouched, and two adds of the SAME key stay one row. The two counters the fix adds are pinned
	/// too: selfBecauseRefUnmodelled counts a self addend whose RefType the model does not read, and
	/// grantFellBackToHolder counts the grants the roster could not name -- and reads 0, never stale,
	/// on a settle that has no grant at all).
	///
	/// R94: 1672 -> 1689 (+17 in ui/shield-trace: the F6 承伤明细 page's 护盾 column is fed by a TIMER
	/// sample of `Character.Barrier.mLife` rather than by an event field, because a shield that nullifies a
	/// hit stops it before `BattleObject.Damage` runs -- MEASURED 2026-10-10 (quest 411001) the shielded
	/// units recorded 0/1/2 hits while their shields drained 14967 -> 0. The cases pin the three verdicts
	/// the renderer leans on: "no shield" is not "a shield worth 0", a spent-but-ACTIVE shield prints its
	/// zero, and an expired shield stops being reported at its own off-sample -- plus the cap, the
	/// unreadable reading, and the words).
	///
	/// R95: 1689 -> 1702 (+13, same group: a fully-absorbed attack leaves NO event -- the shield stops it
	/// before `BattleObject.Damage` runs on the character -- so the DROP in the sampled value is the only
	/// record of the hit that exists. The cases pin that a drop is a hit while a RISE (a re-grant) is not,
	/// that an UNREADABLE reading is never booked as an absorption of the whole shield, that a drop which
	/// turns the shield off is flagged as ambiguous rather than asserted, and that the block's words state
	/// where the number came from).
	/// R97: 1713 -> 1715 (+2, ui/detail-perspective: a unit whose バリア ate every attack has NO 受击 event
	/// either -- the shield stops the hit before `BattleObject.Damage` runs on the character -- so the R86
	/// "no hits, not listed" rule would drop exactly the units the shield was protecting, and the 护盾吸收
	/// block would have nowhere to print. The shield tally now keeps them, and only on 承伤明细).
	/// R98: 1715 -> 1739 (+24, atkadd/value: every 攻击力 entry of the 增益 text now carries the attack
	/// power it actually contributed. The fold groups entries by (type,value) ALONE -- it drops the
	/// reference on purpose -- so one fold row can stand for two entries and the value has to come from the
	/// ITEM list, identified by its OWN index; attaching by position would put a 攻击力 number on 贯通率.
	/// The cases pin that index lockstep, the arithmetic against the measured テトラ hit (4117 power,
	/// 物防162/魔防210/耐久2225, whose entries must sum to P-B), and both refusals -- a hit the model
	/// declined charges nothing and says 未计入, and an entry whose reference was not resolved prints its
	/// value WITH the marker that says the value is the declared one).
	/// R99: 1739 -> 1749 (+10, same ui/shield-trace group: the shield column kept being reported as
	/// incomplete, and the reason it could never be checked is that the timeline existed only in memory --
	/// the runtime log is deleted at every launch. Three fixes, three sets of cases: an UNREADABLE reading is
	/// no longer stored as an observation (it used to become the drop baseline, so the next real drop failed
	/// the `_prevActive` test and vanished -- 10000 -> read fails -> 7500 booked nothing while 2,500 had
	/// really been absorbed), the sampler now runs at 50 ms while any ally's shield is up (the measured
	/// attack cadence is 0.17-0.20 s, the same order as the old 200 ms, so consecutive hits merged and a
	/// drain-plus-regrant inside one interval netted out as a rise and was lost), and the export carries a
	/// `shieldTrace` section whose `absorbed` must equal the sum of its drops).
	/// R100: 1751 -> 1769 (+18, new ui/shield-timeline group: the 护盾 block printed only the DROPS, so a
	/// shield granted at t=2.9 s and first hit at t=78.6 s read as a shield that had existed for the last
	/// 21 s -- MEASURED 2026-10-11 (quest 411001, 1.7.51), where メアリー's ten samples are five rises and
	/// five falls. The rises are kept now (`ShieldTrace.Grants`) and the block prints the merged timeline
	/// with the untouched stretch after each grant; the idle annotation is suppressed whenever a reading
	/// failed in the battle, because then "nothing was recorded" no longer proves "the value stood still".
	/// A grant-only unit also gets a block and a sentence of its own, and a same-instant grant/drop pair
	/// puts the grant first (the value has to be on the page before the hit that spends it).
	/// R101: 1769 -> 1776 (+7, new policy/pair-trust group: `CalcBreakdown.PairTrusted` is what R62's
	/// record-rejection gate reads, and it only accepted "live-same"/"value" -- so a live-age composition
	/// that the game's own record corroborates (the AoE case: one calc, one record per target) was reported
	/// untrusted and could never reject a contradicting figure. Measured 2026-10-11 over the 659-export
	/// corpus: 15,290 live-age hits, exactly 6 corroborated, and all 6 have record hit type == composition
	/// hit type (2), so no existing verdict moves; "fifo" stays untrusted because its flag is false by
	/// construction.
	/// R102 (步骤 C): 1776 -> 1794 (+18 in policy/given-cond-applies, policy/given-sub-tier,
	/// policy/given-sub-factor: the two PURE halves of a victim's GRANTED 被伤害 chain -- the
	/// InvokingCondition gate (fail-open: an unreadable verdict KEEPS the entry) and the 1060 伤害代偿 tier
	/// pick (largest active p; tier 0 / out-of-range all collapse to factor 1.0 so an unreadable scan never
	/// invents a reduction). Measured 2026-10-13 over battle_9999_20261013_233230: a 城塞 folds only the
	/// satisfied 1006 subset plus the same-team ally's active 1060 tier, not all three 1006 entries at once).
	/// R102q: 1794 -> 1802 (+8 in policy/given-sub-scope: the 1060 substitution is confined to the CITADEL
	/// (kind "C"). Measured 2026-10-14 over 6 battles: citadel hits fit 168/340 WITH the fold vs 33/340
	/// without, while 1803 'P' hits fit 971 WITHOUT vs 2 with -- applying it to a player unit is a
	/// systematic over-reduction, the bug the user caught).
	/// R103: 1802 -> 1834 (+22 in policy/hp-trace for the max-HP (耐久) change store -- baseline /
	/// unchanged / rise / fall / unreadable / cap; +9 in ui/detail-timeline for the merged 承伤明细 rows
	/// the user asked for: the heal row, the max-HP change row (signed) and the heading; +1 in
	/// export/hp-trace for the section's bytes).
	/// R105: 1834 -> 1835 (+1 in ui/detail-shield: "the-change-time-leads-the-row" -- the 护盾时间线 rows
	/// now start with the change instant instead of the ordinal, so grants and drops line up on the left).
	/// R107: 1835 -> 1840 (+5 in export/contribution-ledger: the published reconciliationGap must NOT
	/// subtract the same-team bucket -- `totals.dealt` is the game's own sum over actors, and a 回復反転
	/// hit has no attacker, so the game books it in `totals.taken` only. Measured 2026-10-18 on quest
	/// 9999: 4,493,843 + 4,406,566 == 8,900,409 == totals.dealt, while selfTeam 1,837,481 is exactly the
	/// false gap R61 published).
	/// R108: 1840 -> 1847 (+7 in export/calc-rate: the exported triple must close -- attackPower*ratio ==
	/// power for the attack the chain PRINTS, not for the raw read -- and a power read with two or more
	/// distinct attack values is LOCKED, which is what a detached (脱手) DoT looks like. Measured
	/// 2026-10-18: one skill printed 系数 2.00/4.00/6.00 for the same power 18,960).
	/// R110: 1847 -> 1852 (+5 in extract/census: the actor row's own identity has FOUR terms. A fold share
	/// whose owner cannot be resolved is credited to nobody but is still part of what the attacker DEALT,
	/// so `directDamage == base+self+received+unattributedCredit`. Measured 2026-10-20: 131 of 647 rows
	/// failed the three-term form, and the per-file sum of the gaps equalled unattributedDamage exactly).
	/// R113/R114 fix (1.7.63): 1891 -> 1899 (+6 in policy/given-dup-copy for diff-gi duplicate copy
	/// skip while keeping same-gi stacking & unreadable fail-open; +2 in policy/overflow-accounting
	/// pinning Published = Landed on oversized/withheld/underflow hits).
	/// P2 (build & survival snapshot): 1899 -> 1913 (+5 in policy/actor-survival for death/revive/unreadable
	/// state machine; +9 in export/actor-profile for profile/equips/skill-kit & enemyRows JSON round-trip).
	/// R116 (1.7.64): 1913 -> 1920 (+7 in policy/overflow-accounting for LegacyPublished counterfactual,
	/// LifeHealedAfter instant-heal/revive detector, and CorroboratesOversized distinguishing post-hit heal
	/// from fixed-pool / true R76 mismatch).
	/// P0-A (1.7.66): 1920 -> 1937 (+14 in policy/given-activate-hittype for MatchesHitType on
	/// IsPhysicalAttack/IsMagicAttack/IsIgnoreAttack + hybrid/fail-open, +3 in policy/given-charge-limit
	/// for WithinChargeLimit fail-open).
	/// R119b (1.7.67): 1937 -> 1943 (+6 in policy/given-dup-hittype for ShouldDedupeDiffGi: allow
	/// distinct-trigger diff-gi pairs like ク＝ルヴィ 石化+凍結 to stack on single-type hits while
	/// keeping hybrid/unreadable dedup).
	/// P2-4 (1.7.68): 1943 -> 1945 (+2 in export/actor-profile for profile.liveStart omission when null
	/// and full JSON emission when captured at battle start).
	/// Post-P2 (1.7.70): 1945 -> 1947 (+2 in export/actor-profile for profile.factionId/factionName
	/// omission when 0/empty and emission when captured from PlayerData.Faction).
	/// </summary>
	public const int ExpectedCases = 1947;

	private static int Main(string[] args)
	{
		bool quiet = false;
		foreach (string a in args) if (a == "--quiet") quiet = true;

		var r = new Runner();
		r.Quiet = quiet;
		Console.WriteLine("BehaviorTests -- game-free execution of the real production sources");

		Cases.Clock(r);
		Cases.HitWindow(r);
		Cases.SessionState(r);
		Cases.Series(r);
		Cases.Cache(r);
		Cases.Tiered(r);
		// RF3: the extracted pure policies, plus grid sweeps against oracles transcribed from the
		// pre-extraction source (git 8f3aafd).
		Cases.Policy(r);
		// R102 (步骤 C): the two pure halves of a victim's GRANTED 被伤害 chain -- the InvokingCondition
		// gate and the 1060 伤害代偿 tier pick -- now executed as production code (the caller in the main
		// chain is not game-free, so the rule lives here).
		Cases.GivenCondition(r);
		// RF4: the cross-session state family (Start/End/resume/F9, consecutive battles).
		Cases.Runtime(r);
		// RF4 family 2: the battle-wide rule classification (the decision half of the registration path).
		Cases.GlobalRule(r);
		// RF4c: the battle-wide rule registry container (ownership + the register-before-finalise timing).
		Cases.Registry(r);
		// RF5: the cache decisions (staleness, source selection, reason texts).
		Cases.CachePolicy(r);
		// RF4 apply side: copies and the per-status factor.
		Cases.GlobalRuleApply(r);
		// RF4 third family: the per-battle counters and their reset transitions.
		Cases.Counters(r);
		// RF5b: the display formatter (widths, padding, numbers, fitting), executed as production code.
		Cases.DisplayFormatCases(r);
		// RF5c: the column definition of the three overlay tables.
		Cases.Columns(r);
		// RF5d: the data-row builders, constructed from the column definition.
		Cases.ColumnRows(r);
		// RF5e: the IMGUI fallback's contribution lines (same number formats as the panel).
		Cases.FallbackTextCases(r);
		// RF6a: the master-data official-name rule (the measured 刻印 collision cases).
		Cases.MasterDataLabel(r);
		// RF3c: the composition chain's tolerances and the crit observation window.
		Cases.CompositionTolerance(r);
		// RF4f: the per-battle activity ring (order, cap, clearing).
		Cases.CalcActivityLog(r);
		// RF5f: the contribution table's row values (shown rows vs summed rows).
		Cases.ContributionRowModelCases(r);
		Cases.ContributionRowModelTables(r);
		// RF4g: the attack snapshot (both halves required).
		Cases.AttackSnapshotCases(r);
		// RF4h: the process-level history ring.
		Cases.BattleHistoryRingCases(r);
		// RF5h: the no-separator whole-number formatter.
		Cases.DisplayFormatWholeCases(r);
		// Round 41: the cache decisions (1s throttle, F9 generation).
		Cases.CacheGenerationCases(r);
		// R52: the evidence-extraction flow (trigger key, bundle name, retention) and the unresolved-fold
		// census the bundle carries.
		Cases.ExtractionCases(r);
		// R56: the battle reference -- format, lifecycle, launch namespace, collision handling.
		Cases.BattleRefCases(r);
		// R63's `Cases.SkillCooldown` and the policy it executed were DELETED in R65: the premise ("the
		// auto-skill master stores seconds") was falsified by a live battle, so the group that pinned the
		// x30 conversion is gone with it. 1016 -> 1002 cases (16 removed, 2 added in the cadence group).
		// R64/R65: the auto-skill cadence arithmetic (charge rate, charge in seconds, interval, median).
		Cases.AutoSkillCadence(r);
		// R66: the 技能时间表 -- one row per (unit, skill) out of a raw activation stream (merge window,
		// battle-clock axis, order, burst/overflow marks) plus the page text built from it.
		Cases.SkillTimeline(r);
		// R72: the hold that makes R71's origin shift land (an event that arrives before the evidence is
		// replayed on the corrected axis instead of blocking the shift).
		Cases.ClockOriginHoldCases(r);
		// R74: the calibration sampler's own evidence (why "no samples" happened, one bucket per value) --
		// the line that replaces the structurally-useless `samples=0` R71/R72 shipped, plus the unit choice
		// for the first charge (`m_firstCoolTimeFrame` when it answers, the seconds property x units as the
		// recorded fallback).
		Cases.ClockLagDiagnosticsCases(r);
		// R75: which mechanism withheld part of a damage-application call (a barrier, a flat cut, a takeover,
		// or an honest "we did not see it"), decided from readings instead of from the difference -- plus the
		// `[ABSPROBE]` line that has to stay readable in every battle.
		Cases.AbsorbClassifyCases(r);
		// R78: the WORDS the split is published in (the two labels renamed for what R76 measured them to be,
		// the printed residual read from the game's own value instead of from the overflow, and the
		// `[ABSPROBE] note` sentences that say what a deciding verdict means).
		Cases.AbsorbWordingCases(r);
		// R114: the three amounts one hit can carry (published / nominal / landed) and which one the meter
		// books today -- the definition the overflow probe measures and the pending fix will switch.
		Cases.OverflowAccountingCases(r);
		// R79 受击来源拆分: the per-unit INCOMING damage projection (five dimensions partitioning one nominal,
		// the two amounts that belong to no attacker bucket, the fold that keeps the sum, the position
		// snapshot taken on a unit's first damage).
		Cases.TakenBreakdownCases(r);
		// R79: that projection's page -- the column geometry every padded row assumes, and the words (the
		// residual is never called an absorption; a best-effort bucket carries its `*`).
		Cases.TakenPageCases(r);
		// R80: the BYTES of the exported section. R79's writer emitted unquoted string values and no
		// compiled test could see the file it produced; this one parses it back.
		Cases.TakenExportCases(r);
		// R82: the clickable hotkey bars. The user's F3 collides with another program, so the printed
		// entries gained a mouse route -- with every key left exactly as it was, and with the bar text
		// still byte-for-byte the literal it replaced (the F6 view's hint tail is the one, deliberate,
		// exception: it moved from the pinned bar, which cannot carry click targets, into its own row).
		Cases.HotkeyBarCases(r);
		// R85: the F6 detail view's second perspective (承伤明细). The page reuses every number the events
		// already carry -- only WHICH END of an event is read changes -- so the verdicts and the words that
		// publish them are pure and live in Ui/DetailPerspective.cs, where the suite can hold them.
		Cases.DetailPerspectiveCases(r);
		// R94: the 承伤明细 page's 护盾 column. The remaining バリア value is a TIMER sample, not a field of
		// any event (a shield that nullifies a hit stops it before BattleObject.Damage runs, so the shielded
		// units have almost no 受击 records to hang it on), and the two things that must not drift are the
		// lookup ("the newest ACTIVE sample at or before this instant") and the words that publish it.
		Cases.ShieldTraceCases(r);
		// R103: the max-HP (耐久) trace and the merged 承伤明细 timeline (受击 + 回复 + 上限变化) it feeds.
		Cases.HpTraceCases(r);
		// R101: the export's `skillTimeline` section. The activation stamps used to exist only in memory and
		// as TEXT in the runtime log (deleted at every launch), so a timing question about a finished battle
		// could not be answered from the file at all. What must not drift: the row identities the schema
		// guard re-checks (n / merged / events / cells), the attempt tallies, and the escaping of the
		// description text that only ever reaches the file through this writer.
		Cases.SkillTimelineExportCases(r);
		// R107: the ledger's published reconciliation gap. The same-team bucket is TAKEN but never DEALT,
		// so subtracting it (R61) published a gap equal to the bucket on every 回復反転 battle.
		Cases.ContributionLedgerCases(r);
		// R108: the coefficient a hit publishes, and the detached (脱手) power-lock signature.
		Cases.CalcRateCases(r);
		// R96: the per-page 返回 slots. F6/F3/F5/F4 shared ONE field, so opening any of them FROM the detail
		// page made the detail page's own return target point at itself -- the `F6返回` entry then ran
		// `View = Detail`, i.e. the page it was leaving. The slots are now independent and a slot that holds
		// the page's own view is refused, so a 返回 can never be a no-op.
		Cases.PageReturnCases(r);
		Cases.AtkAddDeclareCases(r);
		Cases.AtkAddProbeCases(r);
		Cases.AtkAddGrantCases(r);
		Cases.AtkAddValueCases(r);
		Cases.ActorProfileCases(r);

		int fail = r.Failed;
		if (r.Cases != ExpectedCases)
		{
			Console.WriteLine("FAIL cases/pinned-total: got=" + r.Cases + " want=" + ExpectedCases);
			fail++;
		}
		Console.WriteLine("behavior tests: cases=" + r.Cases + " failed=" + fail + " pinned=" + ExpectedCases);
		Console.WriteLine(fail == 0 ? "== ALL PASS ==" : ("== " + fail + " FAILED =="));
		return fail == 0 ? 0 : 1;
	}
}
