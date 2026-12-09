using System;
using System.Text;
using System.Text.Json;
using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	public static void ActorProfileCases(Runner r)
	{
		r.Group("policy/actor-survival");

		// 1. Healthy samples track min & end HP
		{
			var s = new ActorSurvival();
			ActorSurvivalPolicy.RecordSample(s, false, 800, 1000, 1.0);
			ActorSurvivalPolicy.RecordSample(s, false, 350, 1000, 4.5);
			ActorSurvivalPolicy.RecordSample(s, false, 700, 1000, 9.0);
			r.True("healthy-samples-track-min-and-end-hp",
				s.Observed && !s.CurrentlyDead && s.DeathCount == 0
				&& Math.Abs(s.FirstDeathTime - (-1.0)) < 1e-9
				&& Math.Abs(s.MinHpPct - 35.0) < 1e-3
				&& Math.Abs(s.EndHpPct - 70.0) < 1e-3);
		}

		// 2. Zero life stamps first death time once across consecutive dead frames
		{
			var s = new ActorSurvival();
			ActorSurvivalPolicy.RecordSample(s, false, 500, 1000, 5.0);
			ActorSurvivalPolicy.RecordSample(s, false, 0, 1000, 12.25);
			ActorSurvivalPolicy.RecordSample(s, true, 0, 1000, 15.0);
			r.True("zero-life-stamps-first-death-time-once",
				s.CurrentlyDead && s.DeathCount == 1
				&& Math.Abs(s.FirstDeathTime - 12.25) < 1e-9
				&& Math.Abs(s.MinHpPct) < 1e-3
				&& Math.Abs(s.EndHpPct) < 1e-3);
		}

		// 3. Revive & second death increments DeathCount while keeping FirstDeathTime
		{
			var s = new ActorSurvival();
			ActorSurvivalPolicy.RecordSample(s, true, 0, 1000, 10.5);
			ActorSurvivalPolicy.RecordSample(s, false, 600, 1000, 14.0);
			ActorSurvivalPolicy.RecordSample(s, true, 0, 1000, 22.75);
			r.True("revive-and-second-death-increments-count-keeps-first-time",
				s.CurrentlyDead && s.DeathCount == 2
				&& Math.Abs(s.FirstDeathTime - 10.5) < 1e-9);
		}

		// 4. Unreadable maxLife does not corrupt HP% or invent a death
		{
			var s = new ActorSurvival();
			ActorSurvivalPolicy.RecordSample(s, false, 600, 1000, 2.0);
			ActorSurvivalPolicy.RecordSample(s, false, 0, 0, 3.0);
			r.True("unreadable-max-life-does-not-corrupt-hp-pct",
				!s.CurrentlyDead && Math.Abs(s.MinHpPct - 60.0) < 1e-3
				&& Math.Abs(s.EndHpPct - 60.0) < 1e-3);
		}

		// 5. Dead flag wins even when Life reading is stale positive
		{
			var s = new ActorSurvival();
			ActorSurvivalPolicy.RecordSample(s, true, 120, 1000, 7.5);
			r.True("dead-flag-wins-even-when-life-read-is-stale-positive",
				s.CurrentlyDead && s.DeathCount == 1
				&& Math.Abs(s.FirstDeathTime - 7.5) < 1e-9
				&& Math.Abs(s.EndHpPct) < 1e-3 && s.EndLife == 0);
		}

		r.Group("export/actor-profile");

		// 6. Unobserved survival emits nothing
		{
			var sb = new StringBuilder();
			ActorProfileWriter.AppendSurvival(sb, new ActorSurvival());
			r.Str("unobserved-survival-emits-nothing", sb.ToString(), "");
		}

		// 7. Uncaptured profile emits nothing
		{
			var sb = new StringBuilder();
			ActorProfileWriter.AppendProfile(sb, new ActorProfile());
			r.Str("uncaptured-profile-emits-nothing", sb.ToString(), "");
		}

		// 8. Survival JSON round-trips with deathTime
		{
			var s = new ActorSurvival();
			ActorSurvivalPolicy.RecordSample(s, false, 400, 1000, 2.0);
			ActorSurvivalPolicy.RecordSample(s, true, 0, 1000, 18.4);
			var sb = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendSurvival(sb, s);
			sb.Append('}');
			bool ok = false;
			try
			{
				using var doc = JsonDocument.Parse(sb.ToString());
				var sv = doc.RootElement.GetProperty("survival");
				ok = Math.Abs(sv.GetProperty("minHpPct").GetDouble()) < 1e-3
					&& Math.Abs(sv.GetProperty("endHpPct").GetDouble()) < 1e-3
					&& sv.GetProperty("dead").GetBoolean()
					&& sv.GetProperty("deathCount").GetInt32() == 1
					&& Math.Abs(sv.GetProperty("deathTime").GetDouble() - 18.4) < 1e-3;
			}
			catch { ok = false; }
			r.True("survival-json-round-trips-with-death-time", ok);
		}

		// 9. Profile JSON round-trips stats, equips, and escapes quotes/newlines
		{
			var p = new ActorProfile
			{
				Captured = true,
				UnitId = 84,
				Level = 90,
				MaxLevel = 90,
				Rarity = 5,
				Rank = 8,
				ClassId = 12,
				JobName = "賢導\"改\"",
				TribeId = 3,
				AttrId = 2,
				AttrName = "水",
				HitType = 2,
				Position = 2,
				Awaking = true,
				SkillLevel = 10,
				SpecialSkillLevel = 5,
				BaseLife = 12000,
				BasePower = 3500,
				LiveMaxLife = 18000,
				LivePower = 5200,
				LiveCritRate = 45,
				LiveCritDmg = 180,
				LivePenetration = 25,
			};
			p.Equips.Add(new ActorEquipItem
			{
				Id = 501,
				ItemId = "eq_501",
				Name = "深淵の杖\n改",
				Rarity = 5,
				Power = 420,
				MagicDefense = 80
			});
			var sb = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb, p);
			sb.Append('}');
			bool ok = false;
			try
			{
				using var doc = JsonDocument.Parse(sb.ToString());
				var pr = doc.RootElement.GetProperty("profile");
				ok = pr.GetProperty("unitId").GetInt32() == 84
					&& pr.GetProperty("level").GetInt32() == 90
					&& pr.GetProperty("job").GetString() == "賢導\"改\""
					&& pr.GetProperty("live").GetProperty("power").GetInt32() == 5200
					&& pr.GetProperty("equips").GetArrayLength() == 1
					&& pr.GetProperty("equips")[0].GetProperty("name").GetString() == "深淵の杖\n改"
					&& pr.GetProperty("equips")[0].GetProperty("power").GetInt32() == 420;
			}
			catch { ok = false; }
			r.True("profile-json-round-trips-stats-and-equips", ok);
		}

		// 10. readErrors omitted when 0, emitted when > 0
		{
			var clean = new ActorProfile { Captured = true, UnitId = 1 };
			var sb1 = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb1, clean);
			sb1.Append('}');
			var dirty = new ActorProfile { Captured = true, UnitId = 1, ReadErrors = 3 };
			var sb2 = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb2, dirty);
			sb2.Append('}');
			bool ok = false;
			try
			{
				using var d1 = JsonDocument.Parse(sb1.ToString());
				using var d2 = JsonDocument.Parse(sb2.ToString());
				ok = !d1.RootElement.GetProperty("profile").TryGetProperty("readErrors", out _)
					&& d2.RootElement.GetProperty("profile").GetProperty("readErrors").GetInt32() == 3;
			}
			catch { ok = false; }
			r.True("profile-read-errors-emitted-only-when-nonzero", ok);
		}

		// 11. Profile JSON round-trips skill kit & escapes desc quotes/newlines
		{
			var p = new ActorProfile { Captured = true, UnitId = 84 };
			p.Skills.Add(new ActorSkillItem
			{
				Id = 301,
				Type = 2,
				Kind = "奥义",
				Name = "深怪の吐息",
				Level = 3,
				FirstCool = 15.0,
				Cool = 30.0,
				Duration = 10.0,
				Range = 400,
				Stock = 1,
				HasOverCharge = true,
				Desc = "発動時、味方全ての最大耐久+40%\n\"回復\"効果付与"
			});
			var sb = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb, p);
			sb.Append('}');
			bool ok = false;
			try
			{
				using var doc = JsonDocument.Parse(sb.ToString());
				var sk = doc.RootElement.GetProperty("profile").GetProperty("skills")[0];
				ok = sk.GetProperty("id").GetInt32() == 301
					&& sk.GetProperty("kind").GetString() == "奥义"
					&& sk.GetProperty("name").GetString() == "深怪の吐息"
					&& sk.GetProperty("overCharge").GetBoolean()
					&& sk.GetProperty("desc").GetString() == "発動時、味方全ての最大耐久+40%\n\"回復\"効果付与";
			}
			catch { ok = false; }
			r.True("profile-json-round-trips-skill-kit-and-escapes-desc", ok);
		}

		// 12. Empty skill kit is omitted from profile JSON
		{
			var p = new ActorProfile { Captured = true, UnitId = 1 };
			var sb = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb, p);
			sb.Append('}');
			bool ok = false;
			try
			{
				using var doc = JsonDocument.Parse(sb.ToString());
				ok = !doc.RootElement.GetProperty("profile").TryGetProperty("skills", out _);
			}
			catch { ok = false; }
			r.True("profile-omits-skills-when-empty", ok);
		}

		// 13. SkillTimelineWriter emits enemyRows only when non-empty
		{
			var sbEmpty = new StringBuilder();
			SkillTimelineWriter.AppendJson(sbEmpty, null, null, 0, 0, 0, 5, 0, 0, 0.0, null);
			var enemy = new SkillTimelineGroup { Unit = "敵ブラヴァ", Skill = "極精の散奪", Type = 2, Desc = "与ダメ+50%\"敵\"" };
			enemy.Stamps.Add(23.97);
			enemy.StampFold.Add(25.0);
			enemy.Events = 1;
			enemy.Channels.Add("skl");
			var sbWith = new StringBuilder();
			SkillTimelineWriter.AppendJson(sbWith, null, null, 0, 0, 0, 5, 0, 0, 0.0,
				new System.Collections.Generic.List<SkillTimelineGroup> { enemy });
			bool omitOk = false, emitOk = false;
			try
			{
				using var d0 = JsonDocument.Parse(sbEmpty.ToString());
				omitOk = !d0.RootElement.TryGetProperty("enemyRows", out _);
				using var d1 = JsonDocument.Parse(sbWith.ToString());
				var er = d1.RootElement.GetProperty("enemyRows")[0];
				emitOk = er.GetProperty("unit").GetString() == "敵ブラヴァ"
					&& er.GetProperty("skill").GetString() == "極精の散奪"
					&& Math.Abs(er.GetProperty("t")[0].GetDouble() - 23.97) < 1e-3
					&& er.GetProperty("desc").GetString() == "与ダメ+50%\"敵\"";
			}
			catch { omitOk = false; emitOk = false; }
			r.True("skilltimeline-omits-enemy-rows-when-empty", omitOk);
			r.True("skilltimeline-emits-and-escapes-enemy-rows-when-present", emitOk);
		}

		// 14. 1.7.68: liveStart omitted when null, emitted with t and stats when captured
		{
			var pNone = new ActorProfile { Captured = true, UnitId = 81, LiveMaxLife = 1242641, LivePower = 58923 };
			var sb0 = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb0, pNone);
			sb0.Append('}');

			var pWith = new ActorProfile
			{
				Captured = true,
				UnitId = 81,
				LiveMaxLife = 1890976,
				LivePower = 79434,
				LiveStart = new ActorLiveSnapshot
				{
					CapturedAt = 0.53,
					MaxLife = 1242641,
					Power = 58923,
					Defense = 2087,
					MagicDefense = 287,
					AttackSpeed = 200,
					HealingRate = 110,
					EvasionRate = 30,
					CritRateLimit = 50,
					CritDmg = 150,
					SkillChargeSpeed = 1,
					OverSkillChargeSpeed = 1,
				}
			};
			var sb1 = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb1, pWith);
			sb1.Append('}');
			bool omitOk = false, emitOk = false;
			try
			{
				using var d0 = JsonDocument.Parse(sb0.ToString());
				omitOk = !d0.RootElement.GetProperty("profile").TryGetProperty("liveStart", out _);
				using var d1 = JsonDocument.Parse(sb1.ToString());
				var ls = d1.RootElement.GetProperty("profile").GetProperty("liveStart");
				emitOk = Math.Abs(ls.GetProperty("t").GetDouble() - 0.53) < 1e-3
					&& ls.GetProperty("maxLife").GetInt32() == 1242641
					&& ls.GetProperty("power").GetInt32() == 58923
					&& ls.GetProperty("atkSpeed").GetInt32() == 200;
			}
			catch { omitOk = false; emitOk = false; }
			r.True("profile-omits-liveStart-when-null", omitOk);
			r.True("profile-emits-liveStart-with-t-and-stats-when-captured", emitOk);
		}

		// 15. 1.7.70: factionId/factionName omitted when 0/empty, emitted when captured from PlayerData.Faction
		{
			var pNone = new ActorProfile { Captured = true, UnitId = 98, TribeId = 1 };
			var sb0 = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb0, pNone);
			sb0.Append('}');

			var pWith = new ActorProfile { Captured = true, UnitId = 98, TribeId = 1, FactionId = 3, FactionName = "アーカム" };
			var sb1 = new StringBuilder("{\"k\":1");
			ActorProfileWriter.AppendProfile(sb1, pWith);
			sb1.Append('}');

			bool omitOk = false, emitOk = false;
			try
			{
				using var d0 = JsonDocument.Parse(sb0.ToString());
				var pr0 = d0.RootElement.GetProperty("profile");
				omitOk = !pr0.TryGetProperty("factionId", out _) && !pr0.TryGetProperty("factionName", out _);

				using var d1 = JsonDocument.Parse(sb1.ToString());
				var pr1 = d1.RootElement.GetProperty("profile");
				emitOk = pr1.GetProperty("factionId").GetInt32() == 3
					&& pr1.GetProperty("factionName").GetString() == "アーカム";
			}
			catch { omitOk = false; emitOk = false; }
			r.True("profile-omits-faction-when-unset", omitOk);
			r.True("profile-emits-factionId-and-factionName-when-captured", emitOk);
		}
	}
}
