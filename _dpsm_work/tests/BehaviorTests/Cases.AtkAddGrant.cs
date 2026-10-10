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

		// ---- R92: ONE row per runtime key -------------------------------------------------------------
		// RC-1 measured on the live corpus: a granted addend and the holder's own addend -- which the same
		// hit also carries, and which the holder simply does not declare -- used to collapse into ONE fold
		// row whose DeclKeys held BOTH keys. A match on either key then rewrote the whole row, so the giver
		// was credited the holder's own addend too (up to 4.5% of that unit's fold mass). A row may now
		// answer for exactly one key; grouping stays the pre-R89 one for items the game labelled with a
		// TEAMMATE, because that label is the game telling us the true giver (no grant to split off).
		r.Group("atkadd/grant-split");
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem>
			{
				Item("Actual", 100, "CurrentDefense", 400, "自分", 1),
				Item("Rate", 10, null, -1, "自分", 1),
			}, null, new HashSet<string>());
			r.Eq("a-grant-and-the-holders-own-addend-become-two-rows", rows.Count, 2);
			r.Str("and-each-row-answers-for-exactly-one-runtime-key", KeysOf(rows),
				"Actual|100|0|CurrentDefense;Rate|10|0|");
			r.True("and-the-granted-row-is-marked-as-the-grant", rows.Count == 2 && rows[0].Granted);
			r.Str("and-it-still-names-the-holder-it-must-fall-back-to", rows.Count == 2 ? rows[0].ByUnit : "-", "自分");
			r.EqD("and-it-charges-only-its-own-magnitude", rows.Count == 2 ? rows[0].DeltaPower : -1, 400.0);
			r.True("and-the-second-granted-addend-gets-a-row-of-its-own-too", rows.Count == 2 && rows[1].Granted);
			// R92: two granted rows of one holder share the owner AND -- on equal item details -- the
			// label, so the origin must name the runtime key each row answers for. Without it a rule list
			// keyed by origin merges two attributions into one line, which is the defect one level up.
			r.Str("and-a-granted-row-names-its-key-in-the-origin",
				rows.Count == 2 ? rows[0].Origin : "-", "atkadd#自分|Actual|100|0|CurrentDefense");
			r.Str("and-so-does-the-other-granted-row-of-the-same-holder",
				rows.Count == 2 ? rows[1].Origin : "-", "atkadd#自分|Rate|10|0|");
		}
		// The good path must not regress: an addend the holder DOES declare stays in base credit, so the
		// grant is still the only row -- and that row carries the declared key, which resolves to nobody.
		{
			var decl = new HashSet<string> { "Rate|10|0|" };
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem>
			{
				Item("Actual", 100, "CurrentDefense", 400, "自分", 1),
				Item("Rate", 10, null, -1, "自分", 1),
			}, null, decl);
			r.Eq("a-declared-holder-addend-leaves-the-grant-as-the-only-row", rows.Count, 1);
			r.Str("and-that-row-still-carries-only-the-undeclared-key", KeysOf(rows), "Actual|100|0|CurrentDefense");
			r.Str("and-the-surviving-grant-still-carries-its-key-in-the-origin",
				rows.Count == 1 ? rows[0].Origin : "-", "atkadd#自分|Actual|100|0|CurrentDefense");
		}
		// Two addends the game labelled with a TEAMMATE keep merging: they are that owner's own pair, and
		// splitting them would invent givers the game already named.
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem>
			{
				Item("Rate", 10, null, -1, "仲間", 9),
				Item("Actual", 300, null, -1, "仲間", 9),
			}, null, new HashSet<string>());
			r.Eq("a-teammates-two-addends-still-form-one-row", rows.Count, 1);
			r.Str("and-they-still-share-their-owners-union-of-keys", KeysOf(rows), "Rate|10|0|,Actual|300|0|");
			r.True("and-that-row-is-not-a-grant", rows.Count == 1 && !rows[0].Granted);
			// The suffix is for granted rows only: a row the game labelled with the owner itself is the
			// pre-R92 shape and must keep the pre-R92 origin, so old rule lines stay byte-identical.
			r.Str("and-a-row-the-game-labelled-with-a-teammate-keeps-the-pre-r92-origin",
				rows.Count == 1 ? rows[0].Origin : "-", "atkadd#仲間");
		}
		// Two adds of the SAME key are one addend of twice the size, not two rows (the split is by key).
		{
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem>
			{
				Item("Actual", 100, "CurrentDefense", 400, "自分", 1),
				Item("Actual", 100, "CurrentDefense", 400, "自分", 1),
			}, null, new HashSet<string>());
			r.Eq("two-adds-of-one-key-stay-one-row", rows.Count, 1);
			r.EqD("and-they-sum-into-it", rows.Count == 1 ? rows[0].ActualSum : -1, 800.0);
		}
		// End to end with the matcher: after the split, only the key an actual declarer owns can carry the
		// row off the holder. Here the Rate key is declared by モネモネ and the defence key by nobody, so
		// exactly one of the two rows is handed over -- the defect credited both.
		{
			var teamOf = new Dictionary<int, int> { { 1, 1 }, { 2, 1 } };
			var declOf = new Dictionary<string, List<AtkAddDeclarer>>();
			declOf["Rate|10|0|"] = new List<AtkAddDeclarer> { new AtkAddDeclarer { Key = 2, Name = "モネモネ", Team = 1 } };
			var rows = AtkAddFold.Compute(2000, 1, "自分", new List<AtkAddItem>
			{
				Item("Actual", 100, "CurrentDefense", 400, "自分", 1),
				Item("Rate", 10, null, -1, "自分", 1),
			}, null, new HashSet<string>());
			r.Str("a-split-row-resolves-only-through-the-key-it-answers-for",
				rows.Count == 2 && rows[0].Granted
					? AtkAddGrantPolicy.Match(rows[0].DeclKeys, 1, teamOf, declOf) : "count", null);
			r.Str("and-the-row-whose-key-is-declared-is-the-one-handed-over",
				rows.Count == 2 && rows[1].Granted
					? AtkAddGrantPolicy.Match(rows[1].DeclKeys, 1, teamOf, declOf) : "count", "モネモネ");
		}

		// ---- R92: why an addend stayed in the HOLDER's credit without a declaration -------------------
		// RC-3: a reference whose type the declaration table cannot express can never match a declaration,
		// so such an addend is kept in the holder's own credit whatever owner the game wrote. That rule does
		// not move -- but until now nothing said how much of a holder's self credit came from it, which is
		// the difference between "the loadout says so" and "nothing could tell".
		r.Group("atkadd/ref-unmodelled");
		{
			int before = AtkAddFold.SelfBecauseRefUnmodelled;
			var rows = AtkAddFold.Compute(2000, 1, "自分",
				new List<AtkAddItem> { Item("Actual", 300, "ExistenceTime", -1, "自分", 1) }, null,
				new HashSet<string>());
			r.Eq("an-unmodelled-reference-keeps-the-addend-in-the-holders-credit", rows.Count, 0);
			r.Eq("and-that-is-counted-because-no-declaration-could-ever-match-it",
				AtkAddFold.SelfBecauseRefUnmodelled - before, 1);
		}
		{
			int before = AtkAddFold.SelfBecauseRefUnmodelled;
			var rows = AtkAddFold.Compute(2000, 1, "自分",
				new List<AtkAddItem> { Item("Actual", 100, "CurrentDefense", 400, "自分", 1) }, null,
				new HashSet<string>());
			r.Eq("a-modelled-reference-is-not-counted-as-unmodelled",
				AtkAddFold.SelfBecauseRefUnmodelled - before, 0);
			r.Eq("and-that-addend-leaves-the-holders-credit-on-its-own-key", rows.Count, 1);
		}

		// ---- R92: how many grants the matcher could not place ----------------------------------------
		// GrantFellBackToHolder counts the GRANTED rows whose declarer search came back empty. For a holder's
		// own addend that nobody declares, this IS the right verdict -- so it must be a number the export
		// carries, not a silent fallback. It must also not double when the same session is settled twice
		// (the live view and the export both call the resolver), and a session with no grant at all must
		// read 0 instead of repeating the previous session's count.
		r.Group("atkadd/grant-fallback");
		{
			BattleSession s = FallbackSession();
			ContributionSession.ResolveGrantedAtkAdd(s);
			r.Eq("a-grant-nobody-declares-is-counted-as-a-fallback", AtkAddFold.GrantFellBackToHolder, 1);
			r.Str("and-the-row-it-could-not-place-still-answers-for-the-holder",
				s.Events[0].Calc.AtkAdd[0].ByUnit, "自分");
			ContributionSession.ResolveGrantedAtkAdd(s);
			r.Eq("and-settling-the-same-session-twice-does-not-double-it", AtkAddFold.GrantFellBackToHolder, 1);
		}
		{
			BattleSession s = FallbackSession();
			s.Events[0].Calc.AtkAdd[0].Granted = false;
			ContributionSession.ResolveGrantedAtkAdd(s);
			r.Eq("a-session-with-no-grant-reads-zero-not-the-last-count",
				AtkAddFold.GrantFellBackToHolder, 0);
		}
	}

	/// <summary>R92: the smallest session that reaches ResolveGrantedAtkAdd -- one actor, one hit, one
	/// GRANTED fold row whose key nobody declares (the caller can flip `Granted` off to exercise the
	/// no-grant path).</summary>
	private static BattleSession FallbackSession()
	{
		var s = new BattleSession();
		s.OrderedActors.Add(new ActorStats { Key = 1, Name = "自分", Team = TeamType.Ally });
		var e = new BattleEvent { Type = "dmg", Amount = 1, AttackerKey = 1, AttackerTeam = 1 };
		e.Calc.AtkAdd = new List<AtkAddRow>
		{
			new AtkAddRow
			{
				Kind = "atkadd",
				Granted = true,
				DeclKeys = "Actual|100|0|CurrentDefense",
				HolderKey = 1,
				HolderName = "自分",
			},
		};
		s.Events.Add(e);
		return s;
	}

	private static string KeysOf(List<AtkAddRow> rows)
	{
		var sb = new System.Text.StringBuilder();
		for (int i = 0; i < rows.Count; i++)
		{
			if (i > 0) sb.Append(';');
			sb.Append(rows[i].DeclKeys);
		}
		return sb.ToString();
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
