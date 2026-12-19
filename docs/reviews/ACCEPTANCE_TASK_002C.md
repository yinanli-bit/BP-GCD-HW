# 独立黑盒验收报告：`TASK-002C`（QBP 前端提速隔离探索单）

> **验收官**：agy（首席研究架构师 / 验收官）  
> **验收脚本**：[`tests/acceptance/verify_task_002c.py`](../../tests/acceptance/verify_task_002c.py)（零导入 `experiments/p4_3c/`，严格只读）  
> **验收日期**：2026-12-19  
> **最终裁决**：**`PASS — Adopt Tier 1 / Reject Tier 2`**（已按用户拍板将 Tier 1 并入 [`TASK-003`](../tasks/TASK-003_xc7z020_vivado_skeleton_probe.md) 草案，暂不派发给 Codex）

---

## 1. 完整性、隔离边界与交付摘要核验

1. **基准完整性与只读边界**：
   - `sha256sum --check --quiet reference.sha256 results.sha256` 退出码 `0`。
   - 基线 tag `p4-3b-task002b-pass` 解析为 `de9039bd64692d9b52ee883de29db76c04b057b5`，与 `experiments/p4_3/`、`results/p4_3/`、`experiments/p4_3b/`、`results/p4_3b/`、`experiments/gate_7020/`、`results/gate_7020/`、`codes/`、`model/`、`architecture/`、`verification/`、`reference/`、`CMakeLists.txt` 的 `git diff` 为空。
   - 只读老仓 `../BP_LCGCD_CProject` `git status --porcelain` 为空，零写入。
   - `TASK-003` 草案在 Codex 执行期间零改动。
2. **交付物与哈希核验**：
   - `results/p4_3c/` 下全部 9 项交付物（`REBUTTAL_TASK_002C.md`、`P4_3C_QBP_SPEEDUP_REPORT.md`、`c1_qbp_speedup_compare.csv`、`c2_budget_delta_7020.csv`、`c3_tier1_schedule.json`、`c4_tier2_schedule.json`、`c5_ablation.csv`、`c6_evidence.json`、`p4_3c.log`）均已落盘，且逐一通过 `p4_3c.log` 记录的 SHA-256 核对。
   - `REBUTTAL_TASK_002C.md` SHA-256（`818f0e2a59812f313bfaa319f08e983698c96264066a7d32513594fc0f339954`）与 `c6_evidence.json["memo_sha256"]` 一致。
   - `p4_3c.log` 记录：`bash experiments/p4_3c/run_p4_3c.sh exit=0`、`two binaries, each linked with six allocation/GE guards`、`allocations=0 ge=0`、`p4_3 and p4_3b both unchanged including untracked regular files`。
3. **路径偏差说明（良性，无实质风险）**：
   - Codex 将 Phase 1 先行工程评审存放在 `results/p4_3c/REBUTTAL_TASK_002C.md`（而非任务单原建议路径 `docs/reviews/REBUTTAL_TASK_002C.md`），原因在于用户本轮口头指示收紧了双目录写入边界（仅 `experiments/p4_3c/`、`results/p4_3c/`）。该文件已纳入日志与 `c6_evidence.json` 哈希校验，内容完备，判定为合规良性偏差，无需搬迁。

---

## 2. 独立黑盒校验结果

### 2.1 冻结色层、物理库映射、SDP `1R+1W`、RAW/WAR 与交接校验

独立脚本直接从冻结 `build/p4_3b/{gross,r9,r13}.integer_trace` 读取校验矩阵（并校验 `gross.integer_trace` SHA-256 = `08978863e059f2c53ba0bcb46844e181576cad85f976024ba0b61be7af0650b8`），重算冻结 `XZ` 色层集合，在 `iterations = 1..6` 全部可能退出模板下按 `DOA_REG=1`（`read_delay=2`）逐拍回放初始化、迭代体与交接：

| 码 | 方案 | `bank_stalls` | `layer_drains` | `min_raw` | `z_margin` | 色层保持 | 4 元组置换 / 单拍交接 | 冲突 / RAW / WAR / 初始化 / 交接冲突 |
|---|---|---|---|---|---|---|---|---|
| `gross` | Tier 1 | 0 | 17 | 3 | 176 | 精确一致（8 层） | 是（`APP_addr = j // 4`） | 0 / 0 / 0 / 0 / 0 |
| `r9` | Tier 1 | 13 | 17 | 1 | 47 | 精确一致（4 层） | 是 | 0 / 0 / 0 / 0 / 0 |
| `r13` | Tier 1 | 20 | 17 | 23 | 109 | 精确一致（4 层） | 是 | 0 / 0 / 0 / 0 / 0 |
| `gross` | Tier 2 | 0 | 43 | 1 | 104 | 精确一致（8 层） | N/A（6-bank） | 0 / 0 / 0 / 0 / 0 |
| `r9` | Tier 2 | 0 | 16 | 1 | 23 | 精确一致（4 层） | N/A（6-bank） | 0 / 0 / 0 / 0 / 0 |
| `r13` | Tier 2 | 0 | 16 | 20 | 57 | 精确一致（4 层） | N/A（6-bank） | 0 / 0 / 0 / 0 / 0 |

### 2.2 独立负例测试（5/5 全部拦截）

1. `dup_c2v_bank_in_beat`（同拍重复 `C2V_bank`）→ **已拒绝**
2. `dup_app_bank_in_beat`（同拍重复 `APP_bank`）→ **已拒绝**
3. `missing_1_bubble_tier2_gross`（`gross Tier 2` 紧凑层边界删 1 拍）→ **已拒绝（RAW 冒险）**
4. `advance_3_cycles_tier1_gross`（`gross Tier 1` 后续层前移 3 拍）→ **已拒绝（RAW 冒险）**
5. `corrupt_4tuple_handoff`（破坏 `4` 元组内 `APP_bank` 置换）→ **已拒绝**

### 2.3 物理 `(bank, addr)` 定点 QBP + `u8.4` 边缘化逐比特回放

独立实现 `s10.5 CH/λ/C2V`、`s13.5 APP/V2C`、`u8.4 ρ` 与从 PWL 结点独立重算的 `256×14` `soft_rom`，仅按 `c3_tier1_schedule.json` / `c4_tier2_schedule.json` 的物理库地址与发射拍序，逐帧回放 **24 帧真实触发 + 1 帧零综合征早退**：

| 码 | 方案 | 帧数（触发+早退） | 最终 `APP` 校验项 | `u8.4 ρ` 校验项 | `APP` / `hard` / `ρ` 差异 |
|---|---|---|---|---|---|
| `gross` | Tier 1 | 24 + 1 | 10,368 | 6,912 | **0** |
| `r9` | Tier 1 | 24 + 1 | 5,832 | 3,888 | **0** |
| `r13` | Tier 1 | 24 + 1 | 12,168 | 8,112 | **0** |
| `gross` | Tier 2 | 24 + 1 | 10,368 | 6,912 | **0** |
| `r9` | Tier 2 | 24 + 1 | 5,832 | 3,888 | **0** |
| `r13` | Tier 2 | 24 + 1 | 12,168 | 8,112 | **0** |

*(注：上表 `APP` 为退出后最终后验 `24 × 3 × n`，与 `p4_3b` `app_checked` 口径一致；`c1_qbp_speedup_compare.csv` 中的 `APP_checked` 计入了全部 `145` 轮迭代。)*

### 2.4 CSV 交叉核对与采纳/止损门槛核验

- `c1_qbp_speedup_compare.csv`（18 行）中全部 `Baseline` 行与冻结 `results/p4_3b/b1_k1_ports_e2e.csv` 逐字段一致，全部 `L_qbp_worst / L_e2e_best / L_e2e_worst / II_e2e / throttle_cycles / L_e2e_avg_p003 / L_e2e_avg_p010` 公式复算一致，`c2_budget_delta_7020.csv` 与 `c1` 资源/风险字段逐行一致。
- **Tier 1 采纳门全通过**：`Gross` 满轮 QBP 与 `K=1` 整机 `II` 均从 `3,458` 降至 `2,120`（**`-38.69%`** ≥ `20%`），最坏 `L` 降至 `4,721`（低于原 `K=2` 的 `5,172`），与 `K=1` GCD `II=1,776` 接近 1:1 均衡；解析增量 `+48 LUT6 / +40 FF / +0.0 BRAM36 / +0 DSP`（`≤ +500 / +1 / 0`）；零运行期动态仲裁，额外工期 `0.5–1` 天。
- **Tier 2 止损拒绝门触发**：`routing_risk = high`（39-bit 双向 `6×6` 交叉开关 + 12 份 ROM + 6→4 选通）、额外 RTL 工期 `3–5` 天（`> 2` 天）、`Gross K=1` 被 GCD 托底限速 `436` 拍、表面码 `R9/R13` 车道空置率达 `40.0% / 38.1%`。**拒绝进入主线 RTL，完整数据归档作论文 DSE 消融。**

---

## 3. 验收结论与后续动作

1. **验收结论**：`TASK-002C` **黑盒验收 PASS**。
2. **决策落地**：已按用户拍板 **Adopt Tier 1 / Reject Tier 2** 将 Tier 1 并入 [`TASK-003`](../tasks/TASK-003_xc7z020_vivado_skeleton_probe.md) 草案（保持 `Draft`，暂不派发给 Codex）。
3. **提醒**：`Tier 1` 在 `R9` 上 `min_read_after_write = 1`（`Gross` 为 `3`），且 `R9`（`II_gcd = 1,008 > L_qbp_worst = 791`）与 `R13`（`1,608 > 1,467`）在 `K=1` 下若遇连续满速触发需按 `max(0, II_gcd - L_qbp_worst)`（`217` / `141` 拍）保留背压/冷却，已在 `TASK-003` 草案中显式写入 Verilator 核验条款。
