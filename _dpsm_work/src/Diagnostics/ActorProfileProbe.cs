using System;
using System.Collections.Generic;
using Il2CppInterop.Runtime;
using Il2CppInterop.Runtime.InteropTypes.Arrays;

namespace DpsMeter;

/// <summary>
/// P2: read-only IL2CPP snapshotter for <see cref="ActorProfile"/> (base template stats, live initial stats,
/// job/rank/attribute, and flat-stat equipment from <c>PlayerData.m_equipmentData</c>).
///
/// Safety discipline:
///   * Zero Harmony patches, zero mutations of game state.
///   * Runs at most once per actor per battle (cached on <see cref="ActorStats.Profile"/>).
///   * Every native property read is individually wrapped and failures are counted in <c>ReadErrors</c>.
/// </summary>
internal static class ActorProfileProbe
{
	private const int MaxEquips = 16;
	private const int MaxSkills = 8;
	private const int MaxSkillDescChars = 400;
	private const double LiveStartMinSeconds = 0.45;
	private const double LiveStartMaxSeconds = 4.00;

	private static bool _liveStartDone;
	private static readonly Dictionary<long, ActorLiveSnapshot> _liveStartByPtr = new Dictionary<long, ActorLiveSnapshot>();
	private static readonly Dictionary<long, ActorLiveSnapshot> _liveStartByUnit = new Dictionary<long, ActorLiveSnapshot>();

	internal static void ResetSession()
	{
		_liveStartDone = false;
		_liveStartByPtr.Clear();
		_liveStartByUnit.Clear();
	}

	private static long SafePtr(BattleObject bo)
	{
		if (GameRef.IsNull(bo)) return 0L;
		try { return bo.Pointer.ToInt64(); } catch { return 0L; }
	}

	private static long UnitFallbackKey(int team, int unitId)
	{
		if ((team != 1 && team != 2) || unitId <= 0) return 0L;
		return ((long)team << 32) | (uint)unitId;
	}

	private static void CacheLiveStart(BattleObject bo, int team, int unitId, ActorLiveSnapshot ls)
	{
		if (ls == null) return;
		long ptr = SafePtr(bo);
		if (ptr != 0L && !_liveStartByPtr.ContainsKey(ptr))
			_liveStartByPtr[ptr] = ls;
		long uk = UnitFallbackKey(team, unitId);
		if (uk != 0L && !_liveStartByUnit.ContainsKey(uk))
			_liveStartByUnit[uk] = ls;
	}

	private static ActorLiveSnapshot LookupLiveStart(BattleObject bo, int team, int unitId)
	{
		long ptr = SafePtr(bo);
		if (ptr != 0L && _liveStartByPtr.TryGetValue(ptr, out var byPtr))
			return byPtr;
		long uk = UnitFallbackKey(team, unitId);
		if (uk != 0L && _liveStartByUnit.TryGetValue(uk, out var byUnit))
			return byUnit;
		return null;
	}

	private static ActorLiveSnapshot ReadLiveSnapshot(BattleObject bo, ActorProfile errSink, double activeSeconds)
	{
		if (GameRef.IsNull(bo)) return null;
		var ls = new ActorLiveSnapshot { CapturedAt = activeSeconds < 0.0 ? 0.0 : activeSeconds };
		bool ok = false;
		try { ls.MaxLife = bo.MaxLife; if (ls.MaxLife > 0) ok = true; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.Power = bo.Power; if (ls.Power > 0) ok = true; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.Defense = bo.Defense; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.MagicDefense = bo.MagicDefense; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.CritRate = bo.CriticalRate; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.CritRateNoCap = bo.CriticalRateNoCap; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.CritRateLimit = bo.CriticalRateLimit; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.CritDmg = bo.CriticalDamageRate; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.Penetration = bo.PenetrationRate; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.AttackSpeed = bo.AttackSpeed; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.HealingRate = bo.HealingRate; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.EvasionRate = bo.EvasionRate; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.SkillChargeSpeed = bo.SkillChargingSpeed; } catch { if (errSink != null) errSink.ReadErrors++; }
		try { ls.OverSkillChargeSpeed = bo.OverSkillChargingSpeed; } catch { if (errSink != null) errSink.ReadErrors++; }
		return ok ? ls : null;
	}

	/// <summary>
	/// 1.7.69: One-shot battle-start live snapshotter (runs once at t≈0.45..4.0s after ClockOriginDecided,
	/// after entrance passives/auras settle and before AutoSkill1/OverSkill temporary buffs fire).
	/// Caches scanned snapshots strictly by native IL2CPP pointer + (team, unitId) WITHOUT creating
	/// BattleSession actors, eliminating duplicate ghost rows caused by Il2CppInterop wrapper identity.
	/// </summary>
	internal static void TryCaptureLiveStartAll(BattleSession s)
	{
		if (_liveStartDone || s == null || !s.InBattle || !s.ClockOriginDecided) return;
		double t = s.ActiveSeconds;
		if (t < LiveStartMinSeconds) return;
		_liveStartDone = true;
		if (t > LiveStartMaxSeconds) return;

		try
		{
			// 1. Capture liveStart for already-tracked actors and seed pointer/unit cache
			var tracked = s.OrderedActors;
			if (tracked != null)
			{
				for (int i = 0; i < tracked.Count; i++)
				{
					ActorStats a = tracked[i];
					if (a == null || GameRef.IsNull(a.Source)) continue;
					if (a.Profile == null) TryCapture(a);
					if (a.Profile != null && a.Profile.LiveStart == null)
						a.Profile.LiveStart = ReadLiveSnapshot(a.Source, a.Profile, t);
					if (a.Profile != null && a.Profile.LiveStart != null)
						CacheLiveStart(a.Source, (int)a.Team, a.Profile.UnitId, a.Profile.LiveStart);
				}
			}

			// 2. Read-only one-shot scan for deployed Player units that have not yet fired a combat hook.
			//    NEVER call s.GetActor(bo, create: true) here: FindObjectsOfTypeAll returns fresh BattleObject
			//    wrappers that do not match Harmony hook Player wrappers in BattleSession.Actors.
			Il2CppReferenceArray<UnityEngine.Object> found =
				UnityEngine.Resources.FindObjectsOfTypeAll(Il2CppType.Of<BattleObject>());
			if (found != null)
			{
				for (int i = 0; i < found.Length; i++)
				{
					try
					{
						BattleObject bo = found[i] == null ? null : found[i].TryCast<BattleObject>();
						if (bo == null || GameRef.IsNull(bo)) continue;
						var go = bo.gameObject;
						if (go == null || !go.activeInHierarchy) continue;
						Player pl = bo.TryCast<Player>();
						if (pl == null) continue;
						int team = 0;
						try { team = (int)bo.TeamType; } catch { continue; }
						if (team != 1 && team != 2) continue;
						bool dead = false;
						try { dead = bo.IsDead || bo.IsLost; } catch { }
						if (dead) continue;
						int mhp = 0;
						try { mhp = bo.MaxLife; } catch { }
						if (mhp <= 0) continue;

						int unitId = 0;
						try { var d = bo.Data; if (d != null) unitId = d.Id; } catch { }
						long ptr = SafePtr(bo);
						if (ptr != 0L && _liveStartByPtr.ContainsKey(ptr)) continue;

						ActorLiveSnapshot ls = ReadLiveSnapshot(bo, null, t);
						if (ls != null) CacheLiveStart(bo, team, unitId, ls);
					}
					catch { }
				}
			}

			// 3. Backfill any tracked actor whose liveStart was just populated in the pointer/unit cache
			if (tracked != null)
			{
				for (int i = 0; i < tracked.Count; i++)
				{
					ActorStats a = tracked[i];
					if (a == null || a.Profile == null || a.Profile.LiveStart != null) continue;
					var cached = LookupLiveStart(a.Source, (int)a.Team, a.Profile.UnitId);
					if (cached != null) a.Profile.LiveStart = cached;
				}
			}
		}
		catch { }
	}

	internal static void TryCapture(ActorStats a)
	{
		if (a == null || a.Profile != null) return;
		BattleObject bo = a.Source;
		if (GameRef.IsNull(bo)) return;

		var p = new ActorProfile();
		bool anyOk = false;

		// Position & live stats on BattleObject
		try
		{
			if (bo.IsVanguard) p.Position = 1;
			else if (bo.IsRearguard) p.Position = 2;
			if (p.Position != 0 && a.Position == 0) { a.Position = p.Position; a.PositionProbed = true; }
		}
		catch { p.ReadErrors++; }

		try { p.HitType = (int)bo.HitType; anyOk = true; } catch { p.ReadErrors++; }
		try
		{
			var attr = bo.Attribute;
			if (attr != null)
			{
				p.AttrId = attr.Id;
				p.AttrName = attr.Name ?? "";
				anyOk = true;
			}
		}
		catch { p.ReadErrors++; }

		try { p.LiveMaxLife = bo.MaxLife; anyOk = true; } catch { p.ReadErrors++; }
		try { p.LivePower = bo.Power; anyOk = true; } catch { p.ReadErrors++; }
		try { p.LiveDefense = bo.Defense; anyOk = true; } catch { p.ReadErrors++; }
		try { p.LiveMagicDefense = bo.MagicDefense; anyOk = true; } catch { p.ReadErrors++; }
		try { p.LiveCritRate = bo.CriticalRate; } catch { p.ReadErrors++; }
		try { p.LiveCritRateNoCap = bo.CriticalRateNoCap; } catch { p.ReadErrors++; }
		try { p.LiveCritRateLimit = bo.CriticalRateLimit; } catch { p.ReadErrors++; }
		try { p.LiveCritDmg = bo.CriticalDamageRate; } catch { p.ReadErrors++; }
		try { p.LivePenetration = bo.PenetrationRate; } catch { p.ReadErrors++; }
		try { p.LiveAttackSpeed = bo.AttackSpeed; } catch { p.ReadErrors++; }
		try { p.LiveHealingRate = bo.HealingRate; } catch { p.ReadErrors++; }
		try { p.LiveEvasionRate = bo.EvasionRate; } catch { p.ReadErrors++; }
		try { p.LiveSkillChargeSpeed = bo.SkillChargingSpeed; } catch { p.ReadErrors++; }
		try { p.LiveOverSkillChargeSpeed = bo.OverSkillChargingSpeed; } catch { p.ReadErrors++; }

		// Template stats on CharacterDataBase
		CharacterDataBase data = null;
		try { data = bo.Data; } catch { p.ReadErrors++; }
		if (data != null)
		{
			try { p.UnitId = data.Id; anyOk = true; } catch { p.ReadErrors++; }
			try { p.Level = data.Level; } catch { p.ReadErrors++; }
			try { p.MaxLevel = data.MaxLevel; } catch { p.ReadErrors++; }
			try { p.Rarity = data.Rarity; } catch { p.ReadErrors++; }
			try { p.ClassId = data.ClassId; } catch { p.ReadErrors++; }
			try { p.TribeId = data.Tribe; } catch { p.ReadErrors++; }
			try { p.BaseLife = data.Life; } catch { p.ReadErrors++; }
			try { p.BasePower = data.Power; } catch { p.ReadErrors++; }
			try { p.BaseDefense = data.Defense; } catch { p.ReadErrors++; }
			try { p.BaseMagicDefense = data.MagicDefense; } catch { p.ReadErrors++; }
			try { p.BaseCritRate = data.CriticalRate; } catch { p.ReadErrors++; }
			try { p.BaseCritDmg = data.CriticalDamageRate; } catch { p.ReadErrors++; }
			try { p.BasePenetration = data.PenetrationRate; } catch { p.ReadErrors++; }
			try { p.AttackRange = data.AttackRange; } catch { p.ReadErrors++; }
			try { p.AttackSpeed = data.AttackSpeed; } catch { p.ReadErrors++; }
			try { p.AttackInterval = data.AttackInterval; } catch { p.ReadErrors++; }
			try { p.AttackCount = data.AttackCount; } catch { p.ReadErrors++; }
			try { p.TargetNum = data.TargetNum; } catch { p.ReadErrors++; }
			try { p.BlockNum = data.BlockNum; } catch { p.ReadErrors++; }

			if (p.AttrId == 0 && string.IsNullOrEmpty(p.AttrName))
			{
				try
				{
					var da = data.Attribute;
					if (da != null) { p.AttrId = da.Id; p.AttrName = da.Name ?? ""; }
				}
				catch { p.ReadErrors++; }
			}

			// Player-only progression & flat-stat equipment
			PlayerData pd = null;
			try { pd = data.TryCast<PlayerData>(); } catch { }
			if (pd != null)
			{
				try { p.Rank = pd.Rank; } catch { p.ReadErrors++; }
				try { p.Awaking = pd.IsAwakingCompleted; } catch { p.ReadErrors++; }
				try
				{
					var fm = pd.Faction;
					if (fm != null)
					{
						p.FactionId = (int)fm.Type;
						p.FactionName = fm.Name ?? "";
					}
				}
				catch { p.ReadErrors++; }
				try { p.SkillLevel = pd.SkillLevel; } catch { p.ReadErrors++; }
				try { p.SpecialSkillLevel = pd.SpecialSkillLevel; } catch { p.ReadErrors++; }
				try
				{
					var job = pd.Job;
					if (job != null && !string.IsNullOrEmpty(job.Name)) p.JobName = job.Name;
				}
				catch { p.ReadErrors++; }

				try
				{
					Il2CppReferenceArray<EquipmentData> equips = pd.m_equipmentData;
					if (equips != null)
					{
						int n = equips.Length;
						if (n > MaxEquips) n = MaxEquips;
						for (int i = 0; i < n; i++)
						{
							try
							{
								EquipmentData eq = equips[i];
								if (eq == null) continue;
								var item = new ActorEquipItem();
								try { item.Id = eq.Id; } catch { p.ReadErrors++; }
								try { item.ItemId = eq.ItemId ?? ""; } catch { p.ReadErrors++; }
								try { item.Name = eq.Name ?? ""; } catch { p.ReadErrors++; }
								try { item.Rarity = eq.Rarity; } catch { p.ReadErrors++; }
								try { item.Life = eq.Life; } catch { p.ReadErrors++; }
								try { item.Power = eq.Power; } catch { p.ReadErrors++; }
								try { item.Defense = eq.Defense; } catch { p.ReadErrors++; }
								try { item.MagicDefense = eq.MagicDefense; } catch { p.ReadErrors++; }
								try { item.Range = eq.Range; } catch { p.ReadErrors++; }
								try { item.AttackSpeed = eq.AttackSpeed; } catch { p.ReadErrors++; }
								try { item.AttackInterval = eq.AttackInterval; } catch { p.ReadErrors++; }
								if (item.Id != 0 || !string.IsNullOrEmpty(item.ItemId) || !string.IsNullOrEmpty(item.Name))
									p.Equips.Add(item);
							}
							catch { p.ReadErrors++; }
						}
					}
				}
				catch { p.ReadErrors++; }
			}
		}

		// Skill kit snapshot on Player (both ally and enemy units in PvP) and Bom (Evil God)
		try
		{
			Player pl = bo.TryCast<Player>();
			if (pl != null) CapturePlayerSkills(pl, p);
			else
			{
				Rog.Battle.Bom bom = bo.TryCast<Rog.Battle.Bom>();
				if (bom != null) CaptureBomSkills(bom, p);
			}
		}
		catch { p.ReadErrors++; }

		// 1.7.65: 18-slot initial status resistance snapshot (live Status.Resistance, fallback template Data.StatusResistance)
		try
		{
			CharacterStatusResistance res = null;
			try
			{
				Character ch = bo.TryCast<Character>();
				if (ch != null && ch.Status != null) res = ch.Status.Resistance;
			}
			catch { }
			if (res == null && data != null)
			{
				try { res = data.StatusResistance; } catch { }
			}
			if (res != null)
			{
				int n = UnitStateProbe.Types.Length;
				int[] vals = new int[n];
				bool ok = false;
				for (int i = 0; i < n; i++)
				{
					try { vals[i] = res.Get(UnitStateProbe.Types[i]); ok = true; }
					catch { p.ReadErrors++; }
				}
				if (ok) p.StatusResist = vals;
			}
		}
		catch { p.ReadErrors++; }

		p.Captured = anyOk;
		try
		{
			var cached = LookupLiveStart(bo, (int)a.Team, p.UnitId);
			if (cached != null)
			{
				p.LiveStart = cached;
			}
			else
			{
				BattleSession sess = Aggregator.Session;
				if (sess != null && sess.InBattle && sess.ClockOriginDecided
					&& sess.ActiveSeconds >= LiveStartMinSeconds && sess.ActiveSeconds <= LiveStartMaxSeconds
					&& (p.LiveMaxLife > 0 || p.LivePower > 0))
				{
					p.LiveStart = new ActorLiveSnapshot
					{
						CapturedAt = sess.ActiveSeconds,
						MaxLife = p.LiveMaxLife,
						Power = p.LivePower,
						Defense = p.LiveDefense,
						MagicDefense = p.LiveMagicDefense,
						CritRate = p.LiveCritRate,
						CritRateNoCap = p.LiveCritRateNoCap,
						CritRateLimit = p.LiveCritRateLimit,
						CritDmg = p.LiveCritDmg,
						Penetration = p.LivePenetration,
						AttackSpeed = p.LiveAttackSpeed,
						HealingRate = p.LiveHealingRate,
						EvasionRate = p.LiveEvasionRate,
						SkillChargeSpeed = p.LiveSkillChargeSpeed,
						OverSkillChargeSpeed = p.LiveOverSkillChargeSpeed,
					};
					CacheLiveStart(bo, (int)a.Team, p.UnitId, p.LiveStart);
				}
			}
		}
		catch { }
		a.Profile = p;
	}

	private static void CaptureBomSkills(Rog.Battle.Bom bom, ActorProfile p)
	{
		var seenPtrs = new HashSet<long>();
		var seenNames = new HashSet<string>(StringComparer.Ordinal);
		try { TryAddSkill(bom.ActiveSkill, "邪神主动", p, seenPtrs, seenNames); } catch { p.ReadErrors++; }
		try { TryAddSkill(bom.SpecialSkill, "邪神奥义", p, seenPtrs, seenNames); } catch { p.ReadErrors++; }
	}

	private static void CapturePlayerSkills(Player pl, ActorProfile p)
	{
		var seenPtrs = new HashSet<long>();
		var seenNames = new HashSet<string>(StringComparer.Ordinal);
		try { TryAddSkill(pl.ActiveSkill, "主动/奥义", p, seenPtrs, seenNames); } catch { p.ReadErrors++; }
		try { TryAddSkill(pl.SpecialSkill, "特殊", p, seenPtrs, seenNames); } catch { p.ReadErrors++; }
		try { TryAddSkill(pl.AutoSkill1, "自动1", p, seenPtrs, seenNames); } catch { p.ReadErrors++; }
		try { TryAddSkill(pl.AutoSkill2, "自动2", p, seenPtrs, seenNames); } catch { p.ReadErrors++; }
		try
		{
			Il2CppReferenceArray<PassiveSkill> arr = pl.PassiveSkills;
			if (arr != null)
			{
				int n = arr.Length;
				if (n > 8) n = 8;
				for (int i = 0; i < n && p.Skills.Count < MaxSkills; i++)
				{
					try
					{
						PassiveSkill ps = arr[i];
						if (ps == null) continue;
						Skill ask = ps.AutoSkill;
						if (ask != null) TryAddSkill(ask, "被动自动", p, seenPtrs, seenNames);
					}
					catch { p.ReadErrors++; }
				}
			}
		}
		catch { p.ReadErrors++; }
	}

	private static void TryAddSkill(Skill sk, string slotHint, ActorProfile p, HashSet<long> seenPtrs, HashSet<string> seenNames)
	{
		if (sk == null || p.Skills.Count >= MaxSkills) return;
		long ptr = 0L;
		try { ptr = sk.Pointer.ToInt64(); } catch { }
		if (ptr != 0L && !seenPtrs.Add(ptr)) return;

		var item = new ActorSkillItem();
		try { item.Type = (int)sk.m_type; } catch { p.ReadErrors++; }
		item.Kind = item.Type >= 0 ? SkillTimelinePolicy.KindLabel(item.Type) : slotHint;
		try { item.Name = sk.Name ?? ""; } catch { p.ReadErrors++; }
		try
		{
			SkillData sd = sk.m_data;
			if (sd != null) item.Id = sd.Id;
		}
		catch { p.ReadErrors++; }
		try { item.Level = sk.Level; } catch { p.ReadErrors++; }
		try
		{
			int cf = sk.CoolTimeFrame;
			item.Cool = cf > 0 ? Math.Round(cf / 30.0, 2) : sk.CoolTime;
		}
		catch { p.ReadErrors++; }
		try
		{
			int fc = sk.FirstCoolTime;
			item.FirstCool = fc > 0 ? fc : 0.0;
		}
		catch { p.ReadErrors++; }
		try
		{
			int df = sk.DurationTimeFrame;
			item.Duration = df > 0 ? Math.Round(df / 30.0, 2) : 0.0;
		}
		catch { p.ReadErrors++; }
		try { item.Range = sk.Range; } catch { p.ReadErrors++; }
		try { item.Stock = sk.Stock; } catch { p.ReadErrors++; }
		try { item.HasOverCharge = sk.HasOverCharge; } catch { p.ReadErrors++; }
		try
		{
			string d = sk.Description;
			if (!string.IsNullOrEmpty(d))
			{
				d = d.Replace('\r', ' ').Replace('\n', ' ').Replace('\t', ' ').Trim();
				if (d.Length > MaxSkillDescChars) d = d.Substring(0, MaxSkillDescChars);
				item.Desc = d;
			}
		}
		catch { p.ReadErrors++; }

		if (string.IsNullOrEmpty(item.Name) && string.IsNullOrEmpty(item.Desc)) return;
		string dedupKey = item.Type + "|" + item.Name;
		if (!seenNames.Add(dedupKey)) return;
		p.Skills.Add(item);
	}

	internal static void SampleSurvival(ActorStats a, double activeSeconds)
	{
		if (a == null) return;
		BattleObject bo = a.Source;
		if (GameRef.IsNull(bo)) return;
		try
		{
			bool dead = false;
			try { dead = bo.IsDead || bo.IsLost; } catch { }
			int life = -1, max = -1;
			try { life = bo.Life; max = bo.MaxLife; } catch { }
			ActorSurvivalPolicy.RecordSample(a.Survival, dead, life, max, activeSeconds);
		}
		catch { }
	}

	internal static void FinalizeAll(BattleSession s)
	{
		if (s == null) return;
		foreach (ActorStats a in s.OrderedActors)
		{
			if (a == null) continue;
			TryCapture(a);
			SampleSurvival(a, s.ActiveSeconds);
		}
	}
}
