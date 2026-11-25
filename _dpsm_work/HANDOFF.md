# HANDOFF —— 协作智能体交接书

> 生成时间:2026-10-03 深夜(当日:1.5.3 → 清空旧导出/整理文档 → 20:54 场 1.5.3 验证通过(§7.2.75)
> → 1.5.4 贡献归因第一步实机验收(§7.2.78)→ **1.5.5 实机验收:两条归因 100%、contrib 未归因池 0.0%**
> (§7.2.80)。**现状/待办/目标见 §9c**;1.5.2 实机场在 `export_archive_20261003.zip` 里)
> 读者:接手协作的智能体。**这份文件是自包含的**:先读完它,再按第 10 节去查细节。
> 纪律:本文件里的每个数字都必须能在磁盘上复算出来。若你的结论与本文件冲突,**先复算,再改本文件**,
> 不要凭印象覆盖。
> 例外(2026-10-03 用户明示):旧战场的原始导出已清空,仅 3 份 1.5.3 证据战场留存于
> `_dpsm_work\export_archive_20261003.zip`(2.2MB,回环校验过)。历史小节的旧数字以记录为准;
> **新数字从下一场起照原纪律执行**(已兑现:20:54 场,§7.2.75)。

> **现状补充(2026-11-26 R116, 1.7.64 上线)**:线上 DLL = `66264B694720C6DD4E8EE76A703E672F12BA3EF2D77E6946E1D72F3182736F89`(619,520 B;替换前 = `E9FDD125167E9466E95040D472831C901CEA60C80D6B68002A41428EC50FD9A6`,619,008 B,备份 `_dpsm_work/deploy-backup/pre-r116-E9FDD125`)。**版本号 1.7.63 → 1.7.64**。①`overflowCensus` 升 **`schemaVersion 1.1` / `published-vs-landed/2`**(新增 `legacyPublished` 反事实值与 `lifeHealed` + `CorroboratesOversized`,瞬时回血/复活不再误报 `lifeMismatch`);②`OverlayUGUI` 战末与窗口缩放置脏 `_chartDirty`;③`GivenShareRegistry` 导出 `giveTalentRaw.shareTrackedScans`/`shareFallbackScans`;④`check_export_schema.py` 补全全部 1.7.63/1.7.64 新字段守卫(`--selftest` **119→134**),`negative_control.py` 修复 Windows 并行构建抖动并分离 `[BUILD-ERR]`/`[FAIL]`,`battle_model.py` 新增 `--backtest` 回测模式,`n0_acceptance.py` 接入 `battle_digest`/`battle_model`/`deploy` 自检(**47 条命令 / 79 条检查**),刷新 `baseline-manifest.json`。**数据口径统一**:70 份 1.7.62 `givenCopies` 根计数汇总为 **hits 35,473 / sameGi 25,330 / diffGi 11,608 / unreadGi 0**(带 `calc` 子集 23,890 / 11,579;27 份 1.7.63 导出 `diffGi=0/skipped=0`);1.7.63+ 的 `totals.dealt` 为落地伤害,游戏战报口径为 `totals.dealtWithAbsorbed`。`contribution` 仍 **1.2**、`takenBreakdown` 仍 **1.1**、`skillTimeline` 仍 **1.0**。用例 **1913→1920**、变异 **351→354**、构建 0 警告 0 错误、崩溃 `.bak` 未变(`2E1819F24E45` / `F7FF1EB8A779`);**语料 986 份**(411001×31 / 9999×303 / 其余 652)。
> **现状补充(2026-11-25 R115b, 1.7.63 技能组与敌方技能轴补齐)**:线上 DLL = `E9FDD125167E9466E95040D472831C901CEA60C80D6B68002A41428EC50FD9A6`(619,008 B;替换前 = `8974C1D7E05A7FF47413F7F39D579CAE1FA163867920073D2161AA677D04FB8C`,615,424 B,备份 `_dpsm_work/deploy-backup/pre-r115b-8974C1D7`)。**版本号仍 1.7.63**:补齐敌我双方 `actors[].profile.skills[]` 完整技能组快照(含运行期结算文案 `desc`,覆盖未发动技能)、`skillTimeline.enemyRows[]` 敌方技能发动轴(F4 面板与 `rows[]` 仍仅我方)、`_dpsm_work/battle_digest.py` §7 完整技能说明与 §7.5 PvP 双边对比,并将 `_dpsm_work/deploy.py` 改为 Win32 `CreateToolhelp32Snapshot` 直调(21 ms,防 `tasklist` 挂死)。`contribution` 仍 **1.2**、`takenBreakdown` 仍 **1.1**、`skillTimeline` 仍 **1.0**。用例 **1909→1913**、变异 **349→351**、构建 0 警告 0 错误、崩溃 `.bak` 未变(`2E1819F24E45` / `F7FF1EB8A779`);**语料 960 份**(411001×31 / 9999×279 / 其余 650)。
> **现状补充(2026-11-25 R115, 1.7.63 上线)**:线上 DLL = `8974C1D7E05A7FF47413F7F39D579CAE1FA163867920073D2161AA677D04FB8C`(615,424 B;替换前 = `DEA8E93442D13788F86235DAE87E001520EB995623A06B4608A08A1A9C56485A`,599,552 B,备份 `_dpsm_work/deploy-backup/pre-r115-DEA8E934`)。**版本号 1.7.62 → 1.7.63**。基于 70 份 1.7.62 导出确证落地:①R113 异 `gi` 重复赋予去重(`GivenConditionPolicy.IsDuplicateCopy`,diffGi 11,579 击拟合 33→3,895,sameGi 23,890 击保持叠乘,新增 `givenCopies.skipped`);②R114 溢出命中改记落地值 `Published = Landed(nominal, result)`(632 溢出击逐击满足 `nominal - result == lifeBefore`);③三批工程优化(结算单次序列化+流式 SHA256、悬浮窗缓存/脏刷新、R112 离线 `log-share/2` 0 mismatch、并行负控、`deploy.py`/`build_release.py`/`status_snapshot.py`);④AI 战后评价 P1+P2(手动触发 `_dpsm_work/battle_digest.py`、零新 Hook 补采 `actors[].survival`/`profile` 及 `quest`/`quest_chapter`/`boss_quest`/`tower_quest`/`over_skill` 五张主表)。`contribution` 仍 **1.2**、`takenBreakdown` 仍 **1.1**、`skillTimeline` 仍 **1.0**。用例 **1891→1909**(**147 组**)、变异 **343→349**、构建 0 警告 0 错误、崩溃 `.bak` 未变(`2E1819F24E45` / `F7FF1EB8A779`);**语料 959 份**(411001×31 / 9999×278 / 其余 650)。
> **现状补充(2026-11-16 R113+R114,探针轮)**:线上 DLL = `DEA8E93442D13788F86235DAE87E001520EB995623A06B4608A08A1A9C56485A`(599,552 B;替换前 = `D0546FEF0393EF2C66EE9BD473199992F640EE60CD12F620B611CBD96713E802`,593,408 B,备份 `_dpsm_work/deploy-backup/pre-r113-D0546FEF`)。**版本号 1.7.61 → 1.7.62**。**用户两条反馈**(11-16 23:03)已定位:①本周竞技场减伤 50% 在受击方 `m_giveTalentData` 里是**同一条的两个副本**(`gidx` 1/2、条件 `GiveTalent(1)`/`GiveTalent(2)`,游戏 `Check` 两条都成立),插件两份都乘(0.25)而游戏只认一份(0.5)⇒ 12 场 1,852 条命中 `residual` 恰 2.000、去掉一份后 832 条回到 1.000;②溢出命中的「伤害」是 `BattleObject.Damage` 的返回值 = 溢出量(R76),明细逐条行、`dealt`、`totals.dealt` 记的都是它(实测 ショゴス nominal 576,015 / 发布 76,015 / 命中前 Life 500,000)。**本轮只加只读探针**:`calc.fold[]` 的 given 步带 `gi`/`cond`/`tptr`/`tdptr`,`giveTalentRaw` 条目带 `tptr`/`tdptr`,新根键 `givenCopies`;新段 `overflowCensus`(1.0 / `published-vs-landed/1`)。**未改任何已发布数值**(contribution 1.2 / takenBreakdown 1.1 / skillTimeline 1.0)。用例 **1875→1891**(**144 组**)、变异 **339→343**、schema `--selftest` **116→119**;构建 0 警告 0 错误;历史 104 个 `.bak` 哈希未变。**语料 889 份**(411001×25 / 9999×214 / 其余 650)。**下一步**:用户打一场竞技场 → 读新导出 → 定 R113 去重键(同 tid、不同 `gi` 只折一份;同 `gi` 的重复仍相乘,已有 1006/-10 反例)与 R114 口径(游戏口径 nominal / 落地 nominal−res),再改记账复测。
> **现状补充(2026-11-01 R111)**:线上 DLL = `D0546FEF0393EF2C66EE9BD473199992F640EE60CD12F620B611CBD96713E802`(593,408 B;替换前 = `436A573DBE77EDB4ECA39899A10DFF76B2BC29640672115EDC1F40E6BBC9B1A1`,590,848 B,备份 `_dpsm_work/deploy-backup/pre-r111-436A573D`)。**版本号 1.7.60 → 1.7.61**。**用户需求(11-01 11:21)**:「1. 导出里加一个 skillTimeline section,我去打一场;2. 当前是否能获取我方每一位参与战斗角色的技能效果的完整描述?」。**交付**:新增导出段 `skillTimeline`(`src/Output/SkillTimelineWriter.cs`;段自述 `schemaVersion` **1.0** / `method` **skill-activation/1**)。`rows[]` 每个(单位, 技能, 类型)一行:`t[]` = **保留**的发动时刻(战斗钟秒,两位小数)、`merged` = 距上一次不足「该技能自身冷却」而被并进同一行的次数(**从不静默丢弃**)、`tries` = **没执行**的调用数(无时刻,不落 `t`;R69 口径)、`cool`/`n`/`events`/`cells`/`med`/`ch[]` 与 F4 页同义,`desc` = 游戏自己的 `Skill.Description` 文本 —— **主数据表里没有奥义/特殊文本,只有发动那一刻读得到**,这就是第 2 问的答案(换行折成一行、按 `DescChars` 截断)。`attemptRows[]` 只带 `unit`/`skill`/`kind`/`type`/`count`(试触发没有时刻);段头另带 `cmd`/`skl`/`tries`/`foreign`/`dropped`/`droppedAttemptRows`/`clockShift` 七个计数,所以「一行都没有」与「功能没开 / 钩子没命中」不会长成一个样子。**与 F4 页同一计算**:行来自 `SkillTimelineProbe.Groups()`,它调的就是页面用的 `SkillTimelinePolicy.Group` + `ApplyAttempts`,文件与屏幕不会各说一套。**audit only**:`taken`/`contribution`/`takenBreakdown` 与全部已发布数值一字未动。**守卫**:`check_export_schema.py` 自 1.7.61 起**要求**该段并校验字段类型、计数非负与 `desc` 截断长度,`--selftest` **116/116**。用例 **1852→1875**(**143 组**)、变异 **333→339**(6 条 `skilltimeline-*` 全部红在具名用例);构建 0 警告 0 错误;验收 `acceptance_r111` = **44 条命令 / 76 条检查 / 0 项不一致**(唯一非零 = 既有的 `crosscheck(batch)` exit 1,具名允许);**顺带修好 R106 清库后遗留的 7 项自检夹具** —— `v150_validate` / `contrib/compare` / `decision_report` / `comparison_eligibility` / `pairtrusted_impact` / `contrib.tests.test_gate` / `check_p2a…` 的自检夹具仍指向已被删除的 2026-10-04 活导出(acceptance_r101 之后没人跑过全量验收),现统一回落到冻结快照 `_dpsm_work/batch_inputs/rf0`;`check_given_fold_coupling.py` 的「`ctx.Add("vic","given",…)` 恰好一次」与 R102 的第二条登记(1060 代偿)冲突,已改为「**每条登记各自在自己的 `if (applyToChain)` 门内、且紧跟着自己的乘法**」(`--selftest` 9/9);`negative_control.py` 的 `shield-grant-rows-hidden` 因 R105 改了行形态而 find 0 次,已改成当前行文本并单独复跑转红。崩溃 `.bak`(1.0.48 / 1.0.49)哈希未变(`2E1819F2…` / `F7FF1EB8…`)。活语料 `exports\` **738 份**(411001×22 / 9999×78 / 其余 638;1.7.61×2 / 1.7.60×616 / 1.7.59×22 / 1.7.58×97 / 1.7.57×1)。**命名注意**:本段的源码与守卫注释把这一轮标成 `R101 (1.7.61)`,与已提交的 **R101(1.7.53 / PairTrusted)** 同名但不同轮 —— 以版本号 **1.7.61** 为准。**实机已验证(2026-11-01 22:45–22:50 两场,1.7.61)**:`battle_411001_20261101_224707…-002`(120.00 s)写出 `rows 14 / attemptRows 5`,段头 `cmd=46 / skl=22 / tries=17 / foreign=0 / dropped=0 / clockShift=1.13`,且**计数自洽**:`cmd = Σn(43) + Σmerged(3)`、`skl = Σn(22)`、`tries = Σtries = ΣattemptRows.count(17)`;14 行 `desc` **全部非空**(44–158 字,`DescChars=160` 未截断);我方 10 个单位 7 个有行,另 3 个是召唤/非 Character(`紫の幽霊` / `大いなる クトゥルフ` / `邪悪なる死のカラス`,与 R99a 的「读不到」同一类);另一场 `battle_9999_20261101_224508…-001`(1.97 s)**`rows=0` 但 `foreign=35`** —— 「没有行」与「功能没开」在段头计数上是分得开的。两份导出 `check_export_schema.py` 均 **problems=0**;411001 那场的证据包 `extract_20261101_225014_q411001_battle-end` 经 `extract_verify.py --bundle` **VERDICT=PASS**(3 文件哈希、fold 28,912 与重算一致、DLL 593,408 B)。**既有遗留(非本轮引入)**:离线核心仍写 `log-share/1`,而插件自 1.7.42 起写 `log-share/2` ⇒ `contrib.crosscheck` 在 1.7.61 导出上报 1 项 `MISMATCH contribution.method`(数值全对)、`comparison_eligibility` 把 `actor_credit` 判 **REJECTED**;这就是 `CONTRIBUTION-TABLE-REPORT.md` 里那条已知遗留,拟作 R112 处理。
> **语料现状(2026-10-20 R109 复核)**:线上 `exports\` 现有 **120 份**、**27 个任务**(411001×17 / 试炼场 9999×21 一律 `not_comparable`;302xxx 系列 25 个任务占 82 份,单任务 1–20);版本分布 1.7.59×22 / 1.7.58×97 / 1.7.57×1;R106 曾按用户要求清库(1077 份历史版本 → 4.3 MB,未备份);**本项目的推理一律读冻结快照 35 份,不引用活目录**。**本项目的推理一律读冻结快照 35 份,不引用活目录**。**本项目的推理一律读冻结快照 35 份,不引用活目录**。
> **现状补充(2026-10-21 R110)**:线上 DLL = `436A573DBE77EDB4ECA39899A10DFF76B2BC29640672115EDC1F40E6BBC9B1A1`(590,848 B;替换前 = `5B0D6C711CEF9A2532550D6D76C6EE578C80F6A6EBE99FE6A24B6BB8E09E9236`,590,336 B)。**版本号 1.7.59 → 1.7.60**。**问题(R109 发现)**:`contribution.actors` 的 `baseCredit + selfRuleCredit + receivedAssist == directDamage` 在 **131 / 647 行**不成立。**根因(已用数据证死)**:`Contribution.Compute` 里 `owner == null` 的 fold 份额只进 `st.Unattributed`,**没有进 `Self` / `Received`** —— 而那部分仍是该攻击者「打出的伤害」。逐文件核对:**各 actor 缺口之和 == −`unattributedDamage`,差值恒为 0**(如 −17,136,268.8 vs 17,136,268.8)。**修法**:`ContributionActorRow` 与本地 `Credit` 加 `Unattributed`,`owner == null` 分支同时累加;导出加可选键 `actors[].unattributedCredit`(为 0 不写,缺省即 0);守卫把三项恒等式改成 **四项**(`base+self+received+unattributed == direct`),1.7.60 之前无该键的行退化为「信用不得超过伤害」的界(对任何版本都成立)。用例 **1847→1852**(`extract/census` 5 例)、变异 **+1**(`actor-row-drops-the-unattributed-part`);构建 0 警告 0 错误;备份 `_dpsm_work/deploy-backup/pre-r110-5B0D6C71`;崩溃 `.bak` 未变;语料 **120 份**。
> **现状补充(2026-10-20 R109 复测)**:线上 DLL 仍 = `5B0D6C711CEF9A2532550D6D76C6EE578C80F6A6EBE99FE6A24B6BB8E09E9236`(1.7.59,**本轮无插件改动**)。**R108 实机通过**:1.7.59 的 22 份导出 / 24,885 条命中里 `attackPower×ratio≠power` 的**真实违例 = 0**(1.7.58 为 6.2%、1.7.57 为 2.4%);`calc.powLocked` 4,654 条;493 个「同攻击者+同计算威力」组中 **483 组(98%)系数已稳定**,余 10 组是同一威力被两个不同技能共用。**守卫修正**:R108 加的 calc 恒等式未计 `ratio` 只写 2 位小数的四舍五入(3784/7574=0.4996→"0.50" 差 3),会对每份 1.7.59 导出误报;已改为 `max(2, power×1e-4, attackPower×0.005+1)`,`--selftest` 仍 **107/107**。**新发现(非本轮引入)**:`contribution.actors` 的 `base+self+received == directDamage` 在 **131 / 647 行**不成立(中位偏差 0.86%、p90 11.7%、最大 62.7%),**1.7.58 起就存在**(104/439),集中于 411001(82 行);守卫现在会在最新导出上报这一条,**待单独一轮定位**。
> **现状补充(2026-10-19 R108)**:线上 DLL = `5B0D6C711CEF9A2532550D6D76C6EE578C80F6A6EBE99FE6A24B6BB8E09E9236`(590,336 B;替换前 = `F15442BEAAC313CF9730A0616AB4C0A440CB46D523DD514860BDCD2FA1E3B7F5`,589,824 B)。**版本号 1.7.58 → 1.7.59**。**用户问题**:同一个技能打出的伤害**系数漂移严重**(实测同一 `计算威力 18,960` 在连续 1 s tick 上被读成 `攻击力 9,480 / 4,740 / 3,160` ⇒ 系数 `2.00 / 4.00 / 6.00`);该技能是**脱手持续伤害**,威力在出手时锁定、只与出手时攻击力有关。**根因**:①`calc.ratio` 存的是 `pow / 原始读到的攻击力`,而 `calc.attackPower` 存的是**校正后**的显示值 ⇒ 导出三元组自相矛盾(全语料 **18,214 / 47,149 = 38.6%** 命中 `attackPower×ratio ≠ power`);②`SamePowerAttack` 要求同一 (威力, 攻击力) 重复 **≥3 次**才定档,而脱手 DoT 每次 tick 读到的攻击力都不同,**永远凑不满 3 次** ⇒ 校正不触发、系数逐击漂移。**修法**:新增纯层 `Policy/CalcRatePolicy.cs`(`RatioFor(power, shownAttack, fallback)` 保证三元组闭合;`PowLocked(distinctReads >= 2)` 识别锁定);`CompositionProbe.Chain` 记每个威力的**首读**与**不同读数个数**,锁定且无多数档时把基准钉在**首读**(最接近出手时刻),并输出「脱手/锁定」说明;导出新增可选键 `calc.powLocked` / `calc.powReads`;守卫加这两个键的类型校验 + **1.7.59 起**的 `attackPower×ratio == power` 恒等式(每份只报一次)。用例 **1840→1847**(新组 `export/calc-rate` 7 例)、变异 **+2**(`calc-ratio-keeps-the-raw-read` / `pow-locked-on-one-read`);schema `--selftest` 仍 **107/107**;构建 0 警告 0 错误;备份 `_dpsm_work/deploy-backup/pre-r108-F15442BE`;崩溃 `.bak` 未变;语料 **98 份**(302xxx 82 / 411001 13 / 9999 3)。
> **现状补充(2026-10-18 R107)**:线上 DLL = `F15442BEAAC313CF9730A0616AB4C0A440CB46D523DD514860BDCD2FA1E3B7F5`(589,824 B;替换前 = `0A994E98E2E286CD4757048009A7A2CFBEB601B9B118346542A7A73F237DD45D`,589,824 B)。**版本号 1.7.57 → 1.7.58**。**问题**:无参 `check_export_schema.py` 对 quest 9999 恒定报 2 条恒等式(`analyzable+outside+self != totalsDealt`、`taken != dealt+unattributed`)。**根因(实测 `battle_9999_20261018_141957`)**:`totals.dealt` 是游戏对每个 actor 的 `DamageDealt` 求和,**不含** same-team(回復反転)桶 —— 那一击没有攻击者,游戏只把它记进 `totals.taken`。实测 `analyzable 4,493,843 + outsideTeam 4,406,566 = 8,900,409 = totals.dealt` 精确;`+ selfTeam 1,837,481 = 10,737,890 = totals.taken` 精确。**守卫两条公式错在把 selfTeam 算进 dealt**;插件 R61 的 `ReconciliationGap` 同样多减了 selfTeam,于是每场有回復反転的战斗都发布一个**恰好等于该桶**的假 gap(−1,837,481),与字典自己写的公式(`totalsDealt − (analyzableDealt + outsideTeamDealt)`)矛盾。**修法**:①守卫改为 `analyzable+outsideTeam == totalsDealt` 与 `taken == dealt + selfTeam + unattributed`,并在恒等式成立时校验 `reconciliationGap == 0`;②插件 `Contribution.ReconciliationGap` 去掉 `SelfTeamDamage`;③离线 `contrib/report_json.py` 同口径;④字典补 R107 更正块。用例 **1835→1840**(新组 `export/contribution-ledger` 5 例)、变异 **+1**(`ledger-gap-subtracts-self-team`);schema `--selftest` 仍 **107/107**(1.2 夹具口径同步修正);构建 0 警告 0 错误;备份 `_dpsm_work/deploy-backup/pre-r107-0A994E98`;崩溃 `.bak` 未变;语料 **1 份**(R106 清库后)。
> **现状补充(2026-10-18 R105)**:线上 DLL = `0A994E98E2E286CD4757048009A7A2CFBEB601B9B118346542A7A73F237DD45D`(589,824 B;替换前 = `8CEE323E47816CC70DF82F2DF43FD83A6E90D524B782E153A42E6D7A5E8F77AD`,589,824 B)。**版本号 1.7.56 → 1.7.57**。**用户需求**:「受击明细」里护盾量发生变化时,把变化发生的时间放到行首(左侧)。**改动(纯排版)**:`Ui/DetailPerspective.cs` 的 `AbsorbLine` / `ShieldGrantLine` 由 `1. t=12.4s   护盾 -N` 改为 `t=12.4s  1. 护盾 -N` —— 授予与吸收共用同一块,左缘对齐才可扫读;**数值、字段名、schema 一字未动**。用例 **1834→1835**(新增 `ui/shield-timeline/the-change-time-leads-the-row`)、变异 **+1**(`shield-row-puts-the-ordinal-first`,改回序号在前即红);构建 0 警告 0 错误;备份 `_dpsm_work/deploy-backup/pre-r105-8CEE323E`;崩溃 `.bak`(1.0.48/1.0.49)哈希未变;语料 **1077 份**(9999×223 / 411001×107)。
> **现状补充(2026-10-16 R103)**:线上 DLL = `8CEE323E47816CC70DF82F2DF43FD83A6E90D524B782E153A42E6D7A5E8F77AD`(589,824 B;替换前 = `0CF9775C97F2EFB716E37255806A1BDA1999D64A57224A2BA8AC654F9C616D60`,584,704 B)。**版本号 1.7.55 → 1.7.56**。**用户需求**:在 F6「承伤明细」里把当前角色的**治疗事件**与**血量上限(耐久)变化事件**也显示出来,与受击合并成一条时间线。**治疗**本就有事件(`type="heal"`,带 victim/attacker/amount),只是没显示;**上限变化此前根本没被记录** —— 插件每秒读 `Life`/`MaxLife` 算 `hpPct` 却把 `MaxLife` 丢掉。修法:新增 `Model/HpTrace.cs`(纯:只在**变化**时落行,含 baseline/unchanged/rise/fall/unreadable/cap)+ `Runtime/HpTraceRegistry.cs`(仿 `ShieldTraceRegistry`,搭在已有 Tick、**零新增 Harmony 补丁**、200ms 节流、只读我方单位 `BattleObject.MaxLife`);`Ui/DetailPerspective.cs` 加 `TimelineKind`/`HealLine`/`MaxHpLine`/`TimelineHeader`(纯、可测);`Ui/OverlayUGUI.Rows.cs` 的承伤明细把 dmg+heal+上限变化按 (t,kind) 合并成一条逐条列表(仍 20 秒分页;heal 行「← 来源 回复 +N」、上限行「上限 旧 → 新 (+Δ)」);**输出明细不变**。导出新增 `hpTrace` 段(`schemaVersion 1.0`/`method sampled-maxlife/1`;audit only,不动已发布数值),`check_export_schema.py` 加 `hpTrace` 校验 + 2 条自测(**105→107**)。用例 **1802→1834**(`policy/hp-trace` 22 + `ui/detail-timeline` 9 + `export/hp-trace` 1)、变异 **+2**;构建 0 警告 0 错误;备份 `_dpsm_work/deploy-backup/pre-r103-0CF9775C`;崩溃 `.bak` 未变;语料 **741 份**(9999×210)。**已复测(2026-10-16)**:新增 310 份 1.7.56 导出**全部含 `hpTrace`**(2123 单位 / 4943 变化,`delta==to−from` 零违例、`dropped=0`、`unreadable` 仅出现在召唤物/失效对象);F6 面板的「回复/上限变化」行仍需实机确认。
> **现状补充(2026-10-14 R102q 修正)**:线上 DLL = `0CF9775C97F2EFB716E37255806A1BDA1999D64A57224A2BA8AC654F9C616D60`(584,704 B;替换前 = `0CFE2226C090F6F76A601E0DDFE0E08623E22AB72C3C848A73F8FFC3A9E2D74B`,584,192 B)。**版本号 1.7.54 → 1.7.55**。**用户发现 R102p 的一处误识别**:受害者 `T.O.W.E.R.typeR` 身上出现了不属于它的「伤害代偿-30%(赋予)」。查明 R102p 的 1060 折叠**按队扫描、误加到所有队友**;实测(6 场 quest 9999、2143 命中)按 `CharacterInfo.KindLabel` 拆分:**城塞(kind `C`)含 1060 拟合 168/340、去 1060 仅 33/340**;而 **`P` 玩家单位含 1060 仅 2/1803、去 1060 达 971/1803** ⇒ **1060 伤害代偿只作用于城塞(kind `C`)**(塔替城塞代偿),不该加到 `P` 单位。修法:`Policy/GivenConditionPolicy.cs` 新增纯判定 `SubstitutionAppliesTo(kind)`(`kind == "C"`,其余含不可读一律 false = 不发明减伤);`Runtime/GivenShareRegistry.cs::TierFor` 先取 `CharacterInfo.KindLabel(victim)`、非 `C` 直接返回 0。**只影响被伤害折叠**(schema 一字未动:`contribution` 1.2 / `takenBreakdown` 1.1)。用例 **1794→1802**(新组 `policy/given-sub-scope` 8 例)、变异 **+1**(放开 scope 至全 kind → 红在 `player-kind-is-out-of-scope`);构建 0 警告 0 错误;备份 `_dpsm_work/deploy-backup/pre-r102q-0CFE2226`;崩溃 `.bak` 未变;语料 **722 份**(9999×191)。**已复测**(`battle_9999_20261014_235338`,1.7.55):36 处 1060 折叠**全部落在城塞(kind `C`)**,非 `C` 单位 **0** 处;`P` 单位(T.O.W.E.R.typeR 137 击 / レヴナント 67 击)已无 1060、拟合 70 / 58;城塞含 1060 拟合 21/36。
> **现状补充(2026-10-13 R102p 步骤C 落地)**:线上 DLL = `0CFE2226C090F6F76A601E0DDFE0E08623E22AB72C3C848A73F8FFC3A9E2D74B`(584,192 B;替换前 = `3AC408EA430AEB8B990EB6E16B08DE33DE9604DE8B28959D5A2001CB6B620499`,581,120 B)。**版本号 1.7.53 → 1.7.54**,R102 主链条缺陷(城塞把三条授予 `1006 被伤害-` 30/60/90 **全乘** ⇒ 恒定 0.028,而游戏只叠成立子集)**已修**。修复落在 `Composition/CompositionProbe.Talents.cs::GivenTalentDamage`:①逐条对 1006 授予读 `InvokingCondition.Check(victim,null)`,**为假即跳过该条**(只乘成立子集),**读失败/null 一律保留**(fail-open,绝不发明跳过);②循环末尾再按**同队 `1060 伤害代偿` 的 active 档**叠一层(T.O.W.E.R.typeR,按 over-skill 选 30%/60%;新缓存 `Runtime/GivenShareRegistry.cs` 每 16 次受击重扫一次——全局 `FindObjectsOfTypeAll` 不能逐击跑;tier 0 ⇒ 倍率 1.0 = 无分担,fail-open)。决策抽成纯层 `Policy/GivenConditionPolicy.cs`(`Applies` / `SubstitutionTier` 取**最大** active p / `SubstitutionFactor`=`1-p/100`,0 与越界恒 1.0),新配置键 `General/GivenCondition`(默认 true;关掉即回到全乘旧行为,便于隔离回归),新增计数 `GivenCondSkipped`/`GivenCondErrors`/`GivenSubFolded`。**这会改变城塞本体的已发布被伤害倍率**(从错误恒定 0.028 改为逐击的游戏口径,此为修复目的;`1060` 档以折叠照 `given#sub/1060/<tier>` 照例出现在 events),但 **schema 一字未动**(`contribution` 仍 1.2、`takenBreakdown` 仍 1.1,守卫 selftest 105/105,无新导出段);9999 本已 `not_comparable`。判定层(既有 `usable` 拒绝)与既有键名 `given#i/ty/v` 一字未改,失败仍合计进 `GivenErrors`。用例 **1776→1794**(新组 `policy/given-cond-applies` / `policy/given-sub-tier` / `policy/given-sub-factor` 18 例)、变异 **+3**(丢 null-fail-open / 1060 档取最小 / 倍率翻符号,各自红在具名用例);构建 0 警告 0 错误;备份 `_dpsm_work/deploy-backup/pre-r102p-3AC408EA`;崩溃 `.bak` 哈希未变;**已实机复测**(`battle_9999_20261014_002831`):城塞 162 命中的被伤害倍率逐击取 `0.04/0.07/0.16/0.28/0.49`(= InvokingCondition 门控后的 1006 单档 × 同队 1060 代偿档 30/60 组合),**不再恒定 0.028**;**47/162 命中 residual≈1.0**(knownMult 精确复现游戏口径;旧恒定 0.028 反事实为 0/162、均值 10.9×);`chkError` 空、`entryReadErrors=0`、`shareErrors=0`(Check 门控零异常)。语料因此 **701 份**(9999×170)。
> **现状补充(2026-10-13 R102n 诊断)**:线上 DLL = `3AC408EA430AEB8B990EB6E16B08DE33DE9604DE8B28959D5A2001CB6B620499`(581,120 B;替换前 = `10B01B25FA56D13D39B853FFFB3969C7FAF9F6B74A053DF56EC32E4410832FCE`,580,096 B)。**诊断轮,版本号仍 1.7.53**,不改任何已发布数值。R102m 首场(`battle_9999_20261013_231937`,90 s)**验证 `shares` 段可用**:74 次扫描、0 错误,抓到 `T.O.W.E.R.typeR` 的两条 1060(`p=30/60`)与 `active`(该天赋 cond 的 `Check` 结果),**over-skill 档位确实在 30%↔60% 间切换**(team1:`p=30 active=True` n=40 / `p=60 active=True` n=9)。但**状态区间互相重叠**(30%-active 与 60%-active 的 t 范围交叉)⇒ 无法与命中逐刻对齐。R102n 因此**再加 `shareTimeline`**:把同队 1060 状态按**签名去重**成时间线(`{n, firstT, lastT, sig}`,`sig`=`name|team|p|active` 子句排序后 `;` 连接)。schema 加 `GIVERAW_SHARETL_KEYS`(可选)+1 条自测。守卫 selftest **105/105**;行为测试 **1776/1776**;备份 `_dpsm_work/deploy-backup/pre-r102n-10B01B25`。
> **现状补充(2026-10-13 R102m 诊断)**:线上 DLL = `10B01B25FA56D13D39B853FFFB3969C7FAF9F6B74A053DF56EC32E4410832FCE`(580,096 B;替换前 = `C32C4E06305E3400CD07D38345A7079F0F2D13ADEF46F00EF9B37B4115549055`,578,560 B)。**诊断轮,版本号仍 1.7.53**,不改任何已发布数值。**用户线索完全确认**:城塞的 -30%/-60% 是**同队「分担」单位 `T.O.W.E.R.typeR` 的 `1060 伤害代偿`**(该单位 `taken`=1,267,341,城塞仅 6,383),按 `IsOverSkillActivated` 选档。R102m 探针新增 **`shares`** 段:用 `Resources.FindObjectsOfTypeAll(Il2CppType.Of<BattleObject>())` 枚举战斗单位(节流 1 s/次),对**受击方同队**每个单位走 `bo.m_ability → ab.m_data.m_talents` 找 `1060`,记录 `{name,team,p(30/60),active=该天赋 cond 的 Check 结果,n,firstT,lastT}`;头部加 `shareScans`/`shareErrors`。schema:`GIVERAW_SHARE_KEYS`(可选,存在即校验)+1 条自测。守卫 selftest **104/104**;行为测试 **1776/1776**;备份 `_dpsm_work/deploy-backup/pre-r102m-C32C4E06`。
> **现状补充(2026-10-13 R102k 诊断)**:线上 DLL = `C32C4E06305E3400CD07D38345A7079F0F2D13ADEF46F00EF9B37B4115549055`(578,560 B;替换前 = `3DD4C0856C099FEB108841AD884ADC2AB2A266D19C6B31DA8BBD00D7A18DB77F`,578,560 B —— **两版字节数相同,别用大小判版本**)。**诊断轮,版本号仍 1.7.53**,不改任何已发布数值。R102j 首场(`battle_9999_20261013_221818`,长战斗 t 到 ~66 s)结论:① **`own`/`ocraw` 全空** —— 城塞的授予条目 `GiveTalentData.ownerAction` **就是 null**(entryReadErrors=0,不是抛异常),「逐条读授予者」不通;② **`chk` 逐刻门控 60%/90% 档**:chk 由 `{90}` 切 `{60}`(t=43.83)时,生效集**同步**由 `{30,90}` 切 `{30,60}`;③ 但 **30% 档仍未被 `chk` 解释**(`chk(30)` 恒 0,而 30% 有时应用有时不应用)—— 与「30/60 属 1060 伤害代偿、按 `IsOverSkillActivated` 门控」一致。离线判据:`{30}∪chk-true` 命中 **65.6%**(干净事件 39.5%),现行工具 **0.0%**。本场 `variantsDropped=96` ⇒ 探针上限不足,R102k 放宽 `MaxVariantsPerVictim` 12→**32**、`MaxCapturesPerVictim` 64→**160**(长战斗不再截断)。守卫 selftest **103/103**;行为测试 **1776/1776**;备份 `_dpsm_work/deploy-backup/pre-r102k-3DD4C085`。
> **现状补充(2026-10-13 R102j 诊断)**:线上 DLL = `3DD4C0856C099FEB108841AD884ADC2AB2A266D19C6B31DA8BBD00D7A18DB77F`(578,560 B;替换前 = `8A9918EB569475F5F3A0179A89B82CC6D9158BCBC1381746AC6D704F7523049C`,578,048 B)。**诊断轮,版本号仍 1.7.53**,不改任何已发布数值。**用户线索命中**:城塞的 -30%/-60% 不是 1006,而是 **`1060「伤害代偿」`**(`TalentNames.cs:90`;`T.O.W.E.R.typeR` 潜在两条 1060,p=30/60,cond `IsOverSkillActivated(0/1)`)——由 OVER SKILL 门控;只有 -90% 是 1006。**授予者是 `ホルテウス`**(`givenApplies`:`addTalent owner=ホルテウス guest=城塞` @ t=8.03/9.5/12.33),而城塞减伤**恰在 t=12.33 由 `{60}` 切到 `{30}`** ⇒ **授予时刻 = 生效档切换时刻**。⇒ 机制是**授予驱动**(每次新授予替换当前生效档);插件把 `m_giveTalentData` 累积的多条**全乘** ⇒ 0.028,是根因。R102j 探针新增两条 **`ownerAction`** 列:每条目 dump 授予者(`own`)与**授予者自身的激活条件**(`ocraw`,`TalentAction.m_activateCondition`),用于定位「当前生效档」是否可读。步骤 B2 计划见 `DpsMeter-0.9.0-r2/R102-步骤B2-实施计划.md`。守卫 selftest **103/103**;行为测试 **1776/1776**;备份 `_dpsm_work/deploy-backup/pre-r102j-8A9918EB`。
> **现状补充(2026-10-13 R102g 诊断)**:线上 DLL = `8A9918EB569475F5F3A0179A89B82CC6D9158BCBC1381746AC6D704F7523049C`(578,048 B;替换前 = `1F8149CD8DC5E65309275E588F432706CF9CB9E98DE1B4436ECD9A331493AE10`,577,536 B)。**诊断轮,版本号仍 1.7.53**,不改任何已发布数值。R102g 修正 R102f 的 `Check` 调用并加诊断:**R102f 的 `Check(bo, null)` 在每条目上都抛异常**(`entryReadErrors`≈450,之前 0),`chk=False` 是**探针失败**而非游戏判定(而 `CheckLimit` 正常,`lim` 全 True)。本轮:①`Check` 参数由 `default(Il2CppSystem.Nullable<int>)` 改为 `new Il2CppSystem.Nullable<int>()`;②新增头部键 **`chkError`** 记录**首个 `Check` 异常的类型+消息**(≤220 字),一次重打即可定位。另:把 `craw`/`chk`/`lim`/`raw` 从 schema **必填改为可选**(`GIVERAW_ENTRY_OPTIONAL`/`GIVERAW_VARIANT_OPTIONAL`)——R102e 旧导出(有 `craw` 无 `chk`)与更早导出(无 `craw`)因此仍合法(**契约随数据走**)。**实测**(5 场 9999,`battle_9999_20261013_0050xx/0052xx`):城塞条件**逐击求值**已由 `raw` 恒定 + 两城塞不同子集坐实;子集 `{30,90}`/`{60,90}`/`{30,60}`/`{30}`/`{60}` 随时间切换。守卫 selftest **102/102**(+1 可选/3 类型错);行为测试 **1776/1776**;备份 `_dpsm_work/deploy-backup/pre-r102g-1F8149CD`。
> **现状补充(2026-10-13 R102f 诊断)**:线上 DLL = `1F8149CD8DC5E65309275E588F432706CF9CB9E98DE1B4436ECD9A331493AE10`(577,536 B;替换前 = `8D8AAF065DFC3ADD209D4684F776C01D7CF846F6673C26C31E615E856F3E5FF2`,577,024 B)。**诊断轮,版本号仍 1.7.53**,不改任何已发布数值(contribution 仍 1.2;taken/takenBreakdown 一字未动)。R102f 给 `giveTalentRaw` 探针再加**游戏自身判定**列:每条目 **`chk`** = `InvokingCondition.Check(受击方bo, null)`(游戏对「这条授予此刻是否成立」的判定)、**`lim`** = `CheckLimit(TalentData)` —— 目的是**绕开** `option=42`/`GiveTalent` 语义的解码,**直接问游戏**。关键 API(扩展 IlDump 解出参数类型后):`InvokingCondition.Check(BattleObject, Nullable<Int32>)` / `(BattleObject, CharacterDataBase, Nullable<Int32>)` / `(CharacterDataBase, Nullable<Int32>)`;`CheckCondition(AbilityTrigger, ref CheckDataSet, Nullable<Int32>)`;`CheckDataSet{battleObject, characterData}`。**R102e 首场已坐实**(battle_9999_20261013_002255):两只**同结构**城塞应用**不同**子集(team1=`{30,90}`、team2=`{30,60}`),而 `raw=3` 全程恒定 ⇒ **列表没变、游戏确实按条件逐击求值**(排除「工具缓存旧列表」);且 `{30,90}` 对任何单一计数**非单调**(k=1、k=3 满足而 k=2 不满足)⇒ **不是** vanguard 计数阈值,差异来自 `GiveTalent` 的**实例相关**状态。守卫 `check_export_schema.py` 加 `chk`/`lim` 列 + 1 条自测(**101/101**);行为测试 **1776/1776**;备份 `_dpsm_work/deploy-backup/pre-r102f-8D8AAF06`。步骤 B 计划见 `DpsMeter-0.9.0-r2/R102-步骤B-实施计划.md`。
> **现状补充(2026-10-12 R102e 诊断)**:线上 DLL = `8D8AAF065DFC3ADD209D4684F776C01D7CF846F6673C26C31E615E856F3E5FF2`(577,024 B;替换前 = `18E213B61174D07493BB02197DCB5CCE79EE9742BEF851E2F06A9C136259EB88`,576,512 B)。**诊断轮,版本号仍 1.7.53**,不改任何已发布数值(contribution 仍 1.2;taken/takenBreakdown 一字未动)。R102e 继续 R102 的 `giveTalentRaw` 探针:①每条目新增 **`craw`** —— 把 `AbilityRoster.CondText` 漏读的 `AbilityTrigger.option`(比较符,一个字符串列表)与 `GetDistinctionNumber()` 一起导出,格式 `t{type}/n{num}/o{option}/d{dist}`、子句以 `;` 连接,使 ==/>=/</<=/Or/Mod 可区分;②每变体新增 **`raw`**(未截断的 `m_giveTalentData.Count`);③受害者键由**名字**改为**名字+队伍**(修掉两只同名城塞被合并的缺陷);④捕获上限 6→**64**、变体上限 4→**12**(跨过城塞 t≈41.87 s 的授与集翻转)。**本轮决定性复核**(battle_9999_20261012_223344,城塞 vicKey=12):减伤集在 t≈5.87–40.03 为 `{30,90}`(0.07)、**t≈41.87 起翻转为 `{60,90}`(0.04)**;而城塞自身 `hpPct` 全程 **969–1000**、team1 **零单位归零** ⇒「同队存活前卫数」是**常量**,不可能驱动翻转 ⇒ 原「按 `AliveFriendVanguardCount` 阈值每击跳过」方案**被证伪**(详见 `DpsMeter-0.9.0-r2/R102-城塞被伤害条件门-根因.md`)。离群值 `?0.1119/?0.0641` 已拆清为攻击者 ムスクーマ 暴击 1.6× 的分解假象(导出 `e.crit=false` 的独立小 bug),减伤子集本身未变。守卫 `check_export_schema.py` 同步加 `craw`/`raw` 列 + 2 条自测(100/100);行为测试 1776/1776;备份 `_dpsm_work/deploy-backup/pre-r102e-18E213B6`。
> **现状补充(2026-10-12 R102 诊断)**:线上 DLL = `18E213B61174D07493BB02197DCB5CCE79EE9742BEF851E2F06A9C136259EB88`(576,512 B;替换前 = `13212FFBA6E51109...`,569,856 B)。**本轮是诊断轮,版本号仍是 1.7.53**,不改任何已发布数值(contribution 仍 1.2;taken/takenBreakdown 一字未动)。新增 `src/Diagnostics/GiveTalentRawProbe.cs` 与导出根键 `giveTalentRaw`(可选段):每次命中把受击方 `m_giveTalentData` 的**原始条目**(type/param/give/isDeleted/触发时机 tt/range/AbilityTalent id/激活计数/`Talent.IsGiven`/**触发条件 cond**/TotalActivateCount/IsRangeSelf 等 range 谓词)连同折叠一起 dump,用于定位「城塞(quest 9999)被伤害-60% 被工具相乘、游戏不乘」的判别字段。**实测**(4 场 9999、171 次城塞命中):只乘 -30%&-90%(0.07)才复现游戏口径(剩余倍率 1.000),0 次符合工具的全乘(0.028)。
> **现状补充(2026-10-11 R101)**:插件 **1.7.53**(线上 DLL = `13212FFBA6E511098E8FA93AF74EA205EE907EFCF63B913E1E56271ABD5A82FF`,569,856 B;替换前线上 = `D30B79C4AAA3A377EBFE5596D036DBD24569F63C7DBC67D322AE084443DC7D33`,569,856 B —— **两版字节数相同,别用大小判版本**)。R101 是用户裁定**「另起一轮修插件」**后落地的唯一一处改动:R100 深挖 T3 守卫时顺带查出一个**真发现** —— `src/Model/CalcBreakdown.cs` 的 `PairTrusted` 只认 `live-same`/`value`,**漏了「live-age + 值佐证」**,而它唯一的消费者是 `src/Policy/AttributionPolicy.cs:97-102` 的 `RecordContradictsComposition`(经 `src/Aggregator.Stats.cs:226-235` 决定**是否丢弃借来的伤害明细记录**,即 `source`/`calcHitType`/`calcEffectId`/`crit`/`skills[]` 是否采信),后者在 `:88-91` 自述的 R62 教义是「要么此刻正对该受害者执行,要么由伤害值佐证」⇒ **代码比自己的教义窄**。现在谓词是 `get { return Pair == "live-same" || Pair == "value" || (Pair == "live-age" && PairCorroborated); }`。**语料量测**(659 份活导出、507,951 条 `dmg` 命中;`la` 15,290 / `la_pc` 恰 **6**):`fifo`/`""` 的 `PairCorroborated` 构造上恒假(`src/Aggregator.Attribution.cs:138` 只在 `ExactValue` 时置真),新子句对它们**不可能**生效;那 6 条正是 R100 查过的六份 1.7.49 302004、t≈0.9 s 的溢出命中,记录侧与 composition 侧 hitType **同为 2** ⇒ **`wouldReject = 0`,没有任何一条既有判据翻转**;`src/Output/Contribution.cs` 从不读这个旗标 ⇒ **已发布分账数值与导出形状一字未动**(`contribution` 仍 1.2)。用例 **1769→1776**(新组 `policy/pair-trust` 7 例,末例钉住「佐证的 live-age 现在能触发 R62 拒绝门」)、变异 **319→322**(丢佐证子句 / 信任未佐证的 live-age / 连 fifo 一起信任,各自红在具名用例),`_dpsm_work/recon_probe/Program.cs` 加 `corroborated live-age PairTrusted` 检查(探针看不到 `internal` 的 `AttributionPolicy`,拒绝门由行为用例覆盖);源码未增删文件(现 134 个 .cs,不含 obj/bin);构建 0 警告 0 错误;备份 `_dpsm_work\deploy-backup\pre-r101-D30B79C4`。**仍未做**:`live-age + 值佐证` 与 `value` 是两条路、两种标签,是否合成一种标签属呈现议题。
> **现状补充(2026-10-11 R100)**:插件 **1.7.52**(线上 DLL = `D30B79C4AAA3A377EBFE5596D036DBD24569F63C7DBC67D322AE084443DC7D33`,569,856 B;替换前线上 = `F4DA31D2B5047FD66FF0A144AFFD5363C6012098EF28FB52503DADFCEAD65EFD`,568,320 B)。R100 修的是用户拿 F6 承伤明细截图问的**「某角色的护盾记录看起来大量缺失,而另一个角色的护盾从战斗开始到结束一直在变化」**。**结论:采样器一条都没漏,缺的是显示** —— 护盾块只印**下降**(吸收),**上升(授予)与静止段一个字都不印**,于是「早早挂上护盾、很久以后才第一次挨打」的单位读起来就像「护盾只存在于最后 21 s」。**实测**(quest 411001,1.7.51,メアリー / key=11):该场 `[BARPROBE]` 的 **10 行 = trace 的 10 个样本 = 5 次上升**(t=2.87/19.53/29.43/72.40/82.40 → 11,985/18,975/19,065/19,455/19,542)**+ 5 次下降**(t=78.73/82.10/88.73/92.00/99.23 → 5,500/7,000/7,000/7,000/5,542,末条护盾转 off),`dropped=0`、`unreadable=0`;而 t=29.43→72.40 共 **43 s** 她的护盾恒为 19,065 —— **一次都没被打中**(同期 エヴァラス 被打 14 次)。**修法(纯层;渲染器不进行为套件)**:`Model/ShieldTrace.cs` 新增 `ShieldGrant{T,Life,GapSeconds}` 与 `Grants`(**上升也记一条**,与下降样本共用 `MaxSamples` 上限);`Ui/DetailPerspective.cs` 新增 `ShieldRows(grants,absorbs,readingsIntact)`(两表按时间**归并**,**同刻授予优先**)、`ShieldGrantLine`(形如 `3. 29.4s   护盾 授予 19,065   此后 43.0s 无变化   (来源不可读)`)、`ShieldBlockVisible`、`ShieldBlockTitle`(标题由 `—— 护盾吸收(采样推得;共 N 条 · 合计 T;来源不可读) ——` 改为 `—— 护盾时间线(采样推得;授予 G 次 · 吸收 M 条 · 合计 T;来源不可读) ——`),`NoTakenLine` 增加第三种情形(护盾被授予过、一次都没被打到)。**静止段的标注是条件性的**:采样只在**值变化**时落行,所以「43 s 没有记录」只在**本场没有任何读失败**时才等于「值没动」—— 判定由调用方传 `Unreadable == 0`,并在纯函数里被变异钉住。**不改任何已发布数值、不改导出形状**(`contribution` 仍 1.2、`takenBreakdown` 仍 1.1、`shieldTrace` 段仍 1.1 / `sampled-barrier/1`)。用例 **1751→1769**(新组 `ui/shield-timeline` 18 例)、变异 **314→319**(另修好三条在 R99a/R97 之后漂移的旧条目:`shield-rise-recorded-as-a-hit`、`shield-unreadable-reading-becomes-an-absorption`、`detail-taken-list-keeps-units-with-no-record` —— 它们的 find 文本还引用着已删除的字段与旧谓词,全量负控会以「find 0 次」报错)、源码 **135 个 .cs**。线上 `exports` 写本文时已 **655 份**。备份 `_dpsm_work\deploy-backup\pre-r100-F4DA31D2`。**顺带修好 `recon_probe` 的两处 R92 同源漂移**:`_dpsm_work/recon_probe/Program.cs:583` 的 schema 断言仍在等 `method=log-share/1`(R92 起已是 `log-share/2`),`_dpsm_work/recon_probe/ReconProbe.csproj` 漏编 `_dpsm_work/src/Model/AtkAddCensus.cs` 与 `_dpsm_work/src/Policy/AtkAdd{Declare,Grant,Value}Policy.cs`(探针 CS0246 编译失败,`n0_acceptance` 的 `recon_probe` 项因此非零);两处修好后 `ReconProbe` = `ALL CHECKS PASSED`。**R100 复跑 `n0_acceptance` 时唯一一项不一致(`selftest/pairtrusted` exit 1)已查清并修好**:六份 quest 302004 导出(1.7.49,各 1 条域内 `pairTrusted=false`)形态完全相同 —— 多趟任务 `run.seq=1` 的第二趟开打 **t≈0.9 s** 时那一击打在**本趟注册表不认识的对象**上,导出写 `victim="?"`,于是 `sameTarget` 无法比对、配对只能落 `live-age`,而 `calc.pairTrusted` 只认 `live-same`/`value`(`src/Model/CalcBreakdown.cs:265`)⇒ 即便 `pairCorroborated=true`(伤害值已佐证这一击)也记不可信;全语料 **4,526 条**域内不可信命中里除这 6 条**全部在训练场 9999**(quest 411001 一条都没有)⇒ **T3/T3c 的域界定过宽,不是插件配对门的缺陷**。`_dpsm_work/pairtrusted_impact.py` 因此新增 `unresolved_victim()` 与 `untrusted_in_domain_hits()`,`T3` 改成**只容忍「受害者不可解析 且 值佐证」这一种**(其余仍红),并新增 `T3d` 把容忍的代价**量出来而不是赦免**:6 份导出上 B 口径移动 **315,190.53 / 2,097,531.16 = 15.03%** 池,且**恰好等于这 6 击的 fold 池**(逐位相等);`--selftest` **11 → 12 例**。附带一个**真发现(未改)**:`PairTrusted` 不采信 `PairCorroborated`,比 `src/Policy/AttributionPolicy.cs:90` 自述的 R62 教义窄,所以「受害者不可解析但值已佐证」的命中会被任何采信该旗标的消费者当作不可信(本例代价 15.03% 池);是否放宽该旗标属插件行为改动(需另起一轮)。**仍未做**:读取非 Character 单位的护盾(interop 无此路径,R99a 已具名 `blindUnits`)、护盾授予者归因与逐击精确吸收量(需开 `Debug.AbsorbProbeHooks`)、把护盾吸收计入承伤(独立议题,会动已发布数值)。
> **现状补充(2026-10-11 R99a)**:插件 **1.7.51**(线上 DLL = `F4DA31D2B5047FD66FF0A144AFFD5363C6012098EF28FB52503DADFCEAD65EFD`,568,320 B;替换前线上 = `8EFB9681516CB5F0944C6E39D9B0F4A13AAAAC7CA6CEB9390565EDF2C0948CBE`,567,296 B)。R99a 是**用户打完一场后拿新导出核对**的结果 —— **R99 的修复成立,同时查出一个新的结构性盲区**。**① 修复成立**:quest 401001(120 s)那一场,`shieldTrace` 记到 **3 个单位 / 69 条吸收**,`unreadable=0`、`dropped=0`,恒等式 `absorbed == Σ absorbs[].amount` **逐单位精确成立**(0 个不符)。**② 遗漏机制被直接证实**:吸收呈**连击簇**——每组 5 击、组内金额**完全一致**(5×2500 / 5×4000 / 5×7000),组内间隔 **0.1–0.25 s**(69 条里 **37** 条落在这个带)。把 200 ms 窗口内的下降并成一行做反事实重算,**同一场只会报 61 条而不是 69 条** —— 这正是用户看到的「只有一部分」。**③ 新的结构性盲区(本轮重点)**:本场我方 **10 个单位里只有 7 个能读到读数**;`紫の幽霊` / `大いなる クトゥルフ` / `邪悪なる死のカラス` **从未产出任何读数**(独立探针 `[BARPROBE] sum … notChar=1676` 与「10 个单位里 3 个非 Character」吻合)。读取路径只有 `TryCast<Character>()` → `Character.Barrier`,而 **`BattleObject` 根本没有 `Barrier` 成员** —— 用一次编译试验证实(`bo.Barrier` 报 `CS1061: "BattleObject"未包含"Barrier"的定义`),**所以没有第二条路**。⇒ 若游戏给这三个单位挂了护盾,插件**结构上看不到**。R99a 因此把「采样器看过谁、谁读不到」写进导出:新增 `sampledUnits` 与 **具名的 `blindUnits`**,段 `schemaVersion` 由 1.0 升到 **1.1**(1.7.50 的导出仍合法:契约随数据走,与 `takenBreakdown` 的 1.1 同一手法)。顺带修掉守卫自身一个缺陷:`bool` 是 `int` 的子类,旧写法把 `everActive:true` 判成类型错误,新增 `_typ_ok` 只在期望 bool 时接受 bool。用例 **1749→1751**、变异 **312→314**、源码 **134 个 .cs**。线上 `exports` 写本文时已 **654 份**。备份 `_dpsm_work\deploy-backup\pre-r99a-8EFB9681`。**仍未做**:读取非 Character 单位的护盾(interop 无此路径)、护盾授予者归因与逐击精确吸收量(需开 `Debug.AbsorbProbeHooks`)。
> **现状补充(2026-10-11 R99)**:插件 **1.7.50**(线上 DLL = `8EFB9681516CB5F0944C6E39D9B0F4A13AAAAC7CA6CEB9390565EDF2C0948CBE`,567,296 B;替换前线上 = `E12FA084F486C8C9DBFDA1F4D8ED72BA0ADAA42241FBE577DA337924A2AE77D1`,563,712 B)。R99 是用户第三次报**「护盾显示依然存在遗漏」**后的排查与修复。**先说清为什么前两次都没能查实**:护盾值只存在于**内存时间线**(`Runtime/ShieldTraceRegistry`)+`[BARPROBE]` 日志行,而 `Output/RuntimeLog.Init()` **每次启动都删除** `dpsmeter_runtime.log`;**实测** 09:40:34 启动的那份日志里 `[BARPROBE]` 行 **0** 条,而当天 02:00–08:00 的 **435 场**对局全躺在 `exports\` 里、且**没有任何护盾字段**(整份 JSON grep `バリア`/`Barrier`/`shield` = 0)。也就是说这个功能**从来无法事后核对** —— 这正是同一症状被反复上报的原因。R99 因此做三件事:**①** 不可读读数不再算一次观测(`Model/ShieldTrace.cs` 的 `Add`):旧实现把它当占位样本追加,既让 `LifeAt` 在那一瞬及其后一段答「无护盾」,又让它成为**下降基线**,于是**下一次真实下降**因 `_prevActive` 为假被整个丢掉 —— 实测形态 `10000(激活) → 读失败 → 7500(激活)` 记 **0**,而护盾实际吸收了 2,500;现在只计数(`Unreadable`)、不入样本、不动基线。**②** 采样改为**自适应节奏**(`Runtime/ShieldTraceRegistry.cs`):任一我方护盾激活时 **50 ms**、否则 200 ms(`ShieldTrace.ActiveIntervalMs`/`IdleIntervalMs`)—— 实测(quest 401001,1.7.49)BOSS 的多段攻击对每个单位落在 t=66.70 / 66.90 / 67.07 / 67.20,即 **0.17–0.20 s**,与旧的单一 200 ms **同量级**,连续两次被吸收的攻击会被并成一行;更糟的是**同一间隔内掉光又被刷新**净额为上升,而上升永不记为受击 —— 那次吸收是**整个丢失**而非仅仅合并。样本数不随节奏增长(只在**变化**时落样本),增长的是读取成本,且只在护盾激活期间。**③** 导出新增 **`shieldTrace` 段**(`schemaVersion` 1.0 / `method` `sampled-barrier/1` / `activeIntervalMs` / `idleIntervalMs` / 每单位 `samples`·`unreadable`·`dropped`·`everActive`·`peak`·`lastActive`·`lastLife`·`absorbed`·`absorbs[]`),**只做审计、不发布任何伤害**(`taken` / `contribution` / `takenBreakdown` 一字未动),`check_export_schema.py` 自 1.7.50 起**要求**该段并校验恒等式 `absorbed == Σ absorbs[].amount`。用例 **1739→1749**(同组 `ui/shield-trace` +10)、变异 **308→312**、源码 **133→134 个 .cs**。线上 `exports` 写本文时已 **653 份**。备份 `_dpsm_work\deploy-backup\pre-r99-E12FA084`。**仍未做**:护盾授予者归因与逐击精确吸收量(需开 `Debug.AbsorbProbeHooks`)。
> **现状补充(2026-10-11 R98)**:插件 **1.7.49**(线上 DLL = `E12FA084F486C8C9DBFDA1F4D8ED72BA0ADAA42241FBE577DA337924A2AE77D1`,563,712 B;替换前线上 = `7CE950ABDF6D91F05E634F033A53EFEB6B0CF130FF7A66CE201DE7398DCEA4C4`,562,176 B)。R98 实现的是用户提的**「モネモネ 提供的攻击力加成在明细中未标明具体数值」**:F6 明细页每条受击行的 `comp2` 里那段 `增益:` 列表,现在**每条加攻条目后面附上它自己贡献的攻击力**(实测形态 `攻击力+100(参照当前物防0%)≈+162`、`攻击力+9%≈+240`、`攻击力+300(参照ExistenceTime3000%)≈+300(参照未解析)`)。**为什么必须按条而不是按行**:折叠键是 `(type,value)` 且**故意丢掉引用**,所以一行可以代表两条 —— 实测同一击里 `物防100%` 与 `魔防100%` 合成一个 `Actual|100`,该行 `actual`=162+210=**372**, 而 `label` 只写得出第一条;值因此只能从 **item 列表**取,并按**自己的下标**贴回文本(索引错位会把攻击力数值贴到 `贯通率` 上,这正是新变异 `atkadd-value-attached-by-position` 钉住的)。**公式**:`P = B(1+r/100) + a` ⇒ 单条 `dP = B·eff_i/100`(Rate)或 `eff_i`(Actual), 逐条求和恰为 `P − B`;**实测**(拿三场 1.7.48 导出、711 行 `atkAddProbe`)**240/240** 可建模行满足到 0.5% 以内,其余 48 行是被模型自己的守卫拒掉的。**两类拒答**(绝不印一个看起来像测量值的数):被模型守卫拒绝的击(实测 **6.8%**)与非 Rate/Actual、值为 0 的条目 ⇒ `(未计入)`;引用未解析(`ExistenceTime` / `CurrentPower`, 实测 **21.3%** 条目)⇒ 仍印值但带 `(参照未解析)` —— 因为那正是模型实际采用的声明值,不标出来就会被读成实测。**实现**:新增纯层 `Policy/AtkAddValuePolicy.cs`(拼接与两个判定都在这里,因为拼文本的 `Composition/CompositionProbe.Chain.cs` **不进行为套件**);`Model/AtkAddFold.Compute` 增加可选 `itemValues` 输出(**与 `items` 同下标**, 且**任何返回路径都填满**,缺席记 `NoValue` 而不是 0);`CompositionProbe.Chain.cs` 把 `BuildBuffText` 的**条目收集与文本拼接分离**(同一次遍历多带回 `pieces`/`pieceItem`),并把文本拼接**推迟到 `Compute` 求出 B 之后**。**只改文本**:`comp2` 是导出字段,新导出的增益文本会带值,但**不改任何已发布数值**(`contribution` 仍 1.2、`takenBreakdown` 仍 1.1、无新导出段),35 份冻结语料不受影响。用例 **1715→1739**(新组 `atkadd/value` 24 例)、变异 **304→308**、源码 **132→133 个 .cs**。线上 `exports` 写本文时已 **218 份**。**未做**:护盾授予者归因与逐击精确吸收量(需开 `Debug.AbsorbProbeHooks`)。
> **现状补充(2026-10-11 R97)**:插件 **1.7.48**(线上 DLL = `7CE950ABDF6D91F05E634F033A53EFEB6B0CF130FF7A66CE201DE7398DCEA4C4`,562,176 B;替换前线上 = `11B4EA695300B34E694D61C9A3F0355EC6D0F1F011FC5B1F38EFA84CB4D3D9DD`,562,176 B —— **两版字节数相同,别用大小判版本**)。R97 修的是用户报的**「没有受击事件但有护盾受击的角色也要出现在承伤明细里」**。R86 定的规则是「承伤明细只列**真受过击**的单位」(`DetailPerspective.Listable(taken, eventCount)` = `!taken || eventCount > 0`),但 R95 查明**护盾挡下的攻击根本不产生受击事件**(护盾在 `BattleObject.Damage` 之前就把攻击吃掉了),于是**被护盾保护得越彻底的单位越会被这页漏掉** —— 而 R95 新加的「护盾吸收」块正好是要印给它们看的。现在 `Listable` 多一个 `shieldAbsorbCount` 项(`!taken || eventCount > 0 || shieldAbsorbCount > 0`);渲染层在**步骤 1 登记我方 actor 时**就用 `ShieldTraceRegistry` 取到该单位的吸收条数(`keyShield[name#team]`,按 **actor key** 查,因为同名单位带独立护盾),步骤 2 补进来的「只出现在事件里」的单位记 0,步骤 4 的过滤与清理同步带上这一列。**只影响承伤明细**(输出明细本来就列全部),**不改任何已发布数值、不改导出形状**。用例 **1713→1715**(同组 `ui/detail-perspective` +2)、变异 **303→304**、源码 **132 个 .cs**。线上 `exports` 写本文时已 **209 份**。备份 `_dpsm_work\deploy-backup\pre-r97-11B4EA69`。**仍未做**:护盾授予者归因 / 逐击精确吸收量(需开 `Debug/AbsorbProbeHooks`)、把护盾吸收计入承伤(独立议题)。
> **现状补充(2026-10-11 R96)**:插件 **1.7.47**(线上 DLL = `11B4EA695300B34E694D61C9A3F0355EC6D0F1F011FC5B1F38EFA84CB4D3D9DD`,562,176 B;替换前线上 = `C0567F5C07762326FE633F463B83D39428F4FF2428505FB042C169B3A169378F`,561,152 B)。R96 修的是用户报的**「明细页点返回回不到悬浮窗主页面」**。根因:**F6 明细 / F3 受击来源拆分 / F5 贡献表 / F4 技能时间表 四个页面共用同一个「返回槽」** `OverlayUGUI._viewBeforeDetail` —— 从明细页打开其中任何一个,都会把这个槽**改写成 `Detail`**;此后点 `F6返回` 执行的是 `View = _viewBeforeDetail` = `Detail`,即**返回到正要离开的那一页**,按钮形同失效(点击路径已核实无误:每段热键有自己的 `RectTransform`,`RectTransformUtility` 命中判定;左键有 `_lmbWasDown` 边沿检测,单次点击只派发一次)。修法:**每个页面各有一个返回槽**(`Ui/PageReturn.cs` 的 `PageReturnSlots<T>`,F6/F3/F5/F4 分别用 `detail`/`taken`/`contribution`/`timeline`),并且 **`Recall` 拒绝「槽值 == 本页自己的视图」** —— 即便记忆端将来再出错,`返回` 也**不可能变成空操作**,而是退回主页面。顺带把 **F5 的离开分支**从写死的 `ViewMode.Roster` 改成用它自己的槽(与另外三个页面一致:从图表页打开 F5 再按 F5 会回到图表页,而不是被丢回花名册)。**修法抽成纯类型**是因为**回归发生在渲染层**(`Ui/OverlayUGUI.cs` 不进行为套件),共享字段在那里**永远无法被测** —— 这正是它能活过该页四轮改动的原因(同 R95a 的教训);新增变异 `page-return-slots-are-shared` 与 `page-return-ignores-the-own-view-guard`。**不改任何已发布数值、不改导出形状**。用例 **1705→1713**(新组 `ui/page-return` 8 例)、变异 **301→303**、源码 **131→132 个 .cs**。线上 `exports` 写本文时已 **208 份**。备份 `_dpsm_work\deploy-backup\pre-r96-C0567F5C`。**仍未做**:护盾授予者归因 / 逐击精确吸收量(需开 `Debug/AbsorbProbeHooks`)、把护盾吸收计入承伤(独立议题)。
> **现状补充(2026-10-11 R95a)**:插件 **1.7.46**(线上 DLL = `C0567F5C07762326FE633F463B83D39428F4FF2428505FB042C169B3A169378F`,561,152 B;替换前线上 = `4EF46895A8AB756266DC2846B7AE77B7162FB8733A9B3E0EC2A2F49F40E6B8B7`,561,152 B)。R95a 修的是用户复测报的**「护盾受击记录只有一部分」** —— 数据**是完整的**,问题在**显示**:R95 把「护盾吸收」块**跟逐条列表一样按 20 秒分页**,于是 ①一个护盾被打 **12** 次的单位在第 1 页只印 **3** 条(标题写「本页 3/共 12 条」);②更糟的是**吸收全落在后页的单位连整块都不显示** —— 实测 `battle_411001` 里 メアリー 的 5 条吸收全在 `t=77.5~94.4 s`,第 1 页**一块都没有**。现在吸收块**不再分页**:标题改为 `—— 护盾吸收(采样推得;共 12 条 · 合计 38,591;来源不可读) ——`,全部列出(上限 `AbsorbMaxRows=60`,触顶时追加一行 `… 仅显示前 60 条,共 137 条`)。**修法抽成纯函数** `DetailPerspective.AbsorbRowsToShow(int total)`(`total < 60 ? total : 60`) —— 因为**回归发生在渲染层**(`Ui/OverlayUGUI.Rows.cs` 不进行为套件),内联循环无法被测,做成纯判定才能钉住(新变异 `shield-absorb-block-shows-only-one-row`)。**不改任何已发布数值、不改导出形状**。用例 **1703→1705**、变异 **300→301**、源码 **131 个 .cs**。线上 `exports` 写本文时已 **204 份**。备份 `_dpsm_work\deploy-backup\pre-r95a-4EF46895`。**仍未做**:授予者归因、逐击精确吸收量(需开 `Debug/AbsorbProbeHooks`)、把护盾吸收计入承伤(独立议题)。
> **现状补充(2026-10-11 R95)**:插件 **1.7.45**(线上 DLL = `4EF46895A8AB756266DC2846B7AE77B7162FB8733A9B3E0EC2A2F49F40E6B8B7`,561,152 B;替换前线上 = `D48253F7B365442FB11F13699D5CDABCB73DA4D703AF92E8B6765D39A7F8F1AC`,559,104 B)。R95 修的是用户报的**「带护盾单位受到攻击、只掉护盾不掉血,也要有受击记录」**。R94 已把护盾**剩余值**接进 F6 承伤明细,但那只解决「还剩多少」;**真正被保护的单位列表仍是空的**,因为**护盾挡下的攻击在数据管线里完全没有痕迹** —— R95 复查确认:在实测那十个递减时刻各自 ±0.6 s 内**没有任何一条事件指名被护盾单位**(只有我方打 `ショゴス`),`[ABSPROBE] sum … active=0` 也说明探针从未在护盾激活时看到受击。所以**唯一证据就是护盾值的下降**,受击记录只能**从采样推得**:`Model/ShieldTrace.cs` 新增 `Absorbs`(每个**下降**记一条 `ShieldAbsorb{T,Amount,Kind,GapSeconds}`;**上升=再授予,永不记**;**两侧读数都必须可读**,否则一次读失败会被记成整个护盾被吃光;**下降后护盾仍激活** ⇒ `Absorbed`(确凿),**下降后护盾转 off** ⇒ `Ended`(可能是吸收、也可能是到期,**只标记不断言**);吸收列表由**采样上限**约束,故无独立上限,`Dropped` 同时约束两者)。显示:`Ui/DetailPerspective.cs` 新增 `AbsorbBlockTitle`/`AbsorbLine`/`NoTakenLine`;`Ui/OverlayUGUI.Rows.cs` 在**承伤明细**的逐条列表**之后**加一块**具名标注来源**的 `—— 护盾吸收(采样推得;本页 n/共 m 条;来源不可读) ——`,只列**当前页时间窗内**的吸收行,形如 `1. 20.9s   护盾 -2,500   余 12,467   (来源不可读)`;锚定条摘要追加 `· 吸收 ΣN`;「本场没有受击事件」改由 `NoTakenLine` 决定措辞(护盾吃光时改说「没有**落地**的受击事件;护盾吸收了 N 次,见下」)。**不改任何已发布数值**:这些记录**不进** `taken`、不进 `contribution`、不进 `takenBreakdown`、不进导出 —— 把护盾吸收计入承伤是**独立议题**,需单独拍板。用例 **1689→1703**(同组 `ui/shield-trace` +14)、变异 **297→300**、源码 **131 个 .cs**。线上 `exports` 写本文时已 **202 份**。备份 `_dpsm_work\deploy-backup\pre-r95-D48253F7`。**仍未做**:授予者归因、逐击精确吸收量(需开 `Debug/AbsorbProbeHooks`)、把护盾吸收计入承伤。
> **现状补充(2026-10-10 R94)**:插件 **1.7.44**(线上 DLL = `D48253F7B365442FB11F13699D5CDABCB73DA4D703AF92E8B6765D39A7F8F1AC`,559,104 B;替换前线上 = `353F0BA6D5B4C886C7C28C462877D9B5969BE2C65C2F1A688DFF214C1BFCBC64`,554,496 B)。R94 是 **R93 探针跑完后的落地**。用户跑了两场(quest 9999 + quest 411001),探针**定案**:`Character.Barrier.mLife` **就是剩余护盾值** —— 全队在同一时刻(19.57 / 29.27 / 72.43 / 82.33)拿到**同一数值**(14967 / 15057 / 15447 / 15534),随后逐单位递减(`エヴァラス・フラウ` `19.57:14967 → 20.97:12467 → 24.43:9967`;`メアリー` `73.80:9947 → 76.90:4447 → 80.50:off`),归零即 `act=off`;`[BARPROBE] sum` 两场分别 `move=9` / `move=24`、`unread=0`、`dropped=0`。**同时查出一个既有盲区**:护盾**吃掉的伤害不进 `BattleObject.Damage`** —— 411001 场我方只被记录 **3 次受击**(エヴァラス 2 次 8,910、メアリー 1 次 13,687、ネーフェ **0 次**),而 `[ABSPROBE] sum … active=0` 证明插件**从未**在护盾激活时看到受击,护盾却掉了 `14967→0`;即护盾把攻击整个挡下、其消耗走**独立的 `Barrier.Damage`**(该钩子仍默认关)。所以新功能**必须定时采样**、不能从事件推导:新增纯模型 `Model/ShieldTrace.cs`(只存**变化**的采样;`LifeAt(t)` 二分取「≤t 的最近一个 ACTIVE 采样」,无则 null;**0 是读数不是缺席**;`MaxSamples=512` 超限计入 `Dropped`)+ 采样器 `Runtime/ShieldTraceRegistry.cs`(搭在**已有的** `Aggregator.Tick` 上,**零新增 Harmony 补丁**;仅我方、200 ms 一次;与 `Diagnostics/BarrierProbe` **故意各读一次** —— 探针是可关的日志通道,关它不能把功能一起关掉)。显示落在 **F6 承伤明细**:每条受击行追加 `护盾 余 N`(该击时刻的剩余值),锚定条追加 `护盾 峰值 P · 末 L`;文案与判定抽进纯层 `Ui/DetailPerspective.cs`(`ShieldSuffix` / `ShieldSummary`)。新配置键 **`General/ShowShield`(默认 true)** —— 关掉即停采样也停显示。**不改任何已发布数值、不改导出形状**(`contribution` 仍 1.2、`takenBreakdown` 仍 1.1、**无新导出段**)。用例 **1672→1689**(新组 `ui/shield-trace` 17 例)、变异 **294→297**、源码 **129→131 个 .cs**。线上 `exports` 写本文时已 **202 份**。备份 `_dpsm_work\deploy-backup\pre-r94-353F0BA6`。**仍未做**:授予者归因(需开 `Debug/AbsorbProbeHooks`)、逐击吸收量、把护盾吸收计入承伤(会动已发布数值)。
> **现状补充(2026-10-10 R93)**:插件 **1.7.43**(线上 DLL = `353F0BA6D5B4C886C7C28C462877D9B5969BE2C65C2F1A688DFF214C1BFCBC64`,554,496 B;替换前线上 = `016EBC9EA794A51392CC9A6B11E07CED781A8AE83D3DA2F64451DF705EE6072E`,548,352 B)。R93 是**护盾(バリア)剩余值**的取证探针:用户问能否在受击明细里精确显示「剩余护盾值」。三件事里只有一件已有数据 —— ①**机制存在**:`masterdata/detail_text.json` 的 `バリア1` = 「効果中は敵の物理攻撃、魔法攻撃を数値分無効化」;但 `バリア` 一词在 `ability.json`/`engraving_ability.json`/`auto_skill.json`/`potential.json` 里**一次都不出现**,モネモネ 自己的能力行(`ability.json` id 1000013)是「味方全体の物理/魔法防御力+30%」,**主数据既说不出护盾、也点不出授予者**。②**值可读**:`Debug/AbsorbProbe` 早已在每次 `BattleObject.Damage` 前后读 `Character.Barrier.IsActived`/`mLife` 并打 `bar=on/<前>/<后> move=<d>`;interop 的 `Barrier` **没有归属者字段**(`BepInEx/interop/Assembly-CSharp.dll` 里唯一的 `mLife` 属于 `citadelLife`(城壁))。③**`mLife` 是不是「剩余」——未定,且现有读数定不了**:实测 2026-10-10(`BepInEx/config/dpsmeter_runtime.log`,quest 9999)**76 条 `[ABSPROBE] hit` 行全部 `move=0`**,而伤害**全额落耐久**(`lifeDrop == nom`)⇒ 护盾在受击调用内**从不变化**,前后配对取错了时刻;同一份日志却显示值**在两次命中之间**会变(`ポポロット` 35578→34291→33004,`T.O.W.E.R.typeR` 10323→7767),且有**两个同名 ポポロット 各自带独立护盾**(12879 恒定 vs ~35k 递减)。因此新增**定时采样**探针 `Diagnostics/BarrierProbe.cs`(新配置键 `Debug/BarrierProbe` 默认 true、`Debug/BarrierProbeMaxRows` 默认 600):搭在**已有的** `Aggregator.Tick` 上(**零新增 Harmony 补丁**),每 ≤200 ms 对**我方**(`Team == 1`)每个 actor 读一次 `Character.Barrier`,**仅在 (active, readable, life) 三元组变化时**打一行 `[BARPROBE] t=.. key=.. unit=P:名字 act=on/off life=N`,战末打一行 `[BARPROBE] sum units/rows/dropped/on/off/move/unread/notChar/err`。**它不点授予者** —— `Barrier` 无归属字段,授予者要靠 `[ABSPROBE] barrier activate val=…` / `[ABIL]` 行按时间戳对齐,而那两组载体 hook 默认关(`Debug/AbsorbProbeHooks`),本轮**未打开**。**只读、不改任何已发布数值、不改导出形状**(`contribution` 仍 1.2、`takenBreakdown` 仍 1.1、**无新导出段**)。用例 **1672**(不变:探针非纯层,与 `AbsorbProbe` 同例)、变异 **294 条**、源码 **128→129 个 .cs**。线上 `exports` 写本文时已 **200 份**。备份 `_dpsm_work\deploy-backup\pre-r93-016EBC9E`。**注意**:本版同时包含**尚未单独验证的 R92**(`method` 升 `log-share/2`,加算归属的**数值语义已变**),因为 R92 当时只构建未部署。
> **现状补充(2026-10-10 R92)**:插件 **1.7.42**(纯 R92 树的构建产物 = `4DD58F21AAC493DA3A21893DF497B140339AA477F3C021C6EF1D0A0E2C6B395D`,548,864 B;**这一版没有单独上线** —— R92 的代码是随 R93 的 **1.7.43** 构建(`353F0BA6D5B4C886C7C28C462877D9B5969BE2C65C2F1A688DFF214C1BFCBC64`,554,496 B,2026-10-10 23:17:30 替换上线)一起进线上的;替换前的线上版本 = `016EBC9EA794A51392CC9A6B11E07CED781A8AE83D3DA2F64451DF705EE6072E`,548,352 B;上线可验证 —— 2026-10-10 23:28:07 的导出已带 `"method":"log-share/2"`)。R92 修的是用户指定的**加算归属「行级改写」缺陷**(来源 `DpsMeter-0.9.0-r2\加算归属缺陷-修复方案.md` 的 RC-1):授予型加算条目原先**按持有者合并成一行**,`Output/ContributionSession.cs` 的 `ResolveGrantedAtkAdd` 再把整行的 `ByUnit` 改写成 `Policy/AtkAddGrantPolicy.Match` 找到的那个单位 —— 同一持有者名下**多个运行时键**的授予条目因此挤进一行,只有第一个键被具名、其余键答不上来。现在**授予条目按运行时键拆行**(`Model/AtkAddFold.cs`:分组键 = 持有者名 + `\u0001G` + 运行时键;未被声明为授予的条目仍按持有者合并,与 R92 之前逐字一致),每行只回答一个键;判定规则 `AtkAddGrantPolicy.Match` 一字未改。导出侧:`method` 由 `log-share/1` 升为 **`log-share/2`**(拆行改变 `M = ∏f`,同一击上的份额会小幅移动 ⇒ 1.7.42 与 1.7.41 及更早的导出**不可直接比较**;`contrib/compare.py` 按 `method` 判可比、新旧自动互斥);`calc.atkAdd[].origin` 对**授予行**追加 `|` + 该行的键签名(即 `DeclKeys`,形如 `Actual|100|0|CurrentDefense`),非授予行的 `origin` 逐字保持 R92 之前的形状。新增两个**只统计、不改数值**的计数器(`contribution` 仍 `schemaVersion 1.2`、`takenBreakdown` 仍 1.1,已有键名与字段类型一字未动):根 `atkAdd.grantFellBackToHolder`(`Match` 找不到唯一声明者、回退持有者名的授予行数)与根 `atkAdd.selfBecauseRefUnmodelled`(引用类型未被 `Policy/AtkAddDeclarePolicy.RefTypeModelled` 建模、因而判为 self 的条目数);1.7.41 及更早的导出没有这两项,导出守卫只在它们出现时才校验。用例 **1645→1672**(`atkadd/grant-split` 扩写 4 条 Origin 断言 + 新组 `atkadd/ref-unmodelled`、`atkadd/grant-fallback`)、变异 **286→294**、源码 **128 个 .cs**。线上 `exports\` 写本文时已 **202 份**。
> **现状补充(2026-10-10 R91)**:插件 **1.7.41**(线上 DLL = `016EBC9EA794A51392CC9A6B11E07CED781A8AE83D3DA2F64451DF705EE6072E`,548,352 B)。R90 上线后用户复测:**后排角色仍有自伤**。查清 R90 只挡了「owner == 受害者」那一半 —— `回復反転` 的 Damage 调用传 `attacker = null`、`owner = 治疗者`,当治疗者是**同队另一人**时,owner 回退仍把**治疗者**写成了攻击者。实测(2026-10-10 `battle_9999_20261010_200352`)每一条跨单位同队命中都与该单位**刚施放的一次治疗**在时间与目标上 1:1 配对,金额恰为治疗的 **1.20 倍**(18,245→21,894 / 23,366→28,039 / 15,119→18,142),实时 calc 报 `m_damageSource = 15`。判据因此从「owner == victim」推广为「**owner 与受害者同队**」,判定抽成纯函数 `AttributionPolicy.OwnerFallbackNamesNoAttacker` 并加用例;`attr` 用两个标记区分:`O:self`(owner 就是受害者)/ `O:team`(owner 是同队他人),owner 的名字仍留在事件的 `owner` 字段。**导出/已发布数值/键名/配置键/schemaVersion 一字未动**。用例 **1639→1645**(新组 `policy/owner-fallback`)、变异 **286 条**(本轮 +1)、源码 **128 个 .cs**。线上 `exports` 写本文时已 **178 份**。备份 `_dpsm_work\deploy-backup\pre-r91-2395006C`。
>
> **现状补充(2026-10-10 R90)**:插件 **1.7.40**(线上 DLL = `2395006C398B06A979230A6B815CA38573465D08782C0E01A8A3749B465EB3D4`,548,352 B)。R90 修的是用户报的**「后排角色为什么会有自伤」**:F5 贡献表的「自伤」列**全部**由 `回復反転`(heal reversal)事件填出,而游戏对这些调用传的是 `attacker = null`、只给 `owner`,且 `owner` **就是被打的那个单位自己**;插件原先的 `source = owner` 回退于是**把受害者写成了攻击者**,同队判定成立 ⇒ 记成该单位的「自伤」(实测 2026-10-10 `battle_9999_20261010_001551`:224 条回复反転**全部** `attr=O`、其中 **198 条 `atkKey == vicKey`**)。现在 `Aggregator.Stats.cs` 认出「owner == victim」这个自引用并**丢弃它**(`attr` 记为 `O:self`),`friendly` 仍为真;`Output/Contribution.cs` 把同队判定**提到「有无攻击者」之前**,于是这些命中仍进 `selfTeam*`、**不会**被误分类成「未识别的敌方攻击者」,`totalsDealt == analyzable + outsideTeam + selfTeam` 恒等式不变;唯一变化是**不再有角色被记上一笔它没做过的自伤**。用例 **1629→1639**(新组 `extract/self-ref`)、变异 **285 条**(本轮 +2)、源码 **128 个 .cs**。线上 `exports` 写本文时已 **177 份**。备份 `_dpsm_work\deploy-backup\pre-r90-3DB5A2A7`。
>
> **现状补充(2026-10-10 R89)**:插件 **1.7.39**(线上 DLL = `3DB5A2A7E88C1890BC405C3D7DDFF69718BB790F8A29A4F548D1E36765F91C3F`,548,352 B)。R89 是**方案 B**(攻击力加算的**归属 + 引用值实算**),用户拍板 **(a) 转移口径** —— 受益者 `baseCredit` 减、施加者 `assistCredit` 加,**总量不变**,与既有 `Actual+30` 的处理一致。两场探针数据(quest 9999 镜像战 / quest 411001 训练场)给出三条确证结论:①**引用型加算 = 系数 × 实时值,不是平加** —— `[賢導]トレイラ` 在 34 秒内 `life/def/mdef` 恒为 `21015/202/319`,而 `power` 随 `Rate+500` 的有无在 **6032 ⇄ 32087** 跳,反解 `P=B(1+r/100)+a` 得 `B=5210.909` 与 `5210.984`(**差 0.0745**);同签名内对 `def+mdef+0.04*life` 回归 `power`,四个独立单位的斜率是 **1.0202 / 1.0192 / 1.0207 / 1.0219** ⇒ 三项**逐 1:1 进入攻击力**,旧代码把 `Actual100(/refCurrentDefense0)` 当 `+100` 量级差 10~100 倍;②**参照基时刻不构成差异** —— 两场 399 行里 `snap*` 与 `live*` **完全相同(0 行不同)**;③**归属可用队伍限定的声明匹配唯一确定** —— quest 411001 素質三项 `matched=15519` 唯一施加者 `[闇惑]モネモネ`,`ambiguous` 全是 Rate 项,`paramOwners` 证实素質的 `owner` 与 `keyOwner` **都**记成持有者。当量:quest 9999 素質贡献 ≈ **303,300**(占我方总伤害 910,623 的 33.3%),而 モネモネ 当时的 `totalCredit` 仅 4,297.1。实现:`Model/AtkAddFold.cs` 的 `Compute` 新增 `holderDecls` 重载(引用型按 `value/100×RefValue` 实算;「可匹配且持有者未声明」⇒ emit 成 grant fold,**`SelfValues` 语义不变**),新增 `AtkAddItem.RefValue`、`AtkAddRow.{Granted,HolderKey,HolderName,DeclKeys}` 与计数器 `RefValueUnread`/`SelfNotDeclared`;`CompositionProbe.Chain.cs` 新增 `FillRefValues`(复用**已有**的 `LifeOf/DefOf/MdefOf`,**零新增游戏读取**)与 `HolderDeclaredKeys`(空 roster 返回 null = 无证据);新增纯策略 `Policy/AtkAddGrantPolicy.cs`(队伍限定的唯一声明匹配,无/多声明者返回 null);`Output/ContributionSession.cs` 新增 **`ResolveGrantedAtkAdd(BattleSession)`**,**改事件数据本身**(`calc.atkAdd[].ByUnit`)并在 `ExportService` 写 events **之前**调用 —— 保证**序列化文件与贡献段不会各说各话**;幂等(解析不出回退 `HolderName`)。**归属必须在导出时定**:名册要到战斗结束才完整,每击判定会把后来加入的单位报成「没人声明」(R87 已踩过)。**不可建模的引用(如 `ExistenceTime`)绝不判为授予**。**导出形状未变**(`calc.atkAdd` 字段集固定,`emitted == rows` 等结构不变量自动保持),但**数值语义变了**:含引用型加算的历史数值不可比。用例 **1600→1629**(新增 `atkadd/grant` + `atkadd/grant-match` 共 29 例)、变异 **280→284**、源码 **127→128 个 .cs**。线上 `exports` 写本文时已 **176 份**。备份 `_dpsm_work\deploy-backup\pre-r89-A145BA09`。**未做**:全量 284 条变异未跑(只跑本次改动面);`n0_acceptance.py` 未跑(收敛 R9 仍指向 `acceptance_r84`)。

> **现状补充(2026-10-09 R88)**:插件 **1.7.38**(线上 DLL = `A145BA09D7FB608DDE38AB8F253959694C324042629A4081C7A68B2851B7EBC2`,544,768 B)。R88 是**攻击力加算的取证探针**(方案 E 的取证版,为方案 B 定方向)—— R87 的普查已证明 モネモネ 的素質(現在耐久の4% + 現在物理/魔法防御の100% を攻撃力に加算)有 303 个实例可唯一归因,但**要不要算进贡献表、按哪一刻的数值算**仍无证据。新增顶层导出段 **`atkAddProbe`**(门控 ≥1.7.38):对每个带攻击力加算的命中,同时记下**攻击开始快照**与**命中时刻**两个瞬间的攻方 `耐久/物防/魔防`,以及插件发布的 `攻击力` 与加算明细 —— 哪个瞬间能复现 `攻击力` 就直接回答「参照基取哪一刻」;两个都复现不了,本身就是答案(参照基在探针够不到的地方)。`AttackPower` 取自 `SnapshotPowerFor` 的攻击开始快照(既有行为),故 `StatusSnap` 新增 `AtkLife/AtkDef/AtkMdef` 三值在**同一瞬间**读取,命中时刻三值另读(这是本探针的关键:两个瞬间都记,才能分辨)。**有界采样**:总行数 ≤256 且每个「攻方+加算标签」签名 ≤16 行(防止样本被单一单位占满),每次拒绝都计数;恒等式 `hits == kept + dropped` 与 `kept == len(rows)` 由 `check_export_schema.py` 断言;不可读一律 -1(0 是真实的防御值,不许与失败混淆)。**只读、零钩子、不改任何已发布数值**(贡献模型不消费它)。新增纯文件 `Model/AtkAddProbe.cs`。**导出、已发布数值、键名、配置键、schemaVersion(`takenBreakdown` 仍 1.1 / `contribution` 仍 1.2)一字未动**。用例 **1576→1600**、变异 **277→280**、源码 **126→127 个 .cs**。线上 `exports` 写本文时已 **172 份**。备份 `_dpsm_work\deploy-backup\pre-r88-2DC8CA62`。**待办**:用户打完一场后据 `atkAddProbe` 决定方案 B 的口径(施加时/攻击开始时/结算时),再决定是否把自增益算进贡献表。
> **现状补充(2026-10-09 R87)**:插件 **1.7.37**(线上 DLL = `2DC8CA629E97EE0CEA814C683502039777271B11A6084C0949CCB55F468D7ACB`,541,184 B)。R87 是**攻击力加算归因普查(方案 A)** —— 用户报「モネモネ 的素質(編成時、味方ヴァイス全てに現在耐久の4%、現在物理/魔法防御の100%分の値を攻撃力に加算する効果を付与する)的贡献不知归给了谁」;排查确认游戏对这类**团队级**授予把 `ParamData.Owner` 写成**持有者本人**,于是 `Model/AtkAddFold.cs` 的 `giverKey == attackerKey` 判为自增益、fold 不 emit、数值静默留在每个受益者自己的 `baseCredit`(「自身」列),**施加者拿 0**(本场 `atkAdd.selfValues = 569`)。新增**导出段 `atkAdd.selfDeclared`**(版本门控 ≥1.7.37):按「我方谁能唯一声明」把自增益分成 `matched`/`ambiguous`/`undeclared`/`noHolder` 四桶并给出候选施加者名单;两条恒等式 `entries == values + dupKeyEntries` 与 `entries == matched + ambiguous + undeclared + noHolder`,另有跨段校验 `values == atkAdd.selfValues`,全部由 `check_export_schema.py` 断言。新增纯文件 `Policy/AtkAddDeclarePolicy.cs`(两张**实测**映射表:天赋类型码 6/8 ↔ Rate/Actual;引用码 51–54 ↔ CurrentLife/CurrentPower/CurrentDefense/CurrentMagicDefense,证据是被动自身名称)、`Policy/AtkAddCensusPolicy.cs`、`Model/AtkAddCensus.cs`,不纯胶水 `Output/AtkAddCensusWriter.cs`。**零新增游戏读取**(声明取自本来就导出的 `ActorStats.Roster[].Talents[]`,运行侧 `ReferenceType`/`ReferenceParam` 本来就已读到手,过去只是丢掉)。**队伍限定的声明匹配**是本内容成立的前提(本内容是镜像战,同名角色两队都有):本场 8 组运行时加算键我方内部**每一条都唯一**。**导出、已发布数值、键名、配置键、schemaVersion(`takenBreakdown` 仍 1.1 / `contribution` 仍 1.2)一字未动**;F3/F5/F10/F11/F12 行为一字未动。用例 **1546→1576**、变异 **272→277**、源码 **122→126 个 .cs**。线上 `exports` 写本文时已 **171 份**。备份 `_dpsm_work\deploy-backup\pre-r87-5675BFF3`。**未做**:方向2 的 (b) 引用值实算(参照基求值时刻无证据),见 `DpsMeter-0.9.0-r2/攻击力加算归因-可行性评估.md`。
> **现状补充(2026-10-08 R86)**:插件 **1.7.36**(线上 DLL = `5675BFF3C8D356DACC6ABAC99A3647D8C85F44373A63601C6780938E76E6D53A`,534,528 B)。R86 修的是 **F6「承伤明细」视角的一个统计缺陷**(用户报「受击明细中错误地包含了大量根本没有承伤记录的角色」):该页建单位列表分三步 —— ①先把会话里**所有我方 ActorStats**(含使魔)登记进候选表,②再补事件里出现过的单位,③**最后**才按事件累加;步骤①对**输出明细**是对的(没打出伤害也是真答案),但承伤明细是镜像页,一个没被打到的单位 `counts[key]==0` 却仍留在列表里,于是进入 F11/F12 轮换与锚定条的 `n/N`,翻到它只能打印 `(该角色本场没有受击事件)` —— **列表与累加从未对账**。现在累加之后新增第 4 步,按**同一个计数**过滤列表(连带清理 `totals`/`counts`/`disp`/`keyName`/`keyTeam`),判定抽成纯函数 `DetailPerspective.Listable(bool taken, int eventCount)`(`!taken || eventCount > 0`)供行为套件执行;**输出明细行为一字未动**,F3「受击来源拆分」页经排查不受影响(其 `TakenActor` 全部由 `dmg` 事件的 victim 生成,必然 `Hits>=1`)。**导出、已发布数值、键名、配置键、schemaVersion(`takenBreakdown` 仍 1.1 / `contribution` 仍 1.2)一字未动**;F3/F5/F10/F11/F12 行为一字未动。用例 **1544→1546**、变异 **271→272**(更正:1.7.35 文档记的 `270` 与 `negative_control.py` 实数 `271` 差 1,自本轮起按实数记)、源码 **122 个 .cs**。线上 `exports` 写本文时已 **164 份**。备份 `_dpsm_work\deploy-backup\pre-r86-4F895643`。
> **现状补充(2026-10-08 R85)**:插件 **1.7.35**(线上 DLL = `4F895643BA3618E388EC1359B3C761A88D8D6BA6E5C14B2DDEFBA9389FD22A36`,534,528 B)。R85 给 **F6 明细视图**加了**承伤明细**视角(用户报「当前明细看的是我方单位输出,能否再做我方单位的承伤明细,用快捷键或鼠标切换」):**F2** 在 输出明细 ⇄ 承伤明细 之间切换(明细页热键条上另有可点条目,与按键同源),承伤视角的单位列表按**承受伤害**排序、F7 筛**来源**、逐条行读 `← 来源单位 承伤 N`;视角判定抽成纯模块 `src/Ui/DetailPerspective.cs`(行为套件直接执行),选中单位改按 `name#team` **键**保存(两个视角按不同口径重排同一份列表,用下标会悄悄换人 —— R84 在 F3 页踩过同样的坑)。**导出、已发布数值、键名、配置键、schemaVersion(`takenBreakdown` 仍 1.1 / `contribution` 仍 1.2)一字未动**;F3/F5/F10/F11/F12 行为一字未动。用例 **1526→1544**(新增组 `ui/detail-perspective` 16 例 + `ui/hotkey-bar` 2 例)、变异 **265→270**、源码 **121→122 个 .cs**。线上 `exports` 写本文时已 **156 份**。备份 `_dpsm_work\deploy-backup\pre-r85-7C863426`。

---

## 1. 项目是什么

给单机 DMM 游戏 **邪神戦記 ルルイエ少女隊X**(Unity 6000.3.5f2 / IL2CPP)写的 BepInEx 伤害统计插件
`DpsMeter`。它挂游戏钩子,实时统计每场战斗的伤害,并在战斗结束时导出一份 JSON 供离线分析。

**核心目标(用户反复强调的那一条):**
> 让插件的**伤害构成与归属**和游戏里的**真实数字**对得上,并且**每一处改动都要有证据**。

用户另外两条明确要求:
1. **不要为了验证一个假设就让用户再打一场** —— 探针要一次上齐(该方法论的原说明已归档:
   `_dpsm_work\doc_archive_20261003.zip` 里的 `DpsMeter-1.4.0-一次性探针全集.txt`)。
2. 如果改一个纯函数的参数(比如去重表的签名)就能离线验证,**必须离线验证完再让用户打**(见第 8 节
   `check_fact_signature.py`)。这条是被连续两版改错签名逼出来的。

---

## 2. 环境硬事实(照抄即可,别重新摸索)

工作目录:`D:\dmmplayer\rlyehshoujotaix_cl`

| 用途 | 路径 / 命令 |
|---|---|
| 插件源码 | `_dpsm_work\src\DpsMeter.csproj`(**87 个 .cs**;RF2 拆出 6 个 `Aggregator*` partial,RF3–RF6a `src\Policy\`,RF4a/RF4c/RF4e/RF4f/RF4g `src\Runtime\`,RF5b–RF5g `src\Ui\`;守卫脚本扫 src+recon_probe+test+tests 共 **117**(2026-10-04 第 20 轮同步)) |
| 部署目标 | `BepInEx\plugins\DpsMeter\DpsMeter.dll` |
| 战斗导出 | `BepInEx\plugins\DpsMeter\exports\*.json`(**活的**:游戏在跑,写本文时已 **153 份**(R80 把 3 份 1.7.29 写坏的非法 JSON 隔离到 `_dpsm_work\quarantine-broken-1.7.29\`,1.7.30 那场又新增 1 份))。批次读冻结快照 **35 份**(`_dpsm_work\batch-inputs-rf0.json`:411001×25 / 试炼场 9999×9 / 700817×1;版本 1.5.3→1.7.11) |
| 运行时日志 | `BepInEx\config\dpsmeter_runtime.log`(每次启动游戏被删,只留最新一场的 `[RULE]/[STATE]/[PARAM]`) |
| 配置 | `BepInEx\config\dev.dpsmeter.cfg` |
| IL2CPP interop | `BepInEx\interop\Assembly-CSharp.dll`(**纯桩,没有方法体**) |
| 反编译全树 | **已删(可再生)**:`ilspycmd <dll> -p -o <目录>`;单类用 `-t`。2026-10-03 清理后不再保留 dumps |
| 构建 | `& 'D:\dmmplayer\dotnet-sdk6\dotnet.exe' build 'D:\dmmplayer\rlyehshoujotaix_cl\_dpsm_work\src\DpsMeter.csproj' -c Release -v minimal` |
| 反编译单类 | `& 'D:\dmmplayer\dotnet-tools\ilspycmd.exe' -t <命名空间.类型> <dll>`(v8.2.0;**经 Select-String 管道时退出码为 1,但输出是有效的**) |
| Python | `C:\Users\24134\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`(**没有 matplotlib**;numpy/pandas/PIL/openpyxl 有) |
| 离线探针 | `_dpsm_work\recon_probe\`(`dotnet run --project ReconProbe.csproj -c Release -v quiet -- out.json`) |

### 编码 / 工具坑(踩过多次,必读)

1. **绝对不要往 stdout 打中文** —— 控制台是 GBK。要输出中文就写 UTF-8 文件,再用读文件工具看。
2. **绝对不要用 PowerShell 整文件读写含中文的源文件** —— 曾经把 `recon_probe/Program.cs` 写坏过
   (坏副本留在 `Program.cs.corrupt-gbk-20261003`)。要改文件用编辑工具。
3. `Get-Content` / `Select-String` **必须显式加 `-Encoding utf8`**。不加会猜错编码:
   实测 `ARCHITECTURE.md` 不加编码时被数成 521 行,加 `-Encoding utf8` 才是真实的 851 行。
4. **`edit` 工具的 `old_string` 若以换行结尾,会把下一行"焊"上来。** 这是长期反复踩的坑(历史上 5 次以上),
   **本次会话又踩了一次**(在 `ARCHITECTURE.md` 的模块地图里把 `BattleSummary.cs` 和 `BattleTime.cs`
   焊成了一行)。**改完立刻构建/检查**;注意 `refactor_final_check.py` 只扫 .cs、查不了 .md ——
   改 .md 之后必须自己回读那几行。
5. IL2CPP 类型坑:`Rog.Domain.AttributeModel` 继承的是 `Il2CppSystem.Object`,**不是 `UnityEngine.Object`**,
   对它做 `(UnityEngine.Object)` 转换会抛 `InvalidCastException`,外层 `catch {}` 会吞掉 → 静默返回兜底值。
6. 任何新读游戏对象的代码都要**自带 try/catch 并报告失败计数**;"读不到"和"没有"必须能区分。

---

## 3. 当前部署状态

| 版本 | SHA256(前 12) | 大小 | 状态 |
|---|---|---|---|
| **1.7.23(已部署,R72)** | `F83D369E4C10` | 486,912 | R72:**让 R71 的原点修正真正落地** —— 你打完一场说「自动技能的发动时间统计得还是比初动时间早,**完全没有改变**」。**原因不在算术而在顺序**:R71 算对了 +0.90 s,却每场都停在 `[CLOCK] origin=none reason=events`(它只从本场第 2 帧起尝试对齐,而游戏在**创建 session 的同一帧**就打出了开局伤害:quest 9999 `hits=5` 距 session 开始 0.121 s、quest 411001 `hits=1` 距 0.029 s)⇒ 偏移一次也没应用;而同一刻的 `[AUTOSK] chg` 行(`active=0.03s`)证明五个具名自动槽**全部**给出 **0.903 s**(夢幻の連鎖破裂 92/180 对初动 120、爆ぜる燭光 122/210 对 150、影爪の強制裁断 92/390 对 120、不浄な体液の噴出 212/300 对 240、実験失敗！2942/2970),且与页面上的实际发动时刻自洽。①**在创建 session 的当场**尝试对齐(`StartSession` 末尾,那时本场 `EventCount==0`、`ActiveSeconds==0`);②证据来晚时把开局的伤害/治疗**先扣住**(新纯策略 `ClockOriginHoldPolicy`:有界 **256**、计数、到上限即置 `OriginHoldOverflowed` 并**拒绝**偏移,`reason=hold`),定案后按**到达时刻 + 决定的 lag** 重走记录器 ⇒ `events[].t`、actors 首/末命中、按秒桶、伤害曲线、`PendingHits` 配对、反应窗口、`StateTimeline/FactStore` **一次写对**;③不走记录器的几处按同一常数搬一次(`SkillTimelineEvent.Active`、`AutoSkillProbe` 的 `LastActive/PrevActActive`、三个诊断导出行、`AttackSnapshot.At`),`SampleHp` 在定案前不采样;④`[CLOCK]` 行每条分支都带 `samples=/active=/hits=/held=`。**口径不变**(与 1.7.22 同一条轴,只是现在真的被应用);**不动任何伤害/归属数值、不改导出形状**(`schemaVersion` 1.2);用例 **1205→1254**、变异 **189→203**;备份 `_dpsm_work/deploy-backup/pre-r72-5DB365C6/` |
| **1.7.22(上一版,R71)** | `5DB365C62D35` | 481,792 | R71:**战斗钟的原点** —— 你问「大部分自动技能的最早发动时间小于技能的初动,是不是开局少算了一秒」。**是,正好 0.90 s:速率没错,原点错了**(我们的 0 是「插件看到这场战斗」,游戏自己的初动/冷却/屏幕倒计时都从「游戏开始它」起算)。三条独立测量:①自动技能充能计数器 `lag=(FirstCoolTime-WaitCountFrame)/units-active` = 0.90–0.93 s(12 槽 × 3 场恒定;把初始值当 `CoolTime` 会散成 0.9/2.9/4.9/9.9);②游戏自己的屏幕倒计时 `now/30+active` 是常数(每场 27–40 个采样波动 ≤0.07 s ⇒ 同速),常数 89.10/119.10 对 90/120 s 台面时限;③页面「最早发动」对照主表 `FirstCoolTime` 逐个差 0.9 s。**顺带量到**:自动技能槽计数器**开局初始化为 `FirstCoolTime`(初动)**、每次发动后重置为 `CoolTime`(冷却)。按用户选的**方案 B** 实现:开局第一次采样时(早于任何伤害、2 s 窗口内)一次性把 `ActiveSeconds/CombatSeconds` 前移实测 lag,`[CLOCK] origin=+0.90s samples=N …` 进日志;边界(亚噪声 / >5 s / 超前 / 窗口外 / **已戳过事件** / 可用槽<2)在纯策略 `BattleClockCalibrationPolicy`,拒绝时 `[CLOCK] origin=none reason=off|few|window|events|range`;时间表页面新增「时刻起点 = 游戏自己的战斗开始(已补回 +0.90s)」那行。影响:页面戳/`active=`/导出 `events[].t`/`duration`/按秒桶**整体 +0.9 s**(自检:`now/30+active` 恰好等于台面时限);**1.7.22 之前的文件沿用旧原点**,相对量不变。新开关 `General/ClockAlignToBattleStart`(默认 true)。**不动任何伤害/归属数值、不改导出形状**(`schemaVersion` 1.2);用例 **1171→1205**、变异 **181→189**;**这一版实测一次也没应用成功(见 1.7.23 行)**;备份 `_dpsm_work/deploy-backup/pre-r71-5D0942C7/` |
| **1.7.21(上一版,R70)** | `5D0942C743CE` | 475,648 | R70:**时间表把敌方的技能算进了「我方」,并且一行的发动时刻放不下不让它往下撑**。你截图问的两件事:①**多行行** —— 首行不变(身份 + 9 个时刻 + 尾部 `并/试/n/med`),**续行只印时刻**并与首行时刻列对齐、每行 **14** 个、最多 **3** 个续行 ⇒ 一行最多印 **51** 个时刻,`+N` 移到最后一个续行(含义不变);实测 マッドシーカー 的奥义 14 次发动从「8 个 + `+6`」变成两行全印。②**只统计我方** —— R66 的文档一直写着「只有我方(`CharacterInfo.IsAlly`)」,但三条路里只有 `skl` 真的过滤:`cmd`(自动技能命令后缀)与**充能采样器**从来没有团队判断。实测那一场(任务 9999,60.7 s,导出 `…151957…-001.json`)的 `actors[].team` 把 **ムスクーマ(key 8)/ネフェスティス(key 9)** 放在 **team 2 且无 team 1 同名个体**,页面却把它印在「我方」下;同场 `skl` 的 SUM 报 `foreignSide=9`(敌方 9 次调用被丢)即根因对照。修法:判据抽成纯策略 `SkillSidePolicy`(`team == 1` = 我方,读不出来失败关闭;`CharacterInfo.IsAlly/IsAllyTeam` 都调它),三路统一走 `SkillTimelineProbe.NoteForeign`(计数 `[SKILLTL] SUM foreign(cmd/skl/chg)=`、`[AUTOSK] SUM foreignSide=/foreignUnits=`,并打证据行 `[SKILLTL] foreign …`),页面通道行追加 `剔除非我方 N 条`。**不动任何伤害/归属数值、不改导出形状**(`schemaVersion` 1.2);用例 **1140→1171**、变异 **175→181**;备份 `_dpsm_work/deploy-backup/pre-r70-9E66D3EE/` |
| **1.7.20(上一版,R69)** | `9E66D3EE9D89` | 473,600 | R69:**「调用 ≠ 发动」—— 时间表把 24 次试触发印成了 24 次发动**。你打完正式任务 411001(119.07 s)后问「这个技能应该是 99 秒发动一次」;**你对了**:マッドシーカー 的自动 1 実験失敗！(主表 `minCoolTime=maxCoolTime=2970` 帧 = **99 游戏秒**;天赋只有「播放攻击」+「AttackDataForceUpdate」;伤害来自她自己的攻击)那一场被调用 **25 次** = **2 次 `Using`(同一瞬间 active=99.07 s)+ 23 次 `Charge`**,真发动 **1 次**(她的计数器同场在 active=101.17 s 走满归零)。①**发动判据改成游戏自己的状态**(新纯策略 `SkillActivationPolicy`:调用返回时 `Using` 才算发动,`Charge`/`Usable` 是**试触发**;未知状态失败关闭并计入 `unclassified=`)—— 探针每次调用仍打行,新增 `verdict=act\|try\|unknown` 与 `tries=`,只有 `act` 进 `actCmd`/`n=`/间隔;②**折叠窗口从固定 0.25 s 改成「该技能自己的冷却」**(`CoolTimeFrame/30`,下限 0.25 s):一次发动会在执行窗口里留下一串调用(实测跨度 1.5/2.1/2.9/3.0/4.53 s),固定窗口把一次发动切成几次;两条语料实测 **9 场 342 间隔 184 违规 → 174 间隔 0 违规**、**411001 那场 81 间隔 35 违规 → 47 间隔 0 违规**,且没有哪个折叠簇的跨度达到自己的冷却;③页面加 `试N` 与汇总行「发动 X 条 + 试触发 Y 条(未计入)」,`TailW` 25→33、行宽 121→**129**、面板 900→**960 px**,图例拆两行(合成一行时 189 列放不下),离线渲染那一场 = **60 发动 + 37 试触发 = 97 条**(= `SUM cmd=97`),`lines_over_width=0`;④**撤回 R66 §2b「充能不是发动的闸门」** —— R65 最早的说法才是对的,那 157 次「`Charge` 期发动」就是试触发;⑤**删掉 R66 的记录钩子与整个 `rec` 通道**(训练场 9999 与正式任务 411001 两场都 `rec=0` 且跳过计数全 0,即装上了从没被调用),`Hooks/SkillRecordHooks.cs` → `Hooks/SkillCommandHooks.cs`;`Skill.ActivationType` 仍无解释力(每个单位每个技能 `act=0 actP=0`,不再引用)。**不动任何伤害/归属数值、不改导出形状**(`schemaVersion` 1.2);用例 **1090→1140**、变异 **165→175**;备份 `_dpsm_work/deploy-backup/pre-r69-5BA37D6C/` |
| **1.7.19(上一版,R67)** | `5BA37D6C896E` | 472,576 | R67:**用户截图核对 R66 的时间表**:数字全部对得上(97 → 7 行 / 88 格 / 合并 9,与独立重算逐个相等),但修三件事 —— ①连发标记 `xN` 改 `并N条M格`(R66 的写法对 3/5 个带标记的行是假话:メアリー `x3` 实为两格各并 1 条),策略层改记每格倍数 `Multiplicity`;②时间格 5→6 列(三位数时刻不再黏成 `96.2107.3118.3`),每行 9 格;③奥义/特殊换通道:R66 的 `AddPlayerSkillGameRecord` **一整场没被调用**(`rec=0`,其余计数全 0),改挂 `GameCmdExecuter.ActExecutePlayer{ActiveSkill,Skill,SpecialSkill}`(通道 `skl`,SUM 按入口打印调用次数),采样器加槽 10/11 读 `ActiveSkill/SpecialSkill` 的 `Skill.Type`。`gameIdx` 结案(0 基被动位 / 1 基槽位,同一对象),`indexAmbiguous`→`indexReadingsDiffer`;用例 **1076→1090**、变异 **160→165**;备份 `_dpsm_work/deploy-backup/pre-r67-D17400F0/` |
| **1.7.18(上一版,R66)** | `D17400F05314` | 468,480 | R66:**把「技能发动时刻」做成悬浮窗里的一页(F4 换岗),并用 9 场语料修正 R65 的两条口径**。①**F4 双含义(用户选定)**:面板**可见**时 F4 打开新页「技能时间表」(我方每单位 × 每技能:每次发动的**战斗时钟秒**、`xN` 连发数、`n=` 次数、`med=` 中位间隔 + **两条观测通道各多少条**),面板**隐藏**(F8)时 F4 仍是**按需证据包**(战斗结束的自动抽取不变)。页面文字来自纯层(`Ui/SkillTimelineText.cs` + `Policy/SkillTimelinePolicy.cs`,合并窗口 **0.25 战斗秒**),与战斗结束写的 `[SKILLTL] panel` 行**同一批字符串**。②**R65 口径修正之一**:`auto_skill` 的 `minCoolTime`/`maxCoolTime` 是**技能等级区间**(L1 = min、满级 = max)⇒ `CoolTimeFrame` 随等级变;实测 **ソフィー 420@L1→300@L3、トレイラ 270@L2→240@L3、ポポロット 270@L1→210@L3、ネフェスティス 270@L2→240@L3、T.O.W.E.R.typeR 420@L1→300@L3**,5 单位 × 2 等级共 **10/10** 落在这条规则上 —— 这就是 R65 悬着的「420 vs 300」的答案(两个**等级对象**并存,R65 改身份键的方向对、理由是错的)。③**R65 口径修正之二**:**充能不是发动的闸门** —— 471 次发动里 **305 次** `wait==cool`、**157 次**在 `status=Charge`、9 次 `Usable`;≥6 个单位的中位间隔**短于**充能(マッドシーカー **4.97 s vs 99.0 s**、ソフィー 4.30/14.0、T.O.W.E.R.typeR 4.53/10.0、レヴナント 3.93/5.0、ルーチェルト 2.50/5.0、メアリー 10.10/13.0)⇒ **「充满后等下一次普攻」作为通则撤回**(只对トレイラ那 3 个样本成立)。④トレイラ 的间隔扩到 **47 个**,中位 **9.00 游戏秒**(R65 的 15.20/12.03 是同一分布高位)。⑤**新增只读通道**:隔离后缀 `GameCmdExecuter.AddPlayerSkillGameRecord(Player, Skill, eUserRecordType, Vector3)` —— **唯一**能同时看到奥义/特殊/自动的观测点(`GameCmdExecuter` 没有 `ActExecutePlayerOverSkill`,奥义走 `Player.ExecuteActiveSkill`,**不许**挂钩);「是否等于发动时刻」**尚未证实**,所以页面自报通道条数并在 `rec=0` 时明说。⑥探针另加 `inst=`(对象标签)、`[AUTOSK] cmdidx`、`act=`/`actP=`。**不动任何伤害/归属数值、不改导出形状**(`schemaVersion` 1.2);用例 **1002→1076**、变异 **146→160**;备份 `_dpsm_work/deploy-backup/pre-r66-FA8E5918/` |
| **1.7.17(上一版,R65)** | `FA8E59188E0A` | 454,144 | R65:**实机数据把 R63 的 ×30 证伪,错数已删**。①**答案**:`[賢導]トレイラ`「暗沌への導き」充能 `CoolTimeFrame = 240` 单位 = **8.0 游戏秒**(率实测 **30.0 单位/游戏秒**),本场**实际发动间隔 15.20 / 12.03 游戏秒**(真实 10.18 / 8.08 秒)—— 充满后要等**下一次普攻**(正文「次回攻撃時のみ」)。②**证伪 R63**:`auto_skill` 的 `minCoolTime`/`maxCoolTime` **就是游戏自己的充能单位**,实测 9 个自动技能与线上 `Skill.CoolTimeFrame` **字面相等 9/9**、**没有一个**等于 ×30 ⇒ R63 的 `minCoolTimeFrames`/`maxCoolTimeFrames`(=9000/7200)**是 30 倍错数**,已**删列**,信封改给实测 `unitsPerGameSecond`(该除不该乘);产生错数的 `SkillCooldownPolicy` 连同 16 例用例/2 条变异**一起删除**。③**R63 §3c 的「存疑」是伪命题**:那个 ≈13.5/15.9 出自导出 `events[].t` = **游戏钟的秒**,与本场 15.20/12.03 是同一对交替值,旧反推本来就对。④**探针修 4 处**:游戏 `index` 是 **0/1**(⇒ 32 行落垃圾槽、9 个垃圾槽挤掉真槽位,**18 个单位只读到 9 个**)、`Using` 上升沿**不是发动**(假中位间隔 1.10 s vs 真实 8–10 s)⇒ 降级 `via=usingEdge` 且**排除在间隔之外**、槽位键改**技能身份**、回跳样本不再打 `chargeSec=0.0s`;新增 `[AUTOSK] roster` 一行/单位 与 `gameIdx=`/`cmdUnresolved`。**不动任何伤害/归属数值、不改导出形状**(`schemaVersion` 1.2);用例 **1016→1002**、变异 **148→146** |
| **1.7.16(上一版,R64)** | `5F9234EF331E` | 451,072 | R64:把**自动技能的运行时**读出来 —— 新增只读探针 `AutoSkillProbe`:从**线上 `Skill` 实例**侧读(`Player.AutoSkill1/2` → `Skill.m_type`/`GetStatus()`/`WaitCountFrame` vs `CoolTimeFrame`),写 **`[AUTOSK] act`**/**`[AUTOSK] chg`**/**`[AUTOSK] SUM`**。**关键换路**:`[CLOCKP]` 走的 `PlayerSkillStandbyData` 列表里**没有**自动技能(实测渲染出 地下からの完全顕現/電脳掌都/狂気の眼球;4 个名字遍历 21 个 masterdata JSON 只有 `auto_skill.json` 命中 暗沌への導き)。**不动任何既有数值、不改导出形状、不新增导出根段**;备份 `_dpsm_work/deploy-backup/pre-r65-5F9234EF/` |
| **1.7.15(R63)** | `68E10640CC92` | 438,272 | R63:把「自动技能」主表 dump 出来 —— 新增 `auto_skill` 表(20 张表 / 输出 21 个文件),自动技能的冷却终于有游戏自己的数;**实机已确认** `表成功=20 / 缺失=0 / 行异常=0`、`auto_skill=120` 行;同时新增纯规则 `SkillCooldownPolicy`(⚠️ **R65 已删除:它的 ×30 被实机证伪**)。注意:她那一行(id 84「暗沌への導き」)主表冷却是 **240–300 秒**,与上一轮从伤害反推的 ≈13.5 s 对不上,该反推**转为存疑**(R63 §3c;**R65 已结清:旧反推是对的**);备份 `_dpsm_work/deploy-backup/pre-r64-68E10640/` |
| **1.7.14(上一版,R62)** | `C9D1B0CC9FAF` | 435,712 | R62(A/B/C 同步):①命中记录错配改「可证伪即拒绝」(`hitMatch=3` + `hitDetail.matchRejected`,实测 9999 里 3,240/11,096 条贯通命中的 `source` 留在 0,但其中 97% 是「没有可用记录」、只有约 0.5% 是「记录属于别的命中」;1.7.15 实机 5,746 条里 52 条被拒绝、0 条错标留存);②离线残差改游戏口径 `(applied+absorbed)/theory`;③全局「敌方受伤」因子从 `dealtMult` 移入 `takenMult`(乘积不变);备份 `_dpsm_work/deploy-backup/pre-r63-C9D1B0CC/` |
| **1.7.13(R61)** | `32BFEC3B6A88` | 435,200 | R61(用户判断):同队/自我伤害(敌方 回復反転)移出归属池,`contribution.schemaVersion` **1.2**;`damageLedger` 增 `selfTeam*`;F5 占比按对敌池重算;备份 `_dpsm_work/deploy-backup/pre-r62-32BFEC3B/` |
| **1.7.12(已部署,R60)** | `F791F1CFD0E5` | 434,688 | R60:自伤三件套 —— 导出根 `config.filterFriendlyFire`、`contribution.actors[].friendly/friendlyHits/hostileDamage`、F5 表 1 恢复「自伤」列(T1 85→94、面板 780→880);另修 `contrib/crosscheck.py` 对 schema 1.1 段 `totalDamage` 的 1.0 旧公式 |
| 1.7.11(基线构建) | `36EC96D4DBD8` | 387,072 | 1.7.11(§7.2.100):F5 表 1 改为 `自身 \| 他人因你 \| 被队友分走`(自身=基础+自身规则),F6 明细块写成算式,`receivedAssist` 首次进表;两条逐角色恒等式进 `check_export_schema`,版面守卫新增「渲染器↔副本漂移」检查,并修 `check_live_log` 两处误判 |
| 1.7.10(前一版) | `BF2F174A4059` | 386,560 | 1.7.10(§7.2.99):`give_section_reasons` 曾读错对象而**从未运行**(改读 `rosterAudit` + 真实文件负控);`[COMP]` 重算遵守 GivenTalent/Madness/MadnessVictim |
| 1.7.9 | `F3F73C81FF3D` | 386,560 | 1.7.9 集成(§7.2.98):GivenTalent 开关下传 + 逐击 `calc.givenFoldOn`;`giveApplied` 双计修复 + `rosterAudit.giveFoldHits`;UI-DIAG `unattrRow`;`check_live_log.py` |
| **1.5.5(已部署,已实机验收)** | `18E4D933C9C8` | 340,992 | **两条归因都 100%**(§7.2.80):C = メアリー 自施加 897/897 带上 byUnit;A = 授予路径确为 TalentActionAddTalent,hook 691 次、given 6110/6110 归因,授予者 = **マッドシーカー**(11.6M 当量);贡献表未归因池 **0.0%** |
| 1.5.4 | `E645DAFE3757` | 337,408 | 贡献归因第一步(§7.2.78):C 半覆盖、A 失败;归档 `DpsMeter.dll.1.5.4-verified.bak` |
| 1.5.3 | `26CA67B35FBD` | 332,800 | **实机验证通过**(205449 场,§7.2.75):exact 83.3%(预测 82.7%)、ド・マリニー 942/942、受方狂気 3457/3457;归档 `DpsMeter.dll.1.5.3-verified.bak` |
| 1.5.2 | `A149A59409E5` | 329,728 | **实机打过**(183213 那场):覆盖 99.98%、`类=271/2400`、`类溢出=0`;结算见 `evidence_152live_VERDICT.txt` |
| 1.5.1 | `808235C57B54` | 328,704 | **实机打过**(175142 那场),归档 `DpsMeter.dll.1.5.1-verified.bak` |
| 1.5.0 | `7E55E457D605` | 328,704 | **实机打过**,归档 `DpsMeter.dll.1.5.0-verified.bak` |
| 1.4.1 | `93E691D89C5C` | 302,080 | 归档 `DpsMeter.dll.1.4.1.bak` |

**2026-10-03:导出已清空**(用户指令)。773 份旧导出(527MB)删除,仅 3 份 1.5.3 证据战场存
`_dpsm_work\export_archive_20261003.zip`。**新导出已起步**:20:52 试炼场(quest 9999)+ 20:54 实机场
(quest 411001)各一份,守卫全过 —— 新基准从这两份开始。

* 完整 1.7.11 哈希:`36EC96D4DBD8E221ED554476C299BD8DB4C9A1220A2A923DB16BC7BB4888BC42`(387,072B);前一版 1.7.10 = `BF2F174A4059125376946ABCB0E3E4A9176E6B360CAB209078F219A95389AE85`(386,560B),1.7.9 = `F3F73C81FF3D9CE0B903E5B4BB9C3F60062BF20F93118A853DBB9DCC34E7DBCB`(386,560B),1.7.8 = `0B33983646280E246AA9E5911AEAB0EC499FC22C6C796460299BD4BDC4B34880`(386,048B)
* 完整 1.5.5 哈希:`18E4D933C9C8724090FE276CE5E9F70CD844BF7E5AB038D3B335554691365FA9`
* 完整 1.5.4 哈希:`E645DAFE3757179A356C8024EA0F8091FC61A898735D40D138421FB5232402F6`
* 完整 1.5.3 哈希:`26CA67B35FBD585E60BCC24881C3134A41C6A4974BDE4A08F8CF2001C31E838D`
* 完整 1.5.2 哈希:`A149A59409E5F1E30FCA3D564B448E291EA3E1FE3472F5139F0A4FD76E5EDC73`
* 完整 1.5.1 哈希:`808235C57B5414BB082FD9223DFD642E9367A45F31718B77F4A963E3D6A6CAD3`
* **绝不回滚** `DpsMeter-1.0.48-crash.bak` / `DpsMeter-1.0.49-crash.bak`(启动即崩)
* 部署流程见第 7 节;归档必须**逐份按哈希核对它确实是该版本**,本次会话犯过一次"把 1.4.1 复制成了 1.5.0"。

---

## 4. 目标与用户的长期决定

**总目标**:构成/归属与游戏真实值对账,每处改动给证据。

用户已经拍过板、**不要重新讨论**的决定:

| 议题 | 决定 |
|---|---|
| 一场战斗被"战斗结束"信号切成多段 | **只加归组标记**(零行为改动),不合并统计 |
| 伤害总量口径 | **保持 `dealt` = 进入耐久**,用 `dealtWithAbsorbed` 对账 |
| 对账 KPI 的定义 | **冻结**,1.5.x 全程未动,以便与历史语料可比(定义见第 7 节) |
| 探针策略 | 一次上齐,不要"一个假设打一场" |

---

## 5. 现状总览:什么成立、什么不成立

### 5.1 成立(有实测证据)

| 结论 | 证据 |
|---|---|
| 1.5.1 修掉了一个**真回归**:全局规则持有者自己被双重计入 | `exactWithCrit` 50.1%(1.5.0 场)→ **80.4%**(1.5.1 场),回到同任务基线 72.9–81.7%;`[RULE] skip 持有者本人(仍登记为责任规则)` 在日志中实际出现 |
| 对账 KPI 定义未变,历史可比 | `reconcile.*` 字段名与判据自 1.3.x 未动 |
| 抗性曲线的"生效值"路径成立 | `AilmentCommonThreshold = 100`;`CalcValue(Type,v) = v*(100-抗性)/100` 验证 12/12 |
| 狂気 = **×2.5** | 924/924:残差 == `1.15^n × (狂気 ? 2.5 : 1.0)`;机制 `MadnessAllyBuffRatio/100`(250 开 / 100 中性) |
| 状态时间线通道工作 | `[TIMELINE] 读取=5221 单位=189 行=579 状态变=50 抗性变=529 丢=0 错=0`(1.4.1 只有 64 点采样) |
| 导出 JSON 结构自检有效 | `[JSON] 结构=OK 根键重复=0`;`check_export_schema.py --selftest` **52/52**,且**被证明能拒** |
| FACT 签名问题**已实机确认修好** | 覆盖 36.6%→**99.98%**、类 600/600→**271/2400**、溢出 3203→**0**(1.5.2 场 183213);见 5.2 / 第 6 节 P1 |

### 5.2 不成立 / 已知坏掉(诚实清单)

1. ~~**FACT 覆盖率实测只有 36.6%**(1.5.1)~~ **已结案**:1.5.2 实机 `[FACT] 覆盖=5582/5583`(99.98%)、
   `类=271/2400`、`类溢出=0`;同场离线重放独立给出 distinct=271,与插件逐位相等。
   1.5.1 旧身份在同一场重放只有 35.5%(1980/5582)。
2. ~~**`hitMatch` 判决不可审计**~~ **已结案**:1.5.2 每个事件都带 `hitValue`(5582/5582),
   实测 **`power / hitValue == 1.0` 占 5571/5582(99.8%)** —— 游戏钩子返回的 `__result`
   就是我们重建的**计算威力**(`calc.power`),在防御/属性/被伤害/已识别倍率之前。
   (隐患:`ExportService.cs:273` 仅在 `!=0` 时写 `hitValue`,真实 0 会与没测到同名。)
3. **会心实测通道一场都没匹配上**:`[RECON] 会心实测=0`。`GetFlyTextNumberSizeForAttack` 钩子
   历史上从未匹配(0/228,646)。**会心口径目前只能靠推断。**
4. ~~**`[FACT] 击=5220` 与导出 5055 个伤害事件差 ~165(~3%),机制未查明**~~ **已定位**:
   不是计数错,是 **1.5.1 那一场的事件流从 t=7.530s 才开始**(近 14 份导出里唯一一份
   `min_t != 0.000`),开头 7.53s 的事件丢了而钩子侧 static 计数器照数。1.5.2 同场五个
   计数器完全自洽,缺口 0。
5. **968 条未解释 ≈ 一条规则被少算 ×1.15²**(见 P0)。
6. 训练场城墙的 ×0.03 **故意没有建模**;明细页只是换了措辞。

---

## 6. 开放问题(按优先级;每条都带证据与判据)

### P0 —— 1.15² 少算:目前唯一真正的精度缺口(约占 19% 的命中)

* 现象:未解释 968 条,残留首位 **1.323(=1.15²)×483** + 1.322×295 + 1.15×123,**几乎全部来自 メアリー**。
* 方向:导出的 `residual = 游戏值 / 理论值`;**>1 表示我们少算了**。
* 标本(メアリー,`eff=10002`):`amount=184707`,`theory=139665`,
  `139665 × 1.3225 = 184706.96` —— 精确的 **×1.15²**。
  同一条命中里:全局通道折了 `x1.5209`(=1.15³),并抵消掉 3 份 `given#2/#5/#6/1006/-15`(各 1.15),
  `maxAbsorbed=3`。
* **它不是 1.5.0/1.5.1/1.5.2 引入的**:1.5.0 场里同一签名一模一样地存在
  (メアリー `r=1.323 n=468`、`r=1.322 n=288`、`r=1.15 n=75`)。所以是**先于 1.5.0** 的老问题。
* 待解的具体问题:规则「毒/凍結/火傷状態の敵全ての被ダメージがそれぞれ+15%」在游戏里
  **到底生效几份**?我们折 3 份(1.15³),游戏看起来是 5 份(1.15⁵)。
* **注意历史教训**:1.3.8 的文档注释记着,曾试过"按值消费多重集、每触发一个因子消费一份"的抵消法,
  **失败了**(~1700 条命中上多算 1.15²…1.15³)。所以现在 A5 只记证据、不动"按值无界抵消"的决策。
* 建议的**定向实验**(只测不猜):在某条命中上同时读出受击方
  「毒/凍結/火傷」三个状态位 + 该 +15% 规则的实际生效次数,把 `1.15^k` 与 k 直接对上。

### P1 —— FACT 表 —— **已实机确认、结案(2026-10-03,183213 那场)**

* 病灶有两层,**我第一版诊断是错的**,别重复:
  1. 上限太小:1.5.1 签名真实去重数 **1485 > 600**。覆盖率因此 36.6%。
  2. **身份选错了**:1485 里有 **1232 个只来自 `vicKey`** —— 一个逐实例 actor key。
     本场受害方是 187 个实例 / **只有 3 个单位种类**(ショゴス 5040 击 + 两个角色)。
* ⚠ **`类溢出` 不是"新签名数"**:它数的是"签名是新的、但表满没位置"的**命中次数**,
  同一个溢出签名会被重复计数。把 `600+3203` 读成 3803 是错的;判据只能是**重放**。
* ⚠ **先到先得**:表留住最早遇到的 600 个签名,只服务 2136 击;同样名额按"最大的类"来留能服务 3944 击。
  **一个早出现的稀有签名会永久占掉一个名额。**
* 1.5.2:身份改为 单位名+阵营,上限 600→2400,活体读取 420→900,状态集合规范化排序。
  离线重放:**240 类 / 5055 服务 / 溢出 0 / 余量 2160**。
* **实机结果(183213)**:覆盖 **5582/5583 = 99.98%**、类 **271/2400**、类溢出 **0**;
  离线重放对同一场也给出 271 类,与插件逐位相等。

### P2 —— ~3% 计数缺口 —— **已定位:1.5.1 那场丢了开头 7.53 秒**

* **答案:那一场的事件流不是从头开始的。** 首个事件 `t=7.530`;近 14 份导出(1.3.3→1.5.2)
  里只有这一份 `min_t != 0.000`,其余全是 `0.000`。开头 ~7.5s 的事件不在导出里,而
  `HitMatch*`/`FactStore.Observed`/`StateTimeline.Observed` 是 static,只在各自的 `Reset()`
  清零,所以照数。**为什么那一场在 7.53s 清掉了事件列表仍未证明**(已知触发点是
  `BattleSession.ResetActors()` 的 `Events.Clear()`),不编。
  1.5.2 同场五个计数器完全自洽:RECON 5583 = TIMELINE 5583 = HITDET(31+5551+1)
  = FACT 覆盖分母 5583;导出 events=5600(5583 dmg + 17 heal),其中 5582 条有有效 calc,
  所以 `击=5582`。`[HITDET] 产出=5636` 与匹配的差 53,是 `damage<=0` 早退**之前**就入队的
  `NoteHitDetail`(`Aggregator.NoteHitDetail` → `RecordHitDetail`),不是丢事件。
* 已逐条排除:同一场、同一进程、`run={id:1,seq:0}`(只有一次会话);
  `RecordDamage` 调用点唯一(`Hooks/BattleObjectHooks.cs:45`);
  `damage<=0 && nominal<=0` 的早退在计数之前;
  `FactStore.Observed++` 与 `Session.AddEvent` 是同一个 try 块里紧挨着的两句;
  `AddEvent` 只在 `Events.Count < 100000` 时跳过(5055 远未触及);`events` 导出无截断;
  `[JSON] 结构=OK 根键重复=0`。
* ~~**结论:机制未知。不要编解释。**~~ 1.5.2 加在 `[HITDET]`/`[FACT]` 行尾的 `导出事件=`
  让下一场一眼判定是"丢事件"还是"计数多记"。
* 副作用:因为插件被多喂了 ~165 次 `Observe`,**重放的"服务次数"与插件的计数天然不应相等**
  (2136 vs 2017)。**能下判决的只有 `distinct`**。

### P3 —— 会心实测通道是死的

* `critObserved` 全 0;`GetFlyTextNumberSizeForAttack` 从未匹配。会心只能靠
  `theory × critDamageRate/100 == gamevalue`(相对容差 0.002)推断。
* 现状可接受但不理想:会心是 `1/1.9`、`1/1.65`、`1/1.5` 这些残留的主因,无法与实测交叉验证。

### P4 —— 技术债(长期,优先级低于上面)

* `Aggregator.cs` 仍是巨型文件(1300+ 行),构成/折叠/导出/探针报告混在一起。
* 大量 `static` 状态,靠 `Reset()` 手工清理;新增状态忘了清就会让两场数据串在一起。
* **没有 git、没有测试工程**。回归只能靠"构建 + 反编译复核 + 实机一场 + 导出复核"。
  离线可测的部分已经抽到 `recon_probe`(179 条断言)+ 三个 Python 校验器。

### P5 —— 训练场城墙 ×0.03 未建模(已知,故意)

---

## 7. 不可破坏的纪律

1. **对账 KPI 定义冻结**(1.3.10 起,1.5.x 全程未动):
   * `GameValue = Applied + Absorbed`;`exact` = `Theory == GameValue`(严格整数相等)。
   * `exactWithCrit` = `exact` **或** `|Theory × CritDamageRate/100 − GameValue| / GameValue ≤ 0.002`。
   * `approx` = 相对差 ≤ 0.05;`theoryExceeds` = 未解释 ∧ 未被吸收 ∧ `Residual < 0.10`。
   * 分母是 `withCalc`。**改定义 = 语料报废。**
2. **任何导出 schema 变更都要升版本号**(`src/BuildInfo.cs` 是唯一真源,csproj `<Version>` 手工同步)。
3. **部署流程**:构建 → 反编译复核 → **按哈希核对后**归档旧版 → 复制 → **再核验部署文件哈希**。
4. **没被证明能拒绝东西的校验器不是校验器** —— 新增校验规则时必须同时加一条"必须被拒"的用例。
   同理:**新增 schema 要求时必须加一条"旧版本导出仍应被接受"的用例**,否则会把整个归档标红而自检照样全绿。
5. **每个新读都要有自己的 try/catch 和失败计数**;兜底值**不许**和真实类别同名;
   计数器必须真的被导出/打印,否则不算接线。
6. **凡是在战斗中才能读到的量,当场落盘,并且要能覆盖 100%,不许抽样。**
7. 改任何**纯函数参数**(签名、容差、键)之前,**先用已有导出离线验证**(第 8 节工具)。
8. 归档/回滚前**核对哈希与其声称的版本一致**。

---

## 8. 工具清单(什么时候跑什么)

**离线、不依赖游戏:**

| 命令(`cd _dpsm_work`) | 作用 | 期望 |
|---|---|---|
| `dotnet build src/DpsMeter.csproj -c Release -v minimal` | 构建 | 0 错 0 警 |
| `dotnet run --project recon_probe/ReconProbe.csproj -c Release -v quiet -- out.json` | 对账分类/Fold 语义/JSON 自检/StatusKey **真在执行** | **179 个断言全过(0 FAIL)** |
| `python check_time_single_source.py` | 时间来源唯一 | exit 0 |
| `python refactor_final_check.py` | 68 个 .cs(源码 65)无非法 UTF-8 / 无死符号 | exit 0 |
| `python check_docs_123.py` | 文档口径标记 | `TOTAL DAMAGE MARKERS: 0` |
| `python check_comp_baseline.py` | 构成基线 | exit 0 |
| `python check_export_schema.py --selftest` | schema 校验器自证 | **52/52**(含 1.1 台账、`givenFoldOn`、`taken` 恒等式) |
| `python check_fact_signature.py --selftest` | FACT 签名重放器自证 | **18/18** |

**拿到新导出后:**

| 命令 | 作用 |
|---|---|
| `python check_export_schema.py <export.json>` | 键/类型/覆盖率,必须 `problems=0` |
| `python v150_validate.py <export.json>` | 三条新通道计数 + 会心推断 vs 实测 + **KPI 对照同任务同口径历史** |
| `python check_fact_signature.py <export.json>` | 把 FACT 签名重放到这份导出:类数 / 先到先得覆盖率 / 是否饿死 |
| `python _dpsm_work\evidence_1152_residuals_150_vs_151.py` | 两场残留结构对照(改路径即可复用到任何两场) |

**也能只看日志八行:**`[JSON] 结构=`、`[RECON]`、`[HITDET]`、`[TIMELINE]`、`[FACT]`、`[GIVE]`、
`[MADAPP]`(1.5.4 狂気施加)、`[GIVAPP]`(1.5.5 授予来源)。

---

## 9. 历史验收账(1.5.2/1.5.3/1.5.4/1.5.5 逐条收账;**当前待办见 §9c**)

1.5.2 已于 2026-10-03 实机一场(`battle_411001_20261003_183213`),五条判据逐条结算见
`_dpsm_work/evidence_152live_VERDICT.txt`。**五条全部通过:**

1. ✅ `[FACT] 覆盖` = **5582/5583(99.98%)**;`类` = **271/2400**;`类溢出` = **0**。
2. ✅ 五个计数器自洽(缺口 0);那 ~165 已定位为 **1.5.1 那场丢了开头 7.53s**,本场不复现。
3. ✅ `hitValue` 5582/5582 齐全;实测 **`power/hitValue == 1.0` 占 99.8%**。
   → **已定案**:游戏 calc 的返回值就是我们重建的计算威力。
4. ✅ `[RECON] 计入会心` = **80.6%**,在预期内(会心实测仍 0,P3 不变)。
5. ✅ 968 那条 **×1.15² 结构不变**(473/336/142)。**根因已在 1.5.3 离线结案 —— 见 9b。**

### 9b. 1.5.3(已部署,未实机):P0 与受击方狂気都在离线结案

**没有再打一场,也不需要为它们各打一场。** 两件事都从磁盘上已有的逐击数据判出:

* **P0 的 ×1.15² = `[ド・マリニーの掛け時計]` 被整条搁置**,不是倍率模型错。病灶是状态列表用
  「と」连接(毒**と**火傷状態),而三处状态名匹配只认 `/ ／ 、 ・`。实测该规则全场
  **folded 0 / parked 960**,而那些命中残差恰好是 **1.3225 = 1.15²**。
  为什么代价是「整条不折」而不是「少折一个 ×1.15」:run 在 と 处断掉 → `stHits=1` →
  `JudgeClause` 的 それぞれ 叠加(`if (stHits > 1 ...)`)永不发生;**同时**残留的「毒」
  撞上通用关键词表 → `CondState.Unknown` → 记成 (条件性,未计入)。两个失效叠在一起。
* **受击方狂気 ×1.5**:1.4.1 只折了出手方(×2.5),持有者「挨打更疼」这一侧从来没建过。
  两张干净格 `0.9996→1.4954`、`0.9965→1.5011`,合并受控倍率 **1.4886**。倍率取实测 **1.5**,
  **不是** ratio/100(`MadnessAllyBuffRatio` 是味方增益,敌人身上读到 250,不是这个乘区)。
* **1.9 / 1.65 那批不是 P0**:残差恒等于 `critDamageRate/100`(190→1.9 共 649 击、165→1.65 共 76 击、
  185→1.85 共 2 击),而且是「这一击掷中会心」的差别。`IsCritExplained` 已把它们算进 exactWithCrit。
  **CritObserved 仍是 0/6220 → 会心目前只能推断 —— 那是 P3,不是 P0。**

离线重放(拿已有数据除以 1.5.3 会折的那两个因子,判据 `|residual-1| <= 0.002`):

| | 旧队 183213 | 新队 191159 |
|---|---|---|
| 折算前残差=1.0 | 3746 (67.1%) | 2060 (33.1%) |
| 折算后残差=1.0 | **4675 (83.8%)** | **5146 (82.7%)** |
| 净增 | +929 击 | +3086 击 |

折算后 1.323 / 1.322 / 1.15 / 2.85 / 1.984 **全部消失**,只剩会心带(已收走)、一个 1.5 带
(预测 119 击)、0.87 带(28 击,多算)、1.001 带(84 击,噪声)。

**已验证(2026-10-03 20:54 场,§7.2.75)。** 第六节对照表逐条收账:119 击疑点解除 —— 本场 1.5 带
149 击全是 `critDamageRate=150` 的会心,`victimMadnessOn`/`victimStatuses` 零漏读;ド・マリニー
942/942;受方狂気 3457/3457。剩余 2.3%(144 击)见 §7.2.75 四:先攒场次,不动手。

**攻方倍率已结算:不调。** 本场攻方狂気且受方非狂気 389 击,386 exact —— 旧队 1.3022 缺口确系
ド・マリニー 污染(§7.2.75 二)。

**复算入口**:重放脚本 `evidence_153_replay.py` 吃的两份战场(183213/191159)2026-10-03 起在
`_dpsm_work\export_archive_20261003.zip` 里 —— 解压后按原路径传入即可(清理记录:§7.2.74)。

---

### 9c. 现状 / 待办 / 目标(2026-10-03 深夜,专门写给接手协作的智能体)

**核心目标**:插件的伤害构成与归属要和游戏真实数字对得上,且每处改动都给证据(§1)。
**派生目标(用户当前的主线)**:把「每个角色 自身输出 + 团队 buff 对团队总伤害的贡献」做成可复算的表。

#### 已达成(全部实机,可复算)
* **伤害模型**:1.5.5 各场 `exact` 83–85%、`exactWithCrit` ~98%,`v150_validate.py` `problems=0`。
* **贡献表**(根目录 `dpsmeter_contrib.py` → `_dpsm_work/contrib_report.txt`):
  自伤 / 自身规则 / 受队友赋能 / 为团队赋能 四列**全部有主,未归因池 0.0%**(1.5.5 起,§7.2.80)。
  狂気(メアリー 自施加 ×2.5、ルゥ=ルルサ 给敌方 ×1.5)、赋予(マッドシーカー 的刻印授予)、
  全局规则(マッドシーカー 母なる変異の飛沫、メルティエル 海魔の残滓)都能点名到人。
* **搭配结论**:メルティエル+火砲(B)2 场 204.0 / 209.4M,**全部高于** ルゥ=ルルサ 组(A)4 场
  181.2–197.1M(两档不重叠)。原因 = 海魔の残滓 覆盖 99% 命中(×1.3225)对 狂気 ×1.5 只覆盖 51–60%
  (报告 `REPORT-两种搭配对比-20261003.txt`,记录 §7.2.78/§7.2.80)。
* 归因手段(下次要用同样的套路):**先反编译找字段/方法 → 再逐击导出 → 用数据验收**。
  A 的字段链失败后换成「施加侧钩子」才成功,教训写在 §7.2.78/§7.2.79。
* **离线贡献核心(阶段 A/B/C,2026-10-03,纯离线,未改插件)**:
  `_dpsm_work/CONTRIBUTION-DATA-DICTIONARY.md`(指标字典 + contribution JSON 草案 + S1–S12 手工样例)、
  `_dpsm_work/contrib/`(model / loader / attribution / aggregate / validate / report_text / report_json /
  run / compare;测试 `python -m contrib.tests.test_samples`)。1.5.5 场三条恒等式全过
  (逐击最大误差 1.16e-10、角色 1e-6/相对 3.8e-15、份额 1.000000000000),折叠记账 28369 = 28369 + 0,
  未归因 0.0%,攻击者主键覆盖 98.80%,byUnit given 6110/6110、madness 897/897,名称回退 0,
  总分可加和(基础 46,906,191 + 自身规则 91,670,167 + 辅助 65,289,054 = 203,865,411 = 分析池)。
  跨场(同 quest 411001):1.5.3 归因 73.86% → 1.5.4 85.26% → 1.5.5 **100.00%**(只反映归因元数据补齐)。
  记录 §7.2.82;命令见字典 §9/§10。

#### 待办(按价值排序,均不需要用户为验证专门打一场)
1. ~~D 攻击力加算区~~ → **已完成(1.7.4,`kind=atkadd`)**:队友给的攻击力加算按**给出者**归属;
   自己给自己的仍留 `baseCredit`(1.7.6 实测 `selfValues=7003`)。详见 §7.2.93/§7.2.94 与
   `_dpsm_work/CONTRIBUTION-TABLE-REPORT.md`。
2. **模型残差 2–2.9%**:1.5.3 场 144 击 = 0.87 多算带(≈1/1.15,条件折叠游戏没给)+ 1.15 漏折 17 击
   + `critDamageRate` 快照失配 ~28 击;1.5.5 的 comp B 场 `unexplained` 160(1.5.4 同组场 109)。
   **2026-10-04 增补(离线 8 场 40,269 击普查,§7.2.85)**:1.15 这条规则 **98.3% 完全对齐**;
   少折 ×1.15 164/×1.15² 56,多折 1/1.15 353/71/57 → **多折(481)多于少折(220)**,
   与 0.87=1/1.15 的多算带方向一致。k_extra 是净差,按规则标签分组后才能真正归因(未做)。
   **已确认与 1.5.5 无关**(该版只加归因元数据,一行折叠算术都没动)—— 待观察是否与 海魔の残滓 叠加相关。
3. **P3 会心观测**:`CritObserved` 11 场恒 0,会心只能靠 `critDamageRate` 推断。要真观测得另找通道
   (FlyText/伤害数字);注意 1.0.48/49 的 `ActDamage` 参数物化崩溃教训(绝不要照抄那种补丁)。
4. ~~小口径差~~ → **已定位(2026-10-03,**离线重放**,4 份导出一致)**:`totals.dealt` = "攻击者已识别的全部命中,
   **不分敌我**" = 我方 203,865,411 + 敌人打我方 14 击 99,347;而 `attacker="?"` 的 67 击 306,549 是**另一个**
   池(`totals.unattributedDamage`),`totals.taken` = dealt + unattributed。**不是计算错误,是既有口径定义。**
   复现脚本 `_dpsm_work/contrib_gap_dealt.py`(输出 `contrib_gap_dealt.txt`);1.5.3 / 1.5.4 / 试炼场同式成立。
5. **搭配结论已修正(§7.2.87 四)**:按队伍构成分组后 A(ルゥ=ルルサ)5 场 181.0–198.5M(均值 192.4)、
   B(メルティエル+火砲)4 场 197.1–209.3M(均值 204.3)—— **区间重叠,组内单场波动 5.8–8.8% 与组间差异同量级,
   不能断定 B 更优**。要判定需每组 6–8 场或控制变量;**在那之前不要再引用「B 更优」**。
   「メルティエル + ルゥ=ルルサ 同队」的叠乘假设仍可实测(要牺牲一个输出位)。
6. **阶段 E 已闭环**(1.6.0 实现、1.6.1 实机验收通过,§7.2.88);**F 游戏内 UI、G 攻击力拆分均已交付并部署**
   (1.7.0→1.7.7,§7.2.90–§7.2.96)。审计/设计/侦察三份预审已到齐并落地(§7.2.84)。
7. **跨场身份**:导出里没有持久角色 id(`actors[].key` 只在单场内稳定,`run.id/seq` 是场次计数),
   跨场比较只能按角色名(compare 报告已标注);样本 < 2 的组只列数值不给结论。
   要真正的跨场主键需要在插件里新增身份字段(属于阶段 C 的插件侧延伸,未做)。

#### 盘面快照
* **线上 1.7.34** = `7C8634263827160C3763BA303179710B87B200B3F50A1704E040D959C34AEF52`(532,992B;R84:**F3 受击来源拆分页一页一个角色** —— 用户报「当前查看受击来源的话多角色要滚动很久,能不能默认一页只显示一个角色的数据然后加个按钮用来切换所查看角色?」,拍板「在上方列出角色列表,鼠标点击切换,默认展示第一个角色」且不要整页列表。表格上方新增可点的**角色列表**(每段一个名字、选中的带 `▶`、每行 5 个折行),表格只印被选中的那一个角色的六张子表(默认列表第一个),页面自己的求和行改名 `全队合计`,选中态存 `TakenActor.Key` 而非下标。**数值/口径/导出/键名/配置键一字未动**,R83 的列宽与 R82 的键鼠行为一字未动,键盘零变化。用例 **1506→1526**(`ui/taken-page` +20)、变异 **261→265**、守卫口径 **162**。备份 `_dpsm_work\deploy-backup\pre-r84-03D021F9`;**未做**:不加键盘键(用户不要)、不做可配置键、不记住上一场看的人(重进页面回到列表第一个)、不改 `DisplayFormat.PadL`。)
* **上一版 1.7.33** = `03D021F99817A0208C9628E84FB1D0A3C8DB9F4516DF9F25776C3208943F87B3`(531,456B;R83:F3 受击来源拆分页的**两处显示缺陷** —— 用户报「1.我发现击数和占比列的数字贴在一起了,这是不是会导致误解? 2.伤害列写成'金额'是不是有些不妥?」,两条都成立:①`DisplayFormat.Pct` 的 `100.00%` 恰好 7 个显示列,而 `DisplayFormat.PadL` 不给已经填满的格子补位(`src/Ui/DisplayFormat.cs:166-170`),占比列 7 宽时击数 `2` 紧贴 `100.00%`,读成 `2100.00%`;②`金额` 是货币词而该格是伤害量。修法 = `src/Ui/TakenColumns.cs` 的 `T1Share`/`BShare` 7→8(贡献表自 R12 起就是 8),列名 `金额`→`伤害`,行宽 80→81 / 76→77。**数值/口径/导出/键名/配置键一字未动**,R82 的键盘与鼠标行为一字未动。用例 **1499→1506**(`ui/taken-page` +7)、变异 **258→261**、守卫口径 **162**。备份 `_dpsm_work/deploy-backup/pre-r83-93E6C827`;**未做**:不改 `DisplayFormat.PadL` 本身(全项目所有表格共用,改它等于同时改贡献页/时间表/详情页几何)、不改 F4 证据包诊断行里的 `金额=`(`src/Diagnostics/EvidenceExtractor.cs:204`,属证据包文本,留待单独一轮)、不为「两个右对齐数字列可能贴在一起」引入每列强制分隔符。)
* **上一版 1.7.32** = `93E6C8270C84C0896C67B21BC37B9E884B8A2349C374E580C9990C921AFDF3DC`(531,456B;R82:**把面板上已经印出来的快捷键条目变成鼠标可点**,键盘行为一字未改。用户报「当前f3和我电脑上其他按键冲突了,能不能改一下按键,或是将上方的fx快捷键切换视图全部改为鼠标点击切换?」,在「改键」与「加鼠标点击」之间由用户拍板「F3 保持不动,只加鼠标点击」,于是 F3 页的 `F3返回`/`Shift+F3 只看前衛`/`Home`/`End 首尾`、F5 页 `F5返回`、图表页 `F10列表`/`F12累计/每秒`、时间表 `F4 返回`、F6 页 `←`/`→ 翻页(20秒/页)`/`F7 筛选目标`/`F11`/`F12 换角色`/`F6返回`,以及名单页那条 `F8 显隐 F9 重置 F10 图表 F6 明细 F5 贡献 F3 受击来源 F4 时间表` 现在都能点。做法 = **纯文本模块 + 同一动作方法**:新建 `src/Ui/HotkeyBarText.cs`(`internal enum HotkeyAction` **按键命名**、`HotkeySeg{Text,Action}`、`Line()` 逐字重现改动前的字符串、`EstimateWidth()` 兜底测宽),`src/Ui/OverlayUGUI.cs` 把 `CheckKeys()` 的动作体抽成 11 个 `Act*` 方法并由 `DispatchHotkey` 调用(键与点击不会分叉),原 `CheckCopyClick()` 改名 `CheckMouseClick()`(**先**测热键条目、未命中才回落复制目标),悬停段 `Color.Lerp(Base, white, 0.45f)` 提亮;`src/Ui/OverlayUGUI.Rows.cs` 每段一个池内 `Text`(`Text.preferredWidth` 测宽、段间 8 px),F6 页把原先挤在锚定条(单格 `Text` 放不下点击区)里的键位提示**搬成一条新行**。**页面文案逐字未改(F6 那行是唯一例外:同样几个词换了一行显示);无新配置键;导出(`takenBreakdown` 1.1 / `contribution` 1.2)、列宽、行序、配色与数值一字未动。**用例 **1469→1499**(新增组 `ui/hotkey-bar`,组数 116→117)、变异 **253→258**、守卫口径 **162**。备份 `_dpsm_work/deploy-backup/pre-r82-2846C151`;**未做**:不改键位、不加真 uGUI Button/EventSystem、不做可配置的自定义键、隐藏面板时的 F4 证据包仍只能按键盘。)
* **上一版 1.7.31** = `2846C151E21272ED…`(526,848B;R81:**给受击来源拆分页的每个子表标签行一种鲜艳颜色**。六个标签行(`单位(攻击者)`/`种类(DamageSource)`/`属性(eDamageCalcType)`/`效果(m_effectId)`/`状态(异常/付与者)`/`其他`)过去一律 `TakenLineStyle.Dim` ⇒ `DimColor` 灰(`OverlayUGUI.cs:143`)，而 R80 去掉折叠后单场页面可以有 137 行(实机 1.7.30 那场：`rowsTotal=137`，内容高 2,196 : 视口 993)，标签行是那一段里唯一的分界标，用户报「全部置灰并不方便观看」。修法 = **分段标签 + 渲染层映射**：`src/Ui/TakenPageText.cs` 新增 `internal enum TakenBlock { None, Attacker, HitType, Attr, Effect, Status, Other }` 与 `TakenLine.Block`(`Add`/`AddBuckets` 带上标签，**只有六个标签行被打标**)，颜色留在渲染层 —— `src/Ui/OverlayUGUI.cs` 新增六个常量(青 `0.3/1/1` 单位、黄绿 `0.62/1/0.3` 种类、品红 `1/0.35/0.95` 属性、蓝 `0.45/0.65/1` 效果、粉 `1/0.5/0.75` 状态、红 `1/0.35/0.35` 其他；避开 header 琥珀 `1/0.83/0.45` 与 warn 橙 `1/0.55/0.35`)，`src/Ui/OverlayUGUI.Rows.cs` 的 `TakenColor(TakenLineStyle)` 改成 `TakenColor(TakenLine)` 并新增 `TakenBlockColor(TakenBlock)`。**页面字符串、列宽、行序、滚动与 Home/End、导出(`takenBreakdown` 仍 1.1、`contribution` 仍 1.2)与所有已发布数值/键名一字未动；无新配置键。**用例 **1460→1469**(组数 116 不变)、变异 **248→253**、守卫口径 **160** 不变。**顺带把 R80 的两条待实机确认项读掉了**（1.7.30 那场：战斗结束后按 F3 仍打得出上一场，Roster 已是 `未在战斗中` 而 Taken 页仍是 `任务 9999  45秒`；`scroll` 出现 `1203 = 2196 − 993` 即滚到底；该场导出整体可 parse，`takenBreakdown.schemaVersion` = 1.1、8 个受害单位 / 815 命中 ⇒ 1.7.29 的非法 JSON 确实已被 R80 修掉)。备份 `_dpsm_work/deploy-backup/pre-r81-214E8F10`；**未做**：不改页面文案/布局/导出、不做 `←/→` 回看更早场次、不做跨进程落盘、不做行虚拟化、不加配置键。)
* **上一版 1.7.30** = `214E8F1028B552A1…`(525,824B;R80:**受击来源拆分:让它活过战斗结束、并且不再省略**,顺带修掉一个把导出写坏的真缺陷。①**战斗结束后仍能看** —— `src/Output/TakenSession.cs` 的 `Get()` 原本只认 `Aggregator.Session`,而 `EndSession`/teardown 都会把它置 null ⇒ 一结束页面就打空态;现在与贡献表同一规则:`Aggregator.Session` 活着就用它,否则用 `Aggregator.History[0].Session`(**最近一场已结束战斗** —— `BattleSummary.Session` 就是导出写过的那同一个对象,finalize 只清 `ActorStats.Source` 原生引用,`Name`/`Team`/`Position` 快照与各项累计都留着),且已结束战斗的事件表不再增长 ⇒ **只算一次**(`Policy/TakenCachePolicy.cs` 的 `IsStale` 新增 `live` 参数,非 live 传 `double.MaxValue` —— 1 s 节流只对进行中的战斗有意义)。②**不再省略** —— 删掉 `TakenBreakdownPolicy.MaxBuckets = 64` 的折叠三件套(`MaxBuckets`/`FoldedKey`/`Fold`)与页面的三个上限(最多 12 个受害单位、每行最多 3 个 part、每单位至多 5 条维度行),改成**每个受害单位的每个维度一张子表**:`Ui/TakenColumns.cs` 新增 `BSubHeader(报桶数)`/`BHeader`/`BRow`/`BTotal("合计", …)`(`BName=46/BAmount=14/BHits=7/BShare=7`,`BLineWidth = 76 ≤ 94`),`Ui/TakenPageText.cs` 逐桶出行为一行、子表合计恒等于该单位的 `nominal`;分组改走**每个受害单位一个 `BucketIndex`**(Source/HitType/Attacker/Effect 四个 `Dictionary<int,int>` + Status 的 `Dictionary<string,int>`)—— 无上限后线性扫描是 O(hits×buckets);导出桶键也随之不再需要「折叠行落盘成 `0`」的特例。③段自述 **`takenBreakdown.schemaVersion` 1.0 → 1.1**(唯一差别 = 维度不再有桶上限;`contribution` 段仍 **1.2**、已发布数值与键名一字未动),`_dpsm_work/check_export_schema.py` 同时接受 1.0(1.7.29 及更早)与 1.1 并**拒绝** 1.7.30 仍自称 1.0。④**顺带修掉一个真缺陷** —— R79 的 `src/Output/TakenSession.cs` 有六处把 `JsonText.Str(...)` 直拼进对象,而它**只转义、不加首尾引号**(全仓 101 处调用只有这六处忘了自己写引号)⇒ 1.7.29 写出的每个 `takenBreakdown` 段都是 `"name":T.O.W.E.R.typeR` 这种**非法 JSON**,任何解析器都读不了(页面读内存模型故看不出;**冻结语料 35 份全早于 R79、不含这一段,所以 R79 的全部闸门对它是盲的** —— 线上语料 schema 检查 `UNREADABLE: Expecting value: line 1 column 2754714` 抓到);现在六处显式加引号,并新增 `tests/BehaviorTests/Cases.TakenExport.cs`(**用 `System.Text.Json` 把 `AppendJson` 的字节解析回来**再断言每个文本字段都是字符串、含引号与换行的名字能原样回读),为此 `src/Output/TakenSession.cs` 进入行为套件的编译集(`BehaviorTests.csproj` + `Stubs.cs` 的 `Time.realtimeSinceStartup` / `Aggregator.History`)。⑤滚动新增 **Home/End**(跳到顶/尾,`Ui/OverlayUGUI.cs` 的 `HandleScroll`);F3 进入/返回与 `Shift+F3`(只看前衛)不变;`Ui/OverlayUGUI.Rows.cs` 的 F3 分支改用三键记忆化的 `ResolveTakenLines(...)`(breakdown 引用 + 过滤开关 + 是否 live)。**未做**:不改已发布数值与键名、不做 `←/→` 回看更早场次、不做跨进程落盘(已导出的 `takenBreakdown` 段就是落盘形态)、不做行虚拟化。用例 **1439→1460**、变异 **244→248**、守卫口径 **159→160**。备份 `_dpsm_work/deploy-backup/pre-r80-D48E6F77/`;**部署后不得重建**(同一源码两次 Release 构建得到同尺寸不同 SHA:`121E0EBB…` → `214E8F10…`)。⑥**现场残留与闸门** —— 1.7.29 在 2026-10-07 13:17–13:23 写的 3 份训练场(9999)导出**全都不是合法 JSON**(就是这个缺陷的现场),读活目录的四条闸门(`live_log`/`test_gate`/`factsig`/`selftest/pairtrusted`)同时被它们绊倒;处置 = **隔离原件**(Move-Item 到 `_dpsm_work\quarantine-broken-1.7.29\`,字节、哈希、README 与放回命令都在),活语料 **147 → 144 份**,隔离后 `test_gate` 64/0、`factsig` exit 0、`pairtrusted` 11/11 全部转绿,只剩 `live_log` 在说「日志说这份被导出过、文件不在了」—— 它说的是实话,而 `LogOutput.log` 每次启动被覆盖(用户下次进游戏即自愈),故**不**把它加进 `ALLOWED_NONZERO` 免检;`acceptance_r80` = **44 条命令 / 76 条检查 / 1 项不一致(`run_exit/live_log`)**))
* **上一版 1.7.29** = `D48E6F778FD993C4…`(525,312B;R79:**受击来源拆分** —— 回答「这一场里每个单位挨的伤害分别来自谁/什么」。受害侧每次命中按**游戏口径** `Nominal` 登记一行 `TakenHit`(站位在**该单位首次受击**时快照:1 前衛 / 2 後衛 / 0 未读出,之后移动不改写),`src/Policy/TakenBreakdownPolicy.cs` 按受害单位分组,给出 `byAttacker`(事件记的攻击者)/`bySource`(DamageSource)/`byHitType`(eDamageCalcType)/`byEffect`(技能 `m_effectId`)/`byStatus`(异常与**游戏记的**付与者)五个**各自完整划分同一笔 `nominal`** 的维度,并把「攻击者不明」「同队自伤」两条独立通道与 `taken + residual == nominal` 一起钉成恒等式(行为用例 + 导出守卫双重);桶上限 64、超出折叠成一条(**折叠发生在排序之前**),桶上的 `quality` 延续 `hitDetail.match` 的规矩(`""` 或 `近似 a/h`)。F3 = 「受击来源拆分」(页内 `Shift+F3` = 只看前衛):80 列单位行 + 每单位至多 5 条维度行(每行最多 3 个 part),最多 12 个受害单位,口径行逐字写着 `超出剩余耐久 = 前者-后者,不是被吸收`(全页 `被吸收` 只出现这一次)。导出新增顶层段 `takenBreakdown`(`schemaVersion 1.0` / `method by-event/1` / `basis nominal`),**`contribution` 段与已发布数值一字未动**(`contribution.schemaVersion` 仍 1.2,历史导出一字未改;线上 `exports\` 已 144 份);新增 7 个 src 文件(共 933 行)与新用例文件 `Cases.TakenBreakdown.cs`(204 行)、`Cases.TakenPage.cs`(172 行)。**两处故意偏离**:不加 `Debug/TakenProbe` 配置键;`CompositionProbe.Text.cs` 的三个标签方法改为委派新的纯策略 `src/Policy/DamageSourceLabelPolicy.cs`(字符串逐字未变)。**未做**:改已发布承伤数值(C 档,需先定口径)与 F6 逐条行的受击拆分。用例 **1328→1418**、变异 **233→244**)
* **上一版 1.7.28** = `2D9A5073468FCB5C…`(512,000B;R78:**给两个词正名** —— 面板上的 `实际伤害` 改成它实际印的量、`被吸收/无效化` 撤下。①过去的 `· 实际伤害 {finalDamage}` 在溢出命中上印的是 `BattleObject.Damage` 的**返回值**(R76 已证它是**溢出量**,定律 798/798),而 `· 被吸收/无效化 {absorbed}` 印的是 `nominal − res` = **目标的剩余耐久** —— 于是 Boss 身上飘 `596363` 的面板却写「实际伤害 96363 + 被吸收/无效化 500000」;现在普通命中印 `· 游戏口径 N`(= 游戏入参 `__0`),返回值报溢出的命中印 `· 超出剩余耐久(溢出) A · 目标剩余耐久 B(…非吸收;是否落地看命中前后 Life,本行不断言)`。②同一行的两个后缀过去 `if (absorbed > 0) … else if (theory > 0) …` **二选一**,恰好把会心 ×1.5 的超量命中行的 `剩余倍率` 藏掉(只剩 `96363/397575 = ×0.242` 这种假异常倍率)—— 现在互不排斥,且残差**分子改用游戏口径**(`AbsorbWording.ResidualBasis`),同一行上 `×1.500` 与「超出剩余耐久 96363」并排可见。③运行日志 `[ABSORB]` 行改名 `[OVERFLOW]`、战末行与 F6 汇总行同步换词;关键判定之后另加一行 `[ABSPROBE] note`(把判定翻成一句话,例:`verdict=oversizedPool ⇒ 耐久未变化(lifeDrop=0),无落地可观测;…非吸收。`)。④新增纯策略 `src/Policy/AbsorbWording.cs`(141 行 —— 正名文案的唯一落点,行为套件直接执行)与新用例文件 `tests/BehaviorTests/Cases.AbsorbWording.cs`(146 行 / 18 例)。**不改判定层、不改记账口径、不改导出键与数值**(`contribution.schemaVersion` 仍 1.2,143 份历史导出一字未改);**未做**:C 档(改 `Hooks/BattleObjectHooks.cs:51` —— 已发布的承伤数值在超量命中上仍记的是溢出量,修订需先定口径)与面板侧显示目标耐久变化(需新增跨层通道)。两处故意偏离已记账:普通命中取词按 `absorbed > 0` 分支;`brk.Residual`/`calc.residual` 保留原基数(它是 `forensics` 分桶键),只把**文本**基数换成游戏口径。用例 **1310→1328**、变异 **227→233**、源码 **112→113 个 .cs**。备份 `_dpsm_work/deploy-backup/pre-r78-42713774/`)
* **上一版 1.7.27** = `42713774815A1A47…`(509,440B;R77:**报告层两处读数缺陷**,判定层与记账一字未动。①`[ABSPROBE] sum` 的 `ovz=<次数>/<落地>/<溢出>` 原本把两个族群混成一行(金额对**所有** `IsOversized()` 累加、次数只对生命佐证的 `Oversized` 计数),于是 2026-10-07 那场读出 `ovz=0/6500000/2358285` 却配 `ovzPool=13` —— 现在 `ovz=` 的次数与金额同族群,另立 `ovzAll=`(全部 `Oversized*` 族群的独立计数器,恒等于四族群之和),顶层 `pool=`/`partial=` 改名 `ovzPool=`/`ovzPartial=` 以消除与 `carrier(...pool...)` 的同名歧义。②`None`(落空判定)没有计数器 —— `calls=5489` 减去可计族群 5470 = 19 次只能靠减法推 ⇒ 新增 `none=` 与 `full=`(**只**认量测到 `lifeDrop == nominal` 的整击落地),并新增用例保证 14 个判定计数之和恒等于 `calls`。③`Debug/AbsorbProbeMaxRows`(默认 400)不动 —— 本场 `rows=413 dropped=5057 key=13` 确已饱和,但属观测体量选择;新的 `none=`/`full=` 已能不靠行预算答出「整击落地多少次」。**不改判定层、不改记账口径、不改导出形状**(schemaVersion 1.2);用例 **1307→1310**、变异 **223→227**。备份 `_dpsm_work/deploy-backup/pre-r78-42713774/`)
* **上一版 1.7.26** = `0165D187…`(508,928B;R76:**超量命中单独判定** —— 把「被吸收/无效化」从**推断**改成**判定**。R75b 两场实机定出定律 `res == max(0, nominal − lifeBefore)`(800 条探针读数里 798 条可读的**全部成立、0 违例**)⇒ 游戏返回值是**溢出量**,插件 `被吸收 = nominal − res` 在超量命中上恰好等于**目标剩余 Life**,两个已发布字段**互换**。本轮:`res > 0` 自成一族 `Oversized*`(`落地 = nominal − res`、`溢出 = res`),**以 Life 移动为准** —— `lifeDrop == nominal` 一律判「整击落地」,R75 的假阳性桶 `masked`(790 行)随之删除;固定池对象(`ショゴス` 的 `Life` 恒 500,000、`inv=1`)单列 `OversizedPool`;固定池行、Life 读不到的行、`dropped` 行都不混进超量命中;关键行另有**独立行预算**(`Debug/AbsorbProbeKeyRows`,默认 200),免得 11 条决定性行再被行上限丢进 `dropped`。**不改任何已发布的承伤数值**(影响面:本轮 21 条 + 历史 408 条,单次最大 269,104;留待 R77 连同「无敌对象算不算承伤」一起定);用例 **1298→1307**、变异 **218→223**。备份 `_dpsm_work/deploy-backup/pre-r76-CFDD2BD5/`)
* **上一版 1.7.25** = `CFDD2BD5…`(506,368B;R75:**给「被吸收/无效化」加了一台「先读后命名」的探针** —— 该标签自 1.5.5 起只是 `nominal − damage` 的**别名**,却连着被当成机制读:46 份导出 **397 条**记录、**395 条差额恰好 500,000**、受害方**全是 `ショゴス`**,而 20 张主数据表里**没有任何字段/行/值等于 500,000**,boss 的运行时天赋只有 `1002 ModeChange` + `6 攻击力/150/-1`;`timeline` 488 行对受害的三个战斗对象**零行**。现在每场在既有的 `BattleObject.Damage` 前缀/后缀里读受击方 `Life`、`Character.Barrier`(`IsActived`/`mLife`)与五个无敌族标志,把差额**分类**成 `barrier/pool/unknown/takeover/fixed/invincible/masked/unreadable`(读不到 ⇒ `Unreadable`,**绝不**当载体),战末打一行 `[ABSPROBE] sum`;**不改记账口径、不改显示层、不改导出形状**(`schemaVersion` 1.2);障壁类 8 个 Harmony 补丁**默认关闭**(`Debug/AbsorbProbeHooks=false`)且**不进 `PatchAll`**(`PatchAll` 会安装所有带 `[HarmonyPatch]` 的类 ⇒ 带特性等于默认开;1.0.48/1.0.49 的启动崩溃发生在 thunk **转换参数**时,所以真正的保险是开关而不是签名)。本轮还纠正上一轮的错误结论:「500,000 与伤害大小无关」**不成立** —— `Hooks/BattleObjectHooks.cs` 的 `(__result > 0) ? __result : __0` 会把**整击被吸收**记成满额伤害,故那 397 条只是子集,新增的 `masked=` 桶专量这个盲区。用例 **1275→1298**、变异 **211→218**。备份 `_dpsm_work/deploy-backup/pre-r75-DF70F1A9/`)
* **上一版 1.7.24** = `DF70F1A97F3A…`(489,984B;R74:**修「测量仪」的读数单位** —— 你第三场仍然「初动 6 秒的技能 5 秒就显示放出来了」。R71 的算术与 R72 的时序都没错,错在校准读的是 `Skill.FirstCoolTime`(**秒**,邪龍の息吹 = 6)却当成**单位**去和 `WaitCountFrame`(= 150)比 ⇒ `waitFrames > firstCoolFrames` 把**每个槽、每一帧**都拒掉 ⇒ `samples` 恒 0 ⇒ 原点永不 decided ⇒ `[CLOCK] origin=none` 是每一场的必然(R73 的证明:`samples=` 是跨帧保留的最大值;扣住让 `EventCount` 恒 0 所以 `events` 抢不了先;units/窗口/名单三条拒因全被排除;按单位算 7 个槽全都 ≤ 主表初动 ⇒ 本该当场 applied)。现在:①初动改读**单位制**的 `Skill.m_data.m_firstCoolTimeFrame`(字段在**主数据**类上;`Skill.m_firstCoolTimeFrame` 是 `CS1061`),秒值 ×units 只作**记录在案的退路**;②拒因**具名** `LagReason`,`TryLag` 成 `Reject` 的薄包装;③新增 `[CLOCK] calib` 行(attempts/party/slots/usable/via(field/fallback)/first(sec/frame/wait)/rejected(noFirst/wait/units/window/range))—— 决定帧**必然**过不了窗口条款,旧的 `samples=0` 天然为 0;④技能时间线进证据包 `skill_timeline.txt`(+manifest 校验),页面时刻从此可文件级复核;⑤`[AUTOSK] chg` 增 `first=`/`firstFrame=`(读不到打 `?` 而不是 0)。**口径与 1.7.23 相同**,只是仪表终于能自证;**不动任何伤害/归属数值、不改导出形状**(`schemaVersion` 1.2);用例 **1254→1275**、变异 **203→211**。**仍未定案**:`m_firstCoolTimeFrame` 是初始/目标值还是实时剩余值(本轮不写死,实时剩余会让 lag≈−active 被既有边界拒),以及实机确认 —— 需要一场新战斗的 `[CLOCK] origin=+0.9Xs` + `calib … usable=N via(field/fallback)=N/0`。备份 `_dpsm_work/deploy-backup/pre-r74-F83D369E/`)
* **上一版 1.7.23** = `F83D369E4C10…`(486,912B;R72:**让 R71 的原点修正真正落地** —— R71 算对了 +0.90 s 却每场都被 `reason=events` 拒绝(它只从第 2 帧起尝试,而游戏在创建 session 的同一帧就打出了开局伤害)⇒ 你看到「发动时刻还是比初动早、完全没有改变」。现在①**在创建 session 的当场**尝试对齐,②证据来晚时把开局伤害/治疗**先扣住**再按**到达时刻 + lag** 重走记录器(纯策略 `ClockOriginHoldPolicy`,有界 256、溢出即拒绝 `reason=hold`),③不走记录器的几处按同一常数搬,④`[CLOCK]` 行每条分支都带 `samples=/active=/hits=/held=`。**口径与 1.7.22 相同**(游戏自己的战斗开始),只是现在真的被应用;**不动任何伤害/归属数值、不改导出形状**;用例 **1205→1254**、变异 **189→203**)。上一版 **1.7.22** = `5DB365C62D35…`(481,792B,备份于 `_dpsm_work/deploy-backup/pre-r72-5DB365C6/`;R71:**战斗钟的原点对齐到游戏自己的战斗开始**(补回开局 0.90 s)。三条独立测量一致:自动技能充能计数器(槽开局初始化为 `FirstCoolTime`、发动后重置为 `CoolTime`)、游戏自己的屏幕倒计时不变量、页面「最早发动」对照主表初动;开局第一次采样一次性前移,边界写在 `BattleClockCalibrationPolicy`(纯策略),拒绝理由进 `[CLOCK] origin=none reason=…`;页面加「时刻起点 = 游戏自己的战斗开始」那行;**旧文件沿用旧原点**,按秒桶边界平移 0.9 s;**不动任何伤害/归属数值、不改导出形状**;**实测该版一次也没应用成功,见 1.7.23**)。上一版 **1.7.21** = `5D0942C743CE…`(475,648B,备份于 `_dpsm_work/deploy-backup/pre-r71-5D0942C7/`;R70:时间表**只统计我方**(三路统一团队判据 `SkillSidePolicy`,页面通道行加 `剔除非我方 N 条`)+ 一行的发动时刻放不下就**往下撑**(续行只印时刻、每行 14 个、最多 3 行,`+N` 移到最后一个续行))。上一版 **1.7.20** = `9E66D3EE9D89…`(473,600B,备份于 `_dpsm_work/deploy-backup/pre-r70-9E66D3EE/`;R69:**「调用 ≠ 发动」** —— 发动判据改为游戏自己的 `status=Using`(新纯策略 `SkillActivationPolicy`),`Charge`/`Usable` 记为试触发;折叠窗口改成**该技能自己的冷却**(9 场语料 184 违规 → 0、411001 那场 35 → 0);页面加 `试N`;撤回 R66「充能不是发动的闸门」;删掉 R66 的记录钩子与 `rec` 通道)。上一版 **1.7.19** = `5BA37D6C896E…`(472,576B,备份于 `_dpsm_work/deploy-backup/pre-r69-5BA37D6C/`;R67:用户截图核对时间表后修连发标记(`并N条M格`)与时间格宽度,奥义/特殊改挂 `GameCmdExecuter.ActExecutePlayer{ActiveSkill,Skill,SpecialSkill}`(R66 的记录钩子一整场未被调用),`gameIdx` 结案)。上一版 **1.7.18** = `D17400F05314…`(468,480B,备份于 `_dpsm_work/deploy-backup/pre-r67-D17400F0/`;R66:**技能发动时刻做成悬浮窗的一页 + F4 换岗** —— 面板可见时 F4 打开「技能时间表」(我方每单位 × 每技能的发动的战斗时钟秒 + `xN`/`n=`/`med=` + 两条通道条数),面板隐藏时 F4 仍是按需证据包;新增只读探针 `SkillTimelineProbe` + 只读后缀 `GameCmdExecuter.AddPlayerSkillGameRecord`(**唯一**能同时看到奥义/特殊/自动的观测点,**是否等于发动时刻尚未证实**);用 9 场语料修正 R65 两条口径 —— `minCoolTime`/`maxCoolTime` 是**技能等级区间**(L1 = min、满级 = max;5 单位 × 2 等级 10/10),~~**充能不是发动的闸门**~~(**R69 已撤回**);トレイラ 中位间隔 **9.00 游戏秒**(47 个样本);探针另加 `inst=`/`cmdidx`/`act=`;**不动任何伤害/归属数值、不改导出形状**)。上一版 **1.7.17** = `FA8E59188E0A…`(454,144B,备份于 `_dpsm_work/deploy-backup/pre-r66-FA8E5918/`;R65:实机数据证伪 R63 的 ×30 —— `auto_skill` 主表的 `minCoolTime`/`maxCoolTime` **就是游戏自己的充能单位**(线上 `Skill.CoolTimeFrame` 字面相等 9/9),**删掉** `*CoolTimeFrames` 两列错数与产生它们的 `SkillCooldownPolicy`(+16 例用例/2 条变异),信封改给实测 `unitsPerGameSecond`;探针修 4 处 + 新增 `[AUTOSK] roster`;**当前语料 82 份**,9999 一律 `not_comparable`)。上一版 **1.7.16** = `5F9234EF331E…`(451,072B,备份于 `_dpsm_work/deploy-backup/pre-r65-5F9234EF/`;R64:自动技能的**运行时**探针 `AutoSkillProbe` —— `[AUTOSK] act`/`chg`/`SUM`,读的是线上 `Skill` 实例;纯规则 `AutoSkillCadencePolicy`;**不动任何既有数值**)。上一版 **1.7.15** = `68E10640CC92…`(438,272B,备份于 `_dpsm_work/deploy-backup/pre-r64-68E10640/`;R63:「自动技能」主表转储(`auto_skill`,20 张表 / 输出 21 个文件)⚠️ 它带的 `SkillCooldownPolicy` 已被 R65 删除)。上一版 **1.7.14** = `C9D1B0CC9FAF…`(435,712B,备份于 `_dpsm_work/deploy-backup/pre-r63-C9D1B0CC/`;R62:命中记录错配「可证伪即拒绝」+`hitMatch=3`/`hitDetail.matchRejected`、离线残差游戏口径、全局敌方受伤因子移入 `takenMult`)。上一版 **1.7.13** = `32BFEC3B6A88…`(435,200B,备份于 `_dpsm_work/deploy-backup/pre-r62-32BFEC3B/`;R61/用户判断:同队/自我伤害移出归属池,`contribution.schemaVersion` 1.2;`damageLedger` 增 `selfTeam*`;离线核心按文件的 `schemaVersion` 选模式)。上一版 **1.7.12** = `F791F1CFD0E5…`(434,688B,备份于 `_dpsm_work/deploy-backup/pre-r61-F791F1CF/`;R60:自伤三件套 + 根 `config.filterFriendlyFire` + crosscheck 的 1.1 `totalDamage` 修正;R57/R60 的记录在 `REFACTOR-BATCH-*.md`,不再新增 `SESSION-STATE.md` §7.2.x)。上一版 **1.7.11** = `C1DBBD8FF43F…`(433,664B;R57:引用绑定持久文件 + 战斗编号 battle-ref/1 + 精确选场 `battle_select.py`;备份于 `_dpsm_work/deploy-backup/pre-r60-C1DBBD8F/`)。更早的**基线 1.7.11** = `36EC96D4DBD8…`(387,072B;F5 输出分组 `自身 \| 他人因你 \| 被队友分走` + 两条逐角色恒等式 + 版面守卫双向化 + `check_live_log` 两处误判修复;§7.2.100)。前一版 **1.7.10** = `BF2F174A4059…`(386,560B;闸门伪运行修复 + `[COMP]` 重算开关对齐;§7.2.99)。1.7.9 = `F3F73C81FF3D…`(GivenTalent 开关下传 + 逐击 `calc.givenFoldOn`、`giveApplied` 双计修复(新增 `rosterAudit.giveFoldHits`)、UI-DIAG `unattrRow`、`check_live_log.py`;§7.2.98),
  前一版 **1.7.8** = `0B3398364628…`(386,048B;**贡献契约 + 五任务集成 §7.2.97**:P0-B `totalDamage=analyzableDealt` 与 `damageLedger`/三覆盖率(P0-A 验证闸门状态机、P0-C 配对影响 A≡B、P0-D 任务适用性 full10/partial9/not_comparable7、P1-A `atkadd` self 改 actor key、P2-A 上一场缓存与未归属透传)),
  1.7.7 = `7425139C3652…`(381,952B;表格对齐打包 §7.2.96:`Fit` 按显示列截断 + 合计行同几何 + 取整统一 + `Amt` 余量 + 字体节流 + `knownLimits` 与离线一致),
  1.7.6 = `BB96DA65E9A8…`(379,904B;F5 改等宽字体 + 口径说明 §7.2.95)、1.7.5 = `64EDA364851D…`(378,368B;改正 `knownLimits` 陈旧断言;`atkadd` 已于 1.7.4 实机验收:ルナリス 25.2%,§7.2.94),1.7.4 = `6B6691977BA3…`(378,368B;**含** F5 表格页 §7.2.90 + `paramOwners` §7.2.91 + 扫描完整性 §7.2.92
  + **攻击力加算归属 atkadd** §7.2.93),备份 `.1.7.3.bak` = `238799AB…` / `.1.7.2.bak` = `71C83819…` / `.1.7.0.bak` = `C1A4F8C1…`;
  **owner 语义已被数据判定为「给予者」**(§7.2.92:ownerOther 12,539 vs ownerSelf 2,944,两侧不一致 0),跨单位攻击力 owner 唯一 = ルナリス;
  回退链:
  `DpsMeter.dll.1.6.1.bak`(`C67055E6AE35…`,**已实机验收通过**)、`DpsMeter.dll.1.6.0.bak`(`A286224C74B2…`)、
  `DpsMeter.dll.1.5.5-verified.bak`(`18E4D933…`)。**1.7.0 的界面还差目视验收**(UI 只能由使用者确认)。
  **1.6.0 的实机验收抓到一个真缺陷**(导出把 factor 截成 4 位 → 贡献段无法从文件复算,58 个字段 ~1e-5),
  1.6.1 改为往返精度输出(§7.2.87);**1.6.1 已于 2026-10-04 02:19 实机验收通过** ——
  `crosscheck` status=OK / mismatches=0,schema 与 v150 problems=0,**阶段 E 闭环完成**(§7.2.88)。
  (`.bak` 档案实测 2026-10-04:插件目录 **105** 项,其中 `.bak` **102** 个、`DpsMeter.dll.*.bak` **34** 个;回滚档案不是文档;**两个 crash.bak 绝不回滚/删除**)。
* **当前语料 = 冻结快照 35 份**(411001×25 / 试炼场 9999×9 / 700817×1;版本 1.5.3→1.7.11;**22 份含 `contribution` 段**(schema 1.0 ×13 / 1.1 ×9),13 份无段 = 1.5.3–1.5.5,1 份 1.6.0 不可复算;**快照外的场次不计入本批**。**历史口径**:按 32 份重跑 = full 14 / partial 9 / not_comparable 9(29 份时为 12 / 9 / 8):新增的 1.7.10/1.7.11 场次全部落进既有类别,9999 训练场一律 `not_comparable` —— **没有出现新类别**)。
  **B 组 5 场**(197.1–209.3M,均值 203.0),A 组 5 场(181.0–198.5M,均值 192.4),**区间重叠**(§7.2.88)。
* 守卫 **17 项 Python 闸门**全 exit 0(export_schema / **check_contribution_layout** / **contrib.tests.test_gate** / **crosscheck --selftest** / fact_signature(含 --selftest)/ refactor_final_check / docs_123 / v150_validate / test_samples / golden155 / **phase_e_dryrun** / **contribution_applicability** / **pairtrusted_impact** / **check_p2a_summary_and_lastbattle**);
  `recon_probe` ALL CHECKS PASSED(179 个断言调用点);构建 0 警 0 错。
* 阶段 A/B/C 的最终状态(§7.2.82):contrib 命令退出码全 0,输出留档 `contrib_verify_155.txt`;
* **1.7.7 上线证据**(§7.2.96):离线布局守卫 `check_contribution_layout.py` 在 13 份导出 / 441 行上 **0 违规**,`--selftest` 用 1.7.6 语义反证 **164 处违规** ⇒ 守卫有牙;两个对抗性预审 subagent 的发现(roster 预算退化、kind/side 未护、数值列无余量)已全部在 rev2 修掉。
  **重新构建的 DLL 与当时部署中的 1.5.5 哈希完全一致**,部署未被改动。
* **高风险改动的前置(§7.2.83,用户指令)**:
  * 回退锚点已建立:`DpsMeter.dll.1.5.5-verified.bak`(340,992B,`18E4D933…`)
    + `_dpsm_work\src_snapshot_155.zip`(288,979B,`E4A0D4DB…`,解包回环 62 文件全命中);
    步骤与判据见 `_dpsm_work/ROLLBACK-1.6.0.md`。
  * 阶段 E 硬验收闸门已备好:`python -m contrib.crosscheck`(插件 `contribution` 段 ↔ 离线核心逐字段比对;
    `--selftest` 实测能接受忠实数据、拒绝被篡改数据)。回归证据 `python -m contrib.legacy_diff`
    裁决 `MATCHES-LEGACY-ON-SHARED-COLUMNS`(新核心没改任何既有数字)。
  * 预审在跑(3 个智能体):贡献核心审计 / 阶段 E 设计 / 阶段 G 侦察 → `_dpsm_work/REVIEW-*.txt`。
  * 阶段 E 干跑已过(`contrib.phase_e_dryrun`):真实导出 + 离线算出的段 → schema 守卫 problems=0 + crosscheck OK;
    体积实测:聚合段 25.9KB(0.116%),逐击明细 1.4MB(6.26%)→ 聚合常开、逐击明细放开关。
    `check_export_schema.py` 已能校验可选的 `contribution` 段,自测 17 例全过。
  * 阶段 E 的**算法本体已成两个独立实现**:Python 核心与 `_dpsm_work\contrib_cs`(C#,src 之外),
    在真实 1.5.5 场上**逐项一致**(总数/前五角色/11 角色/21 规则/20 关系),两者都过两道闸门。
    距落地只差接线(内存事件版 + ExportService 追加 + cfg 开关 + 版本号)。
* **新发现并已修(§7.2.83 五)**:把核心跑在**试炼场导出**上暴露负贡献(credited 412% / unattr −312%);
  根因是 0 < factor < 1 的减伤折叠被计入 M。已改为不计入 M + 默认拒绝分析 quest 9999(须 `--allow-training`),
  新增单测 S13 与负份额断言;**普通战斗数字零变化**。
* `_dpsm_work` 顶层 103 个文件(新增贡献核心的 4 个 recon 探针与输出 + `contrib_gap_dealt.py` + `contrib_verify_155.txt`);
  可再生的 artifact(反编译 dumps、`__pycache__`)用完即删,别囤。`contrib/` 下 17 个文件(含 5 个报告)。

#### 工作方式(硬约束,来自用户)
* **不要为了验证一个假设就要求用户再打一场** —— 能离线判的必须离线判完(§1)。
* 每个数字都要能复算;写文档必须标注**实测 / 离线重放 / 推断**(§11.3)。
* 改完立刻跑:构建 + `recon_probe` + 五个守卫;改 .md 后回读那几行(§2 编码/工具坑 4)。
* 文件交流用编辑/写文件工具,不要用 PowerShell 整文件读写含中文的文件(§2 坑 1–2)。

---
## 10. 细节在哪(别重复劳动)

* `_dpsm_work/SESSION-STATE.md`(**4583 行,主档**)
  * §1–§6:目标、关键路径、热键、已实现功能、关键 API 发现、已知硬限制
  * §7.2.1 … §7.2.100:**逐版决策与实测记录**,`§7.2.100` 是**最后一个带版本号的条目**(R57/R60 改为 `REFACTOR-BATCH-R57.md` / `REFACTOR-BATCH-R60.md`);§7.2.100 = 1.7.11:F5 输出分组 `自身 \| 他人因你 \| 被队友分走` + 两条逐角色恒等式 + 版面守卫双向化 + `check_live_log` 两处误判修复;§7.2.99 = 1.7.10:闸门伪运行修复 + `[COMP]` 开关对齐;§7.2.98 = 1.7.9 集成:GivenTalent 开关下传 + 逐击 `calc.givenFoldOn`、`giveApplied` 双计修复 + `giveFoldHits`、UI-DIAG `unattrRow` + `check_live_log.py`;
  `§7.2.91` = (**母表实测推翻 §7.2.90(B)** + 参数所有者通道 1.7.2);
  `§7.2.90` = F5 独立表格页 + 友军攻击力核查(其 (B) 小节「友军给攻并不存在」**已作废**,原因见 §7.2.91 第一节:
    §7.2.89 = 名单页总贡献看板,1.7.0;
    §7.2.88 = 阶段 E 实机验收通过,1.6.1;
    §7.2.87 = factor 截断缺陷与结论修正;
    §7.2.85 = 第三场 B 组 + 1.15 规则普查;
    §7.2.84 = 阶段 E 实现与三份预审;§7.2.83 = 回退锚点/验收闸门;§7.2.82 = 阶段 A/B/C;§7.2.80 = 1.5.5 验收)
  * §7.3:IL2CPP 类型坑;§9 部署流程;§10 探针开关
  * §4c:验证工具表
* `_dpsm_work/ARCHITECTURE.md`(**907 行**)
  * §1 模块地图(61 个 .cs);§2 一次命中的数据流;§3 构成模块;§4 **不可破坏的约定 1–44 条**(44 是最新的「连接词是语法」)
  * §4c/§6b:加"结构化孪生键"的配方;§7 已知技术债
* `_dpsm_work/ARCH-REVIEW-1.5.md`:1.5.0 那次架构审视(路线 A/B/C 的来源)
* 根目录 `DpsMeter-文档索引.md`:**唯一的当前状态索引 / 总入口**(2026-10-03 起;§7.2.81 起为唯一入口文档)
* 根目录:**只剩 `DpsMeter-使用说明-完整版.txt`(面向玩家)+ `DpsMeter-文档索引.md`(唯一的当前状态
  索引 / 总入口)**。逐版说明 1.4.0–1.5.5(8 份)2026-10-03 深夜归档删除到
  `_dpsm_work\doc_archive_20261003.zip`;0.9–1.3.10 的 84 份更早已删 —— 决策记录仍在 SESSION-STATE §7.2.x
* `_dpsm_work/evidence_1152_*.{py,txt}`:1.5.2 的诊断证据(残留对照、探针输出、日志行)
  * `_dpsm_work/evidence_152live_*`:1.5.2 **实机**这一场的全部复算证据与结论,
    主件 `evidence_152live_VERDICT.txt`(判据逐条结算;1.5.1 反编译对照已于 2026-10-03 删除——可再生)
* 根目录 `dpsmeter_contrib.py`:**队伍贡献分析 Stage 0**(§7.2.76/§7.2.77)—— 自身输出精确;1.5.4 导出起
  given/madness 按 `byUnit` 归因,无来源/队外 → **排除单列**(用户口径);报告 → `_dpsm_work/contrib_report.txt`。
  ⚠ 它是**旧口径**(直接伤害与"为团队赋能"两列重叠,总贡献不可加和);新版核心见下一条,新结论以新版为准。
* `_dpsm_work/CONTRIBUTION-DATA-DICTIONARY.md`:**贡献指标字典(阶段 A)**——口径/公式/归属阶梯/理由码/
  JSON 草案/S1–S12 手工样例/§10 验收数字。**改贡献口径必须先改这里。**
* `_dpsm_work/contrib/`:**阶段 B/C 离线核心**(method=log-share/1,只读导出,不碰插件)
  * `python -m contrib.run` → 单场报告 `contrib/reports/report_<导出名>.txt` + `contribution` JSON
    + `…legacy.txt`(Stage 0 兼容视图)
  * `python -m contrib.tests.test_samples` → S1–S12 单测(不需要任何导出;改核心后必跑)
  * `python -m contrib.compare` → 跨场比较(按 任务/插件版本/队伍构成 分组)`contrib/reports/compare_*.txt`
* `_dpsm_work/ROLLBACK-1.6.0.md`:**回退预案**(1.5.5 锚点、回退步骤、成功判据、实施纪律)。
* `src/Output/Contribution.cs`(纯核心)/ `src/Output/ContributionSession.cs`(战斗模型适配器):
  **阶段 E 1.6.0 的贡献段实现**;核心无 Plugin/IL2CPP 依赖,故 recon_probe 与
  `_dpsm_work/contrib_cs`(把**真实源码**编进离线工程)都能直接跑它。
* `_dpsm_work/contrib/tests/test_golden_155.py`:把已公布的 1.5.5 数字(含每一类理由的观测计数)钉成回归测试。
* `_dpsm_work/review_contrib_core/`:审计方自己的独立脚本与原始输出(可复跑复核审计结论)。
* `_dpsm_work/REVIEW-*.txt`:子智能体预审报告(贡献核心对抗审计 / 阶段 E 设计 / 阶段 G 侦察)。
* `_dpsm_work/contrib/crosscheck.py` / `legacy_diff.py` / `rule115_census.py`:阶段 E 硬验收(交叉实现比对 + 自测)、
  新旧口径回归、以及 **1.15 规则普查**(残差结案材料,计划阶段 G 第 1 项,见 §7.2.85)。
* `_dpsm_work/PROJECT-DIRECTION-AND-IMPLEMENTATION-PLAN.md`:**用户给出的总方向 + A–G 分阶段计划 + 智能体分工**,
  顶部有进度行。**下一步主线以它为准**;阶段 E 已闭环,F/G 已交付并部署。
* `_dpsm_work/export_archive_20261003.zip`:旧导出清空后仅存的 3 份战场(2.2MB;解压可复算 1.5.3 离线重放)
* `_dpsm_work/evidence_153live_{py,txt}`:1.5.3 **实机**验证(205449 场)—— 逐带收账、2.3% 未知面明细
* `_dpsm_work/evidence_contrib_join.*` / `probe_join_detail.*`:贡献归因的联结测试与结构探查(§7.2.76)
* `_dpsm_work/recon_probe/`:离线断言工程(**改对账/Fold/JSON/StatusKey 语义时必须在这里加断言**)
* 关键开关:`BepInEx\config\dev.dpsmeter.cfg` 里 `DamageComposition`/`Forensics`/`ReconcileCalc`/
  `GivenTalent`/`StatusResist`/`Madness`/`StateTimeline`/`FactStore` 现均为 `true`。
  另:1.5.4 起 `MadnessApplier`(狂気自施加/施加者)、1.5.5 起 `GivenGiverHook`(授予来源)默认 true。
  ⚠ `RuntimeLog.Init()` **每次启动游戏会删日志**,所以只有最新一场的 `[RULE]/[STATE]/[PARAM]` 留存。

---

## 11. 协作时请特别注意

1. **不要相信本文件或 SESSION-STATE 里的数字,除非你复算过。** 本次会话里我自己就写错过两次
   (一次把"重放服务次数 = 插件计数"当成交叉校验通过,其实是循环论证;一次把 `类溢出` 当成新签名数)。
   两处都已更正,并且工具现在会主动打印警示。
2. **改动前后都要留下"哪个数字因此变了"的记录。** 用户明确要求每处改动给证据。
3. **区分三件事**:什么是**实测**的、什么是**离线重放**的、什么是**推断**的。写文档时必须标出来。
   目前:伤害模型 = **实机**(exact 83-85%、exactWithCrit ~98%);15² / 受方狂気 / 攻方狂気 = **实机**;
   贡献归因(byUnit)= **域内实机 100%**(§7.2.80);残差 2-2.9% = **实测量出、机制未判**;攻击力加算区 = **已拆**(1.7.4 起队友给的按给出者 `kind=atkadd` 归属,自己给自己的仍留 `baseCredit`,§7.2.93)。
4. 遇到查不出来的东西,**写"没查出来"并说明已排除了什么**,不要编机制(见 P2 的处理方式)。

> **部署状态(R67 起)**:DLL = **5BA37D6C**…(**472,576 字节**,1.7.19;用户截图核对后修连发标记 `并N条M格`、时间格 5→6 列,奥义/特殊改挂 `ActExecutePlayer{ActiveSkill,Skill,SpecialSkill}`(通道 `skl`),`gameIdx` 结案)。上一版 **D17400F0**…(468,480 字节,1.7.18,备份于 `_dpsm_work/deploy-backup/pre-r67-D17400F0/`;①**F4 换岗**(用户选定):面板**可见**时 F4 打开新页「技能时间表」,面板**隐藏**(F8)时同一个键仍是**按需证据包**,战斗结束的自动抽取不变;②**9 场语料修正 R65 的两条口径** —— `auto_skill` 的 `minCoolTime`/`maxCoolTime` 是**技能等级区间**(L1 = min、满级 = max;5 单位 × 2 等级共 10 个观测点),**充能不是发动的闸门**(471 次发动里 157 次在 `Charge`;≥6 个单位的中位间隔短于充能 ⇒「充满后等下一次普攻」作为通则**撤回**);③新增只读探针 `SkillTimelineProbe` + 只读后缀 `GameCmdExecuter.AddPlayerSkillGameRecord`(**唯一**能同时看到奥义/特殊/自动的观测点,**是否等于发动时刻尚未证实**,故页面自报通道条数);探针另加 `inst=`/`cmdidx`/`act=`;**不动任何伤害/归属数值、不改导出形状**)。上一版 **FA8E5918**…(**454,144 字节**,1.7.17;R65:实机数据证伪 R63 的 ×30 —— `auto_skill` 主表的 `minCoolTime`/`maxCoolTime` **就是游戏自己的充能单位**(线上 `Skill.CoolTimeFrame` 与主表值字面相等 9/9),**删掉** `minCoolTimeFrames`/`maxCoolTimeFrames` 两列错数与产生它们的 `SkillCooldownPolicy`(+16 例用例/2 条变异),信封改给实测 `unitsPerGameSecond`;探针修 4 处 + 新增每单位一行 `[AUTOSK] roster`)备份于 `_dpsm_work/deploy-backup/pre-r66-FA8E5918/`。**当前语料 82 份**(411001/700817/试炼场 9999;9999 一律 `not_comparable`)。上一版 **5F9234EF**…(**451,072 字节**,1.7.16;新增只读探针 `AutoSkillProbe` —— 从**线上 `Skill` 实例**侧把自动技能的**发动时刻**(`[AUTOSK] act`)/**充能轨迹**(`[AUTOSK] chg`)+ 收尾中位间隔(`[AUTOSK] SUM`)写进运行日志,并新增纯规则 `AutoSkillCadencePolicy`)备份于 `_dpsm_work/deploy-backup/pre-r65-5F9234EF/`。上一版 **68E10640**…(**438,272 字节**,1.7.15;新增「自动技能」主表 `auto_skill` 的转储(20 张表 / 输出 21 个文件)+ 冷却单位纯规则 `SkillCooldownPolicy`(⚠️ R65 已删);**不动任何既有数值与既有 credit**)备份于 `_dpsm_work/deploy-backup/pre-r64-68E10640/`。上一版 **C9D1B0CC**…(435,712 字节,1.7.14;命中记录错配改「可证伪即拒绝」+`hitMatch=3`/`hitDetail.matchRejected`、离线残差改游戏口径 `model.game_residual`、全局敌方受伤因子移入 `takenMult`)备份于 `_dpsm_work/deploy-backup/pre-r63-C9D1B0CC/`;上一版 **32BFEC3B**…(435,200 字节,1.7.13;同队/自我伤害移出归属池、`schemaVersion` 1.2)备份于 `pre-r62-32BFEC3B/`;上一版 **F791F1CF**…(434,688 字节,1.7.12)备份于 `pre-r61-F791F1CF/`;上一版 **F6948470**…(433,664 字节)备份于 `_dpsm_work/deploy-backup/pre-r57-F6948470/`,更早在 `pre-r56-390C1340/`、`pre-r55-76CEAC00/`、`pre-r54-3A89D30A/`、`pre-r53-AA836C06/`、`pre-r52-28B8CCAF/`,基线 **36EC96D4**…(387,072 字节)在 `baseline-1.7.11/`,回退为一条 Copy-Item。**当前语料 103 份**(411001/700817/试炼场 9999;9999 一律 `not_comparable`)。
