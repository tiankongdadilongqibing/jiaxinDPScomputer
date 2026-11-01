using System.Collections.Generic;
using System.Text;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R101: the `skillTimeline` export section and the description it carries.
	///
	/// WHY THE WRITER IS TESTED AND NOT JUST THE PAGE. The page's own text was already executed by
	/// `Cases.SkillTimeline.cs`; the new risk is that the FILE disagrees with the page -- a count that no
	/// longer matches its array, a fold count silently dropped, a description that is never captured because
	/// the read was wired to the wrong object. Each of those reads fine on screen and breaks the evidence, so
	/// each gets a named case here, and `check_export_schema.py` asserts the same identities on real exports.
	///
	/// The fixture is ルナリス-like on purpose: two 奥義 casts with one folded burst, and a 自動1 that was
	/// only ever TRIED (25 calls, no execution, no stamp) -- the R69 distinction that must survive the export.
	/// </summary>
	public static void SkillTimelineExportCases(Runner r)
	{
		r.Group("policy/skill-timeline-export");

		// ---- the group keeps the first description it was given -----------------------------------------
		var evs = new List<SkillTimelineEvent>
		{
			new SkillTimelineEvent { Unit = "ルナリス", Skill = "水神クタアト", Type = 2, Channel = "skl",
			                         Active = 16.90, Wall = 16.0, CoolSeconds = 40.0, Desc = "" },
			new SkillTimelineEvent { Unit = "ルナリス", Skill = "水神クタアト", Type = 2, Channel = "skl",
			                         Active = 65.20, Wall = 64.0, CoolSeconds = 40.0,
			                         Desc = "敵1体に攻撃力×5のダメージを与える" },
			// Inside the cooldown of the previous stamp: folded, never a second stamp.
			new SkillTimelineEvent { Unit = "ルナリス", Skill = "水神クタアト", Type = 2, Channel = "skl",
			                         Active = 65.60, Wall = 64.5, CoolSeconds = 40.0,
			                         Desc = "敵1体に攻撃力×5のダメージを与える" },
		};
		List<SkillTimelineGroup> groups = SkillTimelinePolicy.Group(evs);
		r.Eq("three-calls-outside-their-cooldown-become-two-stamps", groups.Count == 1 ? groups[0].Stamps.Count : -1, 2);
		r.Eq("the-fold-is-counted-and-not-hidden", groups.Count == 1 ? groups[0].Merged : -1, 1);
		r.Eq("the-raw-event-count-survives-the-fold", groups.Count == 1 ? groups[0].Events : -1, 3);
		r.Eq("one-stamp-absorbed-the-fold", groups.Count == 1 ? groups[0].BurstCells : -1, 1);
		r.Str("the-description-comes-from-the-first-call-that-had-one", groups.Count == 1 ? groups[0].Desc : "<none>",
			"敵1体に攻撃力×5のダメージを与える");

		// A group whose first call had no readable description still gets the later one -- otherwise the
		// `desc` column would depend on which call happened to be first.
		var late = new List<SkillTimelineEvent>
		{
			new SkillTimelineEvent { Unit = "U", Skill = "S", Type = 2, Channel = "skl", Active = 1.0, Wall = 1.0,
			                         CoolSeconds = 30.0, Desc = "" },
			new SkillTimelineEvent { Unit = "U", Skill = "S", Type = 2, Channel = "skl", Active = 40.0, Wall = 40.0,
			                         CoolSeconds = 30.0, Desc = "後から読めた説明" },
		};
		List<SkillTimelineGroup> lateGroups = SkillTimelinePolicy.Group(late);
		r.Str("a-later-reading-fills-a-description-the-first-call-could-not-give",
			lateGroups.Count == 1 ? lateGroups[0].Desc : "<none>", "後から読めた説明");

		// ---- the section --------------------------------------------------------------------------------
		List<SkillTimelineAttempt> attempts = new List<SkillTimelineAttempt>
		{
			new SkillTimelineAttempt { Unit = "ルナリス", Skill = "古代の加護", Type = 3, Count = 25 },
		};
		// The 自動1 was called 25 times and never executed: it must NOT get a stamp (R69), and the tally
		// must reach the file so "never fired" and "fired invisibly" cannot look alike.
		List<SkillTimelineGroup> timed = SkillTimelinePolicy.Group(evs);
		SkillTimelinePolicy.ApplyAttempts(timed, attempts);
		var sb = new StringBuilder();
		SkillTimelineWriter.AppendJson(sb, timed, attempts, 41, 1, 25, 0, 0, 0, 0.9);
		string json = sb.ToString();

		r.True("the-section-declares-its-schema-and-provenance",
			json.Contains("\"schemaVersion\":\"1.0\"") && json.Contains("\"method\":\"skill-activation/1\""));
		r.True("the-section-states-the-run-counters",
			json.Contains("\"cmd\":41") && json.Contains("\"skl\":1") && json.Contains("\"tries\":25")
			&& json.Contains("\"foreign\":0") && json.Contains("\"dropped\":0")
			&& json.Contains("\"droppedAttemptRows\":0"));
		r.True("the-section-states-the-clock-shift-it-applied",
			json.Contains("\"clockShift\":0.90"));
		r.True("the-row-carries-its-kind-label-and-type",
			json.Contains("\"kind\":\"奥义\"") && json.Contains("\"type\":2"));
		r.True("the-row-carries-the-stamps-on-the-battle-clock",
			json.Contains("\"t\":[16.90,65.20]"));
		r.True("the-row-carries-the-fold-tally-and-the-raw-count",
			json.Contains("\"merged\":1") && json.Contains("\"events\":3") && json.Contains("\"cells\":1"));
		r.True("the-row-carries-the-cooldown-it-folded-on",
			json.Contains("\"cool\":40.00"));
		r.True("the-row-carries-the-description",
			json.Contains("\"desc\":\"敵1体に攻撃力×5のダメージを与える\""));
		r.True("an-attempt-only-row-has-no-stamp-but-keeps-its-tally",
			json.Contains("\"n\":0,\"t\":[],\"merged\":0,\"events\":0,\"cells\":0,\"tries\":25"));
		r.True("the-attempt-table-carries-the-identity-and-the-count",
			json.Contains("\"attemptRows\":[{\"unit\":\"ルナリス\",\"skill\":\"古代の加護\",\"kind\":\"自动1\","
			              + "\"type\":3,\"count\":25}]"));
		r.True("the-row-list-closes-before-the-attempt-list",
			json.Contains("\"rows\":[") && json.Contains("],\"attemptRows\":[") && json.EndsWith("]}"));

		// The file must be READABLE AS JSON, not merely contain the right substrings: the descriptions are
		// the first place a quote or a backslash can reach this section.
		var quoted = new List<SkillTimelineGroup>
		{
			new SkillTimelineGroup { Unit = "U\"x", Skill = "S\\y", Type = 2, Desc = "「強撃」\n2回" },
		};
		quoted[0].Stamps.Add(1.5);
		quoted[0].Multiplicity.Add(1);
		quoted[0].StampFold.Add(10.0);
		quoted[0].Events = 1;
		var qsb = new StringBuilder();
		SkillTimelineWriter.AppendJson(qsb, quoted, null, 0, 1, 0, 0, 0, 0, 0.0);
		string qjson = qsb.ToString();
		r.True("quotes-and-backslashes-in-a-name-are-escaped", qjson.Contains("U\\\"x") && qjson.Contains("S\\\\y"));
		r.True("a-line-break-inside-a-description-is-escaped-not-emitted-raw",
			qjson.Contains("\\n") && !qjson.Contains("\n"));
		r.True("the-section-parses-as-json", JsonParses(qjson));

		// An empty battle still writes a complete section: "the probes ran and nothing was cast" has to be
		// distinguishable from "this export is too old to have the key".
		var esb = new StringBuilder();
		SkillTimelineWriter.AppendJson(esb, new List<SkillTimelineGroup>(),
		                               new List<SkillTimelineAttempt>(), 0, 0, 0, 0, 0, 0, 0.0);
		string empty = esb.ToString();
		r.True("an-empty-battle-still-writes-a-complete-section",
			empty.Contains("\"rows\":[],\"attemptRows\":[]") && empty.Contains("\"clockShift\":0.00"));
		r.True("the-empty-section-parses-as-json", JsonParses(empty));

		// Negative counters are refusals, not measurements: they are clamped so a caller's bug cannot publish
		// a negative number of activations.
		var nsb = new StringBuilder();
		SkillTimelineWriter.AppendJson(nsb, null, null, -3, -1, -9, -2, -5, -4, 0.0);
		r.True("negative-counters-are-clamped-to-zero", nsb.ToString().Contains("\"cmd\":0")
			&& nsb.ToString().Contains("\"tries\":0") && nsb.ToString().Contains("\"dropped\":0"));
	}

	/// <summary>Does this text parse as one JSON value? Deliberately strict (a raw line break, an unescaped
	/// quote or a stray comma all fail) and dependency-free: the suite runs on net6.0 without Newtonsoft.</summary>
	private static bool JsonParses(string s)
	{
		if (string.IsNullOrEmpty(s)) return false;
		int i = 0;
		return JSkip(s, ref i) && i == s.Length;
	}

	private static bool JSkip(string s, ref int i)
	{
		while (i < s.Length && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n')) i++;
		if (i >= s.Length) return false;
		char c = s[i];
		if (c == '{')
		{
			i++;
			if (!JWs(s, ref i)) return false;
			if (i < s.Length && s[i] == '}') { i++; return true; }
			while (true)
			{
				if (!JWs(s, ref i)) return false;
				if (!JStr(s, ref i)) return false;
				if (!JWs(s, ref i)) return false;
				if (i >= s.Length || s[i] != ':') return false;
				i++;
				if (!JSkip(s, ref i)) return false;
				if (!JWs(s, ref i)) return false;
				if (i < s.Length && s[i] == ',') { i++; continue; }
				if (i < s.Length && s[i] == '}') { i++; return true; }
				return false;
			}
		}
		if (c == '[')
		{
			i++;
			if (!JWs(s, ref i)) return false;
			if (i < s.Length && s[i] == ']') { i++; return true; }
			while (true)
			{
				if (!JSkip(s, ref i)) return false;
				if (!JWs(s, ref i)) return false;
				if (i < s.Length && s[i] == ',') { i++; continue; }
				if (i < s.Length && s[i] == ']') { i++; return true; }
				return false;
			}
		}
		if (c == '"') return JStr(s, ref i);
		if (c == 't') { i += 4; return true; }
		if (c == 'f') { i += 5; return true; }
		if (c == 'n') { i += 4; return true; }
		int start = i;
		if (i < s.Length && (s[i] == '-' || s[i] == '+')) i++;
		bool digit = false;
		while (i < s.Length && ((s[i] >= '0' && s[i] <= '9') || s[i] == '.' || s[i] == 'e' || s[i] == 'E'
		                        || s[i] == '-' || s[i] == '+'))
		{
			if (s[i] >= '0' && s[i] <= '9') digit = true;
			i++;
		}
		return digit && i > start;
	}

	private static bool JWs(string s, ref int i)
	{
		while (i < s.Length && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n')) i++;
		return i < s.Length;
	}

	private static bool JStr(string s, ref int i)
	{
		if (i >= s.Length || s[i] != '"') return false;
		i++;
		while (i < s.Length)
		{
			char c = s[i];
			if (c == '\\')
			{
				i += 2;
				continue;
			}
			if (c == '"') { i++; return true; }
			if (c < 0x20) return false;   // a raw control character is invalid JSON
			i++;
		}
		return false;
	}
}
