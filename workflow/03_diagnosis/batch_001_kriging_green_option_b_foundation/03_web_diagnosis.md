**总体裁决：`P0_BLOCKER`。不放行在 7ecd199 上启动 E2 确认。** 我在固定提交上复现了 **4 个会返回错误证书的反例**，其中一个通过真实的 Track 2B 采集、前后缀切分和 GoF，在普通尺度上给出 $L=2.000>V^*=1.050$。另有 **1 个直接影响默认开发基准的定理前提问题**，但已有具体修复路径，可以保留大部分实验成果。[固定提交](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/commit/7ecd1992392a1d11f006100de310a357f7ecef46)

- 下载可执行反例、区间数值见证与开发账本复算脚本

我核对了三份附件、指定代码包、测试及其调用的冻结模块。原测试在 -W error 下 **26/26 通过**，SISC 检查复现 **2,304 个事件、900 项任务、792 项策略检查**。附件开发报告与仓库版本逐字节一致。独立重算开发 JSON 的 **2,560 条**部署记录，全部满足 $L\le V^*\le J\le U$，候选策略与选中哈希也一致。这是对已保存账本的复核。本次额外运行了反例、开发图模型检查、前缀重放和一个 50/50 开发策略，没有重跑整套基准，也没有运行确认图。[开发账本](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/retained_evidence/green_kriging_option_b_dev_20261201/summary.json)

## Q1　数学、统计与实现审计

| ID | 级别 | 精确问题 | 最小修复 |
| --- | --- | --- | --- |
| B-01 | **P0** | 半径构图直接调用 cKDTree.query_pairs(r=r_max)。三状态反例中，按输入双精度数精确计算，合法直边的距离平方比 1 小 $1.05\times10^{-17}$，KD 树仍漏掉该边。真实 2/8 分割、GoF 通过，`L_direct=L_row=1.999999999999952`，真值 **1.05**。 | 构造可证明包含全部合法边的候选超集，保留数值不确定的边。无法证明时退回一阶界。[构图源码](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/basis_and_priors.py#L936-L956) |
| B-02 | **P0** | U_global 用 p_ref_e > 0 选取 Böhning 曲率支持。合法 softmax 边的名义概率下溢为零时，该边被删除。两状态反例的真参数位于先验球和拟合椭球内，得到 **$U=0.1000000014<J=0.7931471806$**。同任务行上界为 7.76544。 | 在数学模型的完整支持上包络曲率。无法包络正概率或非有限中间量时，立即返回有效行上界。[曲率与取最小值](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L725-L790) |
| B-03 | **P0** | 公开多步下界接口接收未知支持的 Row-KL 表时，省略可选 rho_unobs_hi 会令未见质量上限等于 **0**。普通尺度三状态例中，真行在 KL 球内，函数认证 **$L=2.000>V^*=1.379885$**。开发 runner 的标准路径显式传了 cap。 | 未提供已证上限时取 1，或拒绝该参数组合。反例显式传 1 后得到安全下界 1.264674。[接口默认行为](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1296-L1312) |
| B-04 | **P0** | 成本带用未缩放的欧氏范数计算偏差。合法微小特征在平方时下溢。单状态、40 次零噪声观测、$B_q=0.5$，真成本 $5.4\times10^{-200}$，最终上端约 $5.0\times10^{-200}$。KT 单独覆盖，GoF 通过。 | 对点态及占用加权成本路径使用缩放、向外舍入的范数与平方和。无法认证时回退 KT。[成本传播](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_cost_certificate.py#L316-L339) |
| B-05 | **P0，理论归因** | 在本环境由默认生成器复建的四张 E2 图上，实际 binary64 成本向量在指定核下的 RKHS 范数下界分别是 **2.537、5.459、1.535、1.473**，全部超过声明的 **0.50**。四张 E1 图也全部超过 0.68。 | 用下文已验证的有限特征条件重写定理，或把理想生成函数至浮点真值的逐点误差传播进证书。[默认模型配置](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1927-L1953) |
| B-06 | **P1** | GoF 可漏掉未访问状态上的失配。另一个接口把调用者显式传入的 B_theta=2.0 静默改为 3D 的 1.3 或 2D 的 1.4。 | 将 GoF 表述为失配检测，覆盖定理明确列出前提。用 None 表示默认先验，记录实际生效值。[先验解析](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1955-L1984) |
| B-07～09 | **P1** | 主表的多步 tabular 和 B1 获得真实邻接；2B 只获坐标和半径。旧 8 图已有公开 Option A 结果。下界缓存缺少任务绑定，开发账本也不足以让第三方仅靠保存的策略哈希重新计算 $J$。 | 分设同信息对照；旧图单列历史复验；确认时先封存任务、策略矩阵和证书，再独立解锁真值。[基准信息流](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/run_option_b_dev_benchmark.py#L183-L275) |
| B-10 | **P2** | 大图 Full 会把默认两轮 improvement 改为一轮，Coarse 默认零轮 polish。公共下界耗时各摊一半，1.59× 对应联算摊销口径。 | 显式运行原版 Option A 两轮，记录实际轮数，另报独立单查询及离线时间。[Full 实现](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L2426-L2459) |

**B-05 有一条能保住开发结果的修复路径。** 对理想实数 E2 高斯成本场，可以解析推出所有风险中心统一满足 RKHS 范数 **≤0.491122**。浮点生成带来的微小高频分量，在接近奇异的精确核 Gram 矩阵中会被显著放大。进一步直接检验算法真正使用的条件，四张 E2 开发图都能找到 $\|w\|_2<0.438$，且逐状态残差至多使用 $B_q\tau_i$ 的 **8.6%**。四张 E1 图对应为 **0.619、6.4%**。因此，我建议把“存在有界的有限维系数及逐点残差包络”写成主定理前提，将完整 RKHS 范数作为充分条件。无须为追求逐位插值而把 $B_q$ 提高到 5.46。对未见图，这项前提仍需事前证明或按冻结规则独立核验。[E2 成本生成器](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/spql_core.py#L1035-L1076)

对交接中特别点名的四项，我的判断如下。

- **Böhning–Ville 主干可以保留。** 全局 Hessian 支配给出可解析积分的似然下包络。在逐边 logit 残差有界时，每个有效命中的条件 KL 均值上界 $\varepsilon_f^2/2$ 有依据。B-02 出现在下游全局策略上界对支持的数值处理。[转移实现](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py#L1031-L1100)
- **Prefix-frozen IIA 的可预见性成立。** 前缀固定 $O_1$ 后，逃逸时似然乘子取 1，命中时取条件似然比，两者加权条件期望仍是 1。逃逸 CP 代码实际按 $1/[Nn(n+1)]$ 分配尾概率，已经处理逐行随机访问次数。[条件筛选](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py#L953-L1035) · [CP 实现](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py#L1258-L1284)
- **占用恒等式与 $z$-空间证明成立于各自前提下。** Proper 策略在此 KL-LMDP 中确定自己的暂态占用。下界的 supersolution 必须针对包含真转移行的乐观算子。B-01、B-03 说明，对一个漏边的算子把残差核验得再精确，也会发出错误证书。[下界核验](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1415-L1458)
- **2B 空间成本使用全日志是合法的。** 前提是坐标、核、landmarks 和超参数在采集前固定，成本噪声满足相应条件。成本和转移证书共享部分观测可用失败预算并集处理。代码中未发现利用真实 $J$ 或 $V^*$ 在 row/MAP 间选策略的证据。[arxiv.org](https://arxiv.org/abs/1102.2670?utm_source=chatgpt.com)

## Q2　两个经验现象

### A. Full 与 Coarse 的选择为什么翻转

| E2 Track 2A，96 项 | row 候选 $J$ | row 候选 $U$ | MAP 候选 $J$ | MAP 候选 $U$ | MAP 入选数 |
| --- | --- | --- | --- | --- | --- |
| Full | 27.512 | 42.222 | **19.966** | 44.448 | **5/96** |
| Coarse | 33.588 | 46.897 | **20.032** | 44.456 | **82/96** |

**选择翻转主要来自 row 候选。** 两个 MAP 的平均上界只差 **0.008**。Full 的 row 候选通常能把上界压到 MAP 以下，Coarse 的 row 候选通常做不到。同一模式内，MAP 的真实 $J$ 在 **96/96** 项上均优于 row。甚至把四种候选合并、重新取最小 $U$，平均 $U$ 也只是从 42.163 降到 42.155，真实 $J$ 从 26.988 变为 26.993。[逐任务候选账本](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/retained_evidence/green_kriging_option_b_dev_20261201/summary.json)

**主确认保留 min-$U$。** 它精确回答“哪个候选可报最小上界”。若还想改善实际部署，可以在开发阶段单列一个规则，例如 $U_{\rm MAP}\le U_{\min}+\Delta$ 时选 MAP，事先冻结 $\Delta$，发布被选 MAP 自己的上界。现有的 $J_{\rm MAP}$ 很值得报告为揭盲后的候选诊断。

### B. 50/50 已有直接开发证据，值得优先于 3D active

我用相同的四条 460k 步开发轨迹重切了前缀。20/80 下，四张图的**实际后缀逃逸率为 39.19%–40.03%**，每状态前缀访问中位数都是 **5**。50/50 下，逃逸率降到 **10.77%–11.17%**，中位数升到 **14**。可进入非退化条件似然的样本从每图约 21.5–21.9 万降到 20.4–20.5 万。

我还固定了开发图 5000 的原始任务 0，只运行一次新的 50/50 Coarse 策略。两种切分都选 row，$V^*=12.664$。

| 同图、同任务、同日志 | $L$ | $J$ | $U$ | 宽度 |
| --- | --- | --- | --- | --- |
| 原 20/80 Track 2B | 0.484 | 39.727 | 141.033 | 140.549 |
| **50/50 Track 2B** | **0.929** | **30.723** | **65.164** | **64.235** |
| 原主表多步 tabular，已知邻接 | 0.722 | 38.914 | 128.950 | 128.228 |

单任务宽度下降 **54.3%**。这足以支持先做四张开发图、96 项的完整配对消融。它还不足以支持“50/50 已解锁 E2”。

我也不建议现在宣称“拓扑样本复杂度相变”。E2 生成器对所有保留下来的轴向相邻自由格点都赋正转移概率。四张开发图上，仅由完整自由格点坐标和 $1.05h$ 重建的半径图，与真支持的**边差均为零**。2B 确实没有接收邻接标签，但实验尚未识别“两个都存在的相邻状态之间有无隐藏墙边”。要支持更强主张，先固定坐标并改变隐藏边，再对 20/80、50/50、被动和主动采集做同预算比较。现有 $1.50h$ 消融也提示了边界：E2 seed 5000 的 Coarse 2B 宽度 **203.565**，比同半径 tabular 的 **185.145** 更宽。[E2 邻接生成规则](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/spql_core.py#L1008-L1062) · [消融报告](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/retained_evidence/green_kriging_option_b_dev_20261201/REPORT_OPTION_B_DEV.md)

## Q3　顶会竞争力

**以当前提交送审，我会建议拒稿后修订。** 最有价值的贡献是按部署策略占用聚合跨状态共享参数的不确定性，并给出可执行策略和双侧界。开发 E2 Coarse 2A 宽度从 **209.489 降到 38.957**，这是值得独立确认的效应。同时，96 项仅 2 项宽度 ≤20，0 项 ≤10。最终下界在全部 96 项上都可由 $L_{\rm row}$ 取得，均值 5.395，而 $L_{\rm direct}$ 均值为 4.511。[开发账本](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/retained_evidence/green_kriging_option_b_dev_20261201/summary.json)

**最高收益的修订，是让审稿人能从实际输入一路验证到实际发出的证书。** 修复五项 P0 后，对同一个候选策略分别计算 tabular-row、结构 row、占用耦合 $U$，再固定 $U$ 比较一步、tabular 多步、结构 $L_{\rm direct}$ 和 $L_{\rm row}$。这样才能量出 81.4% 的紧化有多少来自支持信息、跨状态共享和占用耦合。2A 的已知碰撞邻接可以明确列为任务条件。只要主定理限于离散状态，E3 连续误差可以作为声明边界，其优先级低于修复错误证书。

## Q4　E2 放行条件与预注册协议

**旧 8 图可做历史配对复验。** Option A 已使用这些地图，交接也引用了其结果。要发表“项目层面独立的新图确认”，应在修复和协议封存后生成**另 8 张**地图，并让地图、采集、目标三类随机流都与开发及历史记录分离。[Option A 原确认协议](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/row_confidence_study/run_holdout_replanning.py#L25-L79)

| 冻结项 | 建议协议 |
| --- | --- |
| **唯一主要终点** | Coarse，2A 对**同样获得已知邻接**的多步 tabular。每张图取相同 24 项的平均宽度之比 $R_m=\overline W_{\rm 2A}/\overline W_{\rm tab}$。我建议将成功定义为 **至少 7/8 图严格达到 $R_m<0.50$**，平局计未胜。独立地图下单侧精确符号检验为 $9/256=0.03516$。该门槛检验典型新图上的宽度减半，另行公开八个比值和等权均值。 |
| **样本与方法** | 固定 $8\times24$ 项、每图 460k 被动交互、`gn=38`、episode 100、目标 12 节点。保留一步 tabular、多步 tabular、原版 Option A 两轮、B2 2A、B2 2B。多步 tabular 为 2B 另设**仅坐标＋半径**版本。2B 主协议冻结唯一切分。 |
| **次要终点** | Full/Coarse 的 $J,J-V^*,U-J,L_{\rm direct},L_{\rm row},W$，宽度 ≤0.15/10/15/20 的计数，MAP 可用率与入选率、fallback、运行时间。2B 另报有效命中、逃逸率与占用加权逃逸惩罚。推断单位为地图。 |
| **独立验证** | 学习侧先封存目标 mask、策略 CSR、候选及选择哈希、数据切分和界的分项，再由独立验证器解锁 $P^*,q^*$。核查全部候选的支持、properness、数值包络和部署链。若数值区间不足以裁决，增加精度，仍不可分则记未决。每图每方法 $\delta=0.05$ 与“所有图、所有方法同时 95%”分别声明。 |
| **停止与失败** | 开图前关闭 B-01～05，原回归和冻结基线检查通过，修复版重算完整开发 roster。确认期间固定八图，无效果早停、换 seed、剔除 fallback 或只报成功任务。任何确定的界违反、真值越界访问、哈希失配、非有限部署或缺项都阻止 PASS。仅允许同输入、同代码、同随机流的基础设施续跑。 |

**放行顺序应是：修复四个错误输出，落实有限特征成本契约，在开发图完成 50/50 与同信息对照，然后封存协议并开启真正独立的 8 图。** 这条路线保留了 2A 已观察到的大幅收益，也给 2B 一个能区分前缀不足与拓扑不确定性的公平检验。

Option_B_E2_Audit_7ecd199_ZH.md文档打开文件
