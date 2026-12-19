# Codex 硬契约任务单：`TASK-003` — `XC7Z020-2CLG400I` 骨架 Vivado 实测、①+② 合并实现与 `72×144` 在线 GE OOC 基线

> **派单人**：agy（首席研究架构师 / 验收官）  
> **执行人**：Codex（首席研发工程师）  
> **日期**：2026-12-20  
> **状态**：**`Ready-to-Dispatch（已定稿，待用户打标复盘后正式放行，暂不派发给 Codex）`**

---

## 1. 任务元信息与唯一冻结输入契约（N1 / N3 / A5）

- **唯一冻结输入（彻底替代已过期的 `results/p4_3b/b4_task003_card.json`，已通过 [`ACCEPTANCE_TASK_002D.md`](../reviews/ACCEPTANCE_TASK_002D.md) 黑盒验收）**：
  - **统一参数卡**：[`results/p4_3d/d4_task003_card.json`](../../results/p4_3d/d4_task003_card.json)（SHA-256: `b919e1432d6dda064d8afcb39af49e404a0bc2879a2140e9cfa22d75a96dd871`；**全部 Verilator 周期门一律以该卡为准**）
  - **A1 + Tier 1 前端排程表**：[`results/p4_3d/d1_a1_schedule.json`](../../results/p4_3d/d1_a1_schedule.json)（SHA-256: `f7d28b8110f0d5d30809b6b8a421e21fb0bb6d9453de71f38cf70ddcb0df11b1`）
  - **参数化 `O` 排程器**：[`experiments/p4_3d/schedule_opt.py`](../../experiments/p4_3d/schedule_opt.py)（加流水改 `O` 时必须用此工具重生成排程并重放前后端口）
  - **黄金轨迹钉死清单**：[`results/p4_3d/d4_golden_traces.json`](../../results/p4_3d/d4_golden_traces.json)（SHA-256: `2dfecc44b817da5732d0452da11d7abc4e6a8fa636e1a7cdcf84069accac00e1`）
- **黄金轨迹重建与期望 SHA-256（N3，因 `build/` 在 `.gitignore` 内）**：
  - 一键重建命令（校验冻结 tag `p4-3b-task002b-pass` / `de9039b` 源码，产物写入 `build/p4_3d/`）：**`bash experiments/p4_3d/rebuild_golden.sh`**
  - 主线 3 码期望 SHA-256：
    - `build/p4_3d/gross.integer_trace`: `08978863e059f2c53ba0bcb46844e181576cad85f976024ba0b61be7af0650b8`
    - `build/p4_3d/r9.integer_trace`: `96acae753c667ff1760ae7dd7654d40eb85946647240428da680faeaeee9a6c6`
    - `build/p4_3d/r13.integer_trace`: `a777372a7e4daea4aa3a5c3e43ab46182c7febcf007277fee8224ac0eb148ad2`
  - 历史对照 3 码期望 SHA-256（不属于 `d4_task003_card.json` 主线，仅供核验）：`u9` `5995c00de5fdbc027f6753bf8d911533a9cd9f7b39036bb5b544f67ccd3d1c6d` / `u13` `9f3c7dae403700be24229a9259e2bae922289445b8a2a78aa69d25e055cf7a2a` / `u15` `c67202a512e834d383e4ef807027e9efe362f7e187a301783eae1c72ba17766b`。
- **目标实板器件与口径锁定（A5）**：
  - **`xc7z020clg400-2`（`XC7Z020-2CLG400I`，工业级 `-2` 速级）**；主约束 **`100 MHz`（10.0 ns）与 `125 MHz`（8.0 ns）** 双频点（实测 `get_parts xc7z020clg400-2` 返回 `xc7z020clg400-2`；工具版本固定为 **`Vivado v2025.1 (64-bit)`**，`SW Build 6140274`, `IP Build 6138677`, `SharedData Build 6139179`，报告须核实工业级速度文件/结温条件）。
  - **单比特流单码（A5）与主线配置**：**“同一套参数化 RTL 生成器，每码一个比特流”**；首版 RTL 锁死 **`Tier 1 + A1 + 4-lane + K=1 + W=8 (128 候选) + 256×14 ROM + 共享 marginal + u8.4 + QC_ENABLE=0`**（`A4 W=16` 仅作论文消融旋钮，本轮不扩大 RTL 工期；不做单比特流运行时多码切换；不重写 UltraScale+ 12-lane 新前端）。
  - **冻结精确周期基准（源自 `d4_task003_card.json`，`O=17, pad=2, init=0`）**：
    - **`Gross B128`（主攻）**：`per_iter=311, transfer=38, L_qbp_worst=1,904, a1_deferral=39, cooldown_K1=0, post_trigger_hold=39, edge_lookup=86b (2 BRAM36), min_raw=3`；**`K=1`: `GCD=2,601, II_gcd=1,776, L_e2e_worst=4,505, II_e2e=1,943, L_e2e_avg(p=0.03)=391.55, L_e2e_avg(p=0.10)=1,643.90`**，解析预算 `23,376 LUT6 (43.9%) / 24,304 FF / 50.0 BRAM36 / 32 DSP`（`K=2`: `GCD=1,714, L_e2e_worst=3,618, II_e2e=1,943`）。
    - **`R9 C64`（主攻）**：`per_iter=116, transfer=23, L_qbp_worst=719, a1_deferral=24, cooldown_K1=265, post_trigger_hold=289, edge_lookup=77b (2 BRAM36), min_raw=1`；**`K=1`: `GCD=1,537, II_gcd=1,008, L_e2e_worst=2,256, II_e2e=1,008`**，解析预算 `21,334 LUT6 (40.1%) / 20,824 FF / 39.0 BRAM36 / 32 DSP`。
    - **`R13 C64`（余力冲刺）**：`per_iter=211, transfer=45, L_qbp_worst=1,311, a1_deferral=46, cooldown_K1=251, post_trigger_hold=297, edge_lookup=86b (2 BRAM36), min_raw=23`；**`K=1`: `GCD=2,492, II_gcd=1,608, L_e2e_worst=3,803, II_e2e=1,608`**，解析预算 `23,972 LUT6 (45.1%) / 25,500 FF / 54.0 BRAM36 / 32 DSP`。

---

## 2. 文件修改边界（待正式派发后生效）

- **允许新增 / 修改白名单**：
  - `rtl/skeleton/`（各切片与 WP-3.5 合并顶层的参数化 SystemVerilog / Verilog RTL、LFSR/MISR 包装器与 Verilator Testbench）
  - `vivado/skeleton/`（Non-Project Tcl 一键脚本、XDC 约束、`VIVADO_BIN` 参数化入口、xsim 综合后仿真脚本）
  - `results/task_003/`（Post-Implementation 原始报告摘要 CSV、全套强制报告摘录、`TASK_003_VIVADO_REPORT.md`、日志）
  - `build/task_003/`（Verilator / xsim 二进制、Vivado checkpoint / log / tmp）
- **严禁修改黑名单**：`reference/`、`reference.sha256`、`results.sha256`、`results/{gate_7020,p4_3,p4_3b,p4_3c,p4_3d}/`、`experiments/{gate_7020,p4_3,p4_3b,p4_3c,p4_3d}/`、`codes/`、`model/`、`architecture/`、`verification/`、`docs/`、`literature/`、`tests/acceptance/`、`../BP_LCGCD_CProject`。
- **已验证工具链与 WSL→Windows 调用契约**：
  - **Verilator**：`/usr/local/bin/verilator`（实测版本：`Verilator 5.047 devel rev v5.046-127-g9180eebdb`）；
  - **Vivado**：固定为 **`Vivado v2025.1 (64-bit)`**（`SW Build 6140274`, `IP Build 6138677`, `SharedData Build 6139179`），目标器件库已确认可用（`get_parts xc7z020clg400-2` 返回 `xc7z020clg400-2`）；
  - **WSL 调 Windows Vivado / xsim 约定**：**禁止在 WSL 中直接执行 `.bat`**；统一先将 RTL / Tcl / XDC / `.mem` 同步至 Windows 短路径中转目录（如 `/mnt/c/vivado_work/bp_gcd_hw`，对应 Tcl 路径 `C:/vivado_work/bp_gcd_hw`），再通过 `cmd.exe /c 'C:\Xilinx\2025.1\Vivado\bin\vivado.bat -mode batch -source ...'` 调用（`xsim.bat` / `xvlog.bat` / `xelab.bat` 同理）；批处理完成后将报告、日志与网表回拷至 WSL 仓库 `results/task_003/` 与 `build/task_003/`，避免 UNC 路径异常和跨文件系统 I/O 拖慢。**严禁虚构任何综合/布线数值**。

---

## 3. 五项硬契约工作包（WP-3.1 – WP-3.5）

### WP-3.1 切片 ①（**OOC 模式**）：参数化 GCD 后处理器骨架（`K=1` 主攻 & `K=2` 对照）
1. **结构要求**：基于 `gross.integer_trace` 与 `r9.integer_trace`（及离线 `.mem/.hex` 表），实现完整 `front / B / D / J / E / W` 数据通路；通过单一参数 `localparam int K = 1` / `generate` 切换 `K=1`（主攻，8 波）与 `K=2`（对照，4 波），显式包含 `DOA_REG=1`（2 拍读延迟）、波次流式折叠 `W_anchor`、`u8.4` $\rho$、`PW` 首项胜、`13-bit delay RAM` 与帧槽合库 `list`。
2. **验证与实现**：
   - **Verilator 门**：`Gross`（`K=1 / K=2`）与 `R9`（`K=1`）连续 24 帧背靠背真触发 + 强制锚点 `0/1/63`，逐位对比 `128` 个 `PW`、赢家索引、恢复向量（`0` 差异），核验周期与 `d4_task003_card.json` 一致；
   - **Vivado OOC Post-Implementation（`xc7z020clg400-2`, `100 / 125 MHz`）**：报告完整资源、时序、关键路径与推断核查（见 §4）。

---

### WP-3.2 切片 ②（**OOC 模式**）：4-Lane 分层 QBP 前端切片（**Tier 1 + A1 控制流** + `256×14` ROM + 共享 `marginal`）
1. **控制流与数据通路硬要求（按 A1 + Tier 1 一次性写对）**：
   - 严格载入 **`results/p4_3d/d1_a1_schedule.json`**（零运行期动态仲裁，拒绝 Tier 2 `6-lane`）：
     - **A1 首次访问旁路（`init = 0`）**：`edge_lookup` 流 ROM 每车道携带 `1-bit` `first_touch` 标记；第 1 轮 `C2V_old` 直接旁路为 `0`，`first_touch=1` 时 `APP` 旁路为常数先验 `CH`；
     - **A1 按触发条件化交接与 `marginal`**：直接成功退出帧跳过 `APP` 交接；共享 `marginal` 仅在上一帧触发时延迟下一帧启动（延迟拍数以 `d4_task003_card.json` 为准）；
     - **Tier 1 静态 4 元组置换与连续发射**：`APP_addr = j // 4` + 私有 `C2V` 银行打包、连续无空泡跨层发射、固定写回偏移 `O`（基准 `17`, `pad=2`）、流水携带 `(row_id, axis, valid)`、末层固定排空 + `6` 拍综合征校验；复用 `4×4` 读开关做静态 4 路交接逆置换（与 BRAM 2 拍读延迟严格同拍对齐），硬判/综合征连线生成期静态固定。
   - **帧边界放行规则（严禁帧中途停顿）**：**严禁使用全局 CE 冻结流水线，严禁在帧中途停顿**。触发帧完成后同时等待 Z-marginal 与后端信用，统一放行保持拍数 **`H = max(I + 3, II_gcd - L_qbp_worst)`**（**`Gross`: `39` [`39+0`]、`R9 K=1`: `289` [`24+265`]、`R13 K=1`: `297` [`46+251`]**），一律由**帧边界信用（credit）放行控制器**实现。
   - **ROM 与共享窗口**：8 份 `256×14-bit` 分布式常量 ROM（强制 `ROM_STYLE="distributed"`，**0 DSP48E1**、0 BRAM）+ 共享 `marginal` + `192b × 36` 独立读写口流式交接 FIFO（三块 72-bit `RAMB36E1`）。
2. **强制验证门**：
   - **Verilator 全模板覆盖**：`Gross` 与 `R9`（余力加 `R13`）必须覆盖**全部退出模板（`1..6` 轮）× 全部行型（1 拍行 / 2 拍行 / 拆拍）× 三种序列（连续触发、连续早退、交替）**，逐位对比 `APP / hard / u8.4 ρ`（`0` 差异）并核验 `DOA_REG=1` 下 `0` 冲突 / `0` RAW/WAR；
   - **3 拍 `soft` 关键路径 & 交接 FIFO 末三拍并发读写**：实测 `ROM + MUXF7/F8 + 24-bit Q14 进位链` 时序与连续满载交接边界 0 冲突。
   - **参数化 `O` 重生成条款**：若为满足 `100 / 125 MHz` 需要在 `soft / CNU / crossbar` 增加寄存器导致 `O` 增大，**必须调用 `experiments/p4_3d/schedule_opt.py --offset <新O>` 重新生成排程并完整重放 QBP 端口与后端端口**，严禁只重放旧排程。

---

### WP-3.3 切片 ③（**整片实现**）：独立 PS7 + AXI-DMA 平台壳参考工程
- 在 `xc7z020clg400-2` 上构建空载参考工程：`Zynq-7000 PS7` + `AXI-DMA`（64-bit Simple Stream, 无 SG）+ `AXI-Lite` 寄存器（16 × 32b）+ 最小 loopback FIFO（ILA 关闭）。报告 Post-Implementation 平台税（LUT / Slice / FF / BRAM36 / BRAM18 / DSP / WNS / `report_cdc`）。

---

### WP-3.4 切片 ④（**OOC 模式**）：极简 `72 × 144` 比特并行在线 GE 核基线
1. **明确架构与边界**：文档化具体结构（如列串行比特并行或脉动阵列）、主元查找与行交换 FSM、**秩亏（秩 66）处理**、实测最坏与平均周期数（不含排序与 OSD 枚举，保守下界）。
2. **验证与实现**：Verilator 验证 100 组满秩/秩-66 `72×144` 随机矩阵与软件 GF(2) 参考 `0` 差异；Vivado OOC Post-Implementation 报告真实资源、时序与外推双轴总延迟。
3. **预先登记的公平结论口径（防事后挑说法）**：若该 GE 核实测仅占 `5–10K LUT` 与数百拍，论文论点一律调整为“**确定性可重叠流水 + 无动态排序/枚举开销 + `B128` 较 `OSD-0` 低 `1.60 pp`（同前端 `Gross p=0.10`）**”，严禁夸大在线 GE 面积瓶颈。

---

### WP-3.5（**新增必做 — 整片 LFSR/MISR 包装实现**）：①+② 合并顶层（不含 PS）
- 将 **WP-3.1（`K=1`）** 与 **WP-3.2（Tier 1 + A1）** 例化在同一顶层（不含 PS），外包 **LFSR 激励 + MISR 输出签名压缩包装器**（适配 XC7Z020 CLG400 有限用户 I/O），跑完整 `synth_design` → `opt/place/route_design`！
- **核心意义**：分别 OOC 相加会低估超线性布线拥塞；**WP-3.5 的实测资源、拥塞与 WNS 才是准入 `TASK-004` 的硬判据**。

---

## 4. 强制 Vivado 约束、报告规范与止损线（Claude §3.2–3.3）

1. **I/O 实现模式明确锁定（禁止“或”表述）**：
   - 宽接口单切片 **WP-3.1 / WP-3.2 / WP-3.4** 统一采用 **OOC 模式**（`synth_design -mode out_of_context` + `HD.CLK_SRC`）；
   - 平台壳 **WP-3.3** 与合并顶层 **WP-3.5** 统一采用 **整片实现**（WP-3.5 配 LFSR + MISR 包装器，防止宽端口越界与常量折叠）。
   - **禁止大面积 `DONT_TOUCH`**：必须核对并汇报“综合后原语/单元数 vs. RTL 预期结构”，确认无异常折叠删除。
2. **器件、工具与时钟约束**：
   - 器件严格锁定 `xc7z020clg400-2`（实测可用，核实工业级速度文件/结温），工具版本固定 **`Vivado v2025.1 (64-bit)`**（`SW Build 6140274`, `IP Build 6138677`, `SharedData Build 6139179`），调用方式严格遵循 §2 的短路径中转 + `cmd.exe /c` 契约；
   - 显式施加 `set_clock_uncertainty`（模拟后续 PS FCLK 供钟抖动）；整片工程运行 `report_cdc`。
3. **$F_{\max}$ 口径与多策略离散度**：
   - **严禁使用 `1/(T - WNS)` 外推远离约束点的 $F_{\max}$！** 仅允许报告“在 X MHz 下 `WNS >= 0`”，或通过二分周期扫描找到最高通过频点；
   - 每个目标频点（`100 MHz` / `125 MHz`）至少跑 **2 套策略**（`Vivado Implementation Defaults` + `Performance_Explore`），报告离散区间。
4. **原语推断核查与综合后功能仿真**：
   - 逐项核查综合后网表属性：BRAM `DOA_REG=1`、写模式/冲突语义、`ROM_STYLE="distributed"`（确认 `0 BRAM / 0 DSP`）、DSP48E1 `A/B/M/P` 寄存器启用；任一不符直接判周期模型失配并修复；
   - 至少对 **WP-3.2（及 WP-3.5 若工具就绪）** 执行一次 **综合后功能仿真（`xsim`）**，核实与 Verilator / 黄金轨迹 `0` 差异。
5. **强制全套 Vivado 报告清单**（落盘至 `results/task_003/`）：
   - `report_utilization -hierarchical`（**必须含 Slice、LUT、LUTRAM、SRL、FF、BRAM36/18、DSP、控制集**）
   - `report_control_sets`、`report_high_fanout_nets`、`report_design_analysis -congestion -complexity -timing`
   - `report_methodology`、`report_drc`、`report_cdc`（整片工程）、前 **10** 条关键路径原文摘录
   - 若汇报功耗且使用 vectorless 估算，必须显式标注 **`vectorless estimate`**。
6. **准入 `TASK-004` 判断线与止损时间盒（倒排 2027-03/04 投稿）**：
   - **Go `TASK-004`**：Verilator + `xsim` 0 差异；**WP-3.5 + WP-3.3 预测整机 `LUT < 75%`（`< 39,900`）且 `Slice < 85%`、`BRAM36 < 60%`（`< 84`）**；`WNS >= 0 @ 100 MHz`（冲刺 `125 MHz`）。
   - **Vivado 环境止损**：本地 `Vivado v2025.1` 与 `xc7z020clg400-2` 器件库已验证可用（预期不再出现 `VIVADO_PENDING`）；若因许可证、异常崩溃或中转目录问题连续阻塞批处理 **超过 3 个工作日**，立即升级由用户拍板。
   - **时序止损**：`100 MHz` 下 `WNS < 0` 最多允许 **2 轮**定向加流水（每轮必经 `schedule_opt.py --offset <新O>` 重生成排程）；仍不收敛则冻结实际可达频点写论文，不再追高。
   - **资源止损**：若 WP-3.5 + WP-3.3 `LUT > 75%` 或 `Slice > 85%`，先砍 `K=2` 对照的 RTL 实现（仅保留解析数据），不回退算法。

---

## 5. 预期交付清单（正式派发后置于 `results/task_003/`）

- `TASK_003_VIVADO_REPORT.md`（中文汇总：5 项工作包实测表、WP-3.5 合并结果 + WP-3.3 叠加预测、推断核查、`xsim` 结论、GE 基线公平口径与是否微调流水结论）
- `slice_summary.csv`（机读 Post-Implementation 全指标表，含 2 套策略离散度）
- `critical_paths.txt`、`vivado_reports/`（§4.5 强制报告原文）、`verilator_check.log`、`xsim_check.log`、`vivado_build.log`
