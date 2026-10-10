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
/// COST: one `TryCast&lt;Character&gt;` + two property reads per ally unit per 200 ms (~6 units, so ~30
/// casts/s); the ally side only, so the 240-strong `ショゴス` field costs nothing. NO Harmony patch is
/// added -- it rides `Aggregator.Tick`, which the existing `GameSystem.EarlyUpdateMain` hook already drives.
/// Every failure is swallowed: a sampler must never be able to break the frame path.
/// </summary>
internal static class ShieldTraceRegistry
{
	private struct Seen
	{
		internal bool Active;
		internal bool Readable;
		internal int Life;
	}

	private static readonly Dictionary<int, ShieldTrace> Traces = new Dictionary<int, ShieldTrace>();
	private static readonly Dictionary<int, Seen> Last = new Dictionary<int, Seen>();
	private static int _lastMs = int.MinValue;

	/// <summary>At most one sample per this many milliseconds (same cadence as `Debug/BarrierProbe`, so the
	/// two channels describe the same instants when both are on).</summary>
	private const int SampleIntervalMs = 200;

	internal static void Reset()
	{
		Traces.Clear();
		Last.Clear();
		_lastMs = int.MinValue;
	}

	/// <summary>The trace of one unit, keyed by `ActorStats.Key` (the same key the roster and the F5 table
	/// use) -- NOT by display name, because this content fields two same-named units with independent
	/// barriers (measured 2026-10-10: two `ポポロット` draining 12879 and ~35k separately).</summary>
	internal static bool TryGet(int key, out ShieldTrace trace)
	{
		return Traces.TryGetValue(key, out trace);
	}

	internal static int UnitCount { get { return Traces.Count; } }

	internal static void Observe(BattleSession s)
	{
		try
		{
			// Off means off, cost included: the column this feeds is the only consumer of the timeline, so
			// there is no reason to keep paying for samples nobody will read.
			if (Plugin.CfgShowShield != null && !Plugin.CfgShowShield.Value) return;
			if (s == null || !s.InBattle) return;

			int now = Environment.TickCount;
			if (_lastMs != int.MinValue && unchecked(now - _lastMs) < SampleIntervalMs) return;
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
		bool active = false;
		bool readable = false;
		int life = int.MinValue;
		Read(a.Source, out active, out life, out readable);

		Seen now;
		now.Active = active;
		now.Readable = readable;
		now.Life = life;

		Seen prev;
		if (Last.TryGetValue(a.Key, out prev)
		    && prev.Active == now.Active && prev.Readable == now.Readable && prev.Life == now.Life)
			return;
		Last[a.Key] = now;

		ShieldTrace trace;
		if (!Traces.TryGetValue(a.Key, out trace))
		{
			trace = new ShieldTrace();
			Traces[a.Key] = trace;
		}
		trace.Add(t, readable ? life : 0, active, readable);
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
