# QLDPC / Surface Code / ORBGRAND-GCD 硬件译码器 SOTA 文献调研与对标矩阵

**调研人**：agy（首席研究架构师 / 文献调研员）  
**调研日期**：2026-12-18  
**服务目标**：`BP-GCD-HW`（面向低成本 FPGA XC7Z020 实板 + 中高端 UltraScale+ P&R 对比的会议论文）

---

## 1. 三条赛道 SOTA 文献全景梳理（2021–2026）

### 赛道一：FPGA QLDPC 译码器（BP-MS、BP-OSD、Relay-BP、GARI、Filtered-OSD）

这一赛道直接对应本项目的核心目标，近 3 年的主旋律是**“如何绕开或加速 BP-OSD 中的在线高斯消元（GE），让 BB 码（尤其 Gross `[[144,12,12]]`）跑进亚微秒/微秒级硬件实时窗口”**：

1. **Valls et al., *IEEE Access* 2021** — *"Syndrome-Based Min-Sum vs OSD-0 Decoders: FPGA Implementation and Analysis for Quantum LDPC Codes"*
   - **核心贡献**：最早把量子伴随式 Min-Sum（SB-MS）与简化 OSD-0 真正做到 Xilinx FPGA 硬件上并分析延时/资源权衡；在 30 轮 BP 上限下报出约 **~98 µs** 量级最坏核心延迟，证明了纯硬件实时实现完整高阶 OSD 的困难。
2. **Báscones, García-Herrero, & Valls, *EPJ Quantum Technology* 2025** — *"Exploring the FPGA and ASIC design space of belief propagation and ordered statistics decoders for quantum error correction codes"*
   - **核心贡献**：在探测器误差模型（DEM）下系统探索表面码（$d=3\text{--}21$）与双变量自行车码 BB（$d=6\text{--}24$）的并行 **BP + OSD** FPGA/ASIC 设计空间。
   - **关键实测事实（已核对原文）**：在旗舰级 **Xilinx VCU129** 上，并行 BP+OSD 的表面码上限为 **$d=9$**（200 MHz，最坏延迟 **134 µs**），而 **BB 码已成功容纳到 $d=12$（即 Gross `[[144,12,12]]` 码距规模！主频 244 MHz，最坏延迟 84 µs）**；真正跨不过去的是 $d>12$（如 BB $d=18/24$）的尺寸膨胀与在线高斯消元（GE）带来的巨大逻辑/面积开销。因此正确对比口径为：**以零在线 GE 将 Gross $d=12$ 塞进仅 53.2K LUT 的 28nm 入门级 XC7Z020 实板，并在 16nm UltraScale+ 上与同代在线 GE 方案对比面积与延迟**。
3. **Maurer et al. (IBM Quantum), arXiv:2510.21600 (2025)** — *"Real-time decoding of the gross code memory with FPGAs"*（硬件落地自 arXiv:2506.01779 Relay-BP）
   - **核心贡献**：在 FPGA 上面向 `[[144,12,12]]` **Gross BB 码**记忆实验实现了 **Relay-BP** 原型，迭代步长 **24 ns**、电路级噪声（$p < 3\times 10^{-3}$）下平均每轮低于 **1 µs**，通过低精度定点算术匹配浮点 LER，采用 1:1 图节点硬件布线映射（无 OSD 后处理）。
4. **Maan et al., arXiv:2510.14060 (*Nature Communications*, 2025) & arXiv:2605.01035 (2025–2026)** — *"Decoding Correlated Errors in Quantum LDPC Codes"* (GARI) & *"A Scalable FPGA Architecture for Real-Time Decoding of Quantum LDPC Codes Using GARI"*
   - **核心贡献**：通过图重连（GARI）拆解含 $Y$ 错误的四环消除错误平底，并在 **AMD VCU19P / VU29P** 上做出 3 核并行集成架构，主频 **274 MHz**，定点量化极其激进紧凑（**LLR 6-bit、C2V 8-bit、V2C 10-bit**），BB $d=12$ Gross 码平均每轮 **273–596 ns**；但代价是占用巨型旗舰 FPGA **~50%–52% LUT** 与单核 **~26% BRAM/URAM**。
5. **Wang et al., arXiv:2507.00254 (2025)** (*"Fully Parallelized BP Decoding for Quantum LDPC Codes Can Outperform BP-OSD"*) & **Maurya et al., arXiv:2511.21660 (2025)** (*"FPGA-tailored algorithms for real-time decoding of quantum LDPC codes"*)
   - **核心贡献**：前者探索全并行振荡感知 Chase 式 BP 后处理以超越 BP-OSD；后者针对 FPGA 设计 **Filtered-OSD** 与脉动阵列秩亏高斯消元器。二者共同印证：**学术界正全力寻找“高精度的无在线 GE 替代品”**。

---

### 赛道二：FPGA 表面码专用译码器（为什么不能只做表面码）

1. **Helios（Liyanage et al., Yale, arXiv:2301.08419, 2023–2024）**：VCU129 分布式 Union-Find，$d=21$ 平均 **11.5 ns/轮**，$d=51$ 为 **544 ns**，按每逻辑比特 ~2.1K LUT（$O(d^3)$）扩张。
2. **Micro Blossom（Wu et al., arXiv:2502.14787, 2025）**：AMD Versal **VMK180** 异构精确 MWPM，$d=9$ 平均 **367 ns**、$d=13$ @62 MHz 约 **0.8 µs**，$d=15$ 消耗约 **867K LUT**（~1.4K LUT/逻辑比特）。
3. **Collision Clustering（Riverlane, 2023–2024）**：**XCVU3P** 优化版 UF，881 比特表面码仅占 **4.5% LUT**、延迟 **810 ns**（12nm ASIC 240 ns）。
4. **LILLIPUT & Astrea / Astrea-G**：分别代表压缩查表（<7% LUT、~42 ns，小码距）与轻量局部暴力搜索 MWPM（$d=7\text{--}9$ 平均 ~450 ns）。

> **工程启示**：在表面码赛道，Union-Find / MWPM 类专用译码器在延迟上拥有压倒性优势（百纳秒甚至十几纳秒），**但它们依赖表面码特有的二维图匹配结构，完全无法用于非图状的高码率 QLDPC（如 Gross `[[144,12,12]]`）**。因此，本论文只有把 **Gross BB 等通用 CSS QLDPC 码** 纳入主战场，才能在审稿人面前站稳脚跟。

---

### 赛道三：硬件 ORBGRAND 与无在线消元 GCD / 预存 OSD

1. **Condo (2022)**：固定延迟 LUT 辅助 ORBGRAND 架构（$n=128$ 达 79.21 Gb/s、固定延迟 58.49 ns）。
2. **Abbas et al. (2022–2023)** & **Riaz et al. (ISSCC 2023 / 2025)**：ORBGRAND / List-GRAND / Step-GRAND VLSI 架构（40nm CMOS ~0.76 pJ/bit、40 ns @ $n \le 256$；3nm FinFET <30 ns）。
3. **Zheng & Ma (2024)**（经典 LC-GCD）、**Wang et al. (2025–2026)**（*BP-LCGCD for Surface Codes*；*WCNC 2026 & IEEE TCOMM 2026* 预存系统矩阵无 GE OSD）：
   - **关键定位空白**：老仓文献及上述工作主要停留在经典短码 VLSI 或量子软件算法验证（与理想结构复杂度估算），**尚缺乏面向量子 CSS 多固定基 GCD 的有限端口 BRAM 调度、波次流水解耦、全链路定点触发率闭环、以及真实 FPGA 上板（如 XC7Z020）综合实测的系统级工作**。

---

## 2. SOTA 跨论文定量对标矩阵

> **声明**：表中指标严格取自公开检索摘要/元数据；未在公开摘要中精确披露的具体综合数值标注为 `待精读原文核实`，后续对标前须下载原文 PDF 逐字核对，严禁推定或填补未观测数值。

| 论文 / 工作 | 年份 | 目标码族 | 噪声模型 | 核心算法 | 平台 / 器件 | 定点位宽 | 实测 / 报称延迟 | 实测 / 报称资源 | 对 `BP-GCD-HW` 的核心意义 |
|---|---|---|---|---|---|---|---|---|---|
| **Valls et al.** (*IEEE Access*) | 2021 | QLDPC | Code-Capacity / Phenom. | SB-MS vs OSD-0 | Xilinx FPGA | 硬件定点 | ~98 µs (30轮最坏核心) | 待精读原文核实 | 早期 FPGA BP+OSD-0 经典基准 |
| **Báscones et al.** (*EPJ QT*) | 2025 | Surface ($d=3\text{--}21$), BB ($d=6\text{--}24$) | DEM | 并行 BP + 在线 GE OSD | **VCU129** (200–244 MHz) / 45nm ASIC | 硬件定点 | Surface $d=9$: **134 µs**; BB $d=12$: **84 µs** | VCU129 容下 Surface $d=9$ 与 BB $d=12$（精确 LUT/BRAM 待精读原文核实） | **最强正面硬件对照**：证明在线 GE OSD 实现 $d=12$ 需百万级 VCU129（仍耗时 84 µs），凸显我们零在线 GE 塞入 XC7Z020 的极端压缩比 |
| **IBM Relay-BP FPGA** (`2510.21600`) | 2025 | **Gross `[[144,12,12]]`** | Circuit-level ($<3\times 10^{-3}$) | Relay-BP（无 OSD） | 中高端 FPGA | 缩减精度定点 | 24 ns/轮；<1 µs 平均/周期 | 1:1 图硬连线，待精读原文核实 | Gross 码纯消息传递硬件标杆 |
| **GARI FPGA** (`2510.14060` / `2605.01035`) | 2025–26 | **BB ($d=6,10,12$)** | Circuit-level DEM | GARI 图重连 + 3 核分层 NMS | **VCU19P / VU29P** (274 MHz) | **6b LLR / 8b C2V / 10b V2C** | 273–596 ns 平均/轮 | ~50%–52% LUT, ~26% BRAM/URAM/核 | 旗舰芯片吞吐标杆 + **定点 6/8/10b 重要参照** |
| **Filtered-OSD** (`2511.21660`) | 2025 | QLDPC | 通用 | Filtered-OSD / 脉动秩亏 GE | FPGA 导向 | — | 待精读原文核实 | 脉动阵列消元 | 说明单纯加速在线 GE 依然笨重 |
| **Helios** (`2301.08419`) | 2023–24 | Surface ($d\le 21..51$) | Phenom. (0.1%) | 分布式 Union-Find | **VCU129** | — | 11.5 ns ($d=21$) / 544 ns ($d=51$) | ~2.1K LUT/逻辑比特 ($O(d^3)$) | 表面码界定边界：极快但不适用 BB/QLDPC |
| **Micro Blossom** (`2502.14787`) | 2025 | Surface ($d\le 15$) | Circuit-level | 异构精确 MWPM | **VMK180** (62 MHz) | — | 367 ns ($d=9$) / 800 ns ($d=13$) | ~867K LUT ($d=15$) | 同上：不可用于高码率一般 CSS 码 |
| **Collision Clustering** (Riverlane) | 2023–24 | Surface (881 qubits) | Phenom. / Circuit | 优化 UF 碰撞合并 | **XCVU3P** / 12nm ASIC | — | 810 ns (FPGA) / 240 ns (ASIC) | 4.5% LUT (VU3P) | 低资源表面码 UF 参照 |
| **Condo / Abbas / Riaz** (ORBGRAND) | 2022–25 | 经典短码 ($n\le 256$) | AWGN | LUT 辅助固定延迟 ORBGRAND | FPGA / 40nm–3nm ASIC | — | 29.6–58.5 ns | ~0.76 pJ/bit (40nm) | 硬件猜测模板与无消元思路参照 |
| **Wang et al.** (BP-LCGCD / 预存 OSD) | 2025–26 | Surface / 经典短码 | Code-Capacity / AWGN | BP-LCGCD / 预存系统矩阵 OSD | 软件仿真 + 复杂度估计 | 浮点为主 | 无真实 FPGA 周期/板级实测 | 无 FPGA 原语实现 | 本项目算法上游，**本文填补其 FPGA 硬件落地空白** |

---

## 3. 推荐对标的 5 篇核心 SOTA 基线与论文差异化叙事

> **叙事纠偏原则（对齐 [`NOVELTY_AND_RIGOR_AUDIT.md`](NOVELTY_AND_RIGOR_AUDIT.md)）**：上游“预存多系统基 + 可靠度选基 + 局部约束消除在线 GE”算法框架已由 **PSM-OSD** (*IEEE TCOMM* 2026) 与 **BP-LCGCD** (*IEEE CL* 2026) 发表，物理序去冗余、4×8b 打包与 `J` 折叠属于成熟 FPGA 工程技巧，均**不得包装为论文核心创新**；同时 `TASK-001` WP4 已实证 4 态软判决在短迭代 `Gross` 上会因陷阱集过自信恶化 LER，因此**已正式回退锁定候选 B（硬 `PW` 首项胜）**，并将其作为消融卖点。

针对您“**AX7020 上板实测 + UltraScale+ P&R 评估**”的双轨策略，推荐锁定以下 5 类精确对标对象与三大创新支柱：

1. **硬件同赛道正面对比（证明“去掉在线 GE”的资源与面积压缩比）**：**Báscones et al. (EPJ QT 2025)** & **Valls et al. (IEEE Access 2021)**
   - **怎么比**：同样跑在 AMD/Xilinx FPGA 上，承认 Báscones et al. 在旗舰级 **VCU129**（百万+ LUT）上已跑通 Surface $d=9$（200 MHz, 134 µs）和 BB $d=12$（244 MHz, 84 µs），我们的赢面在于：**零在线 GE 塞进仅 53.2K LUT 的 28nm XC7Z020 实板跑通 Gross $d=12$，并在 16nm UltraScale+ 上与在线 GE 方案做同代面积/延迟（含 QBP 端到端）公平对比**。
2. **旗舰 QLDPC 码（Gross `[[144,12,12]]`）FPGA 对标**：**IBM Relay-BP (`2510.21600`)** & **GARI FPGA (`2510.14060` / `2605.01035`)**
   - **怎么比**：坦诚承认 Relay-BP/GARI 在 VCU19P/VU29P 这类超大型数据中心 FPGA 上用 1:1 图节点全展开硬连线达到百纳秒级极限速度；我们的定位是**“时间复用、极低资源占用的确定性多固定基折叠架构”**，在 `<50 kLUT` 超紧凑预算区间与 **Area-Delay / Footprint vs. LER** 帕累托前沿上占据完全不同的生态位，且一套参数化核心可切换 Surface 与 Gross。
3. **表面码专用译码器对照（回答审稿人“为什么不用 MWPM/UF”）**：**Helios / Micro Blossom / Collision Clustering**
   - **怎么比**：在论文 Related Work 和讨论中主动给出定量比较表，明确指出图匹配（MWPM/UF）依赖于表面码的 2D 局域边图结构、不适用于 `[[144,12,12]]` 这类高码率/权重-6 QLDPC 码，而 BP-GCD 是一套**面向通用 CSS 校验矩阵的统一参数化硬件通路**。
4. **同帧纠错性能（LER）软件黄金基准**：**动态 BP-LCOSD**、**BP-qOSD-7/10**、**BP-OSD-0**、以及 **同延迟预算纯分层 QBP（`T14/T11`，更新自旧 `T9/T11`）**
   - **怎么比**：固定同一信道样本与**同一套冻结的分层整数 QBP 前端**（`XZ_6_8_6`, `s10.5+3.3`, `256×14` ROM）。统一符号约定 **`Δ_pp = LER(方法) − LER(B128)`**。在 `Gross [[144,12,12]]` 独立复核点（`seed=943817, p=0.10, N=10,000`）上：**`BP-OSD-0` 为 `+1.60 pp`、旧等预算纯分层 QBP `T9/T11` 为 `+5.56 / +4.32 pp`（均显著劣于 `B128-u8.4`；Tier 1 + A1 后 `T14/T11` 待 `TASK-002D` 补齐）；`BP-qOSD-7`（`+0.28 pp`）与 `BP-qOSD-10`（`-0.11 pp`）未检出统计显著差异（CI 跨零，不等价于“持平”，TOST 待 `TASK-002D` 补齐）；动态 `BP-LCOSD` 为 `-1.19 pp`（显著优于 `B128`，坦诚披露）**。同时单列 `PW` vs. 软判决消融与分层 `direct` 权衡（`p=0.10`: `0 → 15` 帧，总错净降 `0.92 pp`）。
5. **同源方法学对标与论文核心主线（A5 / A7 收紧：触发率驱动的两级协同设计）**：**Wang et al. (PSM-OSD *TCOMM* 2026 & BP-LCGCD *IEEE CL* 2026)**；离线无冲突排程参考 **Marchand, Doré, Conde-Canencia, & Boutillon (SiPS 2009; JSPS 2011)** 与 **Tarable, Benedetto, & Montorsi (*IEEE TIT* 2004)**
   - **怎么比（A7 主线收紧）**：全文只讲一条紧密闭合、可逐环消融的核心主线——**“触发率驱动的两级协同设计”**：
     - **分层 QBP 降触发率（Gross 降幅 `37.7%–85.2%`，如实披露 `p=0.10` `direct` `0→15` 帧）→ 暴露后处理 GCD `3.9×` 吞吐冗余 → 折叠 GCD 至 `K=1`（`II_e2e` 零损失）→ Tier 1 离线静态排程 + A1 按触发条件化初始化/交接去掉 QBP 结构性空泡（使前后端接近 `1:1` 均衡，并将 `O` 参数化以支持深度流水换 $F_{\max}$）→ `APP/V2C +3` 保护位在同为 5 位小数下压住低噪触发率 `210×` 暴涨（`3,157 → 35 → 15`）以守住整条因果链**（注：`V2C` 省 2 块与 `APP` 扩 13 位增 2 块相抵，**BRAM36 净省为 0**）；
     - **实现细节降级（不作为主创新）**：`256×14` 分布式 ROM × 8（逐比特 0 误差替代 PWL，释放 60 DSP）、共享 `marginal`、`13-bit delay RAM`、共享 $T_0$、以及 $C(16,8)$ 零冲突证明（降为引理/脚注）；
   - **A5 单比特流口径锁定**：投稿版明确表述为 **“同一套参数化 RTL 生成器，每码一个比特流”**（不做单比特流运行时多码切换；动态加载逆映射与流 ROM 留作 B 档扩展）；
   - **双轨系统实证**：**28nm `XC7Z020-2CLG400I`（`-2` 工业级，53.2K LUT / 140 BRAM36）实板聚焦 `R9 + Gross`（余力加 `R13`）**，辅以同规模 **$72\times 144$ 在线 GE OOC 基线**与 16nm UltraScale+ P&R 同代对比。

---

## 4. 目标会议与时间窗口建议 + 噪声模型建议

基于当前时间（**2026 年 12 月中旬**）与用户确认的**投稿硬红线（2027 年 3–4 月）及实板型号（`XC7Z020-2CLG400I`）**：

| 优先级 | 会议 / 期刊方向 | 预计投稿窗口 | 适配度与范围控制建议 |
|---|---|---|---|
| **主冲刺窗口（硬红线）** | **FPL / ASAP / SiPS / IEEE TCAS-II** | **2027 年 3–4 月** | **最高优先级**：聚焦 `XC7Z020-2CLG400I`（`-2` 速级）`R9 + Gross` 实板（余力加 `R13`）、`K=1` + `256×14` ROM 瘦身、同前端 OSD/纯 BP 对照与 `72×144` 在线 GE OOC 综合基线；**本轮不重写 UltraScale+ 12-lane 双帧交织新 QBP 前端**。 |
| **同窗备选** | **IEEE QCE 2027** (Quantum Week) | 通常 **2027 年 4 月中下旬** | 量子工程匹配度极高，可与硬件会议/快报窗口统筹决策。 |
| **兜底备选** | **FPT 2027** / **ASP-DAC 2028** | 2027 年 6 月 / 7 月 | 仅作后续扩展或补充版本备选。 |

### 关于 Code-Capacity（理想综合征）噪声边界的建议
- **RTL 与上板完全锁定 Code-Capacity**：对于 FPL / FPT / ASP-DAC / QCE，只要在论文范围界定（Scope & Limitations）中**诚实写明为“单轮理想综合征 CSS 块译码，不直接宣称达到超导多轮容错实时周期”**，Code-Capacity 是完全合法且受认可的硬件建筑验证基准（尤其是对多固定基、无在线消元、BRAM 映射等结构创新而言）。
- **论文补充建议（零 RTL 成本）**：建议仅在论文讨论区增加约半页**软件/解析外推分析**，定量说明当扩展到 $d$ 轮含噪测量（Phenomenological DEM）时，校验矩阵尺寸 $(n, m)$、触发率及我们的合库 BRAM 深度会如何按比例缩放，从而提前堵住审稿人关于“多轮容错扩展性”的常规提问，而**完全不必修改 FPGA RTL 范围**。
