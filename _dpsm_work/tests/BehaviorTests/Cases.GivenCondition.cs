using System;
using System.Collections.Generic;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R102 (步骤 C): the two PURE halves of a victim's GRANTED 被伤害 chain, pinned so the main-chain edit
	/// in CompositionProbe.GivenTalentDamage cannot silently change the rule. The production
	/// `GivenConditionPolicy` is game-free (no Unity / IL2CPP), so it is compiled here verbatim.
	///
	/// The MEASURED rule (battle_9999_20261013_233230): a 城塞's three 1006 被伤害- entries (30/60/90) are
	/// gated by InvokingCondition.Check(victim), and the 30% / 60% tiers are a same-team 1060 伤害代偿 whose
	/// ACTIVE tier this policy picks. Fail-open on BOTH halves: an unreadable verdict KEEPS the entry (never
	/// invent a skip); no active carrier is tier 0 --&gt; factor 1.0, so an unreadable scan can only ever
	/// leave the chain where it was, never invent a reduction.
	/// </summary>
	public static void GivenCondition(Runner r)
	{
		r.Group("policy/given-cond-applies");
		// FAIL-OPEN: an unreadable verdict (null) must KEEP the entry, exactly as the main chain intends.
		// A non-null true keeps it; a false drops it.
		r.True("null-verdict-keeps-the-entry (fail-open)", GivenConditionPolicy.Applies(null));
		r.True("true-verdict-keeps-the-entry", GivenConditionPolicy.Applies(true));
		r.True("false-verdict-drops-the-entry", !GivenConditionPolicy.Applies(false));

		r.Group("policy/given-sub-tier");
		// The active 1060 伤害代偿 tier among a team's entries: the LARGEST p whose condition holds.
		r.Eq("null-list-pair-is-tier-0", GivenConditionPolicy.SubstitutionTier(null, null), 0);
		r.Eq("empty-lists-is-tier-0", GivenConditionPolicy.SubstitutionTier(new List<int>(), new List<bool>()), 0);
		r.Eq("only-inactive-entries-is-tier-0",
		     GivenConditionPolicy.SubstitutionTier(new List<int> { 30, 60, 90 },
		                                           new List<bool> { false, false, false }), 0);
		r.Eq("largest-active-p-wins",
		     GivenConditionPolicy.SubstitutionTier(new List<int> { 30, 60, 90 },
		                                           new List<bool> { true, false, false }), 30);
		r.Eq("second-tier-active-wins",
		     GivenConditionPolicy.SubstitutionTier(new List<int> { 30, 60, 90 },
		                                           new List<bool> { false, true, false }), 60);
		r.Eq("two-active-takes-the-larger",
		     GivenConditionPolicy.SubstitutionTier(new List<int> { 30, 60, 90 },
		                                           new List<bool> { true, true, false }), 60);
		r.Eq("all-three-active-takes-90",
		     GivenConditionPolicy.SubstitutionTier(new List<int> { 30, 60, 90 },
		                                           new List<bool> { true, true, true }), 90);
		// Mismatched lengths: the SHORTER bound wins, so a lone active flag still selects its own p.
		r.Eq("mismatched-lengths-use-the-shorter",
		     GivenConditionPolicy.SubstitutionTier(new List<int> { 30, 60, 90 },
		                                           new List<bool> { true, false }), 30);

		r.Group("policy/given-sub-factor");
		// tier 0 (no substitution) and the out-of-range guards (&lt;=0 or &gt;=100) all collapse to 1.0, so
		// an unreadable scan can only ever leave the chain where it was -- never invent a reduction.
		r.EqD("tier-0-is-1.0 (no substitution)", GivenConditionPolicy.SubstitutionFactor(0), 1.0);
		r.EqD("tier-30-is-0.70", GivenConditionPolicy.SubstitutionFactor(30), 0.70);
		r.EqD("tier-60-is-0.40", GivenConditionPolicy.SubstitutionFactor(60), 0.40);
		r.EqD("tier-90-is-0.10", GivenConditionPolicy.SubstitutionFactor(90), 0.10);
		r.EqD("negative-tier-is-1.0 (refused)", GivenConditionPolicy.SubstitutionFactor(-1), 1.0);
		r.EqD("tier-100-is-1.0 (refused)", GivenConditionPolicy.SubstitutionFactor(100), 1.0);
		r.EqD("tier-over-100-is-1.0 (refused)", GivenConditionPolicy.SubstitutionFactor(150), 1.0);

		r.Group("policy/given-sub-scope");
		// The 1060 substitution is confined to the CITADEL. MEASURED 2026-10-14 over 6 battles: citadel hits
		// fit 168/340 WITH the fold vs 33/340 without, while 1803 'P' hits fit 971 WITHOUT vs 2 with -- the
		// bug the user caught (a player unit carried a 伤害代偿 that is not its own).
		r.True("citadel-kind-is-in-scope", GivenConditionPolicy.SubstitutionAppliesTo("C"));
		r.True("player-kind-is-out-of-scope", !GivenConditionPolicy.SubstitutionAppliesTo("P"));
		r.True("enemy-kind-is-out-of-scope", !GivenConditionPolicy.SubstitutionAppliesTo("E"));
		r.True("token-kind-is-out-of-scope", !GivenConditionPolicy.SubstitutionAppliesTo("T"));
		r.True("boss-kind-is-out-of-scope", !GivenConditionPolicy.SubstitutionAppliesTo("Boss"));
		r.True("bomb-kind-is-out-of-scope", !GivenConditionPolicy.SubstitutionAppliesTo("B"));
		r.True("empty-kind-is-out-of-scope", !GivenConditionPolicy.SubstitutionAppliesTo(""));
		// fail-open: an unreadable kind gets NO substitution (never invent a reduction).
		r.True("unreadable-kind-is-out-of-scope (fail-open)",
		       !GivenConditionPolicy.SubstitutionAppliesTo(null) && !GivenConditionPolicy.SubstitutionAppliesTo("?"));

		r.Group("policy/given-dup-copy");
		// R113 (1.7.63): measured across 70 v1.7.62 exports (35,473 hits).
		// Same give index (gi=1/1, e.g. two allies granting 被伤害+10%): MUST stack (not a duplicate).
		// Different give indices (gi=1/2, e.g. weekly arena 被伤害-50%): non-stacking duplicate copy (skip).
		// Unreadable give index (< 0): fail-open (never drop a copy we cannot prove is a duplicate).
		r.True("same-give-index-still-stacks", !GivenConditionPolicy.IsDuplicateCopy(1, 1));
		r.True("different-give-index-is-a-duplicate-copy", GivenConditionPolicy.IsDuplicateCopy(1, 2));
		r.True("reverse-different-give-index-is-a-duplicate-copy", GivenConditionPolicy.IsDuplicateCopy(2, 1));
		r.True("unreadable-first-give-index-is-fail-open", !GivenConditionPolicy.IsDuplicateCopy(-1, 2));
		r.True("unreadable-current-give-index-is-fail-open", !GivenConditionPolicy.IsDuplicateCopy(1, -1));
		r.True("both-unreadable-give-indices-are-fail-open", !GivenConditionPolicy.IsDuplicateCopy(-1, -1));

		r.Group("policy/given-activate-hittype");
		// 1.7.66 (P0-A.2): attack-type gates on TalentAction.m_activateCondition (e.g. 幻影都市カルコサ
		// IsMagicAttack=8 on 1006/-90%). Matches CompositionProbe.Abilities hitType convention:
		// 1=Physical, 2=Magic, 3=Ignore/True, 5=Hybrid(Physical+Magic). Negative hitType or non-attack
		// condition types are fail-open (true).
		r.True("phys-cond-matches-phys-hit", GivenConditionPolicy.MatchesHitType(7, 1));
		r.True("phys-cond-rejects-magic-hit", !GivenConditionPolicy.MatchesHitType(7, 2));
		r.True("phys-cond-rejects-ignore-hit", !GivenConditionPolicy.MatchesHitType(7, 3));
		r.True("phys-cond-matches-hybrid-hit", GivenConditionPolicy.MatchesHitType(7, 5));
		r.True("magic-cond-rejects-phys-hit", !GivenConditionPolicy.MatchesHitType(8, 1));
		r.True("magic-cond-matches-magic-hit", GivenConditionPolicy.MatchesHitType(8, 2));
		r.True("magic-cond-rejects-ignore-hit", !GivenConditionPolicy.MatchesHitType(8, 3));
		r.True("magic-cond-matches-hybrid-hit", GivenConditionPolicy.MatchesHitType(8, 5));
		r.True("ignore-cond-rejects-phys-hit", !GivenConditionPolicy.MatchesHitType(9, 1));
		r.True("ignore-cond-rejects-magic-hit", !GivenConditionPolicy.MatchesHitType(9, 2));
		r.True("ignore-cond-matches-ignore-hit", GivenConditionPolicy.MatchesHitType(9, 3));
		r.True("ignore-cond-rejects-hybrid-hit", !GivenConditionPolicy.MatchesHitType(9, 5));
		r.True("unreadable-hittype-is-fail-open", GivenConditionPolicy.MatchesHitType(8, -1));
		r.True("non-attack-cond-is-fail-open", GivenConditionPolicy.MatchesHitType(40002, 1));

		r.Group("policy/given-charge-limit");
		// 1.7.66 (P0-A.2): CheckLimit(TalentData) charge gate, fail-open on null.
		r.True("null-limit-is-fail-open", GivenConditionPolicy.WithinChargeLimit(null));
		r.True("within-limit-allows-fold", GivenConditionPolicy.WithinChargeLimit(true));
		r.True("exhausted-limit-skips-fold", !GivenConditionPolicy.WithinChargeLimit(false));

		r.Group("policy/given-dup-hittype");
		// 1.7.67: once GivenActivateAllows filters single-type hits (1=Phys, 2=Mag, 3=Ignore),
		// remaining diff-gi entries (e.g. ク＝ルヴィ 石化+凍結 1006/40 & 1006/-40) are distinct-trigger
		// grants that stack in-game. Hybrid (5) and unreadable (-1) still fall back to IsDuplicateCopy.
		r.True("phys-hit-allows-distinct-gi-stack", !GivenConditionPolicy.ShouldDedupeDiffGi(1, 2, 1));
		r.True("magic-hit-allows-distinct-gi-stack", !GivenConditionPolicy.ShouldDedupeDiffGi(1, 2, 2));
		r.True("ignore-hit-allows-distinct-gi-stack", !GivenConditionPolicy.ShouldDedupeDiffGi(1, 2, 3));
		r.True("hybrid-hit-dedupes-diff-gi", GivenConditionPolicy.ShouldDedupeDiffGi(1, 2, 5));
		r.True("unreadable-hittype-dedupes-diff-gi", GivenConditionPolicy.ShouldDedupeDiffGi(1, 2, -1));
		r.True("hybrid-hit-keeps-same-gi-stacking", !GivenConditionPolicy.ShouldDedupeDiffGi(1, 1, 5));
	}
}
