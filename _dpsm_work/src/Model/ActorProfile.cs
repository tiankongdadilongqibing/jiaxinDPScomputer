using System;
using System.Collections.Generic;
using System.Text;

namespace DpsMeter;

/// <summary>
/// P2 (build &amp; survival snapshot): one flat-stat equipment piece read from <c>PlayerData.m_equipmentData</c>.
/// Pure managed data -- no Unity/IL2CPP types, so BehaviorTests executes the model and JSON writer directly.
/// </summary>
public sealed class ActorEquipItem
{
	public int Id;
	public string ItemId = "";
	public string Name = "";
	public int Rarity;
	public int Life;
	public int Power;
	public int Defense;
	public int MagicDefense;
	public int Range;
	public int AttackSpeed;
	public int AttackInterval;
}

/// <summary>
/// P2 (skill kit snapshot): one equipped skill slot read from a live <c>Player</c> (both ally and enemy
/// units in PvP), carrying the game's live level-resolved <c>Skill.Description</c> and timing parameters
/// regardless of whether the skill got a chance to fire during the battle.
/// </summary>
public sealed class ActorSkillItem
{
	public int Id;
	public int Type = -1;
	public string Kind = "";
	public string Name = "";
	public int Level;
	public double FirstCool;
	public double Cool;
	public double Duration;
	public int Range;
	public int Stock;
	public bool HasOverCharge;
	public string Desc = "";
}

/// <summary>
/// P2: one-shot battle-start build/stat profile of a unit (base template stats + live initial stats +
/// flat-stat equipment + job/rank/attribute/position). Read-only; moves no published damage or contribution.
/// </summary>
public sealed class ActorProfile
{
	public bool Captured;
	public int ReadErrors;

	// Identity & progression
	public int UnitId;
	public int Level;
	public int MaxLevel;
	public int Rarity;
	public int Rank;
	public int ClassId;
	public string JobName = "";
	public int TribeId;
	public int FactionId;        // Rog.Domain.FactionType: 1=Rlyeh, 2=Carcosa, 3=Arkham, 4=Chaos, 5=Independent
	public string FactionName = "";
	public int AttrId;
	public string AttrName = "";
	public int HitType;
	public bool Awaking;
	public int SkillLevel;
	public int SpecialSkillLevel;
	public int Position; // 0 unknown, 1 前衛, 2 後衛

	// Base template stats (CharacterDataBase)
	public int BaseLife;
	public int BasePower;
	public int BaseDefense;
	public int BaseMagicDefense;
	public int BaseCritRate;
	public int BaseCritDmg;
	public int BasePenetration;
	public int AttackRange;
	public int AttackSpeed;
	public int AttackInterval;
	public int AttackCount;
	public int TargetNum;
	public int BlockNum;

	// Live battle-start stats (BattleObject)
	public int LiveMaxLife;
	public int LivePower;
	public int LiveDefense;
	public int LiveMagicDefense;
	public int LiveCritRate;
	public int LiveCritRateNoCap;
	public int LiveCritRateLimit;
	public int LiveCritDmg;
	public int LivePenetration;
	public int LiveAttackSpeed;
	public int LiveHealingRate;
	public int LiveEvasionRate;
	public int LiveSkillChargeSpeed;
	public int LiveOverSkillChargeSpeed;

	/// <summary>1.7.68: clean battle-start live snapshot taken at t≈0.5s before AS1/OS temp buffs.</summary>
	public ActorLiveSnapshot LiveStart;

	public readonly List<ActorEquipItem> Equips = new List<ActorEquipItem>();

	public readonly List<ActorSkillItem> Skills = new List<ActorSkillItem>();

	/// <summary>1.7.65: 18-slot initial status resistance snapshot (in UnitStateProbe.Types order).</summary>
	public int[] StatusResist;
}

/// <summary>
/// 1.7.68: clean battle-start live stat snapshot (t≈0.5s, after entrance passives/auras settle and
/// before AutoSkill1/OverSkill temporary buffs fire), preventing battle-end snapshot noise in Layer B1/B2.
/// </summary>
public sealed class ActorLiveSnapshot
{
	public double CapturedAt;
	public int MaxLife;
	public int Power;
	public int Defense;
	public int MagicDefense;
	public int CritRate;
	public int CritRateNoCap;
	public int CritRateLimit;
	public int CritDmg;
	public int Penetration;
	public int AttackSpeed;
	public int HealingRate;
	public int EvasionRate;
	public int SkillChargeSpeed;
	public int OverSkillChargeSpeed;
}

/// <summary>
/// P2: per-actor survival tracking state (lowest HP%, end HP%, first death time, death count for revives).
/// Pure managed struct-like state updated through <see cref="ActorSurvivalPolicy"/>.
/// </summary>
public sealed class ActorSurvival
{
	public bool Observed;
	public bool CurrentlyDead;
	public double FirstDeathTime = -1.0;
	public int DeathCount;
	public float MinHpPct = 100f;
	public float EndHpPct = -1f;
	public int EndLife = -1;
	public int EndMaxLife = -1;
}

/// <summary>
/// P2: pure survival state-machine rule. Game-free so BehaviorTests and negative_control hold every transition:
/// alive -> dead stamps FirstDeathTime once and increments DeathCount; dead -> alive -> dead increments
/// DeathCount again while keeping FirstDeathTime at the first collapse; unreadable maxLife (&lt;= 0) updates
/// deadness without corrupting HP percentages.
/// </summary>
public static class ActorSurvivalPolicy
{
	public static float ComputeHpPct(int life, int maxLife)
	{
		if (maxLife <= 0) return -1f;
		if (life <= 0) return 0f;
		if (life >= maxLife) return 100f;
		return (float)life * 100f / (float)maxLife;
	}

	public static void RecordSample(ActorSurvival s, bool isDeadFlag, int life, int maxLife, double activeSeconds)
	{
		if (s == null) return;
		s.Observed = true;
		float pct = ComputeHpPct(life, maxLife);
		bool deadNow = isDeadFlag || (maxLife > 0 && life <= 0);
		if (pct >= 0f)
		{
			if (deadNow) pct = 0f;
			if (pct < s.MinHpPct) s.MinHpPct = pct;
			s.EndHpPct = pct;
			s.EndLife = deadNow ? 0 : (life < 0 ? 0 : life);
			s.EndMaxLife = maxLife;
		}
		else if (deadNow)
		{
			s.MinHpPct = 0f;
			s.EndHpPct = 0f;
			s.EndLife = 0;
		}

		if (deadNow && !s.CurrentlyDead)
		{
			s.CurrentlyDead = true;
			s.DeathCount++;
			if (s.FirstDeathTime < 0.0)
				s.FirstDeathTime = activeSeconds < 0.0 ? 0.0 : activeSeconds;
		}
		else if (!deadNow && s.CurrentlyDead)
		{
			s.CurrentlyDead = false;
		}
	}
}

/// <summary>
/// Pure JSON writers for <see cref="ActorSurvival"/> and <see cref="ActorProfile"/>.
/// Kept game-free so BehaviorTests can round-trip and assert the exact JSON keys and escaping.
/// </summary>
public static class ActorProfileWriter
{
	public static void AppendSurvival(StringBuilder sb, ActorSurvival s)
	{
		if (sb == null || s == null || !s.Observed) return;
		sb.Append(",\"survival\":{\"minHpPct\":");
		sb.Append(s.MinHpPct.ToString("F1", System.Globalization.CultureInfo.InvariantCulture));
		sb.Append(",\"endHpPct\":");
		sb.Append((s.EndHpPct >= 0f ? s.EndHpPct : 0f).ToString("F1", System.Globalization.CultureInfo.InvariantCulture));
		if (s.EndLife >= 0 && s.EndMaxLife > 0)
		{
			sb.Append(",\"endLife\":").Append(s.EndLife);
			sb.Append(",\"endMaxLife\":").Append(s.EndMaxLife);
		}
		sb.Append(",\"dead\":").Append(s.CurrentlyDead ? "true" : "false");
		sb.Append(",\"deathCount\":").Append(s.DeathCount);
		if (s.FirstDeathTime >= 0.0)
		{
			sb.Append(",\"deathTime\":");
			sb.Append(s.FirstDeathTime.ToString("F2", System.Globalization.CultureInfo.InvariantCulture));
		}
		sb.Append('}');
	}

	public static void AppendProfile(StringBuilder sb, ActorProfile p)
	{
		if (sb == null || p == null || !p.Captured) return;
		sb.Append(",\"profile\":{");
		sb.Append("\"unitId\":").Append(p.UnitId);
		sb.Append(",\"level\":").Append(p.Level);
		sb.Append(",\"maxLevel\":").Append(p.MaxLevel);
		sb.Append(",\"rarity\":").Append(p.Rarity);
		if (p.Rank > 0) sb.Append(",\"rank\":").Append(p.Rank);
		if (p.ClassId != 0) sb.Append(",\"classId\":").Append(p.ClassId);
		if (!string.IsNullOrEmpty(p.JobName)) sb.Append(",\"job\":\"").Append(JsonText.Str(p.JobName)).Append('"');
		if (p.TribeId != 0) sb.Append(",\"tribeId\":").Append(p.TribeId);
		if (p.FactionId != 0 || !string.IsNullOrEmpty(p.FactionName))
		{
			sb.Append(",\"factionId\":").Append(p.FactionId);
			if (!string.IsNullOrEmpty(p.FactionName))
				sb.Append(",\"factionName\":\"").Append(JsonText.Str(p.FactionName)).Append('"');
		}
		if (p.AttrId != 0 || !string.IsNullOrEmpty(p.AttrName))
		{
			sb.Append(",\"attrId\":").Append(p.AttrId);
			sb.Append(",\"attrName\":\"").Append(JsonText.Str(p.AttrName ?? "")).Append('"');
		}
		sb.Append(",\"hitType\":").Append(p.HitType);
		sb.Append(",\"position\":").Append(p.Position);
		if (p.Awaking) sb.Append(",\"awaking\":true");
		if (p.SkillLevel > 0) sb.Append(",\"skillLv\":").Append(p.SkillLevel);
		if (p.SpecialSkillLevel > 0) sb.Append(",\"spSkillLv\":").Append(p.SpecialSkillLevel);
		sb.Append(",\"base\":{\"life\":").Append(p.BaseLife)
		  .Append(",\"power\":").Append(p.BasePower)
		  .Append(",\"def\":").Append(p.BaseDefense)
		  .Append(",\"mdef\":").Append(p.BaseMagicDefense)
		  .Append(",\"critRate\":").Append(p.BaseCritRate)
		  .Append(",\"critDmg\":").Append(p.BaseCritDmg)
		  .Append(",\"penetration\":").Append(p.BasePenetration)
		  .Append(",\"range\":").Append(p.AttackRange)
		  .Append(",\"atkSpeed\":").Append(p.AttackSpeed)
		  .Append(",\"atkInterval\":").Append(p.AttackInterval)
		  .Append(",\"atkCount\":").Append(p.AttackCount)
		  .Append(",\"targetNum\":").Append(p.TargetNum)
		  .Append(",\"blockNum\":").Append(p.BlockNum)
		  .Append('}');
		sb.Append(",\"live\":{\"maxLife\":").Append(p.LiveMaxLife)
		  .Append(",\"power\":").Append(p.LivePower)
		  .Append(",\"def\":").Append(p.LiveDefense)
		  .Append(",\"mdef\":").Append(p.LiveMagicDefense)
		  .Append(",\"critRate\":").Append(p.LiveCritRate)
		  .Append(",\"critRateNoCap\":").Append(p.LiveCritRateNoCap)
		  .Append(",\"critRateLimit\":").Append(p.LiveCritRateLimit)
		  .Append(",\"critDmg\":").Append(p.LiveCritDmg)
		  .Append(",\"penetration\":").Append(p.LivePenetration)
		  .Append(",\"atkSpeed\":").Append(p.LiveAttackSpeed)
		  .Append(",\"healRate\":").Append(p.LiveHealingRate)
		  .Append(",\"evasion\":").Append(p.LiveEvasionRate)
		  .Append(",\"skillCharge\":").Append(p.LiveSkillChargeSpeed)
		  .Append(",\"overCharge\":").Append(p.LiveOverSkillChargeSpeed)
		  .Append('}');
		if (p.LiveStart != null && (p.LiveStart.MaxLife > 0 || p.LiveStart.Power > 0))
		{
			ActorLiveSnapshot ls = p.LiveStart;
			sb.Append(",\"liveStart\":{\"t\":")
			  .Append(ls.CapturedAt.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture))
			  .Append(",\"maxLife\":").Append(ls.MaxLife)
			  .Append(",\"power\":").Append(ls.Power)
			  .Append(",\"def\":").Append(ls.Defense)
			  .Append(",\"mdef\":").Append(ls.MagicDefense)
			  .Append(",\"critRate\":").Append(ls.CritRate)
			  .Append(",\"critRateNoCap\":").Append(ls.CritRateNoCap)
			  .Append(",\"critRateLimit\":").Append(ls.CritRateLimit)
			  .Append(",\"critDmg\":").Append(ls.CritDmg)
			  .Append(",\"penetration\":").Append(ls.Penetration)
			  .Append(",\"atkSpeed\":").Append(ls.AttackSpeed)
			  .Append(",\"healRate\":").Append(ls.HealingRate)
			  .Append(",\"evasion\":").Append(ls.EvasionRate)
			  .Append(",\"skillCharge\":").Append(ls.SkillChargeSpeed)
			  .Append(",\"overCharge\":").Append(ls.OverSkillChargeSpeed)
			  .Append('}');
		}
		sb.Append(",\"equips\":[");
		for (int i = 0; i < p.Equips.Count; i++)
		{
			ActorEquipItem eq = p.Equips[i];
			if (i > 0) sb.Append(',');
			sb.Append("{\"id\":").Append(eq.Id)
			  .Append(",\"itemId\":\"").Append(JsonText.Str(eq.ItemId ?? "")).Append('"')
			  .Append(",\"name\":\"").Append(JsonText.Str(eq.Name ?? "")).Append('"')
			  .Append(",\"rarity\":").Append(eq.Rarity)
			  .Append(",\"life\":").Append(eq.Life)
			  .Append(",\"power\":").Append(eq.Power)
			  .Append(",\"def\":").Append(eq.Defense)
			  .Append(",\"mdef\":").Append(eq.MagicDefense)
			  .Append(",\"range\":").Append(eq.Range)
			  .Append(",\"atkSpeed\":").Append(eq.AttackSpeed)
			  .Append(",\"atkInterval\":").Append(eq.AttackInterval)
			  .Append('}');
		}
		sb.Append(']');
		if (p.Skills.Count > 0)
		{
			sb.Append(",\"skills\":[");
			for (int i = 0; i < p.Skills.Count; i++)
			{
				ActorSkillItem sk = p.Skills[i];
				if (i > 0) sb.Append(',');
				sb.Append("{\"id\":").Append(sk.Id)
				  .Append(",\"type\":").Append(sk.Type)
				  .Append(",\"kind\":\"").Append(JsonText.Str(sk.Kind ?? "")).Append('"')
				  .Append(",\"name\":\"").Append(JsonText.Str(sk.Name ?? "")).Append('"')
				  .Append(",\"level\":").Append(sk.Level)
				  .Append(",\"firstCool\":").Append(sk.FirstCool.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture))
				  .Append(",\"cool\":").Append(sk.Cool.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture))
				  .Append(",\"duration\":").Append(sk.Duration.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture))
				  .Append(",\"range\":").Append(sk.Range)
				  .Append(",\"stock\":").Append(sk.Stock);
				if (sk.HasOverCharge) sb.Append(",\"overCharge\":true");
				sb.Append(",\"desc\":\"").Append(JsonText.Str(sk.Desc ?? "")).Append("\"}");
			}
			sb.Append(']');
		}
		if (p.StatusResist != null && p.StatusResist.Length > 0)
		{
			sb.Append(",\"statusResist\":[");
			for (int i = 0; i < p.StatusResist.Length; i++)
			{
				if (i > 0) sb.Append(',');
				sb.Append(p.StatusResist[i]);
			}
			sb.Append(']');
		}
		if (p.ReadErrors > 0) sb.Append(",\"readErrors\":").Append(p.ReadErrors);
		sb.Append('}');
	}
}
