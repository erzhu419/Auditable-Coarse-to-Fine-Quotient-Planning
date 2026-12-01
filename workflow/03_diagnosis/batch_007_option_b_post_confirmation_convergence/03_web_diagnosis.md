**Tier‑2 最终裁决：`code_stage_complete`。批准 Code Hub 就本次预注册的 3D E2 确认收官，转入 Phase‑III SPQL Paper Loop。未决阻断为 0 P0、0 P1。**

我同意将冻结 Markdown 漏列 16 项转移见证裁为 **P2 展示问题**。我从已公开的种子重建了八张地图、每图 460,000 步被动日志和 24 项任务。逐图输入指纹吻合，重新计算的 16 项转移见证全部通过，其范数、最大残差和所检查的行数、边数均与归档一致。完整审阅报告已列出这 16 项，可直接作为论文附表。关闭记录应保留 Tier‑1 原判 NEEDS_SURGICAL_FIX、Neon 的降级处置及本次 Tier‑2 签收。固定提交的工作流仍记为第 6 轮 active，本裁决批准登记第 7 轮收官。[固定提交](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/commit/01c4021afdef5d3379445c1e3510ac5988bb917d) · [工作流状态](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/01c4021afdef5d3379445c1e3510ac5988bb917d/workflow/loop_state_code.json)

### 确认结果

| 核查项 | Tier‑2 复核结果 |
| --- | --- |
| 冻结链 | 7a103e9 → c5b61d4 → 01c4021。第一步新增 6 个工作流元数据文件，第二步新增 21 个轻量证据文件及 1 份托管摘要。全程无 .py 或冻结基线改动。 |
| 唯一主终点 | 从封存的 $U,L$ 逐任务重算。每张图取相同 24 个任务的 **Coarse Track 2A 平均宽度 / Coarse 已知支撑多步 tabular 平均宽度**。8/8 张图严格低于 0.50，范围 **0.18232752–0.19251756**，地图等权均值 **0.18948454**，对应平均相对缩窄 **81.05%**。合并两臂均值为 38.659273 和 204.191812，两者之比为 0.18932822，与主汇总量略有区别。 |
| 统计裁决 | 预注册要求至少 7/8 张图严格获胜，平局计作未胜。在独立 E2 地图模型与 $H_0:\Pr(R_m<0.50)\le 1/2$ 下，实得 8/8 的精确单侧符号检验 **$p=1/256=0.00390625$**。 |
| 零松弛核验 | **43,968 PASS，0 UNDECIDED，0 VIOLATION，0 完整性错误**。逐项分解为 6,144 次有限下界检查、23,232 次有限上界检查、7,296 次策略支持与 properness 检查，以及 7,296 次最优值与策略值的区间相容性检查。相同策略可出现在多个角色中。 |

公开可取得的 **21/21 项 SHA‑256** 均吻合，重新聚合的结果和冻结渲染器输出也与归档一致。其余 8 个策略压缩包由作者侧保存，Tier‑1 报告核对了其原始字节。本次 Tier‑2 核对了这 8 个包在清单与逐图记录中的摘要绑定，以及封存端点与公开 oracle 区间的逐项关系。**从原始策略矩阵完整重放 properness 和策略值仍需取得这 8 个包。** 协议采用空的可选外部熵参数，24 个互异种子由冻结规则确定性派生。首次执行、此前未使用及托管时序的依据是执行记录，公开哈希可独立验证所承诺的内容。[冻结协议](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/01c4021afdef5d3379445c1e3510ac5988bb917d/retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/protocol.json) · [验证汇总](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/01c4021afdef5d3379445c1e3510ac5988bb917d/retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/summary_verified.json) · [托管摘要](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/01c4021afdef5d3379445c1e3510ac5988bb917d/workflow/03_diagnosis/batch_006_option_b_r5_gate_final_signoff/custodian_pins.json)

### 论文必须保留的六条边界

1. **相对宽度显著改善，绝对认证目标仍为 0/192。** $W=U-L$ 给出部署遗憾 $J^\pi-V^*$ 的可认证上界。Coarse 2A 的平均部署成本为 20.241，平均实际遗憾为 1.177，平均证书宽度仍为 38.659。所有认证臂达到 $W\le0.15$ 的任务数均为 **0/192**。摘要中若写“缩窄 81.05%”，应在同一结果段写出这个绝对门槛。
2. **主结论属于已知支撑的 Track 2A。** 两臂共享被动日志、任务和已知二值碰撞邻接，2A 还使用坐标与预定空间特征。Track 2B 是独立列示的次要比较，其输入含坐标与公开半径，未传入真邻接矩阵；固定前 50% 建立观测邻域，后 50% 用于条件转移推断并约束逃逸质量。相对同信息的 radius 多步 tabular，2B 的 Coarse／Full 合并宽度比分别为 **0.54693／0.53050**，各有 8/8 张图改善，各有 0/8 张图低于 0.50。尤其值得写入局限的是，**本批八图的 $1.05h$ 半径候选集与真正概率支撑逐元素完全重合**，共 803,673 条有向边，差异为零。因此 2B 的结论适用于这个紧几何包络。若保留稿件标题中的 *Without Geometric Priors*，须把它明确限定于原始无坐标 SPQL 设定。[规划器输入分派](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/01c4021afdef5d3379445c1e3510ac5988bb917d/learned_portal_phase3/kriging_green_certificates/run_option_b_confirmation.py#L757-L767)
3. **覆盖概率、地图检验和审计计数各有自己的单位。** $\delta=0.05$ 适用于**每张图、每个认证方法**的共享模型事件，在声明的结构假设下涵盖该图的 24 个任务、候选策略和选择后的部署。协议没有给出八图全部方法同时成立的 95% family-wise 保证。符号检验的样本量是 **8 张图**。192 项任务共享地图与日志，43,968 项是对封存记录的核验次数。
4. **同策略归因只解释上界。** 固定各任务实际部署的 2A 策略并核对哈希后，Coarse 的结构逐行上界均值从 **69.683** 降至全局占用上界 **43.872**，降低 **37.04%**；Full 从 **54.391** 降至 **41.505**，降低 **23.69%**。两种模式中，纯 tabular 逐行计算在这些 2A 策略上均有 192/192 项未给出有限上界。这个结果支持“固定部署策略后，全局占用证书仍能收紧上界”。跨方法的总宽度改善还涉及策略选择与下界变化。与 Option A 或未认证 PlugIn CE 的 $J$ 比较应写成**固定预算下的平均部署成本差**；单一预算点无法支持“遗憾收敛更快”。
5. **结构见证是封存后的有限基存在性核验。** 八图成本见证均通过，最大范数 0.438516，冻结上限为 0.50。转移见证 16/16 通过，两轨合计最大白化范数 0.610991、最大 logit 残差 0.025539，冻结上限分别为 1.30 和 0.028。2B 的转移见证针对前缀观测邻域上的条件分布。论文应把这些结果列为对本批地图结构前提的核查，外推至其他环境仍需相应假设。原验证器将转移见证记为诊断，冻结主终点的 PASS 谓词独立于该诊断。
6. **报告计算代价时保留完整单查询口径。** Coarse 2A 的每图平均初始化为 **51.482 秒**，单查询 **12.329 秒**，已知支撑 tabular 分别为 **10.119／4.494 秒**。Coarse 2B 为 **36.548／15.531 秒**，radius tabular 为 **12.186／5.425 秒**。报告中的摊销查询时间给同一任务的 Full 和 Coarse 各计半次共享下界计算，不含离线初始化。这个实验支持以额外计算换取更紧证书。[冻结报告的计时表](https://github.com/erzhu419/Auditable-Coarse-to-Fine-Quotient-Planning/blob/01c4021afdef5d3379445c1e3510ac5988bb917d/retained_evidence/green_kriging_option_b_e2_confirmation_fresh8/REPORT_OPTION_B_CONFIRMATION.md#L309-L325)

[完整 Tier‑2 签收报告，含 16 项见证附表和可直接采用的英文结果段](https://chatgpt.com/library?file_id=libfile_fde3_f-88a32291ec148191a8689716c292371e_45385a231c448191b5100ae8d4d526c7&account_id=personal) · [只读复核脚本与逐图结果](https://chatgpt.com/library?file_id=libfile_fde3_f-b4c4dbfae51c8191a50cd3c123879cc7_45385a231c448191b5100ae8d4d526c7&account_id=personal)
