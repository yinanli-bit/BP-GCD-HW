# XC7Z020 架构方案原创性查新与合理性压力预审报告（`NOVELTY_AND_RIGOR_AUDIT`）

**审查角色**：严苛顶级硬件 / 量子纠错会议审稿人（FPL / FCCM / DAC / QCE）+ 专利查新审查员  
**审查日期**：2026-12-18  
**审查依据（只读核对）**：  
- [XC7Z020_ARCH_DECISION_P4_2.md](../docs/reviews/XC7Z020_ARCH_DECISION_P4_2.md)  
- [INIT_ARCH_AUDIT_P4_2.md](../docs/reviews/INIT_ARCH_AUDIT_P4_2.md)  
- [CODEX_REBUTTAL_P4_2.md](../docs/reviews/CODEX_REBUTTAL_P4_2.md)  
- [SOTA_COMPARISON.md](SOTA_COMPARISON.md)  
- 公开学术文献交叉检索（IEEE Xplore / EPJ Quantum Technology / Nature / Nature Communications / arXiv，覆盖 2021–2026）

---

## 审查总评（去滤镜核心结论）

> **一句话残酷判定**：  
> 当前方案的**核心算法骨架**（预存多组固定系统基 + 可靠度选基 + 局部约束消除在线高斯消元）在经典编码界与量子表面码界**已经直接撞车**，绝不可在论文或专利中宣称“算法首创”；合库 BRAM36、8-bit 对齐 36-bit 位宽、`J` 4 项/拍折叠均属于**成熟 FPGA 工程复用**，单拎出来毫无顶会创新增量。  
> **真正具有差异化发表价值的立足点只有一条**：**面向量子 CSS QLDPC（尤其是 Gross `[[144,12,12]]` + 表面码双码族）的完整 GE-Free 确定性微架构设计（共享 $T_0$ + 窄记录 `13-bit delay RAM` 解耦宽列多波次生命周期 + 穷举验证的无冲突合库多基调度 + 两级定点触发率闭环），并在仅 53.2K LUT / 140 BRAM36 的 28nm 入门级 XC7Z020 上完成包含 QBP 前端的整机实板验证。**

### 【前置高危勘误警示】必须立即纠正对 Báscones et al. (2025) 的误读
在核查 [SOTA_COMPARISON.md](SOTA_COMPARISON.md) 第 19 行与第 56 行时，查新发现一处**直接影响论文审稿信誉的事实错误**（注：本报告仅记录勘误，不修改原文档）：
- **原文档误述**：声称 *“即使使用旗舰级 Xilinx VCU129（200 MHz），完整并行 BP+OSD 单片也仅能容纳到表面码 $d=9$”*。
- **公开原文核实**：**Báscones, García-Herrero, & Valls (*EPJ Quantum Technology*, 2025)** 原文摘要明确写明：在 VCU129 上，表面码可容纳到 **$d=9$**（200 MHz，最坏延迟 134 µs），而**双变量自行车码（BB 码）已容纳到 $d=12$（即 Gross `[[144,12,12]]` 码距规模！主频 244 MHz，最坏延迟 84 µs）**；真正跨不过去的是 $d > 12$（如 BB $d=18/24$）与 ASIC 单芯片面积膨胀。
- **审稿后果**：若在论文中继续宣称“VCU129 跑 BP+OSD 放不下 Gross $d=12$”，审稿人（极大概率正是 Valls / Báscones 课题组或熟读该文的小同行）会直接判为 **Factually Wrong / Misrepresentation of Prior Art**，一票拒稿。正确的对比话术必须改为：**“Báscones et al. (2025) 需要百万级逻辑单元的 16nm VCU129 才能容纳 $d=12$ BB 码的在线 GE BP+OSD（且仍耗 84 µs），而我们通过完全消除在线 GE 与确定性合库流式架构，把 `[[144,12,12]]` 压缩塞进了仅 53.2K LUT 的 28nm 入门级 XC7Z020。”**

---

## 第一部分：跨三社区（A / B / C）查新文献索引与定位图谱

> **核验纪律声明**：以下每条文献均经公开检索核实精确标题、作者、年份及刊物/arXiv 编号；未下载全文 PDF 逐表核对的具体硬件数值（如某篇论文的精确 LUT/BRAM 数量）一律标注 `待精读原文核实`，绝不推定或补全未观测数值。

### 社区 A：QLDPC / 表面码硬件译码器与无在线 GE 新算法
1. **Valls, García-Herrero, Raveendran, & Vasić**, *"Syndrome-Based Min-Sum vs. OSD-0 Decoders: FPGA Implementation and Analysis for Quantum LDPC Codes"*, *IEEE Access*, 2021.
   - **定位**：最早将伴随式 Min-Sum 与 OSD-0 真正落到 Xilinx FPGA 的经典基准（~98 µs 最坏核心延迟；精确 LUT/BRAM 表 `待精读原文核实`）。
2. **Báscones, García-Herrero, & Valls**, *"Exploring the FPGA and ASIC design space of belief propagation and ordered statistics decoders for quantum error correction codes"*, *EPJ Quantum Technology*, Vol. 12, `s40507-025-00446-y`, 2025.
   - **定位**：**同赛道最强正面竞争者之一**。DEM 下实测并行 BP+OSD：VCU129 上 Surface $d=9$（200 MHz, 134 µs）、BB $d=12$（244 MHz, 84 µs），45nm ASIC（延迟降 ~31%，$d>12$ 面积爆炸）；精确 LUT/BRAM/FF 分项表 `待精读原文核实`。
3. **Maurer, Bühler, Kröner, Haverkamp, Müller, Vandeth, & Johnson (IBM Quantum)**, *"Real-time decoding of the gross code memory with FPGAs"*, `arXiv:2510.21600`, 2025（算法源自 **Müller et al.**, *"Improved belief propagation is sufficient for real-time decoding of quantum memory"*, `arXiv:2506.01779`, 2025, Relay-BP）.
   - **定位**：**Gross `[[144,12,12]]` 实时 FPGA 标杆**。24 ns/轮迭代，电路级噪声下平均每轮 <1 µs，低精度定点匹配浮点；精确 FPGA 型号与 LUT/BRAM 消耗 `待精读原文核实`。
4. **Maan, Báscones, Savin, & García-Herrero**, *"Decoding Correlated Errors in Quantum LDPC Codes"* (GARI), `arXiv:2510.14060` (*Nature Communications*, 2025)；以及硬件实现篇 **Báscones, Maan, Savin, & García-Herrero**, *"A Scalable FPGA Architecture for Real-Time Decoding of Quantum LDPC Codes Using GARI"*, `arXiv:2605.01035`, 2026.
   - **定位**：**Gross `[[144,12,12]]` 无 OSD 硬件最强竞争者**。VCU19P 上 3 核集成，596 ns/轮（相关报道及扩展配置覆盖 273–596 ns，主频 ~274 MHz、6b LLR / 8b C2V / 10b V2C、~50%–52% LUT 等细节 `待精读 arXiv:2605.01035 原文逐表核实`）。
5. **Maurya, Maurer, Bühler, Vandeth, & Beverland**, *"FPGA-tailored algorithms for real-time decoding of quantum LDPC codes"*, `arXiv:2511.21660`, 2025.
   - **定位**：系统比较 FPGA 上的 Relay-BP、**Filtered-OSD**（脉动阵列解秩亏线性系统、避免显式求逆）与广义 UF 聚类；结论偏向无 OSD 消息传递在可扩展性上占优。
6. **Hillmann, Berent, Quintavalle, Eisert, Wille, & Roffe**, *"Localized statistics decoding for quantum low-density parity-check codes"*, `arXiv:2406.18655` / *Nature Communications*, Vol. 16, 8214, 2025.
   - **定位**：LSD 用局部子图并行“on-the-fly elimination”替代全局 GE，是后处理并行化的强力竞争算法。
7. **Rabeti & Mahdavifar**, *"Multiple-Bases Belief Propagation List Decoding for Quantum LDPC Codes"*, `arXiv:2605.14170`, 2026.
   - **定位**：**算法思想高危近亲**。将经典多基 BP（MBBP）迁入 QLDPC（含 BB 码），并行多套冗余基 + **Frequency-Weighted Scoring (FWS)** 选优，无超级线性 GE 后处理。
8. **Kung, Kuo, & Lai**, *"Efficient Approximate Degenerate Ordered Statistics Decoding for Quantum Codes via Reliable Subset Reduction"*, `arXiv:2412.21118`, 2024（ADOSD）；以及 **Shang**, *"Logical-Space Theory of Ordered-Statistics Decoding for Quantum LDPC Codes"*, `arXiv:2610.24503`, 2026.
   - **定位**：前者利用 BP 硬/软信息做可靠子集缩减并处理简并；后者直接把 OSD 候选列表映射到 rank-$k$ 逻辑签名空间，形式化拆解覆盖缺失（`miss`）与误选（`hit_wrong`）。
9. **表面码专用参照**：**Liyanage et al.** (Helios, `arXiv:2301.08419`), **Wu et al.** (Micro Blossom, `arXiv:2502.14787`), **Riverlane** (Collision Clustering)；以及 **Bravyi et al.** (*Nature* 627, 778–782, 2024, `arXiv:2308.07915`, Gross `[[144,12,12]]` 原文)。

### 社区 B：经典 GRAND / ORBGRAND / GCD / 预存矩阵 OSD / AED 硬件与算法
1. **Wang, Wang, Zheng, Song, & Ma**, *"Gaussian-Elimination-Free Ordered Statistics Decoding via Pre-Stored Systematic Matrices"*, *IEEE Transactions on Communications*, 2026（含 IEEE WCNC 前期发表）.
   - **定位**：**头号核心撞车文献（PSM-OSD / LC-PSM-OSD）**。完整提出“离线预存多套系统生成矩阵 $G_1..G_M$ + 可靠度求和选基策略（sum-reliability）+ 局部约束剪枝（LC-PSM-OSD）以彻底消除在线 GE 硬件瓶颈”。
2. **Wang, Liang, Li, Song, & Ma**, *"BP-LCGCD: A Gaussian-Elimination-Free and High-Performance Decoder for Surface Codes"*, *IEEE Communications Letters*, Vol. 30, pp. 782–786, 2026.
   - **定位**：**本项目的直接算法上游/撞车姐妹篇**。已将“BP + 预存基 LC-GCD”用于量子表面码（及多 $\alpha$ 搜索 BP-LCGCD$+\alpha$），明确主打“无在线 GE”；但止步于软件仿真与复杂度讨论，**未覆盖 Gross BB 码，也未做 FPGA 微架构与实板验证**（细节 `待精读原文核实`）。
3. **GCD 理论基石**：**Ma**, *"Guessing What, Noise or Codeword?"*, `arXiv:2401.16804`, 2024；**Zheng & Ma**, *"Locally constrained guessing codeword decoding of short block codes"*, *IEEE ITW*, 2024；**Wang, Liang, Yuan, Duffy, Médard, & Ma**, *"Guessing Decoding of Short Blocklength Codes"*, `arXiv:2511.12108`, 2025.
4. **ORBGRAND / List-GRAND 硬件架构标杆**：
   - **Condo et al.**, *"A Fixed Latency ORBGRAND Decoder Architecture With LUT-Aided Error-Pattern Scheduling"*, *IEEE TCAS-I*, 69(5): 2203–2211, 2022（固定延迟 + LUT 辅助候选调度，58.49 ns @ $n=128$）。
   - **Abbas, Tonnellier, Ercan, Jalaleddine, & Gross**, *"High-Throughput and Energy-Efficient VLSI Architecture for Ordered Reliability Bits GRAND"*, *IEEE TVLSI*, 2022；**Abbas, Jalaleddine, & Gross**, *"List-GRAND: A Practical Way to Achieve Maximum Likelihood Decoding"*, *IEEE TVLSI*, 31(1): 43–54, 2023（软列表选优实现 ML）。
   - **Riaz et al.**, *"A Sub-0.8pJ/b 16.3Gbps/mm² Universal Soft-Detection Decoder Using ORBGRAND in 40nm CMOS"*, *IEEE ISSCC*, 2023.
5. **多基/自同构路由化简**：**Li, Zhou, Seah, Jalaleddine, & Gross**, *"An Area-Efficient Routing Solution for Automorphism Ensemble Decoding of Polar Codes"*, *IEEE TCOMM*, 2026（用最小 K 并覆盖缩减多置换路由网络 2.9×）；以及经典 **Hehn et al.** MBBP 系列工作。

### 社区 C：FPGA 存储映射、7-Series 原语与量化 BP 工程
1. **AMD/Xilinx 7-Series 官方原语约束**：`DS190`（XC7Z020: 53,200 LUT, 106,400 FF, 140 BRAM36, 220 DSP48E1）、`UG473`（RAMB36E1 TDP 最宽 36b / 深 1024，SDP 最宽 72b / 深 512；RAMB18E1 减半）、`UG474`（仅 SLICEM 支持分布式 LUTRAM，CARRY4 进位链）。
2. **经典 QC-LDPC / 编码硬件工程**：多银行无冲突交织存储、子字打包（Sub-word Packing）、深度合库与时间复用折叠（VLSI Folding）均为通道译码 FPGA 标配技术。
3. **量子定点基准参照**：GARI (`arXiv:2605.01035`) 已实现 6-bit LLR / 8-bit C2V；Relay-BP (`arXiv:2510.21600`) 已实现低精度定点无损匹配浮点。

---

## 第二部分：逐项原创性拆解表（回答核心问题 1）

下表将当前 `Stream-7020-QLDPC / CoDesign-7020-Soft` 方案的 6 大设计要素逐一拆解。**凡被标为 `[已有经典技巧复用]` 的条目，在论文中必须作为“工程落地与硬件适配手段”陈述，严禁包装成核心学术贡献。**

| # | 核心设计要素 | 判定分级 | 最接近的 Prior Art | 经典域既有做法 vs. QLDPC 域新挑战 | 审稿人可能的否定话术 & 正确叙事调整 |
|---|---|---|---|---|---|
| **1** | **无在线 GE 预存多固定基 GCD 面向 Gross + Surface** | **`[跨域迁移改进]`** | **PSM-OSD / LC-PSM-OSD** (Wang et al., *IEEE TCOMM* 2026); **BP-LCGCD** (Wang et al., *IEEE CL* 2026); **MBBP-LD** (Rabeti & Mahdavifar, 2026) | **已有**：多固定系统基 + 可靠度之和选基 + 局部约束消除在线 GE 已被 PSM-OSD 与表面码 BP-LCGCD 完整发表。<br>**新挑战**：QLDPC 需处理 X/Z 双轴 CSS 联合简并（`k=12` Gross 码有 $2^{12}$ 逻辑等价类、6 条冗余校验行），且硬件必须用共享特解 $T_0$ 与固定拍数流水线替代软件动态排序/变长分支。 | **审稿人怼法**：“这就是把 PSM-OSD / BP-LCGCD 搬到 Gross 码上。”<br>**叙事调整**：**彻底放弃“提出无 GE 多基 GCD”的算法首创宣称**，明确标注继承自 LC-GCD / PSM-OSD，把贡献聚焦于**首个面向高码率 CSS QLDPC（含 $k>1$ 冗余校验与 X/Z 联合简并）的确定性固定延迟硬件微架构**。 |
| **2** | **合库物理向量 `G` + 合帧槽 `list` 消除 32 套散射网（含 `13-bit delay RAM` 解耦）** | **存储合库：`[已有经典技巧复用]`**<br>**整体微架构：`[高概率核心创新点]`** | **AED 路由优化** (Li et al., *IEEE TCOMM* 2026); 经典 **QC-LDPC 多基 BRAM 合库**; **Helios/ORBGRAND** 存储共享 | **已有**：用多一点 BRAM 宽度换掉 Crossbar 路由、把不同任务沿 BRAM 深度拼接，是 FPGA 标准 Memory-for-Routing 技巧。<br>**真正亮点**：① 在 GCD 搜索路径中用 **`13-bit delay RAM`** 把 $13 \times n$ 全宽列移位环从多波次生命周期中解耦释放（FF 减半）；② 对 `K=2/4` 多基选 `A=8` 做全子集穷举证明（$C(16,8)=12{,}870$）保证双读 BRAM 零端口冲突的确定性分组合库映射。 | **审稿人怼法**：“把矩阵按全宽存进 BRAM 消除置换网只是用空间换布线。”<br>**叙事调整**：不要单独吹“合库 `G`”，而应将 **`13-bit delay RAM` 生命周期压缩 + 零冲突分组合库调度 + 共享 $T_0$** 打包成**“GE-Free 多基后处理器的存储-端口协同微架构”**，并用消融实验量化 FF/BRAM/LUT/Fmax 净收益。 |
| **3** | **物理序 8-bit $\rho$ 贴合 BRAM 36-bit TDP 门槛（4×8=32b ≤ 36b）** | **`[已有经典技巧复用]`** | **AMD UG473** 36b 宽打包; 经典 **LDPC Sub-word Packing**; **GARI** (`arXiv:2605.01035`, 6b/8b) | **已有**：4×8-bit 凑进 36-bit RAMB36E1 是入门级 FPGA 工程常识；至于取消 `F` ROM 与 16 份 `rho` 副本，本质是清理自己老软件代码中 FP64 非结合顺序的历史包袱，**不算算法创新**。<br>**唯一亮点潜力**：结合老仓 Stage-3 揭示的“窄位宽下 LER 正常但后处理触发率暴涨 29.9×”陷阱。 | **审稿人怼法**：“去掉浮点顺序依赖和凑 36-bit BRAM 宽度只是正常硬件化重构，8-bit 在 QEC（如 GARI 6b/8b）早已被用过。”<br>**叙事调整**：**不要把“物理序替代乱序”和“8-bit 省 4 块 BRAM”写成独立创新**；应升维为**“两级译码（BP + 后处理）定点量化协同设计：如何避免前端位宽压缩引爆后处理触发率”**。 |
| **4** | **`J` 阶段 4 项/拍折叠累加（解决 Gross `B128` 瓶颈）** | **`[已有经典技巧复用]`** | 经典 VLSI **Folding / 加法树平衡**; Condo (2022) / Abbas (2022) 固定并行度通道 | **已有**：流水线某一级成为 $II$ 瓶颈时按 $4\times$ 展开/折叠加几个小位宽加法器，是教科书级的流水线平衡（Pipeline Balancing）。 | **审稿人怼法**：“把 24 拍累加改成 4 项/拍加 6 拍是本科生数字电路常识。”<br>**叙事调整**：**严禁列入论文 Contributions**，仅在 Architecture 实现细节中用 2 句话带过，用于解释为何同一数据通路能同时平衡 Surface（$U=64$）与 Gross（$U=128$）的 `D/J` 阶段。 |
| **5** | **候选 C 轻量软加权联合判决防 `hit_wrong`（4 态联合代价）** | **`[跨域迁移改进]`（且高风险未证实）** | **Shang** (`arXiv:2610.24503`, `hit_wrong` 理论); **Rabeti** (2026, FWS); **ADOSD** (Kung et al., 2024); **List-GRAND** (Abbas et al., 2023) | **已有**：软距离加权选优在 List-GRAND / 经典 OSD 是标配；QLDPC 领域也已提出 `hit_wrong` 逻辑空间分析与 FWS/ADOSD。<br>**新挑战与痛点**：Codex 在 [CODEX_REBUTTAL_P4_2.md](../docs/reviews/CODEX_REBUTTAL_P4_2.md) §2.5 已用实测数据捅破一层窗户纸——U13 的 231 帧 `hit_wrong` 中 **195 帧（84.4%）正确类比赢家更重**，仅有 36 帧同重。且独立退极化下单个错误最优准则就是最小 PW，**缺失的是“同 coset 简并合并求和”而非“用单代表软代价替代 PW”**！ | **审稿人怼法**：“在退极化信道下单代表用软代价偏离 ML 准则，且未考虑量子简并 coset 合并，为什么不按等效类聚合权重？”<br>**叙事调整**：**极度谨慎！** 必须先跑完 1 小时探索集 MFE。若在保持固定 128 列表下 4 态软判决不能在 **Gross 码**上带来统计显著（如 >0.3–0.5 pp）且无副作用的净收益，**果断砍掉候选 C，退回稳健的候选 B**，千万不要硬塞一个打不赢原 PW 的“伪创新”。 |
| **6** | **超低资源 XC7Z020 实板运行 Gross `[[144,12,12]]` + Surface 双码族（配 UltraScale+ P&R 双轨）** | **`[高概率核心创新点]`（系统级差异化）** | **Báscones et al.** (*EPJ QT* 2025, VCU129); **GARI** (`arXiv:2605.01035`, VCU19P); **Relay-BP** (`arXiv:2510.21600`) | **现状缺口**：现有所有 Gross BB 码 FPGA 实现（Báscones 2025, Relay-BP 2025, GARI 2026）全部栖身于 **VCU129 / VCU19P 等数万元级旗舰 UltraScale+ FPGA**，且多为无后处理纯 BP 或高资源在线 GE；**目前公开文献尚无任何工作在 28nm 入门级 Zynq-7020（53.2K LUT / 140 BRAM36）上实板跑通包含 QBP + 无 GE 多基后处理的完整 Gross `[[144,12,12]]` 译码器**。 | **审稿人怼法**：“Zynq-7020 太慢（~6–13 µs），跟超导量子计算机 1 µs 周期比有什么意义？而且你们用的是 Code-Capacity 理想综合征，没跑 Circuit-level DEM。”<br>**叙事调整**：① 定位为**面向高码率 QLDPC 教学/原型验证/长相干时间平台（如中性原子/离子阱 ms 级窗口）或低成本模块化多芯片部署的极低资源 Pareto 最优架构**，同时用 UltraScale+ P&R 轨道给出 16nm 工艺下的可比速度；② **严守噪声边界**，诚实标明单轮 Code-Capacity 实板与多轮 DEM 解析外推。 |

---

## 第三部分：最危险的 3 篇“撞车/强相关”论文深度对比（回答核心问题 2）

如果您的论文送审 FPL / FCCM / QCE，PC Chair 大概率会把稿件分给下面这 3 组论文的作者或追随者。

### 撞车对手 1：Wang et al. (*IEEE TCOMM* 2026, PSM-OSD / LC-PSM-OSD) & 姐妹篇 Wang et al. (*IEEE CL* 2026, BP-LCGCD)

- **审稿人最致命质疑（原话模拟）**：  
  > *"The core algorithmic idea—replacing online Gaussian elimination with multiple pre-stored systematic bases selected via reliability sums and constrained local error-pattern search—has already been published in PSM-OSD (TCOMM 2026) and BP-LCGCD (IEEE CL 2026 for surface codes). Extending it to the [[144,12,12]] BB code and adding standard BRAM banking on a Zynq-7020 appears to be an incremental engineering port rather than a substantial architectural contribution."*

- **逐项硬核对比**：

| 对比维度 | Wang et al. (*TCOMM* 2026 / *IEEE CL* 2026) | 我们的方案 (`Stream-7020-QLDPC`) | 差异实质 |
|---|---|---|---|
| **核心算法思想** | 预存多组系统基 + 可靠度求和选基 + 局部约束猜测 (LC-GCD / PSM-OSD) | 完全同源继承（+ 共享 $T_0$、离线交换平衡基 `B128`） | **算法核心撞车**，必须主动引用承认上游 |
| **覆盖量子码族** | 经典短码 + $k=1$ 表面码（无高码率 QLDPC） | **Surface + Gross `[[144,12,12]]`**（$k=12$、冗余校验行） | 跨向高编码率 BB 码，需解决 6 条冗余约束与简并平局 |
| **架构与数据流** | 软件仿真 + 理论复杂度估计；**无具体 RTL / 存储端口模型** | **确定性周期级双轴流水线** + `13-bit delay RAM` + 无冲突合库 `G/list` | 从“算术复杂度估计”到“确定性原语约束架构”的鸿沟 |
| **定点与触发闭环** | 浮点软件仿真 | **两级定点（QBP + GCD）触发率闭环控制** | 实证 QBP 量化会引爆后处理触发率（高达 29.9×）的硬件耦合陷阱 |
| **硬件实测证据** | 无 FPGA 综合，无实板测试 | **XC7Z020 实板实测 + UltraScale+ P&R** | 真实原语 LUT/FF/BRAM/Fmax 与功耗账本 |

- **必须准备的反击实验数据**：
  1. **同源架构消融组（在论文 Evaluation 中单列一节）**：在同一套 `B128`/`C64` 算法下，对比 **Naive 硬件映射（复刻软件逻辑：32 套散射网 + 16 份 TDP `rho` 副本 + 无 `delay RAM` 宽列全周期保留） vs. 我们的合库+延迟 RAM 架构**，用真实 Vivado P&R 数据证明 Naive 版本在 XC7Z020 上直接 **BRAM/FF/布线失败（Over-mapped / Unroutable）**，而我们的微架构把 BRAM36 压到 ~35–39 块、FF 压到 ~25.7K 并成功收敛时序。
  2. **跨码族实测**：证明仅改变配置/ROM 而不修改数据通路拓扑即可同时运行 Surface 与 Gross `[[144,12,12]]`，且在相同有限硬件预算下击败 `BP-qOSD-7` 和 `BP-qOSD-10`。

---

### 撞车对手 2：Báscones, García-Herrero, & Valls (*EPJ Quantum Technology*, 2025, `s40507-025-00446-y`)
*(注：同时须防备 **Maurya et al., `arXiv:2511.21660` (2025) Filtered-OSD** 的同类型审稿对比)*

- **审稿人最致命质疑（原话模拟）**：  
  > *"Báscones et al. (EPJ QT 2025) have already demonstrated an FPGA implementation of full BP+OSD for BB codes up to d=12 (the gross code size) on a VCU129 at 244 MHz with 84 µs worst-case latency under realistic circuit-level DEM noise. Your design only evaluates code-capacity noise, achieves ~13 µs only for the post-processor (excluding BP and multi-round syndromes), and cannot scale to d-round DEM without blowing up BRAM. Why do we need GE-free pre-stored bases if VCU129 already fits d=12 BP+OSD?"*

- **逐项硬核对比**：

| 对比维度 | Báscones et al. (*EPJ QT* 2025) | 我们的方案 (`Stream-7020-QLDPC`) | 差异实质 |
|---|---|---|---|
| **核心后处理机制** | **在线并行高斯消元（GE）** + OSD | **零在线 GE**（多固定基 + 共享 $T_0$ + 3-bit 补偿表） | 消除变长矩阵求逆与高扇出交叉开关 |
| **噪声模型** | **多轮电路级 DEM**（含测量错误） | **单轮 Code-Capacity**（理想综合征） | **我们的绝对短板**：不可回避，必须正面边界声明 |
| **FPGA 平台规模** | **AMD VCU129**（旗舰 VU29P 级，百万+ LUT，`待精读原文核实具体占比`） | **AMD XC7Z020**（53.2K LUT，140 BRAM36，成本相差 ~50×+）+ UltraScale+ P&R 对照 | **我们的核心反杀武器**：极端资源压缩比 |
| **实测延迟 / 主频** | BB $d=12$: **84 µs @ 244 MHz**；Surface $d=9$: **134 µs @ 200 MHz** | Gross 估计 GCD $L=1643$ 拍（`@125 MHz` 约 **13.1 µs**，加 8 轮 QBP 待实测；UltraScale+ 轨可更高） | 哪怕折算同工艺，无在线 GE 的确定性流水延迟仍明显低于 84 µs |

- **必须准备的反击实验数据**：
  1. **同平台（UltraScale+）公平 P&R 对照**：在轨道 2（如 ZU7EV / VCU129 同系列 16nm 工艺）上综合我们的 `Gross` 完整整机（**QBP + GCD**），与 Báscones 2025 的 LUT/FF/BRAM 绝对资源量和总延迟（精确到微秒）做直接横向对表，展示在 $d=12$ Gross 码上**数量级级别的 LUT/FF 资源下降与更低最坏延迟**。
  2. **AX7020 不可替代性实证**：实板证明全片占 XC7Z020 资源比例可控（明确给出实测 LUT%/FF%/BRAM%），这是任何带在线 GE 的全并行 OSD（哪怕是 Filtered-OSD 脉动阵列）在 53.2K LUT 器件上难以企及的 Pareto 前沿。
  3. **DEM 多轮扩展性定量解析附录**：在论文 Discussion 中用公式与定量外推算出：当把该架构扩展到 $d=12$ 轮测量（矩阵规模随 $n_{\text{DEM}}$ 膨胀）时，存储与周期将如何缩放，坦诚界定本架构适用于**单轮块译码 / 有限测量窗口 / 资源受限边缘 QEC 协处理**，不吹嘘超越自身物理边界的指标。

---

### 撞车对手 3：Báscones, Maan, Savin, & García-Herrero (`arXiv:2605.01035`, 2026, GARI FPGA on VCU19P) & Maurer et al. IBM (`arXiv:2510.21600`, 2025, Relay-BP FPGA)

- **审稿人最致命质疑（原话模拟）**：  
  > *"Both IBM's Relay-BP FPGA (2025) and GARI FPGA (2026) already decode the [[144,12,12]] gross code without any OSD or pre-stored basis matrices, achieving 24 ns/iter (<1 µs/round) and 273–596 ns/round respectively under full circuit-level noise. Your multi-basis GCD decoder requires ~1,643 cycles (>13 µs even without BP) and 16 pre-stored bases. Why isn't Relay-BP / GARI strictly superior?"*

- **逐项硬核对比**：

| 对比维度 | Relay-BP (`2510.21600`) / GARI (`2605.01035`) | 我们的方案 (`Stream-7020-QLDPC`) | 差异实质 |
|---|---|---|---|
| **算法路线** | 纯消息传递改进（Relay 记忆无序 / GARI 拆 4 环重连），无代数后处理 | 有界浅层 QBP（8 轮）+ 代数多固定基 GCD 后处理 | 面对**单次/高物理错误率区或特定 BP 振荡帧**的兜底确定性 |
| **硬件映射范式** | **1:1 图节点全展开硬连线**（VCU19P 需 ~50%–52% 巨量 LUT，`待精读原文核实`） | **时间复用合库流式引擎**（仅 `K=2` 引擎，塞入 XC7Z020） | **全展开极速器件 vs. 高复用极低面积器件** |
| **通用性与可配置性** | 图拓扑硬连线到特定校验图（GARI 还需针对 DEM 离线重构增广图） | 同一参数化 RTL 仅更换 BRAM 中 `G`/`T0` 内容即可切 Surface/BB | **一核多码**的架构通用性 |
| **绝对延迟** | **亚微秒级**（<1 µs/轮） | **十微秒级**（~13–25 µs 含 QBP on 7020） | **绝对速度差距约 15×–30×**，绝对不能硬碰硬比绝对时间 |

- **必须准备的反击实验数据**：
  1. **归一化能效/面积效率指标（Area-Delay Product / Logical-Error-Rate per kLUT）**：在论文中绝不单比“谁更快”，而是绘制 **Hardware Footprint (kLUT / BRAM36) vs. LER & Throughput** 的 Pareto 散点图，用真实 P&R 数据证明在 **<40–50 kLUT 的超小面积预算区间**内，全展开的 Relay-BP / GARI 无法放入，而我们的折叠流式架构能以极低硬件开销维持优于 `qOSD-7/10` 的 LER。
  2. **高噪声区 / Code-Capacity LER 对比补测（若可得 Relay-BP 公开参数）**：在同样无重连原图、`Tmax=8` 轻量化 QBP 条件下，展示纯 BP 即使加简单启发式在高出错区仍存在平台，多固定基代数后处理能稳定兜底。

---

## 第四部分：架构合理性压力测试 — 最脆弱的 3 个假设挑刺清单（回答核心问题 3）

从顶级审稿人与一线 FPGA 物理实现工程师的视角出发，当前 `XC7Z020_ARCH_DECISION_P4_2.md` 最容易在后续 RTL 综合/上板阶段直接“暴雷”的 3 个隐藏假设如下：

### 脆弱假设 1：【面积黑洞】只算了 5 项存储与数据 FF，严重低估了 XC7Z020 仅有 53.2K LUT 的隐形爆炸点
- **文档现状假定**：[XC7Z020_ARCH_DECISION_P4_2.md](../docs/reviews/XC7Z020_ARCH_DECISION_P4_2.md) 第 2 节给出了诱人的数字：Gross 仅需 `35–39 BRAM36`（25%–28%）和 `~25.7K FF`（24%），U13 需 `75–79 BRAM36` 与 `~44.0K FF`，仅轻描淡写一句“U13 LUT 偏紧”。
- **工程挑刺（为什么 LUT 极可能在 Gross 也逼近红线、在 U13 必然爆炸）**：
  1. **整机最大头之一 QBP 前端至今是黑盒**：[CODEX_REBUTTAL_P4_2.md](../docs/reviews/CODEX_REBUTTAL_P4_2.md) §1.2 已点明 U13 单矩阵有 1,200 条边（Gross 为 $72 \times 6 \times 2 = 864$ 条边）。要让 8 轮 QBP + 四元边缘化不拖垮整机吞吐，需要并行 Check-Node Min1/Min2 树、Variable-Node 加法树、4 态 `commutation_llr` 与 `soft_add` 查找表/PWL、以及 `16` 组每拍 4 点的边缘化减法-比较网络。这部分**极少能走 DSP48E1，几乎 100% 吃进 LUT 和 CARRY4**，保守估计就会吃掉 **12K–20K LUT**。
  2. **合库 `G` 并没有消灭路由 MUX，只是把“置换散射”换成了“宽总线交叉多路器”**：Gross $n=144$（U13 $n=313$），每轴 $K=2$ 引擎，3 个组共用 144/313 位宽输出总线，加上 `B` 阶段的投影归约异或树、`D` 阶段的 12 级串行比较插入链与 `12` 个宽行向量缓存、`J` 阶段的 **`4 项/拍` 折叠累加**（4 通道 × 2 引擎 × 2 轴 × 8 条局部线 = **128 路并发 4 输入加法树与 3-bit 查表**！）、以及末级 $S=8$ 路 144/313 位宽 `popcount(X|Z)` 与比较树——这几大纯组合/流水算术阵列**几乎全部消耗 LUT6 与 CARRY4**。
  3. **AXI4-DMA / Zynq PS 互联 + 保序 FIFO + 4 态软判决（若选方案 C）**：还要再切走 ~3K–6K LUT；在 7-Series（28nm）中，当 FF 达到 44K（U13）且伴有高扇出局部总线时，Vivado 布局器会因为布线拥塞被迫禁用大量 Slice 打包（LUT+FF 无法共栖同一 Slice），导致 **44K FF 实际等效挤占掉 >85% 的可用逻辑 Slice，LUT 极易在 U13 上直接突破 100% 无法布通，Gross 也极可能被推高到 65%–85% LUT 利用率**！

### 脆弱假设 2：【时序与口径失真】XC7Z020 `-1` 速级跑 125 MHz（8.0 ns）与“纯后处理拍数”严重脱离实际
- **工程挑刺 A（125 MHz 主频在 `-1` 速级 7020 上的虚高风险）**：
  - 常见 AX7020 开发板搭载的是商业级最慢速级 **`XC7Z020-1CLG400`**（`-1` 速级，远慢于评估文档常参照的 UltraScale+ 16nm `-2/-3`）。在 28nm `-1` 器件上，**8.0 ns（125 MHz）扣除时钟偏斜与建立时间后，纯逻辑+布线预算只有 ~7.0 ns**。
  - 当前架构至少存在 **4 条在 `-1` 器件上极易违例（WNS < 0）的关键路径**：
    1. **BRAM 输出寄存器开关悖论**：7-Series `RAMB36E1` 若不开启内置输出寄存器（`DOA_REG=0`），BRAM 时钟到输出延时 $T_{\text{cko}}$ 自身就占 ~2.0–2.5 ns，后面接 `144/313`-bit 宽向量 MUX + 异或累加几乎必违例；若开启 `DOA_REG=1` 改善时序，则读延迟从 1 拍变 2 拍——**`schedule.py` 里紧耦合的 B/D/E 逐拍环路与 12 列重读拍数全都要重算**！
    2. **12 级连续比较交换链（`SD` 扫描）与单拍风险累加反馈环**。
    3. **144-bit / 313-bit 宽 `popcount(X|Z)` 加法树**：若未切够流水级，在 CARRY4 上跑 313-bit 人口计数 + 多级比较很容易超过 7 ns。
    4. **高扇出控制广播**：合库地址、波次切换、`steer` 控制信号跨半颗芯片分发。
- **工程挑刺 B（隐去 BP 拍数造成的系统延迟失真）**：
  - 如实测数据所示，$p=0.10$ 下 Gross / U13 的 BP 触发率接近 **99%–99.9%**，平均跑近 8 轮 QBP。以 Gross 864 条边为例，即便设计每拍处理 16 条边（非常耗 LUT 的中等并行度），单轮边扫+节点更新+伴随式检查保守需 ~100–130 拍，8 轮即 **~800–1,050 拍**（若低并行每拍 8 条边则直奔 **1,600+ 拍**！）。
  - 这意味着整机真实单帧端到端延迟是 **QBP (800–1600 拍) + GCD (`1643` 拍) ≈ 2,500–3,200 拍**；在更现实的 **80–100 MHz** 实板主频下，Gross 单帧实际延迟高达 **~25–40 µs**（而非表格里给人错觉的 `13.1 µs` / `6.6 µs`）！论文若不从第一天就把 QBP 拍数算进端到端流水账本，会被审稿人当场算账拆穿。

### 脆弱假设 3：【算法边界隐雷】Gross `B128` 低噪声区（$p \le 0.05$）错误平层盲区与稠密合库 $O(M n^2)$ 扩展墙
- **工程挑刺 A（只有 $p=0.10$ 的盲区乐观）**：
  - 当前关于 Gross `B128` 战胜 `qOSD-7/10`、接近 `LCOSD` 的全部统计依据几乎全压在 **$p=0.10$** 单点（老仓 `osd_curves` 数据显示 $p=0.10$ 下 `B128` 错 `1016/12000`，仍比 `LCOSD` 错 `803` 多出 **+1.775 pp**）。
  - 对于固定基 GCD（仅 $M=16$ 套离线静态基，$U=128$ 有限候选），一旦物理错误率下降到量子计算真正关心的 **$p = 0.01 \sim 0.04$**（Code-Capacity 深区）或存在高权简并陷阱时，固定 16 套基无法像动态 GE 那样根据真实出错坐标自适应躲开坏主元，**极易比 `BP-OSD` 更早撞上固定基覆盖不足引发的错误平层（Error Floor）**！如果低 $p$ 下 `B128` 的 LER 曲线翘平甚至被 `BP-qOSD-7` 反超，整篇论文“面向 QLDPC 替代 BP-OSD”的根基就会动摇。
- **工程挑刺 B（稠密物理向量合库的码长硬天花板）**：
  - 虽然合库 `G` 靠增加位宽消灭了 32 套散射网，但也把稀疏列压缩的优势彻底放弃了：存储量从 $O(M \cdot \bar{w}_c \cdot \log n)$ 退化回 **$O(M \cdot r \cdot n) \approx O(M n^2/2)$** 稠密比特数。
  - 当代码走向更大规模 QLDPC（如 $n = 500 \sim 1000$）时，单靠合库 `G` 不仅 BRAM36 随 $n^2$ 平方级暴涨（$n=720$ BB 码仅 `G` 就需要上千块 BRAM36），而且单拍读出 720–1000 位宽总线在任何 FPGA 上都会引发毁灭性的扇出拥塞。因此，**必须在论文中主动承认本方案的“甜点适用域”是中短码长高码率 QLDPC（$n \le 300\text{--}450$），而不是无限可扩到 $n=1000+$ 的通用银弹**。

---

## 第五部分：“用数据自证合理性”的最小实验清单（回答核心问题 4）

为严防“拿周期模型替代综合报告、拿小种子代替复核、拿软件浮点代替硬件定点”，下表严格划分 **Tier 1（软件与周期模型）**、**Tier 2（Vivado P&R）**、**Tier 3（AX7020 实板）** 三层口径，列明每一条质疑必须由哪一组实测数据拍板裁决。

| 实验编号 | 对应质疑点 | 口径层级 | 最小实验内容与输入 | 必须记录的指标 | 过关门槛 / 硬止损线 |
|---|---|---|---|---|---|
| **E1** | 脆弱假设 3（Gross 低噪声平层盲区） | **Tier 1：软件算法仿真** | 补跑 `Gross [[144,12,12]]` 在 $p \in \{0.02, 0.03, 0.05, 0.07, 0.10\}$ 下 `B128` vs `BP-qOSD-7` vs `BP-qOSD-10` vs `BP-LCOSD`（探索集先摸底，独立种子复核，保证低 $p$ 下每个点有足够错误事件数） | 全帧 LER、BP 触发率、`miss` vs `hit_wrong` 分解、同帧配对区间 | 若在 $p \le 0.05$ 出现明显错误平层且全面劣于 `qOSD-7`，必须立即定位原因（基库多样性还是 $U$ 不足）或收窄工作噪声区宣称 |
| **E2** | 候选 C 软加权（核心问题 1.5） | **Tier 1：软件算法仿真**（~1 小时 MFE） | 在探索集 `seed=82031` 的 `Gross` 与 `U13` 上，固定同一 `B128`/`C64` 128 候选列表，对比原 `popcount(X|Z)` vs 4 态完整联合软代价（及简并同类加权可行性） | 挽回帧数、新增错帧数、净 LER 变化、`hit_wrong` 消减比例 | **硬止损**：若在 `Gross` 上净挽回不显著（例如未达预设效费比阈值或存在新增错风险），**立即放弃候选 C，锁死候选 B** |
| **E3** | 脆弱假设 1/2（QBP + GCD 定点与触发爆炸） | **Tier 1：定点与软件统计** | 移植 Stage-3 量化诊断，扫描 QBP（5–8 bit）与 $\rho$（8-bit `u8.3` vs 12-bit）联合定点，覆写 `log1p` 为 PWL/16-entry LUT | **LER + BP 触发率 + 平均轮数 + 逐级饱和/归零率**（严禁缺项） | QBP 触发率相对浮点基准增幅可控（如 $< +2\%$ 相对变化），8-bit $\rho$ 配合物理序在复核集上 LER 统计等价 |
| **E4** | 逐拍端口/延迟冲突（`DOA_REG` 与 `J_fold=4`） | **Tier 1：周期精确与逐库端口仿真** | 在 `Gross B128` + `U13` 上对 `K=2, P=8, S=8, J_fold=4` 且明确计入 BRAM **`DOA_REG=1` 读延迟**（若需）与**显式 QBP 拍数/队列**，连续 24–100 帧背靠背触发回放 | 逐拍 `G`/`list`/`rhoDE`/`delay` 端口并发数、FIFO 峰值深度、整机真实 `L / II`（含 QBP） | **一票否决**：任一银行端口超标、标签错位或背压死锁即否决该调度 |
| **E5** | 脆弱假设 1（53.2K LUT 隐藏爆炸） | **Tier 2：Vivado Out-of-Context / 顶层 P&R**（XC7Z020 `-1`） | 完成 **含 QBP 前端 + 边缘化 + 合库 GCD + AXI 接口** 的完整 RTL（先跑通 `Gross`，再测 `U13`）在 Vivado 执行完整 Synthesis + Implementation | **Post-Implementation** 报告的 **LUT（拆出 Logic LUT 与 LUTRAM）、FF、BRAM36/BRAM18、DSP48E1、Slice 利用率** | `Gross` 整机在 XC7Z020 上 **LUT < 80%、BRAM36 < 60%、FF < 55%** 且无高危布线拥塞；若 `U13` 超 95% LUT/Slice 则实事求是标为“超 7020 容量，转轨道 2” |
| **E6** | 脆弱假设 2（`-1` 器件 125 MHz 虚高风险） | **Tier 2：Vivado Post-Route 时序分析** | 读取 XC7Z020 `-1` 布局布线后 Timing Summary（Setup/Hold WNS/TNS）及前 10 条关键路径报告 | 实测最大无违例主频 **$F_{\max}$**、关键路径归属模块、整机绝对微秒延迟（`Total_Cycles / Fmax`） | `WNS >= 0, WHS >= 0`；若只能收敛到 `80–100 MHz`，立即按实测 $F_{\max}$ 修正全篇延迟换算，严禁硬写 `125 MHz` |
| **E7** | 撞车对手 1 消融反击（Naive vs. 合库+delay RAM） | **Tier 2：Vivado P&R 消融实验** | 在同一目标平台（XC7Z020 及轨道 2 UltraScale+）综合对比：**① Naive 初版（32 散射网 + 宽列移位环 + 副本） vs. ② 仅加 `13-bit delay RAM` vs. ③ 完整合库+物理序** | 三组对比的 BRAM36、FF、LUT、布线拥塞等级（Congestion Level）与 $F_{\max}$ | 用客观 P&R 数字证明：Naive 版无法通过 7020 资源/布线关，而本微架构使单芯片可实现成为可能 |
| **E8** | 撞车对手 2/3 公平横向对标 | **Tier 2：UltraScale+ P&R（轨道 2）** | 将完全一致的 RTL（配置 `K=2` 与 `K=4`）在 **VCU129 / VCU19P 同代 UltraScale+ 器件**上跑通 P&R，测试 `Gross`, `U13`, `U15` | 16nm 工艺下的 LUT / FF / BRAM36 / $F_{\max}$ / 整机延迟（µs）与吞吐 | 形成与 **Báscones (2025)** 和 **GARI (2026)** 同代工艺、可信可控的 **资源-延迟 Pareto 对比表** |
| **E9** | 系统真实性闭环 | **Tier 3：AX7020 实板硬件实测** | 将 `Gross [[144,12,12]]` 与 `R9/U9/R13` 比特流烧录进真实 AX7020 板卡，由 Zynq PS（ARM）经 AXI DMA 注入固定种子测试向量（如 $\ge 10^5$ 帧） | 板载硬件输出恢复向量 vs. Tier 1 定点黄金参考的逐帧零误差对比、实测板级吞吐（fps）、板级功耗读数 | **板级输出与定点软件黄金参考 0 差异**；实测吞吐与 Vivado 周期模型偏差在 AXI 传输开销可解释范围内 |
| **E10** | 强相关噪声外推补防 | **Tier 1：软件/解析评估**（零 RTL 成本） | 针对审稿人关于 DEM 噪声的必答题，基于实测 BRAM 密度与矩阵扩展规律做 $d$ 轮含噪测量资源外推分析 | $n_{\text{DEM}}, m_{\text{DEM}}$ 下的 BRAM/周期缩放曲线及适用边界界定 | 形成清晰严谨的 **Scope & Scalability** 小节，提前封堵“未做 Circuit-level DEM”的审稿扣分 |

---

## 第六部分：叙事重构与立项把关建议（给项目负责人）

1. **立刻从“论文创新列表”中删掉的伪创新**：
   - 不要吹“物理序累加消除 `F` ROM 与 `rho` 副本”（那是删掉自己老代码的历史包袱）；
   - 不要单独吹“8-bit 凑 36-bit BRAM”或“`J` 4 项/拍折叠”（那是 FPGA 常规工程技巧）；
   - **彻底停止宣称“发明了无在线 GE 多基 GCD”**——PSM-OSD (2026) 和 BP-LCGCD (2026) 已经发表在先，主动引用并精准切分“算法理论 vs. 高码率 QLDPC 确定性硬微架构”才是最安全的学术防御。
2. **立刻纠正文献对比台账**：
   - 修正对 **Báscones et al. (*EPJ QT* 2025)** 的错误认知——对方已在 VCU129 上跑通了 BB $d=12$（84 µs），我们的赢面是 **“零在线 GE 带来的十倍级以上芯片资源压缩（Zynq-7020 实板可用）+ 更低的纯算子延迟”**，而不是“对方放不下 $d=12$”。
3. **当前最务实的执行路径**：
   - **优先选定【候选方案 B：`Stream-7020-QLDPC`】为必保主线**，把 **候选 C 软判决** 当成 1 小时 MFE 的“彩票”——过线就留、不过线立刻扔掉，绝不拖累 RTL 进度；
   - 在正式派发大规模 RTL 开发前，**必须先把 E1（Gross 低 $p$ 错误平层检查）、E2（1 小时软判决 MFE）、E3（QBP+GCD 联合定点触发率）、E4（含 QBP 拍数与 `DOA_REG` 的端口账本）这 4 项 Tier 1 验清楚**；
   - 尽早用最小 QBP+GCD 骨架跑一轮 Vivado XC7Z020 `-1` P&R 摸底（E5/E6），不要等到三个月后全写完了才发现 `53.2K LUT` 爆了或 `-1` 器件跑不到 `125 MHz`。


---

## 第七部分：候选 B 旁路增量查新 — BB 码 QC 自同构母基共享 ROM 压缩（2026-12-18 追加）

> **前置状态同步**：当前项目已正式砍掉高风险候选 C、锁定 **候选 B（`Stream-7020-QLDPC`）** 并推进 P4-3 定点化。本节仅针对“利用 Gross `[[144,12,12]]`（BB 码）的准循环（QC）自同构对称性，仅存 1–少数母基 ROM，通过地址重映射与坐标置换动态生成多组预存基”的旁路优化做单点查新与合理性预审。

### 7.1 问题 1：Prior Art 查新与撞车程度判定

1. **算法思想层（中高度撞车，绝不可宣称算法首创）**
   - **同源课题组最强撞车（2026 年两篇顶会）**：
     - **Yiwen Wang, Qianfan Wang, Jifan Liang, Linqi Song, & Xiao Ma**, *"Multiple-Cyclic-Basis GCD for BCH Codes"*, *IEEE ICC 2026*（**MCB-GCD / MRCB-GCD**：利用循环移位直接构造多循环基做免在线 GE 的 GCD 列表译码；底层矩阵在硬件中的物理存储压缩方式 `待精读原文核实`）。
     - **Qianfan Wang, Xiangping Zheng, Yiwen Wang, Peihong Yuan, Linqi Song, & Xiao Ma**, *"Automorphism-Enhanced GCD Algorithm for Polar Codes"*, *IEEE ISIT 2026*, DOI: `10.1109/ISIT62367.2026.11654171`（**AE-LCGCD**：明确利用码的自同构群构造多组重编码基以消除在线 GE，并通过局部约束搜索控制复杂度）。
   - **量子 QLDPC / BB 码域直接近亲**：
     - **Stergios Koutsioumpas, Hasan Sayginel, Mark Webster, & Dan E. Browne**, *"Automorphism Ensemble Decoding of Quantum LDPC Codes"*, `arXiv:2503.01738`, 2025（**AutDEC**：已将 BB 码自同构群直接用于生成多组等价伴随式/译码通道并测试 BB 码，但其驱动的是并行 BP 集成，未涉及预存 GCD 矩阵 ROM 压缩）。
   - **经典硬件工程常识**：
     - 经典 **QC-LDPC FPGA 译码器**长期以“单母校验矩阵 + 循环偏移地址 + 桶形移位器”压缩存储器；多自同构映射下的路由网简化可见 **Jiajie Li, Huayi Zhou, Ryan Seah, Marwan Jalaleddine, & Warren J. Gross**, *"An Area-Efficient Routing Solution for Automorphism Ensemble Decoding of Polar Codes"*, *IEEE TCOMM*, 2026。

2. **FPGA 硬件微架构层（尚未直接撞死的细缝）**
   - 目前公开文献中尚未见到将 **BB 码二维环面平移自同构群**（Gross `[[144,12,12]]` 为 $\mathbb{Z}_6 \times \mathbb{Z}_{12}$ 分别作用于左右两个 72-bit 子块）真正落地到 **“单/少母基 BRAM36 + 坐标重映射 + 无双读端口冲突多引擎并发”** 的 GCD 硬件实现。

3. **综合定级**：**`[跨域迁移改进 / 算法×硬件协同压缩技巧]`**
   - 算法概念撞车度 **高**（必须主动引用 MCB-GCD 2026、AE-LCGCD 2026 与 AutDEC 2025）；BB 码二维循环平移在多引擎 GCD 硬件端口调度上的落地撞车度 **低**。

---

### 7.2 问题 2：对候选 B 论文原创性天花板的真实抬升评估 + 3 个必须盯死的隐雷

#### 一、先算清 XC7Z020 上 Gross `[[144,12,12]]` 的冷酷硬件账
- 在候选 B（[XC7Z020_ARCH_DECISION_P4_2.md](../docs/reviews/XC7Z020_ARCH_DECISION_P4_2.md) 第 2 节）下，Gross `[[144,12,12]]` 的 16 套完整合库 `G` 总共仅消耗 **16 块 BRAM36（全片 140 块的 11.4%）**，且对无 QC 对称性的表面码（U13 54 块 / U15 96 块）**完全无效**。
- 即使把 Gross 的 `G` 从 16 块压到 4–8 块 BRAM36，**绝对只省 8–12 块本就富余的 BRAM36（全片 6%–8%）**。

#### 二、3 个极易被忽视的工程/算法陷阱
1. **【最容易漏算】不是只改“输入地址重映射”就行，输出物理列向量也必须做二维循环移位！**
   - 若基于母基 $G_0$ 通过自同构平移 $\pi$ 生成等价基 $\pi(G_0)$，不仅输入的自由列索引（及风险/掩码坐标）需要逆置换寻址，**从 BRAM 读出的 144-bit 完整物理列向量也必须做同步二维循环移位**（左右两个 72-bit 子块内部按 $(6,12)$ 环面坐标移位）。
   - 这意味着双轴 `K=2`（共 4 个引擎）输出端必须挂载 **4 套 144-bit 二维可编程桶形移位器/置换网**，反而直接消耗 XC7Z020 **最紧缺的 53.2K LUT（经验估增 ~1.5K–3K LUT）并拉长 `-1` 速级关键路径**——相当于“用富余的 BRAM 去换最稀缺的 LUT”，在 XC7Z020 的 Gross $n=144$ 上极可能是**负优化**。
2. **【多引擎并发端口冲突】**
   - 若激进压缩为仅 1 套母基 ROM，单轴 `K=2` 双引擎勉强靠 TDP 双读口顶住（仍需注意同组/跨波次冲突）；一旦切入轨道 2 的 **UltraScale+ `K=4`（每轴 4 引擎）**，4 引擎同拍向 1 套母基并发请求 4 个不同坐标必撞端口墙，被迫复制为 2 套母基副本，压缩收益直接折半。
3. **【低噪区基库多样性退化风险】**
   - 原 `B128` 16 套基由 `shorten()` 离线筛选/交换主元得到，各基之间并非纯刚性平移；强行把 16 套基全部收束进 1–2 套母基的 $\mathbb{Z}_6 \times \mathbb{Z}_{12}$ 平移轨道，必须验证在低物理错误率区（$p = 0.02\text{--}0.05$）下不会诱发对称性陷阱集或更早的错误平层。

#### 三、对论文天花板的真实判定（分场景）
- **场景 A（仅用于 `Gross [[144,12,12]]` 本身）**：对论文天花板抬升 **有限（约 +0.5 档，仅作消融实验锦上添花）**；若 LUT 增加或 $F_{\max}$ 下降，反而得不偿失，不建议硬塞进主核。
- **场景 B（真正能把论文天花板抬高一整档 `+1.0 ~ +1.5` 的正确打开方式）**：将其定位为 **面向更大码长 BB 码（例如 Bravyi et al. 2024 同系列 `[[288,12,18]]`）的可扩展性（Scalability）突破**。在 $n=288$ 上，16 套稠密物理向量 `G` 需要数十块乃至更多 BRAM36，且完美命中审稿人“合库 $G$ 按 $O(M n^2)$ 增长无法扩展”的痛点；此时用 QC 母基共享把存储压回 $O(n^2)$（$4\times\text{--}8\times$ ROM 压缩），才真正体现算法×硬件协同压缩的不可替代价值。

#### 四、旁路验证与止损建议（绝不阻塞候选 B 与 P4-3）
1. **软件无损性速测**：先用脚本检查 `[[144,12,12]]`（及扩展 `[[288,12,18]]`）在 1–2 套母基平移轨道生成 16 基下，$p \in [0.02, 0.10]$ 的 LER 是否与原 `B128` 统计等价。
2. **10 分钟 Vivado OOC 净收益核对**：单独综合“144-bit / 288-bit 二维桶形移位器”，核对实际 `ΔBRAM36` vs `ΔLUT / ΔFmax`。在 `Gross [[144,12,12]]` 上若 LUT/时序代价大于省下 8–12 块 BRAM 的收益，主核保持候选 B 不变，将该机制作为 **Scalability（$n \ge 288$ BB 码扩展）** 独立呈现即可。
