using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>
/// R114 probe (2026-11-16): what ONE hit's number would be under each of the three candidate
/// definitions, measured on every damage call of a battle.
///
/// WHY IT EXISTS. The meter books `(res &gt; 0) ? res : nominal` (Hooks/BattleObjectHooks.cs), and R76
/// measured that `res` is the OVERFLOW -- the part that did NOT fit into the victim's remaining Life.
/// So on an oversized hit the published 伤害 is the overflow (measured 2026-11-15 on
/// battle_411001_…231400-003: ショゴス nominal 576,015, published 76,015, Life before 500,000), while a
/// reader asking "how much did the hit settle for" means `nominal - overflow`. Which of the three the
/// meter SHOULD publish is a decision (nominal / landed / published), and it was never made -- R78 only
/// renamed the page labels.
///
/// This probe does not move any number. It counts every damage call and, for oversized hits, records
/// what Life actually did, so the next battle answers:
///   * how many hits are oversized, and how much damage the three definitions differ by;
///   * whether `landed` is corroborated by Life (the R76 law, re-tested per battle);
///   * whether the witness is a fixed-pool object (Life does not move at all -- `IsWithheld`).
///
/// COST: one dictionary write in the Damage prefix + one property read in the postfix, per damage call.
/// Read-only; every failure leaves a zero and is visible as an unread Life, never an exception outward.
/// </summary>
internal static class OverflowCensus
{
	internal const string SchemaVersion = "1.1";
	internal const string Method = "published-vs-landed/2";

	/// <summary>Per-hit rows kept for spot checks. The SUMS above are unaffected by this cap; the number
	/// of rows dropped is exported so a truncated list can never look complete.</summary>
	internal const int MaxRows = 256;

	internal static bool Enabled
	{
		get { return Plugin.CfgOverflowCensus == null || Plugin.CfgOverflowCensus.Value; }
	}

	private static readonly Dictionary<BattleObject, int> _lifeBefore = new Dictionary<BattleObject, int>();

	internal static int Calls;
	internal static int Oversized;
	internal static int Withheld;
	internal static int LifeReadable;
	internal static int LandedCorroborated;
	internal static int NominalCorroborated;
	internal static int LifeMismatch;
	internal static int LifeHealed;
	internal static long PublishedSum;
	internal static long LegacyPublishedSum;
	internal static long NominalSum;
	internal static long ResultSum;
	internal static long LandedSum;
	internal static long LifeDropSum;
	internal static int RowsDropped;

	internal struct Row
	{
		internal double T;
		internal string Victim;
		internal int Nominal;
		internal int Result;
		internal int LifeBefore;
		internal int LifeAfter;
		internal bool LifeOk;
	}

	internal static readonly List<Row> Rows = new List<Row>(64);

	internal static void Reset()
	{
		_lifeBefore.Clear();
		Calls = 0;
		Oversized = 0;
		Withheld = 0;
		LifeReadable = 0;
		LandedCorroborated = 0;
		NominalCorroborated = 0;
		LifeMismatch = 0;
		LifeHealed = 0;
		PublishedSum = 0;
		LegacyPublishedSum = 0;
		NominalSum = 0;
		ResultSum = 0;
		LandedSum = 0;
		LifeDropSum = 0;
		RowsDropped = 0;
		Rows.Clear();
	}

	/// <summary>Prefix side: the victim's Life BEFORE the call. A separate entry from the absorb probe on
	/// purpose -- the census must not depend on that probe's switches, and its own failure must not be
	/// visible as "no overflow".</summary>
	internal static void NoteBefore(BattleObject victim)
	{
		if (!Enabled || victim == null) return;
		try { _lifeBefore[victim] = victim.Life; }
		catch { }
	}

	/// <summary>Postfix side, called AFTER the accounting (it must not be able to move a published
	/// number): count the call and, for an oversized one, record what Life did.</summary>
	internal static void Note(BattleObject victim, int nominal, int result)
	{
		if (!Enabled || victim == null) return;
		try
		{
			Calls++;
			long published = OverflowAccountingPolicy.Published(nominal, result);
			PublishedSum += published;
			LegacyPublishedSum += OverflowAccountingPolicy.LegacyPublished(nominal, result);
			NominalSum += nominal;
			ResultSum += result > 0 ? result : 0;
			LandedSum += OverflowAccountingPolicy.Landed(nominal, result);
			bool over = OverflowAccountingPolicy.IsOversized(result);
			if (over) Oversized++;
			if (over && OverflowAccountingPolicy.IsWithheld(nominal, result)) Withheld++;

			int before;
			bool haveBefore = _lifeBefore.TryGetValue(victim, out before);
			if (haveBefore) _lifeBefore.Remove(victim);
			int after = int.MinValue;
			bool afterOk = false;
			if (haveBefore)
			{
				try { after = victim.Life; afterOk = true; }
				catch { }
			}
			bool lifeOk = haveBefore && afterOk;
			long drop = lifeOk ? (long)before - after : long.MinValue;
			if (lifeOk)
			{
				LifeReadable++;
				LifeDropSum += drop;
				bool healed = OverflowAccountingPolicy.LifeHealedAfter(before, after);
				if (healed) LifeHealed++;
				if (OverflowAccountingPolicy.CorroboratesLanded(drop, nominal, result)
					|| (over && healed && OverflowAccountingPolicy.CorroboratesOversized(before, after, nominal, result)))
					LandedCorroborated++;
				if (OverflowAccountingPolicy.CorroboratesNominal(drop, nominal)) NominalCorroborated++;
				// Only deciding rows are counted as a mismatch: an oversized hit whose Life movement
				// (or `landed == lifeBefore` when instant post-hit heal/revive lifted Life above before)
				// disagrees with R76 is the shape that would falsify R76.
				if (over && !OverflowAccountingPolicy.CorroboratesOversized(before, after, nominal, result)) LifeMismatch++;
			}
			if (!over) return;   // rows are the oversized evidence; the sums above already counted every call
			if (Rows.Count >= MaxRows) { RowsDropped++; return; }
			Row r = new Row();
			r.T = ClockSeconds();
			r.Victim = Aggregator.Desc(victim);
			r.Nominal = nominal;
			r.Result = result;
			r.LifeBefore = lifeOk ? before : int.MinValue;
			r.LifeAfter = lifeOk ? after : int.MinValue;
			r.LifeOk = lifeOk;
			Rows.Add(r);
		}
		catch { }
	}

	internal static void AppendJson(StringBuilder sb)
	{
		sb.Append(",\"overflowCensus\":{\"schemaVersion\":\"").Append(SchemaVersion)
		  .Append("\",\"method\":\"").Append(Method)
		  .Append("\",\"enabled\":").Append(Enabled ? "true" : "false")
		  .Append(",\"calls\":").Append(Calls)
		  .Append(",\"oversized\":").Append(Oversized)
		  .Append(",\"withheld\":").Append(Withheld)
		  .Append(",\"published\":").Append(PublishedSum)
		  .Append(",\"legacyPublished\":").Append(LegacyPublishedSum)
		  .Append(",\"nominal\":").Append(NominalSum)
		  .Append(",\"result\":").Append(ResultSum)
		  .Append(",\"landed\":").Append(LandedSum)
		  .Append(",\"lifeReadable\":").Append(LifeReadable)
		  .Append(",\"lifeDrop\":").Append(LifeDropSum)
		  .Append(",\"landedCorroborated\":").Append(LandedCorroborated)
		  .Append(",\"nominalCorroborated\":").Append(NominalCorroborated)
		  .Append(",\"lifeMismatch\":").Append(LifeMismatch)
		  .Append(",\"lifeHealed\":").Append(LifeHealed)
		  .Append(",\"rowsDropped\":").Append(RowsDropped)
		  .Append(",\"maxRows\":").Append(MaxRows)
		  .Append(",\"rows\":[");
		for (int i = 0; i < Rows.Count; i++)
		{
			if (i > 0) sb.Append(',');
			Row r = Rows[i];
			sb.Append("{\"t\":").Append(r.T.ToString("F2", CultureInfo.InvariantCulture))
			  .Append(",\"victim\":\"").Append(JsonText.Str(r.Victim)).Append('"')
			  .Append(",\"nominal\":").Append(r.Nominal)
			  .Append(",\"result\":").Append(r.Result)
			  .Append(",\"lifeBefore\":").Append(r.LifeOk ? r.LifeBefore.ToString(CultureInfo.InvariantCulture) : "null")
			  .Append(",\"lifeAfter\":").Append(r.LifeOk ? r.LifeAfter.ToString(CultureInfo.InvariantCulture) : "null")
			  .Append(",\"landed\":").Append(OverflowAccountingPolicy.Landed(r.Nominal, r.Result));
			if (r.LifeOk)
				sb.Append(",\"lifeDrop\":").Append((long)r.LifeBefore - r.LifeAfter);
			sb.Append('}');
		}
		sb.Append("]}");
	}

	/// <summary>Battle seconds, the same clock the absorb probe prints. "?" is written as 0 so the row
	/// stays numeric; the field is diagnostic, not a join key.</summary>
	private static double ClockSeconds()
	{
		try
		{
			BattleSession s = Aggregator.Session;
			if (s != null) return s.ActiveSeconds;
		}
		catch { }
		return 0.0;
	}
}
