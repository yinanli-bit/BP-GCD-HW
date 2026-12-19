# Codex 硬契约任务单：`TASK-001` — XC7Z020（AX7020）1 天前置验证门

> **派单人**：agy（首席研究架构师 / 验收官）  
> **执行人**：Codex（首席研发工程师）  
> **日期**：2026-12-18  
> **状态**：`Accepted — Route B Locked Pending User P4-3 Authorization`（验收报告见 [`ACCEPTANCE_TASK_001.md`](../reviews/ACCEPTANCE_TASK_001.md)）

---

## 1. 任务元信息与用户拍板约束

- **关联拍板结论**：[XC7Z020_ARCH_DECISION_P4_2.md](../reviews/XC7Z020_ARCH_DECISION_P4_2.md)、[CODEX_REBUTTAL_P4_2.md](../reviews/CODEX_REBUTTAL_P4_2.md)、[SOTA_COMPARISON.md](../../literature/SOTA_COMPARISON.md)
- **已拍板科研与工程约束（不可违背）**：
  1. **架构路线**：采用 **候选 C（`CoDesign-7020-Soft`）+ 严格定量止损门控**，默认无条件保底 **候选 B（`Stream-7020-QLDPC`）**。
  2. **双轨评估策略**：**轨道 1** 为 Xilinx Zynq **AX7020（XC7Z020：53.2K LUT、106.4K FF、140 BRAM36、220 DSP48E1，目标 $F_{\max}$ 100–150 MHz）** 实板验证，主力码为 **`Gross [[144,12,12]]` + 经典表面码（`R9, U9, R13`，冲刺 `U13`）**；**轨道 2** 为中端 UltraScale+ Vivado Implementation P&R 横向对标（覆盖 `U13, U15, Gross`，对比 `K=2 / K=4`）。
  3. **目标会议窗口与噪声边界**：冲刺 **IEEE QCE 2027**（4 月中下旬），稳保 **FPT 2027 / ASP-DAC 2028**（跳过 FPL 2027）。硬件范围锁死 **Code-Capacity（理想综合征）**，不向 RTL 引入多轮 DEM。
- **前置检查**：开工前须运行 `bash verification/quick.sh` 与 `sha256sum --check --quiet reference.sha256 results.sha256` 确认现有基线退出码为 `0`。

---

## 2. 目标与非目标

- **核心目标**：用 ~1 天时间完成 **WP1–WP5** 五个隔离验证包，拿齐端口、BRAM36、LUT 预算、`Gross` 8-bit 完整 LER 曲线与离线软评分止损门数据，为正式锁定 P4-3 定点架构提供决定性依据。
- **明确非目标（Out of Scope）**：
  - 本任务**不写 RTL**，**不做 Vivado 综合**，**不虚构实测 $F_{\max}$ / 功耗**；
  - **不修改** P4-2 冻结架构参数 `architecture/default.json`、`model/stream.hpp`、`codes/certificates.json` 或任何既有 `results/*.csv`；
  - **不进入全链路 QBP 定点化**（仅按 WP3 要求测后处理 $\rho$ 入口位宽，并保留 BP 触发率/平均迭代数零变动监控）。

---

## 3. 文件修改边界（硬性权限锁）

- **允许新增 / 修改的文件白名单（仅限以下三个隔离目录）**：
  - `experiments/gate_7020/`（本任务所有新建 Python/C++ 源码、矩阵构造脚本、仿真与预算脚本、一键入口 `run_gate.sh`）
  - `results/gate_7020/`（本任务产出的紧凑 CSV、证据日志与中文总结报告 `GATE_7020_REPORT.md`）
  - `build/gate_7020/`（临时二进制、生成的 Gross 矩阵及分片缓存）
- **严禁修改的黑名单**：
  - `reference/`、`reference.sha256`、`results.sha256`、既有 `results/*.csv` 与 `results/migration/`
  - `codes/`、`model/`、`architecture/`、`verification/`、`experiments/{protocol.md,run.py,report.py,screen.txt,trial.cpp}`、`CMakeLists.txt`
  - `AGENTS.md`、`DRAFT_CODEX_DESIGN.md`、`docs/` 下所有现有文档、`literature/`
  - 老仓 `../BP_LCGCD_CProject`（**严格只读**，可参照其 `tools/hw_p2g/codes.py::gross` 算法生成 Gross 矩阵，但严禁向其写入任何字节）
- **编译复用提示**：`experiments/gate_7020/` 下的 C++ 工具可直接用 `g++ -O3 -std=c++17` 链接 `build/bin/libp3_192.a`、`build/bin/libp3_320.a`、`build/bin/libfront.a`（并 `-I reference/include -I reference`），**无需修改根目录 `CMakeLists.txt`**。
- **铁律提醒**：执行中如发现某项指标不可达或数据矛盾，**严禁擅自放宽验收门槛或修改冻结基线**，须在 `GATE_7020_REPORT.md` 如实标记 `FAIL / ROLLBACK / BLOCKED` 并附最小复现命令。

---

## 4. 冻结不变量契约

1. **禁止作弊与旁路**：核心译码/重编码路径严禁读取真值错误、正确逻辑类、码名、网格坐标或随机种子；在线路径严禁隐含动态内存分配或在线高斯消元（延续符号拦截或等价断言）。
2. **严格分离种子**：探索与筛选仅允许使用 **`seed = 82031`**，**严禁使用 `6501` 或 `943817` 调参**。
3. **跨点统计规则**：不同码点或不同 $p$ 点共享 `seed=82031` 前缀时，禁止合并分母做联合显著性检验；每点必须独立报告 Wilson 95% 区间（LER）与 Clopper–Pearson 等尾 97.5% 反演配对区间（Bonferroni 95% 覆盖，规则同 `experiments/run.py`）。
4. **量化监控红线**：任何定点模拟必须同步记录 **BP 触发率、平均迭代数、LER、`miss`、`hit_wrong`、相对基准的 `repair`/`new` 帧数、以及 $\rho$ 饱和与归零计数**。

---

## 5. 五个工作包（WP1–WP5）硬契约要求与通过/止损门槛

### WP1：解除硬编码纳入 `Gross [[144,12,12]]` + 合库 `G` 与合槽 `list` 逐拍端口仿真
1. **生成并认证 `Gross [[144,12,12]]` 矩阵**：
   - 在 `experiments/gate_7020/` 中生成 `build/gate_7020/matrices/gross/{hx,hz}.txt`（$n=144, k=12, d=12, m_x=m_z=72, r_x=r_z=66, f_x=f_z=78$，行重 6，列重 3），**强制校验其 SHA256 与老仓 P3 证书逐字节一致**：
     - `hx.txt`: `9165775604f7b52ecae8ec282f68bf70cf98131f664fff5c22e737f239ac382a`
     - `hz.txt`: `dd40e839fa3101e472a09081e0ad2a6b694db8b30c5b1b6f67366c9234a035e9`
   - 码档选择：表面码沿用 `C64`（`Design::Complement`, `U=64`）；`Gross` 使用 `B128`（`Design::Balanced`, `U=128`, `B128 2 16 8 128 12 128 0 1 1 0 0 8 0 0 1`，已原生内置于 `reference/src/multi_gcd.cpp`）。
2. **参数化调度与合库端口仿真**：
   - 在 `experiments/gate_7020/` 编写独立的 `schedule_7020.py` 与 `ports_7020.py`，彻底解除 `r=(n-1)//2` 与行重 $\le 4$ 硬编码，支持每轴独立的 $(n, m, r, f, U)$ 与冗余校验约束检查。
   - 覆盖实例：**`R9`, `U9`, `Gross (B128)`, `R13`, `U13`, `U15`**。
   - 覆盖配置：**AX7020 主线 `K=2, P=8, S=8`**（完整物理向量 `G` 沿深度合库至 `1024×36b` TDP BRAM36、`list` 两帧槽沿深度合至 `512×128b` SDP 银行、13-bit `delay` RAM），及 **UltraScale+ 对照 `K=4, P=8/16, S=8/16`**（含组内满额切波及 `t` 逆映射写回列表验证）。
   - **逐拍回放要求**：覆盖同组选满、波次切换、帧槽交替、参考为 `0 / 1 / 末项`、24 帧连续突发触发；同步校验每拍 128 位列表数据、PW 与赢家与 `reference` 轨迹逐项一致；同时完整列出 **QBP 边消息存储（Gross 864 边、U13 1,200 边）** 及 `mask/special/tails/AXI` 存储后的总 BRAM36 账本。
3. **WP1 硬性门槛**：
   - 任一 `G` 组超 2 读/拍、任一 `list` 银行超 `1R+1W`/拍、同址覆盖、代际标签错乱或输出与参考不一致 → **否决该排程**。
   - `R9, U9, Gross, R13` 的整机总 BRAM36（含 QBP）必须明显低于 **140 块**（期望 `Gross` 含 BP $\le 60$ 块）；`U13` 若接近或超过 140 块须明确标红。

---

### WP2：单点 vs 双点扫描 + `J` 折叠（1 / 2 / 4 项/拍）定量评估
1. 从真实 `F`、`G` 矩阵（`R9, U9, Gross, R13, U13, U15`）提取每拍自由列与 12 列重读请求，对比 **1 点/拍 vs 2 点/拍**，必须明确计入：预读队列深度、最坏停顿拍数、`S/D` 多输入归并及**“全部赢家落在同一路”的对抗性构造测试**、转置缓冲、`delay` RAM 宽度变化（13b → 26b SDP）、以及 `list` 并发。
2. 对比 `J` 阶段每拍累加 **`j_fold ∈ {1, 2, 4}` 项**（重点检验 `Gross B128` 在 $U=128$ 下 `J` 从 `494` 拍降至 `~206` 拍、`II` 从 `1976` 拍降至 `~824` 拍的收益、加法器增量，以及 `2T > lag` 安全不变量）。
3. **WP2 硬性门槛**：对抗性同路排序测试 100% 正确；给出清晰的推荐扫描宽度（1 点或 2 点）与 `j_fold` 档位依据。

---

### WP3：物理序风险累加 + `8-bit` vs `12-bit` $\rho$ 精度摸底（含 `Gross` 完整 LER 曲线）
1. **样本与测试点（使用探索集 `seed = 82031`）**：
   - **`Gross [[144,12,12]]`（`B128`）完整 LER 曲线**：$p \in \{0.05, 0.07, 0.085, 0.10, 0.12\}$，其中 **$p=0.07$ 与 $0.10$ 各测 `10,000` 帧**，其余点各测 **`5,000` 帧**；
   - **`U13` 与 `R13`（`C64`）**：$p \in \{0.07, 0.10, 0.12\}$，每点各测 **`5,000` 帧**。
2. **两层精确检验（保持浮点 QNMS BP 前端一致，隔离后处理 $\rho$ 入口一次量化误差）**：
   - **检验 A（风险顺序等价性）**：在相同量化 $\rho$ 输入下（风险累加保留 10 个整数位不饱和），对比 **定点原 `F` 槽序** vs **定点物理序**，要求全样本选出的 8 基及其次序 **0 差异**。
   - **检验 B（`8-bit` vs `12-bit` vs `FP64` $\rho$ 精度与 `Gross` LER 曲线）**：对比 **`u8.4`**（`[0, 15.9375]`, 步长 `0.0625`）、**`u8.3`**（`[0, 31.875]`, 步长 `0.125`）、**`u12.7`** 与 **`FP64`**（最近偶数舍入、越界饱和），在入口 $\rho$ 一次量化后贯穿风险、S/D、三位表、J、参考损失。每点必须记录：BP 触发率与平均迭代（校验不变）、`errors`、`LER`、`miss`、`hit_wrong`、相对 FP64 的 `repair`/`new` 与 95% 配对区间、以及 $\rho$ 饱和与归零计数。
3. **WP3 硬性门槛**：
   - 定点物理序与定点原序选基 **0 差异**；
   - **`8-bit` $\rho$ 通过条件**：在 `Gross` 完整 LER 曲线及 `U13`/`R13` 所有测试点上，相对 FP64 的 LER 点估计退化均 $\le +0.15\text{ pp}$ 且**无任何点出现统计显著退化**（95% 配对区间下界 $> 0$）。满足则确认 `8-bit` $\rho$ 过关（`4×8=32b ≤ 36b` TDP，省 4 块 BRAM36）；不满足则如实报告回退 `9–10 bit` 或 `12-bit` 的建议。

---

### WP4：候选 C 1 小时离线软评分 MFE（严格定量止损门）
1. **实验设置**：固定与基线完全相同的 128 候选列表（`U13`/`R13` 用 `C64`，`Gross` 用 `B128`），在 `seed = 82031` 下测 `Gross`、`U13`、`R13` 的 $p \in \{0.07, 0.10, 0.12\}$（其中 **`Gross` 与 `U13` 在 $p=0.10$ 测 `10,000` 帧**，其余测 **`5,000` 帧**）。
2. **同列表对比 4 种末级评分规则**：
   - `PW`（当前基线：`popcount(X | Z)`，首项胜）；
   - `Exact-4State-SWT`（精确四态联合软代价 $\sum_j [w_I + (w_X-w_I)x_j + (w_Z-w_I)z_j + (w_Y-w_X-w_Z+w_I)x_j z_j]$，分别测 **FP64** 与 **8-bit 定点系数**）；
   - `PW-TieBreak-SWT`（仅在 `PW` 严格相等时用四态软代价或边缘损失打破平局）；
   - `Marginal-Sum`（零额外系数的边缘损失之和 `loss_X + loss_Z`）。
3. **严格止损门（Go / 无条件回退候选 B）**：
   - 仅当 **同时满足以下全部 3 条** 时，方批准升级至候选 C（`CoDesign-7020-Soft`）：
     1. **显著纠错收益**：8-bit 量化软评分在 `Gross`（$p=0.10, N=10{,}000$）**或** `U13`（$p=0.10, N=10{,}000$）上相对 `PW` 达到**统计显著净改善**（配对 95% 区间上界 $< 0$），且 `hit_wrong` 相对降幅 $\ge 15\%$（或净 LER 降幅在 `U13` $\ge 0.20\text{ pp}$ / 在 `Gross` $\ge 0.50\text{ pp}$），同时其余全部测试点**无统计显著退化**；
     2. **AX7020 硬件增量封顶**：相对候选 B 的新增预算严格 $\le +4$ 块 BRAM36、$\le +3{,}000$ LUT（$\le 5.6\%$ 全片 LUT）、最坏 `II` 增幅 $\le 10\%$；
     3. **接口局部化**：不改动上游 `B/D/J` 引擎结构。
   - **任一条未满足 → 无条件自动回退到候选 B（`Stream-7020-QLDPC`）**，将对比数据存档作为论文消融依据。

---

### WP5：面向 AX7020（53.2K LUT 上限）的模块级 LUT / FF / BRAM36 / DSP48E1 粗估预算表
1. 面向 **`R9`, `U9`, `Gross [[144,12,12]]`, `R13`, `U13`**（按 WP1–WP4 实测收敛出的 `K=2, P=8, S=8` + 推荐 `j_fold` + 推荐 $\rho$ 位宽），按 Xilinx 7-Series 原语（LUT6 / `CARRY4` / `DSP48E1` / `RAMB36E1`）输出**自底向上模块级资源预算表**，必须逐项拆分：
   - ① QBP 前端（CNU min1/min2、`commutation_llr` LUT、VNU、综合征校验、边消息存储与路由）；
   - ② 边缘化器（4 点/拍或折叠 2 点/拍 `soft_add` LUT/ROM）；
   - ③ 物理序风险累加 + 16 选 8 排序 + 共享特解 $T_0$；
   - ④ `B`（投影 + `S` 12 级链）与 `D`（列存储/转置 + `D` 12 级链）；
   - ⑤ `J` 局部引擎（steer + 3-bit 表 + `j_fold` 加法树 + 8 组归约）；
   - ⑥ `E`（8 组重编码 + 参考损失）与末级 `W`（anchor + 8 路 PW + 输出，若 WP4 通过则单独列出软评分增量）；
   - ⑦ 控制 FSM + Zynq PS-PL AXI 接口（AXI-DMA / AXI-Lite）缓冲。
2. **硬性口径要求**：每项必须给出估算公式与 $\pm 25\%$ 工程不确定带，严禁把未综合估算写成实测综合值；凡总 LUT 估算超过 XC7Z020 **75%（39,900 LUT）** 的码型必须标黄/标红风险提示，并给出可执行裁剪选项（例如利用 220 个空闲 `DSP48E1` 分流部分加减/比较，或将边缘化从 4 点/拍折叠为 2 点/拍）。

---

## 6. 强制验收命令与交付证据清单

1. **必跑验证命令（均须退出码 0）**：
   - `bash verification/quick.sh`
   - `sha256sum --check --quiet reference.sha256 results.sha256`
   - `bash experiments/gate_7020/run_gate.sh`（一键重跑 WP1–WP5 全部校验与汇总）
2. **交付文件清单（全部置于 `results/gate_7020/`）**：
   - `GATE_7020_REPORT.md`（中文主报告：逐项给出 WP1–WP5 的 `PASS / FAIL / ROLLBACK` 结论、完整数据表、以及提交给用户和 agy 锁定 P4-3 的建议配置）
   - `wp1_ports_bram.csv`
   - `wp2_scan_jfold.csv`
   - `wp3_rho_quant.csv`
   - `wp4_soft_mfe.csv`
   - `wp5_lut_budget_7020.csv`
   - `gate.log`（完整终端日志与命令退出码证据）
3. **黑盒验收预告**：Codex 交付后，agy 将基于本任务单门槛进行独立复核，并把验收结论写入 `docs/reviews/ACCEPTANCE_TASK_001.md`。
