using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
using Il2CppInterop.Runtime.InteropTypes.Arrays;
using UnityEngine;
using UnityEngine.UI;

namespace DpsMeter;

/// <summary>
/// Row production: turns a BattleSession / BattleSummary into the list of rows the panel draws.
///
/// This is the file to extend for a new row or a new column: add a RowDef in the right producer and
/// the pool/layout in OverlayUGUI.Pool.cs will place it.
/// </summary>
public static partial class OverlayUGUI
{
	// ------------------------------------------------------------------ refresh

	private class RowDef
	{
		public string Text;
		public Color Color;
		public float Height;
		/// <summary>0 = text row, 1 = party chart, 2 = enemy chart.</summary>
		public short ChartSlot;
		/// <summary>1.7.6: null = the default UI font. Set to the monospaced font by the 总贡献 table,
		/// whose column padding is only exact on a 1:2 grid (see OverlayUGUI.Pool.GetMonoFont).</summary>
		public Font Font;
		/// <summary>R56: this row is the battle-reference line; a click on it copies <see cref="CopyText"/>.
		/// The payload is built by the producer, which is the only place that knows WHICH battle this page
		/// is describing.</summary>
		public bool Copyable;
		public string CopyText;
		/// <summary>R82: a hotkey bar is rendered as one Text PER ENTRY, because uGUI has no inline markup
		/// and a click target has to be a substring of the line. Text is still set to the whole line (the
		/// concatenation of these segments) -- that is what the behavior suite pins, and it is what a
		/// non-segmented consumer of this row would print.</summary>
		public List<HotkeySeg> Segments;
	}

	/// <summary>1.7.6: the row decides its own font. Without the else branch a row reused from the
	/// contribution page would keep the monospaced font on the roster page. Shared by plain rows and by
	/// the per-entry Texts of a hotkey bar (R82), so the two can never disagree.</summary>
	private static void ApplyRowFont(Text t, RowDef r)
	{
		Font want = GameRef.IsNull(r.Font) ? GetFont() : r.Font;
		if (!GameRef.IsNull(want) && !GameRef.Same(t.font, want))
		{
			t.font = want;
			try { t.material = want.material; } catch { }
		}
	}

	/// <summary>R82: the drawn width of one hotkey-bar entry. The pooled Texts run with
	/// HorizontalWrapMode.Overflow, so preferredWidth is the whole line; when the font is not resolved
	/// yet (first frame after a scene change) the pure estimator keeps the entries from overlapping.
	/// A wrong width can only shift entries, never hide them -- but it WOULD misplace the click targets,
	/// which is why the estimate is only a fallback.</summary>
	private static float SegmentWidth(Text t, string text, int fontSize)
	{
		try
		{
			float w = t.preferredWidth;
			if (w > 1f) return w;
		}
		catch { }
		return HotkeyBarText.EstimateWidth(text, fontSize);
	}

	private static void Refresh()
	{
		List<RowDef> rows = BuildRows();

		// count how many are real text rows (charts don't consume a text object); a segmented hotkey bar
		// consumes one per entry (R82)
		int textCount = 0;
		foreach (var r in rows)
		{
			if (r.ChartSlot != 0) continue;
			textCount += (r.Segments != null && r.Segments.Count > 0) ? r.Segments.Count : 1;
		}
		EnsurePool(textCount);

		// (re)assign font to rows whenever it (re)becomes available
		Font f = GetFont();
		if (!GameRef.IsNull(f) && !GameRef.Same(f, _assignedFont))
		{
			_assignedFont = f;
			foreach (var t in _rowTexts)
			{
				t.font = f;
				try { t.material = f.material; } catch { }
			}
		}

		// deterministic rebuild: nothing is kept "active" from a previous frame
		foreach (var t in _rowTexts) if (t.gameObject.activeSelf) t.gameObject.SetActive(false);
		if (_chartImage.gameObject.activeSelf) _chartImage.gameObject.SetActive(false);
		if (_chartImageB.gameObject.activeSelf) _chartImageB.gameObject.SetActive(false);
		if (_chartImageC.gameObject.activeSelf) _chartImageC.gameObject.SetActive(false);

		bool chartA = false, chartB = false, chartC = false;
		int ti = 0;
		foreach (var r in rows)
		{
			if (r.ChartSlot == 1) { chartA = true; continue; }
			if (r.ChartSlot == 2) { chartB = true; continue; }
			if (r.ChartSlot == 3) { chartC = true; continue; }
			if (ti < _rowTexts.Count)
			{
				if (r.Segments != null && r.Segments.Count > 0)
				{
					// R82: one Text per entry of a hotkey bar, each with its own string/colour/font.
					for (int s = 0; s < r.Segments.Count && ti < _rowTexts.Count; s++)
					{
						Text ts = _rowTexts[ti];
						ts.gameObject.SetActive(true);
						ts.text = r.Segments[s].Text;
						ts.color = r.Color;
						ApplyRowFont(ts, r);
						ti++;
					}
				}
				else
				{
					Text t = _rowTexts[ti];
					t.gameObject.SetActive(true);
					t.text = r.Text;
					t.color = r.Color;
					ApplyRowFont(t, r);
					ti++;
				}
			}
		}

		if (chartA) { _chartImage.gameObject.SetActive(true); _chartImage.texture = OverlayChart.PartyTexture; }
		if (chartB) { _chartImageB.gameObject.SetActive(true); _chartImageB.texture = OverlayChart.TakenTexture; }
		if (chartC) { _chartImageC.gameObject.SetActive(true); _chartImageC.texture = OverlayChart.EnemyTexture; }

		LayoutCharts(rows, textCount);
	}

	private static void LayoutCharts(List<RowDef> rows, int textCount)
	{
		float pad = 8f;
		_panelW = View == ViewMode.Detail
			? Mathf.Min((float)Screen.width - 40f, 1400f)   // detail lines are long: widen the panel
			: (View == ViewMode.Contribution || View == ViewMode.Taken
				// R79: the 受击来源拆分 page is a column table too (80 columns of T1 row, and its
				// per-dimension lines reach ~86), so it shares the contribution table's wide panel.
				? Mathf.Min((float)Screen.width - 40f, 880f)   // the contribution table needs its columns (94 with 自伤)
				// R66: the 技能时间表 is a column table too -- one line per (unit, skill) with up to
				// SkillTimelinePolicy.MaxStamps timestamps. R69: SkillTimelineText.LineWidth is 129 display
				// columns (the tail grew by 8 to carry `试N`); at fontSize 14 a column is ~7.44 px, so the
				// panel has to be ~960 px or the longest rows overhang their own background.
				: (View == ViewMode.Timeline
					? Mathf.Min((float)Screen.width - 40f, 960f)
					: Mathf.Min((float)Screen.width - 20f, 560f)));

		// R56: the copy target is rebuilt with the layout, so switching pages or battles cannot leave a
		// click pointing at the previous page's id.
		_copyRefRt = null;
		_copyRefPayload = null;
		// R82: same for the hotkey bar's click targets -- they are rebuilt with every layout, so a click
		// can never fire an entry that belongs to the page that was on screen a moment ago.
		_hotkeyHits.Clear();
		// R56: the copy target is rebuilt with the layout, so switching pages or battles cannot leave a
		// click pointing at the previous page's id.
		_copyRefRt = null;
		_copyRefPayload = null;
		float totalContent = 0f;
		for (int i = 0; i < rows.Count; i++) totalContent += rows[i].Height;
		_contentH = totalContent;

		// The pinned bar takes its height from the top of the panel, so the scrollable area shrinks by
		// the same amount and the row geometry stays untouched.
		float pinH = (View == ViewMode.Detail && !string.IsNullOrEmpty(_pinLine)) ? PinBarH : 0f;

		float maxPanelH = (float)Screen.height - 8f;
		float panelH = Mathf.Clamp(totalContent + pinH, 40f, maxPanelH);
		_viewH = Mathf.Max(20f, panelH - pad - pinH);
		_scrollable = _contentH > _viewH + 1f;

		_panelRt.sizeDelta = new Vector2(_panelW, panelH);
		_viewportRt.offsetMin = new Vector2(pad, pad);
		_viewportRt.offsetMax = new Vector2(-pad, -(pad + pinH));
		_contentRt.sizeDelta = new Vector2(_panelW - 2 * pad, _contentH);
		LayoutPinBar(pad, pinH);

		float y = 0f;
		int textIdx = 0;
		for (int i = 0; i < rows.Count; i++)
		{
			RowDef r = rows[i];
			float h = r.Height;
			if (r.ChartSlot == 1)
			{
				LayoutChart(_chartRt, _chartImage, OverlayChart.PartyTexture, y, h);
			}
			else if (r.ChartSlot == 2)
			{
				LayoutChart(_chartRtB, _chartImageB, OverlayChart.TakenTexture, y, h);
			}
			else if (r.ChartSlot == 3)
			{
				LayoutChart(_chartRtC, _chartImageC, OverlayChart.EnemyTexture, y, h);
			}
			else if (textIdx < _rowTexts.Count)
			{
				if (r.Segments != null && r.Segments.Count > 0)
				{
					// R82: lay the entries of a hotkey bar out left to right (each in its own pooled Text)
					// and record a click target for every clickable one. The width comes from the font's
					// own measurement, with a pure estimate as the first-frame fallback (see SegmentWidth).
					float x = 4f;
					for (int s = 0; s < r.Segments.Count && textIdx < _rowTexts.Count; s++)
					{
						HotkeySeg seg = r.Segments[s];
						RectTransform srt = _rowRts[textIdx];
						Text st = _rowTexts[textIdx];
						int segSize = h >= 20f ? 14 : 12;
						st.fontSize = segSize;
						float w = SegmentWidth(st, seg.Text, segSize) + HotkeyBarText.Pad;
						srt.anchorMin = new Vector2(0f, 1f);
						srt.anchorMax = new Vector2(0f, 1f);
						srt.pivot = new Vector2(0f, 1f);
						srt.anchoredPosition = new Vector2(x, -y - 1f);
						srt.sizeDelta = new Vector2(w, h);
						if (seg.Clickable)
							_hotkeyHits.Add(new HotkeyHit
							{
								Rt = srt, Text = st, Base = r.Color, Action = seg.Action, Arg = seg.Arg,
							});
						x += w;
						if (s + 1 < r.Segments.Count) x += HotkeyBarText.Gap;
						textIdx++;
					}
				}
				else
				{
					RectTransform rt = _rowRts[textIdx];
					if (r.Copyable) { _copyRefRt = rt; _copyRefPayload = r.CopyText; }
					rt.anchorMin = new Vector2(0f, 1f);
					rt.anchorMax = new Vector2(0f, 1f);
					rt.pivot = new Vector2(0f, 1f);
					rt.anchoredPosition = new Vector2(4f, -y - 1f);
					rt.sizeDelta = new Vector2(_contentRt.sizeDelta.x - 8f, h);
					Text t = _rowTexts[textIdx];
					t.fontSize = h >= 20f ? 14 : 12;
					textIdx++;
				}
			}
			y += h;
		}
		HandleScroll(); // enforce clamp after content sizing
	}

	/// <summary>
	/// The composite multiplier lives in the SECOND composition line, while the first line holds
	/// the power chain; the old code only ever looked at the first line, so the average multiplier
	/// silently stayed "无". Both are checked now, and the pre-rename label is still accepted.
	/// </summary>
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
	///
	/// A single segment can itself exceed the row budget (long ability names/conditions), so segments
	/// are hard-split as a last resort -- previously such a segment was emitted whole and simply ran
	/// off the panel, which is what "this line is cut off" looked like.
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

		var sb = new System.Text.StringBuilder();
		foreach (var raw in parts)
		{
			string p = raw;
			// hard-split any single segment that cannot fit on its own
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

	// R85: the detail page's two "which end of the event" verdicts (subject + counterparty) and the words
	// that name them live in Ui/DetailPerspective.cs -- pure, so the behaviour suite executes them. The
	// filter itself is UI state and stays here; only the key/matcher agreement is shared.

	// ---------------------------------------------------------------------------------------------
	// 1.7.0 (阶段 F): the dedicated 总贡献 page (F5). Three tables on one page.
	//
	// Alignment: the values are printed WITHOUT thousands separators and padded to fixed display
	// widths, counting a CJK character as two columns. That is what makes a proportional UI font read
	// as a table; with separators the digit counts differ per row and every column drifts.
	// ---------------------------------------------------------------------------------------------


	// ---------------------------------------------------------------------------------------------
	// 1.7.7 (P2-A #7): which battle does the "上一场" view describe?
	//
	// ContributionSession.Get() refreshes its cache ONLY in the live branch, and its non-live branch
	// returns whatever the cache happens to hold. So a battle spent with the overlay hidden (F8) or
	// parked on the F6 detail / F10 chart view never touches the cache, and F5 afterwards showed the
	// battle BEFORE that one -- the cache still held it.
	//
	// Calling ContributionSession.Invalidate() at battle end is NOT a fix: that same cache is the only
	// storage of the finished-battle result, so clearing it would turn "the wrong battle" into
	// "暂无战斗数据". The view is therefore RESOLVED here: while live nothing changes (Get() already
	// refreshed the cache from the live session); once the battle is over the result is recomputed
	// from Aggregator.History[0].Session, which is by definition the most recent FINISHED battle and
	// is the very object ExportService wrote the contribution section from. The recompute is memoised
	// per finished summary, so one battle costs exactly one extra computation.
	private static BattleSummary _prevSummary;
	private static ContributionView _prevSummaryView;
	private static bool _prevSummaryUsedFolds;

	// ---------------------------------------------------------------------------------------------
	// R80: the 受击来源拆分 page is unbounded now -- every victim (R79 stopped at 12) and every bucket
	// (R79 printed three per dimension and folded the rest, under a 64-bucket cap that also truncated the
	// export). A mid-size fight therefore renders a few THOUSAND lines, and BuildRows() runs every 0.25 s,
	// so re-deriving those strings per refresh would be the panel's entire cost. The list is memoised on
	// the four things that can change it -- the breakdown instance, the vanguard filter, whether a battle is
	// live, and (R84) which character the page shows -- the same way ResolveContributionView memoises its
	// view per finished summary.
	// Reusing the list also means the strings are the SAME instances between refreshes, which lets Unity's
	// Text.text setter short-circuit on equality instead of re-uploading a mesh for every row.
	// ---------------------------------------------------------------------------------------------
	private static TakenBreakdown _takenLinesFor;
	private static bool _takenLinesVanguardOnly;
	private static bool _takenLinesInBattle;
	private static int _takenLinesActorKey;
	private static List<TakenLine> _takenLines;

	private static List<TakenLine> ResolveTakenLines(TakenBreakdown b, bool vanguardOnly, bool inBattle,
	                                                 int selectedKey)
	{
		if (_takenLines != null && ReferenceEquals(_takenLinesFor, b) && _takenLinesVanguardOnly == vanguardOnly
		    && _takenLinesInBattle == inBattle && _takenLinesActorKey == selectedKey)
			return _takenLines;
		_takenLines = TakenPageText.Lines(b, vanguardOnly, inBattle, selectedKey);
		_takenLinesFor = b;
		_takenLinesVanguardOnly = vanguardOnly;
		_takenLinesInBattle = inBattle;
		_takenLinesActorKey = selectedKey;
		return _takenLines;
	}

	internal static ContributionView ResolveContributionView(bool useFolds)
	{
		ContributionView live = ContributionSession.Get(useFolds);
		if (live == null || live.Live) return live;
		if (Aggregator.History.Count == 0) return live;
		BattleSummary last = Aggregator.History[0];
		if (last == null || last.Session == null) return live;
		if (ReferenceEquals(_prevSummary, last) && _prevSummaryUsedFolds == useFolds && _prevSummaryView != null)
			return _prevSummaryView;
		_prevSummary = null;
		_prevSummaryView = null;
		// Mirror the live branch: with ReconcileCalc off there are no folds, so there is nothing to
		// attribute and the stated reason (not a zero table) is the honest answer.
		if (!useFolds) return live;
		ContributionResult res;
		try { res = ContributionSession.Compute(last.Session, useFolds); }
		catch { return live; }
		if (res == null) return live;
		_prevSummary = last;
		_prevSummaryUsedFolds = useFolds;
		_prevSummaryView = new ContributionView
		{
			Result = res,
			Live = false,
			Usable = true,
			QuestId = last.Session.QuestId,
			Seconds = last.Session.ActiveSeconds,
		};
		return _prevSummaryView;
	}

	/// <summary>1.7.7 (P2-A #8, residual): the F5 header must never print "任务 0  0秒": the two
	/// "不可用" views (ReconcileCalc off / no damage events yet) carry no battle id, and neither does
	/// the "no cached battle" view. A missing measurement must fall back to a real battle -- the live
	/// session first, then the most recent finished one -- instead of showing 0 as if it were one.</summary>
	private static void ResolveHeaderBattle(ContributionView view, out int quest, out double seconds)
	{
		if (view != null && view.QuestId != 0) { quest = view.QuestId; seconds = view.Seconds; return; }
		BattleSession liveSession = Aggregator.Session;
		if (liveSession != null) { quest = liveSession.QuestId; seconds = liveSession.ActiveSeconds; return; }
		if (Aggregator.History.Count > 0)
		{
			BattleSummary last = Aggregator.History[0];
			int parsed;
			int.TryParse(last.QuestId, out parsed);
			quest = parsed;
			seconds = last.DurationSeconds;
			return;
		}
		quest = view != null ? view.QuestId : 0;
		seconds = view != null ? view.Seconds : 0.0;
	}

	/// <summary>
	/// R55 (user request): draw the granted 「阻挡增伤」 residual with the CHARACTER table's own column
	/// geometry, so it reads as a contribution table instead of as one loose warning line. Two things are
	/// deliberate:
	///   * it is a SEPARATE block, placed after the 未归因 lines, because the character table's 合计 row must
	///     still equal the sum of the rows above it -- merging a not-yet-charged pool into table 1 would
	///     silently move credit, which is the exact mistake R54 removed;
	///   * every credit column that does not apply prints "-", not 0. A measured zero and "not charged" are
	///     different statements, and this page has already paid for confusing them.
	/// The rows come from ContributionRowModel.BuildPending, so the panel and the tests read ONE model.
	/// </summary>
	private static void AppendPendingRows(List<RowDef> rows, ContributionResult res, double total)
	{
		ContributionPendingTable pend = ContributionRowModel.BuildPending(res, total);
		if (pend.Rows.Count == 0) return;
		rows.Add(new RowDef { Text = "", Color = DimColor, Height = 6f });
		rows.Add(new RowDef { Text = FallbackText.PendingHeaderLine(pend.Labels), Color = WarnColor, Height = 16f });
		rows.Add(new RowDef { Text = ContributionColumns.HeaderLine(ContributionColumns.T1PendingSpec()), Color = DimColor, Height = 15f });
		for (int i = 0; i < pend.Rows.Count; i++)
		{
			ContributionPendingValues p = pend.Rows[i];
			rows.Add(new RowDef
			{
				Text = ContributionColumns.T1PendingRow(p.Name, p.Amount, p.Share, p.Folds),
				Color = WarnColor, Height = 16f,
			});
		}
		rows.Add(new RowDef
		{
			Text = ContributionColumns.T1PendingTotalsLine(pend.Total, pend.Share, pend.Folds),
			Color = NeutralColor, Height = 16f,
		});
		rows.Add(new RowDef { Text = FallbackText.PendingNoteLine(pend), Color = DimColor, Height = 15f });
	}

	/// <summary>
	/// R56 (BID-3, plan §6): the identity line of whatever the page is DISPLAYING. Two rows on purpose --
	/// the short tag is for scanning, the full id is the copyable unambiguous reference -- and the line
	/// states the WRITE result separately from the session state, because "final" is a fact about the
	/// battle while "已导出" is a fact about the disk.
	/// </summary>
	private static void AppendBattleRefRow(List<RowDef> rows, BattleRef r, int quest, string label)
	{
		if (r == null)
		{
			rows.Add(new RowDef
			{
				Text = "  " + label + "无编号(legacy):该场按文件内容哈希引用,见 battle_select.py",
				Color = DimColor, Height = 15f,
			});
			return;
		}
		string state = r.State == BattleRefPolicy.StateFinal ? "终局"
			: (r.State == BattleRefPolicy.StateProvisional ? "暂存(未终局)" : "战斗中");
		if (r.ResetCount > 0) state += " 已重置×" + r.ResetCount;
		string write = string.IsNullOrEmpty(r.ExportSha256) ? "尚未导出" : "已导出";
		rows.Add(new RowDef
		{
			Text = "  " + label + r.ShortTag + "   " + state + " · " + write
				+ (CopyFlashActive ? "   ✓已复制到剪贴板" : "   [点击此行复制引用]"),
			Color = HeaderColor, Height = 16f,
		});
		rows.Add(new RowDef
		{
			Text = "  战斗编号 " + r.Id,
			Color = NeutralColor, Height = 16f,
			Copyable = true,
			CopyText = BattleRefPolicy.CopyText(r.Id, r.Revision, quest, r.State, r.ResetCount,
				string.IsNullOrEmpty(r.ExportPath) ? "" : System.IO.Path.GetFileName(r.ExportPath),
				r.ExportSha256),
		});
	}

	/// <summary>The identity of the battle the panel is currently describing: the live session while one
	/// is running, else the newest finished battle. Views ask THIS instead of re-deriving an id.</summary>
	internal static BattleRef DisplayedRef(bool live)
	{
		try
		{
			if (live)
			{
				BattleSession s = Aggregator.Session;
				return s == null ? null : s.Ref;
			}
			if (Aggregator.History.Count > 0)
			{
				BattleSummary b = Aggregator.History[0];
				if (b == null) return null;
				return b.Ref != null ? b.Ref : (b.Session == null ? null : b.Session.Ref);
			}
		}
		catch { }
		return null;
	}

	private static void AppendContributionTable(List<RowDef> rows)
	{
		int firstRow = rows.Count;
		bool panelOn = Plugin.CfgShowContribution == null || Plugin.CfgShowContribution.Value;
		bool useFolds = Plugin.CfgReconcileCalc != null && Plugin.CfgReconcileCalc.Value;
		ContributionView view = panelOn ? ResolveContributionView(useFolds) : null;
		// 1.7.5: the header used to read the LIVE session, so the "last battle" view printed
		// "任务 0  0秒" above a table that was describing a real battle. The view now carries which
		// battle it is (ContributionView.QuestId/Seconds).
		// 1.7.7: when the panel is switched off, view is null and the header used to print "任务 0  0秒"
		// -- the very string 1.7.5 claimed to have removed. Fall back to the live session instead.
		// 1.7.7 (P2-A #8 residual): a view can be NON-null and still carry no battle (the two 不可用
		// views and the panel-off case all have QuestId 0), so the fallback must key on whether the
		// view names a battle -- live session first, then the most recent finished one.
		int hQuest;
		double hSeconds;
		ResolveHeaderBattle(view, out hQuest, out hSeconds);
		// R82: clickable hotkey bar (same text as before, one Text per entry).
		List<HotkeySeg> contribKeys = HotkeyBarText.Contribution(hQuest.ToString(), BattleTime.Seconds(hSeconds));
		rows.Add(new RowDef { Text = HotkeyBarText.Line(contribKeys), Segments = contribKeys, Color = HeaderColor, Height = 20f });
		// R56 (plan §6): the title is bound to the battle this table describes, and it is shown even when
		// the data is unavailable -- an "unavailable" page must still say WHICH battle it is about.
		AppendBattleRefRow(rows, DisplayedRef(view != null && view.Live), hQuest, view != null && view.Live ? "本场 " : "上一场 ");
		if (!panelOn)
		{
			rows.Add(new RowDef { Text = "  总贡献看板已被 General/ShowContribution 关闭", Color = WarnColor, Height = 16f });
			return;
		}
		if (view == null || !view.Usable || view.Result == null)
		{
			rows.Add(new RowDef { Text = "  不可用 —— " + ((view == null) ? "无数据" : (view.Unavailable ?? "无数据")), Color = WarnColor, Height = 16f });
			rows.Add(new RowDef { Text = "  (归属需要逐击折叠;ReconcileCalc 关闭时不能凭空编一个来源)", Color = DimColor, Height = 15f });
			return;
		}
		ContributionResult res = view.Result;
		double total = res.Stats.Analyzable;
		if (!view.Live) rows.Add(new RowDef { Text = "  (上一场)", Color = DimColor, Height = 15f });

		// table 1: per character
		rows.Add(new RowDef { Text = "【角色贡献】(对数份额口径;总贡献 = 自身 + 他人因你)", Color = HeaderColor, Height = 17f });
		// 1.7.6 (user request): the metric needs a plain-language definition or the page is unreadable to
		// anyone who did not build it. Every term is defined before it is used.
		// 1.7.11 (user request): 基础 and 自身规则 are the SAME side of the ledger -- both are credit this
		// character keeps from his OWN hits -- and presenting them as peers of 辅助 read as if 自身规则 were
		// not his damage. They are now one 自身 column, and the mirror quantity (the part of his own hits
		// that another provider takes) is shown next to it, so the row reads as two identities.
		rows.Add(new RowDef { Text = "  【口径】自身 = 基础 + 自身规则;总贡献 = 自身 + 他人因你;直接打出 = 自身 + 被队友分走", Color = DimColor, Height = 15f });
		rows.Add(new RowDef { Text = "   自身=自己命中里归自己的份额;基础=自己的攻击力/属性打出来的;自身规则=自己的装备/能力倍率应得的部分", Color = DimColor, Height = 15f });
		rows.Add(new RowDef { Text = "   他人因你=队友因他多打出来的(记他名下,不是他打出的);被队友分走=自己命中里由他人倍率拿走的部分", Color = DimColor, Height = 15f });
		// 1.7.12 (user request): the 自伤 column is back, and it needs one plain sentence or the page repeats
		// the misreading it was added to prevent (a 2.0M self-damage looked like 2.0M of enemy output).
		rows.Add(new RowDef { Text = "   自伤=敌方治疗反转(回復反転)/自伤落在自己人身上的部分;它已从贡献里排除、不归属任何角色,只在此单列", Color = DimColor, Height = 15f });
		rows.Add(new RowDef { Text = "   全队总贡献相加 = 可分析伤害(只含对敌命中;自伤已排除);直接占比=他对敌打出的伤害占比;分池按「倍率对数份额」", Color = DimColor, Height = 15f });
		rows.Add(new RowDef
		{
			// RF5c: the header is BUILT from the column spec, so its widths cannot drift from the labels.
			Text = ContributionColumns.HeaderLine(ContributionColumns.T1),
			Color = DimColor, Height = 15f,
		});
		// RF5f: the VALUES come from the pure row model (which actors are shown, both shares, and the four
		// sums the footer prints); the renderer only turns them into rows.
		ContributionTableValues t1 = ContributionRowModel.Build(res, total);
		ContributionRowModel.BuildRules(res, t1);
		ContributionRowModel.BuildLinks(res, t1);
		for (int i = 0; i < t1.Rows.Count; i++)
		{
			ContributionActorValues a = t1.Rows[i];
			rows.Add(new RowDef
			{
				// RF5d: the row is BUILT from the column definition (the widths live there, not here).
				Text = ContributionColumns.T1Row(a.Name, a.Summon, a.Total, a.Share, a.BaseAndSelf, a.Assist,
				                                 a.Received, a.Friendly, a.DirectShare, a.Hits),
				Color = AllyColor, Height = 16f,
			});
		}
		// 1.7.7: the totals row now uses the SAME column geometry as the header (85 columns) and fills
		// the credit columns with their real sums. Before it was a hand-made 88-column variant that
		// put "未归因" under 辅助 and its percentage under 命中.
		// 1.7.11: 自身 is the sum of BOTH halves it groups (基础 + 自身规则), and 被队友分走 got its own
		// sum, so the two identities the 口径 line promises can be checked on the totals row itself.
		// RF5f: the sums were computed here in a second walk over the actors; the model owns them now (and
		// they still cover every actor, including the ones the table does not show).
		rows.Add(new RowDef
		{
			Text = ContributionColumns.T1TotalsLine(res.Stats.Attributed, t1.SumBase + t1.SumSelf, t1.SumAssist,
			                                            t1.SumReceived, t1.SumFriendly),
			Color = NeutralColor, Height = 16f,
		});
		double unattrPct = total > 0.0 ? 100.0 * res.Stats.Unattributed / total : 0.0;
		rows.Add(new RowDef
		{
			Text = "  未归因 " + DisplayFormat.Fmt(res.Stats.Unattributed) + "(" + DisplayFormat.Pct(unattrPct) + ")  未计入任何角色",
			Color = DimColor, Height = 15f,
		});
		// R54 (user request): name the families INSIDE the residual. The granted 「阻挡增伤」 channel is the one
		// whose provider is unresolved, and reading it as part of one anonymous total is exactly what misled.
		for (int ui = 0; ui < res.Unattributed.Count; ui++)
		{
			ContributionUnattributedRow ua = res.Unattributed[ui];
			rows.Add(new RowDef
			{
				Text = FallbackText.UnattributedBreakdownLine(ua.Reason, ua.Amount, ua.Folds),
				Color = WarnColor, Height = 15f,
			});
		}
		// R55: the granted family's pending pool, on the character table's geometry.
		AppendPendingRows(rows, res, total);
		rows.Add(new RowDef
		{
			Text = "  (* = 使魔)  可分析伤害 " + DisplayFormat.Fmt(res.Stats.Analyzable) + "   倍率池 " + DisplayFormat.Fmt(res.Stats.PoolTotal)
				 + "   命中 " + DisplayFormat.Num(res.Stats.Hits) + "   折叠 " + DisplayFormat.Num(res.Stats.Folds) + "   无构成 " + res.Stats.CalcMissing
				 + "   (自身+被队友分走=直接打出;各列独立四舍五入,行内相加可能差 1;可分析伤害 ≠ 总伤害,见导出 totals)",
			Color = DimColor, Height = 15f,
		});

		// table 2: rules
		rows.Add(new RowDef { Text = "", Color = DimColor, Height = 6f });
		rows.Add(new RowDef { Text = "【规则当量】(该规则带来的份额之和;归属由 byUnit/持有者/全局规则名解析)", Color = HeaderColor, Height = 17f });
		rows.Add(new RowDef
		{
			Text = ContributionColumns.HeaderLine(ContributionColumns.T2),
			Color = DimColor, Height = 15f,
		});
		// 1.7.7 rev2: kind/side were the last padded cells with no width guard -- a future kind string longer
		// than 8 columns would have shifted the row exactly like the names did. RF5g: the filter and the cap
		// are the row model's now.
		for (int i = 0; i < t1.Rules.Count; i++)
		{
			ContributionRuleValues rr = t1.Rules[i];
			rows.Add(new RowDef
			{
				Text = ContributionColumns.T2Row(rr.Name, rr.Kind, rr.Side, rr.Owner, rr.Hits, rr.Folds, rr.Damage),
				Color = NeutralColor, Height = 15f,
			});
		}
		if (t1.RuleTotal > t1.Rules.Count)
			rows.Add(new RowDef { Text = $"  ... 共 {t1.RuleTotal} 条规则(按当量降序)", Color = DimColor, Height = 14f });

		// table 3: relations
		if (res.Links.Count > 0)
		{
			rows.Add(new RowDef { Text = "", Color = DimColor, Height = 6f });
			rows.Add(new RowDef { Text = "【辅助关系】(提供者 → 受益者;这是唯一会跨角色移动的份额)", Color = HeaderColor, Height = 17f });
			rows.Add(new RowDef
			{
				// 1.7.7: the header used to end with "  主要规则", a column no data row ever filled (the link
				// row carries no rule field) -- it made the header 10 columns wider than its own table.
				Text = ContributionColumns.HeaderLine(ContributionColumns.T3),
				Color = DimColor, Height = 15f,
			});
			// RF5g: the link rows (both endpoint names resolved) come from the row model; there is no value
			// filter here, unlike the rules table.
			for (int i = 0; i < t1.Links.Count; i++)
			{
				ContributionLinkValues l = t1.Links[i];
				rows.Add(new RowDef
				{
					Text = ContributionColumns.T3Row(l.From, l.To, l.Hits, l.Amount),
					Color = AllyColor, Height = 15f,
				});
			}
			if (t1.LinkTotal > t1.Links.Count)
				rows.Add(new RowDef { Text = $"  ... 共 {t1.LinkTotal} 组关系", Color = DimColor, Height = 14f });
		}

		// 1.7.5: the old text still claimed the attack-power addends stay in 基础 -- false since 1.7.4,
		// which attributes the teammate-granted ones as kind=atkadd. A stale claim inside the UI is the
		// same defect class as a stale claim inside the data.
		rows.Add(new RowDef { Text = "  (每秒最多重算一次;数字与导出 contribution 段同源。队友给的攻击力加算已按 kind=atkadd 归属,1.7.4 起)", Color = DimColor, Height = 15f });

		// 1.7.6: the entire page uses the MONOSPACED font, because every PadL/PadR above assumes a 1:2
		// grid (CJK = 2 columns, a space or an ASCII digit = 1). On the proportional UI font that
		// assumption is false and the columns drift row by row -- the user-reported misalignment.
		Font mono = GetMonoFont();
		if (!GameRef.IsNull(mono))
			for (int i = firstRow; i < rows.Count; i++) rows[i].Font = mono;
	}

	/// <summary>R66: the 技能时间表's line styles -> the overlay's existing palette, so the page reads like
	/// the rest of the panel (header = the same amber as every other header, 奥义/特殊 rows use it too
	/// because they are the rare ones worth spotting).</summary>
	private static Color TimelineColor(TimelineLineStyle style)
	{
		if (style == TimelineLineStyle.Header) return HeaderColor;
		if (style == TimelineLineStyle.Warn) return WarnColor;
		if (style == TimelineLineStyle.Row) return AllyColor;
		return DimColor;
	}

	/// <summary>R79: the same mapping for the 受击来源拆分 page's line styles.
	/// R81: a sub-table's label row also carries its section, and that row gets the section's own bright
	/// colour -- everything else in the section keeps its ordinary role colour, so the page is still
	/// scannable by shape while the eye can jump straight to 属性 or 効果.</summary>
	private static Color TakenColor(TakenLine line)
	{
		if (line.Style == TakenLineStyle.Header) return HeaderColor;
		if (line.Style == TakenLineStyle.Warn) return WarnColor;
		if (line.Style == TakenLineStyle.Row) return AllyColor;
		return TakenBlockColor(line.Block);
	}

	/// <summary>R81: one bright colour per sub-table (see the palette in OverlayUGUI.cs); a line that belongs
	/// to no section keeps the page's ordinary dim grey.</summary>
	private static Color TakenBlockColor(TakenBlock block)
	{
		if (block == TakenBlock.Attacker) return TakenAttackerColor;
		if (block == TakenBlock.HitType) return TakenHitTypeColor;
		if (block == TakenBlock.Attr) return TakenAttrColor;
		if (block == TakenBlock.Effect) return TakenEffectColor;
		if (block == TakenBlock.Status) return TakenStatusColor;
		if (block == TakenBlock.Other) return TakenOtherColor;
		return DimColor;
	}

	private static List<RowDef> BuildRows()
	{
		var rows = new List<RowDef>();
		_pinLine = "";   // only the detail view sets it (shown in the pinned bar, see LayoutPinBar)
		BattleSession session = Aggregator.Session;
		bool inBattle = session != null && session.InBattle;

		if (View == ViewMode.Detail)
		{
			// R85: which side of each event this page reads -- 输出明细 (what our units DEALT, the original
			// page) or 承伤明细 (what our units TOOK). F2 flips it (see OverlayUGUI.ActF2). Everything below
			// is the SAME code with the two ends of an event swapped, so the two pages cannot drift into
			// two different behaviours.
			bool taken = _detailTaken;
			string pageTitle = DetailPerspective.PageTitle(taken);
			// Claim the pending F7 step up front: it must be discarded if this render cannot build a target
			// list (no session / no rows), otherwise the press would silently apply to some later battle.
			int filterStep = _filterStep;
			_filterStep = 0;
			var ds = inBattle ? session : (Aggregator.History.Count > 0 ? SessionForView() : null);
			if (ds == null)
			{
				rows.Add(new RowDef { Text = pageTitle + "  暂无战斗数据", Color = HeaderColor, Height = 20f });
				return rows;
			}
			// R56 (plan §6): the detail timeline and the identity come from the SAME BattleSession (ds), so
			// the number above the records is by construction the number of the file this battle writes.
			AppendBattleRefRow(rows, ds.Ref, ds.QuestId, "本场 ");
			// Party damage, keyed by (name, team).
			// This content can field the SAME character name on BOTH sides (mirror match), and
			// keying by name alone merged our unit with the enemy copy -- which is also how the
			// enemy healer's 回復反転 damage ended up on our healer's row.
			var names = new List<string>();                        // unique key = name#team
			var disp = new Dictionary<string, string>();           // key -> DISPLAY label (may be prefixed)
			var keyName = new Dictionary<string, string>();        // key -> RAW name used to match events
			var keyTeam = new Dictionary<string, int>();
			var totals = new Dictionary<string, long>();
			var counts = new Dictionary<string, int>();
			// R97: how many times this unit's バリア ate an attack. A shield-absorbed hit leaves NO event
			// (the shield stops it before BattleObject.Damage runs on the character), so this is the only
			// tally that can keep such a unit on the 承伤明细 list -- the list must not be decided by
			// `counts` alone, or the units the shield protected would be the ones the page omits.
			var keyShield = new Dictionary<string, int>();
			// 1) every party CHARACTER **and our token units**. Tokens used to be skipped here, so
			//    their damage only showed up in the roster totals and the chart, never as an entry
			//    of its own in the per-unit detail.
			foreach (var a in ds.OrderedActors)
			{
				if (!CharacterInfo.IsAllyTeam(a.Team)) continue;
				if (a.Kind == "C") continue;                       // the citadel is not a unit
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
			// 2) units seen in events but never registered as actors (party side only). WHICH END of the
			//    event names the unit depends on the page: the attacker in 输出明细, the victim in 承伤明细.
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
			// 3) accumulate, matching BOTH name and team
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
			// 4) R86: 承伤明细 lists only the units that actually took damage.
			//    Step 1 registers EVERY ally actor the session knows -- party characters AND our token
			//    units -- and that is right for 输出明细: a unit that dealt nothing is still a real answer.
			//    It is wrong for the mirror page. A unit this battle never touched has no 承伤 record at
			//    all, so all it ever did was add a zero row to the F11/F12 rotation (and to the pinned
			//    bar's "n/N") whose body could print nothing but "(该角色本场没有受击事件)". The tallies
			//    accumulated directly above are what decide, so the list and the table are driven by the
			//    same numbers and cannot disagree about who is in the list; the verdict itself is pure
			//    (Ui/DetailPerspective.cs) so the behaviour suite can hold it to that.
			//    R97: the SHIELD is the exception. A unit whose バリア ate every attack has no event either
			//    (see DetailPerspective.Listable), so `keyShield` keeps it on the list -- otherwise the
			//    units the shield protected would be exactly the ones this page omits.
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
				return rows;
			}
			names.Sort((a, b) => totals[b].CompareTo(totals[a]));
			// R85: the selection is held by KEY, not by position -- the same lesson the 受击来源拆分 page
			// learned in R84. This list is re-sorted by amount on every render, and F2 re-sorts it by a
			// DIFFERENT amount (dealt vs taken), so an index alone would silently put a different unit on
			// screen. F11/F12 clear the key (an index move is what they mean); F2 keeps it, which is how
			// the same character survives the perspective switch.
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
			string who = disp[whoKey];          // display label (tokens get a "[使魔] " prefix)
			string whoName = keyName[whoKey];   // raw name -- events must be matched with THIS, not the label
			int whoTeam = keyTeam[whoKey];

			// R94: the selected unit's shield timeline, or null when it never carried one (or the column is
			// switched off). Looked up by the actor KEY, not the name, because this content fields two
			// same-named units with INDEPENDENT barriers (measured 2026-10-10: two ポポロット draining 12879
			// and ~35k separately). Only 承伤明细 shows it: a shield is something the unit TOOK.
			ShieldTrace shield = null;
			HpTrace hpTrace = null;
			{
				ActorStats whoActor = FindActor(ds, whoName, whoTeam);
				if (taken && (Plugin.CfgShowShield == null || Plugin.CfgShowShield.Value) && whoActor != null)
					ShieldTraceRegistry.TryGet(whoActor.Key, out shield);
				// R103: the selected unit's max-HP (耐久) timeline, or null when it never changed. 承伤明细
				// only -- the merged timeline is the taken page's (see DetailPerspective.TimelineShowsExtras).
				if (DetailPerspective.TimelineShowsExtras(taken) && whoActor != null)
					HpTraceRegistry.TryGet(whoActor.Key, out hpTrace);
			}

			// ---- 0) counterparty filter (F7 / Shift+F7) ----
			// Every selectable entry is derived from THIS unit's own events, ordered by damage, so the list
			// can never advertise a counterparty the current unit has no record against. In 输出明细 the
			// counterparty is the TARGET (who was hit); in 承伤明细 it is the SOURCE (who did the hitting),
			// and a hit whose attacker could not be resolved gets its own 未知来源 bucket rather than being
			// dropped. Resolving the F7 step here (instead of in CheckKeys) is what makes that possible.
			var vKeys = new List<string>();                       // "" = all, then "name#team"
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
			// sort targets by damage, keep the "all" pseudo-entry first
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
				int cur = vKeys.IndexOf(_victimFilter);       // -1 when the current filter is not offered
				if (cur < 0) cur = 0;
				int next = cur + filterStep;
				if (next < 0) next = vKeys.Count - 1;
				if (next >= vKeys.Count) next = 0;
				_victimFilter = vKeys[next];
				_detailPage = 0;
			}
			if (!string.IsNullOrEmpty(_victimFilter) && !vKeys.Contains(_victimFilter))
				_victimFilter = "";                            // clamped: never leave a dead filter behind
			bool filtered = !string.IsNullOrEmpty(_victimFilter);
			string filtName = filtered ? vDisp[_victimFilter] : "";
			// NOTE: the per-character header row is NOT emitted here any more -- the pinned bar at the top
			// of the panel shows the same information (character, totals, page, keys) and is always
			// visible. Two near-identical header lines at the top were pure duplication (1.0.40).

			// ---- 1) summary by attribute relation / source / average multiplier ----
			var relAgg = new Dictionary<string, long[]>();
			var relCnt = new Dictionary<string, int>();
			var srcAgg = new Dictionary<string, long[]>();
			var srcCnt = new Dictionary<string, int>();
			double ratioSum = 0; int ratioN = 0; int noComp = 0;
			int reverseN = 0; long reverseSum = 0;
			int friendlyN = 0; long friendlySum = 0;
			int overflowN = 0; long overflowSum = 0;   // R78: 旧名 absorbN/absorbSum —— 这不是被吸收量
			int inflictN = 0;
			int foreignN = 0;
			var inflictAgg = new Dictionary<string, int>();
			foreach (var e in ds.Events)
			{
				if (!DetailPerspective.SubjectMatches(e, whoName, whoTeam, taken)) continue;
				if (!DetailPerspective.CounterpartyMatches(e, _victimFilter, taken)) continue;   // F7 filter
				// R78(A): 超出剩余耐久 = Nominal − Amount,旧文案叫「被吸收/无效化」。R76 定律(`res ==
				// max(0, nominal - lifeBefore)`,798/798 读数)说游戏返回值是溢出量,所以这条差额是目标命中前的
				// 剩余耐久,不是吸收量;游戏自身统计按 Nominal 计入,所以 伤害 + 该值 = 游戏口径。
				// Counted before the skips below so an oversized self-hit is still visible here.
				if (e.Nominal > e.Amount) { overflowN++; overflowSum += e.Nominal - e.Amount; }
				// Did this record inflict an ailment on the victim? (diffed around the hit; 1.0.52)
				// Two very different cases: the record's attacker IS the applier (本条附加), or the game
				// credits someone else and this record is just where the change was noticed (他方施加).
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
				// 回復反転 is damage, but self-inflicted: counted separately, never as output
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
				// Who the game credits, not who happened to be nearest: "本条附加" means this record's own
				// attacker did it, "他方施加" names the real source (the row is only the observation point).
				var stList = new List<KeyValuePair<string, int>>(inflictAgg);
				stList.Sort((x, y) => y.Value.CompareTo(x.Value));
				var stb = new StringBuilder("  异常状态来源:");
				foreach (var kv in stList) stb.Append(' ').Append(kv.Key).Append('×').Append(kv.Value);
				AddWrapped(rows, stb.ToString(), StatusColor, 16f, 118);
			}
			// 1.1.0: what this unit actually HAS, with provenance (刻印/神器/觉醒/职业...), and which
			// 素质/词条 the game counted as fired. Both come from the game's own data -- the roster is
			// cached on ActorStats during the battle precisely so it survives ActorStats.Source being
			// cleared at finalize.
			if (Plugin.CfgAbilityRoster == null || Plugin.CfgAbilityRoster.Value)
				AppendRosterRows(rows, FindActor(ds, keyName[whoKey], keyTeam[whoKey]));

			// ---- 2) per-hit list, paged by battle time: one page = DetailPageSeconds seconds ----
			// The list used to stop after 60 entries ("其余 N 条已省略"), which silently hid everything
			// after the first minute of a long fight. Now every entry of the selected window is shown and
			// ← / → move the window, so no record is dropped.
			// R103: in 承伤明细 the list is a MERGED timeline -- the damage the unit TOOK, the heals it
			// RECEIVED, and the changes of its max HP (耐久) -- ordered by (time, kind). 输出明细 keeps the
			// plain damage list; TimelineShowsExtras gates the two extras in (see Ui/DetailPerspective.cs).
			// The F7 filter narrows the DAMAGE rows only: a heal and a max-HP change have no damage source,
			// so they stay visible whatever the filter says.
			List<TimelineItem> merged = new List<TimelineItem>();
			foreach (var e in ds.Events)
			{
				if (e.Type == "dmg" && !IsHealLike(e))
				{
					if (!DetailPerspective.SubjectMatches(e, whoName, whoTeam, taken)) continue;
					if (!DetailPerspective.CounterpartyMatches(e, _victimFilter, taken)) continue;   // F7 filter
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
			// ---- target selector ----
			// The selectable targets, with their own counts, so the filter is discoverable without
			// documentation: the marked entry is the active one (F7 = next, Shift+F7 = previous).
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
			// R82: the detail view's own keys, clickable. They used to be the pinned bar's tail (see the
			// _pinLine comment below); without them a mouse-only reader could switch pages but never leave
			// the F6 view.
			List<HotkeySeg> detailKeys = HotkeyBarText.Detail(taken);
			rows.Add(new RowDef { Text = HotkeyBarText.Line(detailKeys), Segments = detailKeys, Color = HeaderColor, Height = 16f });
			// everything numeric lives in the pinned bar only (see LayoutPinBar), so the heading above
			// stays a plain delimiter instead of repeating the counts.
			// R82: the key hints used to be the tail of this pinned line. The pinned bar is a single Text
			// (it hangs off the panel, outside the scrolled content) and therefore cannot carry click
			// targets, so the hints moved into the DETAIL KEYS row below -- same keys, same words, now
			// clickable, and the pinned bar keeps only the numbers it exists for.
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
					// In 输出明细 the row's subject is the ATTACKER, so "附加" claims the row DID it, which is
					// only true when the game credits this very attacker; otherwise the row merely carries the
					// observation ("目标被挂"). In 承伤明细 the subject is the VICTIM, so neither word applies
					// -- the row says 受异常 and names the applier the game credits.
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
			// R95: the 护盾吸收 block. A fully-absorbed attack leaves NO event at all -- the shield stops it
			// before `BattleObject.Damage` runs on the character -- so the units that were actually being
			// protected are exactly the ones whose per-hit list above is empty. These rows are DERIVED from
			// the sampled shield timeline and the header says so: the amount is a measured drop, the time is
			// the sample's, the attacker is unreadable, and none of it enters any total (the published 承伤
			// numbers are untouched by R95). Shown on 承伤明细 only: a shield is something the unit TOOK.
			//
			// R95a: the block is NOT paged with the list above. It was, and that made a unit whose shield was
			// hit 12 times print "本页 3/共 12 条", while メアリー -- whose 5 absorbs all sit at t=77..94 s --
			// printed no block at all on the first page. The absorbs are not events of that list and F7 does
			// not filter them, so they are shown whole (bounded by AbsorbMaxRows, which says so when it bites).
			//
			// R100: the block is the unit's shield TIMELINE, not only its drops. A shield granted at t=2.9 s
			// and first hit at t=78.6 s used to print a block that began at 78.6 s, which reads as "the shield
			// only existed for the last 21 s" -- the 授予 rows and the untouched stretch printed after them
			// are what say otherwise. The row order is the merge of the two sampled lists (grants first on a
			// tie), and the idle annotation is suppressed when any reading failed in the battle, because then
			// "nothing was recorded" no longer proves "the value stood still" (ShieldRows holds that rule).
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
					// R95: "no hit landed" is not "nothing happened" -- a unit whose shield ate everything
					// belongs in the second case, and the two must not print the same sentence. R100 adds the
					// third case: a shield that was granted and never hit.
					Text = taken
						? DetailPerspective.NoTakenLine(shield != null && shield.Absorbs.Count > 0,
							shield != null ? shield.Absorbs.Count : 0,
							shield != null ? shield.Grants.Count : 0)
						: "(该角色本场没有伤害事件)",
					Color = WarnColor, Height = 16f
				});
			return rows;
		}

		if (View == ViewMode.Chart)
		{
			var viewSession = inBattle ? session : (Aggregator.History.Count > 0 ? SessionForView() : null);
			string modeTag = OverlayChart.UsePerSecond ? "每秒DPS" : "累计";
			// R82: clickable hotkey bar (same text as before, one Text per entry).
			List<HotkeySeg> chartKeys = HotkeyBarText.Chart(modeTag);
			rows.Add(new RowDef { Text = HotkeyBarText.Line(chartKeys), Segments = chartKeys, Color = HeaderColor, Height = 20f });
			rows.Add(new RowDef { Text = ChartCaption(viewSession), Color = DimColor, Height = 16f });
			AppendBattleRefRow(rows, DisplayedRef(inBattle), viewSession == null ? 0 : viewSession.QuestId, "本图 ");

			// 1) party DPS (cumulative damage dealt)
			rows.Add(new RowDef { Text = "── 我方 · 累计伤害(各角色DPS) ──", Color = HeaderColor, Height = 14f });
			rows.Add(new RowDef { ChartSlot = 1, Height = OverlayChart.H });
			rows.Add(new RowDef { Text = AxisLabel(viewSession), Color = DimColor, Height = 12f });
			AppendChartLegend(rows, viewSession, 0);

			// 2) party remaining HP% (only characters that took damage)
			rows.Add(new RowDef { Text = "── 我方 · 剩余耐久%(受过伤的角色)──", Color = HeaderColor, Height = 14f });
			rows.Add(new RowDef { ChartSlot = 2, Height = OverlayChart.H });
			rows.Add(new RowDef { Text = AxisLabel(viewSession), Color = DimColor, Height = 12f });
			AppendChartLegend(rows, viewSession, 1);

			// 3) enemy
			if (Plugin.CfgChartBothSides.Value)
			{
				rows.Add(new RowDef { Text = "─── 敌方 · 输出 ───", Color = EnemyColor, Height = 14f });
				rows.Add(new RowDef { ChartSlot = 3, Height = OverlayChart.H });
				rows.Add(new RowDef { Text = AxisLabel(viewSession), Color = DimColor, Height = 12f });
				bool hasEnemy = AppendChartLegend(rows, viewSession, 2);
				if (!hasEnemy)
					rows.Add(new RowDef { Text = "(敌方曲线仅含已归属单位;未归属的敌方伤害无法按单位拆分)", Color = WarnColor, Height = 14f });
			}
			return rows;
		}

		// ---- 总贡献 table page (F5) ----
		if (View == ViewMode.Contribution)
		{
			AppendContributionTable(rows);
			return rows;
		}

		// ---- 技能时间表 page (F4 while the panel is visible, see OverlayUGUI.CheckKeys) ----
		// The rows come from the pure text layer, so what is on screen and what the battle-end [SKILLTL]
		// log lines contain are the SAME strings -- a panel that cannot be checked against evidence is how
		// this repo has published a wrong number before.
		if (View == ViewMode.Timeline)
		{
			List<TimelineLine> timeline = SkillTimelineProbe.Rows(inBattle);
			for (int i = 0; i < timeline.Count; i++)
			{
				rows.Add(new RowDef
				{
					Text = timeline[i].Text,
					Segments = timeline[i].Segments,
					Color = TimelineColor(timeline[i].Style),
					Height = 16f,
				});
			}
			// the table aligns by padding with spaces: exact only on the mono font's 1:2 grid
			Font tlMono = GetMonoFont();
			if (!GameRef.IsNull(tlMono))
				for (int i = 0; i < rows.Count; i++) rows[i].Font = tlMono;
			return rows;
		}

		// ---- 受击来源拆分 page (F3) ----
		// The rows come from the pure text layer (Ui/TakenPageText.cs), the same rule the 技能时间表 page
		// follows: the string on screen is one a test can execute, and every amount is the one the exported
		// takenBreakdown section carries. Shift+F3 narrows the table to 前衛 without touching the totals.
		if (View == ViewMode.Taken)
		{
			int tQuest;
			double tSeconds;
			// view: null -- this page has no contribution view to describe, and ResolveHeaderBattle's own
			// fallback (live session, then the most recent finished one) is exactly right here.
			ResolveHeaderBattle(null, out tQuest, out tSeconds);
			// R82: clickable hotkey bar (same text as before, one Text per entry).
			List<HotkeySeg> takenKeys = HotkeyBarText.Taken(tQuest.ToString(), BattleTime.Seconds(tSeconds), _takenVanguardOnly);
			rows.Add(new RowDef
			{
				Text = HotkeyBarText.Line(takenKeys),
				Segments = takenKeys,
				Color = HeaderColor, Height = 20f,
			});
			AppendBattleRefRow(rows, DisplayedRef(inBattle), tQuest, inBattle ? "本场 " : "上一场 ");
			int firstRow = rows.Count;
			// R80: the page shows the PREVIOUS battle once a fight is over (TakenSession.Get resolves the
			// live session first, then Aggregator.History[0]), so "上一场" is what this header means when
			// inBattle is false -- and the list is memoised, see ResolveTakenLines.
			List<TakenLine> taken = ResolveTakenLines(TakenSession.Get(), _takenVanguardOnly, inBattle,
			                                         _takenActorKey);
			for (int i = 0; i < taken.Count; i++)
				rows.Add(new RowDef
				{
					Text = taken[i].Text,
					Color = TakenColor(taken[i]),
					Height = 16f,
					// R84: the 角色 list's rows carry clickable entries; every other page line has none
					// (null), which is exactly what the layout pass treats as "one Text for the whole row".
					Segments = taken[i].Segments,
				});
			// the table aligns by padding with spaces: exact only on the mono font's 1:2 grid
			Font tkMono = GetMonoFont();
			if (!GameRef.IsNull(tkMono))
				for (int i = firstRow; i < rows.Count; i++) rows[i].Font = tkMono;
			return rows;
		}

		// ---- roster ----
		if (!inBattle)
		{
			// R82: the row is a clickable hotkey bar -- same text as before, one Text per entry.
			List<HotkeySeg> idleKeys = HotkeyBarText.RosterIdle();
			rows.Add(new RowDef { Text = HotkeyBarText.Line(idleKeys), Segments = idleKeys, Color = HeaderColor, Height = 20f });
			rows.Add(new RowDef { Text = "下方显示上一场记录;F10 可查看上一场曲线", Color = DimColor, Height = 16f });
			if (Aggregator.History.Count > 0)
			{
				int lastQuest;
				int.TryParse(Aggregator.History[0].QuestId, out lastQuest);
				AppendBattleRefRow(rows, DisplayedRef(false), lastQuest, "上一场 ");
			}
			if (Aggregator.History.Count > 0) AppendSummaryRows(rows, Aggregator.History[0], Plugin.CfgShowEnemies.Value);
			return rows;
		}

		long allyDealt = 0, allyTaken = 0, enemyDealt = 0, allyHeal = 0, allyFriendly = 0;
		foreach (var a in session.OrderedActors)
		{
			if (CharacterInfo.IsAllyTeam(a.Team)) { allyDealt += a.DamageDealt; allyTaken += a.DamageTaken; allyHeal += a.HealingTaken; allyFriendly += a.DamageFriendly; }
			else enemyDealt += a.DamageDealt;
		}
		double secs = Math.Max(1.0, session.ActiveSeconds);
		// R82: clickable hotkey bar (same text as before, one Text per entry).
		List<HotkeySeg> battleKeys = HotkeyBarText.RosterInBattle(session.QuestId.ToString(), BattleTime.Seconds(session.ActiveSeconds));
		rows.Add(new RowDef { Text = HotkeyBarText.Line(battleKeys), Segments = battleKeys, Color = HeaderColor, Height = 20f });
		AppendBattleRefRow(rows, session.Ref, session.QuestId, "本场 ");
		rows.Add(new RowDef { Text = $"我方总伤害 {allyDealt:N0}   秒伤 {(long)(allyDealt / secs):N0}   受击 {allyTaken:N0}   受回复 {allyHeal:N0}", Color = NeutralColor, Height = 18f });
		if (allyFriendly > 0)
			rows.Add(new RowDef
			{
				Text = $"我方自伤/回复反噬 {allyFriendly:N0}"
					+ (Plugin.CfgFilterFriendlyFire != null && Plugin.CfgFilterFriendlyFire.Value
						? "(已从总伤害中剔除)" : "(已含在总伤害内;游戏自身也如此统计)"),
				Color = WarnColor, Height = 16f
			});
		if (Plugin.CfgShowEnemies.Value)
			rows.Add(new RowDef { Text = $"敌方总伤害 {enemyDealt:N0}   未归属(无法归一敌方) {session.UnattributedDamage:N0}   (设置可关闭敌方栏)", Color = EnemyColor, Height = 16f });

		AppendSideRows(rows, session, sideAlly: true, Plugin.CfgShowSkills.Value, secs);
		// 1.7.0 (阶段 F): the total-contribution dashboard. Placed after our rows because it is a
		// different question about the same units (credit vs damage dealt), and cadence-labelled so it
		// is never read as a per-frame number.
		AppendContributionRows(rows, session, live: true);
		if (Plugin.CfgShowEnemies.Value)
		{
			rows.Add(new RowDef { Text = "───── 敌方 ─────", Color = EnemyColor, Height = 16f });
			AppendSideRows(rows, session, sideAlly: false, false, secs);
		}
		if (session.UnattributedDamage > 0L)
			rows.Add(new RowDef { Text = $"! 未归属来源伤害 {session.UnattributedDamage:N0}(x{session.UnattributedHits}) 详见运行日志[PROBE]", Color = WarnColor, Height = 16f });
		return rows;
	}

	/// <summary>Locate the ActorStats behind a (name, team) row key. Team matters: this content can field
	/// the same character name on both sides (mirror match), so matching on the name alone would show the
	/// enemy copy's roster.</summary>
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

	/// <summary>R97: how many times this actor's バリア ate an attack, from the sampled shield timeline
	/// (`Runtime/ShieldTraceRegistry`). Keyed by the ACTOR key, not the display name, because this content
	/// fields two same-named units with independent shields. 0 when the unit never carried one -- the same
	/// answer as a unit whose shield was never hit, which is exactly what "may this unit be listed" wants.
	/// </summary>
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

	/// <summary>
	/// 1.1.0 detail rows: the unit's ability roster with its SOURCE SLOT, then the talent table the game
	/// counted. Both are read-only observations; anything the game could not tell us is printed as
	/// 未分类/出处未知 rather than guessed, so a missing slot is visible instead of looking authoritative.
	/// </summary>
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
					// MEASURED (battle 9999): prop and agg were identical on all 172 rows, so they are ONE
					// number -- the game's own battle-scoped activation count. delta is only the subset we
					// observed between this actor's hits (it starts at their first hit and misses activations
					// outside a damage window), so it is shown as corroboration, not as the total.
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

	/// <summary>
	/// 1.7.0 (阶段 F): the total-contribution dashboard.
	///
	/// It shows the SAME numbers the export writes (one compute path: ContributionSession ->
	/// Contribution.Compute), refreshed at most once a second, and it is deliberately explicit about
	/// what it cannot show: with ReconcileCalc off there are no folds, so there is no attribution and
	/// the panel says 不可用 instead of printing zeros that look like measurements.
	///
	/// Layout rule: name and numbers are on separate lines with a fixed number format, and names are
	/// truncated -- a long character name must not push the panel wide (the plan's F requirement).
	/// </summary>
	private static void AppendContributionRows(List<RowDef> rows, BattleSession session, bool live)
	{
		if (Plugin.CfgShowContribution == null || !Plugin.CfgShowContribution.Value) return;
		bool useFolds = Plugin.CfgReconcileCalc != null && Plugin.CfgReconcileCalc.Value;
		// 1.7.7 (P2-A #7): route the previous-battle page through the resolver as well, or the roster
		// summary of a battle fought while the panel was hidden would still show the older one.
		ContributionView view = ResolveContributionView(useFolds);
		rows.Add(new RowDef { Text = "───── 总贡献(可加和:自身 + 他人因你)─────", Color = HeaderColor, Height = 16f });
		if (view == null || !view.Usable || view.Result == null)
		{
			rows.Add(new RowDef { Text = "  不可用 —— " + ((view == null) ? "无数据" : (view.Unavailable ?? "无数据")), Color = WarnColor, Height = 16f });
			return;
		}
		ContributionResult res = view.Result;
		double total = res.Stats.Analyzable;
		if (!live) rows.Add(new RowDef { Text = "  (上一场)", Color = DimColor, Height = 15f });
		int shown = 0;
		for (int i = 0; i < res.Actors.Count; i++)
		{
			ContributionActorRow a = res.Actors[i];
			if (a.Total <= 0.0 && a.Direct <= 0.0) continue;
			double share = total > 0.0 ? 100.0 * a.Total / total : 0.0;
			double dshare = total > 0.0 ? 100.0 * a.Direct / total : 0.0;
			// 1.7.7 rev2: Fit is width-based now, so the old character budgets (12/10/8) are passed as the
			// equivalent COLUMN budgets (24/20/16). Passing 12 here would have cut every Japanese name to
			// roughly half its previous length (peer review caught this as a visible regression).
			string label = DisplayFormat.Fit(DisplayFormat.Cell(a.Name), 24) + (a.Summon ? "[使魔]" : "");
			rows.Add(new RowDef
			{
				Text = "  " + label + "  总贡献 " + DisplayFormat.Fmt(a.Total) + "(" + DisplayFormat.Pct(share) + ")  直接输出占比 " + DisplayFormat.Pct(dshare),
				Color = AllyColor, Height = 16f,
			});
			// 1.7.11 (user request): the second line states the grouping instead of three peer-looking
			// numbers -- 自身 is the part of his OWN hits he keeps (基础 + 自身规则), and the two mirror
			// quantities 他人因你 / 被队友分走 are what make the first line readable as an identity.
			rows.Add(new RowDef
			{
				Text = "      自身 " + DisplayFormat.Fmt(a.Base + a.Self) + "(基础 " + DisplayFormat.Fmt(a.Base) + " + 自身规则 " + DisplayFormat.Fmt(a.Self) + ")   他人因你 " + DisplayFormat.Fmt(a.Assist) + "   被队友分走 " + DisplayFormat.Fmt(a.Received),
				Color = DimColor, Height = 15f,
			});
			if (++shown >= 12) break;
		}
		double unattrPct = total > 0.0 ? 100.0 * res.Stats.Unattributed / total : 0.0;
		rows.Add(new RowDef
		{
			Text = "  合计 " + DisplayFormat.Fmt(res.Stats.Attributed) + "   未归因 " + DisplayFormat.Fmt(res.Stats.Unattributed) + "(" + DisplayFormat.Pct(unattrPct) + ")   命中 " + DisplayFormat.Num(res.Stats.Hits) + "   倍率池 " + DisplayFormat.Fmt(res.Stats.PoolTotal),
			Color = NeutralColor, Height = 16f,
		});
		// R54 (user request): the families inside the residual, named -- see FallbackText.UnattributedReasonLabel.
		for (int ub = 0; ub < res.Unattributed.Count; ub++)
		{
			ContributionUnattributedRow ua = res.Unattributed[ub];
			rows.Add(new RowDef
			{
				Text = FallbackText.UnattributedBreakdownLine(ua.Reason, ua.Amount, ua.Folds),
				Color = WarnColor, Height = 15f,
			});
		}
		// R55: same pending table on the live 总贡献 rows (one model, two render sites).
		AppendPendingRows(rows, res, total);
		if (res.Rules.Count > 0)
		{
			var sb = new System.Text.StringBuilder();
			sb.Append("  规则当量:");
			int n = 0;
			for (int i = 0; i < res.Rules.Count && n < 3; i++)
			{
				ContributionRuleRow rr = res.Rules[i];
				if (rr.Damage <= 0.0) continue;
				if (n > 0) sb.Append(" · ");
				sb.Append(DisplayFormat.Fit(DisplayFormat.Cell(rr.Name), 20)).Append('(').Append(DisplayFormat.Fit(DisplayFormat.Cell(rr.OwnerName), 16)).Append(')')
				  .Append(DisplayFormat.Fmt(rr.Damage / 1000000.0)).Append("M");
				n++;
			}
			if (n > 0) rows.Add(new RowDef { Text = sb.ToString(), Color = DimColor, Height = 15f });
		}
		rows.Add(new RowDef
		{
			Text = "  (每秒最多重算一次;数字与导出 contribution 段同源;自身=基础+自身规则,自身+被队友分走=直接打出)",
			Color = DimColor, Height = 14f,
		});
	}


	private static void AppendSummaryRows(List<RowDef> rows, BattleSummary bs, bool showEnemies)
	{
		double secs = bs.DurationSeconds > 0.5 ? bs.DurationSeconds : 1.0;
		long allyDealt = 0, enemyDealt = 0, allyHeal = 0;
		foreach (var a in bs.Actors)
			if (CharacterInfo.IsAllyTeam(a.Team)) { allyDealt += a.DamageDealt; allyHeal += a.HealingTaken; }
			else enemyDealt += a.DamageDealt;
		rows.Add(new RowDef { Text = $"上一场  结果 {bs.Result}  任务 {bs.QuestId}  时长 {BattleTime.Seconds(bs.DurationSeconds)}", Color = HeaderColor, Height = 18f });
		rows.Add(new RowDef { Text = $"我方总伤害 {allyDealt:N0}   敌方总伤害 {enemyDealt:N0}   受回复 {allyHeal:N0}", Color = NeutralColor, Height = 16f });
		AppendContributionRows(rows, null, live: false);
		var allies = new List<ActorStats>();
		var foes = new List<ActorStats>();
		foreach (var a in bs.Actors)
			if (CharacterInfo.IsAllyTeam(a.Team)) allies.Add(a); else foes.Add(a);
		allies.Sort((x, y) => y.DamageDealt.CompareTo(x.DamageDealt));
		foes.Sort((x, y) => y.DamageDealt.CompareTo(x.DamageDealt));
		foreach (var a in allies)
		{
			if (a.DamageDealt == 0L && a.DamageTaken == 0L && a.HealingGiven == 0L && a.HealingTaken == 0L) continue;
			rows.Add(new RowDef { Text = Aclabel(a), Color = AllyColor, Height = 18f });
			rows.Add(new RowDef { Text = $"  伤害 {a.DamageDealt:N0}   秒伤 {DisplayFormat.Whole(a.Dps(secs))}   最大 {a.MaxHitDamage:N0}   受击 {a.DamageTaken:N0}   受回复 {a.HealingTaken:N0}", Color = NeutralColor, Height = 16f });
		}
		if (showEnemies)
		{
			rows.Add(new RowDef { Text = "───── 敌方 ─────", Color = EnemyColor, Height = 16f });
			foreach (var a in foes)
			{
				if (a.DamageDealt == 0L && a.DamageTaken == 0L && a.HealingGiven == 0L) continue;
				rows.Add(new RowDef { Text = Aclabel(a), Color = EnemyColor, Height = 18f });
				rows.Add(new RowDef { Text = $"  伤害 {a.DamageDealt:N0}   秒伤 {DisplayFormat.Whole(a.Dps(secs))}   受击 {a.DamageTaken:N0}", Color = NeutralColor, Height = 16f });
			}
		}
	}

	/// <summary>
	/// Display label for an actor. Token (使魔) units are marked, so they are not mistaken for
	/// characters now that they appear in the per-unit detail as well.
	/// </summary>
	private static string Aclabel(ActorStats a)
	{
		if (a == null) return "";
		string n = a.Name ?? "";
		return a.IsSummonMerge ? ("[使魔] " + n) : n;
	}

	private static void AppendSideRows(List<RowDef> rows, BattleSession session, bool sideAlly, bool showSkills, double secs)
	{
		var list = new List<ActorStats>();
		foreach (var a in session.OrderedActors)
			if (CharacterInfo.IsAllyTeam(a.Team) == sideAlly) list.Add(a);
		list.Sort((x, y) => y.DamageDealt.CompareTo(x.DamageDealt));
		Color nameColor = sideAlly ? AllyColor : EnemyColor;
		// in mirror content the same name can exist on both sides: tag those rows so the two
		// identical-looking entries are not read as one unit
		var dup = new HashSet<string>();
		foreach (var a in session.OrderedActors)
		{
			if (string.IsNullOrEmpty(a.Name)) continue;
			int n = 0;
			foreach (var b in session.OrderedActors)
				if (b.Name == a.Name) n++;
			if (n > 1) dup.Add(a.Name);
		}
		foreach (var a in list)
		{
			string tag = dup.Contains(a.Name) ? (sideAlly ? "  [我方]" : "  [敌方]") : "";
			rows.Add(new RowDef { Text = Aclabel(a) + tag, Color = nameColor, Height = 18f });
			rows.Add(new RowDef { Text = $"  伤害 {a.DamageDealt:N0}   秒伤 {DisplayFormat.Whole(a.Dps(secs))}   最大单次 {a.MaxHitDamage:N0}   受击 {a.DamageTaken:N0}", Color = NeutralColor, Height = 16f });
			if (a.DamageFriendly > 0L)
				rows.Add(new RowDef { Text = $"  自伤/回复反噬 {a.DamageFriendly:N0}({a.FriendlyHits} 次,已含在伤害内)", Color = WarnColor, Height = 16f });
			if (sideAlly && (a.HealingTaken != 0L || a.HealingGivenNominal != 0L || a.HealingSelf != 0L || a.HealingGiven != 0L))
				rows.Add(new RowDef { Text = $"  受回复 {a.HealingTaken:N0}(名义{a.HealingGivenNominal:N0})   自回复 {a.HealingSelf:N0}   给予 {a.HealingGiven:N0}", Color = NeutralColor, Height = 16f });
			if (showSkills && a.SkillDamage.Count > 0)
			{
				var sk = new List<KeyValuePair<int, long>>(a.SkillDamage);
				sk.Sort((x, y) => y.Value.CompareTo(x.Value));
				foreach (var kv in sk)
					rows.Add(new RowDef { Text = $"    技能#{kv.Key}  {kv.Value:N0}", Color = DimColor, Height = 16f });
			}
		}
	}

	internal class ChartSeriesItem
	{
		public ActorStats Stats;
		public bool TeamIsAlly;
		public string Name;
		public string Kind;
		public string AttrMode;
		public long Total;
		public long MaxHitDamage;
		public int HitCount;
		public UnityEngine.Color Color;
	}
}
