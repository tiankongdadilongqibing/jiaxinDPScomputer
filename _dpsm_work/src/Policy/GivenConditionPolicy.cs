using System.Collections.Generic;

namespace DpsMeter;

/// <summary>R102 (步骤 C): the two halves of a victim's GRANTED 被伤害 chain, as PURE decisions so they can be
/// pinned by the behaviour suite (the caller, `CompositionProbe.GivenTalentDamage`, is not in the suite).
///
/// MEASURED 2026-10-13 (`battle_9999_20261013_221818` / `233230`): a 城塞 carries three granted `1006 被伤害-`
/// entries (30/60/90) whose conditions are NOT all satisfied at once, and the game folds only the satisfied
/// subset -- the tool multiplied all three (`0.028`) on every hit. The measured rule is
///
///     生效集 = {1006 条目 : Check(victim) == true} ∪ {同队 1060 伤害代偿的 active 档}
///
/// (1) `InvokingCondition.Check(victim, null)` is the GAME'S OWN verdict for a 1006 entry's condition; gating
/// on it reproduces the 90%/60% tiers to the hit (the `{90}->{60}` switch tracks the applied set
/// `{30,90}->{30,60}`). (2) The 30%/60% tiers are NOT 1006 at all -- they are a `1060 伤害代偿` substituted by
/// a same-team ally (`T.O.W.E.R.typeR`), selected by that ally's `IsOverSkillActivated`.
///
/// FAIL-OPEN, both halves: an UNREADABLE verdict (the call threw) must KEEP the entry / add NO tier. Dropping
/// damage the model cannot prove the game dropped is the same "never invent a skip" rule the granted-talent
/// path already follows for unusable values (`GivenUnusable`).</summary>
internal static class GivenConditionPolicy
{
	/// <summary>Whether a granted 1006 entry should fold, given the game's verdict for its condition.
	/// `holds` is null when the verdict could not be read -> keep the entry (fail-open).</summary>
	public static bool Applies(bool? holds)
	{
		return !holds.HasValue || holds.Value;
	}

	/// <summary>The active `1060 伤害代偿` tier among a same-team carrier's entries: the LARGEST `p` whose
	/// condition currently holds, or 0 when none does. Taking the largest (rather than a sum) matches the
	/// game's pick-one-tier shape; `ps` and `active` are parallel and must be the same length.</summary>
	public static int SubstitutionTier(IReadOnlyList<int> ps, IReadOnlyList<bool> active)
	{
		if (ps == null || active == null) return 0;
		int n = ps.Count < active.Count ? ps.Count : active.Count;
		int best = 0;
		for (int i = 0; i < n; i++)
			if (active[i] && ps[i] > best) best = ps[i];
		return best;
	}

	/// <summary>The damage multiplier of a substitution tier: `1 - tier/100`, and exactly 1.0 for tier 0
	/// (no substitution) so "no carrier" and "a 0% carrier" can never be confused. Tiers outside 1..100 are
	/// refused (a 0 or negative `p` is not a multiplier we can honour).</summary>
	public static double SubstitutionFactor(int tier)
	{
		if (tier <= 0 || tier >= 100) return 1.0;
		return 1.0 - tier / 100.0;
	}

	/// <summary>Whether the granted `1060 伤害代偿` applies to a victim of this KIND at all.
	///
	/// MEASURED 2026-10-14 over 6 quest-9999 battles (`battle_9999_20261014_224517`..`225341`): the tower
	/// `T.O.W.E.R.typeR` substitutes the damage of the CITADEL only. Splitting the hits by the victim's
	/// `CharacterInfo.KindLabel`: the citadel (`"C"`) fits WITH the fold **168/340** vs 33/340 without,
	/// while every player unit (`"P"`) fits **971/1803 WITHOUT** the fold vs 2/1803 with it -- i.e. applying
	/// the 1060 to a `"P"` unit is a systematic over-reduction (the bug the user caught on 2026-10-14).
	/// So the fold is confined to `"C"`; anything else (an unreadable kind included) gets NO substitution,
	/// which is the same fail-open direction as `SubstitutionFactor(0)`: never invent a reduction.</summary>
	public static bool SubstitutionAppliesTo(string kind)
	{
		return kind == "C";
	}

	/// <summary>R113 (1.7.63): whether a second granted entry with the SAME (type, value) in one hit
	/// is a non-stacking duplicate copy. MEASURED across 70 v1.7.62 exports (35,473 hits):
	///   * same give index (e.g. two allies granting 被伤害+10% with gi=1/1): 15,489 exact-fit when
	///     BOTH multiply vs 872 if deduped => real stacked buffs, MUST fold (false);
	///   * different give indices (e.g. weekly arena 被伤害-50% with gi=1/2): 33 exact-fit when both
	///     multiply vs 3,895 exact-fit when deduped => duplicate copy, skip (true);
	///   * unreadable give index (&lt; 0): fail-open => keep folding (false).</summary>
	public static bool IsDuplicateCopy(int firstGiveIndex, int currentGiveIndex)
	{
		return firstGiveIndex >= 0 && currentGiveIndex >= 0 && firstGiveIndex != currentGiveIndex;
	}

	/// <summary>1.7.66 (P0-A.2): whether a granted talent's activation-condition attack-type clause
	/// (<c>eTalentCondType</c> on <c>TalentAction.m_activateCondition</c> / <c>AbilityTalent.activeData</c>)
	/// matches the current hit's <c>m_hitType</c>.
	///
	/// MEASURED 2026-12-06 on `battle_9999_20261206_112540` (id 1000040 `幻影都市カルコサ`, "魔法被ダメージを
	/// 5回まで90%軽減"): `t.m_triggerCondition` holds only `GiveTalent(1)` (always true once granted), while
	/// the magic-only gate (`8 = IsMagicAttack`) and 5-hit charge cap (`40002 = Limit`) live on
	/// `td.m_talentAction.m_activateCondition`. Without checking them, Physical hits (`hitType=1`) and hits
	/// after the 5 charges expired were folded at ×0.10, dropping formula exact-fit to 6.4%.
	///
	/// Fail-open: negative `hitType` (unreadable or caller omitted) and non-attack-type clauses return true.
	/// Hybrid hits (`hitType=5`) satisfy both Physical (7) and Magic (8), matching `CompositionProbe.Abilities`.</summary>
	public static bool MatchesHitType(int condType, int hitType)
	{
		if (hitType < 0) return true;
		switch (condType)
		{
			case 7: return hitType == 1 || hitType == 5; // eTalentCondType.IsPhysicalAttack
			case 8: return hitType == 2 || hitType == 5; // eTalentCondType.IsMagicAttack
			case 9: return hitType == 3;                 // eTalentCondType.IsIgnoreAttack
			default: return true;
		}
	}

	/// <summary>1.7.66 (P0-A.2): whether a granted talent still has remaining activation charges according to
	/// `InvokingCondition.CheckLimit(TalentData)`. Fail-open: null (unreadable) keeps the entry.</summary>
	public static bool WithinChargeLimit(bool? limitOk)
	{
		return !limitOk.HasValue || limitOk.Value;
	}

	/// <summary>1.7.67: whether to apply R113 diff-gi deduplication after <c>GivenActivateAllows</c> has already
	/// gated per-hit attack-type clauses (<c>IsPhysicalAttack</c>/<c>IsMagicAttack</c>/<c>IsIgnoreAttack</c>).
	///
	/// MEASURED 2026-12-07 on v1.7.66 exports (`battle_9999_20261207_220932..221222`, 2,814 hits):
	///   * Weekly arena `1006/50` (`gi=1` Physical / `gi=2` Magic) was 100% separated by `MatchesHitType`
	///     on all single-type hits (`hitType` 1/2/3), producing 0 collisions;
	///   * Every remaining `diffGi` hit (58 / 21 / 5 hits) was `ク＝ルヴィ`'s distinct-trigger pair
	///     (`gi=1` 石化 vs `gi=2` 凍結 on `1006/40` passive &amp; `1006/-40` OS), which DO stack in-game
	///     (leaving `resid=0.60` / `0.84` / `1.68` when skipped).
	/// Therefore skip diff-gi only when `hitType &lt; 0` (unreadable) or `hitType == 5` (hybrid attack that
	/// matches both Physical and Magic arena copies).</summary>
	public static bool ShouldDedupeDiffGi(int firstGiveIndex, int currentGiveIndex, int hitType)
	{
		if (hitType >= 0 && hitType != 5) return false;
		return IsDuplicateCopy(firstGiveIndex, currentGiveIndex);
	}
}
