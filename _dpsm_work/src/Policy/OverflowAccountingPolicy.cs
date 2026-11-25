namespace DpsMeter;

/// <summary>
/// R114 probe (2026-11-16): the three amounts one hit can carry, defined in exactly one place so the
/// export, the page and the behaviour suite cannot disagree about which one is "the damage".
///
/// THE PROBLEM. `BattleObject.Damage` takes the damage it ACCOUNTS FOR as an argument and RETURNS the
/// part that did NOT fit into the victim's remaining Life (R76, measured: `res == max(0, nominal -
/// lifeBefore)` on 798/798 readable readings). The hook publishes the RETURN value whenever it reports an
/// overflow, so on an oversized hit the number booked as this hit's damage is the OVERFLOW -- measured
/// 2026-11-15 on battle_411001_20261115_231400-003: ショゴス nominal 576,015, published 76,015, Life
/// before 500,000 (the 500,000 that entered 耐久 is `nominal - overflow`).
///
/// THE THREE DEFINITIONS
///   nominal   = the argument (`__0`); what the game's own battle report and CharacterStatistics use;
///   landed    = nominal - overflow; the part that actually entered 耐久 (0 when the victim was full);
///   published = what the meter books TODAY = overflow on an oversized call, nominal otherwise.
///
/// Which one the meter should publish is a decision R76/R78 deferred (R78 renamed the page labels only).
/// This type changes no number: it is the shared definition the census measures against and the fix will
/// switch to. Pure -- no IL2CPP, no Plugin -- so the behaviour suite can execute it and the offline core
/// can reuse it unchanged.
/// </summary>
public static class OverflowAccountingPolicy
{
	/// <summary>`result &gt; 0` -- the call's return value reports an overflow (R76). 0 means "the whole
	/// nominal fit", which is why the published amount equals the nominal in that case.</summary>
	public static bool IsOversized(int result) { return result > 0; }

	/// <summary>The part of the hit that entered 耐久: `nominal - overflow`, floored at 0. For a call whose
	/// return reports no overflow this is the nominal itself.</summary>
	public static long Landed(int nominal, int result)
	{
		long d = (long)nominal - result;
		return d > 0 ? d : 0;
	}

	/// <summary>The return claimed an overflow that is at least the whole nominal: nothing can have entered
	/// 耐久. This is the fixed-pool shape (`ショゴス`: Life pinned at 500,000, `lifeDrop` 0), and it is kept
	/// apart from "landed is small" so a pool object never reads as "the hit was absorbed".</summary>
	public static bool IsWithheld(int nominal, int result)
	{
		return nominal > 0 && result >= nominal;
	}

	/// <summary>R114 fix (1.7.63): what the meter books as a hit's settled damage.
	/// On an oversized call (`result &gt; 0`), the return value is the OVERFLOW beyond remaining Life
	/// (R76 law, corroborated across 70 v1.7.62 exports: every oversized hit satisfies
	/// `nominal - result == lifeBefore`), so the settled damage is `Landed(nominal, result)`
	/// (`nominal - overflow`, floored at 0); otherwise the whole nominal landed.</summary>
	public static long Published(int nominal, int result)
	{
		return result > 0 ? Landed(nominal, result) : nominal;
	}

	/// <summary>Pre-R114 counterfactual: what versions &lt;= 1.7.62 booked (overflow on an oversized call,
	/// nominal otherwise). Kept in <see cref="OverflowCensus"/> alongside <see cref="Published"/> so the
	/// three definitions (legacy / nominal / landed) remain distinguishable in exports.</summary>
	public static long LegacyPublished(int nominal, int result)
	{
		return result > 0 ? result : nominal;
	}

	/// <summary>Did the victim's Life end up strictly higher after the damage call than before it
	/// (instant post-hit heal or revive inside/immediately after Damage)?</summary>
	public static bool LifeHealedAfter(int lifeBefore, int lifeAfter)
	{
		return lifeAfter > lifeBefore;
	}

	/// <summary>Did the victim's own Life movement corroborate <see cref="Landed"/>? Exact integer compare:
	/// both sides are int reads around one call, so a tolerance would only hide a real mismatch.</summary>
	public static bool CorroboratesLanded(long lifeDrop, int nominal, int result)
	{
		return lifeDrop == Landed(nominal, result);
	}

	/// <summary>R116 (1.7.64): oversized-hit corroboration that separates instant post-hit heal/revive
	/// (`lifeAfter &gt; lifeBefore`) from a true R76 falsification. When the victim healed/revived before the
	/// postfix Life read, `lifeBefore - lifeAfter` is negative, so `Landed == lifeBefore` is the exact
	/// R76 law; when Life did not rise (including fixed-pool objects like ショゴス where `lifeAfter == lifeBefore`
	/// and `drop == 0`), the exact drop check <see cref="CorroboratesLanded"/> governs.</summary>
	public static bool CorroboratesOversized(int lifeBefore, int lifeAfter, int nominal, int result)
	{
		if (LifeHealedAfter(lifeBefore, lifeAfter))
			return lifeBefore >= 0 && Landed(nominal, result) == lifeBefore;
		return CorroboratesLanded((long)lifeBefore - lifeAfter, nominal, result);
	}

	/// <summary>Did Life move by the whole nominal (the game's own notion of "this hit landed")?</summary>
	public static bool CorroboratesNominal(long lifeDrop, int nominal)
	{
		return lifeDrop == nominal;
	}
}
