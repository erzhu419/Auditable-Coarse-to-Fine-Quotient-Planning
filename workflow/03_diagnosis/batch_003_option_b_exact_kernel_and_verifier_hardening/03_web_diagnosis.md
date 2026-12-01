**Tier-2 最终裁决：`P1_BLOCKER`。** 对固定提交 faf715f011392df8c90ac61025594a8127173173，我复现了 **2 项 P1 确认完整性缺陷**。请暂缓登记该 SHA 的 Tier-2 放行，保持真实八图封闭。上一轮精确核与真值 oracle 的 P0 反例在本提交上已得到纠正。本次审阅只使用合成数据和公开开发数据，没有生成真实确认地图、日志或任务。

### R3-01 · P1 · 成本见证失败时，验证器信任生产端自报的回退状态

verify_option_b_confirmation.py:450–454 只检查 GoF 字段类型。第 **466** 行直接用收据中的 cost_gof_fallback 决定是否豁免失败的成本见证。验证器已经为 2A 重建了规划器，也会为 2B 重建规划器，但两处都没有把收据与重建所得的实际回退状态比对。四个策略哈希和所有主端点都可以重放一致，同时放过这个错误。[生产端第 569–573 行](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/faf715f011392df8c90ac61025594a8127173173/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L569-L573) · [验证器第 450–481 行](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/faf715f011392df8c90ac61025594a8127173173/learned_portal_phase3/kriging_green_certificates/verify_option_b_confirmation.py#L450-L481)

**最小反例**使用嵌入三维的 16 状态链，成本 $q_i=0.1+0.01(-1)^i$，沿用冻结的三维预算 $B_q=0.50$。两个合成种子三元组为 (71,81,21)、`(72,82,29)`，每图 300 步、1 个任务。两图的 2A、2B 均实际启用结构成本。用 $c_i=(-1)^i\binom{15}{i}$ 作对偶检验，精确有理数比较给出的系数范数必要下界约为 **29.63247**，超过预算 **0.50**。因此，成本前提在该夹具上确实不成立。

| 封存前写入的成本 GoF 状态 | 两图主宽度比 | 完整性错误 / 违例 / 未决 | 合成裁决 |
| --- | --- | --- | --- |
| 真实状态 (True, False, "ok") | 0.391264、0.460918 | 4 / 0 / 0 | FAIL |
| 每图每条结构臂仅把 fallback 改为 True | 0.391264、0.460918 | 0 / 0 / 0 | PASS |
| 三字段一并写成内部一致的回退记录 | 0.391264、0.460918 | 0 / 0 / 0 | PASS |

这里用合成 **2/2** 阈值展示完整判定翻转。错误发生在封存前，后续协议和封印摘要均能校验通过。反例证明成本前提可以被错误豁免；本次没有观察到这些任务的数值上界越界。

**修复验收条件**是让两轨都先独立重建 cost_cert，逐项核对 gof_passed、`gof_fallback_triggered`、`gof_reason`，并只根据重建值决定豁免。上表两种错误收据都应触发完整性错误，真正回退到 tabular 的对照应保留资格。

### R3-02 · P1 · 首次门禁可以追认门禁前已生成的地图

每图收据绑定协议和策略归档摘要。首次执行时，`_check_confirmation_gate` 可以先写入新门禁回执，随后 _execute 将已有地图文件直接视为可续跑产物。最终 manifest 能证明这些文件一起被封存，却不能证明双签发生在地图采集之前。仓库测试第 **1761–1767** 行明确执行了“先封一图、首次过门禁、沿用原字节”的顺序。[每图收据第 623–647 行](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/faf715f011392df8c90ac61025594a8127173173/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L623-L647) · [续跑第 669–697 行](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/faf715f011392df8c90ac61025594a8127173173/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L669-L697) · [首次回执第 738–744 行](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/faf715f011392df8c90ac61025594a8127173173/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L738-L744) · [现有回归测试](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/faf715f011392df8c90ac61025594a8127173173/tests/test_kriging_green_certificates.py#L1754-L1767)

**最小反例**在干净 detached faf715f 和全新临时目录中 freeze，先生成两张合成图的全部封存件，确认门禁回执尚不存在，再用模拟 controller 首次过门禁。我令门禁后任何地图规划调用立即报错。执行器沿用两图全部原字节，**门禁后规划调用为 0 次**；独立验证器在收到正确的协议及 manifest 摘要后仍返回 **PASS，2/2，零完整性错误**。这说明恢复旧文件时存在可复现的时序缺口，没有证据表明真实确认图已经被提前查看。

**修复验收条件**是在目录锁内区分首次启动与合法续跑。首次启动若缺少既有门禁回执，却已有地图收据、归档或 manifest，应拒绝采纳。首份有效门禁回执应先于任何地图 worker 持久化，每图绑定其摘要，续跑和验证时逐图核对。回归应同时证明“先有地图、后有门禁”被拒绝，以及“先过门禁、中断后续跑”能保留原字节。

### 已核实的修复与再签边界

- **数值与开发证据。** 指定测试独立运行 **55/55 通过**（-W error），SISC 通过。公开开发图 5000 的历史 24 步反例在新 oracle 上正确返回 VIOLATION。逐条核查公开账本中的 **3,232** 条留存记录，未发现零松弛违例，四张 E2 开发图均记录了通过的成本和转移见证。约 1.5 GB 的开发策略归档未随 Git 提供，公开材料不足以逐一反序列化重验全部策略。
- **位级重放有一项执行边界。** 我重建了开发图 5000 的 46 万步日志，指纹与留存值相同。第 0 个任务的两条 Coarse 臂在本地两种调用顺序下结果一致，但部署策略 SHA 与历史留存值不同。2A 宽度为本地 25.910621201508583、留存 25.910621286179488。差异来源尚未确定。建议执行端和验证端先在同一固定运行镜像及数值库配置下，用这个公开任务确认位级重放，保留严格哈希比较。
- **保留预注册终点。** Track 2B 继续使用唯一的 prefix_frac=0.50，作为次分析。主终点仍为每图相同 24 个任务上 Coarse 2A 与 known-support 多步 tabular 的平均宽度之比，严格 $R_m<0.50$ 计胜，持平计非胜。完整八图至少七胜，且违例、未决和完整性错误均为零。在独立地图且零假设胜率为 $1/2$ 的边界情形下，7/8 的单侧尾概率为 $9/256$，8/8 为 $1/256$。[冻结协议](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/faf715f011392df8c90ac61025594a8127173173/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L294-L311)

两项修复落入**新 SHA**、上述正反例通过并完成双签后，再在该 SHA 的干净 detached worktree 上运行 check-pre-experiment --experiment-tier confirmation。首次采集前由托管者留存协议与门禁摘要，全部封存后留存 manifest 摘要，首次 verify 显式传入托管值。

[完整中文审阅报告](https://chatgpt.com/library?file_id=libfile_fde3_f-a903f1f1dce08191b8cc3412b359f167_45385a231c448191b5100ae8d4d526c7&account_id=personal) · [可运行反例、开发复核脚本及原始输出](https://chatgpt.com/library?file_id=libfile_fde3_f-e4233e2bd3048191b0f72398949cc249_45385a231c448191b5100ae8d4d526c7&account_id=personal)
