using System;
using System.Collections.Generic;

namespace DpsMeter;

/// <summary>
/// R94: the sampler behind `Model/ShieldTrace.cs` -- reads each ALLY unit's `Character.Barrier` on a timer
/// and records a sample only when the reading CHANGES.
///
/// WHY A SEPARATE READER FROM `Diagnostics/BarrierProbe.cs`, WHICH READS THE SAME TWO PROPERTIES. That
/// duplication is deliberate: the probe is a `Debug/BarrierProbe`-gated LOG channel, and this registry is
/// the FEATURE. Folding one into the other would make switching the probe off silently blank the panel --
/// and switching a probe off is exactly what a user does when a log gets noisy. `AbsorbProbe` and
/// `UnitStateProbe` already read `Character` independently for the same reason.
///
/// R99: ADAPTIVE CADENCE. The interval is no longer one constant. While no ally's shield is up a change can
/// only be a GRANT (a rise, never a hit), so 200 ms costs nothing but latency; while a shield IS up the
/// sampler runs at 50 ms, because the measured attack cadence on a shielded unit (0.17-0.20 s, quest
/// 401001) is the same order as the old interval -- consecutive absorbed hits were merged into one row,
/// and a shield drained and re-granted inside one interval netted out as a rise and was lost outright. See
/// `ShieldTrace.ActiveIntervalMs`. The sample COUNT is unchanged by this: a shield changes when it is hit
/// or granted, not when it is looked at, so only the read cost rises, and only while a shield is up.
///
/// COST: one `TryCast&lt;Character&gt;` + two property reads per ally unit per interval (~6-10 units, so
/// ~30 reads/s idle and ~200/s while a shield is up); the ally side only, so the 240-strong `ショゴス`
/// field costs nothing. NO Harmony patch is added -- it rides `Aggregator.Tick`, which the existing
/// `GameSystem.EarlyUpdateMain` hook already drives. Every failure is swallowed: a sampler must never be
/// able to break the frame path.
/// </summary>
internal static class ShieldTraceRegistry
{
	private struct Seen
	{
		internal bool Active;
		internal int Life;
	}

	/// <summary>1.7.66 (P0-A.3): per-side barrier sampler state so ally (`shieldTrace`) and PvP enemy
	/// Player (`enemyShieldTrace`) timelines stay cleanly separated without duplicating sampling logic.</summary>
	private sealed class Side
	{
		internal readonly Dictionary<int, ShieldTrace> Traces = new Dictionary<int, ShieldTrace>();
		internal readonly Dictionary<int, Seen> Last = new Dictionary<int, Seen>();
		internal readonly Dictionary<int, string> Names = new Dictionary<int, string>();
		internal readonly HashSet<int> Sampled = new HashSet<int>();
		internal readonly Dictionary<int, ShieldBlindRow> Blind = new Dictionary<int, ShieldBlindRow>();

		internal void Clear()
		{
			Traces.Clear();
			Last.Clear();
			Names.Clear();
			Sampled.Clear();
			Blind.Clear();
		}

		internal List<ShieldBlindRow> BlindRows()
		{
			var list = new List<ShieldBlindRow>(Blind.Count);
			try
			{
				var keys = new List<int>(Blind.Keys);
				keys.Sort();
				for (int i = 0; i < keys.Count; i++)
				{
					ShieldBlindRow r;
					if (Blind.TryGetValue(keys[i], out r) && r != null) list.Add(r);
				}
			}
			catch { }
			return list;
		}

		internal List<ShieldTraceRow> Rows()
		{
			var list = new List<ShieldTraceRow>(Traces.Count);
			try
			{
				var keys = new List<int>(Traces.Keys);
				keys.Sort();
				for (int i = 0; i < keys.Count; i++)
				{
					ShieldTrace tr;
					if (!Traces.TryGetValue(keys[i], out tr) || tr == null) continue;
					string nm;
					if (!Names.TryGetValue(keys[i], out nm)) nm = "";
					list.Add(new ShieldTraceRow { Key = keys[i], Name = nm, Trace = tr });
				}
			}
			catch { }
			return list;
		}

		internal bool Observe(ActorStats a, double t)
		{
			Sampled.Add(a.Key);

			bool active = false;
			bool readable = false;
			int life = int.MinValue;
			Read(a.Source, out active, out life, out readable);

			Seen prev;
			bool had = Last.TryGetValue(a.Key, out prev);

			// R99: a failed read is not a reading. The trace counts it (so the gap is visible) but it must not
			// enter the change comparison -- a shield that reads the same before and after a failure would be
			// sampled twice -- and it must not become the trace's baseline, which is what used to swallow the
			// NEXT real drop (see ShieldTrace.Add).
			// R99a: a unit that has NO trace and cannot be read is recorded as BLIND instead of being dropped
			// from the file entirely -- see ShieldBlindRow for the measured case.
			if (!readable)
			{
				ShieldTrace unread;
				if (Traces.TryGetValue(a.Key, out unread)) unread.Add(t, 0, false, false);
				else Blind[a.Key] = new ShieldBlindRow { Key = a.Key, Name = a.Name, Kind = a.Kind };
				return had && prev.Active;
			}

			if (had && prev.Active == active && prev.Life == life) return active;

			Seen now;
			now.Active = active;
			now.Life = life;
			Last[a.Key] = now;
			Names[a.Key] = a.Name;
			// A unit that produced a reading is not blind, whatever a later failure says.
			Blind.Remove(a.Key);

			ShieldTrace trace;
			if (!Traces.TryGetValue(a.Key, out trace))
			{
				trace = new ShieldTrace();
				Traces[a.Key] = trace;
			}
			trace.Add(t, life, active, true);
			return active;
		}
	}

	private static readonly Side Ally = new Side();
	private static readonly Side Enemy = new Side();

	private static int _lastMs = int.MinValue;

	/// <summary>R99: did the last full scan find any tracked unit whose shield was up? Decides the cadence.</summary>
	private static bool _anyActive;

	internal static void Reset()
	{
		Ally.Clear();
		Enemy.Clear();
		_lastMs = int.MinValue;
		_anyActive = false;
	}

	/// <summary>The trace of one unit, keyed by `ActorStats.Key` (the same key the roster and the F5 table
	/// use) -- NOT by display name, because this content fields two same-named units with independent
	/// barriers (measured 2026-10-10: two `ポポロット` draining 12879 and ~35k separately).</summary>
	internal static bool TryGet(int key, out ShieldTrace trace)
	{
		return Ally.Traces.TryGetValue(key, out trace);
	}

	internal static int UnitCount { get { return Ally.Traces.Count; } }

	/// <summary>R99a: how many allies the sampler looked at (party size, not trace count).</summary>
	internal static int SampledCount { get { return Ally.Sampled.Count; } }

	/// <summary>R99a: the allies it could NEVER read, ordered by actor key. Empty is the normal case; a
	/// non-empty list means the panel is blind to those units' バリア whatever the game does.</summary>
	internal static List<ShieldBlindRow> BlindRows() { return Ally.BlindRows(); }

	/// <summary>R99: the per-unit rows the export writes (`Output/ShieldTraceWriter`), ordered by actor key
	/// so one battle always produces the same file. Only units the sampler actually got a reading for are
	/// listed -- a unit with NO trace was never observed, which is a different statement from a unit whose
	/// shield was worth 0, and the file must not blur the two.</summary>
	internal static List<ShieldTraceRow> Rows() { return Ally.Rows(); }

	/// <summary>1.7.66 (P0-A.3): PvP enemy Player (`Kind == "P"`) barrier sampling outputs. Zero in PvE.</summary>
	internal static int EnemySampledCount { get { return Enemy.Sampled.Count; } }
	internal static List<ShieldBlindRow> EnemyBlindRows() { return Enemy.BlindRows(); }
	internal static List<ShieldTraceRow> EnemyRows() { return Enemy.Rows(); }

	internal static void Observe(BattleSession s)
	{
		try
		{
			// Off means off, cost included: the column this feeds is the only consumer of the timeline, so
			// there is no reason to keep paying for samples nobody will read.
			if (Plugin.CfgShowShield != null && !Plugin.CfgShowShield.Value) return;
			if (s == null || !s.InBattle) return;

			int now = Environment.TickCount;
			int interval = _anyActive ? ShieldTrace.ActiveIntervalMs : ShieldTrace.IdleIntervalMs;
			if (_lastMs != int.MinValue && unchecked(now - _lastMs) < interval) return;
			_lastMs = now;

			double t = s.ActiveSeconds;
			List<ActorStats> actors = s.OrderedActors;
			bool anyActive = false;
			for (int i = 0; i < actors.Count; i++)
			{
				ActorStats a = actors[i];
				if (a == null) continue;
				if (CharacterInfo.IsAllyTeam(a.Team))
				{
					if (Ally.Observe(a, t)) anyActive = true;
				}
				else if (a.Kind == "P")
				{
					// 1.7.66 (P0-A.3): sample enemy Player units in PvP (~6-8 units); PvE mobs ("E") cost 0.
					if (Enemy.Observe(a, t)) anyActive = true;
				}
			}
			_anyActive = anyActive;
		}
		catch { }
	}

	/// <summary>
	/// The barrier read, through the same route `Diagnostics/AbsorbProbe.cs` documents: `TryCast&lt;Character&gt;`
	/// (summons and the training-ground wall are NOT Characters), then `Character.Barrier`. `life` goes
	/// through `Convert.ToInt32` because the interop metadata does not establish `mLife`'s type; an
	/// unreadable value is reported as UNREADABLE, never as a barrier worth 0.
	/// </summary>
	private static void Read(BattleObject bo, out bool active, out int life, out bool readable)
	{
		active = false;
		life = int.MinValue;
		readable = false;
		if (bo == null) return;
		try
		{
			Character ch = bo.TryCast<Character>();
			if (ch == null) return;

			Barrier bar = ch.Barrier;
			if (bar == null) return;

			try { active = bar.IsActived; }
			catch { return; }

			try
			{
				life = Convert.ToInt32(bar.mLife);
				readable = true;
			}
			catch { readable = false; }
		}
		catch { }
	}
}
