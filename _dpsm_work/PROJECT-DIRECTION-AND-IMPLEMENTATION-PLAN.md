# DpsMeter 项目总方向与实施计划

> 用途：作为后续智能体分工、实现、审查和验收的统一依据。
> 当前基线:**源码/构建/线上 1.7.64**(R116 上线:线上 DLL `66264B69…`,619,520 B,备份 `pre-r116-E9FDD125`;`overflowCensus` 升 `1.1`/`published-vs-landed/2` 新增 `legacyPublished`+`lifeHealed`,`OverlayUGUI` 战末/缩放重绘图表,`giveTalentRaw` 新增 `shareTrackedScans`/`shareFallbackScans`,`check_export_schema.py` 补全全部 1.7.63/1.7.64 守卫 `--selftest` 134,`negative_control.py` 并行去抖动 + `[BUILD-ERR]` 分离,`battle_model.py` 新增 `--backtest`,`n0_acceptance.py` 47 条命令 / 79 条检查;contribution 1.2 / takenBreakdown 1.1 / skillTimeline 1.0;用例 1920 / 147 组、变异 354、语料 986)。此前 1.7.63(R115/R115b:线上 DLL `E9FDD125…`,619,008 B,备份 `pre-r115b-8974C1D7`;落地 R113 异 `gi` 重复赋予去重 + R114 溢出改记落地值 `nominal - overflow` + R112 离线 `log-share/2` 0 mismatch + 三批工程/性能优化 + 手动 AI 战报简报 P1 `battle_digest.py` 与只读 P2 `actors[].survival`/`profile` 及 5 张主表 + `profile.skills[]` 与 `skillTimeline.enemyRows[]`;用例 1913、变异 351)。此前 1.7.62(R113+R114 探针轮:线上 DLL `DEA8E934…`,599,552 B;`calc.fold[]` 的 given 步带 `gi`/`cond`/`tptr`/`tdptr`、`giveTalentRaw` 条目带 `tptr`/`tdptr`、新根键 `givenCopies`、新导出段 `overflowCensus`(`schemaVersion` 1.0 / `published-vs-landed/1`);**不改任何已发布数值**(contribution 1.2 / takenBreakdown 1.1 / skillTimeline 1.0);用例 1891(144 组)、变异 343、schema selftest 119、语料 889;**下一步**:用户打一场竞技场后由新导出定 R113 去重键(同 tid 不同 `gi` 只折一份)与 R114 口径(nominal / landed),再改记账并复测。R111:导出新增 `skillTimeline` 段(`schemaVersion` 1.0 / `skill-activation/1`,audit only;每行一个(单位, 技能, 类型),`t[]` = 战斗钟上的发动时刻、`merged` = 冷却内并进的次数、`tries` = 没执行的调用数、`desc` = 发动时读到的 `Skill.Description` —— 主数据表没有奥义/特殊文本),`check_export_schema.py` 自 1.7.61 起要求该段并校验类型/非负/截断;用例 1852→1875(143 组)、变异 333→339;DLL `D0546FEF`;语料 738;验收 `acceptance_r111` = 44 条命令 / 76 条检查 / 0 项不一致(R106 清库后遗留的 7 项自检夹具已回落到冻结快照 `batch_inputs/rf0`,given-coupling 的「ctx.Add 恰好一次」已按 R102 的两条登记家族修正);**实机已验证**(两场 1.7.61:rows 14 / attemptRows 5、`cmd=Σn+Σmerged`、`tries=ΣattemptRows.count`、14 行 desc 全非空、9999 场 rows=0 但 foreign=35;problems=0;证据包 verify PASS);**既有遗留**:离线核心仍 `log-share/1`,插件自 1.7.42 起 `log-share/2` ⇒ crosscheck 报 `MISMATCH contribution.method`、eligibility 判 `actor_credit` REJECTED,拟作 R112。R110:`contribution.actors` 的三项恒等式漏了「未归属份额」—— `Contribution.Compute` 里 `owner == null` 的 fold 只进 `st.Unattributed`,不进 `Self`/`Received`,而那仍是该攻击者打出的伤害;实测 131/647 行不成立,且逐文件「各 actor 缺口之和 == −unattributedDamage」恒等。修法:行结构加 `Unattributed`、导出 `actors[].unattributedCredit`(0 不写)、守卫改四项恒等式(旧版本退化为「信用≤伤害」)。用例 1847→1852、变异 +1;DLL `436A573D`;语料 120。R108:修「同一技能系数漂移」—— 脱手持续伤害的 `计算威力` 在出手时锁定,而攻击力是实时读的,`calc.ratio` 却用原始读数算 ⇒ 三元组自相矛盾(全语料 18,214/47,149 = 38.6%)。新增纯层 `Policy/CalcRatePolicy.cs`(`RatioFor` 让 `attackPower×ratio==power` 恒成立;`PowLocked` = 同一威力被读到 ≥2 种攻击力);`SamePowerAttack` 的「≥3 次重复」在脱手 DoT 上永不成立,故锁定且无多数档时把基准钉在**首读**并标注「脱手/锁定」;导出加 `calc.powLocked`/`powReads`;守卫加对应类型校验 + 1.7.59 起的 calc 恒等式。用例 1840→1847、变异 +2;DLL `5B0D6C71`;语料 98。R107:修守卫对 quest 9999 的误判 —— `totals.dealt` 是游戏对每 actor `DamageDealt` 求和,**不含** same-team(回復反転)桶(那一击没有攻击者,只进 `totals.taken`);守卫原公式把 selfTeam 算进 dealt、`taken == dealt+unattributed` 也漏了 selfTeam。实测 `analyzable 4,493,843 + outsideTeam 4,406,566 = 8,900,409 = totals.dealt`、`+ selfTeam 1,837,481 = 10,737,890 = totals.taken` 均精确。插件 `Contribution.ReconciliationGap` 同步去掉 `SelfTeamDamage`(R61 起每场有回復反転的战斗都发布一个恰好等于该桶的假 gap)、离线 `contrib/report_json.py` 同口径、字典补 R107 更正块;用例 1835→1840、变异 +1;DLL `F15442BE`;语料 1。R105:「受击明细」的护盾时间线块行首改为**时间在前**(`t=12.4s  1. 护盾 -N`),授予与吸收左缘对齐;纯排版,数值/字段/schema 一字未动;用例 1834→1835、变异 +1;DLL `0A994E98`;语料 1(仅 1.7.57;R106 按用户要求清库,原 1077 份 / 2.79 GB → 4.3 MB)。R103:F6 承伤明细把**治疗 + 血量上限(耐久)变化**并入受击、合并成一条时间线 —— 新增 `Model/HpTrace.cs`+`Runtime/HpTraceRegistry.cs`(采样 `BattleObject.MaxLife`,零新补丁)+ `DetailPerspective.TimelineKind/HealLine/MaxHpLine` + 导出 `hpTrace` 段;用例 1802→1834、变异 +2;DLL `8CEE323E`,schema 未动、输出明细不变;语料 741/9999×210。R102q 修正:1060 伤害代偿**只作用于城塞(kind `C`)** —— 用户发现 R102p 把 1060 折叠按队误加到所有队友('P' 单位);实测 6 场 'P' 含 1060 仅 2/1803 拟合、去 1060 达 971/1803,城塞含 1060 168/340;纯判定 `GivenConditionPolicy.SubstitutionAppliesTo(kind=="C")` + registry 先取 `CharacterInfo.KindLabel`;DLL `0CF9775C`,schema 未动;用例 1794→1802、变异 +1;语料 722/9999×191;**已复测**(`battle_9999_20261014_235338`,1.7.55:36 处 1060 折叠全部落在城塞、非 `C` 单位 0 处,'P' 单位已无 1060)。R102p 步骤C 落地:城塞被伤害三条 1006 全乘(恒定 0.028)缺陷**已修** —— `GivenTalentDamage` 逐 1006 条按 `InvokingCondition.Check` 门控(读失败/空保留=fail-open)只乘成立子集,循环末叠同队 `1060 伤害代偿`active 档(T.O.W.E.R.typeR);新纯层 `Policy/GivenConditionPolicy.cs` 与按队缓存 `Runtime/GivenShareRegistry.cs`、新键 `General/GivenCondition`(默认 true);部署 DLL `0CFE2226C090F6F76A601E0DDFE0E08623E22AB72C3C848A73F8FFC3A9E2D74B`,会改城塞本体已发布被伤害倍率(9999 本已 not_comparable)、schema 一字未动(contribution 1.2/takenBreakdown 1.1);用例 1776→1794、变异 +3;备份 pre-r102p-3AC408EA;**实机复测已过**(`battle_9999_20261014_002831`):城塞 162 命中的被伤害倍率逐击 0.04/0.07/0.16/0.28/0.49(1006 门控单档 × 同队 1060 代偿档),47/162 residual≈1.0(旧恒定 0.028 反事实 0/162、均值 10.9×),chkError 空/entryReadErrors=0/shareErrors=0;语料 701(9999×170)。R102n:诊断轮,`shares` 已验证可用,再加 `shareTimeline`(同队 1060 状态签名去重时间线)以逐刻对齐;DLL `3AC408EA`,不改已发布数值。R102m:诊断轮,探针新增 `shares` 段(枚举同队单位找 `1060 伤害代偿` + `IsOverSkillActivated` 档位);DLL `10B01B25`,不改已发布数值。R102k:诊断轮,`chk` 逐刻门控 60/90 档已证;`ownerAction` 为 null;放宽探针上限 12→32 / 64→160;DLL `C32C4E06`,不改已发布数值。R102j:诊断轮,城塞 -30/-60 查明为 `1060 伤害代偿`(由 ホルテウス 授予、`IsOverSkillActivated` 门控),探针加 `own`/`ocraw`(ownerAction)列以定位「当前生效档」;DLL `3DD4C085`,不改已发布数值。R102g:诊断轮,修 R102f 的 `Check` 调用(改 `new Il2CppSystem.Nullable<int>()`)并加头部键 `chkError`(记首个异常消息);`craw`/`chk`/`lim`/`raw` 改 schema 可选;DLL `8A9918EB`,不改已发布数值。R102f:诊断轮,`giveTalentRaw` 探针再加游戏自身判定列 `chk`=`InvokingCondition.Check(bo,null)`、`lim`=`CheckLimit(TalentData)`,用于绕开 `option=42` 解码直接问游戏;DLL `1F8149CD`,不改已发布数值。R102e:诊断轮,`giveTalentRaw` 探针新增 `craw`(比较符 `AbilityTrigger.option` + `GetDistinctionNumber()`)与 `raw`(未截断 `m_giveTalentData.Count`),受害者键由名字改为「名字+队伍」,捕获/变体上限 6→64 / 4→12;用于解「城塞 被伤害 -30/-60/-90 的授与集在 t≈41.87 s 分阶段翻转」——原「按 `AliveFriendVanguardCount` 阈值每击跳过」方案已被证伪(城塞 HP 恒定 969–1000、同队零死亡却翻转)。DLL `8D8AAF06`,版本仍 1.7.53,不改已发布数值;详见 `DpsMeter-0.9.0-r2/R102-城塞被伤害条件门-根因.md`。R101:用户裁定「另起一轮修插件」,让 `src/Model/CalcBreakdown.cs` 的 `PairTrusted` 采信 `PairCorroborated` —— `get { return Pair == "live-same" || Pair == "value" || (Pair == "live-age" && PairCorroborated); }`,与 `src/Policy/AttributionPolicy.cs:88-91` 自述的 R62 教义一致(该旗标唯一消费者是 `:97-102` 的 `RecordContradictsComposition`,经 `src/Aggregator.Stats.cs:226-235` 决定是否丢弃借来的伤害明细记录)。语料量测(659 份活导出、507,951 条 dmg 命中):`live-age` 15,290 条,其中被游戏自身记录佐证者**恰 6 条**(1.7.49 quest 302004 那六份 t≈0.9 s 的溢出命中),且这 6 条记录侧与 composition 侧 hitType 同为 2 ⇒ **`wouldReject = 0`,没有一条既有判据翻转**;`fifo` 的佐证位构造上恒假,故仍不可信。用例 1769→1776(新组 `policy/pair-trust` 7 例)、变异 319→322、`recon_probe` 加一条检查;不改已发布数值与导出形状,备份 `_dpsm_work\deploy-backup\pre-r101-D30B79C4`。**仍未做**:`live-age + 值佐证` 与 `value` 是否合成一种标签属呈现议题。R100:F6 承伤明细的护盾块从「只印吸收」改为**印整条时间线**。用户报「某角色护盾记录大量缺失、另一角色全程在变」;查明**采样器一条没漏** —— quest 411001 里メアリー(key=11)的 `[BARPROBE]` 10 行 = trace 10 个样本 = 5 次授予(2.87/19.53/29.43/72.40/82.40 → 11,985/18,975/19,065/19,455/19,542)+ 5 次吸收(78.73/82.10/88.73/92.00/99.23),`dropped=0`/`unreadable=0`,t=29.43→72.40 共 43 s 护盾恒 19,065(**确实没被打中**,同期 エヴァラス 被打 14 次);缺的是显示。修法在纯层:`Model/ShieldTrace.cs` 记 `ShieldGrant{T,Life,GapSeconds}`/`Grants`,`Ui/DetailPerspective.cs` 的 `ShieldRows`/`ShieldGrantLine`/`ShieldBlockVisible`/`ShieldBlockTitle`/第三种 `NoTakenLine`,静止段标注以 `Unreadable == 0` 为条件。用例 1751→1769、变异 314→319、源码 135 个 .cs;不改已发布数值与导出形状。**R100 复跑 `n0_acceptance` 时唯一一项不一致(`selftest/pairtrusted` exit 1)已查清并修好**:六份 quest 302004 导出(1.7.49,各 1 条域内 `pairTrusted=false`)形态完全相同 —— 多趟任务 `run.seq=1` 的第二趟开打 **t≈0.9 s** 时那一击打在**本趟注册表不认识的对象**上,导出写 `victim="?"`,于是 `sameTarget` 无法比对、配对只能落 `live-age`,而 `calc.pairTrusted` 只认 `live-same`/`value`(`src/Model/CalcBreakdown.cs:265`)⇒ 即便 `pairCorroborated=true`(伤害值已佐证这一击)也记不可信;全语料 **4,526 条**域内不可信命中里除这 6 条**全部在训练场 9999**(quest 411001 一条都没有)⇒ **T3/T3c 的域界定过宽,不是插件配对门的缺陷**。`_dpsm_work/pairtrusted_impact.py` 因此新增 `unresolved_victim()` 与 `untrusted_in_domain_hits()`,`T3` 改成**只容忍「受害者不可解析 且 值佐证」这一种**(其余仍红),并新增 `T3d` 把容忍的代价**量出来而不是赦免**:6 份导出上 B 口径移动 **315,190.53 / 2,097,531.16 = 15.03%** 池,且**恰好等于这 6 击的 fold 池**(逐位相等);`--selftest` **11 → 12 例**。附带一个**真发现(未改)**:`PairTrusted` 不采信 `PairCorroborated`,比 `src/Policy/AttributionPolicy.cs:90` 自述的 R62 教义窄,所以「受害者不可解析但值已佐证」的命中会被任何采信该旗标的消费者当作不可信(本例代价 15.03% 池);是否放宽该旗标属插件行为改动(需另起一轮)。R99a:拿 R99 后的新导出核对。修复成立(3 单位 / 69 条吸收,恒等式精确;反事实重算:200 ms 会只报 61 条),并查出**新的结构性盲区**—— 我方 10 个单位里 3 个非 Character、`BattleObject` 又没有 `Barrier`(编译试验已证),**没有第二条读取路径**;因此导出新增 `sampledUnits` 与具名 `blindUnits`,段 `schemaVersion` 1.0→1.1(1.7.50 的导出仍合法)。`contribution` 仍 1.2、`takenBreakdown` 仍 1.1。详见 `_dpsm_work/PROJECT-STATUS.md` 的 R99a 现状块。)
> 证据等级：实测、离线重放、推断必须明确区分。
> **进度(2026-10-03 深夜)**：阶段 **A / B / C / D(雏形)/ E** 已交付。
> A/B/C:指标字典 `_dpsm_work/CONTRIBUTION-DATA-DICTIONARY.md`、离线核心 `_dpsm_work/contrib/`
> (13 模块 + S1–S13 + golden 回归)、actor key 加固(byUnit 歧义 / 同名 / 召唤物 / 队外);
> D:单场报告 + 跨场比较(按 任务/版本/队伍 分组);
> **E:插件 1.6.0 已实现并构建(0 警 0 错),导出新增 `contribution` 段** —— 上线前离线一致性已证
> (插件真实源码跑真实导出 → schema 守卫 problems=0 + crosscheck 与 Python 核心双向一致 → DRYRUN=PASS),
> `recon_probe` 新增 40 余条断言全过,五守卫全 exit 0。
> **阶段 E 已上线并在实机验收通过(2026-10-04 02:19,插件 1.6.1 `C67055E6AE35…`)**:导出的 `contribution` 段
> 与独立 Python 核心**逐字段一致**(crosscheck status=OK/mismatches=0,11 角色/21 规则/20 关系);
> schema 守卫与 v150 problems=0。1.6.0 上线时抓到并修掉一个可复算性缺陷(导出 factor 截断 → 1.6.1 改往返精度),
> 详见 `SESSION-STATE.md` §7.2.87–§7.2.88。**阶段 F 第一步已上线(1.7.0)**:悬浮窗「总贡献看板」
> (角色级贡献 + 规则当量 top3,与导出同一条计算路径,每秒最多重算一次,不可用显示原因而非 0);
> 1.7.1 追加 **F5 独立表格页**(角色贡献/规则当量/辅助关系);剩余:明细页的规则级展示(覆盖率/证据等级)。
> **阶段 G 第一步已实现并上线(1.7.2→1.7.3,已部署)** —— 用户纠正:『ルナリス 的所有技能都为队友提供大量攻击力』。
> **母表实测推翻了我先前的判断**(§7.2.91):作用范围是能力天赋的 `range` 字段(`TalentDefine.RangeType`),
> 而导出从未携带它,所以「扫文本 → 没有全员加攻」是**用错字段证伪真命题**。正确证据:能力 #12060
> エンチャンター = talent 8(攻击力+)、range **29 = FriendTeamAllExcludeToken**、param [[300],[0],[200,3000]]
> (攻击力+300,参照 ExistenceTime3000);神器 水神クタアト +7%/+10%、クトゥルフの邪神像 +10% 为 range 3。
> 与导出逐条命中:非 token 我方 8 个单位都有 Attack/Actual/300,而火砲/两台炮台没有;
> range 3 的 +10% 连炮台都有 —— **两种范围给出两种「是否含使魔」的结果,全部对上**。
> 缺的不是「加成」,是「**谁给的**」:`ParamData.Owner` / `BuffParam.m_owner` 一直在手边,
> 但全 src 一次都没读过;旧 params 段还有两个硬伤(14 条静默截断、每单位只留最后一次采样)。
> **1.7.2 已加纯增量通道** `paramOwners`(同一遍历内读两侧 owner、并集、双预算、schema 版本门控 + 6 个新自测用例),
> 探针 143→156 条全过,五守卫 exit 0。**归属公式(P = B*(1+ΣRate)+ΣActual 为前提)是第二步**,待一场实测判定 owner 语义。
> 逐条证据与命令见字典 §9/§10 与 `SESSION-STATE.md` §7.2.82–§7.2.84。

## 1. 项目总方向

将 DpsMeter 从“伤害统计插件”发展为可审计的战斗贡献分析系统，回答：

1. 每个成员自己实际造成多少伤害？
2. 每个成员自身规则、天赋和状态带来多少额外伤害？
3. 每个成员为队友提供多少辅助伤害？
4. 每个成员的直接输出、辅助贡献和总贡献比例是多少？
5. 哪些角色、规则和队伍组合值得保留或替换？
6. 每个结论能否回溯到逐击事件、规则来源和原始导出？

核心原则：可复算、可追溯、不重复计数、证据分层、兼容历史、优先离线验证、渐进式演进。

## 2. 当前基线

### 2.1 已有数据链

游戏 Harmony Hooks -> Aggregator -> BattleSession / ActorStats / BattleEvent -> CalcBreakdown / FoldStep -> ExportService -> battle_*.json

关键模块：

- _dpsm_work/src/Aggregator.cs：会话、命中入库、攻击者归属、结算和导出触发。
- _dpsm_work/src/Model/BattleSession.cs：单场战斗状态。
- _dpsm_work/src/Model/ActorStats.cs：角色伤害、承伤、治疗、技能和时间序列。
- _dpsm_work/src/Model/BattleEvent.cs：逐击事件、攻击者、受击者、数值、来源和规则。
- _dpsm_work/src/Model/CalcBreakdown.cs：逐击计算和可识别倍率。
- _dpsm_work/src/Model/FoldStep.cs：倍率来源、因子、责任集合和取消记录。
- _dpsm_work/src/Output/ExportService.cs：正式 JSON 导出。
- _dpsm_work/src/Ui/OverlayUGUI.Rows.cs：游戏内统计行、详细行和图表布局。
- dpsmeter_contrib.py：当前 Stage 0 队伍贡献分析。

### 2.2 已经具备的能力

- 每击事实覆盖率接近 100%，FACT 类表无溢出。
- 逐击构成具备稳定规则来源链。
- 已支持 text、talent、global、given、madness 五类规则通道。
- 已能识别部分跨角色规则来源。
- 已有 byUnit 归因和队伍贡献报告。
- 已有对账、schema、FACT、版本验证和离线探针。
- 已有每角色直接伤害、每秒伤害、承伤、治疗和技能统计。

### 2.3 必须正视的边界

1. attackPower 内队友给予的攻击力加算已按 `kind=atkadd` 归属给出者（1.7.4+）；自己给自己的加算仍留在 baseCredit。
2. 模型仍有约 2%–2.9% 残差，主要涉及 1.15 倍规则和会心观测。
3. 会心主要依靠倍率推断，真实观测通道未稳定匹配。
4. totals.dealt 与逐事件求和存在小幅差异。
5. 训练场特殊 ×0.03 机制未纳入通用模型。
6. 贡献脚本需要全面改用稳定 actor key，而不是角色名。

## 3. 统一指标口径

### 3.1 第一版主口径

- 主伤害口径：dealt，即实际进入耐久的伤害。
- 对账口径：同时保留 dealtWithAbsorbed，但不得与主口径混用。
- 未解释残差：单独列出，不强行分给角色。
- 攻击力加算：队友给予的按 `kind=atkadd` 归属给出者（1.7.4+）；自己给自己的仍归攻击者基础部分，并明确标记。
- 治疗、减伤、控场：第一版作为附加指标，不折算进伤害总贡献。

### 3.2 直接输出

直接输出 = 角色作为攻击者产生的实际伤害。
直接输出比例 = 角色直接输出 / 全队 dealt。

### 3.3 逐击贡献

对于一击最终伤害 D：

- M = 该击已识别倍率的乘积。
- 基础部分 B = D / M。
- 倍率池 P = D - B。
- 某倍率因子份额 = P × ln(该因子) / ln(M)。

无法归因的规则进入未归因池，不得静默塞给攻击者。

### 3.4 总贡献积分

角色总贡献积分 = 自身基础部分 + 自身规则贡献 + 为其他角色提供的辅助规则贡献。

必须满足：

所有角色总贡献积分 + 未归因贡献 = 全队可分析 dealt。

### 3.5 必须并列输出两套排名

1. 直接输出排名：按实际伤害排序。
2. 总贡献排名：按可加和贡献积分排序。

这样可以区分纯输出角色、低直接输出高辅助价值角色、输出和辅助兼具的角色，以及依赖队友的角色。

## 4. 总体技术路线

阶段 A：冻结指标和数据契约
-> 阶段 B：重构离线贡献核心
-> 阶段 C：actor key 和归因正确性加固
-> 阶段 D：验证、报告和跨场比较
-> 阶段 E：贡献结果进入正式导出 schema
-> 阶段 F：战斗结束界面展示
-> 阶段 G：攻击力来源拆分和模型精度提升

原则：先离线、后插件；先数学恒等式、后 UI；先稳定口径、后增加复杂数据。

## 5. 分阶段实施计划

### 阶段 A：冻结指标和数据契约

目标：形成不依赖代码实现的贡献数据字典。

工作项：

1. 定义 directDamage、baseCredit、selfRuleCredit、assistCredit、totalCredit、directShare、totalShare、unattributedCredit、coverage。
2. 明确 dealt、absorbed、dealtWithAbsorbed 的使用场景。
3. 明确重复计算禁止规则。
4. 明确证据等级和展示方式。
5. 设计 contribution JSON 草案，但暂不改正式导出版本。
6. 准备三个手工样例：单人基础伤害、攻击者加辅助者、多倍率加未归因倍率。

交付物：

- _dpsm_work/CONTRIBUTION-DATA-DICTIONARY.md
- contribution JSON 草案。
- 手工样例及预期结果。

验收：每个指标有公式、分子、分母和可加和说明；禁止出现“总贡献 = 直接伤害 + 为团队赋能”的重复口径。

### 阶段 B：重构离线贡献核心

目标：将 dpsmeter_contrib.py 升级为可测试、可复用的分析核心。

建议模块：

- _dpsm_work/contrib/model.py
- _dpsm_work/contrib/loader.py
- _dpsm_work/contrib/attribution.py
- _dpsm_work/contrib/aggregate.py
- _dpsm_work/contrib/validate.py
- _dpsm_work/contrib/report_text.py
- _dpsm_work/contrib/report_json.py

工作项：

1. 分离事件加载、规则归因、角色聚合和报告输出。
2. 以 actor key 为主键。
3. 支持规则级归因明细。
4. 每击输出可审计 credit 列表。
5. 输出角色级、规则级和受益关系汇总。
6. 分类记录无 byUnit、队外来源、同名歧义、规则无法解析和模型残差。
7. 保留当前 Stage 0 文本报告作为兼容输出。

验收恒等式：

- 逐击 credit 总和 + 逐击未归因 = 逐击 damage。
- 角色 credit 总和 + 总未归因 = 全队可分析 damage。
- 角色 totalShare + 未归因 share = 100%。

### 阶段 C：actor key 和归因正确性加固

目标：防止同名角色、同名技能、召唤物和跨阵营单位错误合并。

工作项：

1. 使用 actors[].key 作为主键。
2. 事件通过 attackerKey、victimKey 连接角色。
3. 规则来源优先使用稳定 owner key，缺失时才名称回退。
4. 名称回退必须记录原因和证据等级。
5. 增加同名敌我角色、同队同种召唤物、同名技能多持有者、队外来源和无法唯一确定来源的测试。

验收：正常场景不依赖角色名唯一归并；所有回退都有计数；歧义不静默分配给错误角色。

### 阶段 D：验证、报告和跨场比较

目标：支持单场分析和同任务不同队伍比较。

报告必须包含：

1. 战斗概况。
2. 直接输出排名。
3. 总贡献排名。
4. 角色贡献构成。
5. 规则贡献排名。
6. 角色之间的辅助关系。
7. 未归因和残差。
8. 证据等级和数据质量。
9. 跨场比较。
10. 优化建议及适用边界。

验收：同时提供直接输出比例和总贡献比例；辅助贡献不重复计入；报告有覆盖率、未归因比例、版本、样本数和任务条件。

### 阶段 E：正式导出 schema

仅在阶段 B–D 验收后启动。

建议增加：

- contribution.schemaVersion
- contribution.method
- contribution.damageBasis
- contribution.totalDamage
- contribution.attributedDamage
- contribution.unattributedDamage
- contribution.coverage
- contribution.actors
- contribution.rules
- contribution.links

纪律：schema 变更必须升级版本；BuildInfo.cs 是用户可见版本唯一来源；旧导出仍须通过兼容检查；推断结果不能伪装成实测字段。

必须运行：

- Release 构建。
- recon_probe。
- check_export_schema.py。
- v150_validate.py。
- check_fact_signature.py。
- check_docs_123.py。
- refactor_final_check.py。

### 阶段 F：游戏内界面

实时页只显示：角色、直接伤害、DPS、命中数、直接输出比例。

战斗结束摘要显示：直接输出、自身规则贡献、辅助贡献、总贡献积分、总贡献比例、未归因比例。

详细页显示：规则名称、持有者、覆盖命中数、覆盖率、伤害当量、受益角色、证据等级。

主要扩展点：

- _dpsm_work/src/Ui/OverlayUGUI.Rows.cs
- _dpsm_work/src/Ui/OverlayUGUI.Pool.cs
- _dpsm_work/src/Ui/OverlayCore.cs

验收：不影响既有统计和详细事件；长名称不破坏布局；旧数据不可用时显示“不可用”而不是 0；实时页不执行高成本全量重算。

### 阶段 G：攻击力来源和模型精度

这是高价值但高风险的独立项目，不得阻塞第一版总贡献上线。

攻击力来源应逐步拆为：基础攻击力、固定加成、百分比加成、自身 Buff、队友 Buff、临时快照、无法读取项。

**进度(2026-10-04)**：第一步「队友 Buff 的来源」已落地为**只读通道** paramOwners（插件 1.7.2，已部署）：
在同一次遍历里读 ParamData.Owner 与 BuffParam.m_owner，按 (单位, target, type, value, owner, ref) 记**并集**，
双预算（每读 64 条 / 每场 20000 条）、schema 版本门控、探针 13 条新断言。**它不改任何 KPI**，只把「谁给的攻击力」变成可读数据。

第二步（归属公式）必须建立在**实测判定**的 owner 语义之上，不得先写公式再找证据。已定的形状：
每给予者 f_g = P / (P - dP_g)，其中 dP_g = B*(r_g/100) + a_g、B = (P-a)/(1+r/100)；
插入**既有** fold 列表后按 ln f / ln M 分池 —— 不新增 KPI 定义，owner 缺失时严格退化为无操作。
前提 P = B*(1+r) + a 是**推断**（本场实测 104 击 P<a、18 击 P==a，需 dP<P 守卫 + 计数）。
禁用条件必须先写好：P<=0 / B<=0 / dP_g<=0 / dP_g>=P / P<=a → 跳过该给予者并计数，绝不静默计入。

残差研究顺序：

1. 定位 1.15² 规则实际生效次数。
2. 寻找稳定会心观测通道。
3. 定位 totals 与逐事件求和差异。
4. 评估训练场特殊倍率独立模式。

## 6. 智能体分工建议

### Agent 1：指标和数据契约

负责阶段 A。只交付文档、公式、样例，不修改插件和正式版本。

### Agent 2：离线贡献核心

负责阶段 B。实现贡献计算、归因明细、汇总和恒等式检查，不修改运行时采集。

### Agent 3：actor key 归因审查

负责阶段 C。修正主键、同名、跨阵营和召唤物归并，不擅自更改贡献公式。

### Agent 4：报告和跨场比较

负责阶段 D。实现单场报告、规则报告、关系报告和同任务队伍对比。

### Agent 5：导出 schema 集成

负责阶段 E。只有 B–D 稳定后启动，负责插件导出、版本、schema checker 和兼容测试。

### Agent 6：游戏内 UI

负责阶段 F。只消费稳定接口，不重做底层归因。

### Agent 7：攻击力和残差研究

负责阶段 G。与主线相对独立，不得改变既有 KPI 定义。

## 7. 协作规则

每个智能体提交结果必须包含：

1. 修改了哪些文件。
2. 没有修改哪些边界文件。
3. 使用了哪些导出。
4. 运行了哪些命令。
5. 数字分别属于实测、离线重放还是推断。
6. 测试结果。
7. 已知限制。
8. 给下一个智能体的接口和注意事项。

文件冲突规则：

- 同一阶段只允许一个智能体修改同一文件。
- Aggregator.cs、ExportService.cs、BuildInfo.cs 属于高风险文件，必须单独委派和审查。
- 报告和测试优先新增独立文件，不要先改核心插件。
- 不删除现有证据、备份和导出归档。

## 8. 统一验收清单

### 计算正确性

- [ ] 每击 credit 恒等式成立。
- [ ] 角色总贡献恒等式成立。
- [ ] 直接输出和总贡献的分母明确。
- [ ] 未归因单独列出。
- [ ] 辅助贡献不重复计算。

### 数据质量

- [ ] actor key 覆盖正常。
- [ ] 同名和召唤物不会错误合并。
- [ ] byUnit 覆盖率已报告。
- [ ] 歧义、队外来源和无法解析都有分类。
- [ ] 事实和事件覆盖率已报告。

### 兼容性

- [ ] 旧导出仍可读取。
- [ ] schema 与版本一致。
- [ ] BuildInfo 是版本真源。
- [ ] 旧 KPI 未修改。
- [ ] 训练场特殊机制未误套普通战斗。

### 工程验证

- [ ] Release 构建成功。
- [ ] recon_probe 全部通过。
- [ ] schema checker 自测通过且能拒绝坏输入。
- [ ] FACT checker 自测通过。
- [ ] v150_validate 无异常。
- [ ] 编码检查通过。
- [ ] 修改文档已回读关键行。

## 9. 第一版完成定义

第一版总贡献分析完成的最低标准：

1. 不修改既有对账 KPI 定义。
2. 使用现有导出即可运行，不要求用户为基本功能重新战斗。
3. 以 actor key 作为主归并键。
4. 输出直接输出、基础贡献、自身规则贡献、辅助贡献、总贡献和比例。
5. 每击贡献可以追溯到规则和角色。
6. 所有贡献满足恒等式检查。
7. 未归因池单独列出并解释原因。
8. 能对两组以上同任务队伍进行结构比较。
9. 新增代码有离线测试。
10. 报告明确指出 attackPower 加算（队友给予已归属给出者、自身加算仍在 baseCredit）、会心和残差限制。

## 10. 推荐执行顺序

1. Agent 1 完成指标字典和手工样例。
2. Agent 2 基于样例实现离线核心。
3. Agent 2 使用现有 1.5.5 导出验证。
4. Agent 3 审查并修正 actor key 归因。
5. Agent 4 生成单场和跨场报告。
6. 主负责人审查恒等式、覆盖率和证据等级。
7. Agent 5 集成正式导出 schema。
8. Agent 6 接入战斗结束 UI。
9. Agent 7 独立推进攻击力来源和残差研究。

在第 6 步之前，不建议修改正式插件版本或部署 DLL。

## 11. 项目成功标准

项目成功不是某个角色偶然排名第一，而是能够稳定回答：

> 在相同战斗条件下，某个角色的直接输出、规则贡献、辅助贡献和总贡献分别是多少；这些数字来自哪些逐击事实；结论是否跨多场稳定；更换队员后损失的是直接输出、辅助倍率、覆盖率还是行动次数。

只要每个结论都能回到导出数据、规则来源和明确公式，DpsMeter 就从伤害计数器升级为可用于队伍优化的战斗分析工具。
