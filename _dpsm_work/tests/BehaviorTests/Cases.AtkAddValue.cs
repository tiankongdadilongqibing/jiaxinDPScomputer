using System;
using System.Collections.Generic;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R98: the VALUE printed after each 攻击力 entry of the 增益 text.
	///
	/// What this pins that nothing else can:
	///   * the INDEX LOCKSTEP. The fold groups entries by the (type,value) pair alone -- it drops the
	///     reference on purpose -- so one fold row can stand for two entries (物防100% + 魔防100% share
	///     one "Actual|100"). The value therefore has to come from the ITEM list, and the piece that gets
	///     it has to be identified by its OWN index. Attaching values by position instead is the bug this
	///     group exists to catch: it silently puts a 攻击力 number on 贯通率.
	///   * the two REFUSALS. A number is printed only when the model actually charged the entry; otherwise
	///     the text says 未计入, and an entry whose reference was not resolved is printed with the marker
	///     that says the value is the DECLARED one. A plausible-looking figure in either case is exactly
	///     what this repository refuses to print.
	/// </summary>
	internal static void AtkAddValueCases(Runner r)
	{
		r.Group("atkadd/value");

		// ---- the arithmetic --------------------------------------------------------------------------
		// The measured テトラ hit (1.7.48, quest 411001 t=1.57): attack power 4117, live 物防 162 /
		// 魔防 210 / 耐久 2225. Every number below is the live reading, not a construction.
		{
			var items = new List<AtkAddItem>
			{
				Item("Rate", 9, null, -1, "テトラ", 2),
				Item("Actual", 100, "CurrentDefense", 162, "モネモネ", 6),
				Item("Actual", 100, "CurrentMagicDefense", 210, "モネモネ", 6),
				Item("Actual", 4, "CurrentLife", 2225, "モネモネ", 6),
				Item("Actual", 300, "ExistenceTime", -1, "ルナリス", 9),
				Item("Rate", 10, null, -1, "ルナリス", 9),
				Item("Rate", 7, null, -1, "ルナリス", 9),
			};
			var values = new List<int>(items.Count);
			var rows = AtkAddFold.Compute(4117, 2, "テトラ", items, null, null, values);

			r.Eq("one-value-per-item-in-lockstep", values.Count, items.Count);
			r.Eq("a-rate-entry-is-its-share-of-the-derived-base",
				values.Count == 7 ? values[0] : -1, 240);          // round(2663.4921 * 9 / 100)
			r.Eq("a-referenced-actual-entry-is-the-resolved-stat",
				values.Count == 7 ? values[1] : -1, 162);
			r.Eq("and-the-second-reference-resolves-to-its-own-stat",
				values.Count == 7 ? values[2] : -1, 210);
			r.Eq("a-percent-of-life-entry-is-charged-at-its-resolved-value",
				values.Count == 7 ? values[3] : -1, 89);
			r.Eq("an-unresolved-reference-still-gets-the-declared-value",
				values.Count == 7 ? values[4] : -1, 300);

			// The identity the whole annotation rests on: the entries' values add up to P - B. Each Rate
			// entry is rounded on its own, so the sum can miss by half a unit per Rate entry and no more.
			double b = rows.Count > 0 ? rows[0].Base : 0.0;
			double sum = 0; int rateCount = 0;
			for (int i = 0; i < values.Count; i++)
			{
				sum += values[i];
				if (items[i].Type == "Rate") rateCount++;
			}
			r.True("the-entry-values-add-up-to-the-base-the-fold-derived",
				b > 0 && Math.Abs(sum - (4117.0 - b)) <= rateCount * 0.5 + 1e-6);
			// A fold row and the entries behind it must agree. With no declaration evidence the two
			// モネモネ entries and the 耐久 entry share one row (the fold groups by owner when nothing says
			// "granted"), so that row's charge is exactly their three values -- all Actual, hence exact.
			r.EqD("a-row-with-several-entries-carries-exactly-their-sum",
				rows.Count > 0 ? rows[0].DeltaPower : -1.0,
				values.Count > 3 ? (double)values[1] + values[2] + values[3] : -1.0);
		}

		// A negative entry is annotated with a negative value, not as "plus a negative".
		{
			var neg = Item("Actual", 50, null, -1, "仲間", 9);
			neg.Plus = false;
			var items = new List<AtkAddItem> { Item("Actual", 200, null, -1, "仲間", 9), neg };
			var values = new List<int>(2);
			AtkAddFold.Compute(2000, 1, "自分", items, null, null, values);
			r.Eq("a-debuff-entry-gets-a-negative-value", values.Count == 2 ? values[1] : 0, -50);
			r.Str("and-it-is-printed-signed", AtkAddValuePolicy.Suffix(values[1] != AtkAddValuePolicy.NoValue, values[1], false), "≈-50");
		}

		// ---- the two refusals ------------------------------------------------------------------------
		// A hit the model refuses (P <= a here) charges NOTHING, so every entry says so. This is the case
		// that must never print a number: 6.8% of the measured hits land here.
		{
			var items = new List<AtkAddItem> { Item("Actual", 100, null, -1, "仲間", 9) };
			var values = new List<int>(1);
			var rows = AtkAddFold.Compute(50, 1, "自分", items, null, null, values);
			r.Eq("a-refused-hit-emits-no-row", rows.Count, 0);
			r.Eq("and-every-entry-is-marked-unvalued-not-zero",
				values.Count == 1 ? values[0] : 0, AtkAddValuePolicy.NoValue);
			r.Str("which-reads-as-uncounted", AtkAddValuePolicy.Suffix(false, 0, false), "(未计入)");
		}
		// The value list is complete even on the early return, so a reader can never see a SHORT list and
		// mistake its end for "nothing more to value".
		{
			var items = new List<AtkAddItem> { Item("Actual", 100, null, -1, "仲間", 9), Item("Rate", 10, null, -1, "仲間", 9) };
			var values = new List<int>(2);
			AtkAddFold.Compute(0, 1, "自分", items, null, null, values);
			r.Eq("a-zero-attack-power-still-yields-one-entry-per-item", values.Count, 2);
			r.True("all-of-them-unvalued",
				values.Count == 2 && values[0] == AtkAddValuePolicy.NoValue && values[1] == AtkAddValuePolicy.NoValue);
		}
		// A type the model does not carry (Fixed) and a zero value are refusals too -- they are skipped
		// before the sums, so nothing was charged and nothing may be printed.
		{
			var items = new List<AtkAddItem>
			{
				Item("Fixed", 100, null, -1, "仲間", 9),
				Item("Actual", 0, null, -1, "仲間", 9),
				Item("Actual", 200, null, -1, "仲間", 9),
			};
			var values = new List<int>(3);
			AtkAddFold.Compute(2000, 1, "自分", items, null, null, values);
			r.True("an-unmodelled-type-and-a-zero-value-are-both-unvalued",
				values.Count == 3 && values[0] == AtkAddValuePolicy.NoValue
				&& values[1] == AtkAddValuePolicy.NoValue);
			r.Eq("while-the-entry-beside-them-is-still-valued",
				values.Count == 3 ? values[2] : -1, 200);
		}
		// The declared-value fallback is a NUMBER, but it is a flat reading of a reference -- it must say so.
		{
			var items = new List<AtkAddItem> { Item("Actual", 300, "ExistenceTime", -1, "仲間", 9) };
			var values = new List<int>(1);
			AtkAddFold.Compute(2000, 1, "自分", items, null, null, values);
			r.Str("an-unresolved-reference-prints-its-value-with-the-marker",
				AtkAddValuePolicy.Suffix(true, values[0], true), "≈+300(参照未解析)");
			r.Str("and-a-resolved-one-prints-plainly",
				AtkAddValuePolicy.Suffix(true, 300, false), "≈+300");
		}

		// ---- the text ---------------------------------------------------------------------------------
		// The lockstep: the 贯通率 piece has no addend of its own (pieceItem -1) and must stay untouched,
		// while each 攻击力 piece takes ITS OWN value. Attaching by position would give 贯通率 the 89.
		{
			var items = new List<AtkAddItem>
			{
				Item("Actual", 100, "CurrentDefense", 162, "モネモネ", 6),
				Item("Actual", 4, "CurrentLife", 89, "モネモネ", 6),
			};
			var values = new List<int> { 162, 89 };
			var pieces = new List<string> { "攻击力+100(参照当前物防0%)", "贯通率+5", "攻击力+4(参照当前耐久0%)" };
			var pieceItem = new List<int> { 0, -1, 1 };
			r.Str("each-piece-takes-its-own-entries-value",
				AtkAddValuePolicy.Join(pieces, pieceItem, items, values),
				"攻击力+100(参照当前物防0%)≈+162、贯通率+5、攻击力+4(参照当前耐久0%)≈+89");
		}
		// The truncation marker is a MARKER: it never takes a separator and never a value.
		{
			var pieces = new List<string> { "攻击力+9%", AtkAddValuePolicy.Ellipsis };
			var pieceItem = new List<int> { 0, -1 };
			var values = new List<int> { 240 };
			r.Str("a-truncated-list-keeps-its-ellipsis-tight-and-unannotated",
				AtkAddValuePolicy.Join(pieces, pieceItem, new List<AtkAddItem> { Item("Rate", 9, null, -1, "自分", 1) }, values),
				"攻击力+9%≈+240…");
		}
		// Nothing to say stays nothing: no pieces, and a piece whose item index is out of range.
		{
			r.Str("an-empty-list-is-an-empty-string",
				AtkAddValuePolicy.Join(new List<string>(), new List<int>(), new List<AtkAddItem>(), new List<int>()), "");
			r.Str("a-piece-with-no-item-is-returned-verbatim",
				AtkAddValuePolicy.Annotate("攻击力+9%", -1, new List<AtkAddItem>(), new List<int>()), "攻击力+9%");
			r.Str("a-piece-past-the-end-of-the-value-list-is-uncounted-not-zero",
				AtkAddValuePolicy.Annotate("攻击力+9%", 0, new List<AtkAddItem> { Item("Rate", 9, null, -1, "自分", 1) }, new List<int>()),
				"攻击力+9%(未计入)");
		}
	}
}
