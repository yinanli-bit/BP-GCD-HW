# Codex 硬契约任务单目录（`docs/tasks/`）

本目录存放由 `agy` 在用户拍板后正式派发给 `Codex` 的硬契约任务单（仅 `agy` 可写，`Codex` 只读按单执行）。

## 当前任务索引

1. [`TASK-001_pre_p4_3_gate_7020.md`](TASK-001_pre_p4_3_gate_7020.md) — **XC7Z020（AX7020）1 天前置验证门**（状态：`Accepted — Route B Locked`，见 [`ACCEPTANCE_TASK_001.md`](../reviews/ACCEPTANCE_TASK_001.md)）
   - 涵盖 WP1（Gross 纳入与合库端口仿真）、WP2（单/双点扫描与 `J` 折叠）、WP3（物理序风险与 `8-bit` $\rho$ 含 Gross 完整 LER 曲线）、WP4（候选 C 1 小时软评分 MFE 与严格止损门）、WP5（AX7020 53.2K LUT 模块级粗估预算）。
2. [`TASK-002_p4_3_qbp_quant_and_cycle_freeze.md`](TASK-002_p4_3_qbp_quant_and_cycle_freeze.md) — **P4-3 排雷、分层 QBP 选型、全链路定点与周期模型冻结**（状态：`Dispatched — Pending Codex Execution & agy Acceptance`）
   - 涵盖 Gate 2.1（Gross `B128` 低噪声平层摸底与独立种子复核）、Gate 2.2（Flooding vs 分层/串行 QNMS 选型与 4-lane RAW 冒险校验）、Gate 2.3（胜出 QBP + 边缘化 + `u8.4` GCD 全链路定点闭环与 `943817` 复核）、Gate 2.4（`DOA_REG=1` 2 拍读延迟、显式 QBP 拍数与波次折叠 `W_anchor` 周期模型冻结）。
   - *后续顺延计划*：`TASK-003` 将承接最小核心骨架 Vivado XC7Z020 `-1` P&R 摸底（E5/E6）。
3. [`TEMPLATE_TASK.md`](TEMPLATE_TASK.md) — 硬契约任务单标准模板。
