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
						if (!ts.gameObject.activeSelf) ts.gameObject.SetActive(true);
						string wantText = r.Segments[s].Text;
						if (ts.text != wantText) ts.text = wantText;
						if (ts.color != r.Color) ts.color = r.Color;
						ApplyRowFont(ts, r);
						ti++;
					}
				}
				else
				{
					Text t = _rowTexts[ti];
					if (!t.gameObject.activeSelf) t.gameObject.SetActive(true);
					if (t.text != r.Text) t.text = r.Text;
					if (t.color != r.Color) t.color = r.Color;
					ApplyRowFont(t, r);
					ti++;
				}
			}
		}
		for (int i = ti; i < _rowTexts.Count; i++)
			if (_rowTexts[i].gameObject.activeSelf) _rowTexts[i].gameObject.SetActive(false);

		if (_chartImage.gameObject.activeSelf != chartA) _chartImage.gameObject.SetActive(chartA);
		if (chartA) _chartImage.texture = OverlayChart.PartyTexture;
		if (_chartImageB.gameObject.activeSelf != chartB) _chartImageB.gameObject.SetActive(chartB);
		if (chartB) _chartImageB.texture = OverlayChart.TakenTexture;
		if (_chartImageC.gameObject.activeSelf != chartC) _chartImageC.gameObject.SetActive(chartC);
		if (chartC) _chartImageC.texture = OverlayChart.EnemyTexture;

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

	// Detail-view helpers (ParseRatio/ParseRel/ParseSrc/SortAgg/IsHealLike/IsReversal/AddWrapped)
	// moved to OverlayUGUI.Rows.Detail.cs.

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
			AppendDetailViewRows(rows, session, inBattle);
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

	// FindActor / ShieldAbsorbCount / AppendRosterRows moved to OverlayUGUI.Rows.Detail.cs.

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
