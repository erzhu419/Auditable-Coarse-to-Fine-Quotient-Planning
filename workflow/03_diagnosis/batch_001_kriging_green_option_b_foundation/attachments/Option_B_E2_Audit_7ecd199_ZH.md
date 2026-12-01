# Option B 封存前技术审计与 E2 确认协议
 
**裁决为 `P0_BLOCKER`。当前提交不放行 E2 确认。** 有四个可在公开接口复现的错误证书，另有一项直接影响开发基准解释的成本模型前提错误。四张 E2 开发图上，实际有限特征又满足一个较弱且足够的成本条件，可以据此修订定理并保留经复核的数据。原 8 张 Option A 地图可以用于历史配对复验。要声称独立新图确认，需要另取 8 张从未参与本项目开发或确认的地图。

审计对象为 `feat/green-kriging-control-1a` 的 `7ecd1992392a1d11f006100de310a357f7ecef46`。核对了三份附件、包内五个实现/实验模块、导出接口、README、测试、调用的冻结模块和开发账本。附带的数值证据包可以在该提交复验。此次审阅没有运行确认种子或逐图读取旧确认结果，也未改动仓库。[固定提交](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/commit/7ecd1992392a1d11f006100de310a357f7ecef46)

## 一、验收账与优先级

- 开发报告附件与提交中的报告 SHA-256 相同，前缀为 `55059a35be9d`。开发 JSON 的 8 个 Option B 文件哈希全部吻合。修复报告末尾的「待重跑」描述先前的交接时间点，指定提交已包含重新生成的报告和账本。
- 独立运行原测试，在关闭与项目无关的 pytest 自动加载插件后，`-W error` 下 **26 passed in 101.50s**。冻结 SISC 检查独立通过，重验了 2,304 个事件、900 项几何任务、792 项策略检查。
- 从逐任务 JSON 重算了 **2,560** 条部署链、已记录的候选界及选择哈希。均通过。总数为四面板的 2,400 条加半径消融 160 条。重复规划模式、算法与消融会重复使用地图、轨迹和任务，2,560 只能作为记录数。没有重新执行全部 2,560 次策略求解。额外执行限于反例、已有开发地图上的切分和模型检查，以及一个 50/50 Coarse 策略探针。[开发账本](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/retained_evidence/green_kriging_option_b_dev_20261201/summary.json)

| ID | 级别 | 精确问题与影响范围 | 最小处置 |
|---|---|---|---|
| B-01 | P0 | 半径图用浮点 KD 树以原半径截断。真实距离小于半径的边也会被漏掉。在真实 2/8 采集、GoF 通过时，2B 返回 $L=2$，而 $V^*=1.05$。同一机制影响 radius-only tabular。 | 用可证明的保守候选超集。规则格点用整数邻接或桶。任意浮点坐标须证明粗筛包含所有合法边，边界不确定的边一律保留。无法保证时退回安全一阶界。 |
| B-02 | P0 | `U_global` 用 `p_ref_e > 0` 构造 Böhning 曲率支持。名义条件概率下溢时会删除数学上合法的边。真参数在先验和拟合椭球内仍得 $U=0.1000000014<J=0.7931471806$。 | 对模型支持的所有边计算全局曲率。使用 log 概率和可验证的质量包络。任何未包络的正质量、非有限中间量立即回退到有效 row 界。普通与严格警告模式都要有回归。 |
| B-03 | P0 | 公开多步下界函数接收未知支持的 Row-KL 表，同时省略 `rho_unobs_hi`，会把可选容量变为 0。三状态精确解为 1.379885，函数认证 2。开发 runner 的标准调用显式传 cap。 | 未给出证明过的 cap 时取 1 或拒绝此参数组合。零值只对已证明其补集质量为零的支持成立。 |
| B-04 | P0 | 成本证书在未缩放的欧氏范数中先平方。极小但合法的特征令偏差项下溢，普通 $B_q=0.5$、零噪声、GoF 通过时 KT 覆盖真值、结构交集排除真值。 | 缩放后向外包络 bias、leverage 和加权 residual 的范数/平方和，覆盖点态与占用加权调用。无法认证时返回 KT 或合法成本范围。 |
| B-05 | P0，限理论归因 | 在本环境复建的 E2 四张开发图上，**实际 binary64 成本向量**对指定精确 RBF 核的最小 RKHS 范数均大于声明的 0.50。E1 四张图同样超过 0.68。这使 README 的完整 RKHS 假设不能直接证明这些账本上的 B2 区间。尚不能据此判定账本数值越界。 | 给理想生成函数的范数及到实现值的逐点误差证明，并将误差加入证书。或直接证明实际有限特征的范数与残差契约。对未见图使用预先固定的证明或验收规则。 |
| B-06 | P1 | GoF 在 cliff 的一张图上成功拒绝。未访问区域可以与观测数据完全兼容并严重失配。显式传入 `B_theta=2.0` 也会被解释为使用默认值，在 3D 静默改为 1.3。 | 将覆盖写成有条件定理，GoF 写成可拒绝诊断。用 `None` 表示默认值，保留显式参数并落盘生效配置。记录 B1 活跃行残差 0.032 的假设。 |
| B-07 | P1 | 主表的 tabular-multistep 与 B1 获得 `sup_true`，2B 只收坐标和公开半径。主 E2 地图的完整自由格点名录和轴步长足以重建邻接。E1 与 E2 同时改变维数、地图、采集、访问密度。 | 给 2A 和 2B 各自匹配信息的表格对照。若要识别拓扑因素，开发集固定坐标并删除原本合法的相邻边，做同地图、同预算的采集/前缀消融。 |
| B-08 | P1，独立确认设计阻断 | 提议的旧 8 图已用于 Option A，并已公开其结果，交接本身也用了该结果。重新运行新方法无法恢复项目层面的独立性。 | 旧图标记为历史配对复验。真正确认另设封存的 8 图及采集、目标随机流。 |
| B-09 | P1 | 账本保留策略哈希，缺乏可单独验证的完整策略与目标绑定。公开 `precomputed_lower` 是没有任务绑定的字典。真值和策略在同一 worker。$J$ 的稀疏浮点求解有残差检查，但没有返回价值区间。 | 把下界缓存绑定到地图、数据、查询、配置。先封存策略及证书，再由独立 verifier 重建或读取策略、核对摘要并用数值区间裁决。 |
| B-10 | P2 | 大图 Full 的 `improvement_rounds=2` 实际走 1 轮，Coarse 默认 0 轮 polish。`query_ms` 各记公共下界耗时的一半。2A 3D 的 1.59× 是联算摊销口径。 | Option A 显式调用冻结两轮实现。报告实际轮数、独立单查询、共享下界和离线时间。标称模型的 Full-MAP 候选与最终部署策略分别命名。 |

定位见[半径构图](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/basis_and_priors.py#L936-L956)、[全局曲率](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L725-L790)、[缺省未见质量](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1296-L1312)、[成本传播](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_cost_certificate.py#L316-L339)、[默认先验](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1927-L1984)、[基准输入与选择后评估](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/run_option_b_dev_benchmark.py#L183-L275)。

## 二、Q1：定理、可预见性和反例

### 可以保留的证明步骤

1. **Böhning–Ville。** 在有限 softmax 行，负对数似然的 Hessian 是特征在该行分布下的协方差。对任意投影方向，类别协方差被 $\tfrac12(I-\mathbf1\mathbf1^\top/k)$ 支配，故可用同一矩阵对所有参数作二次下包络，再对固定高斯先验积分。配方后丢弃非负平方项给出保守界，近似 MAP 需另计梯度残差。「零 Laplace 误差」适用于此积分不等式。并未精确求出原积分。真分布为分母的混合似然比可应用 Ville。参数仅近似真 logits 时，须另算真分布与模型分布的对数似然差。逐边残差绝对值上限为 $\varepsilon_f$ 时，Hoeffding 引理给每个有效命中至多 $\varepsilon_f^2/2$ 的条件 KL 均值，中心项对应方差代理 $\varepsilon_f^2$。代码分配了单列的失败预算。在定义好的参数域、可预见特征、正确支持和残差假设下，我没有找出这一概率论主干的反例。[转移实现](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py#L1031-L1100)
2. **Prefix-frozen IIA。** 按原始交互时钟，给定历史和当前行，逃逸时乘子等于 1，命中 $O_1$ 时乘以候选条件概率与真实条件概率之比。条件期望等于 $(1-p_{\rm in})+p_{\rm in}\sum_{j\in O_1}p^*(j\mid O_1)q(j\mid O_1)/p^*(j\mid O_1)=1$。命中指示不必在抽样前知道。只把有至少两个候选的命中计入有效似然时钟是合理的。代码实际按 $1/[Nn(n+1)]$ 花费逃逸 CP 尾概率，故在适应性逐行访问下有时间并集保障。真实采集器确实按步号拆分。公开 split 对象验证窗口、存储独立及计数和，嵌套数组仍可修改，无法凭对象本身证明第三方任意提供的汇总具有真实时序。确认时应保留日志和切分摘要。主动模式用已观察边导航，会消耗预算且不把这些受控转移当作被动抽样。[前缀与似然](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py#L953-L1035) · [CP 花费](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/kriging_transition_certificate.py#L1258-L1284)
3. **2B 空间成本用全日志。** 坐标、核、超参数及确定性 landmarks 在采集前固定，当前状态在采成本前可知。噪声条件中心为零且有界，正则项和先验约束有效时，可用全部合格成本观测构建自归一化置信集。成本与转移共享观测不需要统计独立，组合凭共同高概率事件及预算并集。B1 的图基由 prefix 决定，结构拟合限于 suffix。Nyström 尾界解决给定函数类的近似误差。模型成员资格仍须证明。[成本调用](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1897-L1953)
4. **两个规划定理。** 在本 KL-LMDP 中，部署动作指定下一状态分布 $\Pi_i$。在从起点可达的暂态集内，properness 给出有限 $\nu=(I-\Pi_{XX}^\top)^{-1}e_s$，因此 $J^\Pi=\phi_G+\sum_i\nu_i[q_i+\lambda D_{\rm KL}(\Pi_i\Vert P_i^*)]$。同一组结构参数跨行进入求和，这是有价值的耦合。模型集是成本置信集与转移置信集的共同事件。代码分别处理成本与漂移，论文不宜描述为已估计成本、漂移交叉协方差的大椭球。下界方面，切平面与 Bregman 余项给 softmax 的上下包络。对**包含真实行分布**的 box/simplex 及未见质量约束，最大化期望 desirability 给出乐观算子，若 $q_{\min}>0$，收缩模量至多 $e^{-q_{\min}/\lambda}$。用正部残差除以收缩余量可上包络最优 desirability，取负对数给成本下界。B-01、B-03 都使可行集漏掉真行。对该错误算子通过残差核验，仍会发错证书。[z 空间核验](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L1415-L1458)

### 四个错误输出

- **B-01，普通尺度。** 状态坐标为 $0,x/2,x$，其中 $x=(0.8479130511848841,0.5280743274752192,0.046700773997172554)$。把输入双精度数当精确有理数，$\lVert x\rVert^2-1=-1.0487449747\times10^{-17}$。公开半径 1 必须包含 $0\to2$。真实环境每行都一步转到目标 2，成本 1.05，合法范围 [1,1.1]。只从目标采 10 步，集合构造漏掉未采到的合法直边。真实 split、零噪声、GoF 通过，得到 $L_{direct}=L_{row}=1.999999999999952$。证据包另给精确距离计算。开发 E2 的 $1.05h$ 留有余量。
- **B-02，椭球内部。** 两状态、全支持、自环基准 logit 为 −800，自环系数真值为 800，先验标准差为 400，其余真系数为 0，使真转移概率为 $1/2,1/2$。仅观察一步到目标，部署确定性到目标的策略，$q=0.1,\lambda=1$。后验椭球距离 1.9999999943，小于半径 4.8792418583。全局上界 0.1000000014，真 $J=0.1+log 2=0.7931471806$，行上界路径给 7.76544098。默认警告策略仍返回有限错误值，严格警告模式会中断。修复时必须保护所有进入 $min$ 的候选界。
- **B-03，普通尺度。** $s\to a$ 和 $s\to g$ 各半，$a\to g$ 必然，$g$ 为目标，$q=\lambda=1$。经验起始行只见 $a$，Row-KL 半径为 1，经验行到真行的 $D_{\rm KL}(\hat p\Vert p^*)=\log 2<1$，所有支持边的 box 是 [0,1]。公开函数省略 cap 得 $L=1.9999999999999512$，真值 $1-log[(1+e^{-1})/2]=1.3798854930$。显式传 cap=1 得安全 $L=1.2646743359$。
- **B-04，成本带。** 一状态 40 次无噪声观测 $q^*=5.4\times10^{-200}$，已知范围 $[0,10^{-199}]$，$\Psi=10^{-200}, B_q=0.5$。相对 $q_{mid}$ 的真系数约 0.4。结构加 KT 的最终上端为 $5.0000000000000017\times10^{-200}$，KT 单独上端为 $7.9406433664\times10^{-200}$。GoF 通过。测试要断言真值包含关系，不能用默认绝对容差。

### B-05：最相关的基准前提

对任何有限坐标集、核 Gram 矩阵 $K$、目标 $y=q-q_{mid}$ 和自选对偶向量 $a$，再生性质给出 $\lVert y\rVert_{\mathcal H_K}\geq \lvert a^\top y\rvert/\sqrt{a^\top K a}$。这个方向不需要反演接近奇异的 Gram 矩阵。对 E2 的完整 $9^3$ 个自由格点，取 $a_{ijk}=c_ic_jc_k, c_i=(-1)^i\binom{8}{i}$。权重和为零，常数核项消去，RBF 二次型可分成三个一维二次型。整数权重、原始 binary64 值的精确有理表示和 70 位区间运算即可核验下表。E1 采用已保存的对偶系数，75 位区间独立核验。这些是**范数下界**。

| 开发图 | 生成器目标与核 | 代码的 $B_q$ | 依 seed 顺序验证的范数下界（近似显示） |
|---|---|---:|---|
| E1，2000–2003 | 本环境实际浮点成本、$\ell=0.28$ | 0.68 | 0.872768，0.884064，0.772567，0.900025 |
| E2，5000–5003 | 本环境实际浮点成本、$\ell=0.40$ | 0.50 | 2.537067，5.459389，1.534563，1.473398 |

对理想实数 E2 生成器则有积极结果。$q-q_{mid}=-0.2025+0.16e^{-\lVert x-c\rVert^2/0.25}$，裁剪不激活。用常数核与 Gaussian 核的直和分解，$\ell=0.4, s^2=0.125, d=3$ 给

$$
\lVert q-q_{mid}\rVert^2_{\mathcal H_K}
\le 1.25\left[0.2025^2/0.25+0.16^2
\left(\frac{s^4}{\ell^2(2s^2-\ell^2)}\right)^{3/2}\right]
< 0.491122^2.
$$

有限域限制只会降低这个上界。基准中的成本经过浮点生成，再用精确 Gaussian RKHS 衡量逐位插值代价，两个目标可以有完全不同的范数。同一原因也表明，只为满足逐位插值而把 $B_q$ 上调到超过 5.46 会白白加宽区间。优先证明理想函数加逐点生成误差，或改用推导真正需要的 $\exists w:\lVert w\rVert\le B_q,\quad |q_i-q_{mid}-\Psi_i w|\le B_q\tau_i+\varepsilon_i$。后者可以成立，即使表中完整 RKHS 假设失败。独立真值核验放在策略封存后。若要预先声称全生成器 PAC 覆盖，还需对所有允许地图给出证明，或使用生成前声明的有效上界。[E2 生成器](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/spql_core.py#L1035-L1076)

**GoF 的边界。** 令两状态的特征都为 1，仅在状态 0 观察 10,000 次成本 0.4。保持观测相同，把未访问状态 1 的真成本从 0.4 改成 0.9。现有 GoF 可以通过，并给状态 1 区间约 [0.379,0.421]。这证明「任何失配都会触发回退」不可成立。Panel D 支持的是该特定 cliff 被两个检测器检出。建议论文具体写出实现的上界条件，并保留失败时回退的实测结果。

**真值使用。** benchmark 把 $(P^*>0)$ 只作为声明允许的已知支持送给 2A，以及给 B1 和主多步 tabular 的支持路径。2B 不接收该矩阵。生成器使用真核采样，评测用真实房间标签构造跨区域目标。我未发现利用 $J_\mathrm{true}$ 或 $V^*$ 选择 MAP/row 的证据。坐标目录暴露自由空间信息，故需要准确描述「无直接邻接标签」。开发记录中的 `e2_holdout_seeds_touched: 0` 是固定写出的字段。代码的 seed 白名单和流重叠检查是额外证据，不能凭一个计数器证明所有历史进程从未接触任何地图。[任务定义](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/spql_core.py#L1080-L1123) · [基准防重叠检查](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/run_option_b_dev_benchmark.py#L160-L172)

**开发图可以保留的条件证据。** 在实际存储的 $\Psi$ 上，用 landmarks 方程找出一组 $w$，再检查每个状态的残差并加入点积舍入上界。四张 E2 图均有 $\|w\|_2<0.438$，最坏残差占允许尾差的比例小于 0.086。四张 E1 图相应低于 0.619 和 0.064。这支持将**有限特征存在性条件**列为主定理前提，完整核空间范数列为充分条件。另按 E1/E2 的生成漂移方程、轴向位移和可学习的自环常数核查参数，四张 E2 开发图均找到低于 0.028 的逐 logit 残差和低于 1.3 的白化范数的数值见证。以上是开发图真值隔离后的核验，未来地图仍须按事先固定的协议处理。

## 三、Q2：两个经验现象

### A. 为什么 Full 的 $U$ 更紧，而 Coarse 的部署 $J$ 更低

以下在 E2 Track 2A 同一批 96 项上复算。row 行用 `J_row_cand/U_row_cand`，这是 row 策略本身的候选值。账本的 `J_row/U_row` 另指用纯行上界评估后获选的策略，混用两套字段会得出错误解释。

| 模式 | row 候选 $J$ | row 候选 $U$ | MAP 候选 $J$ | MAP 候选 $U$ | 选 MAP | 部署 $J$ | 部署 $U$ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full | 27.512 | 42.222 | 19.966 | 44.448 | 5/96 | 26.988 | 42.163 |
| Coarse | 33.588 | 46.897 | 20.032 | 44.456 | 82/96 | 21.262 | 44.352 |

每张图 Full 的 MAP 入选数为 1、1、2、1，Coarse 为 20、23、17、22。同模式下 MAP 的 $J$ 在 **96/96** 项都低于 row。Full 形成了上界更紧的 row 候选，大图用一轮 robust improvement。Coarse row 来自 portal 近似，默认零轮 polish，平均上界升高到 46.897。两个 MAP 候选的平均上界只差 0.008，四张图上 Full 均较少选择 MAP。代码逐项比较候选 $U$，平局归 row。这里已能诊断选择翻转；若要细分为访问次数、漂移线性项或曲率余项的贡献，现有账本没有逐候选的完整分项，应该增记，不宜猜测。

**保留主策略 min-$U$。** 它在给定候选中最小化可报告上界。开发账本内把四种候选并成一组，平均 $U$ 从 Full 的 42.163 降至 42.155，真实 $J$ 从 26.988 到 26.993。单纯扩充候选几乎没有改变部署表现。要研究另一个决策目标，可另行注册「若 $U_{\rm MAP}\le U_{\min}+\Delta$ 则取 MAP」或「在预置上界预算内最小化模型预测代价」。发布所选策略自己的 $U$，同时报告 $\Delta$、超额上界与失败数；不得沿用 $U_{\min}$ 给另一策略背书。主确认保持原有选择规则。$J_{\rm MAP}$ 可作为评估真值揭盲后的机理结果。[Full 选择](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L2426-L2473) · [Coarse 选择](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/kriging_green_certificates/multistep_certificates_and_spql.py#L2283-L2363)

### B. 50/50 是否值得做，3D active 是否应进入主确认

在原四条 460,000 步 E2 **开发**轨迹上保持地图、采样种子、重置与步序，只移动前缀边界。逃逸率的分母是全部后缀转移。有效命中要求该行前缀已有至少两种后继。

| seed | 20% 前缀的后缀逃逸率 | 50% 前缀的后缀逃逸率 | 20% 的有效命中 | 50% 的有效命中 |
|---|---:|---:|---:|---:|
| 5000 | 39.68% | 11.03% | 216,239 | 204,371 |
| 5001 | 39.85% | 10.94% | 215,849 | 204,623 |
| 5002 | 40.03% | 11.17% | 215,013 | 203,991 |
| 5003 | 39.19% | 10.77% | 218,646 | 205,024 |

四图的前缀每状态访问**中位数**都从 5 增至 14。原 20% 的每状态**均值**为 5.85–5.92。「约 50% 逃逸」与按后缀转移数加权的实测口径不同。50/50 后条件样本仍约 20.4 万。剩余有限样本 CP 上罚、占用权重及稀有关键边决定最终宽度，不能由逃逸率等比例换算。

另只选原始 seed 5000 的第一个任务，起点 8273，$V^*=12.664077$，运行一次 50/50 Coarse 2B 策略。相同 460k 日志、半径、模型和 min-$U$ 规则下，20/80 的 $(L,J,U,W)=(0.484,39.727,141.033,140.549)$，50/50 为 $(0.929,30.723,65.164,64.235)$。三项比较中的原主表 tabular-multistep 为 $(0.722,38.914,128.950,128.228)$。50/50 探针 GoF 通过，仍选 row，端到端约 40.5 秒。这是单个开发任务的 **54.3%** 宽度下降。优先做修复后的四图 96 项配对消融，公布每图宽度、访问密度、占用加权未见质量和 fallback。任何全图结果都要保留。

**3D active 放在开发线。** 固定地图、任务、总交互预算与重置权，给每个采集方案自己的表格对照；控制导航步也计入 460k，分别记录成本观测、被动转移与用于似然的有效转移。主 E2 生成器对每个保留格点，所有保留的六轴邻居均有正转移概率。对四图，$1.05h$ 的坐标半径图与真支持的边差都是零。$1.50h$ 在 seed 5000 的 E2 Coarse 上产生反向结果，2B 宽度 **203.565**，匹配表格基线 **185.145**。因此当前证据支持「前缀支持覆盖受样本密度限制」这一机制假说。若要主张信息论相变，需要独立控制拓扑不确定性以及相应的阈值或下界。[生成器邻接规则](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/spql_core.py#L1008-L1062) · [半径消融](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/retained_evidence/green_kriging_option_b_dev_20261201/REPORT_OPTION_B_DEV.md)

## 四、Q3：顶会竞争力

**就当前提交，我会建议拒稿后修订。** 最值得保留的是在允许信息清晰的离散 KL-LMDP 上，使用一个共享参数按策略占用做跨行上界，配合可验证的乐观多步下界，同时输出能执行的策略。开发 E2 Coarse 2A 的宽度 38.957，相对多步表格 209.489 下降 81.4%。部署 regret 从 44.134 降至 1.302，按此对照下降约 97.1%。但 96 项只有 2 项宽度 ≤20，0 项 ≤10。Full 为 5/96 ≤20。E2 2A 最终 $L$ 在全部 96 项可由 $L_{row}$ 取得，均值 5.395，而 $L_{direct}$ 均值 4.511。因此不能把整个宽度提升归功于 Theorem 2 的 tangent box。冻结的 SPQL、Option A 是有价值的实验基础，但其成功不能转移为 Option B 定理的覆盖概率。

**最高收益的修订是把「实际学习器—允许信息—假设—可执行证书」连成一条独立可验的链。** 当前普通尺度下可以发错下界，成本假设又能在默认开发图上被直接反驳。先关闭 B-01 至 B-05，再做同输入、同策略消融：对同一候选政策分别给 tabular-row、结构 row、占用耦合 $U$；固定 $U$ 比较一步、tabular 多步、结构 $L_{direct}$ 和 $L_{row}$。由此才能区分支持信息、结构学习、优化和门户近似的贡献。2A 作为已知碰撞邻接的主结果是合格的任务定义。若论文只声明有限状态的保证，E3 可作为探索性离散近似结果。若要给连续最优值的证书，还须显式加入离散化或插值误差。代码修复、条件证明与真正新图的同输入比较共同完成后，才有竞争力讨论强接收。

## 五、Q4：独立 E2 确认协议建议

**当前状态是 NO-GO。** 以下数值门槛是本次新增的预注册建议，需在揭示新地图前采纳并封存。建议把 20/80 作为原算法的 2B 次要端点；50/50 先完成开发消融。如果希望确认 50/50，先在开发阶段选定唯一配置并重写注册版本。确认后不能在两个 split 中择优回报。

| 项目 | 封存内容与决策规则 |
|---|---|
| 地图与随机流 | 旧 `green_row_replan_holdout_20261128` 已有 Option A 协议及结果。可单列历史复验，不算这次 8 张独立新图。新域分离地图/采集/目标 PRNG；承诺代码、协议、分析脚本与环境哈希后，由独立验证者使用事前承诺且当时不可预测的熵生成 8 图。预先规定与开发及历史流碰撞时的确定性处理，不能根据任何地图表现替换。 |
| 固定样本 | 每图同一生成器 `gn=38`，460,000 步 passive，episode length 100，24 个相同起点/目标，目标节点数 12，共 192 项。冻结成本、转移先验与误差范围、重置、2B 前缀比例、公开半径 $1.05h$、度界 8、室数/门户、平局、回退与迭代数。记录实际执行轮数。 |
| 组别与允许信息 | 旧一步 tabular、同支持多步 tabular、冻结的 Option A 真实两轮 RowReplan、B2 2A、B2 2B。多步 tabular 对照有“已知邻接”和“仅坐标+半径”两种配置。相同日志、失败预算与评测任务。2A 可有上述完整支持；2B 及其对照仅收坐标目录、半径、公开常数与日志。冻结 Room 标签仅用于相同跨区域任务生成。 |
| 唯一主要终点 | Coarse 部署策略的证书宽度 $W=U_{\mathrm{selected}}-L$。每图计算 $R_m=\overline W_{m,\mathrm{2A}}/\overline W_{m,\mathrm{tab,known}}$，分子分母均为该图同 24 项的算术平均数。检验随机新图上 $P(R_m<0.50)\le0.5$。在完整性与安全条件满足后，≥7/8 张图严格小于 0.50 定为 PASS；平局计未胜。独立地图下精确单侧符号检验，7/8 为 $9/256=0.03515625$，8/8 为 $1/256$。这是对典型新图「宽度至少减半」的检验。另报全部 8 个比值、等权均值和总体均宽，避免把符号检验误读为均值检验。 |
| 次要终点 | 对 Coarse 和 Full 分别报 $J$, $J-V^*$, $U-J$, $L_{direct}$, $L_{row}$, $U$, $W$，及 $W\le0.15,10,15,20$ 的计数。列出 2A 对 Option A 的每图配对代价/后悔、2B 对仅半径 tabular 的每图宽度、MAP 可用/入选、两候选各自的 $U/J$、fallback/非有限结果、时间。2B 额外报前缀度、有效似然命中、原始逃逸率、占用加权的逃逸惩罚。全部为预先列明的次要或描述性结果；若另作正式决策，预分配多重检验预算。 |
| 证书事件 | 保留可比的每图每方法 $\delta=0.05$，记录各组成事件的分配及重用。一个模型置信事件覆盖该图中所有因该事件而同时有效的任务、候选与选后部署，禁止把 192 项当 192 次独立检验。若还要声称“8 图、全部方法同时 95%”，应在运行前对独立需要的事件簇显式分配总预算并重新计算证书。本方案主检验的显著性与证书的失败概率回答不同问题。 |
| 独立取证 | 学习侧先封存数据摘要、任务和目标 mask 哈希、实际候选与部署策略 CSR、$L/U$ 的分项、失败记录和生效配置。真值侧随后解锁 $P^*,q^*$，独立核对支持、properness、选择规则、缓存绑定、原始预算、SHA 与完整 roster。对 $J,V^*$ 给区间或可验证残差转价值上界；比较 $L$ 与 $V^*$ 以及 $J$ 与 $U$ 时用有证明的端点。$V^*\le J$ 可用最优性和策略可行性证实；数值端点重叠时加精，仍不可分记“未决”。所有候选均审，不能只验胜者。 |
| 停止条件 | 封存前四个错误输出回归均纠正或退回有效保守界，B-05 证明或前提验证落地，原 26 项和 SISC 检查通过，修复版 dev 全 roster 重算并逐项复核。确认固定 8 图，禁止因效果好、差、单图失败而挑选重跑。基础设施故障仅可在相同输入、代码、随机流上有日志地续跑。任何确定的界违反、跨边界读真值、哈希失配、非有限部署或缺图缺项都阻止 PASS，原始记录保留。严格零违反是本次实验放行条件；单次统计置信事件失败本身不足以推翻 PAC 定理，须区分统计失覆盖与确定性代码错误。 |

在此前提下，若已知支持的 2A 达标而 2B 没有达到同等改进，可以如实提交 2A 的独立主结果与 2B 的场景限制。若旧 8 图是目前唯一可用地图，允许给出明确标注的历史配对复验结果，独立确认继续待定。[历史 Option A 确认协议代码](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/7ecd1992392a1d11f006100de310a357f7ecef46/learned_portal_phase3/row_confidence_study/run_holdout_replanning.py#L25-L79)

**概率论参考。** 自归一化置信界的可预见设计和条件噪声前提可参阅 Abbasi-Yadkori、Pál、Szepesvári。时间一致覆盖与固定时点覆盖的区别可参阅 Howard 等。源码和反例决定本次工程裁决。[自归一化最小二乘](https://arxiv.org/abs/1102.2670) · [时间一致置信序列](https://arxiv.org/abs/1810.08240)
