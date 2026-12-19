# Codex 硬契约任务单草案：`TASK-003` — `XC7Z020-2CLG400I` 最小核心骨架 Vivado 摸底与 `72×144` 在线 GE OOC 基线

> **派单人**：agy（首席研究架构师 / 验收官）  
> **执行人**：Codex（首席研发工程师）  
> **日期**：2026-12-19  
> **状态**：**`Draft — Tier 1 Merged; Pending Git Tag & Claude Final Review（暂不派发给 Codex）`**

---

## 1. 任务元信息与冻结输入

- **冻结输入契约**：
  - 核心参数卡：[`results/p4_3b/b4_task003_card.json`](../../results/p4_3b/b4_task003_card.json)（已通过 [`ACCEPTANCE_TASK_002B.md`](../reviews/ACCEPTANCE_TASK_002B.md) 黑盒验收）
  - **Tier 1 前端静态排程表**：[`results/p4_3c/c3_tier1_schedule.json`](../../results/p4_3c/c3_tier1_schedule.json)（已通过 [`ACCEPTANCE_TASK_002C.md`](../reviews/ACCEPTANCE_TASK_002C.md) 黑盒验收并由用户拍板 **Adopt Tier 1 / Reject Tier 2**）
  - **目标实板器件**：**`xc7z020clg400-2`（`XC7Z020-2CLG400I`，工业级 `-2` 速级）**；主约束 **`100 MHz`（10.0 ns）与 `125 MHz`（8.0 ns）** 双频点（可另留 `-1` 速级参考脚本但不作准入门槛）。
  - **冻结架构参数**：`QC_ENABLE=0`、双轴并行、**`K=1` 主攻**（`generate` 保留 **`K=2`** 对照）、`P=S=8`、1 点/拍扫描、`j_fold=4`、`DOA_REG=1`（2 拍读延迟）、`u8.4` $\rho$、`PW` 首项胜 + 波次流式折叠 `W_anchor`；前端 `Layered-Check-Color-XZ_6_8_6`（**4-lane + Tier 1 静态 4 元组银行置换 & 连续跨层发射表**, `alpha=3/4`, 无阻尼, `Tmax=6`, 固定写回偏移 `O=17`, `pad=2`）、`CH/λ/C2V = s10.5`、`APP/V2C = s13.5`、`SWT = u13`、**8 份 `256×14` 分布式常量 ROM + 共享 `marginal`**、`handoff = 36×192b`（Gross）/ `21×192b`（R9）。
  - **参考周期（Tier 1 合并后）**：
    - **`Gross B128`**：`init=216`, `per_iter=311`（`288+0+17+6`）, `transfer=38`, `QBP=2,120` 拍（满轮, 较原 `3,458` 降 **`38.69%`**）；`K=1`: `GCD=2,601`, `II_gcd=1,776`, `L_e2e_worst=4,721`（快于原 `K=2` 的 `5,172`）, `II_e2e=2,120`（与 `K=1` GCD 近 `1:1`）, `L_e2e_avg(p=0.03)=645.53`, `L_e2e_avg(p=0.10)=1,890.85`；解析核预算 `23,148 LUT6 (43.5%) / 24,250 FF / 50.0 BRAM36 / 32 DSP48E1`（`K=2`: `GCD=1,714`, `L_e2e_worst=3,834`, `II_e2e=2,120`）。
    - **`R9 C64`**：`init=72`, `per_iter=116`（`80+13+17+6`）, `transfer=23`, `QBP=791` 拍（满轮）；`K=1`: `GCD=1,537`, `II_gcd=1,008`, `L_e2e_worst=2,328`, `II_e2e=1,008`（GCD 托底；背靠背连续触发需按 `217` 拍限速/冷却）。
- **投稿时间红线与范围裁剪（2027 年 3–4 月：FPL / ASAP / SiPS / IEEE TCAS-II）**：
  - **只做 4 个独立可综合切片 + Verilator 逐拍功能对拍 + Vivado Post-Implementation 实测报告**；
  - **本轮明确不做**：不重写 UltraScale+ 12-lane 双帧交织新 QBP 前端；不做完整整机顶层 AXI 联调比特流（实板联调留给 `TASK-004`，聚焦 **`R9 + Gross`**、余力加 `R13`）；不启用 `QC_ENABLE`。

---

## 2. 文件修改边界（待正式派发后生效）

- **允许新增 / 修改白名单**：
  - `rtl/skeleton/`（4 块切片的纯参数化 SystemVerilog / Verilog RTL 与 Verilator C++ Testbench）
  - `vivado/skeleton/`（Non-Project Tcl 一键脚本、XDC 约束、`VIVADO_BIN` 参数化入口）
  - `results/task_003/`（Post-Implementation 原始报告摘要 CSV、关键路径摘录、`TASK_003_VIVADO_REPORT.md`、日志）
  - `build/task_003/`（Verilator 二进制、Vivado checkpoint / log / tmp）
- **严禁修改黑名单**：`reference/`、`reference.sha256`、`results.sha256`、`results/{gate_7020,p4_3,p4_3b,p4_3c}/`、`experiments/{gate_7020,p4_3,p4_3b,p4_3c}/`、`codes/`、`model/`、`architecture/`、`verification/`、`docs/`、`literature/`、`tests/acceptance/`、`../BP_LCGCD_CProject`。
- **工具链说明**：WSL 中已就绪 **`/usr/local/bin/verilator`**（用于全自动零许可 RTL 逐比特对拍）；**Vivado 不在 WSL 默认 `PATH` 中**，脚本必须支持 `VIVADO_BIN=/path/to/vivado`（Windows/WSL 双路径兼容）并在缺少 Vivado 时干净完成 Verilator 回归且显式标注 `VIVADO_PENDING`，**严禁虚构任何综合/布线数值**。

---

## 3. 四块核心切片硬契约（WP-3.1 – WP-3.4）

### WP-3.1 切片 ①：参数化 GCD 后处理器骨架（`K=1` 主攻 & `K=2` 对照）
1. **功能与结构要求**：
   - 基于 `build/p4_3b/gross.integer_trace` 与 `r9.integer_trace`（及离线生成的 `G/T0/scan_mask/risk_mask/tails` `.mem/.hex` 初始化文件），实现完整 **`front / B / D / J / E / W`** 参数化数据通路；
   - 通过单一顶层参数 **`localparam int K = 1` / `generate`** 支持 **`K=1`（主攻，8 波）** 与 **`K=2`（延迟对照，4 波）**，必须显式包含 **`RAMB36E1 / RAMB18E1` `DOA_REG=1`（2 拍读延迟）**、**波次流式折叠 `W_anchor`**、`u8.4` $\rho$、`PW` 首项胜、`13-bit delay RAM` 与帧槽合库 `list`。
   - **禁止常量空载优化**：输入端须经真实寄存总线/接口驱动（`dont_touch` 或顶层 I/O/OOC 边界隔离，防止 Vivado 将整个 ROM/数据通路折叠删除）。
2. **验证与摸底输出**：
   - **Verilator 门**：`Gross`（`K=1` 与 `K=2`）及 `R9`（`K=1`）连续 24 帧背靠背真触发 + 强制锚点 `0/1/63`，**逐帧逐位对比 `gross.integer_trace` / `r9.integer_trace` 的 `128` 个 `PW`、赢家索引、144/81 位恢复向量（0 差异）**，并核验周期数与 `b1_k1_ports_e2e.csv` 完全一致；
   - **Vivado Post-Implementation（`xc7z020clg400-2`, `100 MHz` & `125 MHz`）**：报告 `K=1` 与 `K=2` 的真实 **LUT（拆出 Logic LUT 与 LUTRAM）、FF、RAMB36E1、RAMB18E1、DSP48E1、CARRY4、MUXF7/F8、Setup/Hold WNS/TNS、实测 $F_{\max}$ 与前 10 条关键路径**（重点标注 `D_transpose` / `G` 跨 BRAM 列布线与 `J` `j_fold=4` 反馈扇出）。

---

### WP-3.2 切片 ②：4-Lane 分层 QBP 前端切片（Tier 1 静态发射表 + `256×14` ROM + 共享 `marginal`）
1. **功能与结构要求**：
   - 实现完整 `XZ_6_8_6`（4-lane, `alpha=3/4`, 无阻尼, `Tmax=6`, `s10.5` `CH/λ/C2V`, `s13.5` `APP/V2C`, `u13` `SWT`, `u8.4` $\rho$）前端，严格载入 **`results/p4_3c/c3_tier1_schedule.json`** 定义的 Tier 1 静态表（**零运行期动态仲裁，拒绝 Tier 2 `6-lane`**）：
     - **编译期 4 元组 APP 银行置换**（`APP_addr = j // 4`；Gross 前/后 72 位分别采用两张 12 项周期表，见 `c3_tier1_schedule.json`）+ 私有 `C2V` 银行静态打包；
     - **连续无空泡跨层发射流**（Gross `288` 拍 / R9 `93` 拍，`lookup` 单调递增、`gap_before = 0`、固定写回偏移 `O=17` / `pad=2`、流水携带 `(row_id, axis, valid)`、末层固定 `17` 拍排空 + `6` 拍综合征校验）；
     - **交接与综合征逆映射**：复用 `4×4` APP 读开关做静态 4 路交接逆置换（每字 8-bit 选择、寄存对齐）送入 `192b × 36` 流式交接 FIFO，硬判/综合征连线在生成时按逆映射静态固定。
   - 实例化 **8 份 `256×14-bit` 分布式常量 ROM**（核实 Vivado 综合为纯 LUT6 + `MUXF7/F8` 组合/寄存 ROM，**0 DSP48E1**、0 可写 LUTRAM）；
   - 实现 **分时复用 `marginal`**（与 `QBP_commutation` 共用同一组 8 份 ROM 与 `soft` 算术单元，在交接窗口先算 X 后算 Z）+ **`192b × 36` 独立读写口流式交接 FIFO**（三块 72-bit `RAMB36E1`）。
2. **三项强制时序与边界核验**：
   - **核验 A（3 拍 `soft` 关键路径）**：实测 `256×14` ROM 地址高位截断判零（`d >= 256 ? 0 : ROM[d]`）+ `MUXF7/F8` + **24-bit Q14 差分进位链**在 `XC7Z020-2` 的 **100 MHz / 125 MHz** 下能否稳过 3 拍窗口（报告该路径精确逻辑级数与布线占比）；
   - **核验 B（交接 FIFO 末三拍并发读写）**：在 Verilator 中专门构造连续满载交接边界与下一帧 QBP 初始化重叠场景，实证**无需等待整帧写完即可流式读出，末三拍并发读写不同地址 0 冲突、0 丢数**；
   - **核验 C（Tier 1 连续跨层写后读边界与 GCD 背压）**：在 Verilator 中实证 `DOA_REG=1` 下 `Gross`（`min_read_after_write=3`）与 `R9`（`min_read_after_write=1`）连续发射 0 冲突、0 RAW/WAR，且 `R9` 在 `K=1` 下连续触发时可通过 `217` 拍冷却/背压保护单帧交接 FIFO 不溢出。
3. **验证与摸底输出**：
   - **Verilator 门**：`Gross`（`init=216, per_iter=311, L_qbp_worst=2,120`）与 `R9`（`init=72, per_iter=116, L_qbp_worst=791`）各执行 1 轮零综合征早退 + 24 帧真触发，逐帧逐比特对比 `gross.integer_trace` / `r9.integer_trace` 的最终 `APP`、`hard`、`rho (u8.4)`（0 差异）；
   - **Vivado Post-Implementation（`100 MHz` & `125 MHz`）**：报告真实资源（确认 **0 DSP** 或如实记录推断结果、核验 Tier 1 静态选择/控制增量是否保持低开销）、$F_{\max}$、关键路径与布线拥塞等级。

---

### WP-3.3 切片 ③：独立 PS7 + AXI-DMA 平台壳参考工程
1. **范围**：在 `xc7z020clg400-2` 上构建空载参考工程：**`Zynq-7000 PS7` + `AXI-DMA`（64-bit Simple Stream, 无 Scatter-Gather）+ `AXI-Lite` 控制/状态寄存器（16 个 32-bit 寄存器）+ 最小 loopback FIFO**（可选附 ILA 关闭版本）。
2. **输出**：Post-Implementation 的固定平台税（**LUT / FF / BRAM36 / BRAM18 / DSP / WNS**），与切片 ①+② 实测相加得到**`Gross K=1` 整机预测占用率与时序余量**（不含额外自研 DMA IP）。

---

### WP-3.4 切片 ④（防拒稿杀手锏）：极简 `72 × 144` 比特并行在线 GE 核 OOC 综合基线
1. **目的**：针对审稿人必问的“*在 `n=144` 码容量下是否真需要零在线 GE？*”，提供**同器件（`xc7z020clg400-2`）、同工艺、同工具链**的实测对比锚点（仅做 OOC 综合与实现，**不接全系统、不做完整 OSD**）。
2. **最小实现边界**：
   - 实现单轴 `72 × 144` GF(2) 行消元/主元选择核（比特并行按列/按行二选一明确文档化，输入来自 `Gross` 同规模 144 位可靠度排序后的列索引或直接加载 72 行×144 列矩阵），包含真实的**主元查找、列/行交换与 72 行 XOR 消元更新状态机**，确保与 `BP-OSD` 的真实 GE 复杂度一致（禁止用不可代表 GE 的空循环替代）。
3. **输出**：
   - **Verilator 门**：用随机 100 组满秩/秩亏（秩 66）`72 × 144` 矩阵验证消元输出与软件 GF(2) 参考 0 差异，实测单轴精确消元周期数（最坏与平均）；
   - **Vivado OOC Post-Implementation（`100 MHz` & `125 MHz`）**：真实 **LUT / FF / BRAM36 / DSP / $F_{\max}$ / 单轴及外推双轴总延迟（µs）**，形成论文正面对照表（并明确注明“不含信息位排序与 OSD 枚举”的保守对比口径）。

---

## 4. 准入 `TASK-004`（全系统联调与 `R9 + Gross` 实板）的量化判断线

| 检查项 | 通过线（Go `TASK-004`） | 预警 / 局部重流水线（不回退算法） |
|---|---|---|
| **功能正确性（Verilator）** | 切片 ①、②、④ 全部 0 差异，交接 FIFO 并发读写 0 冲突 | 任一差异直接修复后再跑 Vivado |
| **`Gross K=1` 预测整机 LUT**（①+②+③） | **`< 75%`（`< 39,900` LUT6）**（期望 `~26K–32K`） | 若超 `75%` 则定位热模块（如 `J_lanes`、`D_transpose` 或 `QBP` crossbar）定向裁剪 |
| **`Gross K=1` 预测整机 BRAM36**（①+②+③） | **`< 60%`（`< 84` 块）**（期望 `~52–60`） | 如超预期检查 ROM/FIFO 是否误推断为整块 BRAM36 |
| **`XC7Z020-2` 时序收敛** | 切片 ①+② **`WNS >= 0 @ 100 MHz`**（冲刺 `125 MHz`） | 若卡死 `100 MHz`，按实测前 5 条关键路径定向加 1 级流水并同步回放 `ports_p4_3b.py` |
| **切片 ④（`72×144` GE 基线）** | 真实 Post-P&R 资源与延迟报告落盘 | 若自身布线失败/超容，本身即为论文强证据（保留失败日志与综合报告） |

---

## 5. 预期交付清单（正式派发后置于 `results/task_003/`）
- `TASK_003_VIVADO_REPORT.md`（中文汇总报告：4 切片实测资源/时序大表、整机叠加预测、关键路径分析与是否需要微调流水级结论）
- `slice_summary.csv`（机读 Post-Implementation 全指标表）
- `critical_paths.txt`（各切片前 5–10 条最差路径原文摘录）
- `verilator_check.log` 与 `vivado_build.log`
