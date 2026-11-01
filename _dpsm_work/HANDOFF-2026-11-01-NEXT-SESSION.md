# 交接:2026-11-01(R111 未收尾 · 上一会话因上下文卡死)

> 读者:接手本仓库的下一个 agent。**先读 `AGENTS.md`,再读这份;`PROJECT-STATUS.md` 只到 R110,别把它的"当前"当成 11-01 的当前。**
> 本文的每个数字都是 2026-11-01 12:40 左右在本机实测/复算出来的,证据写在括号里。**没核实过的一律标【推断】。**

---

## 0. 一句话

插件源码已到 **1.7.61**(未部署、未提交),线上仍是 **1.7.60**;而上一个会话在写完 1.7.61 的 `skillTimeline` 导出段之后**撞上 1M 上下文硬上限,不能再工作**。本文件的作用是把"此刻是什么状态、下一步做什么、哪里有坑"一次性交给你。

---

## 1. 此刻的硬事实

| 项 | 值 | 来源 |
|---|---|---|
| 源码版本 | **1.7.61** | `src/BuildInfo.cs:14`(11-01 11:25 改) |
| 线上 DLL | **1.7.60** = `436A573DBE77EDB4ECA39899A10DFF76B2BC29640672115EDC1F40E6BBC9B1A1`,590,848 B,部署于 10-21 00:17 | 实测 `Get-FileHash` |
| 构建产物 | `D0546FEF0393EF2C66EE9BD473199992F640EE60CD12F620B611CBD96713E802`,593,408 B | 本次用 SDK 6 重建 |
| 构建结果 | **0 警告 0 错误** | `dotnet build -c Release` |
| 行为用例 | **1875 条,0 失败**,pinned=1875,`== ALL PASS ==` | `BehaviorTests --quiet` 刚跑完 |
| 最后一次提交 | `f742193` **R101(1.7.53)**,2026-10-11 17:30 | `git log` |
| 工作区 | **98 个路径未提交**(37 改 + 61 新) | `git status --porcelain` |
| 最后一次验收归档 | `_dpsm_work/acceptance_r101`(10-11 17:29);**R102 起没有 `acceptance_<轮次>` 目录** | 目录列表 |
| 活语料 | `exports\battle_*.json` **736 份**;推理只读**冻结快照 35 份** | 目录计数 |
| 源码规模 | `src/**/*.cs` **142 个** | 文件计数 |
| 崩溃备份 | `DpsMeter-1.0.48-crash.bak` `2E1819F2…` / `DpsMeter-1.0.49-crash.bak` `F7FF1EB8…`(**SHA256 前 16 位现值;AGENTS §0.1 永不动它们**) | 实测 |

---

## 2. 上一会话怎么死的(给你的警示,不是八卦)

它从 2026-10-05 一直用到 11-01,**一个会话连跑 27 天**,最后上下文 1,206,942 token,超过 deepseek-flash 的 1,048,576 窗口:

- DSH 的 token 估算器是**固定 4 字符 = 1 token**(`dsh-token-meter/estimate.js`),**对中文不修正**。这个仓库的文档、日志、工具输出全中文,实测**低估 1.6 倍**(同一时刻估算 734,124 / 服务端 1,206,942)。
- 压缩阈值是 `floor(min(W×0.8, W−O−B))`,本机 `W=1,048,576`、`O=256,000`(deepseek-flash 默认输出上限)、`B=65,536` ⇒ **727,040**,换算成真实 token 约 **1.19M**——已经越过硬上限,所以**它永远不会提前压缩**。
- 等真的触发压缩(=同一个对话要发给摘要模型),摘要请求本身 1,382,242 token,**压缩永远失败**,每一轮第一步就被 400。

**给你的规矩**:①别在同一个会话里把活干到 700K 以上,Dsh 的"估算"和真实差 1.6 倍;②大文档别整份读进上下文(那会话 46% 是工具输出);③需要长期跑就换新会话 + 读本文件。

---

## 3. 未提交的工作(按轮次,别一把梭)

### 3.1 R102–R110(已部署 = 1.7.60,9 天,一行没提交)

`git log` 停在 R101,但 `PROJECT-STATUS.md` 顶部有 R102…R110 的完整"现状补充",**这些改动的源码全部只在工作区**:

| 轮 | 版本 | 主题(详见 PROJECT-STATUS 顶部) |
|---|---|---|
| R102e–R102q | 1.7.53→1.7.55 | 城塞 -30/-60% 是 `1060 伤害代偿`(不是 1006);`GivenConditionPolicy` / `GivenShareRegistry` |
| R103 | 1.7.56 | F6 承伤明细合并**治疗 + 血量上限变化**;新增 `hpTrace` 段 |
| R105 | 1.7.57 | 护盾变化行的**时间放到行首**(纯排版) |
| R107 | 1.7.58 | `totals.dealt` 不含自己人桶 → 守卫公式与 `ReconciliationGap` 同口径 |
| R108 | 1.7.59 | 系数漂移:`CalcRatePolicy`(ratio 闭合 + 脱手锁定 `powLocked/powReads`) |
| R109 | — | 复测 R108(0 违例);发现 `actors` 分账恒等式 131/647 行不成立 |
| R110 | 1.7.60 | 该缺陷修复:`actors[].unattributedCredit`(四项恒等式) |

**风险**:这 10 轮源码只存在于这台机器的工作区。`_dpsm_work/deploy-backup/pre-r*-*` 里有**每轮部署前的 DLL 备份**,能回退,但**不能还原源码**。
**建议**:先把 R102–R110 单独提交(消息里注明"补记:源码即线上 1.7.60"),再提交 R111。**别把两批混在一个提交里**。

### 3.2 R111(1.7.61,源码写完,未部署)—这是你要收尾的那一轮

用户 11-01 11:21 的要求(原话):「1. 导出里加一个 skillTimeline section,我去打一场;2. 当前是否能获取我方每一位参与战斗角色的技能效果的完整描述?」

**已完成**(我用构建 + 用例验证过):

| 交付 | 位置 |
|---|---|
| 新导出段 `skillTimeline`(`schemaVersion 1.0` / `method skill-activation/1`,含 `rows[]/attemptRows[]/计数/clockShift`) | `src/Output/SkillTimelineWriter.cs`(新文件) |
| 接线 | `src/Output/ExportService.cs:876-890` |
| 技能描述 `desc`(回答第 2 问;游戏主数据表里没有奥义/特殊文本,只能发动时抓) | `SkillTimelineProbe.SkillDesc` + writer 的 `desc` 字段(截断长度 `DescChars`) |
| 行为用例 1852 → **1875**(新组 `policy/skill-timeline-export` 等) | `tests/BehaviorTests/Program.cs:168`(`ExpectedCases = 1875`) |
| schema 守卫 | `check_export_schema.py:87`(`('skillTimeline', dict, '1.7.61')`)+ `:1073` 起的字段/`desc` 截断校验 |
| 版本 | `BuildInfo.cs` / `DpsMeter.csproj` → 1.7.61 |

**未完成**(按 AGENTS §2 的循环,从第 4 步起):

1. `python _dpsm_work/tests/negative_control.py` **全量**(`tests/negative_control.py` 已 +85 行新条目,但**没有看到全量通过的记录**);
2. `python _dpsm_work/n0_acceptance.py --out acceptance_r111`(必须 0 项);
3. **文档同步**:`PROJECT-STATUS.md` / `DpsMeter-文档索引.md` / `HANDOFF.md` 都还停在 1.7.60,**没有 R111 这一节**。**这是当前唯一已知的红项**(实测 12:5x):
   ```
   doc convergence: version=1.7.61 ... sha=436A573D ... exports=736
   [FAIL] R1 every document names the current version 1.7.61 -- missing in: ['dictionary','report','plan','handoff','index','status']
   [FAIL] R5 a corpus total ... 736 everywhere it is stated -- missing in: ['index','handoff','report','status']
   ---- P1-B doc convergence: FAIL (2/12 failing)   (exit 1)
   ```
   其余 R2–R4、R6–R12 全绿。**这不是你引入的,是 R111 收尾时的文档同步任务。**
4. **部署**(游戏关闭时,按 AGENTS §5:备份整个插件目录 → 记录前后 SHA256 → 替换 → 复核 `.bak` 哈希未变);
5. **实机验证**:用户打一场 → 新导出应出现 `skillTimeline`,且 `check_export_schema.py` problems=0。

### 3.3 其它未入库产物

| 东西 | 状态 | 建议 |
|---|---|---|
| `_dpsm_work/POWER-FORMULA.md`(7,873 B,战力公式 11 节) | 未跟踪;已登记进 `check_docs_123.py` 的 `FILES` | 随下一批一起提交;它是 10-29 那一轮的分析交付物 |
| `_dpsm_work/POWER-PROBE-20261030.log`(82,797 B,269 行) | 未跟踪 | 随 POWER-FORMULA 一起提交(游戏里那份每次启动被覆盖,这是唯一留档) |
| `BepInEx/plugins/PowerProbe/`(独立探针插件) | **仍然装着**(1 个文件) | 战力调查已结束,建议删掉(它会在游戏里加载);删前确认用户同意 |
| `_dpsm_work/_r10x_*.tmp.py` 等 **47 个**临时脚本 | 未跟踪,**堆在 `_dpsm_work` 顶层** | 清掉或移到 `tests/`;顶层新文件会影响 `output_isolation` 这类验收守卫 |

---

## 4. 下一步(照这个顺序)

```powershell
# 0) 环境:PATH 上的 dotnet 没有 SDK(实测 "No .NET SDKs were found"),必须用这个:
$dn = 'D:\dmmplayer\dotnet-sdk6\dotnet.exe'
$root = 'D:\dmmplayer\rlyehshoujotaix_cl'

# 1) 构建(必须 0 警告 0 错误)
& $dn build "$root\_dpsm_work\src\DpsMeter.csproj" -c Release

# 2) 行为用例(已确认 1875/1875 通过;若你改了用例,先改 Program.cs 的 ExpectedCases)
& $dn run --project "$root\_dpsm_work\tests\BehaviorTests\BehaviorTests.csproj" -c Release -- --quiet

# 3) 变异负控全量(必须 0 失败;脚本在 tests\ 下)
python "$root\_dpsm_work\tests\negative_control.py"

# 4) 验收(必须 0 项)
python "$root\_dpsm_work\n0_acceptance.py" --out acceptance_r111

# 5) 文档同步后跑守卫
python "$root\_dpsm_work\check_docs_123.py"
python "$root\_dpsm_work\check_doc_convergence.py"
```

部署前**必须**先问用户「游戏关了吗」(AGENTS §5),并且**不要**为了验证要求用户离线打一场——是**请求**他打,然后读产物(AGENTS §0.2)。

---

## 5. 环境陷阱(都是实测踩过的)

1. **`dotnet` 路径**:`C:\Program Files\dotnet\dotnet.exe` 没有 SDK;用 `D:\dmmplayer\dotnet-sdk6\dotnet.exe`(6.0.428)。
2. **控制台是 GBK**:工具 stdout 只输出 ASCII,**不要在脚本里 print 中文**;PowerShell 的 `>` 重定向会写出 UTF-16(本会话实测 `ff fe` 开头),要 `Out-File -Encoding utf8`。
3. **写源码只用定点编辑**(edit + 精确替换),**不要** shell 整文件重写——本仓库为此付出过 167 个编译错误和 29 行丢失。
4. **临时文件**放 `_dpsm_work/tests/_*.tmp`,不要放 `_dpsm_work` 顶层。
5. **导出会变**:`exports\` 是活目录(736 份),推理用冻结快照 35 份;引用数字必须说清是哪份文件哪个字段。
6. **两个未归因口径永不相加**(contribution.unattributed vs totals.unattributedDamage);**同队/自我伤害有两套口径**(归属侧已排除,游戏口径仍含)。
7. **`git commit` 前先跑完验证**:本仓库发生过三次"先提交后读验证结果 = 红提交"。

---

## 6. 与用户相关的两条上下文

- 用户 11-01 关心的是 **ルナリス 的奥义/小技能对齐收益**:结论是"小技能刚发动后 0–5 s 内开奥义才不吞一次小技能",那场两次奥义分别差 0.3 s / 1.8 s 就能进窗口(详见上一会话 turn 65 的回答)。`skillTimeline` 段正是为了让这类问题**不用再靠攻击力阶梯反推**。
- 10-29 的战力公式(`POWER-FORMULA.md`)还有三个口子:百分比属性(暴击率/穿透)的精确刻度未定死、3 个レンジャー离群、装备/刻印/觉醒是否进战力未拆。**都标了【推断】,别当结论用。**

---

## 7. 这份文件自己的状态

- 新增于 2026-11-01 12:4x,作者是"看诊会话"(只做诊断与交接,**没有改任何源码/数值/schema**)。
- 已登记进 `check_docs_123.py` 的 `FILES`,并跑过该守卫。
- 它**不**替代 `HANDOFF.md`(那份是逐版交接书);它只描述 **11-01 这一刻** 的断层与接续点。R111 收尾后,把要点并进 `PROJECT-STATUS.md` 顶部即可,本文件留档不改。
