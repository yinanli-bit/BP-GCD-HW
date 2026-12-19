# Codex 硬契约任务单：`TASK-002D` — Pre-RTL 最终纯软件收口（A1–A7 + N1–N4）

> **派单人**：agy（首席研究架构师 / 验收官）  
> **执行人**：Codex（首席研发工程师）  
> **日期**：2026-12-19  
> **状态**：`Accepted — Final Pre-RTL Software Freeze Locked`（验收报告见 [`ACCEPTANCE_TASK_002D.md`](../reviews/ACCEPTANCE_TASK_002D.md)，新参数卡 [`d4_task003_card.json`](../../results/p4_3d/d4_task003_card.json) 已定稿入 `TASK-003`）

---

## 1. 任务元信息与背景约束

- **依据文档**：[`docs/PRE_RTL_RELEASE_REVIEW.md`](../PRE_RTL_RELEASE_REVIEW.md)（Claude 独立终审：Conditional GO，识别 4 项疏漏 `N1–N4` 与 7 项 A 档收口项 `A1–A7`；B 档全部留存 v2，不阻塞 2027-03/04 投稿）
- **冻结基线 tag**：`p4-3c-task002c-locked`（提交 `f61a925`；上游黄金重建基线 `p4-3b-task002b-pass` / `de9039b`）
- **目标实板器件**：`XC7Z020-2CLG400I`（28nm 工业级 **`-2` 速级**，53,200 LUT6 / 106,400 FF / 140 BRAM36 / 220 DSP48E1）
- **架构边界锁定（A5）**：本轮采用**“同一套参数化 RTL 生成器，每码一个比特流”**（不做单比特流运行时多码切换）。
- **前置检查**：开工前须运行 `sha256sum --check --quiet reference.sha256 results.sha256` 确认退出码 `0`。
- **环境说明（重要）**：`.venv/bin/python` 仅预装 `numpy`，**未安装** `scipy / pulp / ortools / z3 / cvxpy / ldpc / bposd / relay_bp / stim`；系统路径亦无 `glpsol / cbc / z3 / clingo / minisat`。**严禁擅自修改 `.venv/` 或 `requirements.lock`**；求解器与对照脚本须采用纯标准库 / `numpy` / C++ 自包含实现（或严格按 WP-D3 限时说明处理 Relay-BP）。

---

## 2. 文件修改边界（严格隔离锁）

- **允许新增 / 修改的白名单（仅限以下 3 个隔离目录）**：
  - `experiments/p4_3d/`（源码、参数化排程器 `schedule_opt.py`、一键入口 `run_p4_3d.sh`）
  - `results/p4_3d/`（紧凑 CSV、JSON、MD、日志 `p4_3d.log` 与主报告 `P4_3D_CLOSURE_REPORT.md`）
  - `build/p4_3d/`（编译二进制、中间排程、仿真轨迹与临时文件）
- **严禁修改的黑名单**：
  - `experiments/{gate_7020,p4_3,p4_3b,p4_3c}/`、`results/{gate_7020,p4_3,p4_3b,p4_3c}/`
  - `reference/`、`reference.sha256`、`results.sha256`、`requirements.lock`、`.venv/`
  - `codes/`、`model/`、`architecture/`、`verification/`、`CMakeLists.txt`
  - `AGENTS.md`、`DRAFT_CODEX_DESIGN.md`、`docs/`、`literature/`、`tests/acceptance/`
  - 只读老仓 `../BP_LCGCD_CProject`

---

## 3. 四个硬交付工作包（WP-D1 – WP-D4）

### WP-D1（A1，最高优先级）：按触发条件化初始化与交接（直接决定 QBP RTL 控制流）

在冻结 Tier 1（`results/p4_3c/c3_tier1_schedule.json`）基础上，不改变任何定点算术与结果语义，仅优化时序控制流：

1. **首次访问旁路（first-touch bypass，`init: 216 → 0`）**：
   - 第 1 轮的 `C2V_old` 恒为 `0`，直接旁路为 `0`，无需清零写回；
   - 码容量噪声下 `CH` 为每帧常数先验；由静态排程在 `edge_lookup` 流 ROM 中为每条车道增设 **`1-bit` `first_touch` 标记**（仅在第 1 轮该变量首次被访问时置 `1`），此时读取 `APP` 旁路为常数 `CH`（非首次访问仍按正常 `APP` RAM 读出）。
   - **特别核验**：必须证明“首轮同拍同变量不存在未写回就二次读取”或已由 `pad`/层序自然隔离，所有 `first_touch=0` 的读请求在物理 `APP/C2V` RAM 中满足严格 `RAW`（`last_write < read_issue`）与 `WAR`（`read_valid < write_issue`）。
2. **未触发（直接成功）帧跳过 APP 交接**：
   - 硬判已锁存于寄存器，直接满足综合征退出的帧跳过 `transfer`（Gross `38` 拍 / R9 `23` 拍 / R13 `45` 拍）的 `APP` 读出与 `marginal` 计算。
3. **共享 `marginal` 的 Z 窗口改为按触发条件执行**：
   - 取消 `init` 后，共享 `marginal` 不再常驻借用下一帧 `init` 窗口；改为**仅上一帧触发时**让下一帧 QBP 延迟启动约 `I + 3` 拍（核对精确周期数、末三拍 FIFO 并发读写无冲突、且下一帧首拍 `first_touch` 与上一帧 Z-marginal 共享 `soft` 单元 `0` 冲突）。
4. **验证与量化交付（`d1_a1_schedule.json`, `d1_a1_ports_e2e.csv`）**：
   - 在 `gross`、`r9`、`r13` 上完成**全部退出模板 × 三种帧序列**（连续触发、连续早退、触发/早退交替）的逐拍端口回放与物理 `(bank, addr)` 定点回放（含 24 帧真触发 + 1 早退帧）：强制断言 **`conflicts=0, raw_hazards=0, war_hazards=0, handoff_conflicts=0, soft_unit_conflicts=0, bit_exact_mismatch=0, allocations=0, ge=0`**。
   - 输出新 `L_qbp_worst`、`L_e2e_best`、`L_e2e_worst`、`L_e2e_avg(p=0.03, p=0.10)`、`II_e2e`（`K=1` 与 `K=2`）、以及上一帧触发导致的准确推迟拍数与 `R9/R13` 冷却拍数（重点核验 Claude 推算：Gross `K=1` `II_e2e ≈ 1,904`、`L_e2e_worst ≈ 4,505`、`L_e2e_avg(p=0.03) ≈ 394`、`L_e2e_avg(p=0.10) ≈ 1,653`）。
   - 核算 `edge_lookup` 加入 `4 × 1-bit` `first_touch` 后的新包宽（确认是否仍 `≤ 144b`、BRAM36 是否仍为 `2` 块）及解析 `ΔLUT6 / ΔFF / ΔBRAM36 / ΔDSP48E1`。

---

### WP-D2（A2）：排程器参数化 `O` 与最优性证书

1. **可复用参数化排程器 `experiments/p4_3d/schedule_opt.py`**：
   - 提供干净 CLI 接口：`--code {gross,r9,r13} --offset O [--a1]`，输出标准排程 JSON 并内置独立端口/RAW/WAR/first-touch 自检（日后 `TASK-003` Vivado 如需为 $F_{\max}$ 加流水增大 `O`，可直接调用此脚本重新生成排程）。
2. **`O ∈ [16, 22]` 联合扫描曲线（`d2_offset_sweep.csv`）**：
   - 对 `gross`、`r9`、`r13` 逐一扫描写回偏移 `O ∈ {16, 17, 18, 19, 20, 21, 22}`（在 Tier 1 + A1 下），记录：`per_iter(O)`、`lookup_beats`、`bank_stalls`、`layer_drains`、逐层 `gap_before`、`min_raw(O)`、`L_qbp_worst(O)`、`II_e2e(O, K=1/2)`、`conflicts=0, raw_hazards=0`。
   - 量化验证 Claude 预判：“Tier 1 之后多加 1 级流水是否仅多付末层排空 ~1 拍/轮，直到跨层余量耗尽？”
3. **最优性证书（`d2_optimality_cert.json`）**：
   - **`Gross`（`O=17`）**：给出严格数学下界证明（单行上下文 6 边/4 车道至少 2 拍 → `base_beats = 144×2 = 288`，末拍写回至综合征校验至少 `O + 1 + syn = 17 + 1 + 6` → `per_iter >= 288 + O + 6`，故 `311` 为给定约束下严格下界，`gap = 0` — 请核验 `O+syn` vs `O+1+syn` 精确定义并在报告中写清 0-indexed 拍号）。
   - **`R9 / R13`**：用自包含 C++ / Python 分支定界（Branch-and-Bound）或受限局部精确搜索（**每码限时 5 分钟防卡死**），在保持冻结 4 元组约束与 XZ 色层集合下，尽量证明最小 `bank_stalls` / `per_iter` 或给出严格 `[LB, UB]` 间隙证书（注明所用搜索策略与超时状态）。

---

### WP-D3（A3 + A4 + A6 + N2/N4）：论文数据、止损探索与基线收口

1. **A3 — 延迟分布 CDF 与轻量排队仿真（`d3_latency_cdf.csv`, `d3_queueing_rate.csv`）**：
   - 基于冻结整数模型（`seed = 943817`）按帧导出 `Gross`（`p ∈ {0.03, 0.05, 0.07, 0.10}`）、`R9`（`p ∈ {0.03, 0.10}`）、`R13`（`p ∈ {0.03, 0.10}`）的逐帧延迟样本分布，报告 `P50 / P90 / P99 / P99.9 / Max`（严格周期单位，附符号化 $f_{\text{clk}}$ 换算公式，不虚构 MHz）。
   - 用**周期性到达**与**泊松到达**做离散事件排队仿真（纳入 **A1 触发后推迟 `I+3` 拍**与 **帧边界 credit 放行控制（含 `R9 / R13` 在 `K=1` 下的冷却拍数）**），输出“到达间隔 / 吞吐率 vs. deadline 未达率（含 $\le 10^{-3}, 10^{-4}$ 可持续综合征速率阈值）”。
2. **A4 — `W=16` 空闲换精度 MFE（严格止损！`d3_a4_w16_mfe.csv`）**：
   - 在 `Gross K=1` 下测试 16 个预存基全跑（`W=16`、16 波 / 256 候选）对比现行 `W=8`（8 波 / 128 候选），数据通路宽度不变。
   - **严格先只在探索集 `seed = 82031` 跑**（`p = 0.10` 与 `p = 0.07`, 各 `N = 10,000`）：
     - **止损规则**：**仅当** `p = 0.10` 上 `LER(W=16) − LER(W=8) ≤ −0.30 pp` **且**配对 95% CI 上界 `< 0` 时，才在 `seed = 943817` 上复核；**否则立即记录阴性结果并放弃，不跑 `943817`、不改架构**。
   - 同步报告 `miss / hit_wrong / direct` 拆解与 `W=16` 对应的额外 `GCD` 拍数、`list` 深度与 `II_e2e` 影响。
3. **A6 + N2/N4 — 等延迟纯 QBP 重跑、严谨统计与 Relay-BP 限时调研**：
   - **N2（等延迟预算纯分层整数 QBP）**：针对 **Tier 1 + A1 新最坏延迟**（Gross `K=1` ≈ `4,505` 拍、`K=2` ≈ `3,618` 拍），重跑对应轮数（**`T14`** 与 **`T11`**，可附 `T15` 核对边界）的纯分层整数 QBP（`seed = 82031` 与 `943817`, `p ∈ {0.03, 0.05, 0.07, 0.10}`，样本量对齐 `b3_same_frontend_baselines.csv`）→ `d3_baselines_updated.csv`。
   - **N4（符号口径与 TOST）**：所有比较表严格使用 **`Δ_pp = LER(方法) − LER(B128)`** 符号约定；对 `B128` vs `BP-qOSD-7 / qOSD-10` 补充 **TOST 等价性检验**（预先固定边界 `±0.50 pp` 与 `±0.75 pp`，报告双单侧 $p$ 值及是否通过等价性），若未通过则严格表述为 **“未检出统计显著差异”**，严禁写“持平/等同”。
   - **Relay-BP 限时对照调研（30 分钟时间盒，`d3_relay_bp_check.md`）**：鉴于当前 `.venv` 无 `relay_bp / ldpc / bposd` 且不得修改 `.venv` 与 `requirements.lock`，请核查本地缓存/只读老仓是否已有相关实现，或仅做**严格 ≤ 30 分钟**的开源实现调研/独立轻量评估；若无现成轻量可用包，**明确记录边界、论文引用口径（Maurer et al. arXiv:2510.21600）与风险分析，严禁阻塞主任务**。

---

### WP-D4（N1 + N3）：新统一冻结参数卡与黄金轨迹钉死

1. **全新冻结参数卡 `results/p4_3d/d4_task003_card.json`**（正式替代已过期的 `b4_task003_card.json`）：
   - 统一涵盖 `gross`、`r9`、`r13` 三个码在 **Tier 1 + A1 + `K=1` 主攻（附 `K=2` 对照）** 下的全部冻结参数：`device = "XC7Z020-2CLG400I"`, `single_code_per_bitstream = true`, `QC_ENABLE = 0`, `DOA_REG = 1`, `O = 17`, `pad = 2`, `min_raw`, `init = 0`, `per_iter`, `transfer`, `a1_deferral_cycles`, `cooldown_K1`, `L_qbp_worst`, `L_gcd`, `II_gcd`, `L_e2e_worst`, `II_e2e`, `L_e2e_avg_p003/p010`, `edge_lookup_packet_bits`, `analytical_budget`, 以及 `d1_a1_schedule.json` 的 SHA-256。
2. **黄金轨迹重建与 SHA-256 钉死清单 `results/p4_3d/d4_golden_traces.json`**：
   - 明确写出从冻结 Git tag（`p4-3b-task002b-pass` / `de9039b`）一键重建 `gross / r9 / r13` 的 `*.integer_trace` 的精确命令；
   - 实测核验并锁定所有现有轨迹的期望 SHA-256（参考基线值：`gross` = `08978863e059f2c53ba0bcb46844e181576cad85f976024ba0b61be7af0650b8`、`r9` = `96acae753c667ff1760ae7dd7654d40eb85946647240428da680faeaeee9a6c6`、`r13` = `a777372a7e4daea4aa3a5c3e43ab46182c7febcf007277fee8224ac0eb148ad2`）。
3. **一键复现入口与主报告**：
   - `bash experiments/p4_3d/run_p4_3d.sh`（运行前后校验 `reference.sha256`、`results.sha256` 及 `p4_3 / p4_3b / p4_3c` 零改动）；
   - `results/p4_3d/p4_3d.log`、`results/p4_3d/P4_3D_CLOSURE_REPORT.md`（简洁汇总 `WP-D1..D4` 结果、关键表与是否满足进入 `TASK-003` 条件）。

---

## 4. 冻结不变量与红线

1. **禁止作弊与旁路**：全部 C++ 在线二进制继续链接 `-Wl,--wrap=binary_matrix_systematize,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=_Znwm,--wrap=_Znam`，严格断言 **`allocations = 0, ge = 0`**；译码核心严禁读取真值错误、逻辑类、码名或随机种子。
2. **严格分离种子**：`82031` 仅作探索/筛选（含 A4 止损），`943817` 仅作独立复核，严禁跨码或跨 `p` 合并样本量。
3. **禁止虚构硬件指标**：无 Vivado 综合/P&R 前，一切资源数字必须标明“解析估算”，一切速率/延迟以“时钟周期 + 符号化 $f_{\text{clk}}$”报告，严禁推定 $F_{\max}$、纳秒数或功耗。
4. **严禁越权**：不得修改 `TASK-003` 草案或任何 `docs/` 文件。
