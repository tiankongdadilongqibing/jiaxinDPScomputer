using DpsMeter;

namespace BehaviorTests;

internal static partial class Cases
{
	/// <summary>
	/// R96: every overlay page that has a 返回 entry remembers where it was opened from, and those memories
	/// must be INDEPENDENT.
	///
	/// The defect this pins (user report 2026-10-11, "点击返回回不到悬浮窗主页面"): F6 明细, F3 受击来源拆分,
	/// F5 贡献表 and F4 技能时间表 all wrote ONE field, `OverlayUGUI._viewBeforeDetail`. Opening any of the
	/// other three FROM the detail page therefore set the detail page's own return target to `Detail`, and
	/// the bar's `F6返回` entry then ran `View = Detail` -- the page it was leaving. The button looked dead.
	///
	/// The second verdict is the safety net: a slot that holds the page's OWN view is refused rather than
	/// honoured, so no future mistake in the remembering side can ever turn a 返回 into a no-op.
	///
	/// Both live in a pure type because `Ui/OverlayUGUI.cs` is not compiled into this suite -- a shared field
	/// there could never be held to anything, which is why the bug survived four rounds of that page's work.
	/// </summary>
	internal static void PageReturnCases(Runner r)
	{
		r.Group("ui/page-return");

		// ---- the slots are independent -------------------------------------------------------------------
		PageReturnSlots<int> slots = new PageReturnSlots<int>();
		const int Roster = 0, Chart = 1, Detail = 2, Contribution = 3, Timeline = 4, Taken = 5;

		r.True("a-page-that-was-never-opened-returns-to-the-fallback",
			slots.Recall("detail", Detail, Roster) == Roster);

		slots.Remember("detail", Chart);
		r.True("a-remembered-page-returns-to-where-it-was-opened-from",
			slots.Recall("detail", Detail, Roster) == Chart);

		// THE case: F3 is opened from the detail page, which is exactly what used to overwrite F6's target.
		slots.Remember("taken", Detail);
		r.True("opening-another-page-from-the-detail-page-does-not-move-the-detail-pages-own-return",
			slots.Recall("taken", Taken, Roster) == Detail
			&& slots.Recall("detail", Detail, Roster) == Chart);
		slots.Remember("contribution", Detail);
		slots.Remember("timeline", Detail);
		r.True("all-four-pages-keep-their-own-slot",
			slots.Recall("detail", Detail, Roster) == Chart
			&& slots.Recall("taken", Taken, Roster) == Detail
			&& slots.Recall("contribution", Contribution, Roster) == Detail
			&& slots.Recall("timeline", Timeline, Roster) == Detail);

		// Re-opening the same page moves only ITS slot.
		slots.Remember("taken", Chart);
		r.True("re-opening-a-page-moves-only-that-pages-slot",
			slots.Recall("taken", Taken, Roster) == Chart
			&& slots.Recall("detail", Detail, Roster) == Chart
			&& slots.Recall("contribution", Contribution, Roster) == Detail);

		// ---- a slot may never point at the page it belongs to ---------------------------------------------
		// This is the state the shared field produced for F6; even if it is reached again by some other
		// route, the 返回 entry must still leave the page.
		PageReturnSlots<int> stuck = new PageReturnSlots<int>();
		stuck.Remember("detail", Detail);
		r.True("a-slot-holding-the-pages-own-view-is-refused",
			stuck.Recall("detail", Detail, Roster) == Roster);
		r.True("refusing-that-slot-leaves-the-other-pages-alone",
			stuck.Recall("taken", Taken, Roster) == Roster);

		// ---- degenerate input ------------------------------------------------------------------------------
		PageReturnSlots<int> degenerate = new PageReturnSlots<int>();
		degenerate.Remember(null, Chart);
		r.True("a-null-page-name-is-inert-on-both-sides",
			degenerate.Recall(null, Detail, Roster) == Roster
			&& degenerate.Recall("detail", Detail, Roster) == Roster);
	}
}
