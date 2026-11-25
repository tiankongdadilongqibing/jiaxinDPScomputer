# DpsMeter 变更日志

> 本文件是 **DpsMeter 插件自己**的发布历史。
>
> ⚠️ 仓库根目录另有一个 `changelog.txt` —— 那是 **BepInEx 上游**的变更日志（插件部署在 BepInEx 目录树里，
> 所以文件跟着游戏根目录一起在），**与本项目无关，请勿修改它来记录 DpsMeter 的发布**。
>
> 每轮的完整设计说明见 `_dpsm_work/REFACTOR-BATCH-RNN.md`；本轮的状态与口径见
> `_dpsm_work/PROJECT-STATUS.md` 与 `_dpsm_work/HANDOFF.md`。
>
> 版本号单一来源：`_dpsm_work/src/BuildInfo.cs`（`DpsMeter.csproj` 的 `<Version>` 需手工同步）。

---

## 1.7.64 — 2026-11-26

**R116（审查收口：溢出普查 v2、图表终局/缩放重绘、代偿扫描自证、全字段守卫与并行负控去抖动）**：

- **`overflowCensus` 升级 `schemaVersion 1.1` / `method: published-vs-landed/2`**：
  - R114 切换 `Published = Landed` 后旧 `published` 与 `landed` 恒等；新增 `OverflowAccountingPolicy.LegacyPublished(nominal, result)` 并导出 `legacyPublished`（pre-R114 溢出记账反事实值），恢复三口径（`legacyPublished` / `nominal` / `landed`）独立可比。
  - 实测 1.7.63 导出 210 条溢出命中 `landed == lifeBefore` 210/210 精确成立，但受击后瞬时回血/复活（`lifeAfter > lifeBefore`，132 条）曾被误记为 `lifeMismatch`；新增 `OverflowAccountingPolicy.LifeHealedAfter` 与 `CorroboratesOversized`（瞬时回血时按 `landed == lifeBefore` 佐证、固定血池 `lifeAfter == lifeBefore` 仍按 `lifeDrop` 判定）并导出 `lifeHealed`。
- **`OverlayUGUI` 图表脏标记补全**：`inBattle` 状态切换（含战末 `true→false` 终局帧）与窗口尺寸变更（`Screen.width/height`）时置位 `_chartDirty`，避免图表停留在战末前 0.5 s 旧帧或旧尺寸。
- **`GivenShareRegistry` 扫描路径自证**：新增只读计数 `TrackedScans` / `FallbackScans`（`Reset()` 清零），随 `giveTalentRaw.shareTrackedScans` / `shareFallbackScans` 导出，可核验会话追踪单位优化与全局兜底触发次数。
- **离线守卫与工具链收口**：
  - `check_export_schema.py` 补全 `givenCopies.skipped`、`actors[].survival`、`actors[].profile`（含 `base`/`live`/`equips`/`skills`）、`skillTimeline.enemyRows`、`overflowCensus` v2（`legacyPublished`/`lifeHealed`）与 `giveTalentRaw.share*Scans` 校验及「未采到不得写出空壳」负例，`--selftest` **119 → 134**；对全量 97 份 1.7.62/1.7.63 实机导出 0 问题。
  - `tests/negative_control.py` 并行 worker 为 `dotnet build` 增加 `-nr:false -p:UseSharedCompilation=false` 消除 Windows MSBuild/VBCSCompiler 共享服务并发锁抖动，区分 `[BUILD-ERR]` 与 `[FAIL]`，构建错误自动重跑一次并落盘日志。
  - `battle_model.py` 新增 `--backtest` 回测模式（对比 L2 仿真期望直伤/时长与实测战报，输出全队偏差%、分角色 WAPE/MAE 与 P10–P90 命中数，`--selftest` 9→10）。
  - `n0_acceptance.py` 接入 `battle_digest`/`battle_model`/`deploy` 自检（44→**47** 条命令 / 76→**79** 条检查），同步 `tool_registry.json`（`in_pipeline=28`）与 `baseline-manifest.json`。
- **用例与负控**：`BehaviorTests` 1913 → **1920**（+7 `policy/overflow-accounting`），`negative_control.py` 351 → **354**（+3 `OverflowAccountingPolicy` 变异）。
- **部署**：`619,520 B` / SHA256 `66264B694720C6DD4E8EE76A703E672F12BA3EF2D77E6946E1D72F3182736F89`；回退锚 `_dpsm_work/deploy-backup/pre-r116-E9FDD125/DpsMeter.dll`。

## 1.7.63 — 2026-11-24

**R113 + R114 记账修复 + 三批工程与性能优化 + R115b 技能组与敌方技能轴补齐**（基于 70 份实机 1.7.62 导出确证）：

- **R113（异 `gi` 重复赋予去重）**：70 场 `1.7.62` 导出根计数 `givenCopies` 为 **hits 35,473 / sameGi 25,330 / diffGi 11,608 / unreadGi 0**（同一击可同时命中两桶，故 `sameGi+diffGi > hits`；其中带 `calc` 事件子集 `sameGi 23,890 / diffGi 11,579`）：同 `gi` 重复（如两位队友各挂 `被伤害+10%`）确实叠加，而异 `gi` 副本（如每周竞技场 `被伤害-50%` `gi=1/2`）游戏只认一份（去重后拟合由 33 击升至 3,895 击）。新增纯判据 `Policy/GivenConditionPolicy.IsDuplicateCopy(firstGi, gi)`（`gi < 0` 时 fail-open 保留），在 `CompositionProbe.Talents.cs` 授予者查询前跳过异 `gi` 副本并计入 `givenCopies.skipped`（注：27 份 `1.7.63` 实机导出因周常词条轮换暂未再次触发，`diffGi=0/skipped=0`，验证依据仍为上述 70 份 `1.7.62` 导出）。
- **R114（溢出命中改记落地值 `nominal - overflow`）**：70 场 632 次溢出实测证实，不论 `411001`（ショゴス）还是 `9999`（城塞/ネオン/T.O.W.E.R.typeR），`nominal - result == lifeBefore` 逐击精确成立。`OverflowAccountingPolicy.Published` 与 `Hooks/BattleObjectHooks.cs` 切换为发布 `Landed(nominal, result) = max(0, nominal - result)`；同步修正 `Policy/AbsorbWording.DamageTail` 与 `[OVERFLOW]` 日志文案。**口径注意**：自 1.7.63 起，`totals.dealt` / `actors[].dealt` / `events[].amount` 比游戏战报小一个溢出总量，游戏原生口径请读 `totals.dealtWithAbsorbed` / `events[].nominal`。
- **用例与负控**：R115 `BehaviorTests` 1891 → 1909、`negative_control.py` 343 → 349；R115b 补齐 `actors[].profile.skills[]` 与 `skillTimeline.enemyRows[]` 后增至 **1913 用例 / 351 变异**。
- **AI 战后评价与配装/配队支持（P1 + P2，手动开启）**：
  - **P1 离线战报简报（`_dpsm_work/battle_digest.py`）**：将 6–33 MB 原始导出与 `masterdata/` 压缩为 ~15 KB 面向 AI 的结构化 Markdown 简报（含多波次 `run` 合并、贡献与拐链矩阵、乘区/暴击/防减/溢出瓶颈检测、0 触发死词条告警、技能轴与 5 秒峰值爆发窗口对齐、同关 A/B 换装/换人 Diff、`--clip` 一键复制剪贴板）；默认零网络调用，仅在用户手动传入 `--eval` 且配置本地 gitignored `BepInEx/config/dpsmeter_ai.local.json` 时发起单次 AI 评价。
  - **P2 战前面板/白值装备/生存与主数据补采**：新增零新 Hook 的纯只读采集 `Model/ActorProfile.cs` + `Diagnostics/ActorProfileProbe.cs`，为 `actors[]` 增量导出 `survival`（最低/终局 HP%、阵亡时刻与次数）与 `profile`（基础/实战初始面板、职业/属性/站位与 `PlayerData.m_equipmentData` 白值装备）；`MasterDataDump.cs` 增补 `quest`、`quest_chapter`、`boss_quest`、`tower_quest`、`over_skill` 五张主表。
- **结算主线程去重与流式哈希**：`Aggregator.Finalize` + `EvidenceExtractor` 复用当场刚写出的 `exportPath` 与 `ContributionResult`，消除战斗结束时对 ~33 MB 导出的二次全量序列化与重复贡献重算；`ExportService.WriteAtomic` 改为 64 KB 分块流式 UTF-8 编码并同步增量计算 SHA256，消除写后回读与 LOH 字节数组拷贝。
- **悬浮窗空闲刷新与深拷贝优化**：`OverlayUGUI.SessionForView` 按 `BattleSummary` 引用缓存 `FromSummary` 视图对象（消除战斗外每秒 4 次深拷贝数千条事件）；`Tick` 增加脏标记门控，`Refresh` 原地更新活跃行文本，避免全池 `SetActive(false/true)` 抖动；并拆出 `OverlayUGUI.Rows.Detail.cs`。
- **战斗中去全局扫描**：`GivenShareRegistry.Rescan` 优先遍历活跃会话已追踪单位，仅在无活体引用时兜底 `Resources.FindObjectsOfTypeAll`。
- **R112 离线口径对齐**：`contrib/crosscheck.py`、`contrib/report_json.py`、`comparison_eligibility.py` 按版本（≥1.7.42）识别 `log-share/2`，1.7.62 实机导出交叉校验恢复 0 mismatch。
- **工程工具链升级**：`negative_control.py` 支持独立沙箱多进程并行与增量构建（`--workers` / `--changed`）；消除 `DpsMeter.csproj` / `check_docs_123.py` / `n0_acceptance.py` 硬编码绝对路径；新增 `_dpsm_work/deploy.py`、`build_release.py`、`status_snapshot.py` 与玩家日常预设配置 `_dpsm_work/dev.dpsmeter.player.cfg`。
- **磁盘清理**：清除 6 个旧 `deploy-backup` 目录中误拷的 `exports/`/`extract/`（保留全部 DLL 锚点与崩溃 `.bak`）及 792 个临时脚本，释放 **8.49 GB**。

## 1.7.40 – 1.7.62 里程碑摘要 — 2026-10-10 ~ 2026-11-16

> 详细逐轮记录与实测数据见 `_dpsm_work/PROJECT-STATUS.md` 与 `_dpsm_work/HANDOFF.md`。

- **1.7.62（R113+R114 探针）**：`calc.fold[]` 补充 `gi`/`cond`/`tptr`/`tdptr` 与根键 `givenCopies`；新增只读段 `overflowCensus`（`published-vs-landed/1`）。
- **1.7.61（R111）**：新增导出段 `skillTimeline`（含发动时刻、冷却合并、试触发计数与游戏内技能描述）。
- **1.7.60（R110）**：`contribution.actors[]` 补齐 `unattributedCredit`，四项恒等式闭合。
- **1.7.59（R108）**：`Policy/CalcRatePolicy.cs` 修复脱手持续伤害系数漂移并确保 `attackPower × ratio == power` 闭合。
- **1.7.58（R107）**：`Contribution.ReconciliationGap` 修正同队/回復反転口径不再产生假缺口。
- **1.7.56 – 1.7.57（R103/R105）**：F6 承伤明细合并治疗与耐久上限变化时间线（`hpTrace`），护盾行时间左置。
- **1.7.54 – 1.7.55（R102p/R102q）**：受击方 1006 赋予按 `InvokingCondition.Check` 逐击门控，同队 1060 伤害代偿限定城塞（kind `C`）。
- **1.7.50 – 1.7.53（R99–R101）**：护盾时间线自适应 50 ms 采样与导出段 `shieldTrace`（含盲区 `blindUnits`）、授予/静止段显示、`PairTrusted` 采信值佐证 `live-age`。
- **1.7.42 – 1.7.49（R92–R98）**：多键 `atkAdd` 授予拆分（`method: log-share/2`）、F6 明细增益逐条标明实算攻击力数值、护盾面板接入。

## 1.7.39 — 2026-10-10

**攻击力加算的归属 + 引用值实算（方案 B，转移口径）**：让那条素質的贡献真正落到施加者头上。

### 背景

用户报：「贡献表似乎依然没有统计到该角色的加攻」。1.7.37 的普查只证明了「可唯一归因」，
1.7.38 的探针拿到了口径证据，本轮据此改数值。

### 两场探针数据的三条确证结论

1. **引用型加算 = 系数 × 实时值，不是平加。**
   - `[賢導]トレイラ` 在 34 秒内 `life/def/mdef` 恒为 `21015/202/319`，而 `power` 随 `Rate+500`
     的有无在 6032 ⇄ 32087 跳。反解 `P=B(1+r/100)+a` 得 `B=5210.909` 与 `5210.984`，**差 0.0745**
     ⇒ 模型成立，且 `Rate` 是占**基础攻击力**的百分比。
   - 同签名内对 `x = def + mdef + 0.04*life` 回归 `power`，四个独立单位的斜率是
     **1.0202 / 1.0192 / 1.0207 / 1.0219** ⇒ 三项**逐 1:1 进入攻击力**。
   - ⇒ 旧代码把 `Actual100(/refCurrentDefense0)` 当 `+100` 是错的，量级差 10~100 倍。
2. **参照基的时刻不构成差异**：两场 399 行里 `snap*` 与 `live*` 完全相同。
3. **归属可用队伍限定的声明匹配唯一确定**：quest 411001 素質三项 `matched=15519`，唯一施加者
   `[闇惑]モネモネ`。`paramOwners` 证实素質的 `owner`/`keyOwner` 都记成持有者。

当量：quest 9999 素質贡献 ≈ 303,300（占我方总伤害的 33.3%），而 モネモネ 当时 `totalCredit`
仅 4,297.1。

### 变更

- `Model/AtkAddFold.cs`：`Compute` 新增 `holderDecls` 重载 —— 引用型按 `value/100 × RefValue`
  实算；「可匹配且持有者未声明」⇒ emit 成 grant fold。`SelfValues` 语义不变。
- `Composition/CompositionProbe.Chain.cs`：`FillRefValues`（复用已有读取，**零新增游戏读取**）、
  `HolderDeclaredKeys`。
- 新增纯策略 `Policy/AtkAddGrantPolicy.cs`（队伍限定的唯一声明匹配）。
- `Output/ContributionSession.cs`：新增 `ResolveGrantedAtkAdd(BattleSession)`，改事件数据本身，
  保证序列化文件与贡献段不会各说各话。
- 用例 1600 → **1629**；变异 280 → **284**。

### ⚠️ 兼容性

**导出形状未变**（`calc.atkAdd` 字段集固定），但**数值语义变了**：含引用型加算的历史数值不可比。
`contribution.schemaVersion` 仍 1.2。

### 部署

548,352 B / `3DB5A2A7E88C1890BC405C3D7DDFF69718BB790F8A29A4F548D1E36765F91C3F`；
回退锚 `_dpsm_work/deploy-backup/pre-r89-A145BA09/DpsMeter.dll`。

---

## 1.7.38 — 2026-10-09

**攻击力加算的取证探针（方案 E 的取证版）**。**只读、零钩子、不改任何已发布数值**。

新增顶层导出段 `atkAddProbe`（门控 ≥1.7.38）：对每个带攻击力加算的命中，**同时**记下
**攻击开始快照**与**命中时刻**两个瞬间的攻方 `耐久/物防/魔防`，加上插件发布的 `攻击力` 与加算明细
—— 哪个瞬间能复现 `攻击力` 就直接回答「参照基取哪一刻」。有界采样（总行 ≤256、每签名 ≤16），
恒等式 `hits == kept + dropped` 与 `kept == len(rows)` 由守卫断言；不可读一律 -1。
新增纯文件 `Model/AtkAddProbe.cs`。用例 1576 → **1600**；变异 277 → **280**。

部署 544,768 B / `A145BA09D7FB608DDE38AB8F253959694C324042629A4081C7A68B2851B7EBC2`；
回退锚 `_dpsm_work/deploy-backup/pre-r88-2DC8CA62/DpsMeter.dll`。

---

## 1.7.37 — 2026-10-09

**攻击力加算归因普查（方案 A）**：回答「那些被当成『持有者自己的增益』而留在自身列里的攻击力加算，
到底是谁声明的」。**不改动任何已发布数值**。

### 背景

用户报：モネモネ 的素質「編成時、味方ヴァイス全てに現在耐久の4%、現在物理/魔法防御の100%分の値を
攻撃力に加算する効果を付与する」的贡献不知被归给了谁。

排查结论：游戏对这类**团队级**授予，把 `ParamData.Owner` 写成**持有者本人**，于是
`Model/AtkAddFold.cs` 的 `giverKey == attackerKey` 判定把它当作自增益，fold 不 emit，数值静默留在
每个受益者自己的 `baseCredit`（「自身」列）—— **施加者一分都拿不到**。本场 `atkAdd.selfValues = 569`。

### 新增

- **导出新段 `atkAdd.selfDeclared`**（版本门控 ≥1.7.37）：把自增益按「我方谁能唯一声明」分成
  `matched` / `ambiguous` / `undeclared` / `noHolder` 四桶，给出候选施加者名单与被拒条目的候选名。
  两条恒等式由 `check_export_schema.py` 断言：
  `entries == values + dupKeyEntries`、`entries == matched + ambiguous + undeclared + noHolder`，
  另有跨段校验 `values == atkAdd.selfValues`。
- `src/Policy/AtkAddDeclarePolicy.cs`（纯）：两张**实测**映射表 —— 天赋类型码 6/8 ↔ `Rate`/`Actual`；
  引用码 51/52/53/54 ↔ `CurrentLife`/`CurrentPower`/`CurrentDefense`/`CurrentMagicDefense`。
  证据是被动自身的名称（例：刻印 id23「現在**物理防御**の50%分の値を攻撃力に加算する」`p=[50,0,53]`）。
- `src/Policy/AtkAddCensusPolicy.cs`（纯）、`src/Model/AtkAddCensus.cs`（纯）、
  `src/Output/AtkAddCensusWriter.cs`（不纯胶水）。

### 关键设计点

- **零新增游戏读取**：声明数据来自 `ActorStats.Roster[].Talents[]`（本来就导出成
  `actors[].abilities[].talents[]`），运行侧 `ReferenceType`/`ReferenceParam` 本来就已读到手，只是过去丢掉了。
- **队伍限定的声明匹配**：本内容是镜像战（同名角色两队都有）。限定队伍后，本场 8 组运行时加算键
  **我方内部每一条都唯一**；不限定则 `Actual|100|0|CurrentPower` 会因两队都有 トレイラ 而变成歧义。
- **`p[2] == 0` 表示「无引用」**，此时 `p[1]` **不是** ReferenceParam（ネフェスティス `p=[30,150,0]`
  实发 `Rate+30` 无 ref）。两侧都强制归 0，否则同一条声明永远匹配不上自己的运行项。
- **撞车一律落「不猜」**：两个我方单位声明同一条 → `ambiguous` + 保留候选名，照抄
  `Contribution.Resolve` / `NoteUnresolved` 的纪律。
- **未建模的码落 `undeclared`**：映射错会表现为可见的桶，而不是静默的错误归属。

### 未做

方向2 的 **(b) 引用值实算暂缓**：参照基的求值时刻（施加时 / 攻击开始时 / 结算时）**没有任何证据**，
硬做会造出「看似精确实则错位」的数。拿证据的正路是先新增一个「不含加算的攻击力」独立读数再打一场。
详见 `DpsMeter-0.9.0-r2/攻击力加算归因-可行性评估.md`。

### 闸门

构建 0 错误 0 警告；行为套件 **1576 用例 / 0 失败**；新增 **5 条变异负控全部 PASS**；
`check_export_schema --selftest` PASS；`check_docs_123` 117 份 / 0 损伤；工具注册表 PASS；
文档收敛 12/12 PASS；`repo_manifest --verify` drift=0。

---

## 1.7.36 — 2026-10-08

**F6 明细视图新增「承伤明细」视角（R85），并修掉它把没挨过打的角色也列进明细的缺陷（R86）。**

- **R85**：`F2` 在 输出明细 ⇄ 承伤明细 之间切换；承伤视角按承受伤害排序单位、`F7` 筛**来源**；
  视角判定抽成纯模块 `src/Ui/DetailPerspective.cs`；选中单位改按 `name#team` **键**保存
  （两个视角按不同口径重排同一份列表，用下标会悄悄换人）。
- **R86**（用户报「受击明细中错误地包含了大量根本没有承伤记录的角色」）：该页建单位列表分三步 ——
  ①先把会话里**所有我方 ActorStats**（含使魔）登记进候选表 → ②再补事件里出现过的单位 →
  ③**最后**才按事件累加。步骤①对**输出明细**是对的（没打出伤害也是真答案），但承伤明细是镜像页：
  没被打到的单位 `counts[key] == 0` 却仍留在列表里，于是进入 `F11`/`F12` 轮换与锚定条的 `n/N`。
  修法 = 累加后新增第 4 步，按**同一个计数**过滤列表；判定抽成纯函数
  `DetailPerspective.Listable(bool taken, int eventCount)`。
- **输出明细行为一字未动**；F3「受击来源拆分」页经排查不受影响。
- 用例 1544→1546。

## 1.7.35 / 1.7.34 — 2026-10-07/08

- **1.7.34（R84）**：F3「受击来源拆分」页一页只印一个角色 —— 表格上方新增可点的**角色列表**
  （每个名字一段、选中的带 `▶`、每行 5 个折行），页面求和行改名 `全队合计`，选中态存
  `TakenActor.Key` 而非下标。
- **1.7.35（R85 的版本号）**：与 1.7.36 同批发布，见上。

## 1.7.33 / 1.7.32 / 1.7.31 — 2026-10-07

- **1.7.33（R83）**：F3 页两处显示缺陷 —— 占比列各加宽一格（`100.00%` 恰好 7 个显示列而 `PadL`
  不给填满的格子补位，击数 `2` 曾与它贴成 `2100.00%`）；桶子表金额列名 `金额` → `伤害`。
- **1.7.32（R82）**：面板上已印出来的快捷键条目变成鼠标可点（新建纯模块 `Ui/HotkeyBarText.cs`）；
  键盘行为一字未动，无新配置键。
- **1.7.31（R81）**：F3 页六个子表标签行各一种鲜艳颜色（只改显示层）。

## 1.7.30 / 1.7.29 — 2026-10-07

- **1.7.30（R80）**：受击来源拆分的两个可用性缺陷 + 一个真缺陷 —— ①战斗结束后仍能看；
  ②删掉 `MaxBuckets = 64` 的折叠与页面三个上限，`takenBreakdown.schemaVersion` 1.0 → **1.1**；
  ③**R79 写出的导出整体不是合法 JSON**（`JsonText.Str` 六处漏了首尾引号），已修并用
  `System.Text.Json` 回读字节钉死。
- **1.7.29（R79）**：新增**受击来源拆分** —— 每个单位挨的伤害分别来自谁/什么；新顶层导出段
  `takenBreakdown`（`method by-event/1` / `basis nominal`），F3 页面。

## 1.7.26 – 1.7.28 — 2026-10-06/07

围绕「超量命中」的判定与正名：

- **1.7.28（R78）**：「被吸收/无效化」改称「超出剩余耐久 / 目标剩余耐久」，运行日志 `[ABSORB]` → `[OVERFLOW]`。
- **1.7.27（R77）**：`[ABSPROBE] sum` 的族群划分修正，另立 `ovzAll=`，补上 `none=`/`full=` 计数。
- **1.7.26（R76）**：把「被吸收」从推断改成判定 —— 定律 `res == max(0, nominal − lifeBefore)`，
  798/798 条可读读数成立、0 违例；两个已发布字段互换。
- **1.7.25（R75）**：「被吸收/无效化」探针（先读后命名）；障壁类 Harmony 补丁**默认关闭**且不进 `PatchAll`。

## 1.7.16 – 1.7.24 — 2026-10-04/06

技能时间表与战斗钟：

- **1.7.24（R74）**：校准仪读数单位修正（初动改读 `m_firstCoolTimeFrame`）+ 拒因具名 + `[CLOCK] calib` 行。
- **1.7.23（R72）**：战斗钟原点修正真正落地（在创建 session 处对齐 + 原点未定案前扣住开局事件再重放）。
- **1.7.22（R71）**：战斗钟原点对齐到游戏自己的战斗开始（补回开局那 0.90 s）。
- **1.7.21（R70）**：时间表只统计我方（三路统一团队判据 `SkillSidePolicy`）。
- **1.7.20（R69）**：调用 ≠ 发动 —— 把 24 次试触发印成 24 次发动的缺陷。
- **1.7.19（R67）**：连发标记改「并N条M格」，奥义/特殊换到命令层通道。
- **1.7.18（R66）**：技能发动时刻做成悬浮窗的一页（`F4` 换岗）。
- **1.7.17（R65）**：实机数据证伪 R63 的 ×30 —— 删掉错数与被证伪的规则。
- **1.7.16（R64）**：直接读自动技能（`Skill` 侧实例 + 充能 + 发动时刻）。

## 更早

1.7.11 及更早的历史见 `_dpsm_work/RELEASE-1.7.11-ACCEPTANCE.md`、`_dpsm_work/SESSION-STATE.md`
与 `git log`（提交信息按 `RNN(<版本>): <主题>` 命名）。
