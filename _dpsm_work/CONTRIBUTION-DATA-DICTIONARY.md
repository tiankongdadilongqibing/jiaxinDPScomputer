# 贡献指标与数据契约(第一版,草案冻结)

> 阶段 A 交付物。本文件是"DpsMeter 总贡献分析"的指标字典,不依赖任何代码实现。
> 基线:插件 1.5.5;证据来源导出 `battle_411001_20261003_235204.json`(21.9MB,quest 411001,119.07s,result Lose)。
> 证据等级:实测(SS,来自真实导出字段)/ 离线重放(SR,用导出数据复算得到)/ 推断(IN,尚未验证)。
> 上游依据:`PROJECT-DIRECTION-AND-IMPLEMENTATION-PLAN.md` 第 3、5 节;`DpsMeter-文档索引.md`;`_dpsm_work/HANDOFF.md`。
>
> **现状补充(2026-11-26 R116, 1.7.64 上线)**:线上 DLL = `66264B694720C6DD4E8EE76A703E672F12BA3EF2D77E6946E1D72F3182736F89`(619,520 B;替换前 = `E9FDD125167E9466E95040D472831C901CEA60C80D6B68002A41428EC50FD9A6`,619,008 B,备份 `_dpsm_work/deploy-backup/pre-r116-E9FDD125`)。**版本号 1.7.63 → 1.7.64**。①`overflowCensus` 升级 `schemaVersion` **1.1** / `method` **`published-vs-landed/2`**:新增 `legacyPublished`(pre-R114 溢出记账反事实值,与 `published == landed` / `nominal` 保持三口径独立可比)与 `lifeHealed`(受击后瞬时回血/复活 `lifeAfter > lifeBefore` 独立计数,`CorroboratesOversized` 按 `landed == lifeBefore` 佐证而不再误记 `lifeMismatch`;实测 1.7.63 210 条溢出击 210/210 精确满足 R76);②`giveTalentRaw` 新增 `shareTrackedScans`/`shareFallbackScans` 只读计数自证 `GivenShareRegistry` 扫描路径;③`check_export_schema.py` 补全 `givenCopies.skipped`、`actors[].survival`、`actors[].profile`、`skillTimeline.enemyRows`、`overflowCensus` v2 与 `share*Scans` 守卫(`--selftest` **119→134**,全量 97 份 1.7.62/1.7.63 实机导出 0 问题)。**R114 引用注意**:自 **1.7.63** 起,`totals.dealt`/`actors[].dealt`/`events[].amount` 在溢出命中上记为**落地伤害(`nominal − overflow`)**,会比游戏战报小一个溢出总量;需要游戏原生战报口径时必须读 **`totals.dealtWithAbsorbed`**(逐击读 `events[].nominal`),切勿跨 1.7.62 与 1.7.63+ 混比 `totals.dealt`。**R113 语料口径统一**:70 份 1.7.62 导出 `givenCopies` 根计数汇总为 **hits 35,473 / sameGi 25,330 / diffGi 11,608 / unreadGi 0**(单击可兼中两桶,带 `calc` 子集为 `23,890 / 11,579`);27 份 1.7.63 导出因词条轮换 `diffGi=0/skipped=0`。`contribution` 仍 **1.2**(`log-share/2`)、`takenBreakdown` 仍 **1.1**、`skillTimeline` 仍 **1.0**。用例 **1913→1920**、变异 **351→354**;**语料 986 份**(411001×31 / 9999×303 / 其余 652)。
> **现状补充(2026-11-25 R115, 1.7.63 上线)**:线上 DLL = `8974C1D7E05A7FF47413F7F39D579CAE1FA163867920073D2161AA677D04FB8C`(615,424 B;替换前 = `DEA8E93442D13788F86235DAE87E001520EB995623A06B4608A08A1A9C56485A`,599,552 B,备份 `_dpsm_work/deploy-backup/pre-r115-DEA8E934`)。**版本号 1.7.62 → 1.7.63**。①R113 异 `gi` 重复赋予去重落地(`givenCopies` 新增 `skipped`);②R114 `Published` 口径切换为 `Landed(nominal, result) = max(0, nominal - result)`(溢出命中记真实落地量、`nominal - amount` 为溢出量);③P2 在 `actors[]` 增量新增可选键 `survival{minHpPct,endHpPct,endLife,endMaxLife,dead,deathCount,deathTime}` 与 `profile{unitId,level,maxLevel,rarity,rank,classId,job,tribeId,attrId,attrName,hitType,position,awaking,skillLv,spSkillLv,base,live,equips,readErrors}`(仅观测/采集成功时写出,不影响既有口径与旧导出校验);`contribution` 仍 **1.2**(`log-share/2`)、`takenBreakdown` 仍 **1.1**、`skillTimeline` 仍 **1.0**。用例 **1891→1909**、变异 **343→349**;**语料 959 份**(411001×31 / 9999×278 / 其余 650)。
> **现状补充(2026-11-16 R113+R114,探针轮)**:线上 DLL = `DEA8E93442D13788F86235DAE87E001520EB995623A06B4608A08A1A9C56485A`(599,552 B;替换前 = `D0546FEF0393EF2C66EE9BD473199992F640EE60CD12F620B611CBD96713E802`,593,408 B,备份 `_dpsm_work/deploy-backup/pre-r113-D0546FEF`)。**版本号 1.7.61 → 1.7.62**。**本轮只加只读探针,`contribution`(1.2)/`takenBreakdown`(1.1)/`skillTimeline`(1.0)与全部已发布数值一字未动**。新增/改动字段(全部只读,审计用):①**`calc.fold[]` 的 `given` 步**新增可选键 `gi`(该授予条目的拷贝序号 `Talent.GetGiveIndex()`)、`cond`(逐字条件文本,如 `GiveTalent(1)`)、`tptr`(授予实例指针)、`tdptr`(主数据行指针);读不到就不写(**绝不写 0**,`model/fold-step` 用例钉住)。用途:本周竞技场把**同一条被伤害-50%** 以两个副本挂给每个单位(`gi` 1/2、条件 `GiveTalent(1)/(2)`,游戏 `Check` 两条都成立),插件两份都乘(0.25)而游戏只认一份(0.5)⇒ 1,852 条命中残差恰 **2.000**、去掉一份后 832 条回到 1.000;去重键要从这些字节里定(同 `gi` 的重复**确实**相乘:`1006/-10` 两份 = 1.1²,98,280 条命中成立)。②**`giveTalentRaw[].entries[]`** 新增 `tptr`/`tdptr`(同一原因);③新根键 **`givenCopies`**:`{hits, sameGi, diffGi, unreadGi}` —— 同一击把同 (type,value) 折两次的命中数,按副本形状与读失败拆开。④新导出段 **`overflowCensus`**(`schemaVersion` **1.0** / `method` **published-vs-landed/1**):`calls`/`oversized`/`withheld`、`published`/`nominal`/`result`/`landed`/`lifeDrop` 五组和、`lifeReadable`/`landedCorroborated`/`nominalCorroborated`/`lifeMismatch`、有界 `rows[]`(每条 `t`/`victim`/`nominal`/`result`/`lifeBefore`/`lifeAfter`/`landed`/`lifeDrop`)。三个口径的定义:**published** = 今天发布的量(`res>0 ? res : nominal`,即溢出命中上记**溢出量**)、**nominal** = 游戏入参 `__0`(游戏自己的战报口径)、**landed** = `nominal − res`(真正进耐久的量,下限 0)。实测样例(battle_411001_20261115_231400-003,t=27.57,ショゴス):`nominal` 576,015 / `published` 76,015 / `landed` 500,000 / 命中前 Life 500,000。**引用注意**:1.7.62 之前没有这两个字段/段;`overflowCensus` 是**测量**,不是对「应该记哪个」的裁定 —— 裁定(PROJECT-STATUS 的 R114 下一步)才改记账。用例 **1875→1891**、变异 **339→343**、schema `--selftest` **116→119**;**语料 889 份**(411001×25 / 9999×214 / 其余 650)。
> **现状补充(2026-11-01 R111)**:线上 DLL = `D0546FEF0393EF2C66EE9BD473199992F640EE60CD12F620B611CBD96713E802`(593,408 B;替换前 = `436A573DBE77EDB4ECA39899A10DFF76B2BC29640672115EDC1F40E6BBC9B1A1`,590,848 B,备份 `_dpsm_work/deploy-backup/pre-r111-436A573D`)。**版本号 1.7.60 → 1.7.61**。**新增导出段 `skillTimeline`**(`schemaVersion` **1.0** / `method` **skill-activation/1**;audit only,**不属于 `contribution` 契约**,`contribution` 仍 1.2、`takenBreakdown` 仍 1.1):`rows[]` 每个(单位, 技能, 类型)一行,`t[]` = 保留的发动时刻(战斗钟秒)、`merged` = 距上次不足该技能自身冷却而并进同一行的次数、`tries` = 没执行的调用数、`desc` = 游戏自己的 `Skill.Description`(主数据表没有奥义/特殊文本,只有发动时读得到,按 `DescChars` 截断);`attemptRows[]` 只有计数、没有时刻;段头 `cmd`/`skl`/`tries`/`foreign`/`dropped`/`droppedAttemptRows`/`clockShift` 是「这一段到底看不看得见」的自述。**已发布数值一字未动**。用例 **1852→1875**(**143 组**)、变异 **333→339**;`check_export_schema.py --selftest` **116/116**;构建 0 警告 0 错误;验收 `acceptance_r111` = **44 条命令 / 76 条检查 / 0 项不一致**(唯一非零 = 既有的 `crosscheck(batch)` exit 1);崩溃 `.bak` 哈希未变。活语料 `exports\` **738 份**(411001×22 / 9999×78 / 其余 638;1.7.61×2 / 1.7.60×616 / 1.7.59×22 / 1.7.58×97 / 1.7.57×1)。**命名注意**:源码与守卫注释把这一轮标成 `R101 (1.7.61)`,与已提交的 **R101(1.7.53 / PairTrusted)** 同名但不同轮 —— 以版本号 **1.7.61** 为准。**实机已验证(2026-11-01 22:45–22:50 两场)**:411001 那场 `rows 14 / attemptRows 5`、`cmd=46 / skl=22 / tries=17 / foreign=0 / dropped=0`,计数自洽(`cmd = Σn(43)+Σmerged(3)`、`skl = Σn(22)`、`tries = Σtries = ΣattemptRows.count(17)`),14 行 `desc` 全部非空(44–158 字);9999 那场 `rows=0` 但 `foreign=35`(「没有行」≠「功能没开」);两份 `check_export_schema.py` 均 problems=0,证据包 `extract_verify.py --bundle` PASS。**既有遗留**:离线核心仍 `log-share/1`,插件自 1.7.42 起 `log-share/2` ⇒ `contrib.crosscheck` 报 1 项 `MISMATCH contribution.method`、`comparison_eligibility` 判 `actor_credit` REJECTED,拟作 R112。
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
> **现状补充(2026-10-10 R91)**:插件 **1.7.41**(线上 DLL = `016EBC9EA794A51392CC9A6B11E07CED781A8AE83D3DA2F64451DF705EE6072E`,548,352 B)。R90 上线后用户复测:**后排角色仍有自伤**。查清 R90 只挡了「owner == 受害者」那一半 —— `回復反転` 的 Damage 调用传 `attacker = null`、`owner = 治疗者`,当治疗者是**同队另一人**时,owner 回退仍把**治疗者**写成了攻击者。实测(2026-10-10 `battle_9999_20261010_200352`)每一条跨单位同队命中都与该单位**刚施放的一次治疗**在时间与目标上 1:1 配对,金额恰为治疗的 **1.20 倍**(18,245→21,894 / 23,366→28,039 / 15,119→18,142)。判据因此从「owner == victim」推广为「**owner 与受害者同队**」,抽成纯函数 `AttributionPolicy.OwnerFallbackNamesNoAttacker`;`attr` 用 `O:self` / `O:team` 两个标记区分。**本字典的指标定义与字段契约一字未动**(`contribution` 仍 1.2、`takenBreakdown` 仍 1.1)。用例 **1639→1645**(新组 `policy/owner-fallback`)、变异 **286 条**(本轮 +1)、源码 **128 个 .cs**。线上 `exports` 写本文时已 **178 份**。
>
> **现状补充(2026-10-10 R90)**:插件 **1.7.40**(线上 DLL = `2395006C398B06A979230A6B815CA38573465D08782C0E01A8A3749B465EB3D4`,548,352 B)。R90 修的是用户报的**「后排角色为什么会有自伤」**:F5 贡献表的「自伤」列**全部**由 `回復反転`(heal reversal)事件填出,而游戏对这些调用传的是 `attacker = null`、只给 `owner`,且 `owner` **就是被打的那个单位自己**;插件原先的 `source = owner` 回退于是**把受害者写成了攻击者**,同队判定成立 ⇒ 记成该单位的「自伤」(实测 2026-10-10 `battle_9999_20261010_001551`:224 条回复反転**全部** `attr=O`、其中 **198 条 `atkKey == vicKey`**)。现在 `Aggregator.Stats.cs` 认出「owner == victim」这个自引用并**丢弃它**(`attr` 记为 `O:self`),`friendly` 仍为真;`Output/Contribution.cs` 把同队判定**提到「有无攻击者」之前**,于是这些命中仍进 `selfTeam*`、**不会**被误分类成「未识别的敌方攻击者」,`totalsDealt == analyzable + outsideTeam + selfTeam` 恒等式不变;唯一变化是**不再有角色被记上一笔它没做过的自伤**。**本字典的指标定义与字段契约一字未动**(`contribution` 仍 1.2、`takenBreakdown` 仍 1.1)。用例 **1629→1639**(新组 `extract/self-ref`)、变异 **285 条**(本轮 +2)、源码 **128 个 .cs**。线上 `exports` 写本文时已 **177 份**。
>
> **现状补充(2026-10-10 R89)**:插件 **1.7.39**(线上 DLL = `3DB5A2A7E88C1890BC405C3D7DDFF69718BB790F8A29A4F548D1E36765F91C3F`,548,352 B)。R89 是**方案 B**(攻击力加算的**归属 + 引用值实算**),用户拍板 **(a) 转移口径** —— 受益者 `baseCredit` 减、施加者 `assistCredit` 加,**总量不变**,与既有 `Actual+30` 的处理一致。两场探针数据(quest 9999 镜像战 / quest 411001 训练场)给出三条确证结论:①**引用型加算 = 系数 × 实时值,不是平加** —— `[賢導]トレイラ` 在 34 秒内 `life/def/mdef` 恒为 `21015/202/319`,而 `power` 随 `Rate+500` 的有无在 **6032 ⇄ 32087** 跳,反解 `P=B(1+r/100)+a` 得 `B=5210.909` 与 `5210.984`(**差 0.0745**);同签名内对 `def+mdef+0.04*life` 回归 `power`,四个独立单位的斜率是 **1.0202 / 1.0192 / 1.0207 / 1.0219** ⇒ 三项**逐 1:1 进入攻击力**,旧代码把 `Actual100(/refCurrentDefense0)` 当 `+100` 量级差 10~100 倍;②**参照基时刻不构成差异** —— 两场 399 行里 `snap*` 与 `live*` **完全相同(0 行不同)**;③**归属可用队伍限定的声明匹配唯一确定** —— quest 411001 素質三项 `matched=15519` 唯一施加者 `[闇惑]モネモネ`,`ambiguous` 全是 Rate 项,`paramOwners` 证实素質的 `owner` 与 `keyOwner` **都**记成持有者。当量:quest 9999 素質贡献 ≈ **303,300**(占我方总伤害 910,623 的 33.3%),而 モネモネ 当时的 `totalCredit` 仅 4,297.1。实现:`Model/AtkAddFold.cs` 的 `Compute` 新增 `holderDecls` 重载(引用型按 `value/100×RefValue` 实算;「可匹配且持有者未声明」⇒ emit 成 grant fold,**`SelfValues` 语义不变**),新增 `AtkAddItem.RefValue`、`AtkAddRow.{Granted,HolderKey,HolderName,DeclKeys}` 与计数器 `RefValueUnread`/`SelfNotDeclared`;`CompositionProbe.Chain.cs` 新增 `FillRefValues`(复用**已有**的 `LifeOf/DefOf/MdefOf`,**零新增游戏读取**)与 `HolderDeclaredKeys`(空 roster 返回 null = 无证据);新增纯策略 `Policy/AtkAddGrantPolicy.cs`(队伍限定的唯一声明匹配,无/多声明者返回 null);`Output/ContributionSession.cs` 新增 **`ResolveGrantedAtkAdd(BattleSession)`**,**改事件数据本身**(`calc.atkAdd[].ByUnit`)并在 `ExportService` 写 events **之前**调用 —— 保证**序列化文件与贡献段不会各说各话**;幂等(解析不出回退 `HolderName`)。**归属必须在导出时定**:名册要到战斗结束才完整,每击判定会把后来加入的单位报成「没人声明」(R87 已踩过)。**不可建模的引用(如 `ExistenceTime`)绝不判为授予**。**导出形状未变**(`calc.atkAdd` 字段集固定,`emitted == rows` 等结构不变量自动保持),但**数值语义变了**:含引用型加算的历史数值不可比。用例 **1600→1629**(新增 `atkadd/grant` + `atkadd/grant-match` 共 29 例)、变异 **280→284**、源码 **127→128 个 .cs**。线上 `exports` 写本文时已 **176 份**。备份 `_dpsm_work\deploy-backup\pre-r89-A145BA09`。**未做**:全量 284 条变异未跑(只跑本次改动面);`n0_acceptance.py` 未跑(收敛 R9 仍指向 `acceptance_r84`)。

> **现状补充(2026-10-09 R88)**:插件 **1.7.38**(线上 DLL = `A145BA09D7FB608DDE38AB8F253959694C324042629A4081C7A68B2851B7EBC2`,544,768 B)。R88 是**攻击力加算的取证探针**(方案 E 的取证版,为方案 B 定方向)—— R87 的普查已证明 モネモネ 的素質(現在耐久の4% + 現在物理/魔法防御の100% を攻撃力に加算)有 303 个实例可唯一归因,但**要不要算进贡献表、按哪一刻的数值算**仍无证据。新增顶层导出段 **`atkAddProbe`**(门控 ≥1.7.38):对每个带攻击力加算的命中,同时记下**攻击开始快照**与**命中时刻**两个瞬间的攻方 `耐久/物防/魔防`,以及插件发布的 `攻击力` 与加算明细 —— 哪个瞬间能复现 `攻击力` 就直接回答「参照基取哪一刻」;两个都复现不了,本身就是答案。`AttackPower` 取自 `SnapshotPowerFor` 的攻击开始快照(既有行为),故 `StatusSnap` 新增 `AtkLife/AtkDef/AtkMdef` 三值在**同一瞬间**读取,命中时刻三值另读。**有界采样**:总行数 ≤256 且每个「攻方+加算标签」签名 ≤16 行(防止样本被单一单位占满),每次拒绝都计数;恒等式 `hits == kept + dropped` 与 `kept == len(rows)` 由 `check_export_schema.py` 断言。**只读、零钩子、不改任何已发布数值**(贡献模型不消费它)。新增纯文件 `Model/AtkAddProbe.cs`。**本字典的指标定义、字段契约与口径一字未动**:`takenBreakdown` 仍 1.1、`contribution` 仍 1.2。用例 **1576→1600**、变异 **277→280**、源码 **126→127 个 .cs**。线上 `exports` 写本文时已 **172 份**。备份 `_dpsm_work\deploy-backup\pre-r88-2DC8CA62`。**待办**:用户打完一场后据 `atkAddProbe` 决定方案 B 的口径。
> **现状补充(2026-10-09 R87)**:插件 **1.7.37**(线上 DLL = `2DC8CA629E97EE0CEA814C683502039777271B11A6084C0949CCB55F468D7ACB`,541,184 B)。R87 是**攻击力加算归因普查(方案 A)** —— 用户报「モネモネ 的素質(編成時、味方ヴァイス全てに現在耐久の4%、現在物理/魔法防御の100%分の値を攻撃力に加算する効果を付与する)的贡献不知归给了谁」;排查确认游戏对这类**团队级**授予把 `ParamData.Owner` 写成**持有者本人**,于是 `Model/AtkAddFold.cs` 的 `giverKey == attackerKey` 判为自增益、fold 不 emit、数值静默留在每个受益者自己的 `baseCredit`(「自身」列),**施加者拿 0**(本场 `atkAdd.selfValues = 569`)。新增**导出段 `atkAdd.selfDeclared`**(版本门控 ≥1.7.37):按「我方谁能唯一声明」把自增益分成 `matched`/`ambiguous`/`undeclared`/`noHolder` 四桶并给出候选施加者名单;两条恒等式 `entries == values + dupKeyEntries` 与 `entries == matched + ambiguous + undeclared + noHolder`,另有跨段校验 `values == atkAdd.selfValues`,全部由 `check_export_schema.py` 断言。新增纯文件 `Policy/AtkAddDeclarePolicy.cs`(两张**实测**映射表:天赋类型码 6/8 ↔ Rate/Actual;引用码 51–54 ↔ CurrentLife/CurrentPower/CurrentDefense/CurrentMagicDefense,证据是被动自身名称)、`Policy/AtkAddCensusPolicy.cs`、`Model/AtkAddCensus.cs`,不纯胶水 `Output/AtkAddCensusWriter.cs`。**零新增游戏读取**(声明取自本来就导出的 `ActorStats.Roster[].Talents[]`,运行侧 `ReferenceType`/`ReferenceParam` 本来就已读到手,过去只是丢掉)。**队伍限定的声明匹配**是本内容成立的前提(本内容是镜像战,同名角色两队都有):本场 8 组运行时加算键我方内部**每一条都唯一**。**本字典的指标定义、字段契约与口径一字未动**:`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布数值与键名一字未动。用例 **1546→1576**、变异 **272→277**、源码 **122→126 个 .cs**。线上 `exports` 写本文时已 **171 份**。备份 `_dpsm_work\deploy-backup\pre-r87-5675BFF3`。
> **现状补充(2026-10-08 R86)**:插件 **1.7.36**(线上 DLL = `5675BFF3C8D356DACC6ABAC99A3647D8C85F44373A63601C6780938E76E6D53A`,534,528 B)。R86 修的是 **F6「承伤明细」视角的一个统计缺陷**(用户报「受击明细中错误地包含了大量根本没有承伤记录的角色」):该页建单位列表分三步 —— ①先把会话里**所有我方 ActorStats**(含使魔)登记进候选表,②再补事件里出现过的单位,③**最后**才按事件累加;步骤①对**输出明细**是对的(没打出伤害也是真答案),但承伤明细是镜像页,一个没被打到的单位 `counts[key]==0` 却仍留在列表里,于是进入 F11/F12 轮换与锚定条的 `n/N`,翻到它只能打印 `(该角色本场没有受击事件)` —— **列表与累加从未对账**。现在累加之后新增第 4 步,按**同一个计数**过滤列表(连带清理 `totals`/`counts`/`disp`/`keyName`/`keyTeam`),判定抽成纯函数 `DetailPerspective.Listable(bool taken, int eventCount)`(`!taken || eventCount > 0`)供行为套件执行;**输出明细行为一字未动**,F3「受击来源拆分」页经排查不受影响(其 `TakenActor` 全部由 `dmg` 事件的 victim 生成,必然 `Hits>=1`)。**本字典的指标定义、字段契约与口径一字未动**:`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布数值与键名一字未动。用例 **1544→1546**、变异 **271→272**(更正:1.7.35 文档记的 `270` 与 `negative_control.py` 实数 `271` 差 1,自本轮起按实数记)、源码 **122 个 .cs**。线上 `exports` 写本文时已 **164 份**。备份 `_dpsm_work\deploy-backup\pre-r86-4F895643`。
> **现状补充(2026-10-08 R85)**:插件 **1.7.35**(线上 DLL = `4F895643BA3618E388EC1359B3C761A88D8D6BA6E5C14B2DDEFBA9389FD22A36`,534,528 B)。R85 给 **F6 明细视图**加了**承伤明细**视角(用户报「当前明细看的是我方单位输出,能否再做我方单位的承伤明细,用快捷键或鼠标切换」):**F2** 在 输出明细 ⇄ 承伤明细 之间切换,承伤视角按**承受伤害**排序单位、F7 筛**来源**、逐条行读 `← 来源单位 承伤 N`。**本字典的指标定义、字段契约与口径一字未动**:`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布数值与键名一字未动。用例 **1526→1544**、变异 **265→270**、源码 **121→122 个 .cs**。线上 `exports` 写本文时已 **156 份**。

---

## 0. 一句话定义

**总贡献积分 = 每个角色"被记到账上"的伤害之和**:一击的伤害 D 被拆成"基础部分"和"倍率池",
基础部分记给出手者,池子按规则份额记给倍率的提供者;每一份伤害只记一次。

---

## 1. 口径与数据基

### 1.1 三个伤害口径(不得混用)

| 名称 | 来源字段 | 含义 | 用法 |
|---|---|---|---|
| `dealt` | `totals.dealt` | **双方已识别攻击者**的伤害(`atkTeam ∈ {1,2}`,不分敌我;**含同队/自我伤害**,见 §1.4;详见 §1.2) | 对账基准;贡献分母用 `analyzableDealt`,两者的差由 §12.3 的 `damageLedger` 精确拆分 |
| `dealtWithAbsorbed` | `totals.dealtWithAbsorbed` | dealt + 被护盾吸收 | 仅作对账参考,单独列出 |
| `absorbed` | `totals.absorbed` | 被吸收量 | 不折算进贡献 |

1.5.5 实测值:`dealt=203964758`、`absorbed=8500000`、`dealtWithAbsorbed=212464758`、
`taken=204271307`、`unattributedDamage=306549`、`unattributedHits=67`。

### 1.2 可分析池(analyzableDealt)

`analyzableDealt` = Σ 逐事件伤害,条件为:

1. `type == "dmg"`;
2. `atkTeam == 1`(我方出手);
3. `amount > 0`;
4. `attacker` 能解析到我方 `actors[].key`;
5. **受击方不与攻击者同队**(schema **1.2** 起,1.7.13 / 用户决定:同队伤害是敌方 `回復反転` 的效果,
   不是贡献)。同队命中**不被丢弃**:它们进 `damageLedger.selfTeamHits/selfTeamDealt`,并逐角色发布为
   `friendly`/`friendlyHits`;**1.2 之前的文件仍按各自契约读**(`schemaVersion <= 1.1` 时同队命中在池内;
   离线核心按文件自己的 `schemaVersion` 选模式,所以旧档的比对结果不会变)。

实测:本场 `analyzableDealt = 203865411`(5602 条 dmg 事件中 **5521** 条入池;
另有 67 条 `attacker="?"` 与 14 条敌方打我方,`atkKey` 非空的总数是 5535,别混)。

**为什么不是 totals.dealt —— 已定位(离线重放,4 份导出一致)**:

```
totals.dealt              = Σ dmg.amount where atkTeam ∈ {1,2}(攻击者已识别,不分敌我)
totals.unattributedDamage = Σ dmg.amount where attacker == "?"          (67 击 / 306549)
totals.taken              = dealt + unattributedDamage = Σ 全部 dmg 事件
分析池 = Σ dmg.amount where attacker 行为我方(actor.team==1)           (5521 击 / 203865411)
差 = 99347 = 14 条 atkTeam=2 → vicTeam=1 的事件(敌人打我方,已计入 dealt)
```

复现:1.5.5 场 203865411 + 99347 = 203964758;1.5.3 场 198463938 + 125026 = 198588964;
1.5.4 场 196357382 + 147754 = 196505136;试炼场 1948231 + 770078 = 2718309。
即 `dealt` 把"我方打出"和"我方挨打"混在一个数里(插件既有口径,不是计算错误)。
第一版**不强行对齐**,报告并列展示差值并注明构成。→ 证据等级:**离线重放(4 份导出)**。

### 1.3 队外与不可解析

- 攻击者在队外 / 攻击者为 `"?"` → 不进可分析池,单列 `outsideTeamDamage` / `unattributedDamage`。
- 规则提供者在队外或被判歧义 → 其份额进 `unattributedCredit`,**绝不静默塞给攻击者**。

### 1.4 同队与自我伤害(默认**计入**,单独计数)

> **1.7.13(R61,schema 1.2)起,归属侧已不含同队伤害**:`analyzableDealt`、逐角色 `directDamage`、`总贡献`、
> `命中` 都只统计**对敌命中**;同队命中进 `damageLedger.selfTeam*` 与逐角色 `friendly`/`friendlyHits`。
> 下面这一段描述的是**游戏口径**(`dealt` / `perSecDamage`),它**没有变**。

`dealt` / `analyzableDealt` / 逐角色 `directDamage` / `总贡献` / `命中` / 每秒数组 `perSecDamage` **默认都含
"攻击者与受击者同队"的伤害**(`回復反転`与自伤技能;包括 `attacker == victim` 的自我结算,下称同队伤害)。
它由根 `actors[].friendly` + `friendlyHits` 单独计数,但**不从上面任何一个数里减掉**;逐事件上是
`events[].friendly == true`(只有为真时才写该键)。

- 开关 `Overlay/FilterFriendlyFire`(默认 **false**)。置 true 时它不再进 `dealt`/`命中`/`perSecDamage`,
  但 `friendly`/`friendlyHits` **仍照计**;该开关**不写进导出**,所以**不能只看文件判断**。
- **要「对敌输出」必须自己扣**,优先用逐事件(**与开关无关**):
  `Σ events[].amount where type=="dmg" && atkKey==k && vicTeam != team(k)`。
  默认配置下 `dealt − friendly` 等价;开关为 true 时这样减会**减错**(那时 `dealt` 已经不含它)。
- 自伤 = `atkKey == vicKey`;同队友伤 = `atkTeam == 1 && vicTeam == 1 && atkKey != vicKey`
  (`contribution_applicability.py` 就是按这三条分开计数的)。
- `命中`(`hit`)**含**这些命中;`maxHit` **不含**(`Aggregator.Stats.cs` 只对非 friendly 更新最大值)。
- 实测(2026-10-05,`B-20261005-101631-C3F24E1814C94EE5-001`,quest 9999,53.17 s,该场 `not_comparable`):
  actor `T.O.W.E.R.typeR` `dealt = 2,007,881 = 1,439`(对敌 1 击)`+ 2,006,442`(自伤 23 击);`friendly = 2,006,442`、
  `friendlyHits = 23`、`hit = 24`、`perSecDamage` 各秒之和 = 2,007,881、
  `contribution.directDamage = totalCredit = 2,007,881` —— 它的「直接伤害」里 **99.93% 是打自己**。
  同场 `ソフィー` `dealt = 72,805`、`friendly = 34,311`。根 `actors[].dealt` 与 `contribution.actors[].directDamage`
  逐 key **精确相等**(本场 9 个 key、另两份样本 0 处不等)。
- 冻结语料里 411001 / 700817 实测 `friendly = 0`,只有训练场出现(P0-D §4.3 同结论):既有对比不受影响,
  但**换人/换装时若拿训练场 9999 的样本做对照,必须先扣掉同队部分**(9999 本身一律 `not_comparable`)。
- **导出与界面里能直接读到的形态(1.7.12 起)**:根 `config.filterFriendlyFire`(必写)、
  `contribution.actors[].friendly` / `friendlyHits` / `hostileDamage`(可选字段;`friendly + hostileDamage == directDamage`
  由 `check_export_schema.py` 校验),以及 F5 表 1 的「自伤」列(它显示的就是 `friendly`)。

---

## 2. 指标定义

### 2.1 直接输出

- `directDamage(a)` = 角色 a 作为攻击者的入池伤害之和(dmg 事件 amount 求和)。**含同队/自我伤害**(见 §1.4);与根 `actors[].dealt` 逐 key 相等。
- `directShare(a)` = `directDamage(a) / analyzableDealt`。
- 口径:分母永远是 `analyzableDealt`,不是 `totals.dealt`。

### 2.2 逐击拆分

对一击,伤害 D、折叠倍率集合 F = {f1..fn}(来自 `calc.fold`,因子 > 0 且 ≠ 1):

- `M` = ∏ fi(该击已识别倍率之积;`M` 用导出里的 `factor` 原值)
  * **M 与导出里的 `calc.knownMult` 不是恒等,只是近似**(实测:同队最大绝对偏差 6.6e-4、最大相对偏差
    3.8e-4、中位 7.3e-5)。原因:`knownMult` 只保留 3 位小数(且 ≤1.6.0 的 `factor` 也只有 4 位,
    1.15³ = 1.520875 → `1.5209`)。**本模型用 factor 原值自乘,比 knownMult 更精确**;不要把两者当同一个数。
  * **1.6.1 起 `factor` 改为往返精度(`R`)输出**:4 位小数会让文件丢信息,使 `contribution` 段
    **无法从文件复算**(2026-10-04 实测:58 个字段相对偏差 ~1e-5;还原精确因子后两套实现完全一致)。
- `base` = D / M → 记给**攻击者**
- `pool` = D − base
- 因子 fi 的份额 = `pool × ln(fi) / ln(M)`
- 恒等式:Σ 份额 = pool(因为 Σ ln(fi) = ln(M))

`M == 1` 或 F 为空 → 全部 D 记给攻击者。

**因子 < 1 的处理(2026-10-03 由试炼场导出暴露,已修)**:`0 < factor < 1` 表示**减伤**(试炼场 ×0.03、
100% 减免等),不是"增益池"成员 —— 若计入 M,`D/M` 会大于 D、ln 份额转负(实测:quest 9999 场
credited **412%**、unattributed **−312%**,即负贡献)。因此**规则:因子 < 1 不计入 M**,整击回到
基础项,并把该折叠计入 `diagnostics.sub_unity_factor`(reason 标记为 `sub_unity_factor`)。
普通战斗实测该数为 0(1.5.3/1.5.4/1.5.5 的 factor<1 折叠数均为 0),所以**既有数字一个都没变**
(见 §10 的 legacy_diff 回归)。

### 2.3 四个可加和指标

| 指标 | 定义 | 归属 |
|---|---|---|
| `baseCredit` | D/M 之和 | 攻击者(含其会心、**自身**攻击力加算、未识别残差;队友给的加算自 1.7.4 起走 `kind=atkadd`,见 §11) |
| `selfRuleCredit` | 攻击者自己持有的规则份额 | 攻击者 |
| `assistCredit` | 规则提供者 ≠ 攻击者 的份额 | 规则提供者 |
| `totalCredit` | baseCredit + selfRuleCredit + assistCredit | 角色 |

`totalShare(a)` = `totalCredit(a) / analyzableDealt`。

**恒等式(阶段 B 验收)**:Σ_a totalCredit(a) + unattributedCredit = analyzableDealt;
Σ_a totalShare(a) + unattributedShare = 1。

**第二组恒等式(1.7.11 起由 `check_export_schema.py` 强制)**:

- `directDamage(a) == baseCredit(a) + selfRuleCredit(a) + receivedAssist(a) + unattributedCredit(a)`
  —— 即「直接打出 = 自身 + 被队友分走 + **没人认领**」。前三项在 1.7.11 时被当成全部:当时实测的 17 份导出、
  181 行**恰好都没有未归属份额**,所以最大偏差 0.0001(F4 舍入);**R110 实测 131 / 647 行不满足三项式**,
  且逐文件核对「各 actor 缺口之和 == −`unattributedDamage`」**恒等**(如 −17,136,268.8 vs 17,136,268.8)
  ⇒ 缺的正是第四项。`unattributedCredit` 自 **1.7.60** 起导出(为 0 不写,缺省即 0)。
  且 `Σ_a directDamage(a) == analyzableDealt` 精确成立。
- 因而 `baseCredit + selfRuleCredit` 是「该角色自己命中里归自己的份额」(下称**自身**),
  `assistCredit` 是「别人因他多打出来的份额」(下称**他人因你**),`receivedAssist` 是「他的命中里被别人拿走的份额」,
  `unattributedCredit` 是「他的命中里**没有任何规则持有者可认领**的份额」(计入段级 `unattributedDamage`,不进任何人的 credit)。

**版面口径(1.7.11,用户要求)**。`baseCredit` 与 `selfRuleCredit` 是同一侧的两半(都留在该角色自己的命中里),
而 1.7.6–1.7.10 的 F5 表把它们与 `assistCredit` 平列,读起来像「自身规则不属于他的输出」;`receivedAssist` 则
根本没进表。F5 表因此改为八个列:

```
角色 | 总贡献 | 占比 | 自身 | 他人因你 | 被队友分走 | 直接占比 | 命中
```

- `自身` = `baseCredit + selfRuleCredit`(括号里的 基础/自身规则 明细在 F6 明细页与导出里保留);
- `他人因你` = `assistCredit`;`被队友分走` = `receivedAssist`;
- 可对账关系两条:`总贡献 = 自身 + 他人因你`、`直接打出 = 自身 + 被队友分走`。
- **字段名、字段集合、数值一个都没变**:改的是分组与列名,`schemaVersion` 仍是 `1.1`。


### 2.4 非加和的观察量(有明确标注,禁止与上面相加)

- `receivedAssist(a)` = a 直接伤害里由队友倍率带来的部分。它是"被别人赋能"的视角量,
  与 assistCredit 对称、数值上等于 Σ 别人从 a 的伤害中获得的份额。**不可与 totalCredit 相加。**
  * 1.7.11 起它在 F5 表里有自己的列(`被队友分走`):它不是减法或惩罚,而是
    `directDamage = 自身 + 被队友分走` 的另一半 —— 这解释了为什么"直接打出"与"总贡献"本来就是两个数。
    它**仍然不可与 totalCredit 相加**(相加会重复计数)。
- `directDamage` 与 `totalCredit` 是**两套排名**,不得相加:"总贡献 = 直接伤害 + 为团队赋能"
  是重复口径,本项目禁止出现。

### 2.5 规则级与关系级

- 规则 `r`:`ruleName`、`ownerKey`、`kind`、`side`、`hits`、`coverage`(带该规则的入池击数 / 入池击数)、
  `damageEquivalent`(= Σ 份额)。同一规则名可有多条(不同 kind/origin,如 海魔の残滓 同时走
  `text#4/20042` 与 `global#...` 两条通道)。
- 关系 `link`(提供者 → 出手者):`amount`、`hits`、`rules[]`。

### 2.6 覆盖率与质量

- `coverage.totals` = analyzableDealt / 入池口径;
- `coverage.byUnit` = 带 byUnit 的 given/madness 折叠数 / 该类折叠总数;
- `coverage.ruleResolution` = 各 reason 的折叠计数(见 §4);
- `coverage.foldAccounting` = 折叠总数 = 已解析 + 未归因 + 忽略(因子 ≤ 0)+ 空操作(因子 = 1)。

---

## 3. 数据来源(1.5.5 实测字段)

| 字段 | 用途 | 1.5.5 实测 |
|---|---|---|
| `actors[].key` | **主键** | 214 个,唯一、无空 |
| `events[].atkKey` / `vicKey` | 事件↔角色连接 | 非空 5535/5602,67 条 `attacker="?"` |
| `actors[].name` | 回退用 | 与 key 一一对应(0 处 name/key 冲突) |
| `actors[].summon` | 召唤物标记 | 我方 3 个(火砲/クトゥグァ砲台/砲台R) |
| `calc.fold[]` | 倍数来源 | 5 通道:text 12617、global 8795、given 6180、madness 902、talent 91 |
| `fold.byUnit` | 提供者名 | given 6180/6180、madness 902/902 全带;text/talent/global 从不带 |
| `calc.cancel[]` | 上游去重记录 | 23024 条,形如 `{origin,value,by,label,byUnit}`,**不是倍率** |

**推断(IN)**:`calc.fold` 是插件已去重后的最终倍率集;'cancel' 只是"同一规则的另一条实例被
全局通道取代"的记录,因此贡献计算**直接采用 fold,cancel 只做身份与诊断**,不参与 M。

---

## 4. 归属阶梯(每级都计数,理由码固定)

按 fold 的 `kind` / `side` 进入不同阶梯:

| 优先级 | 条件 | reason 码 | 归属 |
|---|---|---|---|
| 1 | 有 `byUnit`,且解析到我方唯一 key | `byUnit` | byUnit 指定者 |
| 2 | 有 `byUnit`,但名字在队外 | `byUnit_outside` | 未归因 |
| 3 | 有 `byUnit`,我方同名 ≥2 个 actor | `byUnit_ambiguous` | 未归因(不合并) |
| 3b | 有 `byUnit`,但名字解析不到 | `byUnit_unknown` | 未归因 |
| 4 | text/talent:origin 解析出 abilityId,我方仅 1 名持有者 | `ability_holder_unique` | 该持有者 |
| 5 | text/talent:多个持有者,且攻击者在其中 | `ability_holder_attacker` | 攻击者 |
| 6 | text/talent:多个持有者,攻击者不在其中 | `ambiguous_multi_holder` | 未归因 |
| 7 | text/talent:无 abilityId 或无持有者 | `attacker_default` | 攻击者(名称回退) |
| 8 | global:label 的 `[规则名]` 在我方唯一命中 | `global_name_unique` | 该持有者 |
| 9 | global:0 名或 ≥2 名持有者 / label 无方括号 | `global_ambiguous` | 未归因 |
| 9a | **given**:名册里没有能授予该 `type/param` 的持有者 | `given_carrier_none` | 未归因(「阻挡增伤」家族) |
| 9b | **given**:恰好 1 名持有者 | `given_carrier_one` | 未归因(候选唯一,但仍未确认) |
| 9c | **given**:≥2 名持有者 | `given_carrier_ambiguous` | 未归因(真歧义) |
| 10 | 其它 kind | `unknown_kind` | 未归因 |
| 11 | 因子 ≤ 0(如 ×0.0 的 100% 减伤) | `zero_factor` | 不计入 M,整击归基础(附诊断) |
| 12 | 因子 = 1 | `noop_factor` | 份额 0 |
| 13 | 0 < 因子 < 1(减伤 / 试炼场 ×0.03) | `sub_unity_factor` | 不计入 M,整击归基础(附诊断) |

**「阻挡增伤」为什么单独三个码(R54,用户要求)**:given 通道(= 别人**授予**给受击方的被伤害修正,典型是刻印 id=26
「ブロックしている敵の被ダメージ+10%」)的失败**不是"种类未知"**,而是"这条已知规则的**提供者**没确认"。把它并进
`unknown_kind` 会让读者把"一条已知规则缺提供者"误读成"一堆没见过的规则"。所以按**名册侧证据的强弱**分成三码
(none / one / ambiguous),**都仍然不归因**:码只是告诉读者离答案有多近。运行时那条路(授予钩子)只有**精确**
(target, type/param) 命中才允许给信用——实测 2026-10-05(第三场)旧版只按目标名做键,把 6,705,889.97 记给了
一个**不可能授予该规则**的单位;那条旧答案现在只计数(`givenApplies.targetOnlyRejected`)、不再用于归属。

**面板怎么显示(R55,用户要求)**:总贡献页与实时总贡献里各有一段 `【阻挡增伤·待确认】` 小表,**列宽与角色贡献表完全相同**
(只把「角色」写成「候选角色」、「命中」写成「折叠」),逐候选持有者一行给出**待确认**金额 / 占比 / 折叠,最后一行 `待确认合计`;
不适用的信用列打印 `-`(不是 `0`)。这张表**不进任何求和**,排在未归因理由行之后、角色表 `合计` 之外;候选 ≥2 时行名只写 `候选N人`,
候选名字放在下面那行注释里,注释同时写明候选是**名册侧推断、不是实测**。

**byUnit 的歧义处理(阶段 C)**:byUnit 是**角色名**,必须先映射成我方 key。
若该名字在我方存在**两个及以上**同名 actor(同队同名召唤物),返回 `byUnit_ambiguous` 并进未归因,
**不得**任选其一;若该名字只在我方之外(敌方同名)存在,返回 `byUnit_outside`。
同理,攻击者一律由 `events[].atkKey` → `actors[].key` 解析,`atkTeam` 只用于交叉核对
(不一致时计入 `diagnostics.atkTeam_mismatch`,以 actor 行的 team 为准)。

**实测支撑**:1.5.5 导出中,所有 side=atk 的 text/talent 折叠(12701 条)的攻击者都确实在其
abilityId 的持有者集合内(0 例外),所以第 5 级不会把"别人的规则"错记给攻击者。

**禁止重复计算**:

1. 同一条 fold 只算一次(即使它与 cancel 里某条同名)。
2. global 与 text 双通道**不会同时出现在同一击的同名规则上**(实测:330/1773/179/924 条命中中
   同名 global 折叠出现 0 次),因此按 fold 逐条计入是安全的。
   **去重必须按 `origin`(稳定 id),不能按 (规则名, factor)**:实测本场已有 **3966 击**存在
   "同名 + 同因子 + 同通道"的**多实例**(例如 赋予 `given#2..given#7` 各自 ×1.1 叠乘),它们是**合法叠层**,
   按 (名,因子) 去重会吃掉真实的倍率。判据:`origin` 在同一击内重复 = 0 次(实测)。
3. `receivedAssist` 只展示,不进入任何积分。
4. 队外提供者的份额进未归因,不得回填攻击者或队友。

---

## 5. 证据等级与展示

- **实测(SS)**:逐击 `amount`、`atkKey`、`fold.factor`、`byUnit`、`totals.*`。
- **离线重放(SR)**:D/M 拆分、ln 份额、角色/规则/关系聚合、全部恒等式检查。
- **推断(IN)**:cancel 语义、训练场 ×0.03 特例、会心观测量、残差分解。

报告必须对每个数字标注来源等级;无法确定的进 `unattributed` 并给出 reason 码,不写成 0。

---

## 6. contribution JSON 草案(**历史文档,已作废**;正式字段见 §12.4/§12.5,当前 `schemaVersion = "1.1"`)

```json
{
  "contribution": {
    "schemaVersion": "1.1",
    "method": "log-share/1",
    "damageBasis": "dealt",
    "totalDamage": 203865411,
    "attributedDamage": 203865411,
    "unattributedDamage": 0,
    "coverage": { "creditedShare": 1.0, "unattributedShare": 0.0,
                  "analyzableDealt": 203865411, "hits": 5521,
                  "byUnitGiven": [6110, 6110], "byUnitMadness": [897, 897],
                  "keyCoverage": 0.988, "ownerPaths": {}, "foldAccounting": {} },
    "source": { "file": "...", "pluginVersion": "1.5.5", "quest": 411001,
                "duration": 119.07, "result": "Lose", "run": "...", "exportedAt": "..." },
    "totals": { "dealt": 203964758, "analyzableDealt": 203865411, "eventSumAll": 204271307,
                "totalsDealt": 203964758, "unattributedDamage": 306549,
                "unattributedCredit": 0, "absororedDealt": 212464758,
                "coverage": { "creditedShare": 1.0, "byUnitGiven": [6180,6180],
                              "byUnitMadness": [902,902], "poolShareOfDealt": 0.0 } },
    "actors": [ { "key": 7, "name": "メアリー", "kind": "P", "summon": false,
                  "directDamage": 58523963, "directShare": 0.287,
                  "baseCredit": 0, "selfRuleCredit": 0, "assistCredit": 0,
                  "totalCredit": 0, "totalShare": 0,
                  "receivedAssist": 0, "hits": 0,
                  "rules": [ { "ruleName": "...", "kind": "madness", "hits": 897,
                               "coverage": 0.16, "damageEquivalent": 0 } ] } ],
    "rules": [ { "ownerKey": 4, "ownerName": "マッドシーカー", "ruleName": "母なる変異の飛沫",
                 "kind": "global", "side": "vic", "hits": 0, "coverage": 0,
                 "damageEquivalent": 0,
                 "beneficiaries": [ { "key": 7, "name": "メアリー", "amount": 0, "hits": 0 } ] } ],
    "links": [ { "fromKey": 4, "fromName": "マッドシーカー", "toKey": 7, "toName": "メアリー",
                 "amount": 0, "hits": 0, "rules": [] } ],
    "unattributed": [ { "reason": "byUnit_outside", "amount": 0, "hits": 0 } ],
    "diagnostics": { "reasonCounts": {}, "foldAccounting": {},
                     "cancelRecords": 23024, "duplicateRules": 0,
                     "zeroFactorHits": 0, "attackerNameFallbacks": 0,
                     "summonActors": 3, "residualMultiplier": {},
                     "knownLimits": ["attackPower addends granted by a teammate are attributed as kind=atkadd (1.7.4+); self-granted addends stay in baseCredit", "analyzableDealt covers team-1 hits with a resolvable attacker only; compare it with totals.dealt before comparing battles", "crit is observed (1.5.0+) but the model does not credit it; crit damage stays in baseCredit", "summons stay separate actors (no owner link in the export)", "credit components are rounded independently (F4 in the export, N0 on screen), so they may not add up to the total", "totals.dealt and the per-event sum differ by ~0.05% (definitional, not an error)"] }
  }
}
```

**字段名对齐计划第 5 节 E**:`contribution.totalDamage / attributedDamage / unattributedDamage / coverage`
放在 `contribution` 顶层(阶段 E 可直接照抄);`totals` / `unattributed` / `diagnostics` 是本核心的补充明细。

纪律:schema 变更必须升版本;BuildInfo.cs 是用户可见版本唯一来源;
**推断字段不得伪装成实测字段**(本草案不改正式导出,因此无兼容风险)。

**阶段 E 的验收闸门已提前备好**:`python -m contrib.crosscheck` 用离线核心与插件导出的
`contribution` 段**逐字段交叉比对**(角色/规则/关系/总数,容差 rel 1e-6、abs 1.0),
两个独立实现必须在同一份导出上一致;`--selftest` 证明它能**接受忠实数据、拒绝被篡改数据**
(实测:忠实 → ACCEPT;把 totalDamage 与某角色 assistCredit 各改 +1e6 → MISMATCH 且 2 处全部报出)。

---

## 7. 手工样例(阶段 A 验收样例,同时是阶段 B 的单元测试)

固定约定:份额用对数比例,`pool = D − D/M`;所有期望值可用闭式公式复算。

### S1 单人基础伤害(无倍率)

输入:A 出手,D = 1000,folds = []。
期望:M = 1;base = 1000;pool = 0;A:baseCredit 1000,selfRule 0,assist 0,total 1000。

### S2 攻击者 + 辅助者(单倍率)

输入:A 出手,D = 3000,folds = [given ×1.5 by B]。
期望:M = 1.5;base = 2000;pool = 1000。
份额:1000 × ln1.5 / ln1.5 = 1000 → B 的 assistCredit = 1000。
A:base 2000,total 2000;B:assist 1000,total 1000。合计 3000。

### S3 多倍率 + 未归因(含自身规则)

输入:A 出手,D = 2750(= 1000 × 1.1 × 2.0 × 1.25),folds =
text ×1.1(持有者 A)、given ×2.0 byUnit B、global ×1.25(label 无唯一持有者)。
期望:M = 2.75;base = 1000;pool = 1750;ln(M) = 1.0116009(以导出值计算)。
份额:自身规则 1750 × ln1.1 / ln2.75 = 164.88;B 1750 × ln2.0 / ln2.75 = 1199.10;
未归因 1750 × ln1.25 / ln2.75 = 386.02(三者之和 = 1750 ± 0.01)。
A:base 1000 + self 164.88 = total 1164.88;B:assist 1199.10;unattributed 386.02。
恒等式:1164.88 + 1199.10 + 386.02 = 2750.00。

### S4 byUnit 在队外

输入:A 出手,D = 1500,folds = [madness ×1.5 byUnit 队外角色]。
期望:M = 1.5;base = 1000;pool = 500;byUnit_outside → unattributed 500。
A:total 1000;unattributed 500。恒等式 1000 + 500 = 1500。

### S5 同一攻击者既是出手者又是规则提供者(禁止重复)

输入:A 出手,D = 2000,folds = [text ×2.0 持有者 A]。
期望:M = 2;base = 1000;own-rule 份额 = 1000;A:total 2000(只记一次),
且 `assistCredit` 必须为 0、`receivedAssist` 必须为 0。

### S6 非正因子(诊断路径)

输入:A 出手,D = 0,folds = [text ×0.0]。
期望:整击不入 M;unattributed 0;诊断 `zero_factorHits = 1`;不抛异常(禁止 ln(0))。

### S7 混合场(记账与覆盖率)

输入:6 条事件 —— given ×1.5(D = 3000)、无倍率(D = 1000)、因子 ×0.0(D = 500)、
madness ×1.5 byUnit 队外(D = 700)、atkTeam=2(D = 400)、attacker 缺失(D = 250)。
期望:分析池 5200;折叠池 = 3(2 条参与 + 1 条 zero);队外事件 400;未归属事件 250。

### S8 敌方与我方同名(阶段 C)

输入:我方 Twin(key 1)、Solo(key 2),敌方 Twin(key 50);Solo 出手,D = 2000,
folds = [given ×2.0 byUnit "Twin"]。
期望:M = 2;base 1000 归 Solo;assist 1000 归**我方** Twin(key 1);
敌方 key 50 不出现在结果里;未归因 0。

### S9 同队同名召唤物(阶段 C)

输入:我方 A(key 1)与两个同名召唤物 Turret(key 10、11);A 出手,D = 1500,
folds = [given ×1.5 byUnit "Turret"]。
期望:reason = `byUnit_ambiguous`;**两个召唤物都不得分**;未归因 500。

### S10 同名技能多持有者(阶段 C)

输入:H1、H2 都持有 abilityId 900,N 不持有。

- S10a:H1 出手(origin `text#1/900/c0`)→ `ability_holder_attacker`,自身规则 1000,未归因 0。
- S10b:**N** 出手(同 origin)→ `ambiguous_multi_holder`,未归因 1000,N 自身规则 0。

### S11 未知通道(防御路径)

输入:D = 1000,fold kind = "mystery" ×1.5 → `unknown_kind`,未归因 333.33,base 666.67。

### S12 atkTeam 与 actor 行冲突(阶段 C)

输入:actor 行的 team = 2,但事件 atkTeam = 1。
期望:以 actor 行的 key/team 为准 → 该击不计入分析池,`diagnostics.atkTeam_mismatch = 1`,
`outside_team_events.damage = 1000`。

---

## 8. 已知边界(第一版必须打印,不得掩盖)

1. **attackPower 的攻击力加算已拆(1.7.4)**:**队友给**的加算经 `kind=atkadd` 归到给出者的 assistCredit;只有**自施加**的加算仍留在 baseCredit(见 §11.4、§12.5)。
2. **残差 2%–2.9%**:非折叠倍率(会心、未识别)按其定义留在 baseCredit,报告给出残差倍数分布。
3. **会心无稳定观测通道**:只允许推断标注,不做会心单独归因。
4. **训练场 ×0.03 特例**未纳入通用模型:**默认拒绝分析** quest 9999 导出
   (`contrib.run` 直接返回 3 并说明);只有显式 `--allow-training` 才跑,且结果标
   `diagnostics.modelApplicable=false` + 报告首行 `trainingMode = true`,**禁止**与普通战斗比较
   (跨场比较工具本来就过滤训练场)。试炼场的 ×0.03 建模属于阶段 G 第 4 项。
5. **召唤物**:火砲(30042)、クトゥグァ砲台(39001)、砲台R 是独立 actor key,导出里没有
   "所属主人"字段,第一版保持独立并在报告里以 `summon=true` 标记,不与使用者合并。
6. **totals.dealt 与逐事件求和差 0.0487%**:**已定位**(§1.2)—— 差额 = 14 条"敌人打我方"事件,
   `dealt` 是"攻击者已识别的全部命中(不分敌我)"。并列展示,不强行对齐。
7. 因子精度:**1.6.1 起为往返精度**(如 1.520875 原样写出);**≤1.6.0 只有 4 位小数**(1.5209),
   份额对 pool 的相对误差 < 1e-4。这一条从「可接受的误差」改成「必须无损」,因为贡献段要能从文件精确复算。
8. **没有跨场持久角色 id**:`actors[].key` 只在单场内稳定,`run.id/seq` 是场次计数。
   跨场比较只能用角色名(阶段 D 报告已明确标注该限制);要做到稳定跨场主键需要插件新增身份字段。

---

## 9. 阶段 B 验收恒等式(运行 `python -m contrib.run` 输出)

1. 逐击:Σ credit + 未归因 = D(相对误差 ≤ 1e-9)。
2. 角色:Σ totalCredit + unattributedCredit = analyzableDealt(相对误差 ≤ 1e-9)。
3. 份额:Σ totalShare + unattributedShare = 1(≤ 1e-9)。
4. 折叠记账:总数 = 已解析 + 未归因(精确相等);被排除的折叠单独计数:
   `zero_factor`(因子≤0)、`noop_factor`(因子=1)、`sub_unity_factor`(0<因子<1)。
5. 无任何 credit 落到队外 actor key;无 credit 落到 `attacker="?"`。
6. 手工样例 S1–S6 全部通过(不依赖任何导出文件)。

阶段 C 追加:主键覆盖率、名称回退计数必须为已报告值;歧义不静默分配(S8–S12)。
阶段 D 追加:跨场比较必须同 quest、同模式、样本数 ≥ 2 才给结论。

---

## 10. 阶段 B/C/D 验证结果(1.5.5 场 `battle_411001_20261003_235204` 离线重放)

命令:`cd _dpsm_work; python -m contrib.tests.test_samples; python -m contrib.run; python -m contrib.compare`
原始输出留档:`_dpsm_work/contrib_verify_155.txt`(三条命令 + 退出码)。
插件侧同时复核(证明本次零回归):Release 构建 0 警 0 错;`recon_probe` ALL CHECKS PASSED;
重新构建出的 `src/bin/Release/DpsMeter.dll` 与**当时**部署中的 1.5.5 `18E4D933…`(340,992B)**哈希一致**。

| 项 | 结果 |
|---|---|
| 手工样例 S1–S12 | 全部通过(不依赖任何导出) |
| 逐击恒等式 | 5521 击全部成立,最大绝对误差 1.16e-10 |
| 角色恒等式 | 误差 1e-6(相对 3.8e-15);份额合计 1.000000000000 |
| 折叠记账 | 28369 = 已解析 28369 + 未归因 0(因子≤0:0,因子=1:0) |
| 未归因池 | **0.0%**(1.5.5 起**分析域内** 100% 归因)。`creditedShare=100%` **不等于**整场覆盖:域外与他方伤害见 §12.3,整场覆盖率用 `overallAttributedCoverage` |
| 攻击者主键覆盖 | 5521 / 5588 = 98.80%(其余 67 条 `attacker="?"` 已单列) |
| byUnit 覆盖 | given 6110/6110、madness 897/897 |
| 名称回退计数 | 0(无一条规则落到 `attacker_default`) |
| 归属路径 | byUnit 名称→key 7007;abilityId→持有者 12701;abilityName→持有者 8661 |
| 同击跨通道重复 | 0 |
| 倍率池占可分析伤害 | 76.99%(其中 100% 有主) |
| 因子<1(减伤)折叠 | **0**(普通战斗);试炼场有此情形,默认拒绝分析 |
| 负份额 credit 行 | **0**(曾因试炼场 ×0.03 触发 412%/−312%,已修并加断言) |
| 新核心 ↔ 旧 Stage-0 表 | 共有列最大差 ≤0.5(旧表取整误差),裁决 `MATCHES-LEGACY-ON-SHARED-COLUMNS` |
| 阶段 E 干跑(真实导出) | `check_export_schema` problems=0 + `crosscheck` OK → **DRYRUN=PASS** |
| 聚合段体积 | **25.9 KB = 导出的 0.116%**(11 角色/21 规则/20 关系) |
| 逐击明细体积 | **1,403.6 KB = 6.26%**(5521 击/33,890 条 credit 行)→ 必须放开关后面 |
| 外壳守卫自测 | 17 例全过(含"1 单位取整差须通过 / 100 单位错须被拒") |
| C# 参考实现(`_dpsm_work/contrib_cs`) | 与 Python 核心**逐项一致**(总数/前五角色/11 角色/21 规则/20 关系);独自过两道闸门 |
| 段体积(必填字段版 / 明细版 / 逐击版) | **8.9 KB(0.040%)** / 25.9 KB(0.116%) / 1,403.6 KB(6.26%) |
| 对抗审计(独立脚本,不 import 核心) | 逐位一致:5521 击 / 203,865,411 / 相对误差 3.8e-15 / 28369 折叠 / 未归因 0 |
| 审计修正 F1–F7 落地 | 召唤物行 1,553,932;**死字段 `beneficiaries[].folds` 0 → 49**;M≠knownMult 写明;§1.2 统一 5521 |
| 新增诊断(审计 Q5/Q7) | `calcMissingHits = 1`(真实数据)、`foldDropped = 0`;负份额恒 0 且有 ERROR 级守卫 |
| golden 回归(`tests/test_golden_155.py`) | 上述全部数字 + 每一类理由的观测计数全部钉住 → GOLDEN OK |
| **阶段 E 段由插件真实源码产出** | 离线编 `src/Output/Contribution.cs` 跑真实导出 → `check_export_schema` problems=0 + `crosscheck` OK(11/21/20 双向) → **DRYRUN=PASS** |

**总贡献排名(可加和,1.5.5 场)**:

| 角色 | key | 基础 | 自身规则 | 辅助贡献 | 总贡献 | 总贡献占比 | 直接占比 |
|---|---|---|---|---|---|---|---|
| マッドシーカー | 4 | 13,513,395 | 9,155,038 | 40,038,548 | 62,706,981 | 30.76% | 13.57% |
| ネーフェ＝ジアー | 2 | 11,146,143 | 31,034,255 | 0 | 42,180,398 | 20.69% | 31.93% |
| メアリー | 7 | 5,693,540 | 36,433,945 | 0 | 42,127,485 | 20.66% | 28.71% |
| メルティエル | 5 | 2,455,002 | 3,313,229 | 25,250,506 | 31,018,737 | 15.22% | 3.91% |
| エヴァラス・フラウ | 9 | 4,587,652 | 9,520,576 | 0 | 14,108,228 | 6.92% | 10.82% |
| テトラ | 3 | 8,362,128 | 1,807,523 | 0 | 10,169,651 | 4.99% | 9.59% |
| 火砲 / ルナリス / 生ける炎 / 两台炮台 | — | — | — | 0 | 1,553,932 | 0.76% | 1.45% |
| 合计 | — | 46,906,191 | 91,670,167 | 65,289,054 | 203,865,411 | 100.00% | 100.00% |

> **取整说明(审计 F2)**:上表各列独立四舍五入,取整后相加 = 203,865,412(比精确值多 1 单位);
> 精确恒等式以 §10 首表与 `contrib.legacy_diff` 为准(报告 `[0]` 节打印精确值)。

**规则当量 top5**:母なる変異の飛沫(マッドシーカー,global)30,689,082 · 海魔の残滓(メルティエル,global)
25,250,506 · 狂気 ×2.5(メアリー,madness)20,457,926 · 腐食の毒薬(ネーフェ＝ジアー,text)14,098,226 ·
被伤害+10%(マッドシーカー,given)11,620,366。

**跨场比较(阶段 D,同 quest 411001,离线重放)**:7 份导出分 4 组 ——
1.5.3(ルゥ=ルルサ 组,1 场):归因 73.86%,未归因 26.14%;
1.5.4(ルゥ=ルルサ 组,4 场):归因 85.26%,未归因 14.74%;
1.5.4(メルティエル+火砲,1 场):归因 84.92%;1.5.5(メルティエル+火砲,1 场):归因 **100.00%**。
→ 未归因池的下降**只来自归因元数据的补齐**,与伤害模型无关。样本 <2 的组只列数值、不做结论。

## 11. 阶段 G 第一步:`paramOwners` 段(插件 1.7.2,环境实测前的形状契约)

> 目的:贡献模型对**乘区**(`calc.fold`)记账;攻击力**加算**自 1.7.4 起另经 `kind=atkadd` 归到**给出者**(见 §11.4),只有**自施加**的加算留在出手者的「基础」列。
> 本段把「这条增益是**谁**给的」变成可读数据 —— 它**不改变任何 KPI**,只提供第二步归属公式的输入。

### 11.1 位置与开关
* 顶层键 `paramOwners`,紧跟在既有 `params` 段之后(仿 `params`/`subParams` 的「文本 + 结构化孪生」惯例)。
* 开关 `General/ParamOwners`(默认 true);**该通道只在 `General/StatusResist` 打开时被遍历**
  (它与 `params` 共用**同一次**遍历:活字典走两遍会描述两个瞬间,`Chain.cs` / `Diagnostics.cs` 各写明一次)。
* `params` 段的字节形状**不变**(仍 14 条 + 220 字截断);owner 只出现在本段。

### 11.2 字段
| 字段 | 含义 |
|---|---|
| `reads` / `units` | 遍历次数 / 覆盖单位数(每单位约 500ms 节流一次) |
| `entriesSeen` | 累计折进并集的条目数 |
| `entryReads` | 本场真实读取次数(受 `maxEntryReadsPerBattle` 约束) |
| `entriesDropped` | **被 64 条上限裁掉的条目数**(不再静默:旧的 14 条上限正是 owner 不可见的根因) |
| `budgetCapped` | 触到每场预算而停止的次数 |
| `ownerNull` | 数值侧 `ParamData.Owner` 读不出/为空(「游戏根本没填」本身是可报告结果) |
| `ownerSelf` / `ownerOther` | owner 等于/不等于**该字典所属单位**(判定 owner 语义的关键:全为 self = 它是持有者) |
| `keyOwnerNull` | 键侧 `BuffParam.m_owner` 读不出/为空 |
| `ownerErrors` | owner 属性**抛异常**的次数(先例:1.5.4 的 owner getter 100% 抛异常 → 必须计数) |
| `crossChecked` / `mismatch` | 两侧都有值 / 两侧值不一致 |
| `distinctOwners` | 并集中出现过的 owner 名字数 |
| `maxEntriesPerRead` / `maxUnionRows` / `maxEntryReadsPerBattle` | 三个上限(64 / 1024 / 20000) |
| `unionOverflow` | 并集行溢出计数 |
| `rows[]` | 并集行:`unit` / `owner` / `keyOwner` / `tgt` / `ty` / `val` / `vTgt` / `vTy` / `ref` / `firstT` / `lastT` / `seen` |

**并集**(不是快照)是刻意的:条目过期不得抹掉「它存在过」。这正是旧 `params` 段丢掉 `攻击力/Rate/7` 的原因
——旧的实现只保留**每单位最后一次**节流采样,且按 (target,type,**value**) 合并重复键。
`tgt`/`ty` 用与 `params` 段相同的字符串(可 join),不做数值反查。

### 11.3 母表侧的对应(实测,2026-10-04)
* 天赋 id **6 = `eBuffType.PowerRatePlus`(攻击力%+)**、**8 = `PowerActualPlus`(攻击力+)**;
  作用范围 = 天赋的 `range`(`TalentDefine.RangeType`):**1=Owner、3=FriendTeamAll、29=FriendTeamAllExcludeToken**。
* `ability #12060 エンチャンター` = 天赋 8、**range 29**、`param [[300],[0],[200,3000]]` → 攻击力+300(参照 ExistenceTime3000)、
  **味方全体(不含使魔/トークン)**;210 行能力表里 range 29 的攻击力天赋**仅此一条**。
* `artifact #62/63 水神クタアト` = 攻击力 +7%/+10%、range 3,**文本限定「水属性の味方全て」**(元素门槛不在天赋行里) ——
  这解释了为什么 `攻击力/Rate/7` 只出现在部分我方单位上。
* `artifact #10060 クトゥルフの邪神像` = 自身 +20%(range 1)+ **味方全て +10%(range 3)**;
  实测:连使魔 `火砲`/两台炮台都有 `Rate/10`,而 `Actual/300` 没有 —— **两种范围给出两种「是否含使魔」的结果,全部对上**。
* **仍未 dump 的表**:`potential_skill_data.asset` / `passive_skill_data.asset`(ルナリス 潜在/被动的 +200×2 / +150 在其中)。

### 11.4 第二步(归属公式)的形状与前提(**已实现,1.7.4**;以下为形状契约,落地后仍按此约束)
* 每给予者:`B = (P-a)/(1+r/100)`,`dP_g = B*(r_g/100) + a_g`,`f_g = P/(P-dP_g)`;
  把 `f_g` 插进**既有** fold 列表,核心按 `ln f / ln M` 分池(单给予者时恒等于 `D*dP_g/P`)。
* 输出用新 `kind="atkadd"` + `byUnit=<giver>`,走既有 `byUnit` 解析分支(不要用能力 id/名字 join)。
* **必须无操作**:owner 数据缺失 → 不产生 `f_g` → 段字节不变(768+ 历史导出不得被改变)。
* **必须先计数的退化条件**:`P<=0`、`B<=0`、`dP_g<=0`、`dP_g>=P`、`P<=a`。
* **前提 `P = B*(1+r) + a` 是推断**:本场实测 **104 击 P<a、18 击 P==a**(例:クトゥグア P=12..145 而 a=300),
  说明文本里的攻击力与 `attackPower` **不是同刻**;另有 **72 组/320 击(5.84%)** 同样的增益文本却 P 不同。
* 量级(离线重放,1.7.0 场 `battle_411001_20261004_023627`):解析得出的队友加算当量
  **E = 12,041,920 = 5.667% analyzableDealt = 25.6% baseCredit**(乐观上界 5.852%);
  计入推断的 +200/+150 后 **E = 14,070,595 = 6.621%**。分项:エンチャンター+300 → 2.191%、
  クトゥルフの邪神像+10% → 2.452%、水神クタアト+7% → 1.024%。
  ⚠ **这一段的 5.7%–6.6% 是「按文本解析的乐观上界」,已被实机推翻**:1.7.4 起 `atkadd` 通道实测
  ルナリス 的 `assistCredit = 51,230,121 = 25.1% analyzable`(1.7.6 场 51,781,995 = 27.2%),
  旧估计低了约 4 倍 —— 原因:旧估计只算「她的增益文本能覆盖的那部分」,而实际是**全队每一次命中**都分池。
  最可靠的读数见 `_dpsm_work\CONTRIBUTION-TABLE-REPORT.md` §7。
* **不重复计数**:本场 28,156 条 fold 里带攻击力标签的 = **0**。

---

## 12. schema 1.1 的数学字段与覆盖率(P0-B,插件 1.7.8;契约已冻结)

### 12.1 `totalDamage` 定义被修正

| 字段 | 1.0(1.6.1–1.7.7) | **1.1(1.7.8+)** |
|---|---|---|
| `totalDamage` | `analyzableDealt + unattributedCredit`(**错**) | **`analyzableDealt`** |
| `attributedDamage` | `analyzableDealt − unattributedCredit` | 不变 |
| `unattributedDamage` | `unattributedCredit` | 不变 |

守恒式(1.1):`attributedDamage + unattributedDamage == analyzableDealt`。

为什么 1.0 的写法看不出来:`attributed == analyzable − unattributed`,所以旧的
`attributed + unattributed == totalDamage` **只在 `unattributed == 0` 时成立** —— 而语料里 13/13 份
带该段的导出的 `unattributed` **全部为 0**,恒等式因此从未被触发,也从未被发现。

### 12.2 三个覆盖率(分子分母必须同口径)

| 字段 | 公式 | 含义 |
|---|---|---|
| `coverage.analysisDamageCoverage` | `analyzableDealt / totals.dealt` | 这场伤害里有多少进了分析 |
| `coverage.creditCoverageWithinAnalyzed` | `attributedDamage / analyzableDealt` | 进了分析的部分里有多少归到了人 |
| `coverage.overallAttributedCoverage` | `attributedDamage / totals.dealt` | 整场伤害里有多少既进了分析也归到了人 |

- `coverage.creditedShare` 保留为 `creditCoverageWithinAnalyzed` 的**遗留别名**(值相同)。
- 分母为 0 / 未知时这三个字段写 **JSON `null`**(不是 0):「不适用」和「测得 0」是两件事。
- ⚠ `totals.dealt` 是**双方**的已识别攻击者伤害,所以 `analysisDamageCoverage` 在敌方伤害大的场次会被压低;
  它是「进入分析的比例」,不是「我方伤害的分析比例」。

### 12.3 伤害台账 `damageLedger`(三个桶**不得合并**)

| 字段 | 定义 | 证据等级 |
|---|---|---|
| `totalsDealt` | 游戏自己的 `totals.dealt`(对 OrderedActors 求和) | 实测 |
| `events` | 收到的全部 dmg 事件数 | 实测 |
| `analyzableHits` | 攻击者属我方 team 且可解析的击数 | 实测 |
| `outsideTeamHits` / `outsideTeamDealt` | 攻击者是已知的**他方**单位(设计上不在范围内) | 实测 |
| `unknownAttackerHits` / `unknownAttackerDealt` | 攻击者**无法解析**(key=0 或不在名册) | 实测 |
| `eventSumAll` | 全部 dmg 事件的伤害之和 | 实测 |
| `reconciliationGap` | `totalsDealt − (analyzableDealt + outsideTeamDealt)` | 实测 |

**恒等式(1.7.6 场 `battle_411001_20261004_115417` 实测,全部精确成立)**:

```
analyzableDealt 190,889,625 + outsideTeamDealt 94,717 = totalsDealt 190,984,342   ← 精确
unknownAttackerDealt 273,702 = totals.unattributedDamage 273,702                  ← 精确
events 6,265 = analyzableHits 6,182 + outsideTeamHits 12 + unknownAttackerHits 71  ← 精确
eventSumAll 191,258,044 = 190,889,625 + 94,717 + 273,702                          ← 精确
reconciliationGap = 0
```

**与游戏自身 KPI 的恒等式(1.7.9 补测,全部导出精确成立)**:

```
totals.taken == totals.dealt + totals.unattributedDamage        ← 29/29 份导出一致
damageLedger.eventSumAll == totals.taken                        ← 3/3 份带台账的导出一致
```

第二条把台账与**游戏自己算的** `taken` 绑在一起:§12.3 其余恒等式比较的都是插件从同一份
事件表推出来的数,自洽的漏账骗得过它们,`taken` 骗不过。1.7.8 实测(命名一致的 3 场):
`134524: 195,283,574`、`134853: 201,159,315`、`135214: 11,345,618`。

**R107 更正(2026-10-18,quest 9999 `battle_9999_20261018_141957` 实测,全部精确成立)**:

上面第一条只在 **`selfTeamDealt == 0`** 时成立。`totals.dealt` 是游戏对每个 actor 的 `DamageDealt`
求和,而 **回復反転**那一击**没有攻击者**(`BattleObject.Damage` 的 attacker 为 null),游戏从不把它
记成「谁 dealt」,只记进 `totals.taken`。所以 same-team 桶**不在 `totals.dealt` 里**:

```
analyzableDealt 4,493,843 + outsideTeamDealt 4,406,566 = totalsDealt 8,900,409              ← 精确(= totals.dealt)
analyzableDealt + outsideTeamDealt + selfTeamDealt 1,837,481 + unknownAttackerDealt 0
                                                       = eventSumAll 10,737,890             ← 精确
eventSumAll 10,737,890 = totals.taken 10,737,890                                            ← 精确
totals.taken 10,737,890 = totals.dealt 8,900,409 + selfTeamDealt 1,837,481 + 0               ← 精确
```

因此 **`reconciliationGap = totalsDealt − (analyzableDealt + outsideTeamDealt)`**(不含 selfTeam)才是
对的;R61(1.7.13)把 selfTeam 也减了进去,导致每场有回復反転的战斗都发布一个**恰好等于该桶**的假
gap(上面那场为 −1,837,481)。R107 已修,守卫也加了「恒等式成立时 gap 必须为 0」的校验。

- **`excludedDamage` = `unknownAttackerDealt`**。它**不含**他方伤害:把敌方正常伤害算成「我方漏分析」
  是口径错误(P0-B 的禁令)。
- `reconciliationGap` **不减** `unknownAttackerDealt`,因为那部分伤害根本不在 `totals.dealt` 里
(游戏把它单独报在 `totals.unattributedDamage`)。这是 411001 长期那个「0.05% 口径差」的完整解释。
- 1.6.1–1.7.7 的导出没有 `damageLedger`;用它们的 `totals.dealt` 与 `analyzableDealt` 相减时,
  得到的差额里**含他方伤害**,不能直接当 excludedDamage。

### 12.4 生产者与版本

| 字段 | 值 |
|---|---|
| `contribution.schemaVersion` | `1.2`(核心契约;插件与离线**共用**同一版本号;1.0/1.1 的旧文件按各自版本读) |
| `contribution.producer` | `plugin` / `offline` |
| `contribution.method` | `log-share/2`(插件 **1.7.42** 起;授予型加算条目**按运行时键拆行**) / `log-share/1`(1.7.41 及更早)。归因算法版本,与 schema 分开;`contrib/compare.py` 按它判两场是否可比 ⇒ 新旧**不可直接比较** |
| `offlineExtensionVersion` | 仅离线报告:`1`(离线独有字段的版本) |

1.0 的字段名**一个都没改**,所以 1.0 的读者仍能读 1.1 的文件;变的只是 `totalDamage` 的**含义**,以及
新增的覆盖率与台账字段。守卫 `check_export_schema.py` 按**段内 `schemaVersion`**门控(1.0 的读者不会被
写成 1.1 的段跳过,1.1 的段也不会被 1.0 判据放过)。

### 12.5 1.7.9 新增与修正的字段(1.7.10 的两处修正见 §12.6)

| 字段 | 位置 | 含义 | 依据 |
|---|---|---|---|
| `giveFoldHits` | 根(rosterAudit) | 本场**命中**数中真正折进了赋予型被伤害修正的击数 | 实测 |
| `giveApplied` | 根(rosterAudit) | 参与折价的**条目**数(逐条计数) | 修正 |
| `calc.givenFoldOn` | 逐击 | 这一击上 `General/GivenTalent` 开关的取值 | 实测 |

**`giveApplied` 修正的原因(2026-10-04 实测)**:1.3.5–1.7.8 期间同一个静态量被加了两次 ——
`GivenTalentDamage` 里按**条目**加一次,调用方按**击**再加一次,于是导出的
`giveApplied` 是「条目数 + 击数」,不对应文件里任何量。全部 29 份导出上
`giveApplied == (kind="given" 折叠步数) + (带该步的击数)` **精确成立**(28/28 份非零文件;第 29 份 700817 为 0/0/0)。
1.7.9 把逐击增量拆成 `giveFoldHits`,并给逐击加 `givenFoldOn`,这样两个单位再也加不到一起。
守卫 `check_export_schema.py`/`contribution_gate.py` 对 ≥1.7.9 的文件同时校验两条恒等式;
历史文件只出 NOTE(它们无法重写)。

##### 1.7.10 的两处修正(对本节字段语义有直接影响)

1. **两条恒等式的守卫原先从未运行**。`giveApplied` / `giveFoldHits` 写在**根 `rosterAudit`** 里
   (`ExportService.cs` 在此处 append),而 `contrib/crosscheck.py` 最初把**根字典**传给了
   `contribution_gate.give_section_reasons`,于是每次查表都得到 None、整条检查退化成一条 NOTE。
   它通过了自己的扁平字典单测,却在真实管线里一次都没跑过 —— 已改为传 `rosterAudit`,并新增
   **真实文件负控**(`test_gate` CASE3:篡改 `rosterAudit.giveApplied` → ERROR;1.7.9 缺 `giveFoldHits`
   → DATA_MISSING;`giveFoldHits` 错 → ERROR;正确值 → 无 GIVE 错误)。
2. **热修口径**:`giveFoldHits` 比较的是「given 因子**乘积不为 1** 的击数」,而不是「带 given 步的击数」——
   恰好互相抵消的条目(0.5 × 2.0)会登记一步、计入 `giveApplied`,但不让 `GivenFoldApplies` 成立。
   同时若某击在 `FoldContext.MaxSteps` 丢了步,正文看不到那一步,恒等式只能作为**下界**断言(出 NOTE)。

##### 1.7.11:显示口径重组与两条强制恒等式(**无字段语义变化**)

1. **显示**(用户要求):F5 表 1 由 `基础 | 自身规则 | 辅助` 改为 `自身 | 他人因你 | 被队友分走`,
   `自身 = baseCredit + selfRuleCredit`;F6 明细块的第二行改为 `自身 X(基础 A + 自身规则 B)   他人因你 C   被队友分走 D`;
   IMGUI 回退渲染器同步。**导出字段、`schemaVersion`、各数值均未改动**(见 §2.3 的版面口径)。
2. **验证**:`check_export_schema.py` 新增两条强制项 —— `receivedAssist` 从「可选」升为**必需**字段
   (F5 的新列与第二条恒等式都依赖它,缺失会让该列静默显示 0),以及
   `baseCredit + selfRuleCredit + receivedAssist == directDamage` 的逐角色恒等式。
   自测 52 → **54 例**(新增「received 恒等式被破坏 → REJECTS」「缺 receivedAssist → REJECTS」)。
3. **版面守卫改为双向**:`check_contribution_layout.py` 原先只用**手写副本**复算渲染宽度,
   副本与 `OverlayUGUI.Rows.cs` 漂移时它仍会全绿。现在它**解析 C# 源里的列标签与宽度**并与副本逐项比对,
   自测里用「把一列从 11 改成 12」的真实篡改证明该检查会红(见该脚本 `check_source_replica`)。

##### R56:根对象新增 `battleRef` 块(战斗编号;不改贡献口径)

编号是**元数据**,不是新的伤害口径:`contribution` 的方法、`schemaVersion`(仍 1.1)与任何数值都没有改动。

```json
"battleRef": {
  "schemaVersion": "1",
  "id": "B-20261005-143012-7A2C91EF-003",
  "launchId": "20261005-143012-7A2C91EF",
  "sequence": 3, "resetCount": 0, "revision": 1,
  "state": "final", "closeReason": "end"
}
```

| 字段 | 语义 | 何时变 |
|---|---|---|
| `id` | 完整编号 `B-{launchId}-{sequence}`;序号**至少 3 位且不截断**(1000 就是 4 位) | 创建后不变 |
| `launchId` | **本次插件启动**的命名空间 `{UTC:yyyyMMdd-HHmmss}-{16 hex}`;短序号只在这个命名空间内唯一 | 每次启动 |
| `sequence` | 启动内第几场会话 | 创建后不变 |
| `resetCount` | 本场被 F9/重置 的次数 | 每次重置 |
| `revision` | **内容快照**修订号 | 软恢复 / 重置 / 新快照导出;UI 渲染不动它 |
| `state` | `live` / `provisional` / `final`;`final` 要求收尾原因为 `end` **且**有胜负 | 收尾 |
| `closeReason` | 实际收尾原因 `end`/`idle`/`teardown`/`restart` | 收尾 |

- **旧导出没有这个块,且永远合法**:它们按 `legacy:<SHA256>` 引用(离线工具 `battle_select.py`),不回填、不改写。
- 校验入口:写盘前 `BattleRefPolicy.ValidateBlock`(id/launchId/sequence/revision/state 自洽),默认导出路径还要求
  **文件名以该编号结尾**;身份校验失败时**不会**被标记为"已导出"。
- 消费者:`battle_select.py`(只读文件头即可列出;解析与比较前复核 SHA256)、悬浮窗(编号与状态)、
  证据包里的 `battle.json`(同一个序列化器,因此同编号同 revision)。

##### R60(插件 1.7.12):同队/自我伤害进导出与 F5 表(**可选字段,既有数值一个都没动**)

用户要求「恢复自伤判定」,三处一起做:

1. **根 `config` 块(自 1.7.12 起必需)**:`{"filterFriendlyFire":bool}` —— 这是唯一会改变**既有数字含义**的
   开关(它决定 `totals.dealt` / `perSecDamage` / `actors[].hit` 是否含同队伤害)。导出不写它时,单看文件无法
   判断 `dealt` 用的是哪套口径;`check_export_schema.py` 现在按版本要求它存在。
2. **`contribution.actors[]` 增加三个可选字段**:`friendly` / `friendlyHits` / `hostileDamage`。
   `friendly` 是「受击方与攻击者同队」的命中金额(含 `attacker == victim` 的自我结算),`hostileDamage` 是其余;
   两者由**逐事件 `friendly` 标志**分类,因此 **`friendly + hostileDamage == directDamage` 精确成立**,且
   **不受 `FilterFriendlyFire` 影响**(该开关只动游戏口径的 `dealt`,不动归属账)。
   字段可选是因为 1.7.12 之前的 15 份带段导出没有它们:`check_export_schema.py` 只在字段存在时校验类型与
   恒等式;`contrib/crosscheck.py` 只在**插件版本 >= 1.7.12** 时把它们当必比对字段(否则整档会因「旧文件
   缺字段」变红)。
3. **F5 表 1 恢复「自伤」列**(1.5.x 曾有;列宽 9):T1 由 8 列 83 / 行 85 变为 **9 列 92 / 行 94**,
   Contribution 页面板上限 780 → **880**(等宽排版下,面板不跟着变宽就会把列画到背景外)。
   自伤是**报告列**:它不移动任何 credit,「自身」「直接打出」的口径与数值不变。

**顺带修掉一个既有缺陷(与本轮直接相关)**:`contrib/crosscheck.py` 的 `totalDamage` 期望值一直是 **1.0 的公式**
(`analyzable + unattributed`),对 schema 1.1 段(1.7.8 起 `totalDamage = analyzableDealt`)只要
`unattributedCredit > 0` 就会把**正确的**文件判成 MISMATCH。实测 `battle_411001_20261005_142931`
(未归因 3.885%)在改动前就是 ERROR。现在按**段内 `schemaVersion`** 选公式,与 `check_export_schema.py` 一致。
冻结语料(rf0)里没有「1.1 段 + 非空未归因」的样本,所以这个缺陷此前没有被验收抓到。

##### R59(文档,2026-10-05):同队/自我伤害的口径补充(**无字段、无数值变化**)

来源:换人对比的独立分析发现「`actors[].dealt` 会把 `attacker == victim` 的自我结算算进去」
(`B-20261005-101631-C3F24E1814C94EE5-001` 的 `T.O.W.E.R.typeR`:`dealt = 2,007,881` 里有 2,006,442 是自伤)。
代码行为**是既有设计、不改**:`Aggregator.Stats.cs` 的 `Accumulate` 规定同队伤害「始终单独计数、默认仍计入
`dealt`」,理由是**游戏自己的战报也算它**(实测 `game_given == 同队 + 正常`;0.9.4 曾反着改过,0.9.5 已纠正),
`Overlay/FilterFriendlyFire` 可剔除。缺的是**口径文档没有把它写成读者必须知道的一条约束**。
本次只补文档:§1.1 / §1.4 / §2.1 写清「默认计入 + 单独计数 + 怎么扣」,报告与根级代理手册同步。

**已知缺口(留给将来的代码轮次,不属本次)**

1. `Overlay/FilterFriendlyFire` 的生效值**没有写进导出**:单看一份文件无法判断 `dealt` 含不含同队伤害
   (逐事件 `vicTeam` 能绕过,但「数据自我描述」这条边界应当补上 —— 与 1.7.5 修掉「导出里一句已经变成谎话的
   自我描述」同类);
2. `contribution.actors[]` 没有 `friendly` 字段,只能 join 根 `actors[]`;
3. `perSecDamage` 没有可扣的同队时间序列,逐秒口径只能回到 `events[]`。

##### R61(插件 1.7.13):同队/自我伤害**移出归属池**(schemaVersion 1.2)

用户判断(依据一场真实战斗):自伤是**敌方的治疗反转(回復反転)**造成的,「打自己并不造成实际贡献」。
实测(`B-20261005-115024-D88099F7C45D4078-001`,任务 9999):同队伤害 **1,924,021 / 30 击 = 当时分析池
6,146,573 的 31.3%**,其中 `T.O.W.E.R.typeR` 的 `directDamage = 1,878,273` 全部是自伤、对敌输出为 **0**,
却因旧口径占了 **30.56%** 的总贡献。

- **契约 1.2**:`analyzableDealt` 只含**对敌命中**(条件见 §1.2 第 5 条);`damageLedger` 新增
  `selfTeamHits` / `selfTeamDealt`;恒等式变为
  `totalsDealt == analyzableDealt + outsideTeamDealt + selfTeamDealt` 与
  `events == analyzableHits + outsideTeamHits + unknownAttackerHits + selfTeamHits`;`reconciliationGap` 同步减去新桶。
- **逐角色**:`directDamage` 变成对敌(入池)伤害;`friendly` / `friendlyHits` 仍在,含义是**被排除并计数**的同队量;
  R60 加的 `hostileDamage` 在 1.2 里**不再写**(它已经等于 `directDamage`)。
- **F5 表**:分母变小,其余角色占比按比例上升;「自伤」列保留(显示被排除的量);口径文案改为
  「自伤=敌方治疗反转/自伤…已从贡献里排除、不归属任何角色,只在此单列」。
- **不改游戏口径**:`totals.dealt` / `actors[].dealt` / `perSecDamage` 照旧含它(游戏自己的战报也算),
  文件仍自述 `config.filterFriendlyFire`。
- **旧档不重算**:离线核心按**文件自己的 `schemaVersion`** 选模式(<=1.1 时同队命中原样在池内),
  所以 rf0 冻结语料与全部历史导出的 crosscheck 结论不变;只有 1.2 的新文件按新口径比对。
- **实测(同一场,1.2 口径)**:`analyzableDealt` 6,146,573 → **4,222,552**,命中 676 → **646**,
  被排除 1,924,021 / 30 击,`attributed == analyzable`(域内 `creditedShare` 仍 **1.0**);
  前四名占比 14.06 / 14.02 / 12.94 / 10.34% → **20.46 / 20.41 / 18.84 / 15.06%**,`T.O.W.E.R.typeR` 退出榜单。

**未覆盖(与 R60 同类)**:`ExportService`/`Contribution.AppendJson` 的 1.2 新形状没有在 BehaviorTests 里逐字段跑;
它由 `check_export_schema.py` 的 1.2 用例(5 例)与离线 `crosscheck` 的版本门控覆盖。
##### R62(插件 1.7.14):三个**读数**问题(A/B/C)

本轮**不动归属口径**(`schemaVersion` 仍 1.2),只修三处会让人读错数的地方。三条都是「另一个智能体拿插件数据做分析时提出、逐条回数据核实」的结果。

**A. 命中记录的配对错位(导出字段层)**

- **现象(实测)**:`B-20261005-134130-83559094DF634D7F-009` 的 `factId=127`(t=22.47,4,220)与 `-010` 的 `factId=173`
  (t=25.90,3,798):同一击的 `calc` 块是 `hitType=3`(**贯通**)/`ratio=0.10`/`power=攻击力x10%`,而事件层的
  `source=0`、`calcHitType=2`(魔法)、`calcEffectId` 还带着主伤害的技能 id。
- **成因**:`source` / `calcHitType` / `calcEffectId` / `hitValue` 来自 `HitRecord` 通道,它按「攻击者+目标」在 0.35 s 内
  配对且**不要求值相等**(`hitMatch=2`);而一次结算可以留下**多条**记录(DamageAction/ActDamageAction + 被吸收的记账调用),
  于是下一次同目标的命中会**吃掉上一条命中的记录**。
- **范围(全语料 82 份 / 204,168 条伤害事件)**:`calcHitType != calc.hitType` 共 **432 条(0.22%)**;10% 贯通命中被记进
  `sources[0]` 的:训练场 **9999 = 3,240/11,096(29%)**,普通关卡 **411001 = 6/39,467(0.015%)**。
  **这个数必须拆开看**(1.7.15 实机复核):1.7.13 的 5,616 条贯通命中里 `source=1` 正确 3,818 条、**根本没有可用记录
  1,771 条**(`hitMatch` 缺席,不可修)、**记录属于别的命中只有 27 条** —— 「`source` 为 0」里约 **97% 是「没有记录」而不是「记错」**。
  A 修的是后一小类:1.7.15 实机 5,746 条贯通命中里 **52 条被拒绝(`hitMatch=3`)、0 条错标留存**。
- **口径(1.7.14 起)**:`hitMatch` 增加 **`3` = 「已配对,但被合成证伪后拒绝」**;这类命中**不再**用那条记录写
  `source`/`calcHitType`/`calcEffectId`/`crit`/`skills[]`,而是留空(未知),并计入 `hitDetail.matchRejected`。
  判据 `AttributionPolicy.RecordContradictsComposition(记录命中属性, 合成命中属性, 合成有效, 合成可信)` —— 只有
  合成**可信**且两侧都读到了命中属性**且**不相等时才拒绝。
- **「可信」的口径(R101 / 1.7.53 起)**:除 `live-same` 与 `value` 之外,**`live-age` 但被伤害值佐证**
  (`pairCorroborated=true`,即游戏自己的记录里存在「这次计算 × 这个受害者 × 这个伤害」)也算可信 —— 与
  `AttributionPolicy.cs:88-91` 自述的教义一致;`fifo`/空配对的佐证位构造上恒假,仍不可信。语料量测(659 份活导出、
  507,951 条 `dmg` 命中):`live-age` 15,290 条里被佐证者**恰 6 条**,且这 6 条记录侧与合成侧 hitType 同为 2 ⇒
  **没有一条既有判据翻转**(`wouldReject = 0`);该旗标**不参与归属**(`Contribution.Compute` 不读它),所以已发布数值不变。
- **读法**:任何用 `source==1` 或 `calcHitType==3` 认「直接攻击/贯通」的分析,在 9999 里会有约 29% 的贯通命中 `source` 为 0(其中约 97% 是**没有可用记录**,并非记错);
  **认贯通请用 `calc.hitType==3`**(它来自合成通道,与 `calc.ratio`/`power` 自洽)。

**B. 有吸收时 `residual` 会误导(离线口径层)**

- `calc.residual` 的定义是 `applied / theory`(入耐久 / 理论),被吸收的部分不在分子里:全语料 **801 条** `absorbed>0`,
  其中 **688 条** `residual<1` —— 一条被屏障吸收的会心看起来就像「缺了 0.03 倍」。
- **1.7.14 起**:离线核心用 **`model.game_residual(calc) = (applied + absorbed) / theory`**(即插件 `valueMatches` 用的同一个量),
  `diagnostics.residual_buckets` 按它分桶,另计 `residual_absorbed_hits`;`HitResult.residual_mult` 仍保留导出原值。
  回答「链算没算对」请用 `calc.valueMatches` / 事件 `nominal`,不要用 `residual`。

**C. 全局「敌方受伤」因子被算进了 `dealtMult`(栏位层)**

- 战域规则表里既有**被伤害**(`EnemyTakes`,如「毒/火傷状態の敵全ての被ダメージ+15%」)也有**与伤害**
  (「味方ヴァイスの魔法攻撃の与ダメージ+15%」);1.7.13 及更早把两半都乘进了 `dealtMult`。
  实测 `battle_411001_20261003_205449` t=3.63:`毒の短剣(与伤害 1.15)` + `母なる変異の飛沫(敌方受伤 1.15)` 导出成
  `与伤害 x1.322 - 被伤害 x1.000`。
- **乘积从来没错**(`knownMult = attrMult x dealtMult x takenMult` 不变,`theory`/`valueMatches` 与离线贡献模型都不受影响 ——
  模型只读 `fold[]` 的 `side`/`kind`,`fold[]` 从 1.5.0 起就是对的)。受影响的是**分开读与伤害/被伤害**的表格与文案。
- **1.7.14 起**:`EnemyTakes` 的因子乘进 `takenMult`。判据:`dealtMult == prod(side==atk 的 fold)` 且
  `takenMult == prod(side==vic 的 fold)`(**实测/离线重放**:把因子搬回去后,82 份语料里 **197,533/197,533 条**带 fold 的命中都满足)。
  **`<=1.7.13` 的旧文件仍是旧栏位** —— 它按各自契约读(`check_export_schema.py` 的该检查版本门控在 1.7.14)。

**守卫**:`check_export_schema.py` 新增 1.7.14 起必须存在的 `hitDetail.matchRejected`(3 例自测)与上面的 fold 栏位恒等式(3 例自测);
`contrib/tests/test_samples.py` 新增 S14(`game_residual` 与吸收分桶);变异负控新增 5 条(`pair-reject-*`,逐条红在具名用例)。
**未覆盖**:A 的「拒绝」分支在插件侧(`Aggregator.Stats.RecordDamage`),BehaviorTests 编译不到;它由纯策略函数的行为用例 +
负控钉住判据,端到端效果要等下一场 1.7.14 实机导出的 `hitDetail.matchRejected` 与 `sources[]`。

##### R63(插件 1.7.15):新增「自动技能」主表 + 冷却单位规则

> ⚠️ **R65 更正:本节第 2 条(「单位是两套…」)对这张表是错的,`minCoolTimeFrames`/`maxCoolTimeFrames` 两列已被删除。**
> 原文保留在此作为**当时那一刻**的记述;正确的口径见下面的 `##### R65`。实机实测:线上 `Skill.CoolTimeFrame`
> 与主表 `minCoolTime`/`maxCoolTime` **字面相等 9/9**,没有一个等于 ×30。

本轮**不动归属口径、不动任何既有数值**(`contribution.schemaVersion` 仍 **1.2**,导出形状未变)。
新增的是**取证面**:一张主表和一条单位规则。

- **主数据新增一张表**:`auto_skill`(`Rog.MasterData.AutoSkillMasterTable`),即 `awake_potential.auto_skill_id`
  指向的那张。定位方法(实测):`awake_potential` 里 `unit_id=U / category=3 / acquire_id=403` 的 `auto_skill_id` **就是 U**
  (unit 84 = `[賢導]トレイラ` -> 84),category 4 是空的第二槽。字段:`id/name/text`(混淆)、
  `autoActivate/maxLevel/minFirstCoolTime/maxFirstCoolTime/minCoolTime/maxCoolTime/minDurationTime/maxDurationTime/
  skillRange/stock`(全 **ObscuredInt**,经 `GameRef.Dec`)、`activationType/activationTypeParam/activationPositionSortId`(明文)、
  `isTargetUnnecessary`、`triggerTimings`(嵌套 `SkillMasterDataBase.TriggerTimingData`)、`talents`。
  表数 **19 -> 20**,输出文件 **20 -> 21**(含 `_table_registry.json`)。**旧导出不受影响**(这只改 `masterdata/` 的产物)。
- **单位是两套,所以两套都给**:主表冷却字段的单位是**秒**,而线上 `Skill.m_coolTimeFrame` 数的是**游戏帧**;
  `[CLOCKP] … units/s=30.0`(由 `Skill.CoolTimeFrame / Skill.CoolTime` 反推)与 `Plugin.cs`:344 的实测
  (750/25、1500/50、1050/35)给出 **1 游戏秒 = 30 帧**。因此 `auto_skill` 行里
  `minCoolTime`/`maxCoolTime` 是主表原值,`minCoolTimeFrames`/`maxCoolTimeFrames` 是按**本次进程实测到的** units/s
  (读不到就用 `BattleClockPolicy.DefaultUnitsPerGameSecond`)**换算**的值。判据是纯函数
  `src/Policy/SkillCooldownPolicy.cs`(`Frames(seconds[, unitsPerGameSecond])`),**非正输入与不可用速率一律给 0**
  ——「没有数可发布」不能与「冷却为 0 帧」混为一谈,而主表的秒数无论如何都照原样发布。
- **为什么值得单独成规则**:只 dump 秒数,消费方迟早会拿它跟帧计数、或跟战斗秒直接比 —— 这正是「dump 出来是为了不再靠猜」要避免的错。

**守卫**:`tests/BehaviorTests/Cases.SkillCooldown.cs` 16 例(用实测的 25/50/30 秒 -> 750/1500/900 帧回环);
变异负控 2 条(`skill-cooldown-forgets-the-unit-rate`、`skill-cooldown-decouples-the-fallback`,逐条红在具名用例)。
**未覆盖**:`MasterDataDump.cs` 不在 BehaviorTests 的编译清单里,所以**转储代码本身没有行为测试** ——
被覆盖的是它调用的规则,而「字段名正确」由**编译器**保证。

##### R64(插件 1.7.16):自动技能的**运行时**读法 + 两个 id 空间不是一回事

本轮**不动归属口径、不动任何既有数值**、不改导出形状、**不新增导出根段**
(`contribution.schemaVersion` 仍 **1.2**)。新增的是**取证面**:一条**只读**探针,以及一条必须写下来的**口径**。

- **口径:`auto_skill` 表的 id 空间 ≠ 伤害计算里的效果 id 空间。** R63 的表里存在 id `10024`
  「恐怖の特異点」,而战斗日志里每 ≈14 s 出现一次的「效果 `10024`」只是 `DamageCalculater.m_effectId` ——
  **两者不是同一个编号体系**,不能互相引用。这条是 R63 §7 留下的待办,现在写进来:凡是要把
  「日志里的效果 N」与「`auto_skill` 的第 N 行」对上,都必须先证明那个 N 是从哪来的,**默认假定它们无关**。
- **自动技能在运行时是普通 `Skill`,而且不在 `[CLOCKP]` 走的那个列表里。** `AutoSkillMasterData :
  SkillMasterDataBase`(ilspycmd),所以它最终就是 `SkillData` -> `Skill`。判别靠游戏自己的
  `Skill.m_type : Skill.Type { Skill, SpecialSkill, OverSkill, AutoSkill1ForPassiveSkill,
  AutoSkill2ForPassiveSkill }`,状态靠 `Skill.GetStatus() : Skill.Status { NotHave, Charge, Usable, Using }`。
  实测佐证(2026-10-06):`PlayerSkillStandbyData` 列表渲染出的 3 个技能名
  (地下からの完全顕現 / 電脳掌都 / 狂気の眼球)在**全部 21 个** `masterdata/*.json` 里**一个都不出现**,
  而 4 个候选名字里只有 暗沌への導き 命中,且只在 `auto_skill.json` 里 —— 即 **`TimeProbe` 那条路线永远读不到自动技能**。
- **读什么、写在哪**:`Player.AutoSkill1/2` -> `Skill.WaitCountFrame`(充能)/ `CoolTimeFrame`(满格),
  写成运行日志的 `[AUTOSK] act`(发动时刻:墙钟 + 战斗钟 + 单位/槽位/技能名/类型/状态/充能/时长/库存/游戏返回值)、
  `[AUTOSK] chg`(每槽每 2 s 一行充能轨迹;`upsGame`/`upsWall`/`chargeSec` 只由**相邻两次打印**算出,所以能用手算复核)、
  `[AUTOSK] SUM`(收尾:每槽发动数 + 墙钟/战斗钟**中位发动间隔** + 全部计数器)。
  换算的判据是纯函数 `src/Policy/AutoSkillCadencePolicy.cs`(`UnitsPerSecond` / `SecondsFor` /
  `IntervalSeconds` / `Median`);`chargeSec = SecondsFor(cool, upsGame)` **就是**把充能折算回 R63 那条
  「主表秒数」的口径,两者可对账。
- **为什么值得单独成规则**:它是把「自动技能 240–300 秒」与「从伤害通道反推的 ≈13.5 s」这对矛盾拆开的
  **唯一**办法(继续从伤害反推永远分不开),而这一步的算术必须能被离线执行,不能只活在探针里。

**守卫**:`tests/BehaviorTests/Cases.AutoSkillCadence.cs`(R65 起 31 例:实测的 240/150/210/420/2970 单位必须
分别回到 8/5/7/14/99 **游戏秒**、同一充能在真实钟上更短、回填的计数器保持负号、`0` 是「没测到」的哨兵而不是节奏、
中位数不就地排序);变异负控 4 条(`autoskill-charge-forgets-the-clock`、`autoskill-rate-clamps-a-backwards-counter`、
`autoskill-median-keeps-the-sentinel`、`autoskill-median-sorts-the-callers-array`,逐条红在具名用例)。
**未覆盖**:`AutoSkillProbe.cs` 不在 BehaviorTests 的编译清单里(需要 IL2CPP 面),所以**探针本身没有行为测试**。
(「patch 是否解析上」与「自动技能几秒一发」都已由下一场实机回答,见下面的 `##### R65`。)

**实机结果(已确认)**:部署后用户自行重启,自检行 `表成功=20 表缺失=0 表异常=0 行异常=0`、`auto_skill=120`;
`masterdata/auto_skill.json` 落盘。她那一行(unit 84 -> `awake_potential` category 3/acquire_id 403 ->
`auto_skill_id=84`)是 `暗沌への導き`:`minCoolTime/maxCoolTime = 300/240`(**主表单位 = 秒**)、
`minFirstCoolTime/maxFirstCoolTime = 240/180`、`stock = 0`、talents 里 `6 攻击力%+` param 300 / maxParam **500**
(即实测到的那层 `攻撃力+500%`)、`1013 连射` = 4 连、`516 暗闇` 末位 300(300 单位 = 10 s,与正文「10秒間」一致)。

> **口径警告(必须一起引用)**:`auto_skill` 表的 id 与伤害计算里的**效果 id**(`DamageCalculater.m_effectId`)
> **不是同一个 id 空间** —— 该表里也有 id `10024`(「恐怖の特異点」),与战斗日志里那个每 ≈14 s 出现的
> `效果10024` 不是一件事。用 `auto_skill` 的冷却去解释一条伤害通道的节拍之前,先确认两者指的是同一个技能。

##### R65(插件 1.7.17):实机证伪 R63 的 ×30 —— 主表值 **就是** 充能单位,不是秒

本轮**不动归属口径、不动任何伤害/归属数值、不改导出形状**(`contribution.schemaVersion` 仍 **1.2**)。
它改的是**上一节那条单位规则的结论**,以及**转储里由它产生的两列错数**。

**新口径(实测,可复核):`auto_skill` 的 `minCoolTime`/`maxCoolTime` 与线上 `Skill.CoolTimeFrame` 同单位,
二者字面相等。** 2026-10-06 的一场训练场 9999(44 秒、468 行 `[AUTOSK]`)量到 9 个自动技能:

| unit | 技能 | 线上 `CoolTimeFrame` | 主表 min/max | ÷30 = 游戏秒 |
|---|---|---|---|---|
| レヴナント | 神経の暴走 | 150 | 210/150 | 5.00 |
| T.O.W.E.R.typeR | 電触補壁 | 300 | 420/300 | 10.00 |
| ポポロット | 白眼視の瞬き | 210 | 270/210 | 7.00 |
| ソフィー | 狂骨の祝采 | 420 | 420/300(未满级取 min) | 14.00 |
| メルティエル | 邪龍の息吹 | 240 | 360/240 | 8.00 |
| **[賢導]トレイラ** | **暗沌への導き** | **240** | **300/240** | **8.00** |
| マッドシーカー | 実験失敗！ | 2970 | 2970/2970 | 99.00 |
| ムスクーマ | 万物不浄の昇華 | 210 | 270/210 | 7.00 |
| ネフェスティス | 緑炎の生気吸収 | 240 | 300/240 | 8.00 |

- **要换算就除以速率,不要乘**:这一场的充能速率实测 **30.0 单位/游戏秒**(84 个有效样本的中位数;
  min 0.7 / max 30.0),真实钟上约 **44.5 单位/秒**,比值 1.483 —— 即 30 单位/游戏秒再次独立成立,
  但这次是从**自动技能自己的充能计数器**量的,不再依赖主动技能的 `CoolTimeFrame/CoolTime`。
- **转换**:`auto_skill.json` 的信封现在带 `unitsPerGameSecond`(进程实测,读不到就用策略默认 30.0);
  `minCoolTimeFrames`/`maxCoolTimeFrames` 两列**已删除**(它们是 `×30`,即真值的 30 倍),
  `src/Policy/SkillCooldownPolicy.cs` 一并删除 —— 它的算术没错,但它唯一的调用点被证伪了。
- **答案(用户问的那个)**:トレイラ 的「暗沌への導き」充能 240 单位 = **8.0 游戏秒**(≈5.3 真实秒);
  充满后它停在 `Usable` 等**下一次普攻**才真的打出去(她自己的正文「次回攻撃時のみ」),本场 3 次发动在
  游戏钟 6.27 / 21.47 / 33.50 秒 ⇒ **间隔 15.20 / 12.03 游戏秒**(真实 10.18 / 8.08 秒)。
  **R63 §3c 那个 ≈13.5/15.9 s 的反推因此被判定为「本来就对」** —— 它是从导出 `events[].t` 来的,
  那是**游戏钟的秒**;R63 的错在于拿它去对「240–300 **秒**」。
- **两条审计口径**(这一轮探针自己暴露并修掉的):①`Using` 上升沿**不是发动** —— トレイラ 的 `Using`
  会抖动,曾给出 1.10 s 的假中位间隔(真实 8–10 s),现在它写 `via=usingEdge` 并**排除在所有间隔之外**,
  发布的间隔只来自命令通道 `via=cmd`;②游戏传给 `ActExecutePlayerAutoSkillForPassive` 的 `index` 实测是
  **0 或 1**(我只认 1/2 ⇒ 32 行落进无名垃圾槽,还吃掉了槽位额度把真槽位挤掉),现在 `gameIdx=` 原样打印、
  解析不到就计入 `cmdUnresolved` 且**不建槽**,`gameIdx=0` 的语义留给下一场由 `[AUTOSK] roster` 行定死。

> **实践规则(本轮教训,适用于所有主表)**:一条「单位规则」只能由**它自己那张表的实测**支撑,
> 跨表外推必须附一个反例检查。R63 从主动技能(25 秒 ↔ 750 帧)外推到 `auto_skill`,而后者**没有**
> `coolTime` 字段、只有 min/max 对 —— 恰好是最不能外推的形状,结果一个没有数据支持的 ×30 进了产物。
> 检查形式很简单:把「字面相等」与「×30 相等」两列并排数一遍(本轮是 9/9 对 0/9)。

> 本轮正是撞在这上面:主表给她的冷却 240–300 秒,而从伤害反推的节拍是 ≈13.5 s,**两者对不上**,反推结论存疑
> (详见 `REFACTOR-BATCH-R63.md` §3c)。

##### R66(插件 1.7.18):`minCoolTime`/`maxCoolTime` 是**技能等级区间**;充能**不是**发动的闸门

本轮**不动归属口径、不动任何伤害/归属数值、不改导出形状**(`contribution.schemaVersion` 仍 **1.2**)。
它读的是**同一批 `[AUTOSK]` 证据**,但样本从 1 场扩到 **9 场**(训练场 9999,`[AUTOSK]` 共 4,032 行,
其中 **471 行是发动**),于是 R65 的两条结论必须改。

**① 主表那一对数是「技能等级」区间,不是"同一等级下的最小/最大"。** `Skill.CoolTimeFrame` 按技能等级在
L1 的 `minCoolTime` 与满级的 `maxCoolTime` 之间取值 —— 5 个单位 × 2 个等级,10 个观测点全部落在这条规则上:

| 单位 | 技能 | 主表 min/max | L1 | L2 | L3(满级) |
|---|---|---|---|---|---|
| ソフィー | 狂骨の祝采 | 420/300 | **420**(×70) | — | **300**(×3) |
| T.O.W.E.R.typeR | 電触補壁 | 420/300 | **420**(R64 那场) | — | **300**(×79) |
| [賢導]トレイラ | 暗沌への導き | 300/240 | — | **270**(×3) | **240**(×394) |
| ネフェスティス | 緑炎の生気吸収 | 300/240 | — | **270**(×10) | **240**(×48) |
| ポポロット | 白眼視の瞬き | 270/210 | **270**(×2) | — | **210**(×80) |

这**同时回答了 R65 §7 悬着的那件小事**(「T.O.W.E.R.typeR 同一槽一会儿 420 一会儿 300」):R65 那 4 行 420
带 `level=1`,而同一场的 `chg` 行带 `level=3` —— 是**同一技能的两个等级对象并存**(升级瞬间的旧对象还没被
释放),不是"槽位换了技能"。R65 因此把身份键从槽号改成技能身份,方向是对的,但**理由写错了**;R66 再给身份键
加上**对象标签** `inst=`(并在 `SUM` 行附指针),把「同名同 id 的两个对象」从"一行自相矛盾"变成"两行各说各话"。

**② 充能不是发动的闸门 —— R65 那句「充满后等下一次普攻」作为通则撤回。**
> **本节(R66 §2b)已被 R69 撤回:R65 最早的说法才是对的。** 下面那张"中位间隔短于充能"的表是**探针缺陷**的
> 产物 —— 页面/统计把**命令被调用的时刻**当成了**技能发动的时刻**,而 マッドシーカー 那次 25 个调用里只有 1 次
> 真发动(另 23 次是 `Charge` 期的试触发)。R65 用 3 个样本给出的通则是对的,错的是 R66 拿它去跟"调用数"比。
> 详见 `REFACTOR-BATCH-R69.md` §1/§2 与本文件 R69 节。以下原文保留,勿引用。

471 次发动里 **305 次** `wait==cool`、**157 次**发生在 `status=Charge`(没充满)、9 次 `Usable`;并且**至少 6 个单位的中位
间隔短于自己的充能**:

| 单位 | 充能(游戏秒) | 实测中位间隔(游戏秒,战斗钟) |
|---|---|---|
| マッドシーカー 実験失敗！ | **99.0** | **4.97**(91 个间隔;发动时 `wait` 读 2870→2721→2572→2423,一路在降) |
| ソフィー 狂骨の祝采 | 14.0 | 4.30 |
| T.O.W.E.R.typeR 電触補壁 | 10.0 | 4.53 |
| メアリー 影爪の強制裁断 | 13.0 | 10.10 |
| レヴナント 神経の暴走 | 5.0 | 3.93 |
| ルーチェルト 巨人の鉄槌 | 5.0 | 2.50 |
| [賢導]トレイラ 暗沌への導き | 8.0 | **9.00**(47 个间隔;min 0.20 / p25 6.60 / p75 13.13 / max 13.50) |

所以 `WaitCountFrame`/`CoolTimeFrame` 是**给玩家看的资源条**,不是发动判定。R65 报的 15.20/12.03 是
トレイラ 那一场**只有 3 次发动**时的高位值,不是规律;**「什么触发它」现在由游戏自己的字段回答** ——
R66 已把 `Skill.ActivationType`/`ActivationTypeParam` 打进行(`act=`/`actP=`),下一场日志才是判据。

**③ 时钟口径(给所有按时刻对齐的分析)**:战斗钟(`Session.ActiveSeconds`)会**停** —— 实测 `wait` 维持
186/240 达 **6 个真实秒**而 `active` 一动不动(`wall` 照走)。所以间隔只能在**战斗钟**上量:イグナ 的 22 个
间隔里 `dActive` 是 7.57–7.80(极紧)而 `dWall` 是 5.17–27.41(被暂停拉散)。

> **实践规则(本轮教训)**:一个「资源条」不等于「触发条件」。R65 用 3 个样本、一个单位就给出了通则
> ("充满后等下一次普攻"),而 9 场、471 行的语料里有 157 次反例。**下结论前先数反例,并写明样本量**;
> 反例存在时,正确的产物是**把游戏自己的判据字段读出来**(这里是 `Skill.ActivationType`),而不是把
> 观察到的相关当成因果。

##### R67(插件 1.7.19):时间表的两个口径与 `gameIdx` 的定义

本轮**不动归属口径、不动任何伤害/归属数值、不改导出形状**(`contribution.schemaVersion` 仍 **1.2**)。

- **时间表的 `med` 与 `[AUTOSK] SUM medianActive` 是两个量**:前者是**合并后格子**的相邻间隔中位数,
  后者是**未合并**逐次发动的中位数。没有连发的行两者相等(实测 4/4),有连发的行不同(实测 3/3,
  例 エヴァラス 11.25 vs 11.10)。引用时说明用的是哪一个。
- **连发标记 `并N条M格`**:N = 被 0.25 战斗秒窗口并进前一格的原始条数,M = 收到它们的格子数。
  R66 的 `xN` 只给一个数,对"两格各并一条"会写成 `x3`(实测 3/5 个带标记的行是这种情况),已废弃。
  **窗口口径在 R69 改为「该技能自己的冷却」**(0.25 s 只是读不到冷却时的下限),见下面的 R69 节。
- **`gameIdx`(`GameCmdExecuter.ActExecutePlayerAutoSkillForPassive` 的 `index`)**:`0` = `PassiveSkills`
  里第一个带自动技能的被动(0 基),`1` = `Player.AutoSkill1`(1 基槽位);实测两者是**同一个 `Skill` 对象**
  (`inst=` 每个真实自动技能只有一个标签),所以按技能身份汇总是对的、按 `gameIdx` 分开是错的。
- **奥义/特殊的观测通道**:R66 的 `AddPlayerSkillGameRecord` 在训练场 9999 一整场**零调用**
  (连跳过计数都是 0),不能作为数据源;R67 改为 `ActExecutePlayer{ActiveSkill,Skill,SpecialSkill}`
  (`skl`),其可用性以下一场 SUM 的 `sklCalls` 为准,在那之前奥义一列只能读作"已观测"。
  **R69 结案**:正式任务 411001 里该通道 **595 次调用 / 游戏自己拒绝 554 次 / 受理 41 次**,41 条全部
  `Skill.Type=2`(奥义)—— 通道可用;`AddPlayerSkillGameRecord` 在正式任务里**同样是 `rec=0` 且跳过计数全 0**,
  因此 R69 **删掉了那个钩子和整个 `rec` 通道**。

##### R69(插件 1.7.20):一条命令调用**不等于**一次发动;折叠窗口改成技能自己的冷却

本轮**不动归属口径、不动任何伤害/归属数值、不改导出形状**(`contribution.schemaVersion` 仍 **1.2**)。

- **发动的判据是游戏自己的状态**:调用返回时 `Skill.GetStatus() == Using` 才算**发动**;`Charge`(还在充能)与
  `Usable`(充满但没执行)是**试触发**,只计数(`[AUTOSK] SUM tries=`、页面尾部 `试N`),**不上时间轴、不进中位**。
  状态读不出来(`?`)或落在未知值上时**两者都不是**(失败关闭,计入 `unclassified=`)—— 宁可少报,不可凭空报一次发动。
  判据来自实测:マッドシーカー 的 実験失敗！(冷却 2970 帧 = **99 游戏秒**)在一场 119.07 s 的战斗里被调用 **25 次**
  = 2 次 `Using`(同一瞬间,active=99.07 s)+ 23 次 `Charge`;她的计数器在 active=101.17 s 走满后归零。**真发动 1 次。**
- **折叠窗口 = 该技能自己的冷却**(`CoolTimeFrame/30`,下限 0.25 s),不再是 R66/R67 的固定 0.25 s。理由:一次发动
  会在执行窗口里留下一**串**调用,实测跨度 1.5 / 2.1 / 2.9 / 3.0 / 4.53 s;而"同一技能两次发动不可能快于它自己的冷却"
  是**物理约束**,不是调参。实测(候选 = `Using`,按各自冷却折叠):
  **9 场语料 174 个间隔 0 违规**(R66/R67 规则:342 间隔 / 184 违规);**411001 那场 47 个间隔 0 违规**(旧规则:81 / 35);
  两条语料里没有哪个折叠簇的跨度达到自己的冷却。`ct == CoolTimeFrame/30` 在 568 行里 0 处不一致。
- **`并N条M格` 的含义随之改变**:N = 被**该技能自己的冷却**并进前一格的调用条数,M = 收到它们的格子数。
  页面图例已改写(并拆成两行 —— 合成一行时是 **189 列**,超出 129 列的行宽,是页面上唯一放不下的一行)。
- **面板与行宽**:`TailW` 25 -> 33(尾部多了 `试N`),行宽 121 -> **129**,F4 页面面板 900 -> **960 px**
  (fontSize 14 下一列约 7.44 px)。
- **`rec` 通道与钩子已删除**(见上条);`Hooks/SkillRecordHooks.cs` 改名 `Hooks/SkillCommandHooks.cs`。
- **`Skill.ActivationType`/`ActivationTypeParam` 没有解释力**:实测每个单位每个技能都是 `act=0 actP=0`
  (与主表 `activationType=0` 一致)。R66 §2b 把它当作"什么触发它"的答案,该期望不成立,不要再引用。

##### R70(插件 1.7.21):技能时间表**只统计我方**(三路统一),一行的时刻放不下就**往下撑**

本轮**不动归属口径、不动任何伤害/归属数值、不改导出形状**(`contribution.schemaVersion` 仍 **1.2**)。

- **队伍口径(新写的、之前只是"文档里说过了")**:`team == 1` = 我方,判据抽成纯策略 `SkillSidePolicy.IsOurs`
  (`CharacterInfo.IsAlly/IsAllyTeam` 现在都调它;导出的 `actors[].team`、`events[].atkTeam/vicTeam` 用同一套编号,
  实测 `(1,2)` = 我方命中敌方、`(2,1)` = 反向)。**读不出来的 team 一律不算我方**(失败关闭)。
- **R66-R69 的时间表其实只在一路上做了这个判断** —— `skl`(奥义/特殊命令)有,`cmd`(自动技能命令后缀)与
  **充能采样器**都没有。实测(任务 9999,60.7 s,导出 `…151957…-001.json`):页面里有 **ムスクーマ** 与
  **ネフェスティス**,而这两个名字在本场 `actors[].team` **只有 team 2**;同场 `skl` 的 SUM 却报 `foreignSide=9`
  (敌方那 9 次调用被丢掉)。因为同名角色两边都有,`cmd` 的文字身份键会把敌方同名单位的发动**并进我方同一行** ——
  于是既"统计进来了"又"看不出敌我"。三路现在统一走 `SkillTimelineProbe.NoteForeign`:
  计数(`[SKILLTL] SUM foreign(cmd/skl/chg)=a/b/c`、`[AUTOSK] SUM foreignSide=/foreignUnits=`)并打证据行
  (`[SKILLTL] foreign … (not our side; not stored and not timed)`),页面的通道行追加 **`剔除非我方 N 条`**。
- **一行的发动时刻放不下就往下撑**:首行不变(身份 + 9 个时刻 + 尾部),**续行只印时刻**并与首行的时刻列对齐,
  每行 **14** 个,最多 **3** 个续行 ⇒ 一行最多印 51 个时刻;再多时 `+N` 落在最后一个续行的末格(含义不变)。
  引用这一页时:`n=` 是**发动次数**、`试N` 是**调用但没发动**的次数、续行属于**同一行**。

##### R71(插件 1.7.22):战斗钟的**原点**对齐到游戏自己的战斗开始(补回开局那 0.90 s)

本轮**不移动任何伤害/归属数值、不改导出形状**(`contribution.schemaVersion` 仍 **1.2**);移动的是**时间轴的原点**。

- **问题**:钟的**速率**一直是对的(`ClockSource=game`:游戏步进 ÷ 游戏自己的 units/s,实测与技能冷却同速),
  **原点**错了 —— 我们的 0 是「插件第一次看到这场战斗」,而游戏自己的初动/冷却/屏幕倒计时都从「游戏开始这场战斗」
  起算,中间约 **0.90 s** 没被计入 ⇒ 所有发布的时刻(页面戳、`active=`、导出 `events[].t`、`duration`、按秒桶)偏早 0.9 s。
- **三条独立测量都是 0.90 s**:①自动技能计数器 `lag = (FirstCoolTime - WaitCountFrame)/units - active`
  = 0.90–0.93 s(12 槽 × 3 场恒定;用 `CoolTime` 当初始值会散成 0.9/2.9/4.9/9.9 ⇒ 不通);②游戏自己的屏幕倒计时
  `GameTimeLimitCounter.NowTime` 满足 `now/30 + active = 常数`(每场 27–40 个采样波动 0.03–0.07 s ⇒ 同速),常数
  89.10/119.10 对 90 s / 120 s 的台面时限;③页面「最早发动」对照主表 `FirstCoolTime`(逐个差 0.9 s)。
- **新量到的游戏口径**:自动技能槽的计数器**开局初始化为 `FirstCoolTime`(初动)**,每次发动后重置为 `CoolTime`
  (冷却)—— 主表为什么给两个数,这就是答案。
- **口径(1.7.22 起)**:
  - `Session.ActiveSeconds` 的原点 = **游戏自己的战斗开始**;开局一次性前移实测的 lag(`[CLOCK] origin=+0.90s …`),
    边界写在 `BattleClockCalibrationPolicy`(lag<0.05 s 或 >5 s 或超前>0.5 s 不加;窗口 2 s 之外不加;
    **已经戳过事件就不加**;可用槽<2 不加),不满足时 `[CLOCK] origin=none reason=off|few|window|events|range`;
  - **1.7.22 之前的文件沿用旧原点**(绝对时刻早约 0.9 s),**相对量不受影响**;跨版本比较绝对时刻要记住这 0.9 s;
  - **按秒分桶(`perSec*`)的桶边界平移 0.9 s**,总量不变;
  - 自检:同一场 `[CLOCKP]` 的 `now/30 + active` 应**恰好等于台面时限**(90.0 / 120.0)。

##### R72(插件 1.7.23):让上面这条口径**真的生效**(R71 一次也没应用过)

R71 算对了 lag,却因为**顺序**而每场都拒绝:它只在「本场第 2 帧及以后」尝试对齐,而游戏在创建 session 的**同一帧**
就把开局伤害打了出去 ⇒ 两次实测都是 `reason=events`(quest 9999:`hits=5`,距 session 开始 0.121 s;quest 411001:
`hits=1`,0.029 s),偏移一次也没落地。R72 不改任何算术,改的是**何时决定**与**事件何时被聚合**:

- **在创建 session 的当场尝试对齐**(那时本场事件数为 0、`ActiveSeconds` 为 0),每帧的尝试保留作兜底;
- **原点未定案前,开局的伤害/治疗先扣住**(有界 256、计数、溢出不静默),定案后用**它们到达时的时钟 + 决定的 lag**
  **重新走一遍记录器**:`events[].t`、actors 首/末命中、`perSec*` 桶、伤害曲线、pending 命中配对、反应窗口
  **一次写对**;不是「先按旧轴写再回头改」(那样每个派生面都得改,漏一个就是一场两条轴);
- 不走记录器的时间戳按同一个常数搬一次(页面 `SkillTimelineEvent.Active`、充能采样器的 `LastActive`、
  三个诊断导出的行、`AttackSnapshot.At`);`SampleHp` 在定案前不采样(按秒索引,晚一两帧不丢数据);
- **拒绝理由多一个 `hold`**:扣住上限(256)被击穿时,事件已经落在旧轴上,本次偏移**拒绝**(一场两条轴比原点晚 0.9 s 更糟);
- `[CLOCK]` 行**每条分支都带同样的字段**:`origin=+0.90s|none reason=… samples=N active=… hits=N held=N`;
- **口径不变**:1.7.23 与 1.7.22 的 `ActiveSeconds` 是同一条轴(游戏自己的战斗开始);变的只是**它现在真的被应用**。
  引用 1.7.23 之前的文件时,先看那一场的 `[CLOCK]` 行:`origin=none reason=events` 表示**那场仍是旧原点**。

##### R92(插件 1.7.42):加算归属的**行级改写**缺陷 —— 授予条目**按运行时键拆行**,`method` 升 `log-share/2`

用户指定按 `DpsMeter-0.9.0-r2\加算归属缺陷-修复方案.md` 的 RC-1 修。**症状**:同一持有者名下**多个运行时键**的攻击力加算授予条目被合并成**一行**,`Output/ContributionSession.cs` 的 `ResolveGrantedAtkAdd` 又把整行的 `ByUnit` 改写成 `Policy/AtkAddGrantPolicy.Match` 找到的那个单位 ⇒ 只有第一个键被具名,同一持有者的其余键答不上来(用户在 F5 上看到「贡献更高的角色总输出反而低」的机制之一)。**改动**(`Model/AtkAddFold.cs`):授予型条目各按「持有者名 + `\u0001G` + 运行时键」成一行(每行只回答一个键);未被声明为授予的条目仍按**持有者**合并,与 1.7.41 及更早逐字一致;判定规则 `Policy/AtkAddGrantPolicy.Match` 一字未改。

读本文档时必须知道的三条契约影响:①`contribution.method` 由 `log-share/1` 升为 **`log-share/2`** —— 拆行改变 `M = ∏f`,同一击上各角色的份额会小幅移动 ⇒ **1.7.42 的导出与 1.7.41 及更早的导出不可直接比较**(`contrib/compare.py` 按 `method` 判可比;§3.5 的 JSON 样例仍按 1.7.41 写);②`calc.atkAdd[].origin` 对**授予行**追加 `|` + 该行的键签名(`DeclKeys`,形如 `Actual|100|0|CurrentDefense`),非授予行的 `origin` 逐字未动 —— `Output/Contribution.cs` 的 `AbilityIdOf`/`GrantKeyOf` 只认 `text#`/`talent#`/`given#` 前缀,对 `atkadd#…` 一律不命中,故归因阶梯不受影响;③根 `atkAdd` 新增两个**只统计、不改数值**的计数器(1.7.42 起写入):`grantFellBackToHolder`(`Match` 找不到唯一声明者、回退持有者名的授予行数;`ResolveGrantedAtkAdd` 每次会话**赋值**而非累加,故幂等)与 `selfBecauseRefUnmodelled`(引用类型未被 `Policy/AtkAddDeclarePolicy.RefTypeModelled` 建模、因而判为 self 的条目数,如 `ExistenceTime`)。1.7.41 及更早的导出没有这两项,`check_export_schema.py` 只在它们出现时才校验(两条上界 = `atkAdd.emitted` / `atkAdd.selfValues`)。

**`contribution` 仍 `schemaVersion 1.2`、`takenBreakdown` 仍 1.1,已有键名与字段类型一字未动。**

##### R84(插件 1.7.34):`takenBreakdown` 的**显示层**再改一处 —— F3 页从「每个受害单位连着自己的六张子表一路印下去」变成**一页一个角色**:表格上方新增一行(名字多则多行)**角色列表**,每个我方受害角色一段文字、鼠标可点,选中的带 `▶`(每行 5 个),表格只印被选中的那一个角色的六张子表;页面自己的求和行由 `合计` 改名 `全队合计`。**本字典的任何键名、类型与口径都不受影响**:`takenBreakdown` 仍 1.1、`contribution` 仍 1.2,键名与数值一字未动(变化只在**面板的排版与交互**:哪一块被印出来、印在哪一行、点哪段文字切换)。

##### R83(插件 1.7.33):`takenBreakdown` 的**显示层**再改两处 —— 两个占比列各加宽一格(7→8),桶子表金额列名 `金额` → `伤害`。原因:`DisplayFormat.Pct` 把 `100.00%` 印成恰好 7 个显示列,而 `DisplayFormat.PadL` 对已经填满的格子一格都不补(`src/Ui/DisplayFormat.cs:166-170`),所以 7 宽的占比列会把击数 `2` 与 `100.00%` 渲染成 `2100.00%`;`金额` 则是货币词,而这一格是受害单位 nominal 里落在该桶的**伤害量**。**本字典的任何键名、类型与口径都不受影响**:`takenBreakdown` 仍 1.1、`contribution` 仍 1.2,键名与数值一字未动(唯一变化是**面板列头文本**与两列的显示宽度,导出节里的字符串与数值未动)。

##### R82(插件 1.7.32):只改**输入通路** —— 面板上已经印出来的快捷键条目(F3 页 `F3返回`/`Shift+F3 只看前衛`/`Home`/`End 首尾`、F5 页 `F5返回`、图表页 `F10列表`/`F12累计/每秒`、时间表 `F4 返回`、F6 页 `←`/`→ 翻页(20秒/页)`/`F7 筛选目标`/`F11/F12 换角色`/`F6返回`、名单页 `F8 显隐 F9 重置 F10 图表 F6 明细 F5 贡献 F3 受击来源 F4 时间表`)现在也能用鼠标点(用户报 F3 与其他程序冲突,拍板「F3 保持不动,只加鼠标点击」)。实现 = `src/Ui/HotkeyBarText.cs`(`HotkeyAction` **按键命名**、`HotkeySeg{Text,Action}`、`Line()` 逐字重现改动前的字符串) + `Ui/OverlayUGUI.cs` 把 `CheckKeys()` 的动作体抽成 11 个 `Act*` 方法供点击调用。**本字典的任何键名、类型与口径都不受影响**:段自述仍 `takenBreakdown` 1.1、`contribution` 仍 1.2,键名与数值一字未动;键盘行为与页面文案逐字未改。

##### R81(插件 1.7.31):`takenBreakdown` 的**显示层**只改配色 —— F3 页六个子表标签行各带一个 `TakenBlock` 段落标签并各用一种鲜艳颜色;段自述仍 `schemaVersion 1.1`、`contribution` 仍 1.2,键名与数值一字未动

##### R80(插件 1.7.30):`takenBreakdown` 升到 `schemaVersion 1.1`,受击来源不再折叠,并修掉一个把导出写坏的真缺陷

R79 的段形状有两个缺陷(看不全、活不过战斗),这一轮修掉;过程中还发现并修掉一个**让 1.7.29 的导出整体不可解析**的真缺陷。

* **段自述版本 `1.0` → `1.1`**:唯一的差别是**维度不再有桶上限**(R79 每维每单位 64 桶、超出折叠成一条)。除版本号外,段级键、`actors[]` 键、桶键与单位一字未动 ⇒ 按 1.0 写的读取器读 1.1 仍得到同样字段,但**不许再假设某一维已经完整** —— 它现在确实完整。
* **不再折叠**:`TakenBreakdownPolicy.MaxBuckets` / `FoldedKey` / `Fold(...)` 已删除;导出里的桶键随之不再需要「折叠行落盘成 `0`」这条特例(`key` 现在总是该维度的真实取值,`0` 恢复为字面值 0)。页面同步删除三个上限(最多 12 个受害单位、每行最多 3 个 part、每单位至多 5 条维度行):一个受害单位的一个维度就是一张子表 —— `TakenColumns.BSubHeader` 报该维度桶数、`BHeader` 列头、**每桶一行**、`BTotal("合计", …)` 收尾(该子表合计恒等于该单位的 `nominal`)。列宽 `BLineWidth = 76`(≤ 94 宽版面)。
* **索引**:`Build` 为每个受害单位建一个 `BucketIndex`(Source/HitType/Attacker/Effect 四个 `Dictionary<int,int>` + Status 的 `Dictionary<string,int>`),命中经字典定位原桶 —— 无上限后线性扫描是 O(hits × buckets),实测某场 `其他攻击者(252)` 已给出量级。
* **页面能看上一场**:`src/Output/TakenSession.cs` 的 `Get()` 原以 `Aggregator.Session` 为唯一入口,而 `EndSession` 与 teardown 都会把它置 null ⇒ 战斗一结束页面就空。现在与贡献表同一规则:`Aggregator.Session` 活着就用它,否则用 `Aggregator.History[0].Session`(**最近一场已结束战斗**;`BattleSummary.Session` 就是导出写过的那同一个对象,finalize 只清 `ActorStats.Source` 原生引用)。已结束战斗的事件表不再增长,故 1 s 节流只对进行中的战斗有意义(`TakenCachePolicy.IsStale` 新增 `live` 参数,非 live 传 `double.MaxValue`)。
* **发现并修掉的真缺陷(1.7.29 写出的导出不是合法 JSON)**:R79 的 `TakenSession.cs` 有六处把 `JsonText.Str(...)` 直接拼进对象,而 `Str` **只转义、不加首尾引号**(全仓 101 处调用里只有这六处忘了自己写引号)⇒ 1.7.29 写出的每个 `takenBreakdown` 段都是 `"name":T.O.W.E.R.typeR` 这种**非法 JSON**,任何解析器都读不了(页面读的是内存模型,所以看不出)。**冻结验收语料 `batch_inputs\rf0` 的 35 份全部早于 R79、不含这一段**,因此 R79 的全部闸门对它是盲的;线上语料 schema 检查抓到。现在六处显式加引号,并新增 `tests/BehaviorTests/Cases.TakenExport.cs` —— 它**用 `System.Text.Json` 把 `AppendJson` 的字节解析回来**(为此 `src/Output/TakenSession.cs` 进入行为套件的编译集)。
* **Home/End**:滚动新增 Home(跳到顶)/ End(跳到尾);F3 进入/返回与 `Shift+F3`(只看前衛)不变。
* **未做(引用注意)**:不改任何已发布数值与键名(`contribution.schemaVersion` 仍 **1.2**,历史导出一字未动);不做 `←/→` 回看更早场次;不做跨进程落盘(已导出的 `takenBreakdown` 段就是落盘形态);不做行虚拟化(文本池按需增长、从不收缩,长战斗只是多占内存)。

##### R79(插件 1.7.29):顶层新段 `takenBreakdown` —— 每个单位挨的伤害分别来自谁/什么

这一段回答的问题与 `contribution` 段不同:那段算「谁打出了多少」,这段算「谁挨了多少、由谁造成、算在哪一类里」。它是只读投影,**没有新增任何 Harmony 钩子**;除「站位」外没有新的运行期读取。

* **口径(段内自述,引用时不许脱离)**:`method = "by-event/1"`(数据源是 `Session.Events` 里 `Type="dmg"` 的事件);`basis = "nominal"` —— 金额是**游戏自己记账的那一份**(事件 `Nominal`,游戏入参 `CharacterStatistics.TakenDamage`),不是本插件发布的 `Amount`;`taken` = Σ 事件 `Amount`(本插件已发布的量),`residual = nominal − taken` —— 按 R78 的用词是**超出剩余耐久,不是被吸收**(`src/Hooks/BattleObjectHooks.cs` 在超量命中上发布的 `Amount` 是**溢出量**)。
* **段级键**:`schemaVersion`(段自己的版本,初值 `"1.0"`;与 `contribution.schemaVersion` 无关)、`method`、`basis`、`hits`、`nominal`、`taken`、`residual`、`friendly`/`friendlyHits`(同队自伤)、`unknown`/`unknownHits`(攻击者解析不出来)、`actors[]`。
* **`actors[]`(每个受害单位一行,按 `nominal` 降序、同额按 `key` 升序)**:`key`(本场会话键)、`name`、`team`、`ally`、`position`(**0 未读出 / 1 前衛 / 2 後衛**;**在该单位首次受击时快照一次** —— 游戏会在战斗中移动单位,晚读会把早先的命中全部重新贴标签;`0` 表示当时活对象已不在)、`positionLabel`(中文标签,导出附带)、`hits`、`nominal`、`taken`、`residual`、`friendly`/`friendlyHits`、`unknown`/`unknownHits`,以及五个维度数组 `bySource`/`byHitType`/`byAttacker`/`byEffect`/`byStatus`。
* **维度数组元素**(`byStatus` 除外):`key`(该维度的取值;**折叠行落盘成 `0`**)、`name`(`byAttacker` 是**事件记的**攻击者显示名)、`amount`、`hits`、`quality`(`""` = 该桶全部命中的标签都来自权威记录,否则形如 `"近似 a/h"` —— 与 `hitDetail.match` 同一条规矩:尽力而为的标签不许读成实测)。`byStatus[]` 元素:`status`、`applier`(**游戏记的**付与者 —— DoT 时它未必等于这次命中的攻击者)、`amount`、`hits`。
* **恒等式(行为用例与导出守卫双重钉住)**:`nominal == taken + residual`(逐单位与段级);`nominal == ΣbySource == ΣbyHitType == ΣbyEffect`(每个维度各自完整划分同一笔 `nominal`);`nominal == ΣbyAttacker + friendly + unknown`(**同队自伤与攻击者不明是两条独立通道,不混进任何单位桶**);`Σactors[].nominal == 段级 nominal`(守卫按 2.0 绝对容差核对)。
* **标签复用**:`bySource`/`byHitType` 与页面标签都走策略层唯一实现 `src/Policy/DamageSourceLabelPolicy.cs`(`Source`/`IsHealSource`/`HitType`);`src/Composition/CompositionProbe.Text.cs` 的三个方法已改为委派它(字符串逐字未变)。
* **桶上限与折叠**:`TakenBreakdownPolicy.MaxBuckets = 64`,超出折叠成一条(名字形如 `其他来源(4 项/4 击)`);**折叠发生在排序之前**,所以重尾的折叠行会出现在最前。
* **页面**:F3 = 「受击来源拆分」(已在页内按 `Shift+F3` 切换「只看前衛」)。行宽 80 列(`src/Ui/TakenColumns.cs` 的 `T1LineWidth`);受害单位最多列 `TakenPageText.ShownVictims = 12` 个;每单位至多五条维度行、每行最多 3 个 part(其余折成 `其余N项`);口径行逐字写着 `超出剩余耐久 = 前者-后者,不是被吸收`。**不加 `Debug/TakenProbe` 开关**(导出段已含同样且更全的数字,新增键要动配置契约)。
* **未做(引用注意)**:`src/Hooks/BattleObjectHooks.cs:51` 一字未改 ⇒ **已发布的承伤数值在超量命中上仍记的是溢出量**;修订要先定「落地记 0 / 记 `nominal − res` / 记 `nominal`」。F6 逐条行**不含**受击拆分(只有单位汇总)。

##### R78(插件 1.7.28):`实际伤害` 与 `被吸收/无效化` 两个词各自印的是哪个量 —— 正名,不改任何数

R76 已证 `BattleObject.Damage` 的返回值是**溢出量**(`res == max(0, nominal − lifeBefore)`,798/798),但插件面板上的两个词一直印着别的量。实测那一场(quest 411001)四条记录:

| 事件 | `nominal`(游戏入参;游戏自己的账本与 UI 都用它) | `res`(返回值) | 旧面板印的词 |
|---|---|---|---|
| t=22.33s 第 1 条 | 397,575 | 0 | `实际伤害 397575`(= `__0` = 游戏口径,恰好对)、无被吸收行 |
| t=22.33s 第 2/3/4 条 | 596,363 | 96,363 | `实际伤害 96363`(= **溢出量**)、`被吸收/无效化 500000`(= `nominal − res` = **目标剩余耐久**) |

Boss 身上飘出的数字是 **596,363**,`96,363` 从未出现 ⇒ 两个词印反了。`596363 / 397575 = 1.5000006` 说明那三条是**会心 ×1.5**;旧代码 `if (absorbed > 0) … else if (theory > 0) …` 让溢出命中行**只**印被吸收、不印 `剩余倍率`,于是会心残差只剩 `96363/397575 = ×0.242` 这种假异常倍率。

* **A 正名**(零数值移动):普通命中(`absorbed <= 0`)印 `· 游戏口径 N`;溢出命中印
  `· 超出剩余耐久(溢出) A · 目标剩余耐久 B(= 游戏口径 N − 超出剩余耐久 A;非吸收;是否落地看命中前后 Life,本行不断言)`。
  `被吸收/无效化` 从 F6 逐条行、汇总行、战末行与运行日志撤下;日志关键词 `[ABSORB]` → `[OVERFLOW]`。
* **B 解除互斥 + 残差改用游戏口径**:两个后缀互不排斥,残差**分子**从 `finalDamage` 换成 `nominal`(= `finalDamage + absorbed`)
  ⇒ 同一行上 `×1.500` 与「超出剩余耐久 96363」并排可见。
* **仅日志侧 D**:关键判定(`IsKeyVerdict`)之后新增一行 `[ABSPROBE] note`,把判定翻成中文(例:
  `verdict=oversizedPool ⇒ 耐久未变化(lifeDrop=0),无落地可观测;96363 是超出剩余耐久的溢出量,500000 只是(游戏口径 − 溢出)的模型值,非吸收。`)。
* **引用注意**:导出字段与数值**一个都没改**(`contribution.schemaVersion` 仍 **1.2**,143 份历史导出一字未改);
  `events[].amount`/`calc.applied` 仍是返回值(溢出量),`totals.absorbed`/`reconcile.absorbed(Amount)`/`actors[].absorbed` 仍是 `nominal − res`(目标剩余耐久),
  `calc.residual` 与 `forensics` 分桶仍按旧基数(改的只是面板文本的分子)。
  **已发布的承伤数值在超量命中上仍记的是溢出量** —— C 档(改 `src/Hooks/BattleObjectHooks.cs:51`)未做,改它需先定口径:落地记 0 / `nominal − res` / `nominal`;
  面板侧显示目标耐久变化需要新增跨层通道,同样未做。

##### R77(插件 1.7.27):`[ABSPROBE] sum` 的**读数自相矛盾** —— `ovz=` 的次数与金额本来就不是同一个族群

R76 首验(2026-10-07,quest 411001,120 s / Lose)打出这样一行:

```
[ABSPROBE] sum calls=5489 ovz=0/6500000/2358285 pool=13 partial=0 …
```

「0 次超量」配「650 万落地」不可能同时为真。原因:R76 的 `ovz=<次数>/<落地>/<溢出>` 里,**金额**对所有 `o.IsOversized()` 累加(四个族群都算),**次数**只对 `case AbsorbVerdict.Oversized`(生命佐证成立的整击落地)计数 ⇒ 次数与金额分属两个族群。本场的真相是 `ovz` 族群 0 条、`pool` 族群 13 条(固定池 `ショゴス`),那三个金额是这 13 条的。

* 现在 `ovz=<次数>/<落地>/<溢出>` 的**次数与金额同族群**(生命佐证成立的那一族);
* 新增 `ovzAll=<次数>/<落地>/<溢出>` = **全部** `Oversized*` 族群,用**独立计数器**累加,因此恒等于 `ovz + ovzPool + ovzPartial + ovzUnread`(恒等式由用例守着);
* 顶层 `pool=` / `partial=` 改名 `ovzPool=` / `ovzPartial=`,与 `carrier(...pool...)`(载体读数)不再同名;
* 新增 `none=`(全部落空判定的次数)与 `full=`(**只**认量测到 `lifeDrop == nominal` 的整击落地 —— `None` 有四条到达路径,只有那一条是量测);
* 于是 **14 个判定计数之和恒等于 `calls`**(新增用例),过去 `None` 只能靠减法推(本场 5489 − 5470 = 19)。
* **引用注意**:变的只有**日志行的形状与可读性**;导出字段、`schemaVersion`(1.2)、判定层、记账口径**一字未动**。按 1.7.26 及更早的行抄过 `ovz=` 第一个数字的,请记住它是**生命佐证成立**那一族的次数,而它后面两个金额是**全族群**的;`full=` 的实机值本轮**尚未取到**(那 19 条 `None` 没有一条进过日志),需重跑一场。

##### R76(插件 1.7.26):`被吸收/无效化` **不是吸收** —— 它是目标的剩余 Life(`入耐久` 与它互换)

R75b 的两场实机(quest 9999 + quest 411001)定出了一条定律,复核 800 条探针读数里 **798 条可读的全部成立、0 违例**:

```
res == max(0, nominal - lifeBefore)          # res = BattleObject.Damage 的返回值(__result)
```

也就是说 `__result` 是**溢出量**(超出目标当前 `Life` 的那部分),`Life` 实际掉的是 `min(nominal, Life)`。由此:

* 短字段口径:`入耐久`(导出 `events[].amount` / `calc.applied`)= `res` = **溢出量**;
  `被吸收/无效化`(`totals.absorbed`、`reconcile.absorbed(Amount)`、`events[].calc.absorbed`、`actors[].absorbed`、
  `[ABSORB]` 行)= `nominal − res` = **真正落地的量**(等于命中发生时目标的剩余 `Life`)。
  ⇒ **在"超量命中"(`res > 0`)上这两列是互换的**;`res == 0` 的命中(绝大多数)两列本来就对。
* 老板(`ショゴス`)侧:`Life` 恒为 **500,000** 且 `inv=1`(无敌族标志至少一个为真),因此每次超过 50 万的命中都得到
  「被吸收 500000」—— 那是**那个池子的值**,不是吸收能力;boss 天赋只有 `1002 ModeChange` + `6 攻击力/150/-1`。
* 量化:本轮 21 条超量命中(玩家 10 + boss 11);历史 48 份导出 408 条(反推 `lifeBefore` = 500000×406 + 2821 + 19010)。
  单次最大差 269,104。
* **引用注意**:导出字段本身**一个都没改**(schemaVersion 仍 1.2),R76 只加了**运行日志**里的 `[ABSPROBE]` 判定
  (`diff=` / `landed=` / `overflow=` / `key=`)与 `[ABSPROBE] sum` 的桶。修订已发布数值**不在 R76 范围内**。

##### R75(插件 1.7.25):「被吸收/无效化」的**载体**仍未命名 —— 本轮把它变成**可测**

`被吸收/无效化` 自 1.5.5 起就是 `nominal − damage`(游戏口径 − 入耐久)的**别名**,不是游戏文案:产地是
`src/Aggregator.Stats.cs` 的 `int absorbed = nominal - damage;` 与 `[ABSORB]` 行、战末 `>>> 被吸收/无效化`;
显示层在 `src/Composition/CompositionProbe.Chain.cs`;`totals.absorbed`、`dealtWithAbsorbed`、`reconcile.absorbed/absorbedAmount`、
`events[].nominal`、`events[].calc.absorbed`、`actors[].absorbed` 全部由它派生。**同名的第二样东西(无关)**:
`src/Composition/CompositionProbe.Text.cs` 里 `case 11: return "吸收";` 是游戏 `DamageSource` 枚举第 11 项的中文直译,
而实测那一场 5,501 条事件里 `source=11` **一次都没出现**。

**本轮结论(实测)**:46 份 `battle_411001_2026*.json` 共 **397 条**被吸收记录,**395 条差额恰好 500,000**,
受害方**全是 `ショゴス`**,攻击者跨四个角色(エヴァラス・フラウ / ネーフェ＝ジアー / メアリー / [賢導]トレイラ)
⇒ 恒定值属**受害方侧**;另 2 条是**友方受击**的不规则值(2,821 / 19,010),形状与 boss 侧不同。载体**仍然找不到**:
`masterdata/*.json` 里没有任何字段/行/值等于 500,000,boss 的运行时天赋只有 `1002 ModeChange` + `6 攻击力/150/-1`,
`timeline` 488 行对受害的三个战斗对象(key 58/106/178)**零行** ⇒ **待验证**,不再用「护盾」命名。

新增 `[ABSPROBE]` 诊断行(**只进运行日志,不进导出**):`calls=` / `withheld=` / `sum=` / `masked=` /
`lifeMismatch=` / `verdict(barrier/pool/unknown/takeover/fixed/invincible/unreadable)=` /
`seen(barrierDmg/addBarrier/takeover/fixed)=` / `active=` / `unreadable=` / `first(nom/res/life/bar)=` / `rows=` / `dropped=`。

**引用注意**:`totals.absorbed` 等字段的口径**未变**;`masked=` 揭示的是现有口径的**盲区** ——
`src/Hooks/BattleObjectHooks.cs` 的 `(__result > 0) ? __result : __0` 会把**整击被吸收**(`__result <= 0`)记成**满额伤害**,
所以现有 taken 合计对这类命中**可能偏大**;本轮**只测不改**(改它会移动每一个已发布的承伤合计)。

##### R74(插件 1.7.24):校准仪的**读数单位** —— 1.7.22/1.7.23 的原点修正**一次都没生效**

R71 算对了 0.90 s、R72 把「何时决定」也改对了,但**测量仪一次也没返回过数据**:

- 校准读的是 `Skill.FirstCoolTime`,它是 `Skill.CoolTime` 的**同级属性 = 秒**(插件自己用
  `Skill.CoolTimeFrame / Skill.CoolTime` = 240/8 = 30 得到「每游戏秒 30 单位」),却被当成**单位**去和
  `WaitCountFrame`(=150 之类)比较 ⇒ `waitFrames > firstCoolFrames` 把**每个槽、每一帧**都拒掉 ⇒
  `samples` 恒 0 ⇒ 原点永不 decided ⇒ `[CLOCK] origin=none` 是每一场的**必然**。
- **口径后果(引用文件时必须先看这一行)**:凡 `[CLOCK] origin=none` 的场次(实测 1.7.22 与 1.7.23 **每一场**都是),
  其绝对时刻**仍旧是旧原点**(比游戏自己的初动/冷却/屏幕倒计时早约 0.9 s);相对量(份额、DPS、间隔)不受影响。
- R74 改读**单位制**的 `Skill.m_data.m_firstCoolTimeFrame`(字段在**主数据**类上;`Skill` 本身没有这个名字 ——
  R73 的「挂在 `Skill` 上」被编译器以 CS1061 纠正),秒值 `FirstCoolTime × unitsPerGameSecond` 只作**记录在案的退路**
  (`FirstCoolFrames(..., out usedFallback)`),因为「用哪条路」必须能被分辨。
- 新增诊断(**不是导出契约**,只是可诊断性):
  - `[CLOCK] calib attempts=… party=… slots=… usable=… via(field/fallback)=…/… first(sec/frame/wait)=…/…/…
    rejected(noFirst/wait/units/window/range)=…/…/…/…/…`
    —— 决定帧**必然**过不了窗口条款,所以旧的 `samples=0` 在 `window` 路径上天然为 0,「没槽能回答」与「窗口先关」
    长得一模一样(这正是 R71/R72 两轮说不清原因的地方);
  - `[AUTOSK] chg` 行新增 `first=`(秒属性)与 `firstFrame=`(单位字段);**读不到打印 `?...` 而不是 0**
    (「读不到」和「读到 0」必须是两个答案)。
- **证据包新增 `skill_timeline.txt`**:技能时间线(与 F4 页面、战末 `[SKILLTL]` 行**同一批字符串**),在上一步列入
  `manifest.json` 并校验 ⇒ **旧包没有它、新包有**;探针关掉时不生成该文件(manifest 的 `notes` 说明这一点),所以
  「文件缺席」不能被读成「没有发动」。导出契约(`contribution.schemaVersion`)与 `battle.json` 的形状**都没变**。
- **仍未定案**:`m_firstCoolTimeFrame` 是初始/目标值还是实时剩余值(本轮不写死 —— 实时剩余会让算出的 lag ≈ −active
  被既有边界拒),以及实机确认(需要一场新战斗的 `[CLOCK] origin=+0.9Xs` + `calib … usable=N via(field/fallback)=N/0`)。

