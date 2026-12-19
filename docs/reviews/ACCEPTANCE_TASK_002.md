# `TASK-002` 独立黑盒验收报告（P4-3 排雷、分层 QBP 选型、全链路定点与周期模型冻结）

> **验收官**：agy（首席研究架构师 / 验收官）  
> **被验收对象**：Codex 交付的 [`experiments/p4_3/`](../../experiments/p4_3/) 与 [`results/p4_3/`](../../results/p4_3/)  
> **关联任务单**：[`TASK-002_p4_3_qbp_quant_and_cycle_freeze.md`](../tasks/TASK-002_p4_3_qbp_quant_and_cycle_freeze.md)  
> **验收脚本**：[`tests/acceptance/verify_task_002.py`](../../tests/acceptance/verify_task_002.py)  
> **验收结论**：**`PASS`（四道规定门全部达标，如实保留 `U13` 资源 `WARNING` 与 `U9` 补充点 `WARNING`）— 按用户指令暂停，暂不派发 `TASK-003`，以下第 4 节直接为 Claude + Codex 联合终审提供量化依据**

---

## 1. 黑盒取证与边界核验结论

经 [`verify_task_002.py`](../../tests/acceptance/verify_task_002.py) 独立全自动校验（退出码 `0`）：

1. **基线与只读边界完全干净**：
   - `sha256sum --check --quiet reference.sha256 results.sha256` 退出码 `0`；
   - `git status --porcelain -uall` 确认无任何已跟踪文件被改动、无白名单外新增路径；
   - `TASK-001` 归档区 [`results/gate_7020/`](../../results/gate_7020/) 6 份交付物 SHA256 与 `gate.log` 逐字节一致，未被触动；
   - 只读老仓 `../BP_LCGCD_CProject` 状态完全干净；
   - `build/p4_3/matrices/gross/{hx,hz}.txt` 与 P3 证书 SHA256 逐字节一致。
2. **数据链、分片清单与冻结锁可复现性通过**：
   - [`results/p4_3/`](../../results/p4_3/) 全部 10 份交付物的 SHA256 与 [`p4_3.log`](../../results/p4_3/p4_3.log) 末尾摘要逐字节一致；
   - `build/p4_3/shards/{osd,g21,g22,g23A,g23B,g24X}/sha256.txt` 的分片数（`230 / 230 / 85 / 100 / 90 / 10`）与清单 SHA256 均与 [`P4_3_FREEZE_REPORT.md`](../../results/p4_3/P4_3_FREEZE_REPORT.md) §6 完全一致；
   - [`g23_lock.json`](../../results/p4_3/g23_lock.json) 锁定信息符合严格先探后验纪律：`seed=82031`, `QC_ENABLE=0`, `plan=[1, 6, 8, 6]`（`Layered-Check-Color-XZ_6_8_6`）, `qbp=[10, 5, 3, 3]`, `rho="u8.4"`，且 Stage B（`seed=943817`）仅复核了该唯一锁定前端。
3. **在线防作弊符号拦截与现场字节级冷重跑通过**：
   - `nm` 实测确认 `float_{192,320,448}` 与 `fixed_{192,320,448}` 均真实链接 `--wrap=malloc` 和 `--wrap=binary_matrix_systematize`；
   - agy 现场从 stdout 独立重跑以下 4 组千帧冷分片，与落盘分片**逐字节 SHA256 相等**，且新建二进制全部输出 `allocations=0 ge=0`：
     - `g21`: `float_192`（`gross p=0.10, seed=943817, first=0..999`）
     - `osd`: 只读 `../BP_LCGCD_CProject/build/p3/p3_osd_reference`（`gross p=0.10, seed=943817, first=0..999`）
     - `g23B`: `fixed_192`（`gross p=0.10, seed=943817, first=0..999`）
     - `g23B`: `fixed_320`（`u13 p=0.10, seed=943817, first=0..999`）

---

## 2. Gate 2.1 – Gate 2.4 验收汇总表

| 子门 | 验收结果 | 关键核验数据 |
|---|---|---|
| **Gate 2.1（Gross `B128` 低噪平层与复核）** | **PASS** | [`g21_gross_floor.csv`](../../results/p4_3/g21_gross_floor.csv) 54 行；同 `(seed, p)` 六方法 `trigger / avg_iter / direct` 完全一致；`B128-FP64` LER 随 $p$ 单调下降（`82031` `p=0.02`: 0/50,000 错），全部 9 点相对同预算 `BP-qOSD-7` 均 `low_pp <= 0`（独立复核 `943817 p=0.10`: `839` vs `981`, `Δ = -1.42 pp`）。 |
| **Gate 2.2（分层 QBP 选型与 RAW 核查）** | **PASS**（升级分层） | [`g22_qbp_coloring.csv`](../../results/p4_3/g22_qbp_coloring.csv) 确认 Gross 为 8 层×18 行、表面码为 4 层，全数 `read_delay=2, raw_hazards=0, conflicts=0`；[`g22_qbp_schedule.csv`](../../results/p4_3/g22_qbp_schedule.csv) 192 行均仅用 `seed=82031`，唯一胜出 **`Layered-Check-Color-XZ_6_8_6`**（`alpha=3/4, gamma=1, Tmax=6`）：Gross `p=0.10` 后处理触发率 **`40.82% → 18.72%`（`-54.14%`）**，平均轮数 **`-40.19%`**，联合 LER **`-0.92 pp`**（`857 → 765`）；省掉 `V2C` RAM（`-2 BRAM36`）。 |
| **Gate 2.3（全链路定点与 `943817` 复核）** | **PASS**（附 `U9` `WARNING`） | 在线整数实现（[`fixed_core.hpp`](../../experiments/p4_3/fixed_core.hpp)、[`qbp.hpp`](../../experiments/p4_3/qbp.hpp)、[`integer_gcd.hpp`](../../experiments/p4_3/integer_gcd.hpp)）锁定 `CH/λ/C2V = s10.5`、`APP/V2C = s13.5`（`+3` 保护位，消除统一 10 位方案在 `Gross p=0.03` 的触发率爆炸 `15 → 499`）、32 段 Q14 整数 PWL、`ρ = u8.4`。[`g23_full_quant.csv`](../../results/p4_3/g23_full_quant.csv) Stage B 28 行（`seed=943817`）全部 7 点 `trigger_ok=1, ler_ok=1, passed=1`（最大 LER 增量 `+0.04 pp`）。补充点 [`g24_supplement.csv`](../../results/p4_3/g24_supplement.csv) 中 `u9 p=0.10`（`82031, N=5000`）`u8.4 / u9.4` 均 `+0.18 pp`（`ler_ok=0`, CI `[-0.083, +0.438]` 跨零），`u12.7` 为 `+0.12 pp`（`passed=1`），已如实标黄。 |
| **Gate 2.4（`DOA_REG=1` 周期与预算冻结）** | **PASS**（附 `U13` `WARNING`） | [`g24_ports_e2e_cycles.csv`](../../results/p4_3/g24_ports_e2e_cycles.csv) 覆盖全部 8 组 `(code, K)` 配置，全数 `DOA_REG=1, read_delay=2, QC_ENABLE=0, conflicts=0, mismatch=0, raw_hazards=0, slack_2T>0, PW_checked=3072, forced_PW=384, anchor_checked=48, early_checked=1`；[`g24_memory.csv`](../../results/p4_3/g24_memory.csv) 中 `V2C` 读写均为 0；[`g24_budget_7020_p4_3.csv`](../../results/p4_3/g24_budget_7020_p4_3.csv) 验算完全一致：`r9=33,525`（63.0%）、`gross=37,028`（69.6%, `56 BRAM36, 124 DSP`）、`u9=37,065`（69.7%）、`r13=38,049`（71.5%）、`u13=44,545`（83.7%, `98 BRAM36`, `YELLOW`）。 |

---

## 3. 面向 Claude + Codex 架构终审的核心异常点与优化抓手（重点回应 3 大复核议题）

虽然 `TASK-002` 按现行契约全门通过，但黑盒审阅数据暴露出 **3 个极高价值的架构失衡/瘦身点** 与 **3 个细节观察哨**，建议在拍板 `TASK-003`（RTL / Vivado 摸底）前重点讨论：

### 议题 1：QBP 成为整机绝对 `II` 瓶颈（`3,458` 拍 vs. GCD `888 / 444` 拍，失衡达 **3.9×–7.8×**！）
- **实测数据**：在 `Gross` 上，分层 QBP 最坏满轮 **`L_qbp_worst = 3,458` 拍**，而 `K=2` GCD 的 `II_gcd` 仅 **`888` 拍**（`K=4` 仅 **`444` 拍**，因此 UltraScale+ 轨道上 **`K=4` 对稳态 `II_e2e` 增益为 0%，仍卡死在 `3,458` 拍！**）。
- **为什么 `Gross` 4-lane QBP 一轮要烧 `534` 拍？** 逐拍拆解如下：
  - 理论满载下界：`864 / 4 = 216` 拍；
  - 强制“每拍仅 1 条校验行上下文”（行重 6 → 2 拍/行）：`144 × 2 = 288` 拍（仅利用率 75%）；
  - 朴素 `e%4` 与 `j%4` 静态银行冲突拆拍：额外 **`+96` 拍** → `384` 拍；
  - 8 个色层硬排空（每层停 `18` 拍）：额外 **`+144` 拍**（外加 6 拍综合征）→ **`534` 拍/轮**！
- **给终审的两条清晰解套路径（双轨各有最优解）**：
  1. **AX7020 轨道（极简瘦身红利！）**：既然单核 QBP 已经锁死 `II_e2e = 3,458`，在 AX7020 上**强留 `K=2` 双引擎 GCD（`II_gcd = 888`）属于严重算力过剩**！若将后处理器折叠为 **`K=1`（每轴 1 个引擎、8 波次）**，其 `GCD II = 8 × 222 = 1,776` 拍（仍比 `3,458` 快近 **2 倍**，稳态 `II_e2e` **零损失**），最坏延迟仅小幅增加，却有望直接砍掉接近 **~`12K` LUT + `32` DSP48E1**（当前 `K=2` 下 `B_route..E` 合计 `24,768` LUT6 + `64` DSP，注意 `J_table`/`B_S`/`D_keys` 等几乎可折半！），一举让 XC7Z020 的 `Gross / R13` 甚至 `U13` 宽裕得多。
  2. **UltraScale+ 轨道（释放 `K=4` 吞吐）**：若要在轨道 2 体现 `K=4` 加速与对标优势，必须先解开 QBP 的瓶颈——采用**离线无冲突边/APP 银行重编号**（消除那 `+96` 拍拆拍）+ **6-lane（整行 1 拍发完）或跨层流水重叠/双核 QBP 乒乓**。

### 议题 2：`u8.4` 低噪区 `97.9%` 饱和真相 —— **不要换 `u8.3/u8.2`，可评估零 BRAM 代价的 `u9.4`**
- **先看真相数据**（[`g23_full_quant.csv`](../../results/p4_3/g23_full_quant.csv) Stage B `Gross p=0.03`, `943817`, `N=20,000`, 仅 `7` 帧触发）：
  - `u8.4`（上限 `15.9375`）饱和率 **`97.92%`**；
  - **即使换到 `u9.4`（上限 `31.9375`）和 `u12.7`（上限 `31.992`），饱和率依然高达 `84.13%`！**
  - 原因：分层 QBP（`alpha=3/4` + 13 位 APP）在低 $p$ 下把绝大多数干净比特的后验推到了 `32` 以上，而 `Gross` 风险阈值本就钳位在 `4.0`，所以高可靠端截顶对选基与 `S` 集几乎无感。
- **为什么 `u8.3 / u8.2` 是陷阱**：
  - 降小数位（`1/16 → 1/8 → 1/4`）会把低可靠度敏感区切粗。[`TASK-001`](ACCEPTANCE_TASK_001.md) 已实测 **`u8.3` 在 `U13 p=0.12` 直接超标（`+0.18 pp`）**；本次 `U9 p=0.10` 补充点更直接证明了这一点：**`u9.4` 在 `0%` 饱和下依然有 `+0.18 pp`，而 `u12.7`（`1/128` 步长）降回 `+0.12 pp` 通过**——问题在小数步长精度，不在上限不够！
- **零 BRAM 增量备选**：在 7-Series `RAMB36E1`（`36b` 宽）下，`4 × 9 = 36b` 恰好严丝合缝塞进同一组端口，因此 **`u9.4` 相比 `u8.4` 增加 `0` 块 BRAM36**（仅算术位宽 `+1b`）。终审可在 `u8.4` 与 `u9.4` 之间权衡，**不建议回退 `u8.3 / u8.2`**。

### 议题 3：`37K LUT / 124 DSP` 预算里的明显“虚胖/可瘦身空间”
1. **`marginal` 的 `40 DSP48E1 + 1,480 LUT6` 可几乎白省**：[`budget_p4_3.py`](../../experiments/p4_3/budget_p4_3.py) 给 `QBP_commutation` 预算了 **`20` 个 DSP**、给 `marginal` 另预算了 **`40` 个 DSP**。但 `marginal` 仅在交接后工作极短窗口（`Gross` 仅 `36` 拍），此时 `QBP` 闲置，**完全可以复用同一组 PWL 单元**，直接省掉 `40 DSP` 和大部分 `marginal` LUT！
2. **PWL 插值根本不需要 60 个 DSP**：核对 [`fixed_core.hpp`](../../experiments/p4_3/fixed_core.hpp#L24-L29)，在锁定 `f=5` 下 `seg = d >> 3`，**`offset` 只有 3 位宽（`0..7`）**！`slope * offset` 仅需极小的 3 位移位相加（甚至 1 次加法+移位），不必动用 60 个 `DSP48E1` 做乘法。
3. **如叠加 `K=1` GCD 折叠**：按 AX7020 稳态被 QBP `3,458` 拍卡死的事实，若终审批准将 AX7020 轨道改为 `K=1`，整片 LUT 与 DSP 压力将从 `37K / 124 DSP` 断崖式降到约 **`~23K–26K LUT / ~32–52 DSP`**（实际以 `TASK-003` Vivado Post-P&R 为准）。

### 其他 3 个细节观察哨
1. **分层 QBP 对 `direct`（BP 直接误判）的轻度抬升**：在 `Gross` 上，`Layered XZ_6_8_6` 虽大幅降低总错帧（`p=0.10`: `-0.92 pp`；`p=0.12`: `-3.04 pp`），但 `direct` 误判从 Flooding 的 `0 → 15`（`p=0.10`, `+0.15 pp`）和 `2 → 22`（`p=0.12`, `+0.40 pp`）。因联合 LER 大幅改善仍完全合规，但论文汇报时须诚实披露这一“更激进收敛 vs. 极少数假收敛”的权衡。
2. **`U9 p=0.10` 补充点（`82031, N=5000`）`+0.18 pp` 警告**：`u8.4/u9.4` 相对 FP64 从 `95 → 104` 错（其中 `98/104` 为 `hit_wrong`），配对区间 `[-0.083, +0.438]` 跨零，但点估计超过 `+0.15 pp`。建议在后续复核或 `TASK-003` 前决定是否用 `943817` 单跑 `U9` 核实偶然波动还是小数精度敏感。
3. **极小代码注释笔误**：[`fixed_core.hpp:56`](../../experiments/p4_3/fixed_core.hpp#L56) 注释仍写 `// unsigned b bits suffice`，实际执行的是 13 位无符号 `int`（与 `P4_3_FREEZE_REPORT.md` §3 及硬件设计正确一致，不影响数值）。

---

## 4. 暂停点说明
遵照用户指令，**本报告落盘后不自动生成或派发 `TASK-003`**。请将本报告与 [`P4_3_FREEZE_REPORT.md`](../../results/p4_3/P4_3_FREEZE_REPORT.md) 一并提交 Claude + Codex 联合终审（重点决策：`K=2` vs. `K=1` AX7020 平衡点、QBP 银行优化、PWL 取消 60 DSP 与复用 `marginal`、`u8.4` vs. `u9.4`），待您拍板后我再起草 `TASK-003`（最小核心骨架 Vivado XC7Z020 `-1` P&R 摸底）任务单。

---

## 5. 联合终审勘误与叙事口径对齐（2026-12-19 更新）

经 Claude 独立终审与用户确认，现对上文口径作如下精确勘误与对齐（后续论文与任务单统一以本节为准）：

1. **BRAM36 净变化纠偏**：分层调度撤掉 `V2C` RAM（`-2` 块 BRAM36），但 `APP` 从 10 位扩至 13 位新增 `+2` 块 BRAM36，因此相对同 10 位基线 **`BRAM36` 净省为 `0`**（并非上文简写的净省 2 块）。
2. **保护位与触发率精确口径**：在**同为 5 位小数（`f=5`）**下，`Gross p=0.03` 触发数变化为 **`3,157`（统一 10 位）→ `35`（仅扩 APP 至 13 位）→ `15`（APP 与 V2C 均 13 位）**，保护位避免触发率暴涨 **`~210×`**；分层 QBP（`XZ_6_8_6`）在 `Gross p=0.05..0.12` 上的触发率降幅为 **`37.7%–85.2%`**；同时须如实披露分层 QBP 使 `Gross p=0.10` 的 **`direct` 误判从 `0` 升至 `15` 帧**（但总错帧净降 `0.92 pp`）。
3. **论文叙事升级与降级项**：核心主线正式升级为 **“触发率驱动的软硬协同因果链”**（分层 QBP 降触发率 → 暴露 GCD `3.9×` 吞吐冗余 → 折叠 `K=1` 省 ~`35%` LUT 且 `II_e2e` 零损失 → APP/V2C +3 保护位保住整条链路）；**`C(16,8)` 零冲突证明降级为引理 / 脚注**。
4. **实板器件与 `TASK-002B` 派发**：实板器件确认为 **`XC7Z020-2CLG400I`**（`-2` 工业级）；已按用户拍板先行派发轻量补丁任务单 [`TASK-002B_p4_3_refine_k1_rom_and_controls.md`](../tasks/TASK-002B_p4_3_refine_k1_rom_and_controls.md)（`K=1`、`256×14` ROM 零误差去 60 DSP、`u16.4/u8.4/u9.4` 富集触发对照、同前端 OSD/纯 QBP 基线对齐）；`TASK-003` 规格预览待 Claude 终审后再正式派发。
