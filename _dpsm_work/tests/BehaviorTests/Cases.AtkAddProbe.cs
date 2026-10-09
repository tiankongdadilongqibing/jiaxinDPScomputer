using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R88: the attack-power probe's store. It is the piece of the probe that can be wrong WITHOUT
	/// crashing and without moving any published number, which is exactly the kind of thing a comment
	/// cannot hold:
	///   * the SAMPLING rule -- a row budget plus a per-signature budget. A sample that silently became all
	///     one unit would look like "the battle only had one kind of hit", i.e. it would answer the wrong
	///     question convincingly;
	///   * -1 vs 0 -- 防御 is legitimately 0, so a failed read must stay distinguishable from a measured
	///     zero or the offline analysis will divide by a fiction;
	///   * the bytes -- R80 shipped a section whose writer produced unquoted strings and no compiled test
	///     could see it, because the writer sat in a file the suite cannot compile. This one is pure.
	/// </summary>
	internal static void AtkAddProbeCases(Runner r)
	{
		r.Group("atkadd/probe");

		// ---- the two budgets -------------------------------------------------------------------------
		AtkAddProbe.Reset();
		// 40 hits that all carry the SAME signature: the per-signature budget (16) must stop the sample
		// long before the row budget (256) does.
		for (int i = 0; i < 40; i++) Note(i, 1, "甲", 1000, 100, 10, 10, 100, 10, 10, 100);
		r.Eq("every-hit-with-an-addend-is-counted", AtkAddProbe.Hits, 40);
		r.Eq("one-signature-cannot-fill-the-sample", AtkAddProbe.Kept, AtkAddProbe.MaxPerSig);
		r.Eq("and-the-rest-is-counted-as-dropped", AtkAddProbe.Dropped, 40 - AtkAddProbe.MaxPerSig);

		// A SECOND signature still gets its own budget, which is the whole point of the per-signature rule:
		// the sample must span the (giver, addend) combinations that occurred, not the first one seen.
		Note(99, 2, "乙", 2000, 200, 20, 20, 200, 20, 20, 7);
		r.Eq("a-second-signature-still-gets-its-own-budget", AtkAddProbe.Kept, AtkAddProbe.MaxPerSig + 1);
		r.Eq("and-it-is-not-counted-as-dropped", AtkAddProbe.Dropped, 40 - AtkAddProbe.MaxPerSig);

		// A hit with no addend is not part of the probe's population and must not even be counted.
		AtkAddProbe.Note(100, 3, "丙", 3000, 1, 1, 1, 1, 1, 1, null);
		AtkAddProbe.Note(101, 3, "丙", 3000, 1, 1, 1, 1, 1, 1, new List<AtkAddItem>());
		r.Eq("a-hit-without-an-addend-is-not-the-probes-population", AtkAddProbe.Hits, AtkAddProbe.Kept + AtkAddProbe.Dropped);

		// ---- the row budget --------------------------------------------------------------------------
		AtkAddProbe.Reset();
		// One hit per distinct signature: the per-signature budget can never bind, so the row budget must.
		for (int i = 0; i < AtkAddProbe.MaxRows + 25; i++) Note(i, 1, "甲", 1000 + i, 100, 10, 10, 100, 10, 10, 100 + i);
		r.Eq("the-row-budget-caps-the-sample", AtkAddProbe.Kept, AtkAddProbe.MaxRows);
		r.Eq("and-the-overflow-is-counted", AtkAddProbe.Dropped, 25);
		r.Eq("and-every-hit-is-still-counted", AtkAddProbe.Hits, AtkAddProbe.MaxRows + 25);

		// ---- unreadable is -1, and 0 is a real value -------------------------------------------------
		AtkAddProbe.Reset();
		Note(1, 1, "甲", 500, -1, -1, -1, 0, 0, 0, 1);
		r.Eq("a-failed-attack-start-read-is-counted", AtkAddProbe.SnapMiss, 1);
		r.Eq("a-readable-hit-time-read-is-not", AtkAddProbe.LiveMiss, 0);
		r.Eq("and-a-measured-zero-is-not-a-failure", AtkAddProbe.Rows[0].LiveDef, 0);
		r.Eq("and-an-unreadable-value-stays-minus-one", AtkAddProbe.Rows[0].SnapDef, -1);

		// ---- the JSON --------------------------------------------------------------------------------
		AtkAddProbe.Reset();
		Note(12.5, 4, "[闇惑]モネモネ", 5027, 12345, 500, 480, 12300, 500, 480, 100);
		Note(13, 4, "[闇惑]モネモネ", 5027, -1, -1, -1, 12300, 500, 480, 100);
		var sb = new StringBuilder();
		AtkAddProbe.AppendJson(sb);
		bool parsed = true;
		string name = "";
		int snapLife = 0, snapDef = 0;
		try
		{
			using (JsonDocument doc = JsonDocument.Parse(sb.ToString()))
			{
				JsonElement root = doc.RootElement;
				JsonElement row0 = root.GetProperty("rows")[0];
				name = row0.GetProperty("atk").GetString();
				snapLife = row0.GetProperty("snapLife").GetInt32();
				snapDef = row0.GetProperty("snapDef").GetInt32();
				r.Eq("the-json-reports-the-row-count", root.GetProperty("kept").GetInt32(), 2);
				r.Eq("and-the-per-signature-budget-it-used", root.GetProperty("maxPerSig").GetInt32(), AtkAddProbe.MaxPerSig);
				r.Eq("and-the-addend-value", row0.GetProperty("items")[0].GetProperty("value").GetInt32(), 100);
			}
		}
		catch { parsed = false; }
		r.True("the-probe-json-is-parseable", parsed);
		r.Str("and-a-cjk-name-reads-back-verbatim", name, "[闇惑]モネモネ");
		r.Eq("and-the-attack-start-stats-are-exported", snapLife, 12345);
		r.Eq("and-an-unreadable-one-is-not-exported-as-zero", snapDef, 500);

		// ---- reset -----------------------------------------------------------------------------------
		AtkAddProbe.Reset();
		r.Eq("reset-clears-every-counter", AtkAddProbe.Hits + AtkAddProbe.Kept + AtkAddProbe.Dropped
			+ AtkAddProbe.SnapMiss + AtkAddProbe.LiveMiss, 0);
		r.Eq("reset-clears-the-rows", AtkAddProbe.Rows.Count, 0);

		var sb2 = new StringBuilder();
		AtkAddProbe.AppendJson(sb2);
		bool emptyParsed = true;
		int emptyRows = -1;
		try
		{
			using (JsonDocument doc = JsonDocument.Parse(sb2.ToString()))
				emptyRows = doc.RootElement.GetProperty("rows").GetArrayLength();
		}
		catch { emptyParsed = false; }
		r.True("an-empty-probe-still-writes-valid-json", emptyParsed);
		r.Eq("with-an-empty-row-list", emptyRows, 0);
	}

	private static void Note(double t, int key, string name, int power,
	                         int sl, int sd, int sm, int ll, int ld, int lm, int value)
	{
		var items = new List<AtkAddItem>
		{
			new AtkAddItem { Type = "Actual", Value = value, RefType = "CurrentLife", RefParam = 0, Owner = "甲", OwnerKey = 9 },
		};
		AtkAddProbe.Note(t, key, name, power, sl, sd, sm, ll, ld, lm, items);
	}
}
