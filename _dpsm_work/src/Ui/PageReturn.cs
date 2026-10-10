using System.Collections.Generic;

namespace DpsMeter;

/// <summary>
/// R96: ONE RETURN SLOT PER PAGE -- the store behind every 返回 entry in the overlay.
///
/// WHY IT EXISTS. Until R96 the four pages that remember where they were opened from (F6 明细, F3 受击来源
/// 拆分, F5 贡献表, F4 技能时间表) shared ONE field, `OverlayUGUI._viewBeforeDetail`. Opening any of the
/// other three FROM the detail page therefore overwrote the detail page's OWN return target with `Detail`,
/// and the F6 bar's `F6返回` entry then ran `View = _viewBeforeDetail` -- setting the view to the page it
/// was leaving. The button looked dead, which is exactly what the user reported
/// ("点击返回回不到悬浮窗主页面", 2026-10-11).
///
/// WHY IT IS A SEPARATE PURE TYPE. The store is a handful of lines, but the VERDICT it carries -- "the slots
/// are independent, and a slot may never point at the page it belongs to" -- IS the bug, and
/// `Ui/OverlayUGUI.cs` is not compiled into the behaviour suite, so a shared field there could never be held
/// to anything (the same lesson R95a learned one round earlier). Here it can, and the mutation
/// `page-return-slots-are-shared` is what proves the case bites.
///
/// Generic over the view type so the caller keeps `ViewMode` (a nested enum of `OverlayUGUI`) and this file
/// stays free of it, which is what keeps the rest of `Ui/` pure.
/// </summary>
internal sealed class PageReturnSlots<T>
{
	private readonly Dictionary<string, T> _slots = new Dictionary<string, T>();

	/// <summary>Remember where `page` was opened from. Only ever called on ENTER, with the view that was on
	/// screen at that moment.</summary>
	public void Remember(string page, T current)
	{
		if (page == null) return;
		_slots[page] = current;
	}

	/// <summary>
	/// Where `page` returns to.
	///
	/// `own` is the view `page` itself shows. A slot holding `own` is UNUSABLE and falls back instead of
	/// being honoured: honouring it is what turned the F6 bar's `F6返回` entry into a no-op, and a 返回 that
	/// cannot leave its page is worse than one that goes to the default page. `fallback` (the overlay's main
	/// page) is also used when the page has no slot at all, so a fresh session cannot restore a view nobody
	/// asked for.
	/// </summary>
	public T Recall(string page, T own, T fallback)
	{
		if (page == null) return fallback;
		T value;
		if (!_slots.TryGetValue(page, out value)) return fallback;
		if (EqualityComparer<T>.Default.Equals(value, own)) return fallback;
		return value;
	}
}
