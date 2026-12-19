# Codex 硬契约任务单：`TASK-002` — P4-3 排雷、分层 QBP 选型、全链路定点与周期模型冻结

> **派单人**：agy（首席研究架构师 / 验收官）  
> **执行人**：Codex（首席研发工程师）  
> **日期**：2026-12-19  
> **状态**：`Accepted — Pending Claude+Codex Architecture Final Review Before TASK-003`（验收报告见 [`ACCEPTANCE_TASK_002.md`](../reviews/ACCEPTANCE_TASK_002.md)）

---

## 1. 任务元信息与用户拍板约束

- **关联依据**：
  - [`ACCEPTANCE_TASK_001.md`](../reviews/ACCEPTANCE_TASK_001.md)（`TASK-001` 黑盒验收 `PASS`，WP4 自动回退候选 B）
  - [`NOVELTY_AND_RIGOR_AUDIT.md`](../../literature/NOVELTY_AND_RIGOR_AUDIT.md)（跨社区查新勘误与 E1/E3/E4/E5/E6 防返工清单）
  - [`SOTA_COMPARISON.md`](../../literature/SOTA_COMPARISON.md)（已纠正 Báscones et al. *EPJ QT* 2025 事实并对齐三大创新支柱）
  - [`GROSS_QC_STORAGE_OPT.md`](../proposals/GROSS_QC_STORAGE_OPT.md)（已归档挂起：主核正式放弃 QC 存储压缩，保持 `QC_ENABLE=0`）
- **已正式锁定的基准架构（不可违背）**：
  1. **主线方案**：**候选 B（`Stream-7020-QLDPC`）** —— 双轴并行、`K=2, P=8, S=8`、1 点/拍扫描、`j_fold=4`、`u8.4` $\rho$（本任务 Gate 2.3 中保留 `u9.4 / u12.7` 作全链路备胎对照）、`PW`（`popcount(X|Z)` 首项胜）+ **波次流式折叠 `W_anchor`**、**`QC_ENABLE=0`**。
  2. **双轨平台与噪声边界**：轨道 1 为 **AX7020（XC7Z020 `-1` 速级：53,200 LUT、106,400 FF、140 BRAM36、220 DSP48E1）** 实板主攻 `R9, Gross [[144,12,12]] (B128), U9, R13`（`U13` 为冲刺档）；轨道 2 为中端 UltraScale+ P&R 对标（`Gross, U13, U15`，`K=2/4`）。主线锁定 **Code-Capacity（理想综合征）**。
  3. **阶段切分（先软件冻结、后最小骨架摸底）**：**`TASK-002` 专注纯软件低噪排雷、分层 QBP 调度选型、全链路定点闭环与 `DOA_REG=1` 周期精确模型冻结**；最小核心骨架 Vivado XC7Z020 `-1` P&R 摸底（E5/E6）顺延至紧随其后的 **`TASK-003`**。
- **前置检查**：开工前须执行 `bash verification/quick.sh` 与 `sha256sum --check --quiet reference.sha256 results.sha256` 确认现有基线退出码为 `0`。

---

## 2. 目标与非目标

- **核心目标**：按顺序打通 **Gate 2.1 → Gate 2.2 → Gate 2.3 → Gate 2.4**，在写一行 RTL 之前一次性消除 4 类最高危返工风险：Gross 低噪错误平层盲区、老仓 Flooding QNMS 高触发率惯性、全链路定点触发爆炸/饱和失控、以及 `DOA_REG=1`（2 拍 BRAM 读延迟）与 QBP 拍数缺失导致的周期账本失真。
- **明确非目标（Out of Scope）**：
  - 本任务**不写 RTL**，**不跑 Vivado 综合/实现**（留给 `TASK-003`），**不虚构实测 $F_{\max}$ / 功耗 / Post-P&R 资源**；
  - **不跑 Gross QC / `BB-288` 存储压缩 MFE**（已归档挂起，后续作为独立 Scalability 小节）；
  - **不引入重型多路 Relay-BP / 集成多译码器前端**（须严格受限于 AX7020 53.2K LUT 预算）；
  - **不修改** `TASK-001` 产物（`experiments/gate_7020/`、`results/gate_7020/`）或任何冻结基线。

---

## 3. 文件修改边界（硬性权限锁）

- **允许新增 / 修改的白名单（仅限以下 3 个隔离目录）**：
  - `experiments/p4_3/`（本任务全部 C/C++/Python 源码、分层着色与周期端口模型、`run_p4_3.sh`）
  - `results/p4_3/`（本任务产出的紧凑 CSV、完整日志 `p4_3.log` 与冻结主报告 `P4_3_FREEZE_REPORT.md`）
  - `build/p4_3/`（编译二进制、矩阵副本、分片缓存）
- **严禁修改的黑名单**：
  - `reference/`、`reference.sha256`、`results.sha256`、既有 `results/*.csv`、`results/migration/`、`results/gate_7020/`
  - `codes/`、`model/`、`architecture/`、`verification/`、`experiments/{protocol.md,run.py,report.py,screen.txt,trial.cpp}`、`experiments/gate_7020/`、`CMakeLists.txt`
  - `AGENTS.md`、`DRAFT_CODEX_DESIGN.md`、`docs/`、`literature/`、`tests/acceptance/`
  - 老仓 `../BP_LCGCD_CProject`（**严格只读**；仅允许在 Gate 2.1 中只读调用现成二进制 `../BP_LCGCD_CProject/build/p3/p3_osd_reference` 生成同帧 OSD/LCOSD 对比记录，严禁向老仓写入任何字节）
- **铁律提醒**：执行中如发现某项门槛未达标、RAW 冒险无法化解或出现错误平层，**严禁擅自放宽门槛、更换种子重调或静默屏蔽报错**，必须如实标记 `FAIL / ROLLBACK / WARNING / BLOCKED` 并附最小复现命令。

---

## 4. 冻结不变量契约

1. **禁止作弊与旁路**：译码核心（QBP、边缘化、重编码、选优）严禁读取真值错误、正确逻辑类、码名、网格坐标或随机种子；在线路径严禁动态内存分配或在线高斯消元。所有新建在线仿真二进制必须链接 `-Wl,--wrap=binary_matrix_systematize -Wl,--wrap=malloc -Wl,--wrap=calloc -Wl,--wrap=realloc -Wl,--wrap=_Znwm -Wl,--wrap=_Znam` 并断言 **`allocations=0 ge=0`**。
2. **严格分离探索集与独立复核集**：
   - 全部筛选、调度选型、位宽/LUT 调参**仅允许使用 `seed = 82031`**；
   - **`seed = 943817` 仅用于 Gate 2.1 与 Gate 2.3 Stage B 的一次性冻结复核**，**严禁根据 `943817` 结果回头改参数或挑方案**。
3. **跨点统计规则**：共享随机前缀的不同码点/$p$ 点禁止合并分母做联合显著性检验；每点独立报告 **Wilson 95% 区间**（LER）与 **Clopper–Pearson 等尾 97.5% 反演配对区间**（Bonferroni 95% 覆盖，复用 `experiments/run.py::estimates`）。
4. **量化监控红线（`AGENTS.md` §4）**：所有 QBP 调度与定点实验**必须同屏记录**：`LER`、`direct / miss / hit_wrong`、**BP 单独收敛率 / GCD 触发率**、平均迭代轮数、相对基准的 `repair / new` 与 95% 配对区间、以及各级（`Q_CH, Q_APP, Q_V2C, Q_LAMBDA, Q_C2V, Q_SWT, Q_REL`）**饱和、零值与非零转零计数**。

---

## 5. 四个必交付子门（Gate 2.1 – Gate 2.4）硬契约与门槛

### Gate 2.1（补丁一 / E1）：Gross `B128` 低噪声区错误平层摸底与独立种子复核
1. **输入与矩阵认证**：使用 `Gross [[144,12,12]]`（`B128`，强制校验 `hx.txt` / `hz.txt` SHA256 与 P3 证书一致：`9165775604f7b52ecae8ec282f68bf70cf98131f664fff5c22e737f239ac382a` / `dd40e839fa3101e472a09081e0ad2a6b694db8b30c5b1b6f67366c9234a035e9`）。
2. **统一前端与同帧对标**：固定冻结的 **Flooding QNMS（`Tmax=8, alpha=5/8`, FP64）** 前端；在同一帧上对比：
   - `B128 (FP64)` 与 `B128 (u8.4)`；
   - 只读调用 `../BP_LCGCD_CProject/build/p3/p3_osd_reference`（`simulate.cpp` 参数：`hx hz p first count seed first_new_lcosd`）产出同帧 **`BP-OSD-0`、`BP-qOSD-7`（128 候选）、`BP-qOSD-10`（1,024 候选）、`BP-LCOSD`（128 候选，允许按开销仅在触发帧或前 `10,000` 帧开启）**。
   - 强制断言两个二进制逐帧的 **`BP triggered / iterations_used / BP wrong` 完全相等**。
3. **测试点与样本量**：
   - **探索摸底（`seed=82031`）**：$p \in \{0.02, 0.03, 0.05, 0.07, 0.10\}$，样本量分别为 **`50,000 / 50,000 / 20,000 / 10,000 / 10,000`** 帧（若 `p=0.02` 零错或仅 0–2 错，如实报 Wilson 95% 上界并统计触发帧 `miss`）。
   - **独立复核（`seed=943817`）**：$p \in \{0.03, 0.05, 0.07, 0.10\}$，样本量分别为 **`50,000 / 20,000 / 10,000 / 10,000`** 帧。
4. **通过 / 止损门槛**：
   - 在 $p \in [0.02, 0.10]$ 上 `B128` LER 随 $p$ 下降单调收敛（无提前翘平底现象）；
   - 在全部有足够错误事件的复核点上，相对同预算 `BP-qOSD-7`（128 候选）**无任何统计显著退化**（配对 95% 区间下界 $\le 0$）；
   - 若在 $p \le 0.05$ 出现明显错误平层或显著劣于 `BP-qOSD-7`，必须拆解 `direct / miss / hit_wrong` 根因并标 **`WARNING / BLOCKED`**（严禁擅自更改 `B128` 或 `U=128` 继续往后遮掩）。

---

### Gate 2.2（新增 / QBP 调度选型门）：Flooding vs. 分层/串行 QNMS + 4-lane RAW 冒险校验
1. **算法对比矩阵（先用 FP64 隔离调度收益，仅限探索集 `seed=82031`）**：
   - **覆盖码点**：`Gross (B128)` $p \in \{0.05, 0.07, 0.10, 0.12\}$（`20k / 10k / 10k / 5k`）；`R9 (C64)` 与 `R13 (C64)` $p \in \{0.07, 0.10, 0.12\}$（各 `5k`）；`U13 (C64)` $p \in \{0.07, 0.10\}$（各 `5k`）。
   - **候选调度（均须保持轻量，单核适配 AX7020 53.2K LUT，严禁引入多路 Relay-BP 集成）**：
     1. **`Flooding-QNMS` 基线**：现行 `Tmax=8, alpha=5/8`（不改动）。
     2. **`Layered-Check-Color`（静态着色分层 QNMS）**：按校验节点共享比特无冲突做离线图着色，逐层更新并立即回写 `APP += (c2v_new - c2v_old)`（可同时消除独立 `V2C` 存储需求；若叠加阻尼，仅允许移位加减实现）。**先验图着色已知上界**：`Gross` X 轴 4 色×18 行 + Z 轴 4 色×18 行（联合 8 色×18 行）；`R9/U9/R13/U13` X 轴 2 色 + Z 轴 2 色（联合 4 色）。可对比：
        - 层序：`X-then-Z` vs. `Interleaved X/Z`（同一色内无比特冲突）；
        - 纯移位加减归一化因子 `alpha ∈ {5/8, 3/4, 7/8}`；
        - 极简移位阻尼 `gamma ∈ {1, 3/4, 1/2}`（或 OMS 偏移 `beta ∈ {0, 0.25, 0.5}`）；
        - 迭代上限 `Tmax ∈ {6, 8, 12}`（需同步对比周期预算是否仍占优，防止靠加轮次假降触发率）。
     3. **`Serial-Row`（行串行参考上限）**：`Tmax=8, alpha=5/8`，仅作算法收敛潜力的软件天花板参考，不直接作为 4-lane 无冒险硬件方案。
   - **核心衡量指标（严禁漏报）**：**（a）BP 单独收敛率与 GCD 触发率（核心指标！）**、**（b）`BP+GCD` 联合 LER（拆出 `direct / miss / hit_wrong`）**、**（c）平均迭代轮数与相对 Flooding 的 `direct` 增幅**。
2. **硬件排程可行性核查（`g22_qbp_coloring.csv`）**：
   - 在 `R9, U9, Gross, R13, U13` 全部 5 个实例上输出静态分层着色表，**断言同一色层内部任意两条校验行不共享物理量子比特（0 层内 RAW 冲突）**；
   - 在 **4-lane QBP + `RAMB36E1 DOA_REG=1`（2 拍读延迟）** 下显式核算：层间读后写（RAW）流水排空拍数、4 银行端口冲突与串行化开销、以及 `APP / C2V` 增量估算（明确计入省下的 `V2C` 存储 `-2 BRAM36` 与新增减法/差值/控逻辑 LUT6）。
3. **胜出选型硬门槛（Go Layered / Rollback Flooding）**：
   - 仅当某个固定配置的 `Layered-Check-Color` **同时满足**以下 3 条时，正式升级前端为分层 QBP；否则**无条件保留 `Flooding-QNMS`** 并存档对比数据：
     1. **触发率显著下降**：在 `Gross p=0.10`（或 `p=0.07`）上相对 `Flooding-QNMS (Tmax=8)` 的 **GCD 触发率相对降幅 $\ge 20\%$**（同时 `R9`、`R13` 触发率不恶化且总等效平均 QBP 周期不高于 Flooding）；
     2. **纠错质量不回退**：全部测试点上 `BP+GCD` 联合 LER 相对 `Flooding` **无统计显著退化**（配对 95% 区间下界 $\le 0$），且 `direct`（BP 直接误判）不出现异常飙升（不导致低 $p$ 点 LER 劣于 Flooding 超过 `+0.10 pp`）；
     3. **硬件冒险可控**：在 4-lane QBP + `DOA_REG=1` 下层内 0 RAW 冲突、层间排空开销可确定性静态排程，且相对 Flooding 的 QBP 分析型 **`ΔLUT6 <= +1,500`**。

---

### Gate 2.3（补丁二 / E3）：全链路定点闭环（胜出 QBP + 边缘化 + `u8.4` GCD）
1. **严格整数化（在线路径零 `double`、零 `log1p`/`exp`）**：
   - 将 Gate 2.2 锁定的胜出 QBP 调度、后验转 SWT、四元边缘化器（`soft_add`）、以及 `B/D/J/E/W` 整条数据流全部改为**位精确整数实现**；
   - `commutation_llr`（`log_add_exp`）与边缘化 `soft_add` 必须替换为硬件可直接综合的 **16/32 项整数 LUT 或分段线性 PWL**（禁止偷偷调用浮点库）；
   - 定点位宽探索建议：对照 `GARI` 参照区间（`Q_CH / Q_APP / Q_V2C / Q_LAMBDA / Q_C2V` 在 `6–10 bit` 范围内选择紧致组合，**保持 `nms_scale` 仅用纯移位加减**）；GCD 入口 $\rho$ 以 **`u8.4` 为主力**，**同时保留 `u9.4` 与 `u12.7` 作为同前端备胎对照**，直接检验全链路量化下 `u8.4` 在 `Gross` 低噪区（如 `p=0.03 / 0.05`）高饱和率是否仍安全无损。
2. **两阶段严格分离实验**：
   - **Stage A（探索调优，`seed=82031`）**：覆盖 `Gross` ($p \in \{0.03, 0.05, 0.07, 0.10, 0.12\}$，样本量 `20k / 20k / 10k / 10k / 5k`)、`R9` ($0.07, 0.10$ 各 `5k`)、`R13` ($0.07, 0.10, 0.12$ 各 `5k`)、`U13` ($0.07, 0.10$ 各 `5k`)。**允许在此阶段选定唯一一套冻结定点规格**。
   - **Stage B（独立冻结复核，`seed=943817`，严禁二次调参）**：仅跑已选定的那一套冻结定点规格（加同前端 FP64 基准 + 备胎 `u9.4/u12.7` 若 `u8.4` 存疑），覆盖 `Gross` ($p \in \{0.03, 0.05, 0.07, 0.10\}$: `20k / 20k / 10k / 10k`)、`R13` ($0.07, 0.10$: `10k / 10k`)、`U13` ($0.10$: `10k`)。
3. **通过 / 回退门槛**：
   - 相对同调度 FP64 前端，全链路定点后 **BP 触发率相对增幅 $\le +2.0\%$**（对于基准触发率 $<10\%$ 的低 $p$ 点，允许绝对增幅 $\le +0.5\text{ pp}$），严禁重演老仓 Stage-3 触发率暴涨；
   - 在 `seed=943817` 全部复核点上，`BP+GCD` 全帧 LER 点估计退化 **$\le +0.15\text{ pp}$** 且**无任何点出现统计显著退化**（配对 95% 区间下界 $\le 0$）；
   - 如 `u8.4` 在全链路量化下未过关而 `u9.4` 或 `u12.7` 过关，必须明确记录回退建议与对应的 `BRAM36` 增量（如 `u8.4 → u12.7` 增 4 块）。

---

### Gate 2.4（补丁三 / E4）：周期精确模型冻结（`DOA_REG=1` + 显式 QBP 拍数 + 波次折叠 `W_anchor`）
1. **独立模型文件**：在 `experiments/p4_3/` 编写 `schedule_p4_3.py`、`ports_p4_3.py`、`budget_p4_3.py`（不得修改 `experiments/gate_7020/`）。
2. **三项强制升级**：
   - **① 全链路开启 `RAMB36E1 / RAMB18E1` 输出寄存器 `DOA_REG=1`（2 拍读延迟）**：逐库（`G, T0, rhoDE, rhoB, delay, list, scan_mask, risk_mask, special, tails` 及 QBP 全部 `APP/C2V/V2C/edge_lookup`）显式建模 `issue_tick` 与 `data_valid_tick = issue_tick + 2`，重对齐 `front / B / D / J / E / W` 全部流水偏移与 `12` 列重读拍数，验证 **`2T > lag`** 不变量仍成立。
   - **② 显式纳入胜出 QBP 4-lane 周期精确排程**：按真实边表与分层着色/冲突仲裁逐拍回放（含 4 银行访存仲裁、层间 `DOA_REG=1` RAW 排空、综合征校验与早退逻辑），同时输出端到端整机账本：
     - `L_qbp_per_iter`、`L_qbp_worst (Tmax)`、`L_gcd`；
     - `L_e2e_best`（1 轮早退）、**`L_e2e_avg(p)`**（按 Gate 2.3 实测 `avg_iter` 与 `trigger_rate` 加权）、**`L_e2e_worst = L_qbp(Tmax) + L_gcd`**、以及含 QBP↔GCD 解耦 FIFO（输出所需峰值深度）的 **`II_e2e`**。
   - **③ 正式合入波次流式折叠 `W_anchor`**：将原 64 路组合比较树改为随波次边出边留最小 `(loss, t, g)`，并在回放中逐帧校验赢家及平局破除规则与 Gate 2.3 冻结整数黄金模型 **0 差异**。
3. **验证覆盖与通过门槛**：
   - 覆盖 `R9, U9, Gross (B128), R13, U13`（`K=2, P=8, S=8` AX7020 主线），并附 UltraScale+ `K=4` 对照行（`Gross, U13, U15`）；
   - 每个实例执行 **连续 24 帧以上背靠背触发回放** + **强制参考锚点 `0 / 1 / 63` 构造例**，要求 **`conflicts=0, mismatch=0, raw_hazards=0`**（所有输入均来自 Gate 2.3 冻结整数黄金模型，并逐帧校验 `128` 个 `PW`、首个最小项与输出恢复向量）；
   - 更新 AX7020（XC7Z020）自底向上模块级资源预算表 `g24_budget_7020_p4_3.csv`（含 $\pm 25\%$ 工程带、逐项公式、QBP 仲裁与 `DOA_REG=1` 额外触发器/流水级、`W_anchor` 折叠净省 LUT）：确认 `R9 / Gross / U9 / R13` 分析型 `LUT6 < 75% (39,900)`、`BRAM36 < 60% (84)`；`U13` 如仍超 75% 标黄注明为冲刺档，作为进入 `TASK-003`（Vivado XC7Z020 `-1` 最小核 P&R 摸底）的正式准入基线。

---

## 6. 强制验收命令与交付证据清单

1. **必跑验证命令（均须退出码 0）**：
   - `bash verification/quick.sh`（可在隔离副本执行，确保不污染冻结基线）
   - `sha256sum --check --quiet reference.sha256 results.sha256`
   - `bash experiments/p4_3/run_p4_3.sh`（一键冷重跑 Gate 2.1–2.4 全流程并打印各交付文件 SHA256）
2. **交付文件清单（全部置于 `results/p4_3/`）**：
   - `P4_3_FREEZE_REPORT.md`（中文主报告：逐门给出 `PASS / FAIL / ROLLBACK / WARNING` 结论、完整数据表、冻结的 QBP+定点+周期规格摘要，以及给 `TASK-003` 最小核心骨架 P&R 摸底的具体参数）
   - `g21_gross_floor.csv`
   - `g22_qbp_schedule.csv`
   - `g22_qbp_coloring.csv`
   - `g23_full_quant.csv`
   - `g24_ports_e2e_cycles.csv`
   - `g24_budget_7020_p4_3.csv`
   - `p4_3.log`（完整终端日志、种子/哈希、符号拦截 `allocations=0 ge=0` 与命令退出码证据）
3. **黑盒验收预告**：Codex 交付后，agy 将编写 `tests/acceptance/verify_task_002.py` 执行独立黑盒复核与现场冷分片重跑，验收报告写入 `docs/reviews/ACCEPTANCE_TASK_002.md`；通过后即派发 `TASK-003`（最小核心骨架 Vivado XC7Z020 `-1` P&R 摸底）。
