using System;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R108: the coefficient a hit publishes, and the detached (脱手) signature behind the drift the user
	/// reported. The renderer is not in this suite, so the two rules live in `Policy/CalcRatePolicy` and are
	/// executed here.
	///
	/// MEASURED 2026-10-18 (quest 411001): one skill's damage-over-time printed 系数 2.00 / 4.00 / 6.00 on
	/// consecutive one-second ticks for the SAME 计算威力 18,960, because the attack read is the attacker's
	/// CURRENT attack while the power was built once, at cast time (9,480 / 4,740 / 3,160 were the reads).
	/// </summary>
	public static void CalcRateCases(Runner r)
	{
		r.Group("export/calc-rate");

		// 1) the exported triple must close: attackPower * ratio == power, for the attack we PRINT.
		r.EqD("the-ratio-pairs-with-the-attack-we-print",
			CalcRatePolicy.RatioFor(18960, 9480, 6.0), 2.0);
		r.True("the-exported-triple-closes",
			Math.Abs(CalcRatePolicy.RatioFor(18960, 4740, 4.0) * 4740 - 18960) < 1e-6);
		// 2) an unknown operand falls back to the raw reading rather than inventing a ratio from a zero.
		r.EqD("an-unreadable-attack-falls-back", CalcRatePolicy.RatioFor(18960, 0, 6.0), 6.0);
		r.EqD("an-unreadable-power-falls-back", CalcRatePolicy.RatioFor(0, 9480, 6.0), 6.0);
		// 3) the detached signature: two or more DISTINCT reads for one power.
		r.True("one-read-is-not-locked",
			!CalcRatePolicy.PowLocked(0) && !CalcRatePolicy.PowLocked(1));
		r.True("two-distinct-reads-is-locked", CalcRatePolicy.PowLocked(2));
		r.True("three-distinct-reads-is-locked", CalcRatePolicy.PowLocked(3));
	}
}
