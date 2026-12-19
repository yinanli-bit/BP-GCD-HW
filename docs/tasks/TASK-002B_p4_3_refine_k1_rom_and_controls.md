# Codex 硬契约任务单：`TASK-002B` — P4-3 瘦身精修（`K=1`、`256×14` ROM、`u16.4` vs `u8.4/u9.4` 与同前端基线对齐）

> **派单人**：agy（首席研究架构师 / 验收官）  
> **执行人**：Codex（首席研发工程师）  
> **日期**：2026-12-19  
> **状态**：`Accepted — Pending Git Archive & Claude Final Review`（验收报告见 [`ACCEPTANCE_TASK_002B.md`](../reviews/ACCEPTANCE_TASK_002B.md)）

---

## 1. 任务元信息与新增确认约束

- **冻结基线 tag**：`p4-3-task002-pass`（提交 `72a3b08`，验收报告 [`ACCEPTANCE_TASK_002.md`](../reviews/ACCEPTANCE_TASK_002.md)）
- **新增硬约束（用户 2026-12-19 确认）**：
  1. **实板器件确定为 `XC7Z020-2CLG400I`**（28nm 工业级 **`-2` 速级**，非 `-1`；`-1` 仅作保守参考）。
  2. **投稿时间红线**：**2027 年 3–4 月**完成投稿（目标宽口径：**FPL / ASAP / SiPS / IEEE TCAS-II**）。一切设计以“**堵死致命审稿攻击 + 压低 LUT 加快 Vivado 收敛 + 严控范围防工期失控**”为最高准则。
- **前置检查**：开工前须运行 `sha256sum --check --quiet reference.sha256 results.sha256` 确认退出码 `0`，且不改动 `experiments/p4_3/`、`results/p4_3/`（已打 tag 的冻结基线）。

---

## 2. 目标与非目标

- **核心目标**：在 **0.5–1 天**纯软件周期内完成 **WP-2B.1 – WP-2B.4**，一次性交付：`K=1` 折叠模型、`256×14` ROM 零误差替换（释放 60 DSP）、低噪区富集触发帧下 `u16.4` vs `u8.4/u9.4` 决策门 + `U9 943817` 核验、以及统一分层整数 QBP 前端下的 OSD/LCOSD 与同延迟纯 QBP 基线，彻底封死进入 `TASK-003`（RTL / Vivado 摸底）前的最后两处审稿漏洞。
- **明确非目标（Out of Scope）**：
  - 本任务**不写 RTL**，**不跑 Vivado**（留给 `TASK-003`）；
  - **不重写** UltraScale+ 12-lane 双帧交织新 QBP 前端；
  - **不启用** `QC_ENABLE`（保持 `QC_ENABLE=0`）；
  - **不修改** `experiments/p4_3/`、`results/p4_3/` 及任何既有冻结基线。

---

## 3. 文件修改边界（硬性权限锁）

- **允许新增 / 修改的白名单（仅限以下 3 个隔离目录）**：
  - `experiments/p4_3b/`（从 `experiments/p4_3/` 按需复制演进的源码、脚本与一键入口 `run_p4_3b.sh`）
  - `results/p4_3b/`（本任务产出的紧凑 CSV、JSON、日志 `p4_3b.log` 与主报告 `P4_3B_REFINE_REPORT.md`）
  - `build/p4_3b/`（编译二进制、临时矩阵副本与冷分片）
- **严禁修改的黑名单**：
  - `reference/`、`reference.sha256`、`results.sha256`、既有 `results/*.csv`、`results/migration/`、`results/gate_7020/`、`results/p4_3/`
  - `codes/`、`model/`、`architecture/`、`verification/`、`experiments/{protocol.md,run.py,report.py,screen.txt,trial.cpp}`、`experiments/gate_7020/`、`experiments/p4_3/`、`CMakeLists.txt`
  - `AGENTS.md`、`DRAFT_CODEX_DESIGN.md`、`docs/`、`literature/`、`tests/acceptance/`
  - 老仓 `../BP_LCGCD_CProject`（**严格只读**；允许在 WP-2B.3 中只读引用其头文件与静态库 `../BP_LCGCD_CProject/build/p3/libbplcgcd_{osd,quantum,search,gf2}.a` 及 `src/decoders/quantum_osd.cpp` 链接进 `build/p4_3b/` 的离线比较器，严禁向老仓写入任何字节）

---

## 4. 冻结不变量契约

1. **禁止作弊与旁路**：所有在线译码器二进制必须链接 `-Wl,--wrap=binary_matrix_systematize,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=_Znwm,--wrap=_Znam`，严格断言 **`allocations=0 ge=0`**；译码核心严禁读取真值、逻辑类、码名或随机种子。
2. **严格分离种子**：探索/筛选仅用 `seed = 82031`，独立复核仅用 `seed = 943817`（严禁根据 `943817` 二次调参）；共享前缀的不同点禁止合并分母。
3. **量化与统计红线**：每点独立报告 Wilson 95% 区间（LER）与 Clopper–Pearson 等尾 97.5% 反演配对区间（Bonferroni 95% 覆盖）；所有定点实验同步报告 `LER / direct / miss / hit_wrong / trigger_rate / avg_iter` 与各级饱和/归零计数。

---

## 5. 四个硬交付工作包（WP-2B.1 – WP-2B.4）

### WP-2B.1：`K=1` 参数化模型 + `256×14` ROM 零误差替换 + 注释修正
1. **解除 `K==2` 硬编码，正式纳入 `K=1`**：
   - 在 `experiments/p4_3b/{schedule_p4_3b.py, ports_p4_3b.py, budget_p4_3b.py}` 中完整支持 **`K ∈ {1, 2, 4}`**（`K=1` 时每轴 1 引擎、8 波次，`anchor = lg(8×1)+1 = 4` 拍，解除 `budget` 中的 `K==2` 断言）。
   - 在 **`DOA_REG=1`（2 拍读延迟）+ 4-lane 分层 QBP (`XZ_6_8_6`) + 波次折叠 `W_anchor`** 下，逐拍回放 `R9, U9, Gross, R13, U13` 的 **`K=1`** 与 **`K=2`**（另保留 `Gross / U13 / U15` 的 `K=4` 对照行）：每配置执行 **24 帧背靠背真触发 + 强制锚点 `0 / 1 / 63`**，断言 **`conflicts=0, mismatch=0, raw_hazards=0, slack_2T>0`**。
   - 核验关键结论：**全部 5 个 AX7020 实例上 `II_e2e(K=1) == II_e2e(K=2)`**（`r9=1403, u9=2383, gross=3458, r13=2517, u13=4689`，吞吐零损失），并给出 `K=1` 相对 `K=2` 的 `L_e2e_worst` 增量。
2. **`256×14-bit` 查找表 ROM 替换 32 段 Q14 PWL（释放 60 个 DSP）**：
   - 在 `experiments/p4_3b/fixed_core.hpp` 中用 `constexpr uint16_t soft_rom[256]`（`d >= 256 ? 0 : soft_rom[d]`）替代 `soft()` 的 32 段 PWL 插值；
   - **逐比特等价硬断言**：对全部整数 `d ∈ [0, 16383]` 逐点比对新 `ROM` 输出与冻结 `p4_3` 的 32 段 PWL 输出，要求 **`max_abs_err = 0, mismatch_count = 0`**，输出 `results/p4_3b/b1_rom_equiv.json`；并断言 `Gross` 24 帧整数轨迹与 `p4_3` 逐字节一致。
   - 在 `budget_p4_3b.py` 中：
     - 将 `QBP_commutation` 与 `marginal` 的 **`20 + 40 = 60` 个 DSP48E1 清零**，改按 `256×14` 分布式/块 ROM（或单点折叠复用 `QBP_commutation` 同一组 ROM）精确核算 LUT / BRAM 增量；
     - 完整输出 `R9, U9, Gross, R13, U13` 在 **`K=1` 与 `K=2`** 下的自底向上模块级预算 `b1_k1_budget_7020.csv`（含 ±25% 工程带与相对 `p4_3 K=2` 的 `ΔLUT / ΔFF / ΔBRAM36 / ΔDSP` 对比，重点核实 `Gross K=1` 是否降至 `~22K–25K LUT / ~32 DSP`、`U13 K=1` 是否跌破 75% LUT 预警线）。
3. **顺手修正笔误**：仅在 `experiments/p4_3b/fixed_core.hpp:56` 将陈旧注释 `// unsigned b bits suffice` 修正为 `// unsigned 13 bits suffice`（**严禁改动 `experiments/p4_3/fixed_core.hpp`**）。

---

### WP-2B.2：冻结分层整数前端下 `u16.4`（不截幅）vs `u8.4` vs `u9.4` 决策门 + `U9 943817` 核验
1. **严格控制单一变量**：固定冻结的 **分层整数 QBP 前端**（`XZ_6_8_6`, `s10.5+3.3`, `256×14` ROM），在同一份 QBP 输出后验上仅切换后处理 $\rho$ 入口位宽：
   - **`u16.4`**（不截幅 Q4 上界对照，上限 `65535/16 = 4095.9375`，确保 `Q_REL_sat == 0`）；
   - **`u8.4`**（现行冻结，上限 `15.9375`，`4×8=32b`）；
   - **`u9.4`**（上限 `31.9375`，`4×9=36b`，**7-Series `RAMB36E1` 净增 `0` 块 BRAM36**）。
   - **明确禁止降回 `u8.3 / u8.2`**（小数步长退化已证实在 `U13 p=0.12` 与 `U9 p=0.10` 失守）。
2. **低噪区富集触发帧对照（`b2_rho_enriched.csv`）**：
   - 在 `Gross [[144,12,12]]` 的 $p \in \{0.03, 0.05\}$ 上，共用一次分层整数 QBP 输出、仅在触发帧重跑 GCD 三种 $\rho$ 位宽（计算开销极低！）；
   - 按固定确定性帧数 `N`（不中途看错数早停）尽量富集到 **每点 ≥ 300–500 触发帧**（参考规模：`p=0.05` 取 `N = 200,000` 帧；`p=0.03` 取 `N = 1,000,000` 帧；分别在 `seed=82031` 和 `seed=943817` 上独立跑通——若 `p=0.03` 单种子 1M 帧实际耗时偏长，允许明确记录实际 `N` 但须保证 **`triggers >= 300`**）；
   - 必须报告：`N`、`triggers`、`direct / miss / hit_wrong`、`LER`、相对 `u16.4` 的 **`exact_recovery_match_rate`（144-bit 恢复向量逐帧完全一致率）**、配对 `repair / new / delta_pp [95% CI]`、`Q_REL_sat / zero / to_zero`。
3. **独立复核 `U9 p=0.10`（`b2_u9_verify.csv`）**：
   - 在独立种子 **`seed = 943817, N = 10,000`** 上跑 **`U9 (C64) p=0.10`**，对比 `FP64`（同分层调度）、`u16.4`、`u8.4`、`u9.4`、`u12.7`；判定 `TASK-002` 中 `82031` 补充点 `+0.18 pp` 是小样本波动还是小数位宽敏感。
4. **最终决策输出**：基于上述实测，在主报告明确给出 **`u8.4` vs `u9.4` 的 RTL 最终锁定建议**（若 `u8.4` 在 `>=300` 触发帧低噪点与 `U9 943817` 均与 `u16.4` 无显著差异则维持 `u8.4`；若 `u9.4` 在恢复一致率或 `LER` 上显著占优，因 0 额外 BRAM36 代价直接推荐升至 `u9.4`）。

---

### WP-2B.3：同前端基线口径对齐（OSD/LCOSD + 同延迟预算纯分层 QBP）
1. **统一分层整数 QBP 前端 + OSD / LCOSD（`b3_same_frontend_baselines.csv`）**：
   - 在 `build/p4_3b/` 编译独立离线比较器（只读链接 `../BP_LCGCD_CProject/build/p3/libbplcgcd_{osd,quantum,search,gf2}.a` 与 `src/decoders/quantum_osd.cpp`，严禁写入老仓）；
   - **关键公平性要求**：把本任务冻结的 **分层整数 QBP（`XZ_6_8_6`, `s10.5+3.3`, `256×14` ROM）** 输出的整数后验按 `× (1/32.0)` 转入 `QbpResult`，**在完全同一批帧、完全同一份后验上**同时喂给：
     - `B128`（`u8.4` 与 `u9.4`）
     - `BP-OSD-0`
     - `BP-qOSD-7`（128 候选）
     - `BP-qOSD-10`（1,024 候选）
     - `BP-LCOSD`（128 候选）
   - 强制断言全部方法逐帧的 **`BP triggered / iterations_used / direct` 完全相等**（`0` 差异）。
2. **同延迟预算纯分层整数 QBP 对照（无 GCD）**：
   - 在完全相同的帧与整数 QBP 参数（`XZ_6_8_6`, `s10.5+3.3`, `256×14` ROM）下，关闭 GCD，补跑两组**等效最坏延迟预算**的纯分层 QBP：
     - **`Pure-Layered-QBP-T9`**（`L_qbp(9) = 5,060` 拍 ≈ `L_e2e_worst(K=2) = 5,172` 拍）
     - **`Pure-Layered-QBP-T11`**（`L_qbp(11) = 6,128` 拍 ≈ `L_e2e_worst(K=1) = 6,059` 拍）
   - 汇报其与 `BP+GCD` 的同帧配对 LER、`repair / new / delta_pp [95% CI]` 与平均轮数。
3. **测试点与样本量**：
   - `Gross [[144,12,12]]`：**独立复核集 `seed = 943817`** 在 $p \in \{0.03, 0.05, 0.07, 0.10\}$（`N = 50k / 20k / 10k / 10k`），外加探索参考点 `seed = 82031, p=0.10`（`N = 10k`）。

---

### WP-2B.4：一键复现与完整交付证据
1. **必跑验证命令（均须退出码 0）**：
   - `sha256sum --check --quiet reference.sha256 results.sha256`
   - `bash experiments/p4_3b/run_p4_3b.sh`（冷重跑 WP-2B.1 – WP-2B.3 并打印各交付文件 SHA256；复核 `results/p4_3/` 未被修改）
2. **交付文件清单（全部置于 `results/p4_3b/`）**：
   - `P4_3B_REFINE_REPORT.md`（中文主报告：给出 `K=1` 资源与 `II` 汇总、`256×14` ROM 零误差证明、`u16.4/u8.4/u9.4` 最终拍板建议、同前端基线大表、`U9 943817` 核验结论，并给出供 `TASK-003` 直接使用的冻结参数卡）
   - `b1_k1_ports_e2e.csv`
   - `b1_k1_budget_7020.csv`
   - `b1_rom_equiv.json`
   - `b2_rho_enriched.csv`
   - `b2_u9_verify.csv`
   - `b3_same_frontend_baselines.csv`
   - `p4_3b.log`（含种子、分片摘要、`allocations=0 ge=0` 与全部交付文件 SHA256）
3. **验收预告**：Codex 交付后，agy 将编写 `tests/acceptance/verify_task_002b.py` 做独立黑盒复核，并在 Claude 终审定稿后立即派发 `TASK-003`（面向 `XC7Z020-2CLG400I` 的最小核 Vivado 摸底 + `72×144` 在线 GE OOC 基线）。
