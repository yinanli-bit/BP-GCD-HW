# 架构评审与阶段验收目录（`docs/reviews/`）

本目录保存 `agy` 的独立架构审计、Codex 工程反驳、双 Agent 收敛决策与各阶段黑盒验收报告。

## 当前文档索引

1. [`INIT_ARCH_AUDIT_P4_2.md`](INIT_ARCH_AUDIT_P4_2.md)：**P4-2 独立架构审计报告与备选提案**（基于老仓蒸馏核对、`verification/all.sh` 实测与四维深挖）。
2. [`CODEX_REBUTTAL_P4_2.md`](CODEX_REBUTTAL_P4_2.md)：**Codex 工程复核与回应**（结合 XC7Z020 原语、BRAM18 半块拼装、合库 `G` + 合槽 `list`、`R9` 反例及 1 天前置实验清单）。
3. [`XC7Z020_ARCH_DECISION_P4_2.md`](XC7Z020_ARCH_DECISION_P4_2.md)：**XC7Z020 约束下的剪裁与最终拍板决策表**（吸收 Codex 反驳、纳入 Gross `[[144,12,12]]` 资源核算与双轨策略评估，供用户最终拍板）。
4. [`ACCEPTANCE_TASK_001.md`](ACCEPTANCE_TASK_001.md)：**`TASK-001` 独立黑盒验收报告**（取证 16 分钟真实性、`WP1–WP5` 全检通过、WP4 自动回退候选 B、P4-3 建议锁定配置）。
5. [`ACCEPTANCE_TASK_002.md`](ACCEPTANCE_TASK_002.md)：**`TASK-002` 独立黑盒验收报告**（Gate 2.1–2.4 全通过、现场 4 组冷分片字节级复核、深度剖析 QBP `II` 失衡与 `K=1`/PWL/`u9.4` 终审优化抓手）。
6. [`ACCEPTANCE_TASK_002B.md`](ACCEPTANCE_TASK_002B.md)：**`TASK-002B` 独立黑盒验收报告**（`K=1`、`256×14` ROM 0 误差、`u8.4` 锁定、`U9 943817` 核验、同前端 OSD/纯 QBP 基线全通过）。
7. [`ACCEPTANCE_TASK_002C.md`](ACCEPTANCE_TASK_002C.md)：**`TASK-002C` 独立黑盒验收报告**（Tier 1 静态映射+跨层错峰全通过并采纳，`Gross` 每轮 `534→311` / `II` `-38.69%`；Tier 2 `6-lane` 止损拒绝、归档论文 DSE 消融）。
8. [`ACCEPTANCE_TASK_002D.md`](ACCEPTANCE_TASK_002D.md)：**`TASK-002D` 独立黑盒验收报告**（Pre-RTL 最终纯软件收口全通过：A1 `init=0` + 按触发交接、投毒 RAM 零差异、参数化 `O` 与三码 `gap=0` 最优性证书、6 份黄金轨迹钉死、`W=8` 主线锁死 / `W=16` 留作消融旋钮、`Gross K=1 II=1,943`）。

## 评审约定

1. Codex 对后续 RFC 的工程反驳意见，请新建 `REBUTTAL_<topic>.md` 存放在本目录下。
2. 后续每个 `TASK-XXX` 完成后，`agy` 将结合 `tests/acceptance/` 的黑盒测试结果在本目录出具 `ACCEPTANCE_<task_or_phase>.md`。
