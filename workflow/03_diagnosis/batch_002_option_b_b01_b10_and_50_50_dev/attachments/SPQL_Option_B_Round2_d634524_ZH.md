# SPQL Option B · Round 2 确认前独立审签

**裁决：`P0_BLOCKER`。保留 50/50 切分和 7/8 主终点；拒绝在本提交解锁真实八图。**

审阅对象为 `feat/green-kriging-control-1a` 上用户指定的 [d634524a9f92b9b882766222a0f089ba74ebb00b][commit]。检出的 Git tree 为 `4a5a652dcea27f06ef2f4bb2e589051f6613547d`。审阅了本轮三份附件、Option B 包、两端 CLI、回归测试、上游生成器和公开开发账本。以下反例使用合成输入或开发图 `5000..5003`。标准测试计算了默认名单的整数与摘要，合成流水线使用独立的测试名单。本次未生成真实确认图、日志、任务或结果，也没有关于作者事先看过确认结果的证据。

## 一、固定提交的裁决与独立核验

### P0 · 真值 oracle 可以给错误的上界签发 PASS

**最小例。** 起点 0，状态 1、2 都是目标，所有进入目标的终止费为 0，\(\lambda=1\)，一步成本 \(q=\mathrm{float64}(0.035)\)。被动行及封存策略权重均设为 `[0, 0.9, 0.1]`。任何合法策略一步终止，故 \(V^*=q\)，\(J^\pi\ge q\)；按同一严格归一化的行部署时 \(J^\pi=q\)。取界 `U = nextafter(q, -inf)`，即 `0.034999999999999996`。

| d634524 实际调用 | 返回结果 |
|---|---|
| `certify_true_policy_value_interval`，触发与生产相同的端点精化 | `[0.034999999999999976, 0.03499999999999998]` |
| `_upper_check(J_interval,U)` | `PASS`，尽管 \(U<q\le J\) |
| `certify_true_optimal_value_interval`；用 \(q\) 作下界 | 同一区间，`_lower_check(q,V_interval)` 为 `VIOLATION`，尽管 \(V^*=q\) |

**推导。** 两个 binary64 被动权重的精确和是 \(S=1+2^{-55}\)。高精度策略 oracle 将部署权重除以行和，KL 的参考权重却直接取原始被动 CSR。两行取相同权重时，算出的“一步 KL”正是 \(-\log S<0\)。最优 oracle 在 Cole–Hopf 方程里也使用原始被动质量。这解释了两个 oracle 为何能彼此吻合且同时低于 \(q\)。E2 生成器的浮点除法会自然产出同类输入；开发图 5000 的 15,604 行中，15,186 行的精确和异于 1。源位置为 `spql_core.py:1056–1062`、`multistep_certificates_and_spql.py:1021–1029,1113–1122,1227,1242–1250,1283–1289` 及 `verify_option_b_confirmation.py:58–70`。[被动行生成][generator] · [高精度真值路径][mp] · [策略参考权重][piref] · [最优真值路径][vref] · [端点判定][compare]

**开发图复现。** 固定 `seed=5000, gn=38, s0=0, G={1,…,12}`，策略在 0 确定性跳至 1，其余非目标行取自环，支持与 properness 检查通过。构造的上界为 `0x1.3a3c659408edbp+0`。二进制浮点输出的两端均小于以下两个独立解析真值。

| 量 | 数值 |
|---|---:|
| 返回区间 | `[1.2274840818799277, 1.227484081879928]` |
| 返回的上端点／待验 \(U\) 的精确值 | `1.2274840818799279684725433980929665…` |
| 按严格归一化的被动行，\(q_0-\log(p_{01}/S_0)\) | `1.2274840818799280203587014182499217…` |
| 按默认采样器的实际边概率，\(q_0-\log p^{\rm sample}_{01}\) | `1.2274840818799281476393223347087648…` |

这条边的原始权重为 `0x1.36f93f13ea3edp-2`，采样概率为 `0x1.36f93f13ea3ecp-2`。验证器返回 `PASS`。在**实际保留的开发任务** `map=5000, task_seed=5600, task=0, s0=8273` 上，一条通往目标 11053 的 24 步审稿构造路径也复现了同方向越界，详见附件。两项实验验证的是裁判可误签；均没有把这个策略归为作者的已部署策略，也没有观察真实八图主终点。

**采样层还有独立反例。** 取精确和为 1 的合法行 \((1/2,2^{-54},1/2-2^{-54})\)。`np.cumsum` 的阈值为 `[0.5,0.5,1.0]`，故 `searchsorted(...,side="right")` 永远不会采到中间边，连支持集合都变了。若策略确定性走该边，一步成本 0.1，oracle 给出的名义区间为 `[37.52994775023634,37.52994775023772]`，实际采样核对应的 KL 为无穷。这一例与随机数的位数无关。开发图的表格使用本次 NumPy/PCG64 默认双精度的 \(2^{-53}\) 均匀格点计数及最后一项的剩余质量。[采样器][sampler]

**修复验收。** 明文冻结一个行随机核 \(P^\star\)。采样分布、支持、\(V^\star\)、\(J^\pi\) 的 KL 分母、结构假设和数据指纹要引用同一对象。可以用确定的整数质量构造与抽样，或对严格归一化的权重精确抽样，并对实际数值偏差给出有方向的包络、将其传播进终点及概率事件。仅给最终比较加 epsilon、仅归一化部署策略、或只加高精度位数，均不能修复上述反例。两种 oracle 都要加入上下两个方向和零质量边的回归。

### P1 · 一个可改变主判断的封存件一致性缺口

`run_option_b_confirmation.py:529–543` 为每个方法、每个任务生成**一个**下界，Full、Coarse 两次调用复用。`verify_option_b_confirmation.py:172–183,422–442` 逐条检查 `L=max(L_direct,L_row)` 并重算缓存的**输入**键。它没有核验这两份下界输出相同，也没有重算主比较两臂的端点来源。[生产端共享下界][shared] · [验证端键检查][claim] · [逐模式读取][modes]

用仓库同型的 16 状态双图合成夹具，图 71/72、各两任务，`T=5000`，测试通过阈值为 2/2。只将 known comparator 图 71 的任务 0 和图 72 的任务 1 的 **Coarse** 三个下界写成同一个合法一步下界 0.1。Full 仍分别为 2.9359023016107804 和 3.0817161049325383。故意不一致的记录在封存前产生，全部策略、合法上界和独立 oracle 都保持同一设置。

| 合成负对照 | 两图的 \(R_m\) | 通过数与裁决 | 违例／未决／完整性错误 |
|---|---|---|---|
| 原生产端 | 0.549577235，0.520249047 | 0/2，FAIL | 0 / 0 / 0 |
| 两份 Coarse 下界有误后，照常封存与重放 | 0.462045376，0.422878125 | 2/2，PASS | 0 / 0 / 0 |

这个例子里的下界都是真下界。退化的对照方法抬高了主比率的分母，真值验界当然也会通过。修复应将两种模式指向一个下界对象并复核相同字段；为抵挡所有模式共同使用错误数值，应从同一公开输入重建冻结的两个主方法，核对策略选择、候选端点及用于比率的 \(L,U\)，或保留并验证等价的逐端点计算见证。合成负对照应触发完整性错误。没有据此推断作者篡改了数据。

### P1 · 起点不可达行导致误报违例

\(s_0=0,G=\{1\},q=1,\lambda=1,\phi=0\)。真转移 \(0\to1,1\to1,2\to2\)，封存策略为 \(0\to1,2\to0\)。从起点一步终止，无 KL 代价，冻结 evaluator 返回 \(J(0)=1\)。新的支持判定先检查全部行，看到不可达的 \(2\to0\) 后拒绝；新 oracle 返回 `(inf,inf)`，验证端计为 `VIOLATION`。在支持图上先求首次到目标前从起点可达的非终止行，再在这些行上检查绝对连续性和 properness。保留一个“错误边变为可达”的配对测试。[冻结 evaluator `spql_core.py:731–747`][oldpi] · [独立 oracle `multistep_certificates_and_spql.py:1217–1225`][newpi] · [验证器 `verify_option_b_confirmation.py:244–254,288–293`][admissible]

### P1 · 双签回执与当前工作树的提交未绑定

`run_option_b_confirmation.py:641–655` 仅要求 `head_sha` 为真值。让测试控制器返回正确的准入、层级和两项审签布尔值，`head_sha="deadbeef"*5` 即可通过。仓库自己的 `tests/test_kriging_green_certificates.py:1640–1654` 也接受与实际提交不等的 `abc1234`。`protocol.json` 保存源码摘要，`sealed_manifest.json` 保存协议及文件摘要，但没有建立“controller 批准的提交 = 实际执行提交 = 预注册双签提交”的等式。此例不要求真实的 controller 曾经发错回执。修复时校验三者的完整 SHA、clean 状态和门禁结果，将回执摘要归入实验记录；在解锁机上独立校验不由结果目录自身提供的封印摘要。[门禁][gate] · [相关测试][gatetest] · [封印][manifest]

### P1 · 声称位级覆盖时的成本传感器前提

`spql_core.py:1147–1159` 声明条件无偏。取 `q_min=0, q_max=1, noise_std=0.5, q=2^-60`，其 `eta=1`，返回 `1{rng.random()<2^-60}`。双精度均匀格点上只有 0 满足条件，故期望是 \(2^{-53}\)。这反驳“所有合法输入下逐位精确无偏”的代码声明。它没有展示当前 E2 的已报告成本界越界。对确认所用成本分布应定义采样的真实条件均值并与 oracle 对齐，或在鞅带、有限特征见证和误差传播中为传感器偏差留出可证明的预算。[传感器][sensor] · [采集调用][sampler]

### P2 · 公开复核与方法声明

- 公开开发账本声明共 3,755 个策略，压缩包 SHA-256 为 `2bc87a374d0b77eea28927ff76427170e6928451ab3f974d3855a5a1f929ce2b`。固定提交的开发目录仅含 `summary.json` 和报告。请提供原始内容寻址归档或可取得的同摘要副本，以便第三方逐策略重算。Tier-1 文档明确称其在本地检查过该未跟踪归档。[公开目录][devdir] · [Tier-1 的范围][audit]
- 完整开发结果来自先前生成代码；最终树改动了成本、转移和多步 oracle 等文件。保留报告中的证据归属：`0975c58` 的账本、`d634524` 的单任务两 Coarse 臂位级一致、`d634524` 的测试分别登记。修复 P0 后以统一真值语义重验支持论文结论的开发记录，并以原始策略摘要或重跑说明区分来源。[来源校验及豁免 `run_option_b_confirmation.py:229–247`][sources]
- 逐图只实现了成本有限特征见证；转移侧在 `verify_option_b_confirmation.py:115–125,412–418` 对照 `B_theta=1.3,eps_logit_inf=0.028` 等配置。若发表逐图无条件 PAC 结论，需要生成器一致证明或解封后检查同一个转移参数的白化范数和所有相关边的 logit 残差（允许逐行加常数），分别使用 2A / 条件 2B 实际的基和 `h_ref`。否则应明示定理为条件性结论。GoF 通过和有限任务的覆盖均不能证明这项前提。[配置][model] · [实际见证][costw]
- 可选熵为空即可运行。大小写相异的十六进制文本会改变 roster。`SEED_MASK = 2**31 - 1000` 的按位与只留下 23 个有效位，并非在该整数上界内均匀抽样。若保持该映射，应登记实际抽样总体和规范的小写编码。若改成对所声明范围的无偏抽取，应在接触 holdout 前随新版本冻结。[种子定义][seed] · [生成与去重][derive]

## 二、50/50、信息隔离与 7/8 是否成立

**开发证据支持冻结 50/50。** 我将主面板、半径消融及 50/50 新增行去重，复核了 3,232 条部署记录、10,864 个策略角色与同日志／任务指纹。按开发 runner 明列的有限上下界得到 42,112 次比较，全通过；再对可用候选的 `U_struct_row` 核验 4,400 次，也全通过。Tier-1 的 44,856 次包括别名，计数定义不同。这些均为保留区间与证书之间的算术重放。独立于该区间构造的真值反例已列于上文。[开发检查 `run_option_b_dev_benchmark.py:286–315`][devchecks]

| E2 开发，四图×24 任务 | 匹配 tabular 半径基线宽度 | 2B · 20/80 | 2B · 50/50 | 50/50 相对基线变化 |
|---|---:|---:|---:|---:|
| Coarse 平均 \(W\) | 210.116 | 208.077 | 113.886 | −45.8% |
| Full 平均 \(W\) | 184.952 | 180.798 | 97.311 | −47.4% |

Coarse 在四图都收窄。2B Full 的 \(J\) 从 56.591 上升到 58.622，而 Coarse 的 \(J\) 从 61.566 下降到 53.471。2A Coarse 同策略结构逐行与全局上界均值分别为 70.353、44.352；与 known tabular 比较的整体方法宽度为 38.957 对 209.489。论文应区分同策略上界归因、整体方法宽度和实际 \(J\)。2A 与 known 对照共享任务、数据和二值支持，只有 2A 使用坐标和空间结构先验。2B 和 radius 对照共享坐标与半径。当前 E2 自由格点和 `1.05h` 半径恰能恢复六轴邻接；对半径内存在额外禁边的环境仍需独立证据。[方法输入][inputs] · [图构造][generator]

**数据路径。** 固定切分为一条 460,000 步日志上的时间顺序 230,000／230,000，prefix 固定观察支持，suffix 用于条件转移推断。生成端先从模拟器采集日志、借真实无权图和房间标签生成同一组跨区查询，再清除 `env`。规划器接收各自允许的输入；从代码及合成回放，没有观察到数值 \(P^\star,q^\star,V^\star,J^\pi\) 回流到拟合或选策。这是可信代码的数据流隔离。默认名单可计算、输出目录可写这一事实意味着实验的不可回看性仍需要独立保管和时间戳。[切分][cut] · [任务生成][task] · [规划器调用][inputs]

**主终点。** 保留每图相同 24 个任务上的 \(R_m=\sum_t(U_{A,t}-L_{A,t})/\sum_t(U_{K,t}-L_{K,t})\)，A、K 分别为 Coarse 2A 和 Coarse known tabular。对封存的 binary64 端点使用 `Fraction` 严格比较 \(R_m<1/2\)，相等计负。分母非正、主比率缺失、违例、未决、完整性错误或名单不全都阻断通过。独立同分布地图级判定（或独立、各图成功率均不超过 1/2）下，至少 7 胜的单侧尾概率上界是 \(9/256\)，8 胜时为 \(1/256\)；在等概率边界达到。图内任务可相关，推断单位为 8 个“图＋采集流＋任务流”。应预先申明图级抽样／独立性假设和真实抽样机制；哈希不重复自身无法证明独立性。`delta=0.05` 为每图每方法的共同证书事件，不给出所有图和方法的同时 95% 保证。2B、Full、\(J\)、运行时间及消融保持次要或描述性分析。[精确宽度及比率][width] · [主判定][wins]

## 三、下一轮签收与运行边界

1. **当前记录阻断。** 为本提交登记 `P0_BLOCKER`。保持八图封闭。修复点落入新 SHA 后，用上面的正反例和 `pytest -W error`、SISC 冻结检查重验，单独记录任何生成器或采样法变化对开发账本可比性的影响。涉及模型改变时，在独立数据解锁前重做 4 图开发面板。保持已选 split、两主臂、0.50 界值和 7/8 规则。
2. **新 SHA 双签后才 freeze。** 干净的 detached worktree 是合适做法。用外部的双签记录核对完整 `git rev-parse HEAD`、tree、`git status --porcelain --untracked-files=all`；排除可覆盖导入的其他 checkout。记录 Python、NumPy、SciPy、mpmath、BLAS、线程设置及可信 controller 身份。结果目录设在 worktree 外。先固定唯一 run ID，明确采用现有唯一定序名单，或预承诺一个尚未可知的独立熵源、取值时点及小写编码；不要在看到地图、宽度或日志后更换熵或目录。
3. **先协议，后一次执行。** 外部留存带时间戳的 protocol SHA、完整门禁回执和其 SHA。运行前核实 `check-pre-experiment --experiment-tier confirmation` 指向同一 worktree、同一双签 SHA。执行 `execute` 后，在任何 oracle 重放前由独立保管者固定 `sealed_manifest.json` 摘要以及 8 组收据／CSR 归档；验证端以外部留存值为输入。普通文件锁及同目录摘要可检测误写，但不能鉴别整套文件同时被替换。
4. **恢复边界。** 基础设施中断只能以同 SHA、同环境、同协议字节和已封存产物原摘要续跑缺失部分。发现 SHA 不符、输入摘要变化、数值未决、缺任务或违反证书时，保留该次的失败／未决记录。封存后执行独立 verify，一次性发布八图各自的比率、门控计数、两种 oracle 的区间和摘要；轮次、分母、fallback 均依冻结规则。真实结果可见后如修改规则或实现，后续确证须有新的预注册和独立样本。

**复现环境与边界。** Python 3.12.14、NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0。本次在固定树上禁用外部 pytest 插件并以 `-W error` 运行指定测试，46/46 通过。SISC `check` 复核 2,304 事件、900 个不同几何任务、792 项策略核验。Round 1 四项原反例复验结果分别为（B-01）\(L=0.9999999999999697\le1.05\)，（B-02）\(U=7.76544\ge J=0.793147\)，（B-03）\(L=1.2646743\le1.3798855\)，（B-04）\(5.4\times10^{-200}\) 在返回成本带内。B-05 的有限特征表述、B-06 的显式参数、B-07 的匹配基线和 B-10 的预算修复均有对应实现或回归。B-08/B-09 的签收条件仍受上列 P0/P1 影响。此审阅未改动提交，没有重跑整个开发规划实验，没有为该版本签发 Tier-2 放行。

[commit]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/commit/d634524a9f92b9b882766222a0f089ba74ebb00b
[generator]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/spql_core.py#L1039-L1064
[mp]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1113-L1125
[piref]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1227-L1250
[vref]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1280-L1304
[compare]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L58-L70
[sampler]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/basis_and_priors.py#L305-L333
[shared]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L529-L543
[claim]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L170-L189
[modes]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L422-L442
[oldpi]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/spql_core.py#L731-L747
[newpi]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1217-L1225
[admissible]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L239-L254
[gate]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L641-L655
[gatetest]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/tests/test_kriging_green_certificates.py#L1640-L1654
[manifest]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L625-L637
[sensor]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/spql_core.py#L1140-L1159
[devdir]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/tree/d634524a9f92b9b882766222a0f089ba74ebb00b/retained_evidence/green_kriging_option_b_dev_round2
[audit]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/workflow/03_diagnosis/batch_002_option_b_b01_b10_and_50_50_dev/02_codex_audit.md#L19-L23
[sources]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L229-L247
[model]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L113-L127
[costw]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L412-L418
[seed]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L57-L59
[derive]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L196-L219
[devchecks]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_dev_benchmark.py#L286-L315
[inputs]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L552-L566
[cut]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/basis_and_priors.py#L329-L357
[task]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/spql_core.py#L1093-L1121
[width]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L468-L470
[wins]: https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/d634524a9f92b9b882766222a0f089ba74ebb00b/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L589-L618

