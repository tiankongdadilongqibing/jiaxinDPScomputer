using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>R99: one unit's row in the export's `shieldTrace` section.</summary>
internal sealed class ShieldTraceRow
{
	public int Key;
	public string Name;
	public ShieldTrace Trace;
}

/// <summary>
/// R99a: one ally the sampler LOOKED AT and could not read -- no `Barrier` value was ever obtained for it.
///
/// WHY THIS EXISTS. R99 made an unreadable reading a non-observation, so such a unit produces no trace at
/// all. That is right for the timeline and WRONG for the audit: the file then lists 7 units of a 10-unit
/// party and says nothing about the other three, so "the panel is missing a unit" and "that unit has no
/// shield" become indistinguishable -- the exact failure mode this section was added to end.
///
/// MEASURED 2026-10-11 (quest 401001, plugin 1.7.50): three of the ten party units (`紫の幽霊`,
/// `大いなる クトゥルフ`, `邪悪なる死のカラス`) never yielded a reading, and `[BARPROBE] sum ... notChar=1676`
/// matches three non-Characters out of ten sampled over the battle. The read goes through
/// `TryCast&lt;Character&gt;` and `BattleObject` has NO `Barrier` member (verified by a compile test), so there
/// is no second route: if the game ever grants those units a バリア, this plugin cannot see it. Naming them
/// in the file is the honest alternative to printing nothing.
/// </summary>
internal sealed class ShieldBlindRow
{
	public int Key;
	public string Name;
	public string Kind;
}

/// <summary>
/// R99: the export's `shieldTrace` section -- the sampled バリア (shield) timeline, written out so a battle
/// can be CHECKED AFTER THE FACT.
///
/// WHY THIS SECTION EXISTS AT ALL, AND WHY NOW. R94/R95 deliberately kept the shield out of the export
/// ("no new section, no published number moves"). The cost of that decision turned out to be the whole
/// reason this feature keeps being re-reported: the shield value lives ONLY in an in-memory timeline
/// (`Runtime/ShieldTraceRegistry`) plus the `[BARPROBE]` log lines -- and `Output/RuntimeLog.Init()` DELETES
/// `dpsmeter_runtime.log` on every launch. So by the time a battle is over and reported, every number that
/// could confirm or refute "the display missed some" is gone, and each report has to be re-argued from
/// scratch. MEASURED 2026-10-11: the log on disk started at 09:40:34 and contained ZERO `[BARPROBE]` lines
/// while six battles from that morning sat in `exports\` with no shield field anywhere in them.
///
/// WHAT IT IS NOT. It publishes no damage and changes no published number: `taken`, `contribution` and
/// `takenBreakdown` are untouched. It is an AUDIT TRAIL for one column of one page.
///
/// THE COUNTERS ARE THE POINT. `unreadable` and `dropped` are what make a gap visible: without them a
/// truncated or blind sampler looks exactly like a quiet shield, which is the failure mode this repository
/// names everywhere else.
///
/// Pure (no Unity, no IL2CPP, no registry) so the behaviour suite can execute the shape and the wording,
/// exactly like `Output/JsonText.cs` and `Output/CalcReconcile.cs`.
/// </summary>
internal static class ShieldTraceWriter
{
	public const string SchemaVersion = "1.1";

	/// <summary>The provenance string, in the same style as the other sections' `method`.</summary>
	public const string Method = "sampled-barrier/1";

	/// <summary>R99: the cadence the sampler actually ran at. Both numbers are stated because the sampler
	/// switches: while any ally's shield is up it samples fast enough to tell two hits apart, and while none
	/// is it backs off. A file that does not say which cadence produced it cannot be read for resolution.
	/// The values live on <see cref="ShieldTrace"/> -- the trace owns the contract, the sampler obeys it.</summary>
	public const int ActiveIntervalMs = ShieldTrace.ActiveIntervalMs;

	public const int IdleIntervalMs = ShieldTrace.IdleIntervalMs;

	/// <summary>Append the section. Always writes a complete object (an empty `units` array is a statement:
	/// the sampler ran and saw no shield), so a reader never has to guess whether the key was dropped.
	///
	/// R99a: <paramref name="sampledUnits"/> is how many allies the sampler LOOKED at, and
	/// <paramref name="blind"/> names the ones it could never read. Without them `units` alone cannot be
	/// read: a 7-entry list out of a 10-unit party looks identical whether the other three had no shield or
	/// could not be read at all.</summary>
	public static void AppendJson(StringBuilder sb, IList<ShieldTraceRow> rows, int sampledUnits,
	                              IList<ShieldBlindRow> blind)
	{
		if (sb == null) return;
		sb.Append("{\"schemaVersion\":\"").Append(SchemaVersion)
		  .Append("\",\"method\":\"").Append(Method)
		  .Append("\",\"activeIntervalMs\":").Append(ActiveIntervalMs.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"idleIntervalMs\":").Append(IdleIntervalMs.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"sampledUnits\":").Append((sampledUnits < 0 ? 0 : sampledUnits).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"units\":[");
		if (rows != null)
		{
			bool first = true;
			for (int i = 0; i < rows.Count; i++)
			{
				ShieldTraceRow r = rows[i];
				if (r == null || r.Trace == null) continue;
				if (!first) sb.Append(',');
				first = false;
				AppendUnit(sb, r);
			}
		}
		sb.Append("],\"blindUnits\":[");
		if (blind != null)
		{
			for (int i = 0; i < blind.Count; i++)
			{
				ShieldBlindRow b = blind[i];
				if (b == null) continue;
				if (i > 0) sb.Append(',');
				sb.Append("{\"key\":").Append(b.Key.ToString(CultureInfo.InvariantCulture))
				  .Append(",\"name\":\"").Append(JsonText.Str(b.Name)).Append('"')
				  .Append(",\"kind\":\"").Append(JsonText.Str(b.Kind)).Append("\"}");
			}
		}
		sb.Append("]}");
	}

	private static void AppendUnit(StringBuilder sb, ShieldTraceRow r)
	{
		ShieldTrace t = r.Trace;
		sb.Append("{\"key\":").Append(r.Key.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"name\":\"").Append(JsonText.Str(r.Name)).Append('"')
		  .Append(",\"samples\":").Append(t.Count.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"unreadable\":").Append(t.Unreadable.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"dropped\":").Append(t.Dropped.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"everActive\":").Append(t.EverActive ? "true" : "false")
		  .Append(",\"peak\":").Append(t.Peak.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"lastActive\":").Append(t.LastActive ? "true" : "false")
		  .Append(",\"lastLife\":").Append(t.LastLife.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"absorbed\":").Append(t.AbsorbedTotal.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"absorbs\":[");
		IReadOnlyList<ShieldAbsorb> ab = t.Absorbs;
		for (int i = 0; i < ab.Count; i++)
		{
			if (i > 0) sb.Append(',');
			ShieldAbsorb a = ab[i];
			sb.Append("{\"t\":").Append(Sec(a.T))
			  .Append(",\"amount\":").Append(a.Amount.ToString(CultureInfo.InvariantCulture))
			  .Append(",\"kind\":\"").Append(a.Kind == AbsorbKind.Absorbed ? "absorbed" : "ended").Append('"')
			  .Append(",\"gap\":").Append(Sec(a.GapSeconds))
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
