using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>
/// R101: the export's `skillTimeline` section -- the 技能时间表 page as DATA, so the question the page
/// answers ("when did each of my units fire its 奥义 / 特殊 / 自动?") can be answered after the battle, by
/// script, without a screenshot.
///
/// WHY IT EXISTS. The activation stamps existed only in an in-memory list
/// (`Diagnostics/SkillTimelineProbe`) plus the human-readable `[SKILLTL]` text lines, and
/// `Output/RuntimeLog.Init()` DELETES the runtime log at every launch. MEASURED 2026-11-01 on quest 401002:
/// the export carries 2,462 damage events, `atkAddProbe`, `hpTrace`, `shieldTrace` -- and not one row
/// saying WHEN a skill fired, so a timing question about that battle ("were the 奥义 casts aligned with the
/// 小技能?") could only be answered by reverse-engineering the attack-power ladder out of `hitValue`. This
/// section removes that whole class of guessing.
///
/// IT IS THE SAME COMPUTATION AS THE PAGE. The rows come from `SkillTimelineProbe.Groups()`, which calls the
/// very policy the panel calls (`SkillTimelinePolicy.Group` + `ApplyAttempts`), so the file and the screen
/// cannot disagree about what folded into what.
///
/// AUDIT ONLY. It publishes no damage and moves no published number: `taken`, `contribution`,
/// `takenBreakdown` and every aggregate are untouched.
///
/// WHAT A ROW MEANS. One row per (unit, skill, type). `t` holds the KEPT activation moments on the battle
/// clock, ascending; two calls closer together than the skill's own cooldown are one execution and are
/// counted in `merged` (never silently dropped). `tries` counts the calls that did NOT execute the skill --
/// they get no stamp, because an attempt has no moment (`R69`). `desc` is the game's own description text
/// captured at activation; no dumped master table carries the 奥义/特殊 texts, so this is the only place a
/// battle file can say what a skill DOES.
///
/// Pure (no Unity, no IL2CPP, no probe state) so the behaviour suite can execute the shape and the wording.
/// </summary>
internal static class SkillTimelineWriter
{
	public const string SchemaVersion = "1.0";

	/// <summary>The provenance string, in the same style as the other sections' `method`.</summary>
	public const string Method = "skill-activation/1";

	/// <summary>Append the section. Always a complete object: an empty `rows` array is a statement (the
	/// probes ran and our units fired nothing), which is why the counters ship with it -- "no rows" and "the
	/// feature was off / the hooks never fired" must never look alike.</summary>
	/// <param name="cmd">Activations observed through the auto-skill command channel.</param>
	/// <param name="skl">Activations observed through the 奥义/特殊 command channel.</param>
	/// <param name="tries">Calls that did not execute a skill (the R69 attempt tally).</param>
	/// <param name="foreign">Observations dropped because the unit was not on our side.</param>
	/// <param name="dropped">Activations lost to the bounded event list.</param>
	/// <param name="droppedAttemptRows">Attempt rows lost to the bounded attempt table.</param>
	/// <param name="clockShift">How far the stamps were moved onto the game's own battle start (R71).</param>
	public static void AppendJson(StringBuilder sb,
		IList<SkillTimelineGroup> rows, IList<SkillTimelineAttempt> attempts,
		int cmd, int skl, int tries, int foreign, int dropped, int droppedAttemptRows, double clockShift,
		IList<SkillTimelineGroup> enemyRows = null)
	{
		if (sb == null) return;
		sb.Append("{\"schemaVersion\":\"").Append(SchemaVersion)
		  .Append("\",\"method\":\"").Append(Method)
		  .Append("\",\"cmd\":").Append(Math.Max(0, cmd).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"skl\":").Append(Math.Max(0, skl).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"tries\":").Append(Math.Max(0, tries).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"foreign\":").Append(Math.Max(0, foreign).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"dropped\":").Append(Math.Max(0, dropped).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"droppedAttemptRows\":").Append(Math.Max(0, droppedAttemptRows).ToString(CultureInfo.InvariantCulture))
		  .Append(",\"clockShift\":").Append(Sec(clockShift))
		  .Append(",\"rows\":[");
		bool first = true;
		if (rows != null)
		{
			for (int i = 0; i < rows.Count; i++)
			{
				SkillTimelineGroup g = rows[i];
				if (g == null) continue;
				if (!first) sb.Append(',');
				first = false;
				AppendRow(sb, g);
			}
		}
		sb.Append("],\"attemptRows\":[");
		first = true;
		if (attempts != null)
		{
			for (int i = 0; i < attempts.Count; i++)
			{
				SkillTimelineAttempt a = attempts[i];
				if (a == null || a.Count <= 0) continue;
				if (!first) sb.Append(',');
				first = false;
				sb.Append("{\"unit\":\"").Append(JsonText.Str(a.Unit))
				  .Append("\",\"skill\":\"").Append(JsonText.Str(a.Skill))
				  .Append("\",\"kind\":\"").Append(JsonText.Str(SkillTimelinePolicy.KindLabel(a.Type)))
				  .Append("\",\"type\":").Append(a.Type.ToString(CultureInfo.InvariantCulture))
				  .Append(",\"count\":").Append(a.Count.ToString(CultureInfo.InvariantCulture))
				  .Append('}');
			}
		}
		if (enemyRows != null && enemyRows.Count > 0)
		{
			sb.Append("],\"enemyRows\":[");
			first = true;
			for (int i = 0; i < enemyRows.Count; i++)
			{
				SkillTimelineGroup eg = enemyRows[i];
				if (eg == null) continue;
				if (!first) sb.Append(',');
				first = false;
				AppendRow(sb, eg);
			}
		}
		sb.Append("]}");
	}

	private static void AppendRow(StringBuilder sb, SkillTimelineGroup g)
	{
		sb.Append("{\"unit\":\"").Append(JsonText.Str(g.Unit))
		  .Append("\",\"skill\":\"").Append(JsonText.Str(g.Skill))
		  .Append("\",\"kind\":\"").Append(JsonText.Str(SkillTimelinePolicy.KindLabel(g.Type)))
		  .Append("\",\"type\":").Append(g.Type.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"cool\":").Append(Sec(g.StampFold.Count > 0 ? g.StampFold[0] : 0.0))
		  .Append(",\"n\":").Append(g.Stamps.Count.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"t\":[");
		for (int i = 0; i < g.Stamps.Count; i++)
		{
			if (i > 0) sb.Append(',');
			sb.Append(Sec(g.Stamps[i]));
		}
		sb.Append("],\"merged\":").Append(g.Merged.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"events\":").Append(g.Events.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"cells\":").Append(g.BurstCells.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"tries\":").Append(g.Attempts.ToString(CultureInfo.InvariantCulture))
		  .Append(",\"med\":").Append(Sec(SkillTimelinePolicy.MedianInterval(g)))
		  .Append(",\"ch\":[");
		for (int i = 0; i < g.Channels.Count; i++)
		{
			if (i > 0) sb.Append(',');
			sb.Append('"').Append(JsonText.Str(g.Channels[i])).Append('"');
		}
		sb.Append("],\"desc\":\"").Append(JsonText.Str(g.Desc)).Append("\"}");
	}

	/// <summary>Seconds, two decimals, invariant -- the same shape `events[].t` and `shieldTrace` use.</summary>
	private static string Sec(double v)
	{
		if (double.IsNaN(v) || double.IsInfinity(v)) v = 0.0;
		return v.ToString("0.00", CultureInfo.InvariantCulture);
	}
}
