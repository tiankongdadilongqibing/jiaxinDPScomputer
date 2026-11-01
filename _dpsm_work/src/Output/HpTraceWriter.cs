using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>
/// R103: the export's `hpTrace` section -- the sampled max-HP (耐久) timeline, written out so a battle can
/// be CHECKED AFTER THE FACT.
///
/// WHY IT EXISTS. The max-HP change is caused by a 耐久 buff (e.g. モネモネ's +40%/+80%) and the game emits
/// NO event for it. It lives only in an in-memory timeline (`Runtime/HpTraceRegistry`) and the runtime log,
/// which `Output/RuntimeLog.Init()` DELETES on every launch -- so a report about "why did this character's
/// HP% jump" could never be checked against the battle it was about. Same lesson the `shieldTrace` section
/// learned in R99.
///
/// WHAT IT IS NOT. It publishes no damage and changes no published number: `taken`, `contribution` and
/// `takenBreakdown` are untouched. It is an AUDIT TRAIL for the max-HP changes the F6 承伤明细 page shows.
///
/// THE COUNTERS ARE THE POINT. `unreadable` and `dropped` are what make a gap visible: without them a
/// truncated sampler looks exactly like a unit whose max never changed.
///
/// Pure (no Unity, no IL2CPP, no registry) so the behaviour suite can execute the shape and the wording.
/// </summary>
internal static class HpTraceWriter
{
	public const string SchemaVersion = "1.0";

	/// <summary>The provenance string, in the same style as the other sections' `method`.</summary>
	public const string Method = "sampled-maxlife/1";

	/// <summary>The cadence the sampler ran at (see `Model/HpTrace.cs`). Stated so the resolution of the
	/// recorded times is readable.</summary>
	public const int IntervalMs = HpTrace.IntervalMs;

	/// <summary>Append the section. Always writes a complete object (an empty `units` array is a statement:
	/// the sampler ran and saw no max-HP change), so a reader never has to guess whether the key was dropped.
	/// <paramref name="sampledUnits"/> is how many allies the sampler looked at.</summary>
	public static void AppendJson(StringBuilder sb, IList<HpTraceRow> rows, int sampledUnits)
	{
		if (sb == null) return;
		sb.Append("{\"schemaVersion\":\"").Append(SchemaVersion)
		  .Append("\",\"method\":\"").Append(Method)
		  .Append("\",\"intervalMs\":").Append(IntervalMs.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"sampledUnits\":").Append((sampledUnits < 0 ? 0 : sampledUnits).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"units\":[");
		if (rows != null)
		{
			bool first = true;
			for (int i = 0; i < rows.Count; i++)
			{
				HpTraceRow r = rows[i];
				if (r == null || r.Trace == null) continue;
				if (!first) sb.Append(',');
				first = false;
				AppendUnit(sb, r);
			}
		}
		sb.Append("]}");
	}

	private static void AppendUnit(StringBuilder sb, HpTraceRow r)
	{
		HpTrace t = r.Trace;
		sb.Append("{\"key\":").Append(r.Key.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"name\":\"").Append(JsonText.Str(r.Name)).Append('"')
		  .Append(",\"firstMax\":").Append(t.FirstMax.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"lastMax\":").Append(t.LastMax.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"unreadable\":").Append(t.Unreadable.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"dropped\":").Append(t.Dropped.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"changes\":[");
		IReadOnlyList<HpChange> ch = t.Changes;
		for (int i = 0; i < ch.Count; i++)
		{
			if (i > 0) sb.Append(',');
			HpChange c = ch[i];
			sb.Append("{\"t\":").Append(Sec(c.T))
			  .Append(",\"from\":").Append(c.OldMax.ToString(CultureInfo.InvariantCulture))
			  .Append(",\"to\":").Append(c.NewMax.ToString(CultureInfo.InvariantCulture))
			  .Append(",\"delta\":").Append(c.Delta.ToString(CultureInfo.InvariantCulture))
			  .Append('}');
		}
		sb.Append("]}");
	}

	/// <summary>Seconds, two decimals, invariant -- the same shape the event list uses for `t`.</summary>
	private static string Sec(double v)
	{
		return v.ToString("0.00", CultureInfo.InvariantCulture);
	}
}
