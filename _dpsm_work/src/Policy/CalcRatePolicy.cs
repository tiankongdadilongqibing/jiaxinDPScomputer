namespace DpsMeter;

/// <summary>
/// R108: the two decisions behind a hit's displayed/exported damage coefficient.
///
/// WHY THIS EXISTS. `计算威力` (the game's own `DamageCalculater` power) is fixed when the calc is built,
/// but the attack value the plugin can READ is the attacker's CURRENT attack. For a detached (脱手)
/// damage-over-time skill the game builds the power once, at CAST time, and every later tick reuses it --
/// so the live read drifts while the power stands still, and `power / liveAttack` drifts with it.
/// MEASURED 2026-10-18 (quest 411001): power 18,960 was read with attack 9,480 / 4,740 / 3,160 on
/// consecutive one-second ticks, i.e. ONE skill printed 系数 2.00 / 4.00 / 6.00.
///
/// The renderer (`Composition/CompositionProbe.Chain.cs`) is not compiled into the behaviour suite, so the
/// two rules that have a right answer live here:
///   1. the coefficient must be the one that PAIRS with the attack the chain prints -- otherwise the
///      exported triple (attackPower, ratio, power) contradicts itself (measured: 18,214 of 47,149 hits,
///      38.6% of the corpus, before this rule);
///   2. a power read with more than one attack value is LOCKED (that is what 脱手 looks like), which is a
///      statement about the reading, not a guess about the skill.
/// </summary>
public static class CalcRatePolicy
{
	/// <summary>
	/// The coefficient to publish: `power / shownAttack`, so `attackPower × ratio == power` always holds
	/// for the numbers this hit exports. `fallback` (the raw `power / liveAttack`) is returned only when
	/// either operand is unknown -- inventing a ratio from a zero would be worse than saying nothing.
	/// </summary>
	public static double RatioFor(int power, int shownAttack, double fallback)
	{
		if (power <= 0 || shownAttack <= 0) return fallback;
		return (double)power / shownAttack;
	}

	/// <summary>
	/// Is this hit's 计算威力 locked? Two or more DISTINCT attack values for the SAME power means the
	/// power cannot have been built from the attack being read now -- it was built earlier and reused.
	/// One distinct value is the ordinary, self-consistent case (including "only one tick so far").
	/// </summary>
	public static bool PowLocked(int distinctAttackReads)
	{
		return distinctAttackReads >= 2;
	}
}
