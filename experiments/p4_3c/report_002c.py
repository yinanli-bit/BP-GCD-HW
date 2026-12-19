"""Generate the decision record from the rows exported by compare.py."""
from planner import OUT,CODES

def render(main,abl,low,programs):
    group={(r['code'],r['variant'],r['K']):r for r in main+abl}
    primary=[r for r in main if r['K']==1]
    b,t,u=[group['gross',v,1] for v in ('Baseline','Tier1','Tier2')]
    good=all(not r[k] for r in main+abl for k in
             ('conflicts','raw_hazards','war_hazards','init_handoff_conflicts','reuse_conflicts',
              'bit_exact_mismatch','allocations','ge'))
    assert good and t['gain_II_pct']>=20 and t['gain_qbp_pct']>=20
    assert all(r['delta_LUT6']<=500 and r['delta_BRAM36']<=1 and r['delta_DSP48E1']==0 and
               r['rtl_days_max']<=1 for r in main if r['variant']=='Tier1')
    assert u['routing_risk']=='high' and u['rtl_days_min']>2
    assert t['bank_stalls']==0 and t['layer_drains']==17 and t['per_iter']==311
    assert all(not any(l['gap_before'] for l in programs[c,'Tier1']['layers']) for c in CODES)
    lines=[]
    put=lines.append
    def table(fields):
        put('| '+' | '.join(fields)+' |')
        put('|'+'|'.join(['---']*len(fields))+'|')
    def row(*args):
        put('| '+' | '.join(map(str,args))+' |')
    def gain(old,new,key):
        return f"{100*(1-new[key]/old[key]):.2f}%"
    put(f"""# TASK-002C 评审结论与复现实验

**建议采纳 Tier 1，维持 K=1。Tier 2 本轮 Reject，保留作论文消融。** Baseline 保留为回归对照。此处只给出并入建议，未改冻结架构、TASK-003 草案或任何 RTL。

Gross 的四路方案每轮节省 223 拍，其中 96 拍来自消除银行拆拍，127 拍来自排空缩短。QBP 满轮及 K=1 整机 II 同降 **{t['gain_II_pct']:.2f}%**。最坏端到端 L 下降 {gain(b,t,'L_e2e_worst')}，低噪平均 L 下降 {gain(b,t,'L_e2e_avg_p003')}。这一档已经达到每行独立取数、固定写回偏移、末层完整排空下的 Gross 四路下限。建议优先给 RTL 验证留时间。

**口径**　采用 [阶段一先行备忘](REBUTTAL_TASK_002C.md) 里的写回边界。周期来自离散排程和整数模型，所有资源均为 XC7Z020-2CLG400I 解析估算，工期为相对同一套基础 RTL 的判断。没有 Vivado 综合或布线数据。写入范围遵守本轮用户的双目录限制，先行备忘在本目录，编译和中间轨迹在 experiments/p4_3c 内的临时目录，退出即清理。

## 一　主表

每轮四项依次为无银行冲突的行取数下限、实际额外拆拍、排空、综合征。lookup 拍数等于前两项之和。利用率以有效边数除以发射拍数和车道数的乘积，不把初始化、空泡和综合征算作发射。L 自接收输入起算，单位均为拍。
""")
    table(['码','方案','init','每轮分解','每轮','lookup','交接','QBP 最坏','利用 / 空置','写→读最小拍差','Z 余量'])
    for r in primary:
        split='+'.join(str(r[k]) for k in ('base_beats','bank_stalls','layer_drains','syndrome'))
        row(r['code'],r['variant'],r['init'],split,r['per_iter'],r['lookup_beats'],r['transfer'],
            r['L_qbp_worst'],f"{r['lane_utilization']:.1%} / {r['lane_idle']:.1%}",
            r['min_read_after_write'],r['z_margin'])
    put('\n两种 K 共用同一前端轨迹，后端 L、II 取自固定的 b1_k1_ports_e2e.csv。完整 18 行同表见 [c1](c1_qbp_speedup_compare.csv)。\n')
    table(['码','方案','K','最好 L','最坏 L','平均 L 0.03','平均 L 0.10','GCD II','整机 II','瓶颈','连触发需限速'])
    for r in main:
        row(r['code'],r['variant'],r['K'],r['L_e2e_best'],r['L_e2e_worst'],
            f"{r['L_e2e_avg_p003']:.2f}",f"{r['L_e2e_avg_p010']:.2f}",r['II_gcd'],r['II_e2e'],
            r['bottleneck'],r['throttle_cycles'])
    put("""
记固定开销 F = init + transfer，每轮 C。最好 L = F + C，满轮 Q = F + 6C，最坏 L = Q + L_gcd，平均 L = F + avg_iter × C + trigger_rate × L_gcd。早退仍按冻结口径收取 transfer。满载 II = max(Q, II_gcd)。每码使用各自的统计，不跨码或跨 p 合并。

连续 24 个触发帧按 II 接收，单帧 FIFO 不积压。限速列是下一帧比前端满速晚接收的拍数。可在触发后按 max(0, II_gcd − Q) 保留冷却时间，下一次后端请求至少要再跑完整 Q 拍。若上游无视背压，在 GCD 受限时连续满速推入，等候可能无界。表中延迟不含上游等候，平均值也不代表任意负载下的排队响应。

### 工作负载与种子
""")
    table(['码','p','seed','N','平均迭代','触发率','来源'])
    for c in CODES:
        r=group[c,'Baseline',1]
        for p,suf in [('.03','003'),('.10','010')]:
            row(c,p,*[r[k+'_p'+suf] for k in ('seed','N','avg_iter','trigger_rate')],
                'b1 冻结列' if suf=='010' else ('b2 冻结表' if c=='gross' else '冻结整数前端补跑'))
    put(f"""
Gross 低噪采用任务单展示精度 1.25533。原 CSV 为 {low['gross']['csv_avg_iter']}，由此引入的平均 L 差异最多 0.001602 拍。R9 / R13 补跑各 50,000 帧，触发 {low['r9']['trigger']} / {low['r13']['trigger']} 帧。只统计冻结 QBP 的负载，未调参或重跑 LER。排程先锁定，复核集不参与筛选。

## 二　回看阶段一的四个问题

### 1　哪些银行值得移动

每个时刻先按 APP 库把行内的边分拍，C2V 私有银行按发射顺序循环均分。发射包以 C2V 库作车道号，携带有效位、C2V 行地址、APP 库和地址。初始化各库用局部地址并行广播先验或写零，按各库有效深度屏蔽尾项。硬判按 APP 存储位置锁存，综合征连线在生成时按逆映射固定。没有额外在线按位查表。

Tier 1 对每组四个物理位做置换，地址保持 j 整除 4。Gross 只需两个 12 项周期，分别覆盖两个 72 位块。固定首组消除库标号对称，枚举其余位置的四元排列，一旦某行对一库有第三个访问就剪枝。下列两组循环表恰能使所有行的最大重数为 2。

- 前 72 位用 `{programs['gross','Tier1']['APP_bank'][:12]}`。
- 后 72 位用 `{programs['gross','Tier1']['APP_bank'][72:84]}`。

R9 / R13 用固定 82031 的组内交换搜索减拆拍，保留奇数长度末组。未证明表面码达到全局最优。EdgeOnly 保持 j mod 4，仅在存储方面移动 C2V，也启用相同的层间优化。Global 为一种不约束四点交接的全局映射实例，遇到同库须拆开，收齐再按物理序交接。下表采用 K=1，另见 [两种 K 的消融数据](c5_ablation.csv)。
""")
    table(['码','方案','拆拍','排空','每轮','交接','QBP 最坏','平均 L 0.03','II','ΔLUT6'])
    for c in CODES:
        for v in ('EdgeOnly','Tier1','Global'):
            r=group[c,v,1]
            row(c,v,r['bank_stalls'],r['layer_drains'],r['per_iter'],r['transfer'],r['L_qbp_worst'],
                f"{r['L_e2e_avg_p003']:.2f}",r['II_e2e'],r['delta_LUT6'])

    put(f"""
只移动 C2V 时三个码的拆拍数均原封不动，改善来自行序与排空。全局映射在 Gross 上每个交接字都要两拍，且没有更短的迭代。表面码全局映射略降平均 L，但 K=1 的 II 与受限置换相同。统一四点交接可省跨拍拼字和地址控制。

### 2　什么时候可以跨层

lookup 在 t 发出，APP / C2V 在 t+2 请求，t+4 返回，写在 t+O。O = 4 + (pad−1) + 11 + 1。下一次同址 lookup 在 u 发出须满足 u+2 > t+O。SDP 同库同拍最多一读一写，地址必须不同。写流整体平移，固定 O 还避免了短行抢长行的写口。检查回包到来前没有写覆盖。

层集合及其顺序沿用冻结 XZ 着色。每层按最早可发时刻排序，在并列项和首层次序上试排。对每个共享位，取“上次写回拍 + 1 − 下层无等待时的实际读请求拍”的非负最大值，覆盖所有尚未退休的层。独立检查器对指定行序重新计算这个最小值。六路的跨层总和没有全局最优保证。

Gross 从 pad=3 到 2，若八层都排空，只会把 144 降到 136。现在前七个边界均不需等待，末层保留 17 拍，再用 6 拍检查。三个码的 Tier 1 都可连续递增 lookup 地址到末层，用流水携带行号、轴、有效位，只需末端计数，不设运行期仲裁。Gross 六路每层只有 18 个发射拍，O=16，层前空拍依次为 `{[l['gap_before'] for l in programs['gross','Tier2']['layers']]}`，连同末尾 16 拍共 43 拍。最紧的同址读仅晚于写 1 拍，不能一律删空拍。

### 3　六路的硬件成本

以下增量相对同码同 K 的冻结 TOTAL。BRAM 按 BRAM36 等效，FF 与 LUT6 均为解析估算。完整分项和 K=2 见 [c2](c2_budget_delta_7020.csv)。
""")
    table(['码','方案','包宽','Δ LUT6 / FF / BRAM / DSP','K=1 LUT6','占比','FF','BRAM','DSP','布线风险','额外工作日'])
    for r in primary:
        change=' / '.join(str(r['delta_'+k]) for k in ('LUT6','FF','BRAM36','DSP48E1'))
        row(r['code'],r['variant'],r['packet_bits'],change,r['LUT6'],f"{r['LUT_pct']:.1f}%",
            r['FF'],r['BRAM36_eq'],r['DSP48E1'],r['routing_risk'],
            f"{r['rtl_days_min']}–{r['rtl_days_max']}")
    put(f"""
- **四路**。各交接字同址，复用 APP 读开关。每字 8 位选择，最多 43 个字。ROM 与模式选择各 8 LUT6、两级选择对齐 16 FF，计数与有效位预留 32 LUT6 / 24 FF。合计 +48 LUT6 / +40 FF。若交接另做一组 4×4 读开关，按每位 1 LUT6 再加 156，仍低于 +500。估算以单码固定布线为前提，未计多码运行时切换。
- **六路**。Gross 发射包 82→116 位，车道字段为地址位加有效位，另有行号和 6 位控制。各码均不超过 144 位、深度不超过 512，仍用两块 BRAM36。新增两个 39 位 APP 库和两个 10 位 C2V 库，合计 +2 RAMB36E1、+2 RAMB18E1。常量 ROM 从 8 份变为 12 份，新增 4×14×4=224 LUT6。四点交接仍按物理序，每拍由静态描述符指定六个库的地址、使能及四个输出选择。
- **布线风险**。按通用双向 39 位开关，4 选 1 约一 LUT6，6 选 1 约两 LUT6 加一级 MUXF7。差额 2×39×(6×2−4)=624 LUT6。其余按冻结每车道公式扩两路，保留六边上下文与原有 marginal。Gross 同时送入六条边，最小和次小归约的扇入与原六边行相同，单位拍布线更密。6×6、ROM 级联与跨 BRAM 列的地址和选择扇出放在一起，判为高风险。专用对齐可能化简部分选择，本次没有用这一潜在收益抵扣预算。
- **空置和工期**。表面码行重 4 时空 1/3，加上边界行，R9 实际空 40.0%，R13 空 38.1%。相同参数化模型可以兼容。四路只改表和交接选择，估计 0.5–1 天。六路还要验证新增通道、六入四出、行上下文、边界及布线，估计 3–5 天。工期是增量判断，未含基础 RTL 开发。

### 4　整机是否值得

Gross 由 Tier 1 升到六路，K=1 低噪平均 L 进一步降 {gain(t,u,'L_e2e_avg_p003')}，高噪降 {gain(t,u,'L_e2e_avg_p010')}，整机 II 降 {gain(t,u,'II_e2e')}。前端少 780 拍，整机间隔仅少 344 拍，其余 436 拍被 GCD 限制。R9、R13 的 K=1 整机 II 没有再降。Gross 六路配 K=2 可到 1,340 拍，但总预算 {group['gross','Tier2',2]['LUT6']:,} LUT6，超过 55% 线。四路改 K=2 仍为 2,120 拍。

| 采纳条件 | 结论 |
|---|---|
| Tier 1 等价和端口 | 通过，逐项记录见 c6 |
| Tier 1 Gross 满轮和 II 降幅 ≥20% | 通过，两项均 {t['gain_II_pct']:.2f}% |
| Tier 1 增量 ≤500 LUT6、≤1 BRAM36、0 DSP | 解析估算通过，+48 / 0 / 0 |
| Tier 1 静态控制和 ≤1 天 | 预计通过，无动态仲裁 |
| Tier 2 整机净收益 | 有，主要体现在 Gross 延迟 |
| Tier 2 Gross ≤55% 且无明显布线红灯 | 未通过，K=1 仅 {u['LUT_pct']:.1f}% 但宽开关高风险 |
| Tier 2 兼容性及 ≤2 天 | 功能兼容，预计超期 |

## 三　验证范围与复现

在仓库根目录运行 `bash experiments/p4_3c/run_p4_3c.sh`。使用 .venv，校验 p4-3b-task002b-pass / de9039b，冷编译两份程序。运行前后检查 reference.sha256、results.sha256、两个冻结目录组的 Git 差异及全文件摘要。[运行日志](p4_3c.log) 和 [验证明细](c6_evidence.json) 保留证据。

1. 每码冻结实帧取 p=0.10、seed=82031、从帧 0 起的首 24 个真实触发，连续送入，另用全零综合征做一轮早退。三主方案和两种消融复用同一批帧。每码每排程 145 轮，按原行序的冻结 Engine 逐轮比较全部 APP、C2V、硬判、综合征是否匹配和退出轮。新执行器按物理库地址取样，使用排除本边的最小值计算，固定拍写回。
2. 每码每排程 24 个触发检查双轴硬判、u8.4 ρ、3,072 个 PW 与候选字、24 个 winner。完整输出与单独编译的 p4_3b 轨迹逐字节相等，Gross 另对照 b1_rom_equiv.json 的摘要。独立重建 PWL 结点，按 4×(39+1+8) 位打包、解包并重算两轴。早退无 GCD 调用。K 两行共享功能验证，后端沿用冻结周期，未重新验证后端 RTL。
3. 逐拍验证 1–6 轮每个退出模板的初始化、lookup、读写、数据返回与交接，末次回复恰在下一帧前。将模板按 II 平移，连续 24 帧检查 FIFO、共享软计算口和 Z 的 tick+3 < init。每个主方案和消融均为 0 端口冲突、0 RAW/WAR、0 初始化及交接冲突、0 比特差异。故意构造的 C2V 同库双访问、六路边界少 1 拍均被拒绝。
4. 在线阶段只接收图、固定表、先验和综合征。真值与随机数仅用于离线产生输入。两程序链接 malloc、calloc、realloc、两类 new 和消元符号拦截，allocations=0、ge=0。样本验证与端口模型不能替代 RTL 时序收敛。
5. [四路排程](c3_tier1_schedule.json) 和 [六路排程](c4_tier2_schedule.json) 的 APP / C2V 数组以物理位或边号为索引，边按 X 后 Z、行内列号递增。stream 为相对迭代起点的 [发射拍, 行号, 边号列表]，空拍隐含。layers 保存固定层集合内的行序和层前空拍，handoff 按物理字列出每个读拍的位号。地址、行、边和拍号均从 0 起算。
""")
    (OUT/'P4_3C_QBP_SPEEDUP_REPORT.md').write_text('\n'.join(lines))

