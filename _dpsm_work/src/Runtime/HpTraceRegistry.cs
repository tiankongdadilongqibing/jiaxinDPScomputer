using System;
using System.Collections.Generic;

namespace DpsMeter;

/// <summary>
/// R103: the sampler behind `Model/HpTrace.cs` -- reads each ALLY unit's `BattleObject.MaxLife` on a timer
/// and records a sample only when the reading CHANGES.
///
/// WHY IT EXISTS. MEASURED 2026-10-16 (quest 9999): モネモネ grants 耐久 (max HP) +40%/+80% to her allies,
/// and the game emits NO event for it -- the damage/heal stream does not carry it, so the F6 承伤明细 page
/// (and the export) had no record of why a character's HP% rose between two hits. `MaxLife` is a plain
/// readable int on the unit, and the plugin already reads it once a second for `hpPct`; this samples it a
/// little more often and KEEPS the changes.
///
/// COST: one `BattleObject.MaxLife` read per ally unit per 200 ms (~6-10 units, so ~50 reads/s); the ally
/// side only. NO Harmony patch is added -- it rides `Aggregator.Tick`, which the existing
/// `GameSystem.EarlyUpdateMain` hook already drives (the same place `ShieldTraceRegistry` runs). Every
/// failure is swallowed: a sampler must never be able to break the frame path.
/// </summary>
internal static class HpTraceRegistry
{
	/// <summary>The sampler's cadence. A max-HP change is a discrete buff landing, not a per-frame quantity,
	/// so 200 ms is plenty to stamp it -- and the SAMPLE COUNT does not grow with the cadence (only changes
	/// are stored). The value is the model's, so the export writer can name it too.</summary>
	internal const int IntervalMs = HpTrace.IntervalMs;

	private static readonly Dictionary<int, HpTrace> Traces = new Dictionary<int, HpTrace>();
	private static readonly Dictionary<int, string> Names = new Dictionary<int, string>();
	private static int _lastMs = int.MinValue;

	internal static void Reset()
	{
		Traces.Clear();
		Names.Clear();
		_lastMs = int.MinValue;
	}

	/// <summary>The max-HP timeline of one unit, keyed by `ActorStats.Key` (the same key the roster and the
	/// F5 table use) -- NOT by display name, because this content fields two same-named units.</summary>
	internal static bool TryGet(int key, out HpTrace trace)
	{
		return Traces.TryGetValue(key, out trace);
	}

	internal static int UnitCount { get { return Traces.Count; } }

	/// <summary>The per-unit rows the export writes (`Output/HpTraceWriter`), ordered by actor key so one
	/// battle always produces the same file. Only units the sampler actually read are listed -- a unit with
	/// NO trace was never observed, which is a different statement from a unit whose max never changed.</summary>
	internal static List<HpTraceRow> Rows()
	{
		var list = new List<HpTraceRow>(Traces.Count);
		try
		{
			var keys = new List<int>(Traces.Keys);
			keys.Sort();
			for (int i = 0; i < keys.Count; i++)
			{
				HpTrace tr;
				if (!Traces.TryGetValue(keys[i], out tr) || tr == null) continue;
				string nm;
				if (!Names.TryGetValue(keys[i], out nm)) nm = "";
				list.Add(new HpTraceRow { Key = keys[i], Name = nm, Trace = tr });
			}
		}
		catch { }
		return list;
	}

	internal static void Observe(BattleSession s)
	{
		try
		{
			if (s == null || !s.InBattle) return;

			int now = Environment.TickCount;
			if (_lastMs != int.MinValue && unchecked(now - _lastMs) < IntervalMs) return;
			_lastMs = now;

			double t = s.ActiveSeconds;
			List<ActorStats> actors = s.OrderedActors;
			for (int i = 0; i < actors.Count; i++)
			{
				ActorStats a = actors[i];
				if (a == null || !CharacterInfo.IsAllyTeam(a.Team)) continue;
				Observe(a, t);
			}
		}
		catch { }
	}

	private static void Observe(ActorStats a, double t)
	{
		int max = 0;
		bool readable = false;
		try
		{
			BattleObject bo = a.Source;
			if (bo != null && !GameRef.IsNull(bo))
			{
				max = bo.MaxLife;
				readable = true;
			}
		}
		catch { readable = false; }

		HpTrace trace;
		if (!Traces.TryGetValue(a.Key, out trace))
		{
			trace = new HpTrace();
			Traces[a.Key] = trace;
		}
		if (readable) Names[a.Key] = a.Name;
		trace.Add(t, max, readable);
	}
}
