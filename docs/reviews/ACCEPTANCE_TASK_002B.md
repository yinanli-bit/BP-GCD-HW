# `TASK-002B` 独立黑盒验收报告（P4-3 瘦身精修：`K=1`、`256×14` ROM、`u8.4/u9.4` 与同前端基线对齐）

> **验收官**：agy（首席研究架构师 / 验收官）  
> **被验收对象**：Codex 交付的 [`experiments/p4_3b/`](../../experiments/p4_3b/) 与 [`results/p4_3b/`](../../results/p4_3b/)  
> **关联任务单**：[`TASK-002B_p4_3_refine_k1_rom_and_controls.md`](../tasks/TASK-002B_p4_3_refine_k1_rom_and_controls.md)  
> **验收脚本**：[`tests/acceptance/verify_task_002b.py`](../../tests/acceptance/verify_task_002b.py)  
> **验收结论**：**`PASS`（全部 4 项工作包均达标，零回归）— 主线正式锁定为 `K=1`、`u8.4`、`256×14` ROM、共享 `marginal`、`XC7Z020-2CLG400I`**

---

## 1. 黑盒取证与边界核验结论

经 [`verify_task_002b.py`](../../tests/acceptance/verify_task_002b.py) 独立全自动验证（退出码 `0`）：

1. **基线与只读边界零改动**：
   - `sha256sum --check --quiet reference.sha256 results.sha256` 退出码 `0`；
   - `git diff p4-3-task002-pass -- experiments/p4_3/ results/p4_3/ experiments/gate_7020/ results/gate_7020/ codes/ model/ architecture/ verification/ reference/ CMakeLists.txt` **完全为空**（已打 tag 的 `p4_3` 与 `TASK-001` 归档区逐字节未动）；
   - 只读老仓 `../BP_LCGCD_CProject` 状态完全干净；
   - `build/p4_3b/matrices/gross/{hx,hz}.txt` 与 P3 证书 SHA256 逐字节一致。
2. **交付物、分片清单与现场字节级冷重跑全部通过**：
   - [`results/p4_3b/`](../../results/p4_3b/) 全部 11 份交付物 SHA256 与 [`p4_3b.log`](../../results/p4_3b/p4_3b.log) 末尾摘要逐字节一致；
   - `build/p4_3b/shards/{enrich,verify,controls}/sha256.txt` 分片数（`2400 / 10 / 100`）与清单 SHA256 与 [`P4_3B_REFINE_REPORT.md`](../../results/p4_3b/P4_3B_REFINE_REPORT.md) §5 完全一致；
   - `nm` 实测确认 `equiv`、`fixed_{192,320,448}`、`campaign`、`comparator` 均真实链接 `--wrap=malloc` 和 `--wrap=binary_matrix_systematize`；
   - agy 现场独立重跑 **`equiv`**（16,384 输入域 0 误差）与 **3 组千帧冷分片**（`verify` `u9 p=0.10`、`enrich` `gross p=0.05`、`controls` `gross p=0.10`，均为独立种子 `943817`），输出 SHA256 与落盘分片**逐字节完全相等**，全部输出 `allocations=0 ge=0`。

---

## 2. WP-2B.1 – WP-2B.4 逐项验收汇总

| 工作包 | 验收结论 | 关键核验数据 |
|---|---|---|
| **WP-2B.1（`K=1` + `256×14` ROM + 注释修正）** | **PASS** | [`b1_rom_equiv.json`](../../results/p4_3b/b1_rom_equiv.json) 确认 `d ∈ [0, 16383]` 逐点 **`max_abs_err=0, mismatch_count=0`**，24 帧 Gross 整数轨迹与 tagged `p4_3` 逐字节相等（`08978863...`）。[`b1_k1_ports_e2e.csv`](../../results/p4_3b/b1_k1_ports_e2e.csv) 13 行全数 `DOA_REG=1, conflicts=0, raw_hazards=0, mismatch=0, slack_2T>0`，全部 5 个 AX7020 实例上 **`II_e2e(K=1) == II_e2e(K=2)`**（`r9=1403, u9=2383, gross=3458, r13=2517, u13=4689`）。[`b1_k1_budget_7020.csv`](../../results/p4_3b/b1_k1_budget_7020.csv) 精确验证 60 个 QBP+marginal DSP 清零（`DSP48E1 = 32×K`）：**`Gross K=1 = 23,100 LUT6 (43.4%) / 24,210 FF / 50.0 BRAM36 / 32 DSP`**；`U13 K=1` LUT 降至 `27,516`（51.7%，仅因 BRAM `92 >= 84` 保持 `YELLOW`）。[`fixed_core.hpp`](../../experiments/p4_3b/fixed_core.hpp) 注释已修正。 |
| **WP-2B.2（`u16.4` vs `u8.4/u9.4` + `U9 943817`）** | **PASS**（锁定 **`u8.4`**） | [`b2_rho_enriched.csv`](../../results/p4_3b/b2_rho_enriched.csv) 12 行（`Gross p=0.03` 各 `1,000,000` 帧 / `432–461` 触发、`p=0.05` 各 `200,000` 帧 / `553–582` 触发）：`u16.4` 全数 `Q_REL_sat=0`，`u8.4` 相对 `u16.4` 无任何统计显著 LER 差异（`943817 p=0.03`: 同为 `11` 错，`+0.000 pp`；`p=0.05`: `70→72` 错，`+0.001 pp`），`u9.4` 恢复一致率略高但区间跨零且 `Gross K=1` 多约 `908` LUT6 → 维持 **`u8.4`**（保留 `u9.4` 参数备选）。[`b2_u9_verify.csv`](../../results/p4_3b/b2_u9_verify.csv)（`943817, U9 p=0.10, N=10,000`）消除了 `82031` `+0.18 pp` 疑点：`u16.4 / u8.4 / u9.4` 在 `7,810` 触发帧上**恢复完全一致**，均 `185` 错（相对 `FP64` `183` 错仅 `+0.02 pp`，CI `[-0.094, +0.133]`）。 |
| **WP-2B.3（同前端基线口径对齐）** | **PASS** | [`b3_same_frontend_baselines.csv`](../../results/p4_3b/b3_same_frontend_baselines.csv) 40 行，6 种共享前端方法在全部 100,000 帧上 **`front_mismatch=0`**。独立复核 `Gross 943817 p=0.10`（`N=10,000`）：`B128-u8.4 = 758` 错；**`BP-OSD-0 = 918`（`+1.60 pp`, 显著劣于 `B128`）**；`BP-qOSD-7 = 786`（`+0.28 pp`, CI 跨零）；`BP-qOSD-10 = 747`（`-0.11 pp`, CI 跨零）；`BP-LCOSD = 639`（`-1.19 pp`, 显著优于 `B128`）；**`Pure-Layered-QBP-T9 = 1,314`（`+5.56 pp`, `5,060` 拍 ≈ `K=2`）**；**`Pure-Layered-QBP-T11 = 1,190`（`+4.32 pp`, `6,128` 拍 ≈ `K=1`）**。 |
| **WP-2B.4（参数卡冻结）** | **PASS** | [`b4_task003_card.json`](../../results/p4_3b/b4_task003_card.json) 完整锁定 `XC7Z020-2CLG400I`, `K=1`, `P=S=8`, `j_fold=4`, `u8.4`, `XZ_6_8_6`, `s10.5+3.3`, `256×14` ROM × 8, `marginal_shared=true`, `DOA_REG=1`, `handoff=36×192b`, `L_gcd=2,601`, `II_gcd=1,776`, `L_e2e_worst=6,059`, `II_e2e=3,458`。 |

---

## 3. 论文定稿基线叙事口径（N4 统计措辞已修正）

> **符号约定（N4）**：全仓统一采用 **`Δ_pp = LER(方法) − LER(B128)`**（负值表示该方法错误率低于 `B128`，正值表示高于 `B128`）。

在**完全相同的分层整数 QBP 前端**（`XZ_6_8_6`, `s10.5+3.3`, `256×14` ROM）下，`Gross [[144,12,12]]`（独立种子 `943817`, `p=0.10`, `N=10,000`）的实测结论为：
- **`BP-OSD-0` 相对 `B128-u8.4` 为 `+1.60 pp`（配对 95% CI 在零以上，显著劣于 `B128`）**；按旧延迟预算对齐的纯分层 QBP **`T9` 为 `+5.56 pp`、`T11` 为 `+4.32 pp`**（均显著劣于 `B128`；Tier 1 + A1 后的最新等预算 `T14 / T11` 补跑见 `TASK-002D`）。上述结果支持在该延迟与资源预算下保留零 GE 多基 GCD 后处理；
- **`BP-qOSD-7`（`+0.28 pp`）与 `BP-qOSD-10`（`-0.11 pp`）相对 `B128-u8.4` 的配对 95% CI 均跨零**：严格表述为**“在当前样本量下未检出统计显著差异”**（**不等同于统计等价/持平**；如需等价声明，以 `TASK-002D` 补充的 TOST 预设边界检验结果为准），且 `B128` 不含在线高斯消元与动态内存分配；
- **动态 `BP-LCOSD` 相对 `B128-u8.4` 为 `-1.19 pp`（显著优于 `B128`，`639` vs `758` 错）**，论文须坦诚披露该纠错差距，不作夸大宣称。

---

## 4. 顺延至 `TASK-003` 草案的 3 个 Vivado 时序重点监控项

1. **`256×14` 分布式 ROM（`MUXF7/F8`）+ 24-bit Q14 差分进位链**能否在 `XC7Z020-2` 的 **3 拍 `soft` 窗口**内收敛（100 MHz 与 125 MHz）；
2. **交接 FIFO（`192b × 36`）末三拍并发读写 + 下一帧 QBP 初始化窗口**的真实流式时序（严禁整帧写完再读）；
3. **`D_transpose` / `G` 宽总线跨 BRAM 列布线**与 **`J` 四项折叠反馈扇出**；以及补齐 **极简 `72×144` 比特并行在线 GE 核 OOC 综合基线** 以正面回答审稿人。

*(注：本报告落盘后，[`TASK-003`](../tasks/TASK-003_xc7z020_vivado_skeleton_probe.md) 仅以 `Draft` 草案形态保存，待用户完成 Git 归档、Claude 终审及自身架构梳理后再正式派发。)*
