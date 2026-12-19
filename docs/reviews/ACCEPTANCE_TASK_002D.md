# 独立黑盒验收报告：`TASK-002D`（Pre-RTL 最终纯软件收口）

> **验收官**：agy（首席研究架构师 / 验收官）  
> **验收脚本**：[`tests/acceptance/verify_task_002d.py`](../../tests/acceptance/verify_task_002d.py)（零导入 `experiments/p4_3d/`，严格只读）  
> **验收日期**：2026-12-20  
> **最终裁决**：**`PASS — Final Pre-RTL Software Freeze Locked`**（[`TASK-003`](../tasks/TASK-003_xc7z020_vivado_skeleton_probe.md) 已定稿为 `Ready-to-Dispatch`，待用户打标复盘后放行，暂不派发给 Codex）

---

## 1. 完整性、隔离边界、守卫符号与 6 份黄金轨迹核验

1. **基线完整性与零改动边界**：
   - `sha256sum --check --quiet reference.sha256 results.sha256` 退出码 `0`。
   - 基线 tag `p4-3c-task002c-locked`（`f61a925`）与 `experiments/{gate_7020,p4_3,p4_3b,p4_3c}/`、`results/{gate_7020,p4_3,p4_3b,p4_3c}/`、`codes/`、`model/`、`architecture/`、`verification/`、`reference/`、`CMakeLists.txt`、`requirements.lock` 的 `git diff` 均为空。
   - 只读老仓 `../BP_LCGCD_CProject` `git status --porcelain` 为空。
2. **交付物、日志摘要与二进制守卫核验**：
   - `results/p4_3d/` 全部 **16 项交付物**均已落盘，逐一通过 `p4_3d.log` 记录的 SHA-256 核对（`d4_task003_card.json` = `b919e1432d6dda064d8afcb39af49e404a0bc2879a2140e9cfa22d75a96dd871`，`d1_a1_schedule.json` = `f7d28b8110f0d5d30809b6b8a421e21fb0bb6d9453de71f38cf70ddcb0df11b1`，`d4_golden_traces.json` = `2dfecc44b817da5732d0452da11d7abc4e6a8fa636e1a7cdcf84069accac00e1`）。
   - `p4_3d.log` 记录 `exit=0`、`all online executables linked with 6 allocation/GE symbol guards`、`allocations=0 ge=0`；独立 `nm -g` 复核 `build/p4_3d/{frozen,frozen320,frozen448,measure,replay}` 均包含全部 6 个 `__wrap_*` 拦截符号。
3. **6 份黄金轨迹重建 SHA-256 校验（全部匹配）**：
   - 主线 3 码：`gross`（`08978863e059f2c53ba0bcb46844e181576cad85f976024ba0b61be7af0650b8`）、`r9`（`96acae753c667ff1760ae7dd7654d40eb85946647240428da680faeaeee9a6c6`）、`r13`（`a777372a7e4daea4aa3a5c3e43ab46182c7febcf007277fee8224ac0eb148ad2`）；
   - 历史对照 3 码：`u9`（`5995c00de5fdbc027f6753bf8d911533a9cd9f7b39036bb5b544f67ccd3d1c6d`）、`u13`（`9f3c7dae403700be24229a9259e2bae922289445b8a2a78aa69d25e055cf7a2a`）、`u15`（`c67202a512e834d383e4ef807027e9efe362f7e187a301783eae1c72ba17766b`）；
   - 全部 6 份在 `build/p4_3d/` 中均与 `build/p4_3b/` 逐字节完全相等，且与 `d4_golden_traces.json` 一致。

---

## 2. 四项工作包独立黑盒核验结果

### 2.1 WP-D1（A1）：端口校验、投毒 RAM 逐比特回放与 3/3 负例测试

- 独立核验 `gross / r9 / r13` 均满足 `init=0`、`transfer_if_matched=0`、4 元组 `APP` 置换、单拍交接、冻结 `XZ` 色层、精确 `first_touch_masks`（总数分别等于 `n = 144 / 81 / 169`）以及 `iterations = 1..6` 全退出模板下 `0` 冲突 / `0` RAW / `0` WAR：

| 码 | `min_raw` | `min_war` | `first_touch` | 首轮 `APP` 读 | 投毒 RAM 回放（帧） | 哨兵泄漏 / 比特差异 | `K=1` 触发 `Q` | `K=1` 放行 `H`（含 `Z`+冷却） | `K=1 II_e2e` | `K=1 L_e2e_worst` |
|---|---|---|---|---|---|---|---|---|---|---|
| `gross` | 3 | 13 | 144 | 720 | 24 + 1 | **0 / 0** | 1,904 | 39（39+0） | **1,943** | **4,505** |
| `r9` | 1 | 13 | 81 | 207 | 24 + 1 | **0 / 0** | 719 | 289（24+265） | **1,008** | **2,256** |
| `r13` | 23 | 13 | 169 | 455 | 24 + 1 | **0 / 0** | 1,311 | 297（46+251） | **1,608** | **3,803** |

- **投毒 RAM（Poisoned-RAM）回放说明**：验收脚本将 `APP/C2V` 物理库预填哨兵 `777777`，且**全程不做初始化清零、跨帧保留脏数据**，先跑 1 帧零综合征早退再跑 24 帧真实触发；零泄漏与零比特差异直接证明 A1 首次访问旁路在首轮结束前完整覆盖全部物理位与全部边。
- **独立负例（3/3 全部拦截）**：`drop_first_touch_bit`（漏标首次访问触发哨兵泄漏）、`spurious_first_touch_bit`（二次访问误标）、`advance_3_cycles_gross_raw`（层前移触发 RAW 冒险）。

### 2.2 WP-D2（A2）：参数化 `O` 排程器 CLI 与最优性证书

- 现场调用 `.venv/bin/python -B experiments/p4_3d/schedule_opt.py --code gross --offset 20 --a1`，独立检查器复核 `per_iter=314, min_raw=1, conflicts=0, raw=0, war=0`。
- `d2_offset_sweep.csv` 全部 21 行（`O ∈ [16, 22]` × 3 码）均为 `0` 冲突 / `0` RAW / `0` WAR。
- `d2_optimality_cert.json`：**三码在 `O=17` 下均已证明 `gap = 0`、`timeout = False`**（`gross`: `311` / 拆拍 `0`；`r9`: `116` / 拆拍 `13`；`r13`: `211` / 拆拍 `20`），且独立重算 `r9` / `r13` 的 `witness_bank` 均严格满足 4 元组置换并精确复现拆拍下界 `13` / `20`。

### 2.3 WP-D3（A3 / A4 / A6 / N2 / N4）：统计口径与边界核验

- **A3（延迟 CDF 与排队仿真）**：`d3_latency_cdf.csv`（16 行）全满足 `P50 <= P90 <= P99 <= P99.9 <= Max`；`d3_sustainable.csv`（128 行）完整落盘，纯周期与符号化 `f_clk` 表达，无虚构 MHz。
- **A4（`W=16` 空闲换精度 MFE）**：`82031` 探索（`p=0.10`: `764→728`, **`-0.36 pp`**, 上界 `< 0`）通过止损门后，独立集 `943817`（`p=0.10`: `758→722`, **`-0.36 pp`**, 上界 `-0.1464 pp`）同样显著改善；按用户拍板，**`W=16` 保留为论文高精度消融/弹性配置旋钮，首版 RTL 主卡锁定 `W=8`（`128` 候选）**。
- **A6 / N2 / N4（`T11 / T14 / T15` + 符号口径 + TOST）**：`d3_baselines_updated.csv` 统一采用 **`Δ_pp = LER(方法) − LER(B128)`**，`943817 p=0.10` 上 `Pure-Layered-QBP-T11 = +4.32 pp`、`T14 = +3.37 pp`、`T15 = +3.28 pp`、`BP-qOSD-7 = +0.28 pp`、`BP-qOSD-10 = -0.11 pp`；保守精确 TOST 在 `±0.50 pp` 边界均未通过（表述为“未检出统计显著差异，等价性未证实”），在 `±0.75 pp` 边界均通过。
- **Relay-BP 边界**：`d3_relay_bp_check.md` 如实记录“未运行同帧对照”（无外部包、严守 30 分钟时间盒与 `.venv` 冻结），并准确引用 `arXiv:2510.21600`。

### 2.4 WP-D4（N1 / N3）：新统一参数卡

- `d4_task003_card.json`（正式替代 `b4_task003_card.json`）与 `d1_a1_ports_e2e.csv` 逐字段精确一致，且锁定 **`single_code_per_bitstream = true`**、**`W = 8`**、**`Gross K=1: per_iter=311, L_e2e_worst=4,505, II_e2e=1,943, L_e2e_avg(p=0.03)=391.55`**。

---

## 3. 结论与下一阶段

- **Pre-RTL 软件阶段至此全部闭环验收通过**（`TASK-001` → `TASK-002` → `TASK-002B` → `TASK-002C` → `TASK-002D`）。
- [`TASK-003_xc7z020_vivado_skeleton_probe.md`](../tasks/TASK-003_xc7z020_vivado_skeleton_probe.md) 已同步定稿为 **`Ready-to-Dispatch`**（尚未派发给 Codex），待用户完成 Git 最终软件冻结打标与个人架构复盘后正式放行。
