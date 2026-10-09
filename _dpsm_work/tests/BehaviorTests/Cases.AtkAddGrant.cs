using System;
using System.Collections.Generic;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R89 (方案B): the attack-power addends a TEAM-WIDE grant produces, and who actually granted them.
	///
	/// Two things this pins that nothing else can:
	///   * the CHARGE. A referenced addend is a COEFFICIENT times a live stat, not a flat number -- measured
	///     on the 1.7.38 probe, where within one signature attack power moved 1.00..1.02 per unit of
	///     (def + mdef + 0.04*life) across four independent units while a flat reading would have moved it 0.
	///     Reading `Actual+100(/refCurrentDefense0)` as "+100" understates a several-thousand-point addend by
	///     a factor of ten or more, and it is the addend the whole feature exists for.
	///   * the GIVER. For such a grant the game writes Owner = the HOLDER on BOTH owner channels, so
	///     `giverKey == attackerKey` proves nothing; the loadout does. The team scope is what makes the
	///     verdict decidable at all (this content fields the same unit on both sides), and "no unique
	///     declarer" must fall back to the holder rather than pick one.
	/// </summary>
	internal static void AtkAddGrantCases(Runner r)
	{
		r.Group("atkadd/grant");

		// ---- the charge ------------------------------------------------------------------------------
		// 現在物理防御100% against a 400 defence: the entry says "100", the addend is 400.
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Actual", 100, "CurrentDefense", 400, "仲間", 9) }, null, null);
			r.Eq("a-referenced-addend-is-charged-at-coefficient-times-the-live-stat", rows.Count, 1);
			r.Eq("and-the-charge-is-the-resolved-value-not-the-declared-one", rows.Count == 1 ? rows[0].ActualSum : -1, 400);
			r.EqD("and-the-power-it-removed-is-the-same-400", rows.Count == 1 ? rows[0].DeltaPower : -1, 400.0);
		}
		// 現在耐久4% against 52693 life: 4/100 * 52693 = 2107.72, rounded to 2108.
		{
			var rows = AtkAddFold.Compute(9000, 1, "自分", new List<AtkAddItem> { Item("Actual", 4, "CurrentLife", 52693, "仲間", 9) }, null, null);
			r.Eq("a-percent-of-life-addend-rounds-the-same-way-the-fold-charges-it",
				rows.Count == 1 ? rows[0].ActualSum : -1, 2108);
		}
		// An addend that references nothing keeps its declared magnitude -- 攻击力+300 is +300.
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Actual", 300, null, -1, "仲間", 9) }, null, null);
			r.Eq("a-flat-addend-is-charged-at-its-declared-value", rows.Count == 1 ? rows[0].ActualSum : -1, 300);
		}
		// A reference we could NOT resolve keeps the flat reading AND says so.
		{
			int before = AtkAddFold.RefValueUnread;
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Actual", 100, "CurrentDefense", -1, "仲間", 9) }, null, null);
			r.Eq("an-unresolved-reference-keeps-the-flat-reading", rows.Count == 1 ? rows[0].ActualSum : -1, 100);
			r.Eq("and-the-fallback-is-counted-not-silent", AtkAddFold.RefValueUnread - before, 1);
		}
		// Rate keeps being a percentage of the base the fold itself derives.
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Rate", 10, null, -1, "仲間", 9) }, null, null);
			r.EqD("a-rate-addend-is-still-a-share-of-the-base", rows.Count == 1 ? rows[0].RateSum : -1.0, 10.0);
			r.True("and-its-charge-is-a-tenth-of-the-derived-base",
				rows.Count == 1 && Math.Abs(rows[0].DeltaPower - (2000.0 / 1.1) * 10.0 / 100.0) < 1e-6);
		}

		// ---- the giver -------------------------------------------------------------------------------
		// Owner says the HOLDER, but the holder's loadout does not declare it: that is a grant.
		{
			int before = AtkAddFold.SelfNotDeclared;
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Actual", 100, "CurrentDefense", 400, "自分", 1) },
				null, new HashSet<string>());
			r.Eq("an-addend-the-holder-does-not-declare-is-emitted", rows.Count, 1);
			r.True("and-it-is-marked-as-a-grant", rows.Count == 1 && rows[0].Granted);
			r.Eq("and-it-carries-the-holder-key-the-matcher-scopes-by", rows.Count == 1 ? rows[0].HolderKey : -1, 1);
			r.Str("and-the-holder-name-it-must-be-able-to-fall-back-to", rows.Count == 1 ? rows[0].HolderName : "-", "自分");
			r.Str("and-the-runtime-key-the-loadout-can-be-matched-against",
				rows.Count == 1 ? rows[0].DeclKeys : "-", "Actual|100|0|CurrentDefense");
			r.Eq("and-the-reclassification-is-counted", AtkAddFold.SelfNotDeclared - before, 1);
		}
		// Same addend, but the holder DOES declare it: it stays the holder's own, exactly as before.
		{
			int before = AtkAddFold.SelfNotDeclared;
			var decl = new HashSet<string> { "Actual|100|0|CurrentDefense" };
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Actual", 100, "CurrentDefense", 400, "自分", 1) }, null, decl);
			r.Eq("an-addend-the-holder-declares-stays-in-base-credit", rows.Count, 0);
			r.Eq("and-nothing-is-counted-as-reclassified", AtkAddFold.SelfNotDeclared - before, 0);
		}
		// No declaration evidence at all: the pre-R89 reading, untouched.
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Actual", 100, "CurrentDefense", 400, "自分", 1) }, null, null);
			r.Eq("with-no-declaration-evidence-the-owner-verdict-stands", rows.Count, 0);
		}
		// A reference the table cannot express can never match a declaration, so "not declared" carries no
		// information -- measured live: ExistenceTime appears on real entries.
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Actual", 300, "ExistenceTime", -1, "自分", 1) },
				null, new HashSet<string>());
			r.Eq("an-unmodellable-reference-is-never-read-as-a-grant", rows.Count, 0);
		}
		// A teammate's addend that the game labelled correctly is unaffected by any of this.
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem> { Item("Rate", 10, null, -1, "仲間", 9) }, null, new HashSet<string>());
			r.Eq("a-teammates-addend-is-still-emitted-the-old-way", rows.Count, 1);
			r.True("and-it-is-not-marked-as-a-grant", rows.Count == 1 && !rows[0].Granted);
		}

		// ---- the matcher -----------------------------------------------------------------------------
		r.Group("atkadd/grant-match");
		{
			var teamOf = new Dictionary<int, int> { { 1, 1 }, { 2, 1 }, { 9, 2 } };
			var declOf = new Dictionary<string, List<AtkAddDeclarer>>();
			declOf["Actual|100|0|CurrentDefense"] = new List<AtkAddDeclarer>
			{
				new AtkAddDeclarer { Key = 2, Name = "モネモネ", Team = 1 },
				new AtkAddDeclarer { Key = 9, Name = "リヴァシー", Team = 2 },
			};
			// The mirror battle is the whole reason the scope exists: the same triple has a declarer on
			// each side, and only the holder's own team may answer.
			r.Str("a-mirrored-declaration-resolves-to-the-holders-own-team",
				AtkAddGrantPolicy.Match("Actual|100|0|CurrentDefense", 1, teamOf, declOf), "モネモネ");
			r.Str("and-the-other-side-resolves-to-its-own-declarer",
				AtkAddGrantPolicy.Match("Actual|100|0|CurrentDefense", 9, teamOf, declOf), "リヴァシー");
			r.Str("an-undeclared-key-resolves-to-nobody",
				AtkAddGrantPolicy.Match("Actual|4|0|CurrentLife", 1, teamOf, declOf), null);
			r.Str("an-unknown-holder-resolves-to-nobody",
				AtkAddGrantPolicy.Match("Actual|100|0|CurrentDefense", 99, teamOf, declOf), null);
			r.Str("no-keys-resolve-to-nobody",
				AtkAddGrantPolicy.Match("", 1, teamOf, declOf), null);

			// One fold key can stand for several addends (a hit carrying both 物防100% and 魔防100% bumps
			// ONE key). The fold takes the single key that resolves -- unless two keys name two DIFFERENT
			// units, which is a genuine two-giver fold and must not be picked apart.
			declOf["Actual|100|0|CurrentMagicDefense"] = new List<AtkAddDeclarer>
			{
				new AtkAddDeclarer { Key = 2, Name = "モネモネ", Team = 1 },
			};
			r.Str("a-fold-takes-the-one-key-that-resolves",
				AtkAddGrantPolicy.Match("Actual|100|0|CurrentDefense,Actual|100|0|CurrentMagicDefense", 1, teamOf, declOf), "モネモネ");

			declOf["Actual|100|0|CurrentMagicDefense"] = new List<AtkAddDeclarer>
			{
				new AtkAddDeclarer { Key = 3, Name = "ポポロット", Team = 1 },
			};
			r.Str("a-fold-two-units-declare-resolves-to-nobody",
				AtkAddGrantPolicy.Match("Actual|100|0|CurrentDefense,Actual|100|0|CurrentMagicDefense", 1, teamOf, declOf), null);

			// Two units of the SAME team declaring one key is ambiguous -- never a pick.
			declOf["Rate|9|0|"] = new List<AtkAddDeclarer>
			{
				new AtkAddDeclarer { Key = 3, Name = "ポポロット", Team = 1 },
				new AtkAddDeclarer { Key = 4, Name = "トレイラ", Team = 1 },
			};
			r.Str("two-declarers-on-one-team-resolve-to-nobody",
				AtkAddGrantPolicy.Match("Rate|9|0|", 1, teamOf, declOf), null);
		}
	}

	private static AtkAddItem Item(string type, int value, string refType, int refValue, string owner, int ownerKey)
	{
		return new AtkAddItem
		{
			Type = type,
			Value = value,
			Plus = true,
			RefType = refType,
			RefParam = 0,
			RefValue = refValue,
			Ref = string.IsNullOrEmpty(refType) ? "" : "/ref" + refType + "0",
			Owner = owner,
			OwnerKey = ownerKey,
			KeyOwner = owner,
			KeyOwnerKey = ownerKey,
		};
	}
}
