using System;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R107: the ledger's reconciliation gap.
	///
	/// `reconciliationGap` is a PUBLISHED field, so a wrong formula is not cosmetic: R61 subtracted the
	/// same-team bucket and thereby shipped a gap that was EXACTLY that bucket on every battle containing
	/// a 回復反転. The facts that matter:
	///   1. the gap is measured against the game's `totals.dealt`, which NEVER contains self-team damage --
	///      a 回復反転 hit has no attacker, so no actor DEALT it (the game books it in `totals.taken` only);
	///   2. therefore the same-team bucket must not be subtracted from the gap;
	///   3. an unknown total is NaN, not 0 -- "we do not know" and "nothing is missing" are different.
	///
	/// MEASURED 2026-10-18 (quest 9999, battle_9999_20261018_141957): analyzable 4,493,843 + outsideTeam
	/// 4,406,566 = 8,900,409 = totals.dealt EXACTLY; selfTeam 1,837,481 lifts the event sum to 10,737,890 =
	/// totals.taken EXACTLY. The R61 formula published -1,837,481 for that battle.
	/// </summary>
	public static void ContributionLedgerCases(Runner r)
	{
		r.Group("export/contribution-ledger");

		var closed = new ContributionStats
		{
			Analyzable = 4_493_843,
			OutsideTeamDamage = 4_406_566,
			SelfTeamDamage = 1_837_481,
			TotalsDealt = 8_900_409,
		};
		r.EqD("a-closing-ledger-has-no-gap", closed.ReconciliationGap, 0.0);

		// The sharpest form of the R61 regression: self-team damage ALONE. The old formula returned -500
		// here because it subtracted a bucket the game never counted in `dealt`.
		var selfOnly = new ContributionStats { SelfTeamDamage = 500.0, TotalsDealt = 0.0 };
		r.EqD("self-team-damage-alone-creates-no-gap", selfOnly.ReconciliationGap, 0.0);

		var dropped = new ContributionStats
		{
			Analyzable = 400.0, OutsideTeamDamage = 400.0, SelfTeamDamage = 200.0, TotalsDealt = 1000.0,
		};
		r.EqD("a-200-short-ledger-is-reported-as-the-gap", dropped.ReconciliationGap, 200.0);

		var unknown = new ContributionStats { Analyzable = 400.0, OutsideTeamDamage = 400.0 };
		r.True("an-unknown-total-is-NaN-not-zero", double.IsNaN(unknown.ReconciliationGap));

		// The P0-B acceptance sample the dictionary states: 190,889,625 + 94,717 == 190,984,342.
		var sample = new ContributionStats
		{
			Analyzable = 190_889_625.0, OutsideTeamDamage = 94_717.0, SelfTeamDamage = 12_345.0,
			TotalsDealt = 190_984_342.0,
		};
		r.EqD("the-dictionary-acceptance-sample-still-closes", sample.ReconciliationGap, 0.0);
	}
}
