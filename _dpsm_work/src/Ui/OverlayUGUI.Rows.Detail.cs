using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace DpsMeter;

/// <summary>
/// F6 Detail view (输出明细 / 承伤明细) row producer and composition-text helpers,
/// split from OverlayUGUI.Rows.cs to keep per-view UI code manageable.
/// </summary>
public static partial class OverlayUGUI
{
	private static double ParseRatio(string comp1, string comp2)
	{
		double v = ParseRatioOne(comp2);
		if (v > 0) return v;
		return ParseRatioOne(comp1);
	}

	private static double ParseRatioOne(string s)
	{
		try
		{
			if (string.IsNullOrEmpty(s)) return 0;
			int i = s.IndexOf("后段倍率 ×");
			int len = "后段倍率 ×".Length;
			if (i < 0)
			{
				i = s.IndexOf("总倍率 ×");
				len = "总倍率 ×".Length;
			}
			if (i < 0) return 0;
			int st = i + len;
			int e = st;
			while (e < s.Length && (char.IsDigit(s[e]) || s[e] == '.')) e++;
			double v;
			return double.TryParse(s.Substring(st, e - st), out v) ? v : 0;
		}
		catch { return 0; }
	}

	/// <summary>Attribute relation. Wiki: the x2 bonus only applies to OUR attacks vs enemies,
	/// and the old disadvantage penalty (x0.5) has been removed -- so 被克 has no damage cut.</summary>
	private static string ParseRel(string comp2)
	{
		if (string.IsNullOrEmpty(comp2)) return "未标注";
		if (comp2.Contains("克制")) return "克制(×2)";
		if (comp2.Contains("被克")) return "被克(无减伤)";
		return "无克制";
	}

	private static readonly string[] SrcWords = new string[]
	{
		"直接攻击","投射物","毒","火伤","持续伤害","反射","自身反射","吸血","吸收","DOT"
	};

	private static string ParseSrc(string comp2)
	{
		if (string.IsNullOrEmpty(comp2)) return "未标注";
		foreach (var w in SrcWords) if (comp2.Contains(w)) return w;
		return "未标注";
	}

	private static List<KeyValuePair<string, long[]>> SortAgg(Dictionary<string, long[]> d)
	{
		var list = new List<KeyValuePair<string, long[]>>(d);
		list.Sort((a, b) => b.Value[0].CompareTo(a.Value[0]));
		if (list.Count > 6) list.RemoveRange(6, list.Count - 6);
		return list;
	}

	private static bool IsHealLike(BattleEvent e)
	{
		// first-class signal: the game's own hit type says this calc is a heal
		if (e.HealCalc) return true;
		if (e.Source == 8 || e.Source == 9 || e.Source == 12 || e.Source == 13 || e.Source == 15 || e.Source == 16) return true;
		string c = e.Comp;
		if (string.IsNullOrEmpty(c)) return false;
		return c.Contains("直接回复") || c.Contains("直接治疗") || c.Contains("被动回复") || c.Contains("回复反噬") || c.Contains("反转治疗")
			|| c.Contains("不死结束") || c.Contains("复活奴仆") || c.Contains("调试伤害");
	}

	/// <summary>Heals that came back as damage (回復反転): real damage, but self-inflicted.</summary>
	private static bool IsReversal(BattleEvent e)
	{
		if (e.Source == 15) return true;
		return !string.IsNullOrEmpty(e.Comp) && (e.Comp.Contains("回复反噬") || e.Comp.Contains("反转治疗"));
	}

	/// <summary>R103: one entry of the merged 承伤明细 timeline. Only the field matching <see cref="Kind"/> is
	/// set: <see cref="Ev"/> for Dmg/Heal, <see cref="Ch"/> for MaxHp.</summary>
	private struct TimelineItem
	{
		public double T;
		public DetailPerspective.TimelineKind Kind;
		public BattleEvent Ev;
		public HpChange Ch;
	}

	/// <summary>
	/// Add a possibly very long composition line as one or more rows, breaking at "·" / "、" so
	/// nothing is hidden behind the panel edge.
	/// </summary>
	private static void AddWrapped(List<RowDef> rows, string text, Color color, float h, int maxChars)
	{
		if (string.IsNullOrEmpty(text)) return;
		var parts = new List<string>();
		int start = 0;
		for (int i = 0; i < text.Length; i++)
		{
			if (text[i] == '·' || text[i] == '、')
			{
				parts.Add(text.Substring(start, i + 1 - start));
				start = i + 1;
			}
		}
		if (start < text.Length) parts.Add(text.Substring(start));

		var sb = new StringBuilder();
		foreach (var raw in parts)
		{
			string p = raw;
			while (p.Length > maxChars)
			{
				if (sb.Length > 0)
				{
					rows.Add(new RowDef { Text = "      " + sb.ToString().Trim(), Color = color, Height = h });
					sb.Length = 0;
				}
				rows.Add(new RowDef { Text = "      " + p.Substring(0, maxChars).Trim(), Color = color, Height = h });
				p = p.Substring(maxChars);
			}
			if (sb.Length > 0 && sb.Length + p.Length > maxChars)
			{
				rows.Add(new RowDef { Text = "      " + sb.ToString().Trim(), Color = color, Height = h });
				sb.Length = 0;
			}
			sb.Append(p);
		}
		if (sb.Length > 0)
			rows.Add(new RowDef { Text = "      " + sb.ToString().Trim(), Color = color, Height = h });
	}

	private static void AppendDetailViewRows(List<RowDef> rows, BattleSession session, bool inBattle)
	{
		// R85: which side of each event this page reads -- 输出明细 (what our units DEALT, the original
		// page) or 承伤明细 (what our units TOOK). F2 flips it (see OverlayUGUI.ActF2).
		bool taken = _detailTaken;
		string pageTitle = DetailPerspective.PageTitle(taken);
		int filterStep = _filterStep;
		_filterStep = 0;
		var ds = inBattle ? session : (Aggregator.History.Count > 0 ? SessionForView() : null);
		if (ds == null)
		{
			rows.Add(new RowDef { Text = pageTitle + "  暂无战斗数据", Color = HeaderColor, Height = 20f });
			return;
		}
		AppendBattleRefRow(rows, ds.Ref, ds.QuestId, "本场 ");
		var names = new List<string>();
		var disp = new Dictionary<string, string>();
		var keyName = new Dictionary<string, string>();
		var keyTeam = new Dictionary<string, int>();
		var totals = new Dictionary<string, long>();
		var counts = new Dictionary<string, int>();
		var keyShield = new Dictionary<string, int>();
		foreach (var a in ds.OrderedActors)
		{
			if (!CharacterInfo.IsAllyTeam(a.Team)) continue;
			if (a.Kind == "C") continue;
			if (string.IsNullOrEmpty(a.Name)) continue;
			string key = a.Name + "#" + (int)a.Team;
			if (!totals.ContainsKey(key))
			{
				names.Add(key);
				totals[key] = 0L;
				counts[key] = 0;
				keyShield[key] = ShieldAbsorbCount(a.Key);
				disp[key] = Aclabel(a);
				keyName[key] = a.Name;
				keyTeam[key] = (int)a.Team;
			}
		}
		foreach (var e in ds.Events)
		{
			if (e.Type != "dmg" || IsHealLike(e)) continue;
			string nm; int tm;
			if (taken)
			{
				if (string.IsNullOrEmpty(e.Victim) || e.Victim == "?") continue;
				nm = e.Victim; tm = (e.VictimTeam == 0) ? 1 : e.VictimTeam;
			}
			else
			{
				if (e.Attacker == "?") continue;
				nm = e.Attacker; tm = (e.AttackerTeam == 0) ? 1 : e.AttackerTeam;
			}
			if (tm != 1) continue;
			string key = nm + "#" + tm;
			if (!totals.ContainsKey(key)) { names.Add(key); totals[key] = 0L; counts[key] = 0; keyShield[key] = 0; disp[key] = nm; keyName[key] = nm; keyTeam[key] = tm; }
		}
		foreach (var e in ds.Events)
		{
			if (e.Type != "dmg" || IsHealLike(e)) continue;
			string key = taken
				? (e.Victim + "#" + ((e.VictimTeam == 0) ? 1 : e.VictimTeam))
				: (e.Attacker + "#" + ((e.AttackerTeam == 0) ? 1 : e.AttackerTeam));
			if (!totals.ContainsKey(key)) continue;
			totals[key] += e.Amount;
			counts[key]++;
		}
		for (int i = names.Count - 1; i >= 0; i--)
		{
			string drop = names[i];
			if (DetailPerspective.Listable(taken, counts[drop], keyShield[drop])) continue;
			names.RemoveAt(i);
			totals.Remove(drop);
			counts.Remove(drop);
			keyShield.Remove(drop);
			disp.Remove(drop);
			keyName.Remove(drop);
			keyTeam.Remove(drop);
		}
		if (names.Count == 0)
		{
			rows.Add(new RowDef { Text = pageTitle + (taken ? "  本场没有受击事件" : "  本场没有可归属的伤害事件"), Color = HeaderColor, Height = 20f });
			return;
		}
		names.Sort((a, b) => totals[b].CompareTo(totals[a]));
		int whoIdx = string.IsNullOrEmpty(_detailWhoKey) ? -1 : names.IndexOf(_detailWhoKey);
		if (whoIdx < 0)
		{
			if (_detailIdx < 0) _detailIdx = names.Count - 1;
			if (_detailIdx >= names.Count) _detailIdx = 0;
			whoIdx = _detailIdx;
		}
		_detailIdx = whoIdx;
		_detailWhoKey = names[whoIdx];
		string whoKey = names[whoIdx];
		string who = disp[whoKey];
		string whoName = keyName[whoKey];
		int whoTeam = keyTeam[whoKey];

		ShieldTrace shield = null;
		HpTrace hpTrace = null;
		{
			ActorStats whoActor = FindActor(ds, whoName, whoTeam);
			if (taken && (Plugin.CfgShowShield == null || Plugin.CfgShowShield.Value) && whoActor != null)
				ShieldTraceRegistry.TryGet(whoActor.Key, out shield);
			if (DetailPerspective.TimelineShowsExtras(taken) && whoActor != null)
				HpTraceRegistry.TryGet(whoActor.Key, out hpTrace);
		}

		var vKeys = new List<string>();
		var vDisp = new Dictionary<string, string>();
		var vTotals = new Dictionary<string, long>();
		var vCounts = new Dictionary<string, int>();
		vKeys.Add("");
		foreach (var e in ds.Events)
		{
			if (!DetailPerspective.SubjectMatches(e, whoName, whoTeam, taken)) continue;
			if (IsHealLike(e)) continue;
			string vk = DetailPerspective.CounterpartyKey(e, taken);
			if (!vTotals.ContainsKey(vk))
			{
				vKeys.Add(vk);
				vTotals[vk] = 0L;
				vCounts[vk] = 0;
				vDisp[vk] = taken ? DetailPerspective.SourceName(e) : e.Victim;
			}
			vTotals[vk] += e.Amount;
			vCounts[vk]++;
		}
		var rest = vKeys.GetRange(1, vKeys.Count - 1);
		rest.Sort((a, b) => vTotals[b].CompareTo(vTotals[a]));
		vKeys.RemoveRange(1, vKeys.Count - 1);
		vKeys.AddRange(rest);
		long allTotal = 0L; int allCount = 0;
		foreach (var kv in vTotals) { allTotal += kv.Value; allCount += vCounts[kv.Key]; }
		vDisp[""] = taken ? "全部来源" : "全部目标";
		vTotals[""] = allTotal;
		vCounts[""] = allCount;
		if (filterStep != 0)
		{
			int cur = vKeys.IndexOf(_victimFilter);
			if (cur < 0) cur = 0;
			int next = cur + filterStep;
			if (next < 0) next = vKeys.Count - 1;
			if (next >= vKeys.Count) next = 0;
			_victimFilter = vKeys[next];
			_detailPage = 0;
		}
		if (!string.IsNullOrEmpty(_victimFilter) && !vKeys.Contains(_victimFilter))
			_victimFilter = "";
		bool filtered = !string.IsNullOrEmpty(_victimFilter);
		string filtName = filtered ? vDisp[_victimFilter] : "";

		var relAgg = new Dictionary<string, long[]>();
		var relCnt = new Dictionary<string, int>();
		var srcAgg = new Dictionary<string, long[]>();
		var srcCnt = new Dictionary<string, int>();
		double ratioSum = 0; int ratioN = 0; int noComp = 0;
		int reverseN = 0; long reverseSum = 0;
		int friendlyN = 0; long friendlySum = 0;
		int overflowN = 0; long overflowSum = 0;
		int inflictN = 0;
		int foreignN = 0;
		var inflictAgg = new Dictionary<string, int>();
		foreach (var e in ds.Events)
		{
			if (!DetailPerspective.SubjectMatches(e, whoName, whoTeam, taken)) continue;
			if (!DetailPerspective.CounterpartyMatches(e, _victimFilter, taken)) continue;
			if (e.Nominal > e.Amount) { overflowN++; overflowSum += e.Nominal - e.Amount; }
			string stt = StatusDeltaProbe.Tag(e);
			if (stt.Length > 0)
			{
				bool own = StatusDeltaProbe.IsOwnInfliction(e);
				if (own) inflictN++; else foreignN++;
				string aggKey = own ? stt : (stt + " ← " + StatusDeltaProbe.Appliers(e));
				foreach (string nm in stt.Split('、'))
				{
					if (nm.Length == 0) continue;
					inflictAgg.TryGetValue(aggKey, out var c0);
					inflictAgg[aggKey] = c0 + 1;
				}
			}
			if (IsReversal(e)) { reverseN++; reverseSum += e.Amount; continue; }
			if (e.Friendly) { friendlyN++; friendlySum += e.Amount; continue; }
			if (IsHealLike(e)) continue;
			if (string.IsNullOrEmpty(e.Comp)) { noComp++; continue; }
			double r = ParseRatio(e.Comp, e.Comp2);
			if (r > 0) { ratioSum += r; ratioN++; }
			string rel = ParseRel(e.Comp2);
			string src = ParseSrc(e.Comp2);
			if (!relAgg.ContainsKey(rel)) { relAgg[rel] = new long[1]; relCnt[rel] = 0; }
			relAgg[rel][0] += e.Amount; relCnt[rel]++;
			if (!srcAgg.ContainsKey(src)) { srcAgg[src] = new long[1]; srcCnt[src] = 0; }
			srcAgg[src][0] += e.Amount; srcCnt[src]++;
		}
		string sumScope = filtered ? ("筛选:" + filtName) : "全场";
		string sumCount = filtered
			? (vCounts[_victimFilter].ToString() + " 条 / " + vTotals[_victimFilter].ToString("N0"))
			: (counts[whoKey].ToString() + " 条 / " + totals[whoKey].ToString("N0"));
		rows.Add(new RowDef
		{
			Text = $"汇总({sumScope}):{sumCount} {DetailPerspective.AmountWord(taken)}   平均后段倍率 {(ratioN > 0 ? "×" + (ratioSum / ratioN).ToString("F3") : "无")}   未匹配构成 {noComp} 条"
				+ (reverseN > 0 ? $"   回复反噬 {reverseN} 条/{reverseSum:N0}" : "")
				+ (friendlyN > 0 ? $"   自伤/反噬 {friendlyN} 条/{friendlySum:N0}"
					+ (Plugin.CfgFilterFriendlyFire != null && Plugin.CfgFilterFriendlyFire.Value ? "(已剔除)" : "(已含在伤害内;游戏自身也计入)") : "")
				+ (overflowN > 0 ? $"   超出剩余耐久 {overflowN} 条/{overflowSum:N0}(非吸收:命中值超出目标剩余耐久的部分;未入耐久,游戏自身统计按 本场游戏口径 = 伤害 + 该值 计入)" : "")
				+ (inflictN > 0 ? $"   本条附加异常状态 {inflictN} 条" : "")
				+ (foreignN > 0 ? $"   他方施加(本行仅承载) {foreignN} 条" : ""),
			Color = HeaderColor, Height = 18f
		});
		rows.Add(new RowDef
		{
			Text = "官方公式:(攻击力×技能系数 − 防御×防御补正×贯通补正) × 后段倍率   后段倍率 = 与/被伤害补正 × 会心伤害 × 属性(×2)   游戏未单独暴露其数值,无法再拆分   注:行内的「系数(推算)」= 计算威力÷攻击力,召喚攻击时两者口径可能不同,会标注",
			Color = DimColor, Height = 14f
		});
		foreach (var kv in SortAgg(relAgg))
			rows.Add(new RowDef { Text = $"  属性关系 {kv.Key}: {relCnt[kv.Key]} 条   {kv.Value[0]:N0}", Color = NeutralColor, Height = 16f });
		foreach (var kv in SortAgg(srcAgg))
			rows.Add(new RowDef { Text = $"  来源 {kv.Key}: {srcCnt[kv.Key]} 条   {kv.Value[0]:N0}", Color = NeutralColor, Height = 16f });
		if (inflictAgg.Count > 0)
		{
			var stList = new List<KeyValuePair<string, int>>(inflictAgg);
			stList.Sort((x, y) => y.Value.CompareTo(x.Value));
			var stb = new StringBuilder("  异常状态来源:");
			foreach (var kv in stList) stb.Append(' ').Append(kv.Key).Append('×').Append(kv.Value);
			AddWrapped(rows, stb.ToString(), StatusColor, 16f, 118);
		}
		if (Plugin.CfgAbilityRoster == null || Plugin.CfgAbilityRoster.Value)
			AppendRosterRows(rows, FindActor(ds, keyName[whoKey], keyTeam[whoKey]));

		List<TimelineItem> merged = new List<TimelineItem>();
		foreach (var e in ds.Events)
		{
			if (e.Type == "dmg" && !IsHealLike(e))
			{
				if (!DetailPerspective.SubjectMatches(e, whoName, whoTeam, taken)) continue;
				if (!DetailPerspective.CounterpartyMatches(e, _victimFilter, taken)) continue;
				merged.Add(new TimelineItem { T = e.T, Kind = DetailPerspective.TimelineKind.Dmg, Ev = e });
			}
			else if (e.Type == "heal" && DetailPerspective.TimelineShowsExtras(taken))
			{
				if (e.Victim != whoName) continue;
				if (e.VictimTeam != 0 && e.VictimTeam != whoTeam) continue;
				merged.Add(new TimelineItem { T = e.T, Kind = DetailPerspective.TimelineKind.Heal, Ev = e });
			}
		}
		if (DetailPerspective.TimelineShowsExtras(taken) && hpTrace != null)
		{
			var chs = hpTrace.Changes;
			for (int i = 0; i < chs.Count; i++)
				merged.Add(new TimelineItem { T = chs[i].T, Kind = DetailPerspective.TimelineKind.MaxHp, Ch = chs[i] });
		}
		merged.Sort((a, b) => a.T != b.T ? a.T.CompareTo(b.T) : ((int)a.Kind).CompareTo((int)b.Kind));
		double maxT = 0.0;
		for (int i = 0; i < merged.Count; i++) if (merged[i].T > maxT) maxT = merged[i].T;
		int listTotal = merged.Count;
		int pages = (int)(maxT / DetailPageSeconds) + 1;
		if (pages < 1) pages = 1;
		if (_detailPage < 0) _detailPage = 0;
		if (_detailPage >= pages) _detailPage = pages - 1;
		double pageLo = _detailPage * DetailPageSeconds;
		double pageHi = pageLo + DetailPageSeconds;
		int pageN = 0;
		for (int i = 0; i < merged.Count; i++) if (merged[i].T >= pageLo && merged[i].T < pageHi) pageN++;

		var selSb = new StringBuilder();
		selSb.Append(DetailPerspective.FilterWord(taken) + "筛选(F7 下一个 / Shift+F7 上一个):");
		int selShown = 0;
		foreach (var vk in vKeys)
		{
			if (selShown++ >= 12) { selSb.Append(" …"); break; }
			bool on = (vk == _victimFilter);
			selSb.Append(on ? " 【" : "  ").Append(vDisp[vk]).Append(on ? "】" : "")
				.Append('(').Append(vCounts[vk]).Append(')');
		}
		if (vKeys.Count > 12) selSb.Append($"  共 {vKeys.Count} 个目标(F7 逐个切换)");
		AddWrapped(rows, selSb.ToString(), filtered ? HeaderColor : DimColor, 16f, 118);
		rows.Add(new RowDef
		{
			Text = DetailPerspective.TimelineHeader(taken),
			Color = DimColor, Height = 16f
		});
		List<HotkeySeg> detailKeys = HotkeyBarText.Detail(taken);
		rows.Add(new RowDef { Text = HotkeyBarText.Line(detailKeys), Segments = detailKeys, Color = HeaderColor, Height = 16f });
		_pinLine = $"{pageTitle} {_detailIdx + 1}/{names.Count} {who} · {"总" + DetailPerspective.AmountWord(taken)} {totals[whoKey]:N0} / {counts[whoKey]} 条"
			+ (ds.Ref == null ? " · 无编号(legacy)" : " · " + ds.Ref.ShortTag)
			+ (filtered ? $" · 筛选→{filtName} {vTotals[_victimFilter]:N0}/{vCounts[_victimFilter]} 条" : "")
			+ $" · 第 {_detailPage + 1}/{pages} 页({pageLo:F0}~{pageHi:F0} 秒)本页 {pageN} 条 / 列表 {listTotal} 条"
			+ (shield != null ? DetailPerspective.ShieldSummary(shield.EverActive, shield.Peak, shield.LastActive, shield.LastLife, shield.AbsorbedTotal) : "");
		if (pageN == 0)
			rows.Add(new RowDef
			{
				Text = filtered
					? $"  (这一页没有 {filtName} 的伤害记录;按 → 看后 20 秒,或按 F7 换目标/回到全部)"
					: "  (这一页没有伤害记录,按 → 看后 20 秒)",
				Color = WarnColor, Height = 16f
			});
		int shown = 0;
		for (int ti = 0; ti < merged.Count; ti++)
		{
			TimelineItem it = merged[ti];
			if (it.T < pageLo || it.T >= pageHi) continue;
			shown++;
			if (it.Kind == DetailPerspective.TimelineKind.MaxHp)
			{
				rows.Add(new RowDef
				{
					Text = DetailPerspective.MaxHpLine(shown, BattleTime.Hit(it.T), it.Ch.OldMax, it.Ch.NewMax),
					Color = NeutralColor, Height = 16f
				});
				continue;
			}
			if (it.Kind == DetailPerspective.TimelineKind.Heal)
			{
				BattleEvent he = it.Ev;
				rows.Add(new RowDef
				{
					Text = DetailPerspective.HealLine(shown, BattleTime.Hit(he.T), he.Attacker, he.Amount,
						string.IsNullOrEmpty(he.Attacker) || he.Attacker == "?"),
					Color = HealColor, Height = 16f
				});
				continue;
			}
			BattleEvent e = it.Ev;
			string stTag = StatusDeltaProbe.Tag(e);
			bool stOwn = StatusDeltaProbe.IsOwnInfliction(e);
			string stApp = StatusDeltaProbe.Appliers(e);
			rows.Add(new RowDef
			{
				Text = taken
					? $"{shown}. {BattleTime.Hit(e.T)} ← {DetailPerspective.SourceName(e)}   {DetailPerspective.AmountWord(true)} {e.Amount:N0}"
						+ (shield != null ? DetailPerspective.ShieldSuffix(shield.LifeAt(e.T)) : "")
						+ (e.Friendly ? "   [自伤/反噬]" : "")
						+ (string.IsNullOrEmpty(e.Triggers) ? "" : "   素质发动:" + e.Triggers)
						+ (stTag.Length == 0 ? ""
							: "   受异常:" + stTag + (stApp.Length > 0 ? " (施加者 " + stApp + ")" : " (施加者未知)"))
					: $"{shown}. {BattleTime.Hit(e.T)} → {e.Victim}   伤害 {e.Amount:N0}"
						+ (e.Friendly ? "   [自伤/反噬]" : "")
						+ (string.IsNullOrEmpty(e.Triggers) ? "" : "   素质发动:" + e.Triggers)
						+ (stTag.Length == 0 ? ""
							: (stOwn ? "   附加:" + stTag
								: "   目标被挂:" + stTag + (stApp.Length > 0 ? " (施加者 " + stApp + ")" : " (施加者未知)"))),
				Color = e.Friendly ? WarnColor : (stTag.Length == 0 ? NeutralColor : (stOwn ? StatusColor : DimColor)),
				Height = 16f
			});
			if (!string.IsNullOrEmpty(e.StatusDelta))
				rows.Add(new RowDef { Text = "      " + e.StatusDelta, Color = StatusColor, Height = 14f });
			AddWrapped(rows, e.Comp, DimColor, 14f, 118);
			AddWrapped(rows, e.Comp2, NeutralColor, 14f, 118);
			AddWrapped(rows, e.Comp3, WarnColor, 14f, 118);
			AddWrapped(rows, e.Comp4, StatusColor, 14f, 118);
			if (string.IsNullOrEmpty(e.Comp) && string.IsNullOrEmpty(e.Comp2))
				rows.Add(new RowDef
				{
					Text = "      (无结算对象:该伤害未经 DamageCalculater,来源:"
						+ (e.Source != 0 ? CompositionProbe.SrcName(e.Source) : "未知(毒/DOT/反射/使魔 等路径)")
						+ " · 归属:" + (string.IsNullOrEmpty(e.Attr) ? "?" : e.Attr) + ")",
					Color = DimColor, Height = 14f
				});
		}
		if (taken && shield != null
			&& DetailPerspective.ShieldBlockVisible(shield.Grants.Count, shield.Absorbs.Count))
		{
			List<DetailPerspective.ShieldRow> timeline =
				DetailPerspective.ShieldRows(shield.Grants, shield.Absorbs, shield.Unreadable == 0);
			rows.Add(new RowDef
			{
				Text = DetailPerspective.ShieldBlockTitle(shield.Grants.Count, shield.Absorbs.Count, shield.AbsorbedTotal),
				Color = HeaderColor, Height = 16f
			});
			int shieldShown = 0;
			int shieldLimit = DetailPerspective.AbsorbRowsToShow(timeline.Count);
			for (int i = 0; i < timeline.Count; i++)
			{
				if (shieldShown >= shieldLimit)
				{
					rows.Add(new RowDef { Text = DetailPerspective.AbsorbTailRow(shieldShown, timeline.Count), Color = DimColor, Height = 16f });
					break;
				}
				DetailPerspective.ShieldRow srow = timeline[i];
				shieldShown++;
				if (srow.IsGrant)
					rows.Add(new RowDef
					{
						Text = DetailPerspective.ShieldGrantLine(shieldShown, BattleTime.Hit(srow.T), srow.Life, srow.IdleSeconds),
						Color = NeutralColor, Height = 16f
					});
				else
					rows.Add(new RowDef
					{
						Text = DetailPerspective.AbsorbLine(shieldShown, BattleTime.Hit(srow.T), srow.Amount, srow.Ended,
							srow.Ended ? (int?)null : shield.LifeAt(srow.T)),
						Color = DimColor, Height = 16f
					});
			}
		}
		if (listTotal == 0)
			rows.Add(new RowDef
			{
				Text = taken
					? DetailPerspective.NoTakenLine(shield != null && shield.Absorbs.Count > 0,
						shield != null ? shield.Absorbs.Count : 0,
						shield != null ? shield.Grants.Count : 0)
					: "(该角色本场没有伤害事件)",
				Color = WarnColor, Height = 16f
			});
	}

	/// <summary>Locate the ActorStats behind a (name, team) row key.</summary>
	private static ActorStats FindActor(BattleSession s, string name, int team)
	{
		try
		{
			if (s == null || name == null) return null;
			foreach (var a in s.OrderedActors)
			{
				if (a == null) continue;
				if ((int)a.Team != team) continue;
				if (string.Equals(a.Name, name, StringComparison.Ordinal)) return a;
			}
		}
		catch { }
		return null;
	}

	private static int ShieldAbsorbCount(int actorKey)
	{
		try
		{
			ShieldTrace trace;
			if (!ShieldTraceRegistry.TryGet(actorKey, out trace) || trace == null) return 0;
			return trace.Absorbs.Count;
		}
		catch { return 0; }
	}

	private static void AppendRosterRows(List<RowDef> rows, ActorStats a)
	{
		try
		{
			if (a == null) return;
			var roster = a.Roster;
			if (roster == null || roster.Count == 0) return;
			rows.Add(new RowDef
			{
				Text = "── 能力出处(游戏侧读取)──  " + AbilityRoster.Brief(roster),
				Color = HeaderColor, Height = 16f
			});
			int shown = 0;
			foreach (var r in roster)
			{
				if (shown >= 12)
				{
					rows.Add(new RowDef { Text = "  …另有 " + (roster.Count - shown) + " 条未显示", Color = DimColor, Height = 14f });
					break;
				}
				var tb = new StringBuilder();
				foreach (var t in r.Talents)
				{
					if (t.Type == 0 && t.P0 == 0) continue;
					if (tb.Length > 0) tb.Append(", ");
					tb.Append(AbilityRoster.TypeLabel(t.Type));
					if (t.P0 != 0)
					{
						tb.Append('(').Append(t.P0);
						if (t.P1 != 0) tb.Append('/').Append(t.P1);
						tb.Append(')');
					}
					if (!string.IsNullOrEmpty(t.Cond)) tb.Append('[').Append(t.Cond).Append(']');
				}
				string line = "  " + AbilityRoster.SlotLabel(r.Slot) + " #" + r.Id
					+ (r.Level > 1 ? " Lv" + r.Level : "") + " " + r.Name
					+ (r.Origin == 0 ? "(出处未知)" : "");
				AddWrapped(rows, line + (tb.Length > 0 ? "  → " + tb : ""), NeutralColor, 14f, 118);
				shown++;
			}
			var tbl = a.TalentTable;
			if (tbl == null || tbl.Count == 0) return;
			rows.Add(new RowDef { Text = "── 素质/词条发动(游戏计数)──", Color = HeaderColor, Height = 16f });
			int n = 0;
			foreach (var u in tbl)
			{
				if (n >= 14)
				{
					rows.Add(new RowDef { Text = "  …另有 " + (tbl.Count - n) + " 条", Color = DimColor, Height = 14f });
					break;
				}
				rows.Add(new RowDef
				{
					Text = "  " + AbilityRoster.SlotLabel(u.Slot) + " " + AbilityRoster.TypeLabel(u.Type)
						+ (u.P0 != 0 ? "(" + u.P0 + ")" : "")
						+ "   本场发动 " + (u.Agg != 0 ? u.Agg : u.Prop) + " 次(逐击观测 " + u.Delta + ")"
						+ (u.Ability.Length > 0 ? "   [" + u.Ability + "]" : ""),
					Color = NeutralColor, Height = 14f
				});
				n++;
			}
		}
		catch { }
	}
}
