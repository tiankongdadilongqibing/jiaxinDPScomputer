using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DpsMeter;

/// <summary>
/// PROBE (R93): is `Character.Barrier.mLife` the REMAINING shield value, and can it be attributed?
///
/// WHY IT EXISTS. The question is whether a shield (护盾) can be captured and shown as a remaining value in
/// the taken-detail page. Three things had to be settled first, and only one of them was already measured:
///
///   1. WHAT THE MECHANIC IS. `masterdata/detail_text.json` carries `バリア1` = "効果中は敵の物理攻撃、
///      魔法攻撃を数値分無効化" -- a numeric nullification, i.e. a real shield. The word バリア appears
///      NOWHERE in `ability.json` / `engraving_ability.json` / `auto_skill.json` / `potential.json`
///      (grep 2026-10-10), and モネモネ's own ability row (`ability.json` id 1000013) reads
///      "味方全体の物理/魔法防御力+30%" with no barrier in it. So the master data can neither name the
///      shield NOR name its granter: the granter can only come from the runtime.
///
///   2. WHETHER THE VALUE IS READABLE. Yes. `AbsorbProbe` already reads `Character.Barrier.IsActived` /
///      `mLife` on every `BattleObject.Damage` and prints `bar=on/<before>/<after> move=<d>`. The interop
///      surface exposes NO owner field on `Barrier` (the only `mLife` in `BepInEx/interop/Assembly-CSharp.dll`
///      belongs to `citadelLife`, the 城壁), so "who granted it" cannot be read off the object.
///
///   3. WHETHER `mLife` IS "REMAINING". NOT SETTLED, and the existing per-hit reading cannot settle it,
///      because it is a before/after pair around a call in which the value NEVER MOVES. MEASURED
///      2026-10-10 (`BepInEx/config/dpsmeter_runtime.log`, quest 9999): all 76 `[ABSPROBE] hit` rows carry
///      `move=0`, and the damage lands in full on `Life` (`lifeDrop == nom`) -- the barrier nullified none
///      of those hits. Yet the same log shows the value DOES change BETWEEN hits (35578 -> 34291 -> 33004
///      on one `ポポロット`, 10323 -> 7767 on `T.O.W.E.R.typeR`), and shows TWO ポポロット with independent
///      life tracks and independent barriers (12879 constant vs ~35k draining) -- the same-name collision
///      this repository has hit before. A per-hit before/after pair therefore samples the WRONG instant and
///      cannot be trusted to answer "what is left".
///
/// WHAT THIS PROBE DOES, AND WHAT IT DELIBERATELY DOES NOT. It samples the barrier on a TIMER instead of on
/// a damage call -- at most once every `SampleIntervalMs`, for every PARTY actor the session already knows
/// (`BattleSession.OrderedActors`, `Team == (TeamType)1`) -- and writes ONE row only when a unit's
/// (active, readable, life) triple CHANGES. That is the timeline the question needs: when a shield appears,
/// what value it starts at, how it drains, and when it goes away. It rides `Aggregator.Tick`, which the
/// existing `GameSystem.EarlyUpdateMain` hook already drives, so it adds NO Harmony patch -- the only shape
/// of diagnostic this project has been willing to ship unattended (see `Hooks/BattleObjectHooks.cs`'s
/// `ActDamage` note: the one crash this project caused happened while a NEW patched method converted its
/// arguments, before any postfix body ran).
///
/// It does NOT name the granter, and that is not an oversight: `Barrier` has no owner field to read, and the
/// two carrier hooks that could bracket a grant (`Barrier.Activate`, `TalentActionAddBarrier.ActExecute`)
/// are the opt-in ones (`Debug/AbsorbProbeHooks`, OFF by default and never yet exercised). Attribution is
/// meant to be read off the `[ABSPROBE] barrier activate val=...` / `[ABIL]` rows around the same timestamp
/// ONCE THAT SWITCH IS TURNED ON for the test battle -- the probe prints the timeline, the log supplies the
/// actor. Cost: one `TryCast&lt;Character&gt;` + two property reads per party unit per sample; the party side
/// only, so the 240-strong `ショゴス` field costs nothing.
/// </summary>
internal static class BarrierProbe
{
	private struct Seen
	{
		internal bool Have;
		internal bool Active;
		internal bool Readable;
		internal int Life;
	}

	private static readonly Dictionary<int, Seen> Last = new Dictionary<int, Seen>();
	private static int _lastMs = int.MinValue;

	internal static int Rows;
	internal static int Dropped;
	internal static int Units;
	internal static int Appear;
	internal static int Vanish;
	internal static int Move;
	internal static int Unreadable;
	internal static int NotCharacter;
	internal static int Errors;

	/// <summary>`Debug/BarrierProbe`. Default true: read-only, and a switch the user has to find before the
	/// evidence exists is how a round ends without evidence (the same reasoning as `Debug/AbsorbProbe`).</summary>
	internal static bool Enabled
	{
		get { return Plugin.CfgBarrierProbe != null && Plugin.CfgBarrierProbe.Value; }
	}

	private static int MaxRows
	{
		get { return (Plugin.CfgBarrierProbeMaxRows != null) ? Plugin.CfgBarrierProbeMaxRows.Value : 600; }
	}

	/// <summary>At most one sample per this many milliseconds. The battle clock runs ~45 game-frames per game
	/// second (see `BattleClockPolicy`), so 200 ms is ~9 frames: fine enough to see a shield drain, coarse
	/// enough that a 20 s battle writes tens of rows instead of thousands.</summary>
	private const int SampleIntervalMs = 200;

	internal static void Reset()
	{
		Last.Clear();
		_lastMs = int.MinValue;
		Rows = 0;
		Dropped = 0;
		Units = 0;
		Appear = 0;
		Vanish = 0;
		Move = 0;
		Unreadable = 0;
		NotCharacter = 0;
		Errors = 0;
	}

	/// <summary>Called once per frame from `Aggregator.Tick` (i.e. after that method's frame-idempotency
	/// guard, so at most once a frame). Throttled again here, and it must never throw into the frame path.</summary>
	internal static void Sample()
	{
		if (!Enabled) return;
		try
		{
			BattleSession s = Aggregator.Session;
			if (s == null || !s.InBattle) return;

			int now = Environment.TickCount;
			if (_lastMs != int.MinValue && unchecked(now - _lastMs) < SampleIntervalMs) return;
			_lastMs = now;

			double t = s.ActiveSeconds;
			List<ActorStats> actors = s.OrderedActors;
			for (int i = 0; i < actors.Count; i++)
			{
				ActorStats a = actors[i];
				if (a == null || a.Team != (TeamType)1) continue;
				Observe(a, t);
			}
		}
		catch { }
	}

	private static void Observe(ActorStats a, double t)
	{
		bool active = false;
		int life = int.MinValue;
		bool readable = false;
		Read(a.Source, out active, out life, out readable);

		Seen now;
		now.Have = true;
		now.Active = active;
		now.Readable = readable;
		now.Life = life;

		Seen prev;
		bool had = Last.TryGetValue(a.Key, out prev);
		bool changed = !had || prev.Active != now.Active || prev.Readable != now.Readable || prev.Life != now.Life;
		if (!changed) return;

		if (!had) Units++;
		Last[a.Key] = now;

		// Classify the transition. An initial "off" reading is recorded silently: every party unit starts
		// there, so a row per unit at t=0 would be noise, not evidence.
		bool log = true;
		if (!now.Active)
		{
			if (had && prev.Active) Vanish++;
			else log = false;
		}
		else if (!had || !prev.Active) Appear++;
		else Move++;

		if (now.Active && !now.Readable) Unreadable++;
		if (!log) return;

		if (Rows >= MaxRows) { Dropped++; return; }
		Rows++;
		RuntimeLog.Write(Render(a, t, now));
	}

	/// <summary>The battle-end headline: one line that names every bucket, or null when the probe is off.</summary>
	internal static string Summary()
	{
		if (!Enabled) return null;
		return "[BARPROBE] sum units=" + Units.ToString(CultureInfo.InvariantCulture)
			+ " rows=" + Rows.ToString(CultureInfo.InvariantCulture)
			+ " dropped=" + Dropped.ToString(CultureInfo.InvariantCulture)
			+ " on=" + Appear.ToString(CultureInfo.InvariantCulture)
			+ " off=" + Vanish.ToString(CultureInfo.InvariantCulture)
			+ " move=" + Move.ToString(CultureInfo.InvariantCulture)
			+ " unread=" + Unreadable.ToString(CultureInfo.InvariantCulture)
			+ " notChar=" + NotCharacter.ToString(CultureInfo.InvariantCulture)
			+ " err=" + Errors.ToString(CultureInfo.InvariantCulture);
	}

	private static string Render(ActorStats a, double t, Seen v)
	{
		var sb = new StringBuilder(96);
		sb.Append("[BARPROBE] t=").Append(t.ToString("F2", CultureInfo.InvariantCulture));
		sb.Append(" key=").Append(a.Key.ToString(CultureInfo.InvariantCulture));
		sb.Append(" unit=").Append(a.Kind).Append(':').Append(a.Name);
		sb.Append(" act=").Append(v.Active ? "on" : "off");
		sb.Append(" life=").Append(v.Readable ? v.Life.ToString(CultureInfo.InvariantCulture) : "?");
		return sb.ToString();
	}

	/// <summary>
	/// The barrier read, through the same route `Diagnostics/AbsorbProbe.cs` uses: `TryCast&lt;Character&gt;`
	/// (summons and the training-ground wall are NOT Characters, and that is counted, not folded into a read
	/// failure), then `Character.Barrier`. `life` goes through `Convert.ToInt32` because the interop metadata
	/// does not establish `mLife`'s type; anything unreadable is reported as unreadable, never as a barrier
	/// that is worth 0.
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
			if (ch == null) { NotCharacter++; return; }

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
		catch { Errors++; }
	}
}
