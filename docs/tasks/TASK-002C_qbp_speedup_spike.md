# Codex 硬契约任务单：`TASK-002C` — QBP 前端提速隔离探索单（先辩论后执行）

> **派单人**：agy（首席研究架构师 / 验收官）  
> **执行人**：Codex（首席研发工程师）  
> **日期**：2026-12-19  
> **状态**：`Accepted — Tier 1 Adopted, Tier 2 Rejected`（验收报告见 [`ACCEPTANCE_TASK_002C.md`](../reviews/ACCEPTANCE_TASK_002C.md)，Tier 1 已并入 `TASK-003` 草案）

---

## 1. 任务元信息与背景约束

- **冻结基线 tag**：`p4-3b-task002b-pass`（提交 `de9039b`，验收报告 [`ACCEPTANCE_TASK_002B.md`](../reviews/ACCEPTANCE_TASK_002B.md)，参数卡 [`b4_task003_card.json`](../../results/p4_3b/b4_task003_card.json)）
- **目标实板器件**：`XC7Z020-2CLG400I`（28nm 工业级 **`-2` 速级**，53,200 LUT6 / 106,400 FF / 140 BRAM36 / 220 DSP48E1）
- **投稿时间红线**：**2027 年 3–4 月**（FPL / ASAP / SiPS / IEEE TCAS-II）。本探索单必须**短平快**，严格服务“值不值得并入 `TASK-003`”的工程决策，绝不扩成重型重构。
- **前置检查**：开工前须运行 `sha256sum --check --quiet reference.sha256 results.sha256` 确认退出码 `0`。
- **节奏要求（先辩论后执行）**：在等待独立终审恢复的空档执行本单。**必须先提交 Phase 1 工程反驳/推演备忘，再启动 Phase 2 隔离软件验证。**

---

## 2. 文件修改边界（严格隔离锁）

- **允许新增 / 修改的白名单（仅限以下路径）**：
  - `docs/reviews/REBUTTAL_TASK_002C.md`（Phase 1 先辩论后执行的工程评审与风险反驳；依据 `AGENTS.md` §3.2）
  - `experiments/p4_3c/`（从 `experiments/p4_3b/` 按需复制演进的源码、脚本与一键入口 `run_p4_3c.sh`）
  - `results/p4_3c/`（紧凑 CSV、JSON、日志 `p4_3c.log` 与汇总报告 `P4_3C_QBP_SPEEDUP_REPORT.md`）
  - `build/p4_3c/`（编译产物、中间排程与端口轨迹）
- **严禁修改的黑名单**：
  - `experiments/p4_3/`、`results/p4_3/`、`experiments/p4_3b/`、`results/p4_3b/`
  - `docs/tasks/`（**尤其严禁触碰 `TASK-003_xc7z020_vivado_skeleton_probe.md` 草案**）
  - `reference/`、`reference.sha256`、`results.sha256`、既有 `results/*.csv`、`results/migration/`、`results/gate_7020/`
  - `codes/`、`model/`、`architecture/`、`verification/`、`CMakeLists.txt`、`AGENTS.md`、`DRAFT_CODEX_DESIGN.md`、`literature/`、`tests/acceptance/`
  - 只读老仓 `../BP_LCGCD_CProject`

---

## 3. 对照基线（Baseline：`p4_3b` 冻结 4-lane 分层 QBP）

以下精确基准均取自 `results/p4_3b/b1_k1_ports_e2e.csv` 与 `results/p4_3b/b1_k1_budget_7020.csv`（`DOA_REG=1`, 2 拍读延迟, `Tmax=6`, 8 份 `256×14` 分布式常量 ROM, 共享 `marginal`）：

| 码 | `n` / `m` / 边数 | `init` | 每轮总拍 | 拍数分解（基拍 + 银行拆拍 + 层排空 + 综合征） | `transfer` | `L_qbp_worst` | `II_gcd` (`K=1` / `K=2`) | `L_e2e_worst` (`K=1` / `K=2`) | `L_e2e_avg` `p=0.10` (`K=1` / `K=2`) | `Gross` 参考预算 (`K=1`) |
|---|---|---|---|---|---|---|---|---|---|---|
| `gross` (主攻) | 144 / 144 / 864 (行重 6) | 216 | **534** | `288 + 96 + 144 + 6` | 38 | **3,458** | `1,776 / 888` | `6,059 / 5,172` | `2,718.20 / 2,553.48` | 23,100 LUT6 (43.4%), 50.0 BRAM36, 32 DSP |
| `r9` (必测) | 81 / 80 / 288 (行重 ≤4) | 72 | **218** | `80 + 64 + 68 + 6` | 23 | **1,403** | `1,008 / 504` | `2,940 / 2,437` | `2,426.61 / 2,033.17` | 21,058 LUT6 (39.6%), 39.0 BRAM36, 32 DSP |
| `r13` (必测) | 169 / 168 / 624 (行重 ≤4) | 156 | **386** | `168 + 144 + 68 + 6` | 45 | **2,517** | `1,608 / 804` | `5,009 / 4,206` | `4,752.36 / 4,005.65` | 23,696 LUT6 (44.5%), 54.0 BRAM36, 32 DSP |
| `u9` (可选) | 145 / 144 / 544 (行重 ≤4) | 136 | 368 | `144 + 146 + 72 + 6` | 39 | 2,383 | `1,416 / 708` | `4,597 / 3,890` | `3,876.63 / 3,322.20` | — |
| `u13` (可选) | 313 / 312 / 1,200 (行重 ≤4) | 300 | 718 | `312 + 327 + 72 + 7` | 81 | 4,689 | `2,760 / 1,380` | `8,909 / 7,530` | `8,622.94 / 7,310.13` | — |

> 注：冻结 `Gross p=0.03` 参考工作负载（`seed=943817, N=1,000,000`，见 `P4_3B_REFINE_REPORT.md` 第 122–123 行）：`avg_iter = 1.25533`，`trigger_rate = 432 / 1,000,000 = 0.000432`。

---

## 4. Phase 1：先辩论后执行（必交 `docs/reviews/REBUTTAL_TASK_002C.md`）

在编写大段排程/模型代码前，请先以一线 28nm FPGA/RTL 工程师视角，对以下 **4 个潜在陷阱** 给出简明、诚实的推演与反驳（必要时可指出本任务单假设中的盲点）：

1. **Tier 1 银行重映射 vs. `APP` 初始化与 `handoff/marginal` 物理序契约**  
   当前 `p4_3b` 假定 `APP` 按 `j % 4` 切库、`C2V` 按 `e % 4` 切库，因此初始化写入和末尾 `handoff`（按 `4w..4w+3` 顺序取 4 个物理位 → `192b` FIFO → `rhoB/rhoDE`）无需重排开关。若允许离线自由重排 `bank[j]`（或约束为“每连续 4 物理位一组内的置换” vs “全局自由映射”），以及利用 `C2V` 作为完全内部私有 RAM 自由重映射 `bank[e]`：各自会给 `APP` 写口、交接窗口与 `edge_lookup` 包宽带来什么额外 MUX/ROM/控制代价？
2. **Tier 1 层内行重排 + 跨色层流水重叠的静态 RAW/WAR 安全边界**  
   在 `DOA_REG=1`（2 拍读延迟）+ SDP `1R+1W`（每库每拍支持不同地址 1 读 + 1 写，严禁同拍同址读写）约束下：
   - 压缩层间 `+144`（Gross）/`+68`（R9/R13）硬排空时，**相邻色层边界**（层 `c` 的写回与层 `c+1` 的读取）最小安全间隔由什么决定？**末层到 `syndrome` 检查**是否仍必须完整排空？
   - 银行拆拍压缩后 `pad['check']` 从 `3→2`（Gross）或 `→1`（R9/R13）会同时缩短 `offset = 4 + (pad-1) + 11 + 1`，实际能吃回多少拍？
   - 引入层间重叠或每层非均匀起始偏移后，RTL 控制状态机（`layer_gap_rom` / 静态起止表）是否足够简单，还是会引入难以验证的边界冒险？
3. **Tier 2（`6-lane + 6-bank APP` + Tier 1 离线排程）在 `XC7Z020-2CLG400I` 上的真实代价**  
   请直面评估：`6×6` **39-bit APP 交叉开关**在 28nm XC7Z020 上的拥塞与 Fmax 风险、`12` 份 vs `8` 份 `256×14` 常量 ROM、6 路 min-tree 组合深度、`edge_lookup` 包宽与 BRAM36 增量、**表面码（行重 ≤4）固定 33% 车道空置率**、以及 `6-bank APP` 对接现有 `4-qubit/beat` `192b handoff`（及 `tick+3 < init` 约束）的位宽适配代价。在 2027-03/04 截稿窗口内，Tier 2 预计多消耗多少天 RTL 与调试工期？
4. **整机 `II_e2e` 托底与低噪平均延迟收益评估**  
   当 Gross 的 `L_qbp_worst` 压到 **`K=1` GCD 的 `II_gcd = 1,776` 拍** 以下时，整机饱和吞吐 `II_e2e = max(L_qbp_worst, II_gcd)` 将被 `K=1` GCD 锁死。请预先判断：Tier 1 是否刚好落在“无托底浪费的甜点区”？Tier 2 的收益是否主要落在 `p=0.03` 平均延迟（`avg_iter≈1.26`）或被迫升级 `K=2`（`+13.3K LUT6`）才能兑现？

> 注：Phase 1 备忘完成后，无需等待新一轮人工打断，直接带着你在辩论中修正后的真实约束进入 Phase 2 跑通隔离实验，并在最终报告中对照回应上述 4 点。

---

## 5. Phase 2：隔离软件验证与统一量化对比

### 5.1 两档提速方案定义

- **对照组（Baseline）**：直接复用 `p4_3b` 冻结 4-lane 模型数据（可做一致性校验断言，无需重跑大规模 LER）。
- **第一档（Tier 1 — 纯离线排程瘦身，不动 4-lane 硬件）**：
  1. **离线银行映射优化**：优化 `bank[j]`（建议同时对比“不破 `handoff` 的局部受限方案 / 仅重排 `bank[e]` 方案”与“全局自由 `bank[j]+bank[e]` 方案”，以实测收益与硬件代价决定最优折中）和 `bank[e]`，尽量消除 `bank_stalls`（Gross `+96`、R9 `+64`、R13 `+144`）；
  2. **离线层内行重排 + 最小安全跨层间隔**：**严禁打破现有颜色层集合**（确保每层内行支持互不相交）；仅对各色层内部的行顺序做离线重排，并求解相邻色层边界的最小安全排空/重叠间隔（末层到 `syndrome` 检查按实际最后写回拍对齐）；
  3. **比特等价硬断言（免重跑 LER 仿真）**：在冻结 `p4_3b` 的真实帧轨迹上（`Gross / R9 / R13`，每码至少 24 帧背靠背真触发 + 1 早退帧），逐帧逐比特断言 Tier 1 的 **`APP / C2V / hard / rho / 128 个 PW / winner`** 与冻结 `p4_3b` **`0` 差异**；同时断言 **`conflicts = 0, raw_hazards = 0, init/handoff_conflicts = 0`**。
- **第二档（Tier 2 — `6-lane + 6-bank APP` + Tier 1 离线排程）**：
  1. 针对 Gross 行重 `= 6`，构建 `6-lane + 6-bank APP + 6-bank C2V` 周期与端口模型（目标 Gross 单行 1 拍取数），叠加 Tier 1 的离线映射与层间安全间隔优化；
  2. **必须显式兼容并回放表面码（`R9 / R13`，可选 `U9 / U13`）**：报告有效边利用率与**车道空置率**（如行重 4 在 6-lane 下空置率 `33.3%`），并显式校验 `6-bank APP` → `4-qubit handoff`（或按实际重设计的交接方式）的端口无冲突与 `tick+3 < init`；
  3. **如实评估硬件与整机代价**：与 Baseline、Tier 1 同表核算 `K=1` 和 `K=2` 下的 `II_e2e` 托底效应、以及 `XC7Z020-2CLG400I` 解析 LUT6 / FF / BRAM36 / DSP48E1 增量与 `6×6` 交叉开关布线风险评级。

### 5.2 统一量化输出要求

- **必测码点**：`gross`、`r9`、`r13`（可选加测 `u9`、`u13`）。
- **低噪与高噪平均延迟口径**：
  - `p=0.10`：直接沿用 `p4_3b` 冻结 `avg_iter` 与 `trigger_rate`（保证同口径对比）；
  - `p=0.03`：`gross` 可直接引用冻结 `943817, N=1,000,000` 的 `avg_iter=1.25533, trig=0.000432`；对于 `r9 / r13`，若 `p4_3b` 无现成 `p=0.03` 统计，允许用冻结整数 QBP 补跑一个小规模确定性统计（如 `seed=943817, N=50,000`，仅统计 `avg_iter` 与 `trigger_rate`，严禁改动黄金基准）或显式标注 `N/A (not in p4_3b)` 并给出 `L_qbp_avg` 敏感性公式。
- **所有指标必须同表对比 `Baseline vs. Tier 1 vs. Tier 2`**（各含 `K=1` 与 `K=2` 配对行）：
  1. `init`、`per_iter` 及拍数分解（基拍 / `bank_stalls` / `layer_drains` / `syndrome` / `lookup_beats`）、`transfer`、`L_qbp_worst`；
  2. `L_e2e_best`、`L_e2e_worst`、`L_e2e_avg(p=0.03)`、`L_e2e_avg(p=0.10)`；
  3. `II_gcd`、`II_e2e` 及瓶颈标记（`QBP` vs `GCD` 托底）；
  4. 车道平均利用率 / 空置率（Tier 2 表面码必须单列）；
  5. `conflicts`、`raw_hazards`、`bit_exact_mismatch`（Tier 1 必须全部为 `0`；Tier 2 须验证与冻结 `p4_3b` 语义等价、`0` 差异）；
  6. `XC7Z020-2CLG400I` 解析 `ΔLUT6`、`ΔFF`、`ΔBRAM36`、`ΔDSP48E1`、关键路径/布线风险说明、预计额外 RTL 工期（天）。

---

## 6. 交付物清单

1. [`docs/reviews/REBUTTAL_TASK_002C.md`](../reviews/REBUTTAL_TASK_002C.md) — Phase 1 工程推演与反驳备忘；
2. `results/p4_3c/P4_3C_QBP_SPEEDUP_REPORT.md` — 总结报告（含明确的 **Adopt / Defer / Reject** 建议及对 Phase 1 四问的闭环回应）；
3. `results/p4_3c/c1_qbp_speedup_compare.csv` — `Baseline vs. Tier 1 vs. Tier 2` 统一对比表；
4. `results/p4_3c/c2_budget_delta_7020.csv` — 面向 `XC7Z020-2CLG400I` 的资源增量、布线风险与工期估算；
5. `results/p4_3c/c3_tier1_schedule.json` — Tier 1 离线银行映射、层内行序与安全间隔表（如加测 Tier 2 可另存 `c4_tier2_schedule.json`）；
6. `results/p4_3c/p4_3c.log` + 一键复现入口 `bash experiments/p4_3c/run_p4_3c.sh`。

---

## 7. 止损与采纳门槛（严格服务 2027-03/04 截稿）

- **Tier 1 拟并入 `TASK-003` 的最低门槛（全部满足才建议采纳）**：
  1. 与冻结 `p4_3b` 逐帧 **`0` 比特差异**，`conflicts = 0, raw_hazards = 0, init/handoff_conflicts = 0`；
  2. `Gross` 的 `L_qbp_worst` 与 `II_e2e`（`K=1` 下）相对 `3,458` 下降 **`≥ 20%`**；
  3. 解析硬件增量 **`ΔLUT6 ≤ +500`、`ΔBRAM36 ≤ +1`、`ΔDSP48E1 = 0`**；
  4. RTL 控制仅增加离线静态表/简单起止偏移，无运行期动态仲裁，额外工期 **`≤ 0.5–1 天`**。
- **Tier 2 拟并入 `TASK-003` 的高门槛（任一未达即果断放弃，仅作论文讨论素材）**：
  1. 在 `K=1` 下 `L_e2e_avg(p=0.03)` 或（配合理 `K` 下）`II_e2e` 有显著净收益（不能仅凭“QBP 变快了但 `II_e2e` 被 `K=1` 锁死”）；
  2. `Gross` 整机总解析 `LUT6` 维持 **`≤ 55%`（约 `29,260 LUT6`）**，无明显 `6×6` 交叉开关 28nm 拥塞/时序红灯；
  3. 表面码兼容性干净（无双套前端代码维护负担），且额外 RTL 与验证工期 **`≤ 2 天`**。
- **严禁越权**：无论结果如何，Codex **不得自行修改 `TASK-003` 草案**；最终是否将 Tier 1 / Tier 2 并入 `TASK-003`，须由用户汇合 `agy` 与独立终审意见后拍板。

---

## 8. 冻结不变量提醒

- 在线路径保持 `allocations = 0, ge = 0`（不涉及在线消元或动态分配）；
- 严禁读取真值错误、逻辑类、码名或随机种子；
- 本单未涉及 Vivado，**严禁虚构或推定实测 $F_{\max}$、纳秒级延迟、实测 LUT/FF 或功耗**；一切资源数字须明确标注“解析估算”。
