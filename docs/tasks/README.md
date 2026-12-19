# Codex 硬契约任务单目录（`docs/tasks/`）

本目录存放由 `agy` 在用户拍板后正式派发给 `Codex` 的硬契约任务单（仅 `agy` 可写，`Codex` 只读按单执行）。

## 当前任务索引

1. [`TASK-001_pre_p4_3_gate_7020.md`](TASK-001_pre_p4_3_gate_7020.md) — **XC7Z020（AX7020）1 天前置验证门**（状态：`Accepted — Route B Locked`，见 [`ACCEPTANCE_TASK_001.md`](../reviews/ACCEPTANCE_TASK_001.md)）
   - 涵盖 WP1（Gross 纳入与合库端口仿真）、WP2（单/双点扫描与 `J` 折叠）、WP3（物理序风险与 `8-bit` $\rho$ 含 Gross 完整 LER 曲线）、WP4（候选 C 1 小时软评分 MFE 与严格止损门）、WP5（AX7020 53.2K LUT 模块级粗估预算）。
2. [`TASK-002_p4_3_qbp_quant_and_cycle_freeze.md`](TASK-002_p4_3_qbp_quant_and_cycle_freeze.md) — **P4-3 排雷、分层 QBP 选型、全链路定点与周期模型冻结**（状态：`Accepted — Tagged p4-3-task002-pass`，见 [`ACCEPTANCE_TASK_002.md`](../reviews/ACCEPTANCE_TASK_002.md)）
   - 涵盖 Gate 2.1（Gross `B128` 低噪声平层摸底与独立种子复核）、Gate 2.2（Flooding vs 分层/串行 QNMS 选型与 4-lane RAW 冒险校验）、Gate 2.3（胜出 QBP + 边缘化 + `u8.4` GCD 全链路定点闭环与 `943817` 复核）、Gate 2.4（`DOA_REG=1` 2 拍读延迟、显式 QBP 拍数与波次折叠 `W_anchor` 周期模型冻结）。
3. [`TASK-002B_p4_3_refine_k1_rom_and_controls.md`](TASK-002B_p4_3_refine_k1_rom_and_controls.md) — **P4-3 瘦身精修（`K=1`、`256×14` ROM、`u16.4` vs `u8.4/u9.4` 与同前端基线对齐）**（状态：`Accepted — Tagged p4-3b-task002b-pass`，见 [`ACCEPTANCE_TASK_002B.md`](../reviews/ACCEPTANCE_TASK_002B.md)）
4. [`TASK-002C_qbp_speedup_spike.md`](TASK-002C_qbp_speedup_spike.md) — **QBP 前端提速隔离探索单（Tier 1 纯离线排程 vs. Tier 2 6-lane，先辩论后执行）**（状态：`Accepted — Tier 1 Adopted, Tier 2 Rejected`，见 [`ACCEPTANCE_TASK_002C.md`](../reviews/ACCEPTANCE_TASK_002C.md)）
5. [`TASK-003_xc7z020_vivado_skeleton_probe.md`](TASK-003_xc7z020_vivado_skeleton_probe.md) — **`XC7Z020-2CLG400I` 最小核心骨架 Vivado 摸底 + `72×144` 在线 GE OOC 基线（已并入 Tier 1）**（状态：**`Draft — Tier 1 Merged; Pending Git Tag & Claude Final Review`**）
6. [`TEMPLATE_TASK.md`](TEMPLATE_TASK.md) — 硬契约任务单标准模板。
