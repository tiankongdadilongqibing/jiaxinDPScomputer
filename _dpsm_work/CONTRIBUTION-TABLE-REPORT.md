# 贡献表完整报告

> 目的:以后任何一次战斗数据分析,都从这份文档出发。它把「贡献表」的**每一种产出面、每一步计算、每一个字段、每一条恒等式、每一处已知失效边界**写清楚,并把每句话的证据等级标出来。
>
> 证据等级:【实测】= 导出数据/运行日志/代码可直接证实;【离线重放】= 用 exports 复算得出;【推断】= 由代码读出的模型意图/假设。
>
> 版本绑定:插件 **1.7.10**(DpsMeter.dll 386,560 B,SHA256 前缀 `BF2F174A`);本报告的修复前基线是 **1.7.6**,1.7.7 的列宽修法、1.7.8 的五个任务、1.7.9 的两处修正见 §9.6/§9.8,1.7.10 的闸门与诊断修正见 §9.9。
> **1.7.7 已上线**:§4.1 的列宽修法已实施,§9.1-6 已闭合(离线守卫 13 份/441 行 0 违规;`--selftest` 用 1.7.6 语义反证 164 处违规)。
>
> **1.7.8 已上线**(386,048 B,SHA256 前缀 `0B339836`):按 `CONTRIBUTION-REVIEW-NEXT-STEPS.md` 分派五个任务 ——
> **P0-A** 验证闸门状态机/退出码、**P0-B** 数学字段与覆盖率(§9.1-2 → `totalDamage = analyzableDealt` + `damageLedger`),
> **P0-C** 配对影响量化(§9.1-5 结案)、**P0-D** 任务适用性(26 份时 full 10 / partial 9 / not_comparable 7;29 份重跑 = **full 12 / partial 9 / not_comparable 8**,新三场被分类器吸收、无新类别)、
> **P1-A** atkadd self 改 actor key、**P2-A** 上一场缓存(§9.3 两条已修)。
> **本报告也撤回了两条自己的错误发现**:§9.7(`attrMult` 被当成漏折)与 §9.1-5(域外配对被当成进归属)。两条的根因相同 —— **没有先确认定义域**。
>
> **现状补充(2026-11-26 R116, 1.7.64 上线)**:线上 DLL = `66264B694720C6DD4E8EE76A703E672F12BA3EF2D77E6946E1D72F3182736F89`(619,520 B;替换前 = `E9FDD125167E9466E95040D472831C901CEA60C80D6B68002A41428EC50FD9A6`,619,008 B,备份 `_dpsm_work/deploy-backup/pre-r116-E9FDD125`)。**版本号 1.7.63 → 1.7.64**。①`overflowCensus` 升 `schemaVersion 1.1` / `published-vs-landed/2`(新增 `legacyPublished` 与 `lifeHealed`),`OverlayUGUI` 战末/缩放重绘图表,`giveTalentRaw` 新增 `shareTrackedScans`/`shareFallbackScans`;②`check_export_schema.py` 补全全部 1.7.63/1.7.64 守卫(`--selftest` **134**),`battle_model.py` 新增 `--backtest`,`n0_acceptance.py` 接入 `battle_digest`/`battle_model`/`deploy` 自检(**47 条命令 / 79 条检查**)。**R114 口径注意**:自 1.7.63 起 `totals.dealt` 为落地伤害(比游戏战报小一个溢出总量),游戏战报口径请读 `totals.dealtWithAbsorbed`;`contribution` 仍 **1.2**、§2/§3 恒等式不变。用例 **1913→1920**、变异 **351→354**;**语料 986 份**(411001×31 / 9999×303 / 其余 652)。
> **现状补充(2026-11-25 R115b, 1.7.63 技能组与敌方技能轴补齐)**:线上 DLL = `E9FDD125167E9466E95040D472831C901CEA60C80D6B68002A41428EC50FD9A6`(619,008 B;替换前 = `8974C1D7E05A7FF47413F7F39D579CAE1FA163867920073D2161AA677D04FB8C`,615,424 B,备份 `_dpsm_work/deploy-backup/pre-r115b-8974C1D7`)。**版本号仍 1.7.63**:纯增量补齐 `actors[].profile.skills[]` 与 `skillTimeline.enemyRows[]` 及 `_dpsm_work/battle_digest.py` §7/§7.5 视图,并优化 `_dpsm_work/deploy.py` 为 Win32 Toolhelp32 直调;`contribution` 仍 **1.2**、§2/§3 恒等式一字未动。用例 **1909→1913**、变异 **349→351**;**语料 960 份**(411001×31 / 9999×279 / 其余 650)。
> **现状补充(2026-11-25 R115, 1.7.63 上线)**:线上 DLL = `8974C1D7E05A7FF47413F7F39D579CAE1FA163867920073D2161AA677D04FB8C`(615,424 B;替换前 = `DEA8E93442D13788F86235DAE87E001520EB995623A06B4608A08A1A9C56485A`,599,552 B,备份 `_dpsm_work/deploy-backup/pre-r115-DEA8E934`)。**版本号 1.7.62 → 1.7.63**。①R112 遗留已闭环:离线 `contrib/crosscheck.py`/`report_json.py`/`comparison_eligibility.py` 按版本(≥1.7.42)对齐 `log-share/2`,1.7.62 实机导出交叉校验 0 mismatch;②R113(异 `gi` 重复赋予去重)与 R114(溢出改记 `nominal - overflow`)已按 70 份 1.7.62 导出确证落地;③P1+P2 新增手动 `_dpsm_work/battle_digest.py` 与增量 `actors[].survival`/`profile` 及 5 张主表。`contribution` 仍 **1.2**、§2/§3 恒等式不变。用例 **1891→1909**、变异 **343→349**;**语料 959 份**(411001×31 / 9999×278 / 其余 650)。
> **现状补充(2026-11-16 R113+R114,探针轮)**:线上 DLL = `DEA8E93442D13788F86235DAE87E001520EB995623A06B4608A08A1A9C56485A`(599,552 B;替换前 = `D0546FEF0393EF2C66EE9BD473199992F640EE60CD12F620B611CBD96713E802`,593,408 B,备份 `_dpsm_work/deploy-backup/pre-r113-D0546FEF`)。**版本号 1.7.61 → 1.7.62**。**用户 11-16 的两条反馈都落在本报告的「倍率/口径」两节,但本轮只加只读探针、不改任何已发布数值**:①竞技场减伤 50% 被折两次 ⇒ 1,852 条命中残差恰 2.000(去掉一份后 832 条回到 1.000)—— 探针给 `calc.fold[]` 的 given 步带 `gi`/`cond`/`tptr`/`tdptr`、`giveTalentRaw` 条目带 `tptr`/`tdptr`、新根键 `givenCopies`;②溢出命中的「伤害」是 `BattleObject.Damage` 的返回值 = 溢出量(实测 ショゴス nominal 576,015 / 发布 76,015 / Life 前 500,000),`dealt` 因此比游戏口径少 13,500,000 —— 探针给新段 `overflowCensus`(`schemaVersion` 1.0 / `published-vs-landed/1`)把 published/nominal/landed 三口径之和与 Life 佐证写进文件。`contribution` 仍 **1.2**;§2/§3 的字段与恒等式**不受影响**。用例 **1875→1891**、变异 **339→343**、schema `--selftest` **116→119**;**语料 889 份**(411001×25 / 9999×214 / 其余 650);下一步由用户下一场决定口径,再改记账。
> **现状补充(2026-11-01 R111)**:线上 DLL = `D0546FEF0393EF2C66EE9BD473199992F640EE60CD12F620B611CBD96713E802`(593,408 B;替换前 = `436A573DBE77EDB4ECA39899A10DFF76B2BC29640672115EDC1F40E6BBC9B1A1`,590,848 B,备份 `_dpsm_work/deploy-backup/pre-r111-436A573D`)。**版本号 1.7.60 → 1.7.61**。**用户需求(11-01 11:21)**:「1. 导出里加一个 skillTimeline section,我去打一场;2. 当前是否能获取我方每一位参与战斗角色的技能效果的完整描述?」。**交付**:新增导出段 `skillTimeline`(`src/Output/SkillTimelineWriter.cs`;段自述 `schemaVersion` **1.0** / `method` **skill-activation/1**)。`rows[]` 每个(单位, 技能, 类型)一行:`t[]` = **保留**的发动时刻(战斗钟秒,两位小数)、`merged` = 距上一次不足「该技能自身冷却」而被并进同一行的次数(**从不静默丢弃**)、`tries` = **没执行**的调用数(无时刻,不落 `t`;R69 口径)、`cool`/`n`/`events`/`cells`/`med`/`ch[]` 与 F4 页同义,`desc` = 游戏自己的 `Skill.Description` 文本 —— **主数据表里没有奥义/特殊文本,只有发动那一刻读得到**,这就是第 2 问的答案(换行折成一行、按 `DescChars` 截断)。`attemptRows[]` 只带 `unit`/`skill`/`kind`/`type`/`count`(试触发没有时刻);段头另带 `cmd`/`skl`/`tries`/`foreign`/`dropped`/`droppedAttemptRows`/`clockShift` 七个计数,所以「一行都没有」与「功能没开 / 钩子没命中」不会长成一个样子。**与 F4 页同一计算**:行来自 `SkillTimelineProbe.Groups()`,它调的就是页面用的 `SkillTimelinePolicy.Group` + `ApplyAttempts`,文件与屏幕不会各说一套。**audit only**:`taken`/`contribution`/`takenBreakdown` 与全部已发布数值一字未动。**守卫**:`check_export_schema.py` 自 1.7.61 起**要求**该段并校验字段类型、计数非负与 `desc` 截断长度,`--selftest` **116/116**。用例 **1852→1875**(**143 组**)、变异 **333→339**(6 条 `skilltimeline-*` 全部红在具名用例);构建 0 警告 0 错误;验收 `acceptance_r111` = **44 条命令 / 76 条检查 / 0 项不一致**(唯一非零 = 既有的 `crosscheck(batch)` exit 1,具名允许);**顺带修好 R106 清库后遗留的 7 项自检夹具** —— `v150_validate` / `contrib/compare` / `decision_report` / `comparison_eligibility` / `pairtrusted_impact` / `contrib.tests.test_gate` / `check_p2a…` 的自检夹具仍指向已被删除的 2026-10-04 活导出(acceptance_r101 之后没人跑过全量验收),现统一回落到冻结快照 `_dpsm_work/batch_inputs/rf0`;`check_given_fold_coupling.py` 的「`ctx.Add("vic","given",…)` 恰好一次」与 R102 的第二条登记(1060 代偿)冲突,已改为「**每条登记各自在自己的 `if (applyToChain)` 门内、且紧跟着自己的乘法**」(`--selftest` 9/9);`negative_control.py` 的 `shield-grant-rows-hidden` 因 R105 改了行形态而 find 0 次,已改成当前行文本并单独复跑转红。崩溃 `.bak`(1.0.48 / 1.0.49)哈希未变(`2E1819F2…` / `F7FF1EB8…`)。活语料 `exports\` **738 份**(411001×22 / 9999×78 / 其余 638;1.7.61×2 / 1.7.60×616 / 1.7.59×22 / 1.7.58×97 / 1.7.57×1)。**命名注意**:本段的源码与守卫注释把这一轮标成 `R101 (1.7.61)`,与已提交的 **R101(1.7.53 / PairTrusted)** 同名但不同轮 —— 以版本号 **1.7.61** 为准。**实机已验证(2026-11-01 22:45–22:50 两场,1.7.61)**:`battle_411001_20261101_224707…-002`(120.00 s)写出 `rows 14 / attemptRows 5`,段头 `cmd=46 / skl=22 / tries=17 / foreign=0 / dropped=0 / clockShift=1.13`,且**计数自洽**:`cmd = Σn(43) + Σmerged(3)`、`skl = Σn(22)`、`tries = Σtries = ΣattemptRows.count(17)`;14 行 `desc` **全部非空**(44–158 字,`DescChars=160` 未截断);我方 10 个单位 7 个有行,另 3 个是召唤/非 Character(`紫の幽霊` / `大いなる クトゥルフ` / `邪悪なる死のカラス`,与 R99a 的「读不到」同一类);另一场 `battle_9999_20261101_224508…-001`(1.97 s)**`rows=0` 但 `foreign=35`** —— 「没有行」与「功能没开」在段头计数上是分得开的。两份导出 `check_export_schema.py` 均 **problems=0**;411001 那场的证据包 `extract_20261101_225014_q411001_battle-end` 经 `extract_verify.py --bundle` **VERDICT=PASS**(3 文件哈希、fold 28,912 与重算一致、DLL 593,408 B)。**既有遗留(非本轮引入)**:离线核心仍写 `log-share/1`,而插件自 1.7.42 起写 `log-share/2` ⇒ `contrib.crosscheck` 在 1.7.61 导出上报 1 项 `MISMATCH contribution.method`(数值全对)、`comparison_eligibility` 把 `actor_credit` 判 **REJECTED**;这就是本文档里那条已知遗留,拟作 R112 处理。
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
> **现状补充(2026-10-10 R91)**:插件 **1.7.41**(线上 DLL = `016EBC9EA794A51392CC9A6B11E07CED781A8AE83D3DA2F64451DF705EE6072E`,548,352 B)。R90 上线后用户复测:**后排角色仍有自伤**。查清 R90 只挡了「owner == 受害者」那一半 —— `回復反転` 的 Damage 调用传 `attacker = null`、`owner = 治疗者`,当治疗者是**同队另一人**时,owner 回退仍把**治疗者**写成了攻击者。实测(2026-10-10 `battle_9999_20261010_200352`)每一条跨单位同队命中都与该单位**刚施放的一次治疗**在时间与目标上 1:1 配对,金额恰为治疗的 **1.20 倍**(18,245→21,894 / 23,366→28,039 / 15,119→18,142)。判据因此从「owner == victim」推广为「**owner 与受害者同队**」,抽成纯函数 `AttributionPolicy.OwnerFallbackNamesNoAttacker`;`attr` 用 `O:self` / `O:team` 两个标记区分。**本报告的读数与键名不受影响**:`contribution` 仍 1.2、`takenBreakdown` 仍 1.1。用例 **1639→1645**(新组 `policy/owner-fallback`)、变异 **286 条**(本轮 +1)、源码 **128 个 .cs**。线上 `exports` 写本文时已 **178 份**。备份 `_dpsm_work\deploy-backup\pre-r91-2395006C`。
>
> **现状补充(2026-10-10 R90)**:插件 **1.7.40**(线上 DLL = `2395006C398B06A979230A6B815CA38573465D08782C0E01A8A3749B465EB3D4`,548,352 B)。R90 修的是用户报的**「后排角色为什么会有自伤」**:F5 贡献表的「自伤」列**全部**由 `回復反転`(heal reversal)事件填出,而游戏对这些调用传的是 `attacker = null`、只给 `owner`,且 `owner` **就是被打的那个单位自己**;插件原先的 `source = owner` 回退于是**把受害者写成了攻击者**,同队判定成立 ⇒ 记成该单位的「自伤」(实测 2026-10-10 `battle_9999_20261010_001551`:224 条回复反転**全部** `attr=O`、其中 **198 条 `atkKey == vicKey`**)。现在 `Aggregator.Stats.cs` 认出「owner == victim」这个自引用并**丢弃它**(`attr` 记为 `O:self`),`friendly` 仍为真;`Output/Contribution.cs` 把同队判定**提到「有无攻击者」之前**,于是这些命中仍进 `selfTeam*`、**不会**被误分类成「未识别的敌方攻击者」,`totalsDealt == analyzable + outsideTeam + selfTeam` 恒等式不变;唯一变化是**不再有角色被记上一笔它没做过的自伤**。**本报告的读数与键名不受影响**:`contribution.schemaVersion` 仍 1.2、`takenBreakdown` 仍 1.1,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算)。用例 **1629→1639**(新组 `extract/self-ref`)、变异 **285 条**(本轮 +2)、源码 **128 个 .cs**。线上 `exports` 写本文时已 **177 份**。备份 `_dpsm_work\deploy-backup\pre-r90-3DB5A2A7`。
>
> **现状补充(2026-10-10 R89)**:插件 **1.7.39**(线上 DLL = `3DB5A2A7E88C1890BC405C3D7DDFF69718BB790F8A29A4F548D1E36765F91C3F`,548,352 B)。R89 是**方案 B**(攻击力加算的**归属 + 引用值实算**),用户拍板 **(a) 转移口径** —— 受益者 `baseCredit` 减、施加者 `assistCredit` 加,**总量不变**,与既有 `Actual+30` 的处理一致。两场探针数据(quest 9999 镜像战 / quest 411001 训练场)给出三条确证结论:①**引用型加算 = 系数 × 实时值,不是平加** —— `[賢導]トレイラ` 在 34 秒内 `life/def/mdef` 恒为 `21015/202/319`,而 `power` 随 `Rate+500` 的有无在 **6032 ⇄ 32087** 跳,反解 `P=B(1+r/100)+a` 得 `B=5210.909` 与 `5210.984`(**差 0.0745**);同签名内对 `def+mdef+0.04*life` 回归 `power`,四个独立单位的斜率是 **1.0202 / 1.0192 / 1.0207 / 1.0219** ⇒ 三项**逐 1:1 进入攻击力**,旧代码把 `Actual100(/refCurrentDefense0)` 当 `+100` 量级差 10~100 倍;②**参照基时刻不构成差异** —— 两场 399 行里 `snap*` 与 `live*` **完全相同(0 行不同)**;③**归属可用队伍限定的声明匹配唯一确定** —— quest 411001 素質三项 `matched=15519` 唯一施加者 `[闇惑]モネモネ`,`ambiguous` 全是 Rate 项,`paramOwners` 证实素質的 `owner` 与 `keyOwner` **都**记成持有者。当量:quest 9999 素質贡献 ≈ **303,300**(占我方总伤害 910,623 的 33.3%),而 モネモネ 当时的 `totalCredit` 仅 4,297.1。实现:`Model/AtkAddFold.cs` 的 `Compute` 新增 `holderDecls` 重载(引用型按 `value/100×RefValue` 实算;「可匹配且持有者未声明」⇒ emit 成 grant fold,**`SelfValues` 语义不变**),新增 `AtkAddItem.RefValue`、`AtkAddRow.{Granted,HolderKey,HolderName,DeclKeys}` 与计数器 `RefValueUnread`/`SelfNotDeclared`;`CompositionProbe.Chain.cs` 新增 `FillRefValues`(复用**已有**的 `LifeOf/DefOf/MdefOf`,**零新增游戏读取**)与 `HolderDeclaredKeys`(空 roster 返回 null = 无证据);新增纯策略 `Policy/AtkAddGrantPolicy.cs`(队伍限定的唯一声明匹配,无/多声明者返回 null);`Output/ContributionSession.cs` 新增 **`ResolveGrantedAtkAdd(BattleSession)`**,**改事件数据本身**(`calc.atkAdd[].ByUnit`)并在 `ExportService` 写 events **之前**调用 —— 保证**序列化文件与贡献段不会各说各话**;幂等(解析不出回退 `HolderName`)。**归属必须在导出时定**:名册要到战斗结束才完整,每击判定会把后来加入的单位报成「没人声明」(R87 已踩过)。**不可建模的引用(如 `ExistenceTime`)绝不判为授予**。**导出形状未变**(`calc.atkAdd` 字段集固定,`emitted == rows` 等结构不变量自动保持),但**数值语义变了**:含引用型加算的历史数值不可比。用例 **1600→1629**(新增 `atkadd/grant` + `atkadd/grant-match` 共 29 例)、变异 **280→284**、源码 **127→128 个 .cs**。线上 `exports` 写本文时已 **176 份**。备份 `_dpsm_work\deploy-backup\pre-r89-A145BA09`。**未做**:全量 284 条变异未跑(只跑本次改动面);`n0_acceptance.py` 未跑(收敛 R9 仍指向 `acceptance_r84`)。

> **现状补充(2026-10-09 R88)**:插件 **1.7.38**(线上 DLL = `A145BA09D7FB608DDE38AB8F253959694C324042629A4081C7A68B2851B7EBC2`,544,768 B)。R88 是**攻击力加算的取证探针**(方案 E 的取证版,为方案 B 定方向)—— R87 的普查已证明 モネモネ 的素質(現在耐久の4% + 現在物理/魔法防御の100% を攻撃力に加算)有 303 个实例可唯一归因,但**要不要算进贡献表、按哪一刻的数值算**仍无证据。新增顶层导出段 **`atkAddProbe`**(门控 ≥1.7.38):对每个带攻击力加算的命中,同时记下**攻击开始快照**与**命中时刻**两个瞬间的攻方 `耐久/物防/魔防`,以及插件发布的 `攻击力` 与加算明细 —— 哪个瞬间能复现 `攻击力` 就直接回答「参照基取哪一刻」;两个都复现不了,本身就是答案。`AttackPower` 取自 `SnapshotPowerFor` 的攻击开始快照(既有行为),故 `StatusSnap` 新增 `AtkLife/AtkDef/AtkMdef` 三值在**同一瞬间**读取,命中时刻三值另读。**有界采样**:总行数 ≤256 且每个「攻方+加算标签」签名 ≤16 行(防止样本被单一单位占满),每次拒绝都计数;恒等式 `hits == kept + dropped` 与 `kept == len(rows)` 由 `check_export_schema.py` 断言。**只读、零钩子、不改任何已发布数值**(贡献模型不消费它)。新增纯文件 `Model/AtkAddProbe.cs`。**本报告的任何读数、口径与键名都不受影响**:`takenBreakdown` 仍 1.1、`contribution` 仍 1.2,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算)。用例 **1576→1600**、变异 **277→280**、源码 **126→127 个 .cs**。线上 `exports` 写本文时已 **172 份**。备份 `_dpsm_work\deploy-backup\pre-r88-2DC8CA62`。
> **现状补充(2026-10-09 R87)**:插件 **1.7.37**(线上 DLL = `2DC8CA629E97EE0CEA814C683502039777271B11A6084C0949CCB55F468D7ACB`,541,184 B)。R87 是**攻击力加算归因普查(方案 A)** —— 用户报「モネモネ 的素質(編成時、味方ヴァイス全てに現在耐久の4%、現在物理/魔法防御の100%分の値を攻撃力に加算する効果を付与する)的贡献不知归给了谁」;排查确认游戏对这类**团队级**授予把 `ParamData.Owner` 写成**持有者本人**,于是 `Model/AtkAddFold.cs` 的 `giverKey == attackerKey` 判为自增益、fold 不 emit、数值静默留在每个受益者自己的 `baseCredit`(「自身」列),**施加者拿 0**(本场 `atkAdd.selfValues = 569`)。新增**导出段 `atkAdd.selfDeclared`**(版本门控 ≥1.7.37):按「我方谁能唯一声明」把自增益分成 `matched`/`ambiguous`/`undeclared`/`noHolder` 四桶并给出候选施加者名单;两条恒等式 `entries == values + dupKeyEntries` 与 `entries == matched + ambiguous + undeclared + noHolder`,另有跨段校验 `values == atkAdd.selfValues`,全部由 `check_export_schema.py` 断言。新增纯文件 `Policy/AtkAddDeclarePolicy.cs`(两张**实测**映射表:天赋类型码 6/8 ↔ Rate/Actual;引用码 51–54 ↔ CurrentLife/CurrentPower/CurrentDefense/CurrentMagicDefense,证据是被动自身名称)、`Policy/AtkAddCensusPolicy.cs`、`Model/AtkAddCensus.cs`,不纯胶水 `Output/AtkAddCensusWriter.cs`。**零新增游戏读取**(声明取自本来就导出的 `ActorStats.Roster[].Talents[]`,运行侧 `ReferenceType`/`ReferenceParam` 本来就已读到手,过去只是丢掉)。**队伍限定的声明匹配**是本内容成立的前提(本内容是镜像战,同名角色两队都有):本场 8 组运行时加算键我方内部**每一条都唯一**。**本报告的任何读数、口径与键名都不受影响**:`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算),F3/F5/F10/F11/F12 行为一字未动。用例 **1546→1576**、变异 **272→277**、源码 **122→126 个 .cs**。线上 `exports` 写本文时已 **171 份**。备份 `_dpsm_work\deploy-backup\pre-r87-5675BFF3`。
> **现状补充(2026-10-08 R86)**:插件 **1.7.36**(线上 DLL = `5675BFF3C8D356DACC6ABAC99A3647D8C85F44373A63601C6780938E76E6D53A`,534,528 B)。R86 修的是 **F6「承伤明细」视角的一个统计缺陷**(用户报「受击明细中错误地包含了大量根本没有承伤记录的角色」):该页建单位列表分三步 —— ①先把会话里**所有我方 ActorStats**(含使魔)登记进候选表,②再补事件里出现过的单位,③**最后**才按事件累加;步骤①对**输出明细**是对的(没打出伤害也是真答案),但承伤明细是镜像页,一个没被打到的单位 `counts[key]==0` 却仍留在列表里,于是进入 F11/F12 轮换与锚定条的 `n/N`,翻到它只能打印 `(该角色本场没有受击事件)` —— **列表与累加从未对账**。现在累加之后新增第 4 步,按**同一个计数**过滤列表(连带清理 `totals`/`counts`/`disp`/`keyName`/`keyTeam`),判定抽成纯函数 `DetailPerspective.Listable(bool taken, int eventCount)`(`!taken || eventCount > 0`)供行为套件执行;**输出明细行为一字未动**,F3「受击来源拆分」页经排查不受影响(其 `TakenActor` 全部由 `dmg` 事件的 victim 生成,必然 `Hits>=1`)。**本报告的任何读数、口径与键名都不受影响**:`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算),F3/F5/F10/F11/F12 行为一字未动。用例 **1544→1546**、变异 **271→272**(更正:1.7.35 文档记的 `270` 与 `negative_control.py` 实数 `271` 差 1,自本轮起按实数记)、源码 **122 个 .cs**。线上 `exports` 写本文时已 **164 份**。备份 `_dpsm_work\deploy-backup\pre-r86-4F895643`。
> **现状补充(2026-10-08 R85)**:插件 **1.7.35**(线上 DLL = `4F895643BA3618E388EC1359B3C761A88D8D6BA6E5C14B2DDEFBA9389FD22A36`,534,528 B)。R85 给 **F6 明细视图**加了**承伤明细**视角(用户报「当前明细看的是我方单位输出,能否再做我方单位的承伤明细,用快捷键或鼠标切换」):**F2** 在 输出明细 ⇄ 承伤明细 之间切换(明细页热键条上另有可点条目,与按键同源),承伤视角的单位列表按**承受伤害**排序、F7 筛**来源**、逐条行读 `← 来源单位 承伤 N`;视角判定抽成纯模块 `src/Ui/DetailPerspective.cs`(行为套件直接执行),选中单位改按 `name#team` **键**保存(两个视角按不同口径重排同一份列表,用下标会悄悄换人 —— R84 在 F3 页踩过同样的坑)。**本报告的任何读数、口径与键名都不受影响**:`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算),F3/F5/F10/F11/F12 行为一字未动。用例 **1526→1544**(新增组 `ui/detail-perspective` 16 例 + `ui/hotkey-bar` 2 例)、变异 **265→270**、源码 **121→122 个 .cs**。线上 `exports` 写本文时已 **156 份**。备份 `_dpsm_work\deploy-backup\pre-r85-7C863426`。
> 数据锚点:`battle_411001_20261004_115417.json`(1.7.6,quest 411001,119.07s,结果 Lose,6182 击)。
> 报告生成时 exports 共 **26 份**;1.7.9 核对时已增至 **29 份**:411001(21) + 700817(1) + 训练场 9999(7);版本跨 1.5.3 → 1.7.8。
>
> **现状(2026-10-04 RF0 批次)**:插件 **1.7.11**(DpsMeter.dll 387,072 B,SHA256 前缀 `36EC96D4`);批次语料 = **冻结快照 35 份**(`batch-inputs-rf0.json`:411001×25 / 训练场 9999×9 / 700817×1;**22 份含 `contribution` 段** = schema 1.0×13 / 1.1×9;13 份无段 = 1.5.3–1.5.5;1 份 1.6.0 不可复算)。**本文档其余数字是各自时点的快照,不要当现状读。**
>
> **口径补充(2026-10-05,实测;本节未改任何数字)**:`actors[].dealt` / `contribution.actors[].directDamage` /
> `总贡献` / `命中` / `perSecDamage` **默认含同队与自我伤害**(`回復反転`、自伤、`attacker == victim` 的自我结算),
> 只由根 `actors[].friendly` + `friendlyHits` 单独计数。要「对敌输出」必须自己扣,优先用逐事件 `vicTeam`
> (`Overlay/FilterFriendlyFire` 开关**不写进导出**,不能只看文件判断)。定义、实测样例与扣法见
> `CONTRIBUTION-DATA-DICTIONARY.md` §1.4。
>
> **现状补充(2026-10-05 R60)**:插件 **1.7.12 已部署**(线上 DLL `F791F1CF…`,434,688 B;上一版 `C1DBBD8F` 备份于 `deploy-backup/pre-r60-C1DBBD8F/`)。
> 1.7.12 新增:根 `config.filterFriendlyFire`、`contribution.actors[].friendly` / `friendlyHits` / `hostileDamage`、
> F5 表 1 的「自伤」列(`T1` 行宽 85 → **94**,面板 780 → 880)。字段定义与恒等式见
> `CONTRIBUTION-DATA-DICTIONARY.md` §1.4 / §12。
>
> **现状补充(2026-10-07 R84)**：插件 **1.7.34**(线上 DLL = `7C8634263827160C3763BA303179710B87B200B3F50A1704E040D959C34AEF52`,532,992 B)只改**受击来源拆分页(F3)的显示与交互形状** —— 表格上方新增可点的**角色列表**(每个我方受害角色一段文字、选中的带 `▶`、每行 5 个折行),表格**只印被选中的那一个角色**的六张子表(默认列表第一个,即最大的受害单位),页面自己的求和行改名 `全队合计`(它一直是**全队**之和,单角色视图下裸 `合计` 会被读成这个角色自己的总额),选中态存 `TakenActor.Key` 而非下标。**本文件的任何读数、口径与键名都不受影响**:`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算),R83 的列宽与 R82 的键鼠行为一字未动,键盘零变化。用例 **1506→1526**、变异 **261→265**、守卫口径 **162**,线上 `exports` 写本文时已 **153 份**。未做项(不加键盘键、不做可配置键、不记住上一场看的人、不改 `PadL` 本身)见 [`REFACTOR-BATCH-R84.md`](<REFACTOR-BATCH-R84.md>)。

> **现状补充(2026-10-07 R83)**：插件 **1.7.33**(线上 DLL = `03D021F99817A0208C9628E84FB1D0A3C8DB9F4516DF9F25776C3208943F87B3`,531,456 B)只改**显示层**两处:①F3 受击来源拆分页的**占比列各加宽一格**(7→8),因为 `DisplayFormat.Pct` 的 `100.00%` 恰好 7 个显示列、而 `DisplayFormat.PadL` 不给填满的格子补位(`src/Ui/DisplayFormat.cs:166-170`),击数 `2` 与 `100.00%` 曾被渲染成、也被读成 `2100.00%`;②桶子表金额列名 `金额` → **`伤害`**(那是伤害量,不是货币)。**本文件的任何读数都不受影响**:没有新增/删除配置键,`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算),R82 的键盘与鼠标行为一字未动;用例 **1499→1506**、变异 **258→261**、守卫口径 **162**,线上 `exports\` 写本文时已 **152 份**。未做项(不改 `PadL` 本身、不改 F4 证据包诊断行的 `金额=`、不引入每列强制分隔符)见 [`REFACTOR-BATCH-R83.md`](<REFACTOR-BATCH-R83.md>)。
>
> **现状补充(2026-10-07 R82)**：插件 **1.7.32**(线上 DLL = `93E6C8270C84C0896C67B21BC37B9E884B8A2349C374E580C9990C921AFDF3DC`,531,456 B)只改**输入通路** —— 面板上原本只能按键盘的那些条目(F3 页 `F3返回`/`Shift+F3 只看前衛`/`Home`/`End 首尾`、F5 页 `F5返回`、图表页 `F10列表`/`F12累计/每秒`、时间表 `F4 返回`、F6 页 `←`/`→ 翻页(20秒/页)`/`F7 筛选目标`/`F11/F12 换角色`/`F6返回`、名单页 `F8 显隐 F9 重置 F10 图表 F6 明细 F5 贡献 F3 受击来源 F4 时间表`)现在也能用鼠标点,因为用户报 F3 与其电脑上其他程序冲突(用户拍板「F3 保持不动,只加鼠标点击」)。**本文件的任何读数都不受影响**:键盘行为一字未改,页面文案逐字未改(F6 页那行键位提示从锚定条搬到一条新行显示),没有新增/删除配置键,`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2,已发布的伤害/归属数值与键名一字未动(历史导出仍可逐字复算);用例 **1469→1499**(新增组 `ui/hotkey-bar`)、变异 **253→258**、守卫口径 **162**,线上 `exports\` 写本文时已 **151 份**。未做项(不改键位、不加真 uGUI Button/EventSystem、不做可配置的自定义键)见 [`REFACTOR-BATCH-R82.md`](<REFACTOR-BATCH-R82.md>)。
>
> **现状补充(2026-10-07 R81)**：插件 **1.7.31**(线上 DLL = `2846C151E21272ED…`,526,848 B)只改**F3 受击来源拆分页的显示层** —— 六个子表标签行(`单位(攻击者)`/`种类(DamageSource)`/`属性(eDamageCalcType)`/`效果(m_effectId)`/`状态(异常/付与者)`/`其他`)过去一律 `TakenLineStyle.Dim` ⇒ `DimColor` 灰，而 R80 去掉折叠后单场页面可以有 137 行，标签行是唯一分界标；现在每个标签行带 `TakenBlock` 段落标签、渲染层按标签给六段各一种鲜艳颜色(青/黄绿/品红/蓝/粉/红)。**本文件的任何读数都不受影响**：页面字符串、列宽、行序、滚动与 Home/End 未动，`takenBreakdown` 段仍自述 `schemaVersion 1.1`、`contribution` 仍 1.2，已发布的伤害/归属数值与键名一字未动(所以此前那些历史导出仍可逐字复算)；用例 **1460→1469**、变异 **248→253**、守卫口径 **160** 不变，线上 `exports\` 写本文时已 **145 份**。未做项(不改页面文案/布局、`←/→` 回看更早场次、跨进程落盘、行虚拟化、新配置键)见 [`REFACTOR-BATCH-R81.md`](<REFACTOR-BATCH-R81.md>)。
>
> **现状补充(2026-10-07 R80)**:插件 **1.7.30**(线上 DLL = `214E8F1028B552A1…`,525,824 B)修的是**受击来源拆分的可用性**,不碰本文件的任何读数。①**战斗结束后仍能看** —— F3 过去只在战斗中累计(`TakenSession.Get()` 只认 `Aggregator.Session`,一结束就置 null ⇒ 空态),现在回退到 `Aggregator.History[0].Session`(**最近一场已结束战斗**,就是导出写过 `takenBreakdown` 段的同一个对象)且只算一次。②**受击来源不再省略** —— 删掉 `TakenBreakdownPolicy.MaxBuckets = 64` 的折叠与页面的三个上限(12 个受害单位 / 每行 3 个 part / 每单位 5 条维度行),改成**每个受害单位的每个维度一张子表**(`BSubHeader` 报桶数 + 列头 + **每桶一行** + `BTotal("合计", …)`),超出部分向下无限扩展;**段自述 `takenBreakdown.schemaVersion` 1.0 → 1.1**(唯一差别 = 维度不再有桶上限),导出桶键不再有「折叠行落盘成 `0`」的特例,`check_export_schema.py` 接受 1.0(1.7.29 及更早)与 1.1 并拒绝 1.7.30 仍自称 1.0。③**引用口径(重要)** —— `contribution` 段**一字未动**(`contribution.schemaVersion` 仍 **1.2**,已发布的所有伤害/归属数值与键名不变,历史导出仍可逐字复算);**但 1.7.29 写出的导出文件整体不是合法 JSON** —— R79 的 `src/Output/TakenSession.cs` 六处把 `JsonText.Str(...)` 直拼进对象而它不加首尾引号,于是 `takenBreakdown` 段里出现 `"name":T.O.W.E.R.typeR` 这种裸值,任何解析器都会 `Expecting value` 失败(页面读内存模型故看不出;冻结语料 35 份全早于 R79、不含这一段,所以 R79 的闸门对它是盲的)。**若要用 1.7.29 的导出,请先确认文件可解析**;1.7.30 起正常,并新增 `tests/BehaviorTests/Cases.TakenExport.cs` 用 `System.Text.Json` 回读字节把这条钉死。用例 **1439→1460**、变异 **244→248**、守卫口径 **159→160**(线上 `exports\` 写本文时已 **147 份**);未做项(改已发布承伤数值、`←/→` 回看更早场次、跨进程落盘、行虚拟化)见 [`REFACTOR-BATCH-R80.md`](<REFACTOR-BATCH-R80.md>)。
>
> **现状补充(2026-10-07 R79)**:插件 **1.7.29**(线上 DLL = `D48E6F778FD993C4…`,525,312 B)新增**受击来源拆分** —— 回答「这一场里,每个单位挨的伤害分别来自谁/什么」,并把答案同时放进页面(F3)与导出(**新顶层段 `takenBreakdown`**,自带 `schemaVersion 1.0` / `method by-event/1` / `basis nominal`)。**本轮的新数字都是「同一笔 `nominal` 的另一种切法」**:`taken + residual == nominal`、`ΣbySource == ΣbyHitType == ΣbyEffect == nominal`、`ΣbyAttacker + friendly + unknown == nominal` 三条恒等式由行为用例与导出守卫**双重**钉住;`byAttacker` 是**事件记的**攻击者,「攻击者不明」与「同队自伤」是两条**独立通道**,不混进任何单位桶;站位在**该单位首次受击**时快照一次(1 前衛 / 2 後衛 / 0 未读出),之后移动不改写。**`contribution` 段一字未动**(`contribution.schemaVersion` 仍 **1.2**,已发布的所有伤害/归属数值与键名不变,144 份历史导出因此仍可逐字复算);页面的口径行逐字写着 `超出剩余耐久 = 前者-后者,不是被吸收`(全页 `被吸收` 只出现这一次)。用例 **1328→1418**、变异 **233→244**、源码 **113→120 个 .cs**(新增 7 个文件 / 933 行);两处故意偏离(不加 `Debug/TakenProbe`、标签方法改为委派新的纯策略)与本轮未做项(改已发布承伤数值、F6 逐条行的受击拆分)见 [`REFACTOR-BATCH-R79.md`](<REFACTOR-BATCH-R79.md>)。
> **现状补充(2026-10-07 R78)**:插件 **1.7.28 已部署**(线上 DLL `2D9A5073…`,**512,000 B**;上一版 1.7.27 = `42713774…`(509,440 B)备份在 `_dpsm_work/deploy-backup/pre-r78-42713774/`)、`contribution.schemaVersion` 仍为 **1.2**,导出形状与**所有伤害/归属数值**都未变。R78 只改**文本层**:面板逐条行的 `· 实际伤害 {返回值}` 在溢出命中上其实是**溢出量**,而 `· 被吸收/无效化 {nominal − 返回值}` 其实是**目标剩余耐久**(R76 定律);现在普通命中印 `· 游戏口径 N`,溢出命中印 `· 超出剩余耐久(溢出) A · 目标剩余耐久 B(…非吸收;是否落地看命中前后 Life)`,`被吸收/无效化` 从面板与日志撤下(日志关键词 `[ABSORB]` → `[OVERFLOW]`),并解除 `if (absorbed > 0) … else if (theory > 0) …` 的互斥、把残差分子改用游戏口径 ⇒ 会心 ×1.5 的超量命中行终于同时印出 `×1.500` 与「超出剩余耐久 96363」(旧版只剩 `96363/397575 = ×0.242`)。关键判定后新增 `[ABSPROBE] note`。**引用口径**:导出字段与数值**一个都没动** —— 本文件的读数与结论**不受影响**;**但要知道**:`events[].amount`/`calc.applied` 仍是返回值(溢出量)、`totals.absorbed`/`reconcile.absorbed*` 仍是 `nominal − res`(目标剩余耐久),`calc.residual`/`forensics` 分桶仍按旧基数;面板与日志从 1.7.28 起换了词,按旧词(「实际伤害」、「被吸收/无效化」)抄过数的请对照 `CONTRIBUTION-DATA-DICTIONARY.md` 的 R78 段。**语料口径**:批次仍读**冻结快照 35 份**,线上 `exports\` 目录是活的 —— 写本文时**已 143 份**(411001×53 / 训练场 9999×85 / 700817×1 / 401004×3 / 104030×1)。见 [`REFACTOR-BATCH-R78.md`](<REFACTOR-BATCH-R78.md>)。
>
> **现状补充(2026-10-07 R77)**:插件 **1.7.27 已部署**(线上 DLL `42713774…`,**509,440 B**;上一版 1.7.26 = `0165D187…`(508,928 B)备份在 `_dpsm_work/deploy-backup/pre-r77-0165D187/`)、`contribution.schemaVersion` 仍为 **1.2**,导出形状与**所有伤害/归属数值**都未变。R77 只改**报告层**:`[ABSPROBE] sum` 的 `ovz=<次数>/<落地>/<溢出>` 原本把两个族群混成一行(金额对**所有** `IsOversized()` 累加、次数只对生命佐证成立的 `Oversized` 计数)⇒ 2026-10-07 那场读出 `ovz=0/6500000/2358285` 却配 `ovzPool=13`;现在 `ovz=` 的次数与金额同族群、另立 `ovzAll=`(全部 `Oversized*` 族群的独立计数器,恒等于四族群之和),`none=`/`full=` 补上过去只能**靠减法**推的落空判定计数,顶层 `pool=`/`partial=` 改名 `ovzPool=`/`ovzPartial=`。**引用口径**:本文件的读数与结论**不受影响**(R77 一个数值都没改);受影响的只是**日志行**的可读性 —— 若按 1.7.26 及更早的 `[ABSPROBE] sum` 行抄过 `ovz=` 的第一个数字,那个数字是**生命佐证成立**的族群的次数,而它后面两个金额是**全族群**的。见 [`REFACTOR-BATCH-R77.md`](<REFACTOR-BATCH-R77.md>)。

> **现状补充(2026-10-06 R76)**:插件 **1.7.26 已部署**(线上 DLL `0165D187…`,508,928 B;上一版 `CFDD2BD5…`(506,368 B)在 `deploy-backup/pre-r76-CFDD2BD5/`)、`contribution.schemaVersion` 仍为 **1.2**,导出形状与**所有伤害/归属数值**都未变。R76 只改**判定层**:R75b 的两场实机定出 `res == max(0, nominal − lifeBefore)`(798/798 可读读数成立)⇒ `被吸收/无效化 = nominal − res` 在「超量命中」上其实是**目标剩余 Life**,与导出里的 `入耐久`(=`res`,溢出量)**互换**;现在该族自成一类(落地 = `nominal − res`、溢出 = `res`,以 Life 移动为准)。**引用口径**:导出字段本身**一个都没动**,所以按本文件读数的既有结论不受影响;**但要知道** 21 条(本轮)+ 408 条(历史)超量命中的 `入耐久`/`被吸收` 两列是互换的,单次最大差 269,104 —— 本轮**只测量不改**,修订留待 R77。见 `REFACTOR-BATCH-R76.md`。
>
> **现状补充(2026-10-06 R75)**:插件 **1.7.25 已部署**(线上 DLL `CFDD2BD5…`,506,368 B;上一版 `DF70F1A9…`(489,984 B)在 `deploy-backup/pre-r75-DF70F1A9/`)、`contribution.schemaVersion` 仍为 **1.2**,导出形状与**所有伤害/归属数值**都未变。R75 给「被吸收/无效化」加了一台**先读后命名**的探针:该标签自 1.5.5 起只是 `nominal − damage` 的别名(46 份导出 397 条、395 条恰好 500,000、受害方全是 `ショゴス`,而 20 张主数据表里没有任何字段/行/值等于 500,000,boss 运行时天赋只有 `1002 ModeChange` + `6 攻击力/150/-1`),现在每场在既有 `BattleObject.Damage` 前后读受击方 `Life`、`Character.Barrier`(`IsActived`/`mLife`)与五个无敌族标志,把差额分类成 `barrier/pool/unknown/takeover/fixed/invincible/masked/unreadable`,战末打一行 `[ABSPROBE] sum`;**障壁类 8 个 Harmony 补丁默认关闭**(`Debug/AbsorbProbeHooks=false`,且不进 `PatchAll`)。**引用口径**:`被吸收/无效化`/`totals.absorbed`/`reconcile.absorbed` 仍是「游戏口径 − 入耐久」这个**算术差**,本轮**没有**改变它的语义;`[ABSPROBE]` 行只写**运行日志**,不进导出、不影响任何数值。**仍未定案**:500,000 的载体(下一场只需 `[ABSPROBE] sum …` 一行就能指出它落在哪个桶);以及 `masked` 的规模 —— `src/Hooks/BattleObjectHooks.cs` 的 `(__result > 0) ? __result : __0` 会把**整击被吸收**记成满额伤害,所以现有 taken 合计对这类命中**可能偏大**(本轮只测不改)。见 `REFACTOR-BATCH-R75.md`。
>
> **现状补充(2026-10-06 R74)**:插件 **1.7.24 已部署**(线上 DLL `DF70F1A9…`,489,984 B;上一版 `F83D369E4C10` 在 `deploy-backup/pre-r74-F83D369E/`)、`contribution.schemaVersion` 仍为 **1.2**,导出形状与**所有伤害/归属数值**都未变。**语料口径**:批次仍读**冻结快照 35 份**,线上 `exports\` 目录是活的 —— 写本文时已 **132 份**(现状句刷新,与 R74 的行为改动无关)。R74 修的是**时间轴的仪表**:校准器把 `Skill.FirstCoolTime`(**秒**)当成**单位**去和 `WaitCountFrame` 比,于是每个槽、每一帧都被 `waitFrames > firstCoolFrames` 拒掉 ⇒ `samples` 恒 0 ⇒ 原点永不 decided ⇒ **`[CLOCK] origin=none` 是每一场的必然,所以 1.7.22/1.7.23 的原点平移一次都没生效**。现在初动改读**单位制**的 `Skill.m_data.m_firstCoolTimeFrame`(秒值 ×units 只作**记录在案的退路**)、每条拒绝理由具名(`LagReason`)、新增 `[CLOCK] calib` 行(attempts/party/slots/usable/via(field/fallback)/first(sec/frame/wait)/rejected(noFirst/wait/units/window/range)),并且**技能时间线进了证据包**(`skill_timeline.txt`,在 `manifest.json` 里列出与校验)⇒ 页面上的发动时刻从此可文件级复核。**引用口径**:凡 `[CLOCK] origin=none` 的场次(1.7.22/1.7.23 全部如此),绝对时刻仍是旧原点(比游戏自己的初动/冷却/屏幕倒计时早约 0.9 s);相对量(份额、DPS、间隔)不受影响。**仍未定案**:`m_firstCoolTimeFrame` 是初始/目标值还是实时剩余值(需一场新战斗的 `calib` 行定案)。见 `REFACTOR-BATCH-R74.md`。
>
> **现状补充(2026-10-06 R72)**:插件 **1.7.23 已部署**(线上 DLL `F83D369E4C10…`,486,912 B)、`contribution.schemaVersion` 仍为 **1.2**,导出形状未变。R72 修的是**顺序**:R71 的原点偏移(+0.90 s)算对了却每场都被 `[CLOCK] origin=none reason=events` 拒绝(它只从本场第 2 帧起尝试对齐,而游戏在创建 session 的同一帧就打出了开局伤害)⇒ 一次也没应用。现在在**创建 session 的当场**尝试对齐,并在证据来晚时把开局伤害/治疗**先扣住**、定案后按**到达时刻 + 决定的 lag** 重走记录器;页面戳/充能采样器/三个诊断导出/`AttackSnapshot.At` 按同一常数搬一次。**任何伤害/归属/贡献数字不受影响**(口径不变,变的只是时间轴原点现在真的被应用)。见 `REFACTOR-BATCH-R72.md`。

> **现状补充(2026-10-06 R71)**:插件 **1.7.22 已部署**(线上 DLL `5DB365C6…`,481,792 B)、`contribution.schemaVersion` 仍为 **1.2**,导出形状未变。R71 移动的是**时间轴的原点**:开局一次性把战斗钟前移实测的 **0.90 s**(三条独立测量:自动技能充能计数器 / 游戏自己的屏幕倒计时 / 主表 `FirstCoolTime`),使 `events[].t`、`duration` 与游戏的初动、冷却、屏幕倒计时同一起点;每场的 `[CLOCK] origin=…` 行给出该场是否移动与原因。**旧文件沿用旧原点**(绝对时刻早约 0.9 s),**相对量与本报告的任何数字都不受影响**;按秒分桶的桶边界平移 0.9 s。见 `REFACTOR-BATCH-R71.md`。
>
> **现状补充(2026-10-06 R70,当时的现状)**:插件 1.7.21 当时已部署(线上 DLL `5D0942C7…`,475,648 B)—— R70 只动悬浮窗「技能时间表」与探针(把「只统计我方」真正落成三路统一判据 —— `cmd` 与充能采样器此前没有团队判断,实测页面里混进了只有 team 2 的 ムスクーマ/ネフェスティス;并让一行的发动时刻放不下时往下撑成多行),**不影响本报告的任何数字**。见 `REFACTOR-BATCH-R70.md`。
>
> **现状补充(2026-10-06 R69,当时的现状)**:插件 1.7.20 当时已部署(线上 DLL `9E66D3EE…`,473,600 B)—— R69 只动悬浮窗「技能时间表」与探针(修「**调用 ≠ 发动**」:发动判据改为游戏自己的 `status=Using`,折叠窗口改成该技能自己的冷却,页面加 `试N`;并删掉 R66 那个从未被调用的记录钩子),**不影响本报告的任何数字**。见 `REFACTOR-BATCH-R69.md`。
>
> **现状补充(2026-10-06 R67,当时的现状)**:插件 1.7.19 当时已部署(线上 DLL `5BA37D6C…`,472,576 B)—— R67 只动悬浮窗「技能时间表」与探针(用户截图核对后修连发标记与时间格宽度,奥义/特殊改挂命令层入口),**不影响本报告的任何数字**。见 `REFACTOR-BATCH-R67.md`。
>
> **历史补充(2026-10-06 R66,当时的现状)**:插件 1.7.18 当时已部署(线上 DLL `D17400F0…`,468,480 B)—— R66 **不动归属口径、不动任何伤害/归属数值、不改导出形状**。本轮做两件事:①**悬浮窗 F4 换岗**(用户选定):面板可见时 F4 打开新页「技能时间表」(我方每单位 × 每技能的发动的**战斗时钟秒** + `xN` 连发数 + `n=` 次数 + `med=` 中位间隔 + 两条观测通道条数),面板隐藏(F8)时同一个键仍是按需证据包;②**用 9 场语料(4,032 行 `[AUTOSK]`)修正 R65 的两条口径** —— `auto_skill` 的 `minCoolTime`/`maxCoolTime` 是**技能等级区间**(L1 = min、满级 = max;ソフィー 420@L1→300@L3、トレイラ 270@L2→240@L3、ポポロット 270@L1→210@L3、ネフェスティス 270@L2→240@L3、T.O.W.E.R.typeR 420@L1→300@L3,共 10/10),而**充能不是发动的闸门**(471 次发动里 157 次发生在 `status=Charge`;≥6 个单位的中位间隔短于充能)⇒ R65 的「充满后等下一次普攻」作为**通则撤回**(トレイラ 47 个间隔的中位是 9.00 游戏秒)。⚠ **该条已被 R69 撤回**(那是把命令调用当发动的产物,见上方 R69 现状补充)。见 `REFACTOR-BATCH-R66.md`。
>
> **历史补充(2026-10-06 R65,当时的现状)**:插件 **1.7.17 已部署**(线上 DLL `FA8E5918…`,454,144 B;**当前语料 103 份**)、`contribution.schemaVersion` 仍为 **1.2** —— 本轮**不动归属口径、不动任何伤害/归属数值、不改导出形状**。改的是**主数据转储里的一列错数**与**一条被实机证伪的纯规则**:R64 部署后的一场实机(训练场 9999,44 秒,468 行 `[AUTOSK]`)证明 `auto_skill` 主表的 `minCoolTime`/`maxCoolTime` **就是游戏自己的充能单位**(线上 `Skill.CoolTimeFrame` 与主表值**字面相等 9/9**,没有一个等于 ×30),所以 R63 导出的 `minCoolTimeFrames`/`maxCoolTimeFrames`(×30 ⇒ 9000/7200)**是 30 倍错数**,已**删列**;信封改为给实测 `unitsPerGameSecond`(该**除**不该**乘**),产生错数的 `src/Policy/SkillCooldownPolicy.cs` 连同 16 例用例与 2 条变异**一起删除**。**它不影响本报告的任何数字**(只动 `masterdata/auto_skill.json` 的形状)。顺带给出用户要的那个答案:トレイラ 的「暗沌への導き」充能 240 单位 = **8.0 游戏秒**,实际发动间隔 **15.20 / 12.03 游戏秒**(真实 10.18 / 8.08 秒,差额来自「充满后等下一次普攻」);R63 那个 ≈13.5 s 的反推**本来就是对的**(它是游戏钟的秒)。见 `REFACTOR-BATCH-R65.md`。
> **上一版说明(2026-10-06 R64)**:插件 **1.7.16**(线上 DLL `5F9234EF…`,451,072 B)—— 本轮**不动归属口径、不动任何既有数值、不改导出形状、也不新增导出根段**,只新增一个**运行日志**里的只读探针:自动技能的发动时刻(`[AUTOSK] act`)与充能轨迹(`[AUTOSK] chg`)+ 收尾中位间隔(`[AUTOSK] SUM`),读的是线上 `Skill` 实例,换算抽成 `src/Policy/AutoSkillCadencePolicy.cs`。见 `REFACTOR-BATCH-R64.md`。
> **上一版说明(2026-10-05 R63)**:插件 **1.7.15**(线上 DLL `68E10640…`,438,272 B)—— 本轮**不动归属口径、不动任何既有数值**,只**新增一张主表**与一条纯单位规则:新增 `auto_skill` 主表转储(20 张表 / 输出 21 个文件),并把冷却的"秒 ↔ 游戏帧"写进 `src/Policy/SkillCooldownPolicy.cs`(⚠️ **该规则与那两列换算已被 R65 删除:实机证明主表值就是充能单位,×30 是错的**)。见 `REFACTOR-BATCH-R63.md`。
> **上一版说明(2026-10-05 R62)**:插件 **1.7.14**(线上 DLL `C9D1B0CC…`,435,712 B)—— 修三个**读数**问题:(1) `events[].source`/`calcHitType`/`calcEffectId` 是「最佳努力配对」的产物(训练场 9999 里 3,240/11,096 条贯通命中的 `source` 留在 0,但拆开看 97% 是「没有可用记录」、只有约 0.5% 是「记录属于别的命中」;1.7.15 实机 5,746 条里 52 条被拒绝、0 条错标留存),现在当合成能证伪时**拒绝入账**并计入 `hitDetail.matchRejected`(`hitMatch=3`);(2) 离线残差改用**游戏口径** `(applied+absorbed)/theory`;(3) 全局「敌方受伤」因子从 `dealtMult` 移入 `takenMult`(**乘积不变**,只有分开读与伤害/被伤害才受影响;1.7.13 及更早的旧文件仍是旧栏位)。
> **上一版说明(2026-10-05 R61,用户决定)**:插件 **1.7.13**(线上 DLL `32BFEC3B…`,435,200 B)、`contribution.schemaVersion` **1.2** —— 同队/自我伤害
> (敌方 `回復反転` 的效果)**移出归属池**,改由 `damageLedger.selfTeam*` 与逐角色 `friendly`/`friendlyHits` 计数;
> `analyzableDealt`、`directDamage`、`总贡献`、`命中` 从此只含**对敌命中**(实测同一场:池 6,146,573 → 4,222,552,
> 一个「对敌输出为 0、自伤 1.88M」的角色从 30.56% 归零)。**1.2 之前写出的文件按各自契约读,不重算。**

---

## 0. 一句话结论

贡献表是**同一个计算核心**(`Contribution.Compute`)的三种呈现:游戏内 F5 页、导出 JSON 的 `contribution` 段、离线分析报告。三者的数字在 1.6.1 以后**逐字段一致**(报告生成时 26 份;1.7.9 核对时 29 份批量 crosscheck:除 1.6.0 一份外全部 OK);
但三者的**字段集不同**(离线是超集);`schemaVersion` 自 1.7.8 起三处统一为 `1.1`,由 `producer` 区分插件/离线(此前「插件 1.0 vs 离线 0.1-draft」的不一致已消除)。**列对齐**:1.7.6 有 3 类按名字宽度溢出的行,1.7.7 已修并留离线守卫。另有 13 份 1.5.x 导出根本没有 `contribution` 段、1 份 1.6.0 与离线复算不一致(已知)。

**用之前先记住三条**:
1. 贡献表的分母是「我方 team 1 且攻击者可解析」的伤害,**不等于 `totals.dealt`**。**1.7.8 起文件自己把差额拆开了**:`damageLedger.totalsDealt = analyzableDealt + outsideTeamDealt`(精确)、`unknownAttackerDealt = totals.unattributedDamage`(精确)、`reconciliationGap` 只剩「无事件可解释」的部分(1.7.6 场实测 gap=0)。读旧档(≤1.7.7)没有这个块,差额里含他方伤害,不能直接当 excludedDamage。
2. `总贡献` 全队相加 = 可分析伤害(不是「他打出的伤害」);想看他打出的,用 `直接伤害/直接占比` 两列,两者**不可相加**。
3. 引用辅助数时说「对数份额口径」,不要说「边际贡献」:atkadd 多给出者时 `∏f_g ≠ P/(P−ΣdP_g)`(§9.2)。

---

## 1. 贡献表的三张脸(同核,不同壳)

| 呈现面 | 入口 | 写出者 | schemaVersion | 字段集 |
|---|---|---|---|---|
| 游戏内 F5 页 | `Ui/OverlayUGUI.Rows.cs:352` `AppendContributionTable` | 内存对象直接绘制 | 无 | 表格列(见 §3.1–3.4) |
| 导出 JSON 的 `contribution` 段 | `Output/ExportService.cs:579-580` → `Output/ContributionSession.cs:145` → `Output/Contribution.cs`(AppendJson) | 插件 | `1.1`(`producer=plugin`) | 精简(见 §3.5) |
| 离线分析报告 | `contrib/run.py` → `contrib/report_text.py` / `report_json.py` | Python | `1.1`(`producer=offline`) | 超集(见 §3.6) |

- **共同核心**:`Output/Contribution.cs:303 Contribution.Compute(hits, roster, team)`,与 Plugin/IL2CPP 无依赖,因此 `recon_probe` 可以离线断言它。【实测】
- **共同输入谓词**:`bool useFolds = Plugin.CfgReconcileCalc`(`OverlayUGUI.Rows.cs:356`、`OverlayCore.cs:169`、`ExportService.cs:579` 三处同式),且 `ExportService.cs:304` 用 `e.Calc.Valid && CfgReconcileCalc` 决定是否写 `calc.fold`。**页与文件描述的折叠集合因此必然相同**;关掉 ReconcileCalc 时 F5 页显示「不可用」而不是 0(`ContributionSession.cs:184-191`)。【实测】
- **UI 复用**:`OverlayUGUI.Rows.cs:1021` 与 `OverlayCore.cs:169` 也用 `ContributionSession.Get`(详情页/常驻页的贡献小表),同一缓存(`ContributionSession.cs:160-176`,1 秒节流 + 事件数变化才重算)。【实测】
- ✅ **schemaVersion 已统一(1.7.8)**:插件段与离线都写 `1.1`,`producer`(`plugin`/`offline`)区分实现,`method=log-share/1` 仍标算法版本。图 1.0 的旧档仍在,`check_export_schema.py` 按**段内 `schemaVersion`** 门控(不是按插件版本)。**下游解析仍以 `method` + 字段存在性为主**。【实测】

---

## 2. 组成链路:从一次命中的伤害到贡献表里的数字

### 2.1 命中捕获 → fold 列表(插件侧,逐击)

| # | 环节 | 位置 | 输入 → 输出 | 证据 |
|---|---|---|---|---|
| 1 | 伤害结算钩子 | `Hooks/DamageCalculaterHooks.cs`(入口) | 游戏结算 → 调用链构造 | 【实测】(调用关系见 `CompositionProbe.Chain.cs:27/37`) |
| 2 | 逐击构造 | `Composition/CompositionProbe.Chain.cs:27,37` `BuildChainParts` | `DamageCalculater` + 受击者 + 最终伤害 → 构成文本 + `CalcBreakdown` | 【实测】 |
| 3 | 攻击力读数 | `CompositionProbe.Chain.cs:423` `brk.AttackPower = shownAtk` | 显示用攻击力 P | 【实测】 |
| 4 | 攻击力加算项 | `CompositionProbe.Chain.cs:584-613` `BuildBuffText(..., atkAddItems)` + `ReadAtkItem`(:978) | 攻击者身上的 攻击力 条目 → `AtkAddItem` 列表 | 【实测】 |
| 5 | atkadd fold | `CompositionProbe.Chain.cs:523` `AtkAddFold.Compute(brk.AttackPower, ActorKeyOf(atk), Aggregator.NameOf(atk), atkAddItems, brk.AtkAdd)`(1.7.8 P1-A 起 self 由 **actor key** 判定,名字只是计数回退) | P + 条目 → 每个**给出者**一行 `AtkAddRow`(factor) | 【实测】 |
| 6 | 折叠溢出计数 | `CompositionProbe.Chain.cs:254` `brk.FoldDropped = fctx.StepsDropped + fctx.CancelsDropped`;上限见 `Model/FoldStep.cs:185,217`(`MaxSteps`) | 丢弃的 fold 数 | 【实测】 |
| 7 | 折叠容器 | `Model/CalcBreakdown.cs:179` `List<FoldStep> Fold`;`CalcBreakdown.cs:185` 附近的 `List<AtkAddRow> AtkAdd` | 每击的自带 fold + atkadd fold | 【实测】 |
| 8 | 导出 | `Output/CalcReconcile.cs` `AppendEventCalc` | `calc.fold` / `calc.atkAdd` 逐字段进入 JSON | 【实测】 |

### 2.2 模型输入桥(唯一同时认识两边的地方)

`Output/ContributionSession.cs:41 BuildInputs`:`BattleSession` → `List<ContributionHit>` + `List<ContributionActor>`。

- 只取 `e.Type == "dmg"`(`:50`);攻击者身份**只认 `AttackerKey`**,不做名字 join(`:54`,注释 `:35`)。
- fold 只在 `h.HasCalc && useFolds && e.Calc.Fold != null` 时读(`:58`);**atkadd 从 `e.Calc.AtkAdd` 读入同一个 fold 列表**(`:79-95`)——不重算,所以「页/文件/离线」不可能对给出者各说各话。【实测】
- actor 能力持有者来自**导出写名册用的同两个来源** `a.Roster` + `a.TalentTable`(`:115-130`),这是 byUnit/持有者解析的键空间。【实测】

### 2.3 atkadd 通道:队友给攻击力怎么变成归属

`Model/AtkAddFold.cs:121 Compute(attackPower, selfKey, selfName, items, into)`(1.7.8 P1-A 加了 `selfKey`):

1. 先做**带符号总量**:`r = Σ(±Rate)`,`a = Σ(±Actual)`(`:110-118`)。
2. 守卫:非 Rate/Actual → `SkippedType`;同 `(type,value)` 出现两个不同给出者 → `SkippedCollision`(`:130-138`);`r <= -100` / `1+r/100 <= 0` / `P <= a` / `B <= 0` → `SkippedGuard`(`:140-145`)。
3. 前提公式(**推断**):`P = B·(1+r/100) + a`,反解 `B = (P-a)/(1+r/100)`(`:141-144`)。
4. 对每个**非自己**的给出者 g:`dP_g = B·r_g/100 + a_g`,`f_g = P/(P-dP_g)`(`:174+`);自己给自己的值不计(`SelfValues`,`:159`),因为那本来就留在 baseCredit。
5. 输出 `kind = atkadd`(`AtkAddFold.cs:64`),`byUnit = 给出者名`,于是归属**复用既有的 byUnit 阶梯**,不需要任何新 KPI。【实测】

守卫不是装饰:1.7.6 最新一场实测计数器 `{"hits":6191,"emitted":6006,"selfValues":7003,"skippedGuard":131,"skippedCollision":50,"skippedUnowned":0,"skippedOwnerNull":0,"skippedNegative":0,"skippedType":0}` —— **131 次按前提失败被拒、50 次按给出者冲突被拒**,这些命中的加算**不算给任何人**。

### 2.4 分池(log-share/1 的全部数学)

`Output/Contribution.cs:317-401`:

1. 过滤 fold:`factor<=0`→`ZeroFactor`,`|factor-1|<1e-12`→`NoopFactor`,`factor<1`→`SubUnity`(减益不进池)(`:332-334`)。
2. `M = ∏ factor`(`:339-340`);`base = D/M`,`pool = D - base`(`:343-346`);每条 fold 的份额 `share_i = pool · ln(f_i)/ln(M)`(`:348-349`)。
3. 落账:`ac.Direct += D`、`ac.Base += base`(`:353-355`);`Resolve` 得到 owner:owner==attacker → `selfRuleCredit`,`owner!=attacker` → 记给自己 `receivedAssist`、记给 owner `assistCredit`,并写一条 link(`:377-391`);owner==null → `unattributed` + reason(`:368-375`)。
4. `attributed = Σ(base+self+assist)`(`:404-405`);角色表/规则表/关系表各自按量降序(`:408,418,424`)。

**口径要点**:份额是 `pool × ln(f)/ln(M)`,**不是**逐击精确归属;它只保证「Σ份额 = pool」和「Σ角色 = 可分析伤害」。所有 fold 的倍率都>1,所以每条 share>0。【实测】

### 2.5 归因阶梯(决定 owner 是谁)

`Output/Contribution.cs:227-261 Resolve`:

1. `byUnit` 非空:`NameUnique` 命中 → `byUnit`;队伍内重名 → `byUnit_ambiguous`(拒绝);全导出有名字但不在我方 → `byUnit_outside`(拒绝);查无 → `byUnit_unknown`(拒绝)。(`:229-236`)
2. `kind` = text/talent:从 `origin` 抠 `abilityId`(`:161-177`),按 `ByAbilityId` 找持有者:唯一 → 归它;多个且含攻击者 → 归攻击者;多个不含 → `ambiguous_multi_holder`(拒绝);无 id → 归攻击者 `attacker_default`。
3. `kind` = global:从 `label` 的 `[名字]` 抠出来按 `ByAbilityName` 找:唯一 → 归它;否则 `global_ambiguous`(拒绝)。
4. 其它 kind → `unknown_kind`(拒绝)。

**原则**:任何歧义都**拒绝归属**(记入 `unattributed` + reason),绝不猜。1.7.6 实测 `attacker_default_fallback = 0`,即**没有一条 fold 是靠兜底落账的**。

我把 13 份带 `contribution` 段的导出全部取了 `reasonCounts`,**只有 4 个码**:`byUnit` 101,846 / `global_name_unique` 91,321 / `ability_holder_attacker` 71,833 / `ability_holder_unique` 67,005;`attacker_default`、`byUnit_unknown`、`unknown_kind`、`byUnit_ambiguous/outside`、`global_ambiguous`、`ambiguous_multi_holder` **一次都没出现**。【实测】

注意区分:`ability_holder_attacker`(71,833 折)不是兜底——它是「该能力在队内有多个持有者、其中一个是攻击者 → 归攻击者」的**设计规则**(`Contribution.cs:243-247`);真正的兜底是 `attacker_default`(`:249`,仅当 text/talent 的 origin 抠不出 abilityId)。

---

## 3. 字段字典

### 3.1 F5 表1「角色贡献」(可加和)

| 列 | 宽 | 值 | JSON 字段 | 定义 |
|---|---|---|---|---|
| 角色 | 16 | 名字截到 16 列 + 使魔标记 `*` | `actors[].name` / `.summon` | 使魔是独立 actor,不并入主人 |
| 总贡献 | 11 | `N0` | `totalCredit` | = 自身 + 他人因你;全队相加 = `analyzableDealt` |
| 占比 | 8 | `F2%` | `totalCredit / analyzableDealt` | **与总贡献同口径**,全队相加 100% |
| 自身 | 11 | `N0` | `baseCredit + selfRuleCredit` | 自己命中里归自己的份额(`Σ D/M` 与自己的 fold),1.7.11 起合并为一列 |
| 他人因你 | 11 | `N0` | `assistCredit` | 别人因他多打出来的份额(记他名下,不是他打出的) |
| 被队友分走 | 11 | `N0` | `receivedAssist` | 他的命中里由别人的倍率拿走、记在提供者名下的部分(1.7.11 起进表) |
| 直接占比 | 9 | `F2%` | `directDamage / analyzableDealt` | **另一套口径**:他实际打出的伤害占比,不与总贡献相加 |
| 命中 | 6 | `N0` | `hits` | 他作为攻击者的 dmg 事件数 |

两条可对账关系(1.7.11 起由 `check_export_schema.py` 逐角色强制;17 份带贡献段的导出 / 181 行实测,最大偏差 0.0001):
**总贡献 = 自身 + 他人因你**;**直接打出 = 自身 + 被队友分走**。

- 合计行(`Rows.cs:564`):`attributedDamage` + 「自身合计」+「他人因你合计」+「被队友分走合计」。
- 未归因行(`Rows.cs:572`):`未归因 X(Y%) 未计入任何角色`。
- 统计行(`Rows.cs:577`):`可分析伤害` `倍率池(poolTotal)` `命中` `折叠(folds)` `无构成(calcMissingHits)`。
- 行过滤:`Total<=0 && Direct<=0` 的行不显示(`Rows.cs:527`)。

> ⚠ **口径补充(2026-10-05)**:上表的「直接伤害 / 直接占比」用的是 `directDamage`,它与根 `actors[].dealt` 逐 key
> 精确相等,且**含同队与自我伤害**。实测 `B-20261005-101631-C3F24E1814C94EE5-001`(quest 9999,该场 `not_comparable`)的
> `T.O.W.E.R.typeR`:`dealt = 2,007,881`,其中**对敌只有 1,439(1 击)**,其余 2,006,442(23 击)是自伤;
> 它的直接占比 27.6% 里绝大多数是「打自己」。换人/换装的 A-B 对比必须先扣掉同队部分。扣法见
> `CONTRIBUTION-DATA-DICTIONARY.md` §1.4。
>
> **1.7.12**:同队部分已恢复为独立的「自伤」列(`friendly`,列宽 9;F5 原样在 1.5.x 有过这个列),`T1` 行宽因此
> 由 85 变为 **94**;`contribution.actors[]` 同时发布 `friendly` / `friendlyHits` / `hostileDamage`,恒等式
> `friendly + hostileDamage == directDamage` 由 `check_export_schema.py` 逐角色强制。该列不移动任何 credit。
>
> **1.7.13/schema 1.2(R61)**:`直接伤害/直接占比` 现在只含**对敌命中**;`自伤` 列显示的是**被排除**的量
> (它不进 `directDamage`,也不被任何人计贡献)。`hostileDamage` 在 1.2 中不再写出(已等于 `directDamage`)。

**历史**:1.7.6–1.7.10 的三列为 `基础(11) | 自身规则(11) | 辅助(11)`。拆开显示会让「自身规则」看起来像与「辅助」同级的外部加成,
而它其实是该角色自己那半边的另一半;同时 `receivedAssist` 从未进表,读者无法解释「直接打出」与「总贡献」为何不同。

### 3.2 F5 表2「规则当量」(取当量降序前 12 条)

| 列 | 宽 | 值 | JSON 字段 |
|---|---|---|---|
| 规则 | 22 | 名字截到 11 字 + `…` | `rules[].ruleName`(`RuleName()`:取 label 里 `[..]` 的内容,否则 label,否则 origin,`Contribution.cs:152-159`) |
| 通道 | 8 | kind | `rules[].kind` |
| 侧 | 5 | side | `rules[].side` |
| 持有者 | 14 | 名字截到 7 字 + `…` | `rules[].ownerName` |
| 命中 | 7 | 事件数 | `rules[].hits`(去重后的事件数,不是 fold 数) |
| 折叠 | 7 | fold 数 | `rules[].folds` |
| 当量 | 12 | `N0` | `rules[].damageEquivalent` = 该规则份额之和 |

**通道取值**(1.7.6 实测 `channelCensus`):`text`(技能文本)、`talent`(天赋)、`given`(赋予)、`madness`(狂气)、`global`(全局规则)、`atkadd`(攻击力加算)。
**侧取值**:`atk`(攻击方乘区)/ `vic`(受击方乘区)。1.7.6 实测:`atkadd/atk 6006`、`given/vic 4786`、`global/vic 4299`、`madness/atk 900`、`madness/vic 3268`、`talent/atk 26`、`text/atk 12396`。【实测】

### 3.3 F5 表3「辅助关系」(提供者→受益者,取前 12 条)

`提供者(14) →(4) 受益者(14) 命中(7) 当量(12)`,对应 `links[]` 的 `fromKey/toKey/hits/amount`。
**这是唯一会跨角色移动的份额**:`assistCredit(受益者) == Σ links[from=提供者,to=受益者].amount`。【实测】

### 3.4 页脚与其它文案

- 统计行 `(* = 使魔)  可分析伤害 X  倍率池 Y  命中 Z  折叠 N  无构成 M  (自身+被队友分走=直接打出;…)`(`Rows.cs:577`)。
- F6 明细块页脚 `(每秒最多重算一次;数字与导出 contribution 段同源;自身=基础+自身规则,自身+被队友分走=直接打出)`(`Rows.cs:1247`)。
- 口径四行(`Rows.cs:516-519`):`自身 = 基础 + 自身规则`;`总贡献 = 自身 + 他人因你`;`直接打出 = 自身 + 被队友分走`;
  另两行定义 自身/基础/自身规则 与 他人因你/被队友分走,并说明 直接占比 与总贡献口径不同、分池按倍率对数份额。
- 表 1 标题 `【角色贡献】(对数份额口径;总贡献 = 自身 + 他人因你)`(`Rows.cs:514`)。
- F6 明细块(`Rows.cs:1188` 标题、`:1218` 第二行):`自身 X(基础 A + 自身规则 B)   他人因你 C   被队友分走 D`。
- 标题 `总贡献 F5返回 任务 <QuestId> <时长>`(`Rows.cs:492`)—— 取自 `ContributionView.QuestId/Seconds`,不再是实时会话(1.7.6 修)。

### 3.5 导出 JSON `contribution` 段(插件;**1.7.8 起 `schemaVersion 1.1`**,1.6.1–1.7.7 为 `1.0`;字段名一个都没改)

```
contribution{
  schemaVersion, method=log-share/1, damageBasis=dealt,
  totalDamage = analyzableDealt,                       <-- 1.1(1.7.8)起;1.0 曾是 analyzable+unattributed
  coverage{... excludedDamage, analysisDamageCoverage, creditCoverageWithinAnalyzed, overallAttributedCoverage}
  damageLedger{totalsDealt, events, analyzableHits, outsideTeamHits, outsideTeamDealt,
               unknownAttackerHits, unknownAttackerDealt, eventSumAll, reconciliationGap},
  attributedDamage, unattributedDamage,
  coverage{creditedShare, unattributedShare, analyzableDealt, hits},
  source{pluginVersion, quest},
  actors[]{key,name,kind,summon,directDamage,baseCredit,selfRuleCredit,assistCredit,totalCredit,receivedAssist,hits},
  rules[]{ruleName,kind,side,ownerKey,ownerName,hits,folds,damageEquivalent},
  links[]{fromKey,toKey,amount,hits,folds},
  unattributed[]{reason,amount,folds},
  diagnostics{foldAccounting{total,zeroFactor,noopFactor,subUnity}, poolTotal, calcMissingHits,
              foldDropped, foldDroppedHits, negativeLines, reasonCounts{}, knownLimits[]}
}
```

同一文件里与贡献表有关的**其它顶层段**:`calc.fold` / `calc.atkAdd`(逐击原始输入)、根 `atkAdd`(通道计数器)、根 `paramOwners`(参数表 owner 普查)、根 `reconcile`(命中对账)。

### 3.6 离线报告独有字段(超集,`report_json.py`)

| 字段 | 含义 |
|---|---|
| `coverage.byUnitGiven` / `byUnitMadness` | `[给出侧, 计入侧]` 双计数,两者必须相等 |
| `coverage.keyCoverage` | 攻击者 key 可解析的命中占比(非份额) |
| `coverage.ownerPaths` | 四类归属路径的 fold 计数(byUnit / abilityId / abilityName / 兜底) |
| `coverage.foldAccounting` | total = resolved + unresolved |
| `totals{}` | `dealt` / `analyzableDealt` / `eventSumAll` / `analyzeVsTotalsDelta` / `absorbed` … **插件段目前没有这个块** |
| `actors[].team/directShare/totalShare/rules[]` | 每角色的分规则明细 |
| `rules[].origin/resolved/coverage/reasons/beneficiaries[]` | 规则的 origin、是否解决、覆盖率、拒绝原因、**受益者列表** |
| `links[].fromName/toName/rules[]` | 关系两端的名字与涉及规则 |
| `unattributedByKind` | 未归因按通道汇总 |
| `diagnostics.channelCensus` | 通道×侧普查 |
| `diagnostics.residualBuckets` | `M` 的分布桶(见 §7) |
| `diagnostics.checks[]` | I1–I10 的问题清单(见 §6) |

---

## 4. 布局:列位图与实测行宽

对齐假设(`Rows.cs:314-342`):CJK=2 列、其余=1 列;`PadR/PadL` 把内容补到**恰好** N 列。1.7.6 起 F5 页整体改用**等宽 CJK 字体**(`OverlayUGUI.Pool.cs:128 GetMonoFont`,候选 NSimSun→MS Gothic→SimSun),因为比例字体下这套补齐只在 1:2 网格上成立。【实测】

**表1 列起点(实测,行宽 85)**

```
角色@2  总贡献@18  占比@29  基础@37  自身规则@48  辅助@59  直接占比@70  命中@79
```

**表2**:行宽 77(`规则@2 通道@24 侧@32 持有者@37 命中@51 折叠@58 当量@65`)。
**表3**:数据行 53(`提供者@2 →@16 受益者@20 命中@34 当量@41`);**表头 63**,多出的 10 列是 `主要规则` 表头,但**没有任何数据行填它**(`Rows.cs:456-461` vs `:468-473`)。
**合计行**(1.7.6 时 88 列,比表1 的 85 宽 3,`未归因…%` 落在第 79 列起)**→ 1.7.7 已修为与表1 同几何的 85 列**,未归因另起一行/并入合计(`Rows.cs` 合计行构造)。

### 4.1 ⚠ 实测:1.7.6 仍有 3 类行按名字宽度溢出

根因:`Fit(s,max)`(`Rows.cs:1081-1085`)按 **UTF-16 字符数**截断,`PadR/PadL` 按**显示列**补齐。两者单位不同,名字显示宽度超过列宽时 `PadR` **不会截短**(`w>=width` 时原样返回),整行右移。

用 1.7.6 最新一场的真实数据离线重放(`Fit` 按字符数、补齐按显示列,与 C# 逐行等价):

| 表 | 行 | 显示宽 | 偏差 |
|---|---|---|---|
| 表1 | `エヴァラス・フラウ`(18 列) | 87 | +2 |
| 表1 | `生ける炎 クトゥグア`(19 列) | 88 | +3 |
| 表2 | 持有者 `ネーフェ＝ジアー`(15 列,`Fit(…,7)` 得 7 字+`…`) | 78 | +1 |
| 表3 | 受益者 `ネーフェ＝ジアー` / `エヴァラス・フラウ`(15 列) | 54 | +1 |

其余 26 行全部等于名义宽度。

S4 独立在**全部 13 份**带段导出上重放同一算法,结论一致且更完整:**角色行 140 行里 25 行(17.9%)标签超 16 列,最大 19 列;规则行 340 行里 78 行(22.9%)持有者列超 14 列,最大 15**。另有使魔标记:名字恰好 8 个全角字时 `*` 拼在 `Fit` 之后,17 > 16 也会右移(`Rows.cs:396`)。

**结论:1.7.6 的等宽字体修复解决了「比例字体逐行漂移」,但没有解决「名字比列宽长」这一类行。**
**已修(1.7.7)**:`Fit` 改为按**显示列**截断(截断标记改 ASCII `..`,因为 U+2026 在不同字体是 1 或 2 列),全部调用点改传真实列宽(16/22/14),使魔 `*` 并入 `Fit`,`Cell()` 把 `×` 归一为 ASCII `x`(13 份导出全部名称里唯一的宽度可疑字符)。列宽未动。
验证:离线守卫 [check_contribution_layout.py](<_dpsm_work/check_contribution_layout.py>) 在 **13 份导出 / 441 行**上 **0 违规**;`--selftest` 用 1.7.6 的 `Fit` 语义重放同一算法得到 **164 处违规**(证明守卫不是空转)。

---

## 5. 版本兼容矩阵(报告生成时 26 份;1.7.9 核对时 29 份的可信度清单)

批量 crosscheck 实测(逐份对比「文件里的 contribution 段」与「用同一份文件的 calc.fold 离线复算」,容差 rel 1e-6 / abs 1.0):

| 版本 | 份数 | `contribution` 段 | `factor` 小数位(实测) | crosscheck | 可否作分析基准 |
|---|---|---|---|---|---|
| 1.5.3 / 1.5.4 / 1.5.5 | **13** | **无** | 全部 4 位(截断) | `ABSENT` | 需离线复算;**不可从文件验证与原内存值的一致性** |
| 1.6.0 | 1 | 有 | 4 位(截断) | **MISMATCH(58 字段,~1e-5)** | ❌ 不可作基准(已知:HANDOFF:374,1.6.1 已修往返精度) |
| 1.6.1 / 1.7.0 / 1.7.2 / 1.7.3 / 1.7.4 / 1.7.5 | **9** | 有 | 往返精度(1/2/15/16 位混合) | **OK,mismatches=0** | ✅ |
| 1.7.6 | **3** | 有 | 往返精度 | **OK,mismatches=0** | ✅ |

- `factor` 小数位分布是**判别文件精度的唯一现成手段**:1.5.x/1.6.0 的因子全为 4 位小数(统计上不可能自然出现),1.6.1+ 出现 15–17 位往返值。【实测】
- 1.5.5 的离线复算**可用**:`contrib.run` 在该文件上 `foldResolved=28369`、`ERROR=0`、份额恒等式成立。【离线重放】
- 训练场 9999 的 1.7.5 那份也 OK,但口径特殊(见 §8 I10)。

---

## 6. 恒等式与守卫台账

### 6.1 离线强校验(`contrib/validate.py`,I1–I10)

| 码 | 级别 | 断言 | 1.7.6 最新一场 |
|---|---|---|---|
| I1 | ERROR | 逐击:`credit + 未归因 == D` | OK(最大误差 5.821e-11) |
| I2 | ERROR | 角色:`ΣtotalCredit + 未归因 == analyzableDealt` | OK(相对 9.4e-16) |
| I3 | ERROR | 份额:`creditedShare + unattributedShare == 1` | OK(1.000000000000) |
| I4a | ERROR | `resolved + unresolved == folds` | OK(31681 = 31681 + 0) |
| I4b | ERROR | 无未知 reason 码 | OK |
| I4c/d | WARN | 被排除的 `factor<=0` / `factor<1` | 0 / 0 |
| I4e | ERROR | 无负份额 | 0 |
| I4f | WARN | 无 calc 的命中(按 M=1) | **1** |
| I4g | ERROR | 无 fold 被上限丢弃 | 0 |
| I5 | ERROR | 不把份额记给我方以外 | OK |
| I6 | WARN | 各通道 byUnit 覆盖 | OK |
| I7 | WARN | `analyzableDealt` vs `totals.dealt` | **-94,717(-0.0496%)**;1.7.8 起该差额被台账精确拆为 `outsideTeamDealt`(+`unknownAttackerDealt` 本就不在 `totals.dealt` 内),`reconciliationGap=0` |
| I8 | INFO | 重名(我方内=WARN) | 1(在我方外) |
| I9 | INFO/WARN | 未归因池 | 空 |
| I10 | INFO | 训练场特殊 ×0.03 规则,跨模式不可比 | — |
| — | — | **Σ各通道当量 = poolTotal**(由构造保证) | OK:global 23,785,228 + madness 31,483,657 + atkadd 51,781,995 + text 49,435,387 + given 6,188,292 + talent 14,868 = 162,689,427 ≈ poolTotal 162,689,426.88 |

### 6.2 插件侧守卫(出错时表现为计数而非静默)

- `ClauseStatusRun`/`FoldStep.MaxSteps` 上限 → `CalcBreakdown.FoldDropped`(`Contribution.cs:326` 计入 `FoldDropped*`)。
- `Num()/Share()` 把 NaN/Inf 强制写 0(`Contribution.cs:263-273`):**宁可写 0 也不写非法 JSON**。
- 无构成数据时 `ContributionResult.Usable=false`,UI 显示「不可用」而不是 0(`Contribution.cs:140-144`、`ContributionSession.cs:9-11`)。
- atkadd 的**13** 个计数器(1.7.8 新增 `selfByKey`/`selfByNameFallback`/`nameCollision`/`ownerUnknown`)全部写进根 `atkAdd`(§2.3),且 1.7.8 起有恒等式闸门(§9.5);**1.7.42 起再 +2 个只统计的计数器**(`grantFellBackToHolder`/`selfBecauseRefUnmodelled`,老导出没有、出现才校验)。
- `paramOwners` 有恒等式 `entriesTotal == entryReads + entriesDropped` 与 `mismatch`(1.7.6 实测 0)。

### 6.3 ⚠ 已发现的断言不一致

1. ~~`knownLimits` 有两套措辞~~ → **已消除**:插件段与离线核心现在都是**同样 6 条逐字节相同**的文案(含 `totals.dealt and the per-event sum differ by ~0.05%` 那条),字典 §7 的示例也是同一份。
2. ~~字典示例 `knownLimits` 是旧文案~~ → 字典现在就是这 6 条。
3. `Rows.cs:306-312` 的注释仍写「值**不带**千分位;带千分位会逐行漂移」——1.7.6 起已改为带千分位 + 等宽字体,**注释过期**。

---

## 7. 实测样例(1.7.6 最新一场,可直接当口径基准)

`battle_411001_20261004_115417.json` · 1.7.6 · 411001 · 119.07s · Lose · 6182 击

```
totalDamage = 190,889,625 = analyzableDealt 190,889,625 + 未归因 0
attributedDamage = 190,889,625   creditedShare = 1.000000   unattributedShare = 0
倍率池 poolTotal = 162,689,426.88(占可分析伤害 85.23%)
折叠 31,681 = 已解析 31,681 + 未归因 0;无构成命中 1
totals.dealt = 190,984,342(与可分析差 -94,717 = 该场 outsideTeamDealt;1.7.8 起由 damageLedger 精确给出,gap=0)
```

| 角色 | 基础 | 自身规则 | 辅助 | 总贡献 | 占比 | 直接伤害 | 直接占比 | 命中 |
|---|---|---|---|---|---|---|---|---|
| ルナリス | 173,406 | 0 | 51,781,995 | **51,955,401** | 27.22% | 347,789 | 0.18% | 44 |
| マッドシーカー | 7,838,203 | 6,496,300 | 28,642,840 | 42,977,343 | 22.51% | 27,184,075 | 14.24% | 1800 |
| ネーフェ＝ジアー | 7,097,166 | 23,817,263 | 0 | 30,914,429 | 16.19% | 56,189,789 | 29.44% | 482 |
| メアリー | 1,792,706 | 23,832,895 | 0 | 25,625,601 | 13.42% | 54,527,319 | 28.56% | 963 |
| ルゥ=ルルサ | 2,780,182 | 2,400,543 | 16,532,983 | 21,713,707 | 11.38% | 12,924,560 | 6.77% | 1107 |
| エヴァラス・フラウ | 3,346,060 | 7,766,699 | 0 | 11,112,759 | 5.82% | 21,025,193 | 11.01% | 186 |
| テトラ | 5,048,867 | 1,403,042 | 0 | 6,451,909 | 3.38% | 18,430,523 | 9.66% | 1443 |
| 生ける炎 クトゥグア | 103,735 | 0 | 0 | 103,735 | 0.05% | 199,195 | 0.10% | 131 |
| クトゥグァ砲台(*) | 9,937 | 7,434 | 0 | 17,370 | 0.01% | 30,591 | 0.02% | 13 |
| クトゥグァ砲台R(*) | 9,937 | 7,434 | 0 | 17,370 | 0.01% | 30,591 | 0.02% | 13 |

**怎么读这张表**:`ルナリス` 只打出 347,789(0.18%),但**总贡献第一(27.22%)**,因为队友的攻击力加算全部由她给出。离线逐条核对:`kind=atkadd` 的 16 条规则**全部** ownerName=ルナリス,`Σ当量 = 51,781,995.190` 与她的 `assistCredit = 51,781,995.190` **相等(差 2.6e-7)**,她名下**没有**任何非 atkadd 规则 —— 她的总贡献 **99.67% 来自 atkadd 通道**。【离线重放】

规则当量前 5:

| 规则 | 通道 | 侧 | 持有者 | 命中 | 当量 |
|---|---|---|---|---|---|
| 母なる変異の飛沫 | global | vic | マッドシーカー | 4299 | 23,785,228 |
| 狂気(受击方) 被伤害×1.50 | madness | vic | ルゥ=ルルサ | 3268 | 18,062,727 |
| 攻击力加算 Actual+300(…)+Rate+10+Rate+400+Rate+7 | atkadd | atk | ルナリス | 1200 | 16,308,231 |
| 狂気 与伤害×2.50(狂気比250) | madness | atk | メアリー | 900 | 13,420,930 |
| 攻击力加算 Actual+200(…)+Actual+300(…)+Rate+10+Rate+400 | atkadd | atk | ルナリス | 292 | 11,101,562 |

最大辅助关系:`ルナリス → メアリー 18,494,209`(963 折叠),`マッドシーカー → ネーフェ＝ジアー 10,480,917`,`ルナリス → ネーフェ＝ジアー 10,066,037`。

**`residualBuckets` 提醒**:6,182 击里 **5,128 击的 M=1**(没有任何 fold)。也就是说**多数命中不参与分池**,贡献表只重分配了「有倍率的那部分」;而 85.23% 的伤害落在池里,说明倍率主要集中在大额命中上。【离线重放】

---

## 8. 复现命令(以后每次分析照抄)

```powershell
# python(本机)
$py = 'C:\Users\24134\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
# 工作目录必须是 _dpsm_work(contrib 是包)

# 1) 全流程:文本报告 + 离线 JSON(默认取最新一份非训练导出)
& $py -m contrib.run --json _review\new.json --text _review\new.txt
# 指定文件:
& $py -m contrib.run ..\BepInEx\plugins\DpsMeter\exports\battle_411001_XXXX.json --json ... --text ...

# 2) 文件里的 contribution 段 vs 离线复算(逐字段,唯一的一致性判据)
& $py -m contrib.crosscheck ..\BepInEx\plugins\DpsMeter\exports\battle_411001_XXXX.json

# 3) 恒等式 I1–I10 -> contrib\reports\report_*.json
& $py -m contrib.validate

# 4) 其它:规则普查 / 旧版对比 / 同批对比 / 1.5.5 金标
& $py -m contrib.rule115_census; & $py -m contrib.legacy_diff; & $py -m contrib.compare
& $py -m contrib.tests.test_golden_155; & $py -m contrib.tests.test_samples

# 5) 结构守卫集合(在 _dpsm_work 下)
& $py check_export_schema.py --selftest   # 32 例
& $py v150_validate.py; & $py check_fact_signature.py; & $py check_docs_123.py; & $py refactor_final_check.py
```

**纪律**:导出文件是**唯一**的一手证据;任何结论先问「哪份文件、哪个字段」;改动前后各跑一次 crosscheck + validate。

---

## 9. 审查发现(6 个只读 subagent 的交叉核对)

本节由 6 个只读 subagent(S1 命中→fold 构造 / S2 归属与分池数学 / S3 导出对账口径 / S4 UI 呈现 / S5 验证证据链 / S6 文档一致性)的独立审查汇总,并由我逐条复核。
标记:`✅我复核` = 我用代码重读或离线重放亲自证实;`⚠待复核` = 只有 subagent 给的文件行,我未独立验证。

### 9.1 会直接改变数据解读的(高)

| # | 发现 | 证据 | 对分析的影响 |
|---|---|---|---|
| 1 | **贡献表只覆盖「我方 team 1 且攻击者可解析」的命中**;排除的击**自 1.7.8 起由 `damageLedger` 计数**(`outsideTeamHits/Dealt`、`unknownAttackerHits/Dealt`),此前段内没有任何计数 | `Contribution.cs`(计数后 `continue`)、`ContributionSession.cs:142`(team 写死 1);✅我复核 | 实测训练场 1.7.5:`analyzableDealt 4,351,950` vs `totals.dealt 7,024,899` = **−38.05%**,而 `creditedShare` 仍报 `1.0`。**纪律:看 `overallAttributedCoverage` 而不是 `creditedShare`**;差额的构成看台账三桶 |
| 2 | ~~`totalDamage = analyzable + unattributed` 定义错误~~ → **已修(P0-B,1.7.8)**:`totalDamage = analyzableDealt`,`attributed + unattributed == analyzableDealt` 成为守恒式;新增 `producer`/`damageLedger`/三个覆盖率,并对 1.1 文件单独门控 | `Contribution.cs`(AppendJson)、`contrib/report_json.py`、`check_export_schema.py`;✅我实证:`check_export_schema --selftest` **45/45**、probe 的 P0-B 断言全过 | 语料 13/13 份 U=0,所以旧写法从未被发现;**1.1 的 16 条新用例各自能失败**(含「用旧约定写 totalDamage」) |
| 3 | ~~quest 700817:59 击的 `knownMult=2` 但 `calc.fold` 为空~~ → **本条已撤回**:那 59 击的 ×2 是 **`attrMult=2`(属性相性)**,而属性倍率**按设计不进 fold**,「M=1、无池」是正确行为 | `battle_700817_20261004_114821.json`;✅重放(59/59 全部 `attrMult=2, dealtMult=1, takenMult=1`) | 判定「漏折」必须用 **`prod(fold) ≈ dealtMult·takenMult`**(排除 `attrMult`);`knownMult` 含属性倍率,不能拿它比。详见 §9.7 |
| 4 | **1.6.0 那一份必然对账失败,而默认闸只查最新一份** | `battle_411001_20261004_015919.json` 58 项 MISMATCH;`crosscheck.py:214-219`;✅我批量复核 26 份 | `factor` 在 1.6.0 及以前被截成 4 位小数(`FoldStep.cs:79-86`,1.6.1 改往返精度)。**该文件与其他 1.5.x 文件的 contribution 数字不可当基准**(见 §5) |
| 5 | ~~不可信配对的 fold 照样进入归属~~ → **已量化(P0-C,结论:无影响)**:`Contribution.Compute` 确实不消费 `PairTrusted`,但**域内没有不可信配对** | ✅我独立重放:411001_115417 域内(team1+calc)6,181 击里 `pairTrusted=false` = **0**;700817 = 0;9999_042458 域内 = 0(域外 team2 有 104 击)。P0-C 全量:A 口径与 B(=只用可信配对)**逐字段全等**,poolDelta=0,排名不变 | S1 的「279 击」是**未按域过滤**的全语料计数,那些击在 `Contribution.cs:321` 就被排除了,从未进入归属。**结论:不需要把 `PairTrusted` 加进谓词**;若未来放宽 `:321` 的域,必须重跑 `pairtrusted_impact.py` |
| 6 | ~~1.7.6 列对齐仍不完整~~ → **1.7.7 已修**:`Fit` 改为按显示列截断,列宽/合计行/取整一并打包 | `Rows.cs:1155-1177`;✅我复核(§4.1),离线守卫 0 违规 + 自测反证 164 处 | 修复前:角色行 17.9%(25/140)、规则行持有者列 22.9%(78/340)超宽。**残留**:表3 的 `→` 未归一(表头与数据同量偏移,列间仍对齐) |

### 9.2 潜伏缺陷(当前语料未触发,配置或数据一变就会误伤)

| 发现 | 证据 | 触发条件 |
|---|---|---|
| `GivenTalent=false` 时 given fold 被登记进 `calc.fold` 但**没乘进链条** → `prod(fold) ≠ attrMult·dealtMult·takenMult`,base 偏小、池偏大,给出者拿到用户已关掉的倍率 | `Chain.cs:168` 无条件传 fctx、`Talents.cs:520-524` 无条件 `ctx.Add`、开关只在 `Chain.cs:174-175` | 关掉 General/GivenTalent。⚠推断(未实机) |
| 无 `IsFinite` 守卫:`factor=NaN` 时三层过滤全不命中 → `base=D`、份额全 0 静默;`factor=+∞` → NaN 份额最终被 `Num()` 写成 `0.00` 且不计数 | `Contribution.cs:332-343`、`:263-273`;设计评审 `REVIEW-phaseE-design.txt:298-299` 要求过 | ⚠推断(现网解析源都有界) |
| atkadd 的**多给出者**不满足边际语义:`f_g=P/(P−dP_g)` 对单个 giver 精确,但 ∏f_g ≠ `P/(P−ΣdP_g)`;池内守恒成立,逐 giver 分配不是「移除他后的伤害差」 | `AtkAddFold.cs:191`、`Contribution.cs:340/349` | 任何多 giver 命中(atkadd 占语料折叠量 26–48%)。**引用辅助数时应说「对数份额口径」而不是「边际贡献」** |
| ~~`self` 加算按**名字**判定~~ → **已修(1.7.8 / P1-A)**:改由 `giverKey == selfKey` 判定,key 缺失才回退名字**并计数**(`selfByNameFallback`),同名冲突计 `nameCollision` 且**不再静默丢进 baseCredit**;恒等式 `selfValues == selfByKey + selfByNameFallback` 已成闸门 | `AtkAddFold.cs:192-216`、`ExportService.cs`(4 个新计数器);实测 3 场 1.7.8:fallback=0、nameCollision=0 | 已闭合 |
| `MaxSteps=24` 只丢清单不丢乘积:M 用清单算,`foldDropped` 只导出不补偿 | `FoldStep.cs:179/217`、`Contribution.cs:337`、`CalcReconcile.cs:447` | 单次命中 >24 个 >1 因子(语料 0) |
| `_statusSnaps` 上限 256 且逐出最旧 → 快照丢失后回退 live 状态,静默破坏「用攻击开始时的状态」不变量,且**无计数** | `Status.cs:41,77-83` | 长战/多召唤。⚠推断 |
| atkAdd 抓取上限 40 条且**无溢出计数**:攻击力条目排在 40 个显示级条目之后就不进 atkItems | `Chain.cs:584-621` | 极端叠层。⚠推断 |
| `Contribution.cs:541` 的 `crit has no observation channel` 已过期:会心通道 1.5.0 起存在(`ExportService.cs:271-275` 三态),真实限制是**模型不消费 crit**、会心量留在 baseCredit | ✅我复核 `reconcile` 里有 `critObserved/critObservedYes/critInferred` 字段 | 任何引用 knownLimits 的分析 |
| 3 处数值格式化未走 `InvariantCulture` 会写出非法 JSON(逗号小数文化) | `ExportService.cs:165,262`;其余数值都传了 | 非 `en`/`ja` 文化。语料全为 `.` |
| 4 处字符串未走唯一转义规则,且 `JsonText` 不转义 0x09/0x0B/0x0C | `CalcReconcile.cs:379,388,406`、`ExportService.cs:233,243,263`、`JsonText.cs:18` | 名字/文本含 `"` 或制表符。语料 26/26 严格解析通过 |
| `AtkAddFold.SkippedOwnerNull` 是**死计数器**(只声明/重置/导出,从无自增点) | `AtkAddFold.cs:72,79`、`ExportService.cs:564`;✅我复核(全仓仅这 3 处) | 任何把它当「无主条目数」读的分析 |
| ~~授予型加算条目**按持有者合并成一行**、`ResolveGrantedAtkAdd` 再把这行的 `ByUnit` **整行改写**~~ → **已修(R92 / 1.7.42)**:`AtkAddFold` 让授予条目**按运行时键拆行**(分组键 = 持有者名 + `\u0001G` + 运行时键),每行只回答一个键;未被声明为授予的条目仍按持有者合并 | `Model/AtkAddFold.cs`、`Output/ContributionSession.cs` 的 `ResolveGrantedAtkAdd`、`Policy/AtkAddGrantPolicy.Match`(判定本身未改);新增只统计的 `atkAdd.grantFellBackToHolder` / `atkAdd.selfBecauseRefUnmodelled` | 同一持有者名下**多个运行时键**的授予条目(用户报「贡献更高的角色总输出反而低」的机制之一)。**代价**:`method` 升 `log-share/2`、`M = ∏f` 改变 ⇒ 与 1.7.41 及更早的导出**不可直接比较** |
| 离线 `contrib/` 仍实现 R92 **之前**的分组,`atkadd_sensitivity.py` 又直接拒收新导出 | `contrib/aggregate.py`、`contrib/report_json.py:35`、`contrib/report_text.py:32`(按持有者合并);`atkadd_sensitivity.py:358 if c.get("method") != "log-share/1":` | 用 1.7.42 的导出跑离线复算或敏感性工具(留 R93 同步)。`contrib/compare.py` 按 `method` 判可比,新旧两版会自动互斥,不会混算 |
| 敌方视角(team 2)无法计算 | `ContributionSession.cs:142` 硬编码 1 | 需要改代码 |

### 9.3 UI 层(影响读数,不影响算法)

| 发现 | 证据 | 影响 |
|---|---|---|
| ~~F5「上一场」可能指向更早的一场~~ → **已修(P2-A,1.7.8)**:新增 `ResolveContributionView`(`OverlayUGUI.Rows.cs:422`),非 live 时用 `Aggregator.History[0].Session` 重算并按场记忆;三个消费点(表格/roster 块/imgui)`OverlayCore.cs:180` 全部改道 | 为什么**不**在战斗结束调 `Invalidate()`:`_cache` 同时是「上一场」的唯一存储,清空会把「错场」换成「暂无战斗数据」。会话生命周期已核:`Aggregator.cs:379` 每场新建 session,`:480` 续场时撤下摘要 ⇒ `History[0].Session` 是该已完成场的稳定对象 | 修前:整场隐藏(F8)或停在 F6/F10 → F5 显示更早一场;修后:显示 `History[0]`。**仍需一局实机确认**(唯一离线无法替代的部分) |
| ~~表2 表头多出「主要规则」列~~ → **已修(1.7.7)**:悬空表头已删除 | `Rows.cs:611`(1.7.7 注释:「the header used to end with 主要规则, a column no data row ever filled」);`check_contribution_layout.py` 537 行 0 违规 | 已闭合 |
| ~~合计行 **88 列**~~ → **已修(1.7.7)**:合计行与表头/数据行同为 **85 列**,`未归因…%` 不再落在 `命中` 列起点 | `Rows.cs:544-566`、`:1215`;`check_contribution_layout.py` 441 行 0 违规 + 自测反证 164 处 | 已闭合 |
| ~~取整两套~~ → **已修(1.7.7)**:F5 金额列改用与 roster 贡献块相同的 `:N0`,同一个 double 不再在两个面上印出不同值;并且因为**四舍五入本身也不可加**,页脚现在显式写出残差,而不是暗示不存在 | `Rows.cs:366-371`(1.7.7 注释) | 已闭合 |
| ~~上一场图表的「未归属」恒为 0~~ → **已修(P2-A,1.7.8)**:`BattleSession.FromSummary:130-134` 从 `b.Session` 透传 `UnattributedDamage/UnattributedHits` | ✅我核过生命周期:每场新建 session(`Aggregator.cs:379`),续场时 `History.RemoveAll` 撤下摘要(`:480`),`ResetActors` 只作用于 live ⇒ 透传值稳定 | 修前 caption「未归属 0」→ 修后「未归属 273,702」(= 导出真值) |
| ~~字体取不到时重试节流失效~~ → **已修(1.7.7)**:失败分支不再清标志,3 秒窗口因此有效;告警改为一次(`_fontWarned`/`_monoWarned`),等宽字体路径另有 `_monoAttempted && unscaledTime - _monoLastTry < 3f` 的显式节流 | `Rows.cs`/`Pool.cs:99-105`、`:129-134`、`:141-149` | 已闭合 |
| ~~贡献面板被关掉时标题仍打「任务 0 0秒」~~ → **已修(P2-A,1.7.8)**:`view` 仍可为 null,但标题一律经 `ResolveHeaderBattle`,依次回退到 live session / `History[0]` | `Rows.cs:480/491`、`:457-473`;`check_p2a_summary_and_lastbattle.py` 模型重放:旧→0、新→411001 | 已闭合 |
| 键盘滚动(PgUp/PgDn/↑/↓)永远生效,无视 `CfgWheelScrolls` | `OverlayUGUI.cs:307` vs `:315-318` | 与设置说明冲突 |
| 图注按每 5 秒固定打格,图内 >60s 改为 10/15 秒 → 图注列出图上没有的刻度;且图注走比例字体、图内走点阵 | `Chart.cs:20-24` vs `OverlayChart.cs:170-175` | 图读不出准确时间 |
| `AxisLabel` 无上限:600 秒战斗约 700 字符塞进 560 宽面板,且面板无 `RectMask2D` | `Chart.cs:19-26`、`Rows.cs:99`、`OverlayUGUI.cs:145-146` | 轴注冲出面板 |
| `OverlayUGUI.cs:20-22` 注释称「内容变了才刷新」,实际每 0.25 秒无条件刷新;`OverlayUGUI.Chart.cs:106-132 ChartSeries` 是死代码 | 注释与实现不符 | 仅误导维护者 |

### 9.4 文档与代码的口径冲突(S6;两条我已复核)

- ~~**`DpsMeter-文档索引.md:21` 的 SHA256 是错的**~~ → **已修**:索引现在写的是当前部署值(`F3F73C81…` / 1.7.9),不再是 `C1A4F8C1…`(那是 `DpsMeter.dll.1.7.0.bak`)。
- ✅ **`Plugin.cs:349` 的设置说明仍是旧语义**(「bounded at 64 entries/read」):rev2 后每条都读 3 个廉价整数,只有 owner getter 受 64 预算,另有 20000/场预算;字典反而写「已写进设置说明」。
- ~~仍称「攻击力加算未拆 / 留在 baseCredit / 尚未实现」~~ → **已全部同步(P1-B,1.7.9)**:`CONTRIBUTION-DATA-DICTIONARY.md` §8/§11.0/§11.4、`DpsMeter-文档索引.md`、`HANDOFF.md`、`PROJECT-DIRECTION-AND-IMPLEMENTATION-PLAN.md` 均已改为「队友给的加算经 `kind=atkadd` 归到给出者(1.7.4+);只有自施加留在 baseCredit」。
- ~~量级仍是废口径~~ → **已修**:字典 §11.4 与索引的「12–14M / 5.7–6.6%」已改为实机 1.7.4 = ルナリス assist 51,230,121(25.14%)、全队 assist 51.52%。
- ~~语料计数过期~~ → **已修**:索引/HANDOFF 已改为 **29 份**,并列出 quest 700817 与 9999 训练场。
- 强度低报:自测写 9/9 或 17 例(实 **32/32**)、探针写 74/95(实 **179** 个调用点)、源码写 61/64(实 **68/65**)。
- ~~`knownLimits` 两套措辞~~ → **已收敛**:插件与离线都是**同样 6 条**,且那句过期的 `crit has no observation channel` 已不在插件文本里;字典示例同步(见 §9.2 与上一条)。
- 字典 §11.2 缺 `entriesTotal`/`ownerGetters`/`errors`,`entriesDropped` 的解释仍是 1.7.2 语义。
- ~~`schemaVersion` 三处不一致~~ → **已收敛**:插件/离线/字典统一 `1.1`,`producer` 区分实现,且有 `check_export_schema.py` 按段内 `schemaVersion` 门控(见 §1)。
- 进度句与内部矛盾:`HANDOFF.md:70` 部署表停在 1.5.5、`:136/143-158` 仍列已结案问题、`:325-327` 仍写已撤回结论;索引 `:96-97/111-113` 说 E 待部署、F/G 未启动。

### 9.5 验证闸门的盲区(S5 实测)

| 盲区 | 位置 | 后果 |
|---|---|---|
| `refactor_final_check.py` 对非 UTF-8/损坏**只 print**,唯一 exit 1 是版本不一致 | `:33-41` vs `:80` | 它自称的完整性守卫在真实事故场景(2026-10-03 的 Program.cs 事故)下**exit 0** |
| `contrib_cs/`、`enum_probe/` 与所有 `.py` 不在扫描范围 | `:16 CS_DIRS=['src','recon_probe','test']` | 同一类写坏发生在别处无人发现 |
| `crosscheck` 在 `contribution` 段**缺失时视为通过**(`ABSENT` → exit 0) | `crosscheck.py:42-44,233-235` | 段被改名/停写 = 闸门静默消失;语料里有 13 份正是 ABSENT(该闸门在那 13 份上从未生效) |
| `crosscheck` 算了 `validate.check` 却**不消费其 ERROR** | `:46` vs `:149-151` | Python 核心恒等式崩坏而插件与其同源一致时,仍报 OK |
| `check_fact_signature.py` 的 `STARVED` 也 exit 0;cap 常量(2400/900)与 C# 无绑定;声称「selftest 会发现 cap 变化」是假的 | `:45-47,177-188,250-255` | 覆盖率失真不报错 |
| `v150_validate.py` 的 KPI 基线分支在当前语料下**不可达**(pre-1.5.0 = 0 份) | `:155-199` | 「KPI 不下降」目前是空话 |
| `test_golden_155.py` 文件缺失即 SKIP + exit 0 | `:42-44` | 唯一真实数据回归钉会静默消失(该项目有清空 exports 的历史) |
| 训练场(9999)的 sub-unity 只有 WARN,无真实数据断言 | `validate.py:63-65`、golden 只对 411001 断言 0 | sub-unity 语义改错零红灯 |
| ~~**atkAdd 的 9 个计数器没有任何闸门或恒等式**~~ → **已修(1.7.8)**:共 **13** 个计数器,恒等式进闸门(§9.5 更新表) | `ExportService.cs` 写入 + `contribution_gate.atkadd_section_reasons` | 已闭合 |
| `evidence_153live.py` / `verify_155.py` / `contrib_recon_155*.py` 无断言、恒 exit 0 | 各文件 | 只有人眼能发现问题 |

**§9.5 更新(1.7.8 / P0-A 已落地)** —— 上表是「发现时的状态」,以下是关闭情况:

| 盲区 | 现状 | 证据 |
|---|---|---|
| 当前版本缺 `contribution` 段算通过 | **已修**:≥1.6.0 缺段 = `DATA_MISSING` exit **3**;1.5.x 明确 `LEGACY_NOT_APPLICABLE`(打印原因,不是 PASS) | 实测:删段的 1.7.6 导出 前 `EXIT 0` → 后 `EXIT 3` |
| crosscheck 不消费 validate 的 ERROR | **已修**:`validateErrors=[I3]` → `ERROR exit=1`;`validate.py` 补了入口 | 实测(抹掉 `atkKey`) |
| golden 缺失静默 SKIP+0 | **已修**:`DATA_MISSING` exit **3** + 原因 | 实测(`--export` 指向不存在路径) |
| FACT STARVED / cap 漂移只打印 | **已修**:cap 与 `FactStore.cs` 一致性成必失败检查(漂移 → `EXIT 1`);STARVED → `VERDICT: FAIL EXIT 1`;无输入 → **3** | 实测(合成 3000 类) |
| atkAdd 计数器无任何闸门 | **已修**:`emitted == 非空 calc.atkAdd 行数`(全档);折叠关系用**域内**等式;1.7.8 起再加 `selfValues == selfByKey + selfByNameFallback` | 实测 411001 6,006==6,006、9999 域内 **34==34**;域外行只出 NOTE。集成时抓到的域外误报已修,`--batch` 最终 `ERROR 1`(仅已知 1.6.0) |
| 训练场与普通任务同口径 PASS | **已修**:9999 = `LEGACY + not_comparable`;P0-D 独立给出 full/partial/not_comparable 三分类 | `contribution_applicability.py`(26 份时 10/9/7;29 份 = **12/9/8**) |
| `refactor_final_check.py` 损坏只 print | **未修**(仍只 print,唯一 exit 1 是版本不一致) | 待办 |
| `v150_validate.py` 的 KPI 基线分支不可达 | **未修**(pre-1.5.0 语料为 0) | 待办 |
| 9999 的 sub-unity 只有 WARN | **未修**(但仍被 `not_comparable` 拦住跨场比较) | 待办 |
| `evidence_*` / `verify_155.py` 无断言 | **未修** | 待办 |

新增回归(1.7.9 核对后的实况):`contrib/tests/test_gate.py` **59 条**、`check_export_schema.py --selftest` **52 条**、`check_fact_signature.py --selftest` 18 条、`check_golden_155.py` 18 条、`contrib/tests/test_samples.py` 13 条、`contribution_applicability.py --selftest` 18/18、`pairtrusted_impact.py --selftest` **11 条**、`check_given_fold_coupling.py` 17 项 + 自测 6/6、`check_live_log.py` 自测 PASS。集成后核对的闸门:17 个 Python 闸门 + C# `recon_probe`,全部通过;唯一非零是 `crosscheck --batch` 的已知 1.6.0 一份(`{ERROR:1, LEGACY:15, PASS:10, WARNING:3}`)。
### 9.6 复核分歧与我的裁定

| 分歧 | 各 subagent | 我的裁定 |
|---|---|---|
| 带 `contribution` 段的导出份数 | S2 说 14,S3 说 11,S4/S5 说 13 | **13 份**(1 份 1.6.0 MISMATCH + 12 份 OK),13 份 ABSENT,共 26 —— 由我对 26 份逐一跑 crosscheck 定案(§5) |
| F5 表行宽 | S4 说 83/86 | 未计行首 2 空格;计入后 **85 / 88**,与 §4 一致,不矛盾 |
| 700817/9999 的 `prod(fold) ≠ 乘法` | S2 说 700817 3/33、9999 7/127 | **修正了两次**:第一次我读成「59 击漏折」;第二次按 `NEXT-STEPS §0.2` 的提醒重放,**证明那 59 击全是 `attrMult=2`**。正确判据下 411001/700817 **0 处违规**,9999 仅 16 处且最大偏差 2.06e-3(乘数只写 3 位小数的舍入)⇒ **语料内不存在漏折**(§9.7) |
| `quest 700817` 的 `hits` 与 `dmgEvents` 缺口 | — | 实测 `contribution.hits = 233` vs `reconcile.dmgEvents = 285`,差额 52 击 = 我方外/攻击者不可解析(§9.1-1 的同一个洞) |
| `attacker_default` 出现频率 | S3 说它是「最大项之一,占 ~1/4 折」 | **错**:我取了全部 13 份的 `reasonCounts`,`attacker_default` **出现 0 次**;S3 把 `ability_holder_attacker`(71,833 折)误当成兜底 |

### 9.7 更正记录:700817 的「漏折」其实是属性倍率(2026-10-04)

依据 `_dpsm_work/CONTRIBUTION-REVIEW-NEXT-STEPS.md` §0.2 的提醒重新核验,推翻了本报告 §9.1-3:

- 我先前的判定:700817 有 59 击 `knownMult=2` 而 `calc.fold` 为空 ⇒ 判为「漏折、池为 0」。
- **更正**:逐击重放这 59 击,**全部** `attrMult=2, dealtMult=1, takenMult=1`。`attrMult`(属性相性)在 `CompositionProbe.Chain.cs:116` 就**明确不进 fold** —— fold 只装规则/能力倍率。所以「M=1、无池」是**设计如此**,不是缺陷。
- **正确判据**(以后一律用它):`prod(calc.fold) ≈ dealtMult × takenMult`,**排除 `attrMult`**。`knownMult` 含属性倍率,拿它跟 fold 乘积比会得到一个看似确凿的错误结论。

用正确判据重放(离线,本机):

| 导出 | 版本 | dmg+calc | 违规(>1e-3 相对) | attrMult≠1 | 最大相对偏差 |
|---|---|---|---|---|---|
| 411001_115417 | 1.7.6 | 6264 | **0** | 0 | 3.78e-4 |
| 411001_041309 | 1.7.4 | 5562 | **0** | 0 | 3.78e-4 |
| 411001_235204 | 1.5.5 | 5601 | **0** | 0 | 3.78e-4 |
| 700817_114821 | 1.7.6 | 284 | **0** | 62 | 2.22e-16 |
| 9999_042458 | 1.7.5 | 614 | 16 | 16 | 2.06e-3 |

- 3.78e-4 / 2.06e-3 来自**序列化精度**:`attrMult/dealtMult/takenMult/knownMult` 只写 **3 位小数**,而 1.6.1+ 的 `fold[].factor` 是往返精度;参与相乘的因子越多,相对误差越大。**不是漏折。**
- **结论:语料内不存在「倍率没进 fold」的漏折。**
- 方法论教训(与 SESSION-STATE §7.2.90(B) 属同一类):**用错字段做判据**会产出看似确凿的错误结论。凡做「A ≠ B」的判定,先确认 A 与 B 的定义域是否相同。

**第二次同类更正(§9.1-5)**:S1 报「279 击 `pairTrusted=false` 进入归属」,我复核后确认那 279 击**在 `Contribution.cs:321` 就被排除**(域外 team2 / 攻击者不可解析),域内计数是 **0**。两次错误的共同根因完全相同:**没有先确认定义域**——第一次混了 `knownMult` 与 fold 的定义域,第二次混了「全语料事件」与「模型真正消费的事件」。

**结论性纪律**:本报告的每一条「风险」在采纳前都必须写清**它在哪个域上成立**;域外的不算风险,域内的才进清单。

---

## 9.8 1.7.9 集成记录(2026-10-04,实机三场之后)

三场新战斗(`battle_411001_20261004_134524` / `_134853` / `battle_9999_20261004_135214`,插件 1.7.8)
使本报告的语料从 26 份增至 29 份。三份都是 **schema 1.1** 的真实数据,于是此前只能用合成文件验证的
契约第一次有了实机样本。

### 9.8.1 三份新导出的台账恒等式(实测,全部精确)

| 导出 | totalsDealt | analyzable | outsideTeam | eventSumAll | unknownAttacker | gap |
|---|---|---|---|---|---|---|
| 411001_134524 | 195,026,518 | 194,904,570 | 121,948 | 195,283,574 | 257,056 | 0 |
| 411001_134853 | 200,853,545 | 200,752,131 | 101,414 | 201,159,315 | 305,770 | 0 |
| 9999_135214 | 10,710,019 | 7,467,581 | 3,242,438 | 11,345,618 | 635,599 | 0 |

`events = analyzableHits + outsideTeamHits + unknownAttackerHits` 三场全部成立。
`attributedDamage + unattributedDamage == analyzableDealt` 三场全部成立,且
`contribution.unattributedDamage = 0` —— **1.7.6 也是 0**,所以 1.1 没有改这个字段的含义(见 9.8.3)。

### 9.8.2 机内日志与导出互为独立证据(新闸门 `check_live_log.py`)

`BepInEx/LogOutput.log` 自带机器侧陈述:`Battle end: result=R dur=D idle=… quest=Q actors=N unattributed=U(xH)`、
`Exported full battle data -> <path> (N characters)`、以及每 5 秒一条 `[UI-DIAG]` 心跳。三场逐项与导出**完全一致**:

| 导出 | 机器行 | 导出 totals | dur |
|---|---|---|---|
| 134524 | unattributed=257,056(x73) | 257,056 / 73 | 119.1 vs 119.07 |
| 134853 | unattributed=305,770(x76) | 305,770 / 76 | 119.1 vs 119.07 |
| 135214 | unattributed=635,599(x28) | 635,599 / 28 | 85.1 vs 85.1 |

`(N characters)` 是**字符数**而不是字节数(实测 `len(text)` 与日志完全相等,UTF-8 字节数更大)。
心跳还实测到 F5 页真实渲染:战斗中时长从 2 秒涨到 112 秒(显示 live 场),战斗结束后 `hist` 1→2,
标题为 `任务 411001 119秒` —— **不是「任务 0 / 0 秒」**。但心跳只登记首行文本,因此 1.7.9 给
`[UI-DIAG]` 增加 `unattrRow`(含 `未归因`/`未归属`/不可用的那一行),把「用户看过 caption」变成日志事实。

### 9.8.3 两条修正(1.7.9)

1. **`General/GivenTalent=false` 会制造自相矛盾的导出**(§9.2 首条):修前调用方只用开关决定
   `vicMod *= gv`,而 `ctx.Add("vic","given",…)` 在被调函数里**无条件**登记。实测(`GivenTalent=true`
   的 134524):2,894 击带 `kind="given"` 步,`prod(fold)` 与 `dealtMult·takenMult` 最大相对差
   **3.78e-4**(三位小数序列化),即**登记了就在乘积里**。1.7.9 把开关作为 `applyToChain` 交给被调函数,
   四个副作用同进同出;新增逐击 `calc.givenFoldOn`,并加守卫 `check_given_fold_coupling.py`(17 项 + 自测 6/6)。
   两个同族开关(狂気 出/受)本来就耦合在一处,**只有 given 这一个把登记放进了看不见开关的函数里**。
2. **`giveApplied` 一直是「条目数 + 击数」**:1.3.5–1.7.8 同一个静态量被两个单位各加一次。
   实测全部 29 份导出:`giveApplied == (kind="given" 折叠步数) + (带该步的击数)` **精确成立**(28/28 份非零;700817 为 0/0/0)。
   1.7.9 把逐击增量拆为 `giveFoldHits`,`giveApplied` 恢复为条目计数,并加闸门
   `contribution_gate.give_section_reasons`(历史文件只出 NOTE)。

### 9.8.4 又一次「定义域」更正(§9.1-5 / §9.2 的同类)

P0-C 的 T3 断言原为「**所有** 1.7.x 导出的域内不可信配对 = 0」。1.7.8 训练场导出
`9999_135214` 首次出现 **域内 12 击**(7 击带 fold),B 口径在该场会移动 **62.7391 / 842,871.87 = 0.007443%**。
两场普通战斗仍是 **0 击、0.0000 移动**。处理方式:把 T3 **限定为「非训练场」**(它才是闸门选择会带来
差异的域),并新增 **T3c**(域内不可信只出现在 pre-1.7 或训练场)与 **T4c**(把训练场的代价**量出来**并给上界),
而不是把断言删掉或放宽。**「A ≠ B」的判定必须先写清定义域**——这是本报告第三次因同一条纪律而修正措辞。

### 9.8.5 新增的跨段恒等式(1.7.9,语料全量实测)

```
totals.taken == totals.dealt + totals.unattributedDamage      ← 29/29 份导出
damageLedger.eventSumAll == totals.taken                       ← 3/3 份带台账的导出
```

第二条把台账钉在**游戏自己算的** `taken` 上:§12.3 其余恒等式比较的都是同一份事件表推出来的数,
自洽的漏账骗得过它们,`taken` 骗不过。两条都进了 `check_export_schema.py`(自测 52 例)。

### 9.8.6 任务适用性重跑(P0-D,29 份)

`contribution_applicability.py` 在 29 份上的分布 = **full 12 / partial 9 / not_comparable 8**
(26 份时为 full 10 / partial 9 / not_comparable 7)。三份新导出里两场 411001 进 `full`、
训练场 9999 进 `not_comparable`,`partial` 仍只有 700817(属性相性)。**没有出现新类别、没有档位翻转**。
两场普通 1.7.8 战斗的漏折检测 `leaks=0/0`;训练场 `foldIdentity` 13 处严格违规**全部**由三位小数序列化解释
(`violationsUnexplainedByRounding = 0`),与 1.7.5 训练场的 16/16 同因。

### 9.8.7 部署

插件 **1.7.9** / 386,560 B / SHA256 `F3F73C81…`(源码与部署 DLL 逐字节同一);
回退锚点 `DpsMeter.dll.1.7.8.bak` = `0B339836…`(386,048 B)。闸门:17 个 Python 闸门 + `recon_probe` 全通过,
`crosscheck --batch` = `{ERROR:1, LEGACY_NOT_APPLICABLE:15, PASS:10, WARNING:3}`(唯一 ERROR 是已知 1.6.0)。

---

## 9.9 1.7.10:一处「闸门伪运行」与一处诊断口径(2026-10-04,独立对抗复核发现)

这一轮不是新增功能,而是**修掉我自己在 1.7.9 引入/遗留的两个问题**,两条都由一个只读对抗复核发现:

### 9.9.1 `give_section_reasons` 在真实管线里从未运行(HIGH)

- **症状**:`giveApplied` / `giveFoldHits` 写在**根 `rosterAudit`** 里,而 `contrib/crosscheck.py` 把**根字典**
  传给了该函数,于是每次查表都是 None,整条检查退化成一条 `GIVE_COUNTERS_ABSENT` NOTE。它通过了
  自己的扁平字典单测,却在真实文件上一次都没跑过 —— 「一个从不运行的闸门」正是 P0-A 要消灭的那类东西。
- **修法**:传 `rosterAudit`;缺字段在 ≥1.7.9 上是 `DATA_MISSING` 而不是静默跳过;并新增**真实文件负控**
  (`test_gate` CASE3 五例,`64 passed`),把「篡改 → 必须 ERROR」钉在真实导出上。
- **口径同时收紧**:`giveFoldHits` 比较「given 因子乘积 ≠ 1 的击数」(互相抵消的条目会登记步数但不计入击数),
  且正文有丢步时只作为下界断言。

### 9.9.2 `[COMP]` 重算不遵守开关(MED,日志口径)

- **症状**:`CompositionProbe.Diagnostics.cs` 的 `[COMP]`「已识别倍率」重算:调用 `GivenTalentDamage` 时
  **不传 applyToChain**(默认 true)、无条件把 gv 乘进 mVic,也**不看** `Plugin.CfgMadness`;而它自己上方
  的注释承诺「日志永不与 `CalcBreakdown.KnownMult` 不一致」。它还**从未建模受击方 狂気 ×1.5**,
  所以任何受击者带狂気的命中本来就短了 1.5 倍。
- **修法(1.7.10)**:三条通道都对齐 chain —— given 走同一个 `GivenFoldApplies`、madness 看 `Plugin.CfgMadness`、
  受击方狂気用 chain 的同两个助手(`StatusBrief` + `SplitStatusList`)按 `Plugin.CfgMadnessVictim` 折叠。
  仅影响日志文本,**不改导出数据**(`measure:false`,本地 `dctx`)。守卫 `check_given_fold_coupling.py` 增 7a/7b/7c
  三项 + 3 个变异(现 20 项 / 自测 9/9)。

### 9.9.3 复核同时纠正的文档数字

- `giveApplied == 条目 + 击数` 在语料上成立的是 **28/28 非零文件**(第 29 份 700817 为 0/0/0),此前几处写成 27/27。
- `giveFoldHits` 写在 **`rosterAudit`** 里,不是根;`ROLLBACK-1.7.9.md`/SESSION-STATE 已更正。

### 9.9.4 部署

**1.7.10** = 386,560 B / `BF2F174A4059125376946ABCB0E3E4A9176E6B360CAB209078F219A95389AE85`;
回退锚点 `.1.7.9.bak` = `F3F73C81…`。

### 9.9.5 1.7.11:F5 分组与两条强制恒等式(用户提问驱动)

**用户问题**:「角色因为自身非团队性装备而造成的输出是否也应当计算在直接贡献之中,将一个角色的输出切割为多部分可能会导致误解。」

**结论**:数值上它**一直**算在该角色名下(`总贡献 = 自身 + 他人因你`),模型不需要改;会误导的是**版面**。

**为什么「基础 vs 自身规则」不是「自己打出的 vs 自己装备带来的」**:字典 §2.3 明写 `baseCredit` 含「攻击者的会心、
**自身**攻击力加算、未识别残差」;导出的 `knownLimits` 也写死 `self-granted addends stay in baseCredit` 与
`crit damage stays in baseCredit`。也就是说那条分界线是「**找不到具体规则可以开票 vs 找得到一条规则**」——
她的会心、自加攻、未识别残差留在「基础」,而神器「毒の短剣」的 ×1.15 被单列;两者在「算谁的」上同类。
把这一对拆成两列、又和「辅助」平排,读者读成「自身规则不属于她的直接贡献」是版面诱导。【实测:定义来自源码与字典】

**本场实测**(`battle_411001_20261004_144548`,1.7.10,可分析伤害 194,697,612):

| 角色 | 我打出(直接) | 基础 | 自身规则 | 辅助 | 总贡献 | 被队友分走 |
|---|---|---|---|---|---|---|
| ネーフェ＝ジアー | 60,185,329 | 6,471,267 | 24,225,402 | 0 | 30,696,668 | 29,488,661 |
| メアリー | 56,396,032 | 1,763,013 | 24,892,618 | 0 | 26,655,631 | 29,740,401 |
| マッドシーカー | 28,043,750 | 7,775,738 | 6,972,714 | 30,475,938 | 45,224,391 | 13,295,298 |
| **テトラ** | **19,210,488** | **5,048,014** | **1,442,501**(毒の短剣) | **0** | **6,490,515** | **12,719,973** |
| ルナリス | 352,442 | 173,406 | 0 | 49,308,447 | 49,481,853 | 179,036 |

- 误读代价 1:把「基础」当输出排名 → ネーフェ 647 万「赢」テトラ 505 万;真实打出是 **6,019 万 vs 1,921 万**,顺序与量级全错。
- 误读代价 2:把「总贡献」当输出排名 → 打出 **35 万**的ルナリス 靠 **4,931 万**辅助登顶。
- 全场:基础 **13.6%** / 自身规则 **34.7%** / 辅助 **51.7%** —— 总贡献一半以上是「别人因你打出来的」,两列都不能删。
- `receivedAssist` 在 1.7.11 之前**没有出现在任何界面**(`src/Ui` 全目录 grep `Received|受助|被分走` = 0 命中),
  读者看到「打出 1,921 万、基础只有 505 万」无法自证剩下的 1,272 万去哪了。

**改动**(`OverlayUGUI.Rows.cs`、`OverlayCore.cs`):F5 表 1 改为 `角色|总贡献|占比|自身|他人因你|被队友分走|直接占比|命中`
(仍为 **85 列**,与表头/合计行同几何),`自身 = baseCredit + selfRuleCredit`;F6 明细块第二行改为
`自身 X(基础 A + 自身规则 B)   他人因你 C   被队友分走 D`;IMGUI 回退渲染器同步;口径由三行改为四行。
**导出字段、`schemaVersion`、所有数值一个都没变**(唯一的数据侧变化是 `receivedAssist` 由可选升为**必需**)。

**验证**:`check_export_schema.py` 新增逐角色恒等式 `base+self+received == directDamage` 与 `receivedAssist` 必需项,
自测 52 → **54 例**(两条新负控都能红),全 32 份导出 0 问题;`check_contribution_layout.py` 全 32 份 / 634 行 **0 违规**,
并新增**渲染器↔副本漂移检查**(解析 C# 源里的列标签与宽度,自测用「11→12」的真实篡改证明会红);
`check_live_log.py` 由 ERROR 修为 exit 0 并顺带修了它自己的两个缺陷(见 §9.9.6)。

**部署**:见 §9.9.4 的格式 —— 1.7.11 = **387,072 B** / `36EC96D4DBD8E221ED554476C299BD8DB4C9A1220A2A923DB16BC7BB4888BC42`
(回退锚点 `.1.7.10.bak` = `BF2F174A4059125376946ABCB0E3E4A9176E6B360CAB209078F219A95389AE85`)。

### 9.9.6 顺带修掉的两个守卫缺陷(**都不是 1.7.11 引入的**)

1. `check_live_log.py` 用**行内第一个数字**当 `unattrRow` 的值。F6 明细块的合计行是
   `合计 194,697,612   未归因 0(0.00%)   命中 5,493   倍率池 168,197,251`,于是它把 **合计** 当成 in-domain 未归因,
   把一块印着正确 0 的面板判成 ERROR。已改为**取标记之后的数字**,并加两条真实格式的自测(F6 合计行=0 → PASS;改成 7 → ERROR)。
2. 同一守卫把 `敌方总伤害 X   未归属(无法归一敌方) N   (设置可关闭敌方栏)` 也当成「会话未归属总量」去比对导出。
   该行的 N 是**当时实时值**(1.7.10 实机日志里从 0 长到 106,529,而那一场的导出是 325,381),比对必然失败。
   已改为:只有带命中数 `(xN)` 的行才参与比对(那才是会话总量),其余只记一条**不可核验**警告(exit 0),不冒充通过。
   修后实机日志:82 帧与导出一致、16 帧因缺命中数而**明确标注不可核验**,闸门 exit 0。
---

## 10. 待实测 / 未闭合清单

1. **F5 页在实机上的最终对齐**:离线守卫已证 1.7.7 下 **0 违规**(1.7.6 语义 164 处),但仍需用户重开游戏看一次(唯一无法离线替代的验收)。
2. 等宽字体是否真的取到:日志标记 `[DpsMeter][UI] monospaced table font created OK`(成功)/ `[DpsMeter][UI] no monospaced CJK font (NSimSun/MS Gothic/SimSun); the contribution table stays proportional`(失败回退)。
3. `potential_skill_data.asset` / `passive_skill_data.asset` 尚未 dump:潜在/被动技能(+200/+150)的**显示名**缺失,归属本身不受影响。
4. 1.5.3–1.5.5 共 8 份导出**没有** contribution 段:离线复算可用,但无法验证与原内存值的一致性(见 §5)。
5. 自己给自己的攻击力加算仍留在 `baseCredit`(1.7.6 实测该场 `selfValues=7003`):口径正确。**1.7.8 起可观察**:self 改由 actor key 判定,并导出 `selfByKey`/`selfByNameFallback`/`nameCollision`/`ownerUnknown`(三场 1.7.8 实测 fallback=0、nameCollision=0,即 key 判定 100% 覆盖)。
6. ~~F5「上一场」指向哪一场~~ → **代码已修(P2-A,1.7.8)**,并且**已有实机旁证**(§9.8.2):1.7.8 三场的心跳显示战斗中 F5 跟随 live 场(2→112 秒),战斗结束后 hist 1→2、标题为刚结束那场(`任务 411001 119秒`),机器侧 `unattributed` 值与导出一致。**仍未直接观察到**:整场停在 F6/F10 或按 F8 隐藏后开 F5 时,「上一场」caption 那行**文字**(用户这三场没按过 F6/F8/F10,心跳当时也不登记该行)。1.7.9 已把该行并进 `[UI-DIAG]` 的 `unattrRow`,所以**下一场只要打开一次 F5/F6 就能自动核对,不需要为此专门打一场**。
7. ~~`pairTrusted=false` 的 279 击影响~~ → **已量化并结案(P0-C)**:域内 0 击,不需要改谓词。**同时否决一个诱人的做法**:`PairCorroborated` **不得**当**归属**闸门 —— 它只占 0.1%–3%,用它过滤会保留 A 口径池的 **0.013%**(ルナリス 51,955,401 → 368,775,排名 1→7),制造伪排名差。「未获佐证」≠「配对错误」。(**R101 / 1.7.53 补充**:R101 放行的是**记录采信**闸门 `CalcBreakdown.PairTrusted` —— 佐证的 `live-age` 也算记录可信、可触发 `RecordContradictsComposition`;这与「不得当**归属**闸门」不矛盾,因为 `Contribution.Compute` 至今不读该旗标。语料量测 659 份 / 507,951 条 `dmg` 命中里 `live-age` 15,290 条、其中仅 **6** 条被佐证,且记录侧与合成侧 hitType 同为 2 ⇒ `wouldReject = 0`。)
8. ~~`GivenTalent=false` 的真实导出形态~~ → **已由代码契约 + 数据结案(1.7.9,§9.8.3)**:开关关闭时不再登记 fold、不再计 applied,`prod(calc.fold)` 与 `dealtMult·takenMult` 因此在两种设置下都一致;逐击 `givenFoldOn` 让人能从**任何**一份将来的导出判断当时用的是哪套理论。**不再需要改配置专门打一场**;若将来真有 flag-off 导出,`contribution_applicability.py` 的漏折检测与 `give_section_reasons` 会同时给出红灯。
9. **非 CJK Windows 的等宽字体回退**:需另一台机器确认日志与列对齐(缓存节流在失败路径失效,见 §9.3)。
10. **敌方视角(team 2)贡献**:需改代码,当前不可算。

> **部署状态(R57 起)**:DLL = **C1DBBD8F**…(433,664 字节;战斗编号 battle-ref/1 + 精确选场 `battle_select.py`;**引用绑定持久导出**,不再指向会被轮转删掉的证据副本);上一版 **F6948470**…(433,664 字节)备份于 `_dpsm_work/deploy-backup/pre-r57-F6948470/`,更早在 `pre-r56-390C1340/`、`pre-r55-76CEAC00/`、`pre-r54-3A89D30A/`、`pre-r53-AA836C06/`、`pre-r52-28B8CCAF/`,基线 **36EC96D4**…(387,072 字节)在 `baseline-1.7.11/`,回退为一条 Copy-Item。
