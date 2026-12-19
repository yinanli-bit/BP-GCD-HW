"""Render the release note from the point estimates and independently replayed timings."""
from infra import OUT,BUILD,digest
from frontend import label,PLANS
from quant import matching,RHO,WIDTHS
from matrices import DIGEST


def table(columns,rows):
    out=['| '+' | '.join(columns.split())+' |','|'+'---|'*len(columns.split())]
    for row in rows:
        assert len(row)==len(columns.split()),(columns,row)
        out.append('| '+' | '.join(str(x) if x!='' else '—' for x in row)+' |')
    return '\n'.join(out)+'\n'


def pct(x):
    return '—' if x=='' else f'{100*x:.4f}'


def dec(x):
    return '—' if x=='' else f'{x:.4f}'


def ci(d):
    return f"{dec(d['low_pp'])} 至 {dec(d['high_pp'])}"


def scores(rows):
    return table('阶段/种子 码 p 配置 N 错 direct miss hit_wrong LER% Wilson95% 收敛% 触发数 触发% 轮数 repair new Δpp 配对95%pp',
        ([d.get('stage',d['seed']),d['code'],d['p'],d['method'],d['N'],d['errors'],d['direct'],
          d['miss'],d['hit_wrong'],pct(d['LER']),pct(d['lo95'])+' 至 '+pct(d['hi95']),
          pct(d['bp_convergence']),d['trigger'],pct(d['trigger_rate']),dec(d['avg_iter']),
          d['repair'],d['new'],dec(d['delta_pp']),ci(d)] for d in rows))


def write_report(floor,winner,front,quant,base,cycles,modules):
    cfg,rho,a,b,extra=quant
    name=label(winner)
    assert winner==(1,6,8,6) and cfg==(10,5,3,3) and rho=='u8.4', 'new specification requires review'
    lines=[]
    put=lines.append
    totals=[d for d in modules if d['module']=='TOTAL']
    assert len(totals)==5
    selected=[d for d in front if d['winner']]
    hold=matching(b,cfg,rho)
    assert len(hold)==7 and all(d['passed'] for d in hold)
    assert all(d['LUT6']<39900 and d['BRAM36_eq']<84 for d in totals if d['code']!='u13')
    put(f"""# TASK-002 ｜ P4-3 软件冻结与 XC7Z020 准入报告

**结论**　四道规定门均 PASS。建议进入 TASK-003 独立验收后的最小核布局布线摸底。U13 的资源和 U9 的补充精度样本标为 WARNING。这里的通过范围限于码容量噪声、理想综合征、冻结整数模型与周期模型。尚未进行 RTL、综合或布线。

|门|决定|主要证据|
|---|---|---|
|2.1 PASS|保留 Gross B128|探索曲线单调。独立 p=0.10 比同预算 qOSD-7 少错 142 帧|
|2.2 PASS|{name}|Gross p=0.10 后处理触发相对减少 54.14%，平均轮数减少 40.19%|
|2.3 PASS|10 位消息，13 位 APP 和 V2C，5 位小数，ρ 用 {rho}|独立 7 点最大 LER 增量 {max(d['delta_pp'] for d in hold):.2f} pp，不切备胎|
|2.4 PASS|主攻 K=2，另列 K=4|8 组时序，逐组 24 帧真触发和 3 个强制锚点，0 冲突、0 RAW、0 差异|

**冻结边界**　Stream-7020-QLDPC 候选 B。双轴同时工作，K=2、P=S=8，每拍扫一位，j_fold=4，QC_ENABLE=0。每轴 16 基选 8，每基按 8 组各留一个。Gross 用 128 探针，其他用 64。双轴合并后全局 128 个 PW，按 `(popcount(X OR Z), 原始序号)` 选最小。无软评分、在线消元、动态分配或真值输入。

## 1　同帧低噪声检查

Gross 的 HX 和 HZ 均为 72 行、秩 66、行重 6、列重 3。验证正交性、6 条依赖关系及 12 对逻辑算符。HX SHA256 为 `{DIGEST[0]}`，HZ 为 `{DIGEST[1]}`。

统一 Flooding FP64、8 轮、α=5/8。23 万条帧记录均逐帧核对 BP 错误、是否触发及迭代数，新实现还逐帧比对冻结后验与硬判。未匹配综合征必然 BP 错。老仓只读程序覆盖全部触发帧的 LCOSD。表中各译码器列为**全帧错误数**，末两列为 B128 FP64 相对 qOSD-7 的差值和区间。""")
    put(table('种子 p N 触发 FP64 u8.4 OSD0 qOSD7 qOSD10 LCOSD Δpp 95%pp',
          ([d['seed'],d['p'],d['N'],d['trigger'],*[r['errors'] for r in floor[i:i+6]],
            dec(d['delta_pp']),ci(d)] for i,d in enumerate(floor) if i%6==0)))
    put(f"""p=0.02 的 50,000 帧有 {floor[0]['trigger']} 次触发，FP64 与 u8.4 均为零错，miss 均为零。Wilson 双侧 95% 上界为 {pct(floor[0]['hi95'])}%。随 p 下降未见提前翘平，零错样本仍不足以排除更低的错误平层。复核 p=0.10 的 FP64 错误中，direct / miss / hit_wrong 为 1 / 589 / 249。与 LCOSD 的 689 错仍有差距，不能宣称全面领先。

## 2　调度与冲突

只在 82031 上筛选。对照 Flooding 与 Serial-Row，分层试验覆盖 X 后 Z、交织、三种 α、三种 γ、6 / 8 / 12 轮的 14 个离散组合。配置名末三数依次是 α 分子、γ 分子（均除 8）和轮数上限。串行只用于算法比较。触发降幅检查 Gross 0.07 或 0.10 至少 20%。R9、R13 各点触发与平均拍数均不得增加。各点配对下界须 ≤0，p≤0.07 时 LER 与 direct 增量还各限 0.10 pp。硬件检查包括 0 冲突和 ΔLUT6≤1500。在同时达标者中，最小化各点平均 QBP 周期比的最大值。未用独立集选择。

下表每列由实测触发与轮数计算。负变化表示下降。""")
    def sched():
        for d in selected:
            ref,serial=[r for r in front if r['code']==d['code'] and r['p']==d['p'] and r['kind'] in (0,3)]
            yield [d['code'],d['p'],pct(ref['trigger_rate']),pct(serial['trigger_rate']),pct(d['trigger_rate']),
                   pct(d['trigger_change']),dec(ref['avg_iter']),dec(serial['avg_iter']),dec(d['avg_iter']),
                   pct(d['iter_change']),dec(d['QBP_ratio']),dec(d['direct_delta_pp']),dec(d['delta_pp']),ci(d)]
    put(table('码 p Flood% 串行% 分层% 分层触发变化% Flood轮 串行轮 分层轮 轮数变化% 周期比 Δdirect_pp ΔLER_pp 95%pp',sched()))
    put("""Gross p=0.10 的分层直接误判从 0 增到 15，联合错误从 857 降至 765。Serial-Row 触发 21.58%，平均 4.5577 轮。表面码后处理依然频繁，尤其 R13 和 U13 在 p=0.10 超过九成。

行按 HX 再 HZ 编号。Gross 每轴按两维循环移位奇偶分四色，每色 18 行。表面码逐连通分量二着色。逐色检查行支持互斥。每拍一个行上下文，最多四条边，C2V 按边号模 4，APP 按物理位模 4。离线首次适配把银行重复请求移到后续拍，表内“拆拍”为相对每行向上取整的额外拍数。跨层等待最慢一拍写完。层内同址不重访，层间无旁路依赖。着色、行序、每层起止及排空见 [着色表](g22_qbp_coloring.csv)。

分层撤掉 V2C RAM，省两块 BRAM36。筛选按 10 位代理给差分更新与控制预留 480 LUT6。冻结后按 A=13、q=10 更新为 4×(8A+q)+12q=576，另把两向 APP 交换网络 4×6A=312 全算作新增也仅 888。该差值按同位宽前端比较，整机另计 PWL、查表、硬判及地址控制。""")
    put(table('码 边数 色数 查表拍 拆拍 排空 综合征 每轮 初始化 交接',
              ([d['code'],d['edges'],8 if d['code']=='gross' else 4,d['lookup_beats'],d['bank_stalls'],
                d['layer_drains'],d['syndrome'],d['L_qbp_per_iter'],d['L_qbp_init'],d['L_qbp_transfer']]
               for d in base if d['K']==2 or d['code']=='u15')))
    put("""## 3　整数冻结

Stage A 固定调度后比较位宽。优先减少未通过点数，再按触发和 LER 正向增量中最差的门槛占比排序。占比小于 50% 时等价，优先窄消息，再比较最大不一致比例和小数精度。只有 82031 参与排序。各点统计没有合并。表中借用复核门槛检查探索集，失败配置保留。""")
    def screen():
        for choice in WIDTHS:
            ds=matching(a,choice,rho)
            q,f,g,v=choice
            d=ds[0]
            yield [q,f,q+g,q+v,sum(1-r['passed'] for r in ds),dec(max(r['delta_pp'] for r in ds)),
                   d['trigger'],pct(d['Q_APP_sat_rate']),pct(d['Q_LAMBDA_sat_rate']),int(choice==cfg)]
    put(table('消息位 小数 APP位 V2C位 未过点 最差Δpp Gross0.03触发 APP饱和% λ饱和% 选中',screen()))
    put(f"""统一 10 位、4 位小数在 Gross p=0.03 的触发从 15 增至 499。APP 被截断后再减旧 C2V 会损失信息。只扩 APP 仍会在 V2C 饱和时破坏四元差值。两处都加 3 位保护，保留窄 C2V。相较 10 位方案，三分量 APP 从 30 位变为 39 位，四银行合计从 2 到 4 块 BRAM36。V2C 仅为临时量。探索锁定文件 [g23_lock.json](g23_lock.json) 的 SHA256 为 `{digest((OUT/'g23_lock.json').read_bytes())}`。B 阶段只复核这一前端，因低噪声 ρ 饱和而预留三种同前端出口。

- CH 由离线信道先验就近偶数舍入。CH、LAMBDA、C2V 采用有符号 10 位，APP、V2C 用有符号 13 位，均为 5 位小数，对称截幅，负端不使用最小补码。每行先减旧消息，再算外信息。最小与次小决定逐边幅度，符号由校验奇偶与测量值决定。α=3/4 用移位加减实现，γ=1。立即按抗对易分量更新 APP。相同后验按 I、X、Y、Z 顺序取首个最小值。
- SWT 以 0 和三个 APP 的最小值为公共偏移，减后用无符号 13 位。soft(x,y) 为 min(x,y) 减修正项。两处共用 32 段整数 PWL，步长 1/4，Q14 截距按 `round(2^14 log(1+exp(−k/4)))` 离线产生，第 32 个端点强制零，差值 ≥8 时修正为零。段内插值、输出降精度均为最近偶数舍入。保留 Q14 到两项之差后再舍入。SWT 公共偏移在差值中精确抵消。硬判用未降精度的符号，ρ 取绝对值后舍入和截幅。
- ρ 用 u8.4，上限 255/16。以 1/16 为整数单位，基风险累加 max(0,64−ρ)，选取最小的 8 个 (风险,基号)。S 取最小 12 个 (ρ,位置)，D 取受影响枢轴中最大的 12 个，按冻结规则置换头三项。J 以 4 项折叠累加 24 项，组内平局取较早探针。每轴 loss 最多 n×255，含位置的键用 t=8+ceil(log₂ n)。整数模型用 int 容纳中间结果。风险至多 211×64，局部分数至多 24×255，最大损失不超过 421×255，哨兵为 2²⁸。备用 u9.4 增 0 块、u12.7 增 4 块 BRAM36（K=2，仅 ρ 存储）。
- 计数器按运算输出计数。CH 每帧 3n 项，APP 和 V2C 在分层中每边 3 项，λ 和 C2V 每边各一项。SWT、REL 只在触发时各记 4n、2n。zero 包含真零与量化零，to_zero 仅计入舍入前非零、舍入后为零的项。SWT 的最小值自然为零。CH 输入已离线量化，本组没有非零先验被舍成零。

**独立复核**　触发基准低于 10% 时限制绝对增量 0.5 pp，其余点限制相对增量 2%。LER 增量不得超过 0.15 pp 且配对下界 ≤0。表中触发变化同时列出两种单位。""")
    put(table('码 p N 错误 触发数 触发% Δ触发pp 相对变化% ΔLERpp 95%pp ρ项数 饱和% 零% 非零转零% 结果',
          ([d['code'],d['p'],d['N'],d['errors'],d['trigger'],pct(d['trigger_rate']),dec(d['trigger_delta_pp']),
            pct(d['trigger_change']),dec(d['delta_pp']),ci(d),d['Q_REL_count'],pct(d['Q_REL_sat_rate']),
            pct(d['Q_REL_zero_rate']),pct(d['Q_REL_to_zero_rate']),'PASS' if d['passed'] else 'FAIL'] for d in hold)))
    put("""**低噪声保留风险**　复核 p=0.03 的 20,000 帧仅 7 次触发，ρ 饱和 97.92%，p=0.05 为 67.53%。规定的触发和 LER 均达标。任务单没有给饱和或归零单设数值门限，不能由此称这些数值低或已证明无损。u9.4 与 u12.7 也通过复核，无需换挡。

**U9 WARNING**　U9 与 U15 没有规定的 Stage A/B 点。为计算平均周期，在锁定后分别补跑 82031、p=0.10、5,000 帧，记为 X，未参与选型。U9 的 u8.4 从 95 错升至 104 错，增量 +0.18 pp，配对区间 [−0.0826,+0.4377] pp。104 错中 98 起为命中后选错。若套用正式点估计门槛会失败。建议后续单独预注册复核，保留本次冻结结果。""")


    put("""## 4　周期账本与回放

所有 L、II 均以时钟周期计。从接收完整测量综合征到内部恢复向量可用，假定下游持续就绪。直接结果和后处理结果各带帧标签，允许独立交付。外部搬运、强制按序输出和主机背压不在边界内。不能由本表推出器件频率或绝对时间。

1. QBP 启动并行清 C2V 与装载 APP，耗时 max(⌈边数/4⌉,I)，I=⌈n/4⌉。第 t 拍发边表请求，t+2 取边再读数据，t+4 取 APP/C2V。层内行的最大拆分长度记为 H。每层最后一个读请求后排空 4+(H−1)+11+1 拍。11 拍计算分配为去旧 1、soft 3、最小树 3、符号归一化 2、差分更新 2。依赖 DSP 与局部布线的实际时序，仍须 P&R。每轮末硬判综合征与 OR 归约决定早退。交接预留 I+2 拍，直接成功也预留此窗口。
2. GCD 从完整后验帧入队开始计。所有 RAMB36E1 / RAMB18E1 读均满足 `data_valid_tick = issue_tick + 2`。交接 FIFO 读 t，风险掩码 t+10 发、t+12 有效并写 ρ。T0 从 I+15 连读 m 列。front=I+12+max(14,m+6)+2。B 在位 j 同拍读 scan_mask 与 ρ，掩码返回再读 G，G 返回再经过两拍路由。B=n+18，D 开头另占 G 端口重读 12 列，第 0 至 11 拍发，第 2 至 13 拍到。第 14 拍起读 ρ，第 16 拍起写 delay，D=n+32。
3. J=30+(U/8)×12，每批含 tails 两拍、投影与查表三拍、四项折叠六拍、保留一拍。E 同拍发 delay 和 ρ 读，分块写 list，E=n+10。T=max(B+12,D,J,E)。delay 双缓冲覆盖前须满足 2T>lag=D−16+J，回放还检查未退休的读。K=2 使用独立 ρB 副本，K=4 用三个 ρDE 槽。每轴 12,870 种基集合枚举分波，每组 G 同拍至多两读。
4. 每波两轴分别按 (loss,t,g) 折叠，先做 8K 路局部树，再和已保留项比较。锚地址为 8g+t，平局按逻辑 t、g 顺序，不能改按物理槽号。波间隐藏先前的比较，只在末波加 ⌈log₂(8K)⌉+1 拍。C=⌈n/16⌉，预读 list 的 0、1 和锚点，special 在发读后第 3 拍写入，预取 3C+4。PW 阶段为 16C+13，赢家再读 C+4。每个结果逐项比较 128 个权重、首个最小索引和两轴输出字。
5. GCD 延迟为 front+(8/K−1)T+B+D+J+E+W，II 为 max(front,W,8T/K)。最坏整机延迟为 QBP 满轮加 GCD，II 取满轮 QBP 与 GCD II 较大者。单上下文时任意两个触发帧完成间隔不小于一次满轮 QBP，即便中间有早退也如此。连续 24 次满轮完成无排队。峰值一帧 I 个 156 位数据拍，另存综合征及标签，FIFO 取三块 72 位宽 RAMB36。平均延迟为初始化 + 实测平均轮数×每轮拍数 + 交接 + 实测触发率×GCD。
""")
    put(table('码 K front B D J E T W lag 2T−lag 每轮 QBP最坏 GCD GCD_II 最好 最坏 整机II FIFO拍',
          ([d[k] for k in 'code K front B D J E T W lag slack_2T L_qbp_per_iter L_qbp_worst L_gcd II_gcd L_e2e_best L_e2e_worst II_e2e fifo_peak_beats'.split()] for d in base)))
    put('### 逐点平均延迟')
    put(table('码 K 阶段 种子 p N 轮数 触发% QBP平均 整机平均',
          ([d['code'],d['K'],d['stage'],d['seed'],d['p'],d['N'],dec(d['avg_iter']),pct(d['trigger_rate']),
            dec(d['L_qbp_avg']),dec(d['L_e2e_avg'])] for d in cycles)))
    put("""物理端口检查按时间顺序复核标签、地址、读写冲突、数据可用拍和覆盖。QBP 按实际 ROM 指令独立重算最终 APP 与 ρ，每个实例检查零综合征首轮早退、全部出口时刻和 24 个真实触发帧。GCD 用同一批 82031、p=0.10 的触发帧压至最小 II。整数列表也在计分区以同输入的二进制精确分数对照冻结搜索。额外三帧使用整数黄金候选，反向置换槽位并注入锚点比较键，强制 0（全部同权）、1、63 和最拥挤银行，单列为构造测试。它们不计入 LER。""")
    put(table('码 K 帧 早退 APP ρ 锚点 PW 赢家 构造锚点 构造PW G峰值 冲突 RAW 差异',
          ([d[k] for k in 'code K frames early_checked app_checked rho_checked anchor_checked PW_checked winners_checked forced_anchors forced_PW G_peak conflicts raw_hazards mismatch'.split()] for d in base)))
    put("""[逐库表](g24_memory.csv) 列首末读请求及返回拍、访问量和每银行峰值。QBP 时间为单帧局部时间、次数乘 24。GCD 时间从首帧就绪计起，含首帧就绪前的交接写入。V2C 已撤，零读写。完整端口请求在 `build/p4_3/*.ports`、`*.qbp_ports`，另有 `*.ports.forced`。周期 CSV 中每个 (码,K) 的回放证据随平均点重复列示，不得把重复行当作独立回放。

## 5　资源与 TASK-003 建议

XC7Z020 -1 的中心值按逻辑结构、原语端口形状与并行份数估算。[模块预算](g24_budget_7020_p4_3.csv) 含逐项公式、RAMB18/36、CARRY4、DSP48E1 和 ±25% 工程带。该带仅作敏感性分析。按中心值检查 LUT6<39,900、BRAM36 等效<84。K=4 仅列中端 UltraScale+ 对照，不作为 7020 安装目标。""")
    put(table('码 LUT6 ±25% LUT占比% FF 18K块 36K块 36K等效 DSP 折叠省LUT6 折叠省FF 标记',
         ([d['code'],d['LUT6'],f"{d['LUT6_lo']:.0f}–{d['LUT6_hi']:.0f}",f"{d['LUT_pct']:.2f}",
           d['FF'],d['RAMB18E1'],d['RAMB36E1'],d['BRAM36_eq'],d['DSP48E1'],d['anchor_save_LUT6'],
           d['anchor_save_FF'],d['risk']] for d in totals)))
    put("""原锚点按两棵 64 路树计 126 个比较器，现为 2×(15+1)=32 个，连标签比较计入后的净省为 126(2t+6)−32(2t+12)。FF 净省包含撤销双缓冲 64 路 loss。BRAM 输出寄存器位于原语内部，外部标签、选择与对齐另列 DOA_REG_align。QBP 与边缘化器共预算 60 个 DSP，J 与 E 再用 64 个。U13 的 98 块 BRAM36 与 44,545 LUT6 均超过主攻目标，+25% 上沿还超过器件 LUT 总量。四个主攻点也有上沿越过内部预算的风险。

**建议首个骨架**　用 Gross 的 n=144、每轴 m=72/r=66/f=78、864 条边、8 色、两组 G、B128，复用同一参数化结构复核 R13。保留前述定点格式、双拍读、4 条边通道、全套端口深度和帧标签，禁止常量空载优化。K=4 在 Gross 少 443 拍最坏延迟，II 仍为 3458，暂不增加 AX7020 并行度。

1. J 的 32 条探针通道和三轮松弛表是 LUT 压力最大的组合。先查六选一、头表旁路与折叠反馈的扇出及 DSP 映射。
2. D 的四套 13×n 转置与 G 宽总线会争用布线。优先验证共享选择能否打包 LUT6_2，检查选择线复制和跨 BRAM 列延迟。
3. QBP 的 APP 双向交换、PWL 插值、最小值归约和写回路由决定整机 II。首轮 P&R 应保留真实查表与寄存边界，重点核实三拍 soft 与跨层排空。若增加流水级，必须重放端口模型。

## 6　复现和统计约定

在仓库根目录执行 `bash experiments/p4_3/run_p4_3.sh`。入口激活 .venv，在隔离副本运行 quick，在根目录前后复核冻结摘要。每点按 1,000 帧冷分片，默认 8 个并发工作进程，复现单线程调度可用 `P43_WORKERS=1 bash experiments/p4_3/run_p4_3.sh`。每片从记录的首帧独立生成，不读取前一次分片作为计算输入。分片目录下 sha256.txt 依次为文件名、原始记录与压缩记录摘要。完整日志见 [p4_3.log](p4_3.log)。入口最后在终端打印已关闭的日志哈希，避免自引用。

在线核心仅接收矩阵派生 ROM、先验、测量综合征和调度参数。整数路径在 `fixed_core.hpp`、`qbp.hpp` 的整数模板与 `integer_gcd.hpp`，后者按冻结 stream 模型扩展 B128。浮点先验生成、真值计分和与冻结搜索的等价性复核均在核心之外。两个程序都拦截 malloc、calloc、realloc、new、new[] 和 binary_matrix_systematize，在线计数均为零。老仓只在 2.1 调用现成可执行文件。

各 p、码、种子单列，绝不合并共享前缀。复用 `experiments/run.py::estimates` 的 Wilson 95% 和等尾 97.5% Clopper–Pearson 反演，对 repair 与 new 作 Bonferroni 覆盖。Δpp=100×(new−repair)/N。检验的是点估计增量与配对下界，不对区间上界附加门槛。2.1 以 qOSD-7 为对照，另附相对 FP64 列。老程序只给最终错误标志，未暴露的列表分解和后处理计数留空。2.2 对照 Flooding。2.3 对照同调度 FP64。A、X 为 82031，B 为 943817。Q_CH 到 Q_REL 的 count、sat、zero、to_zero 逐列保留在每个统计 CSV 中。百分比在报告中按百分数列示，CSV 的率为 0 到 1，pp 字段为百分点。""")
    put(table('阶段 分片数 清单SHA256',([n,len(p.read_text().splitlines()),digest(p.read_bytes())]
        for n in ('osd','g21','g22','g23A','g23B','g24X') for p in [BUILD/'shards'/n/'sha256.txt'])))
    put('## 附表　逐点结果')
    for title,rows,path in [('2.1 全部方法',floor,'g21_gross_floor'),
                            ('2.2 全部调度',front,'g22_qbp_schedule'),
                            ('2.3 独立复核',b,'g23_full_quant'),('2.3 探索',a,'g23_full_quant'),
                            ('2.4 补充输入',extra,'g24_supplement')]:
        put(f'<details><summary>{title}（{len(rows)} 行）</summary>\n\n[含全部计数器的 CSV]({path}.csv)\n\n'+scores(rows)+'\n</details>')
    put('[含时序与原语形状的完整周期表](g24_ports_e2e_cycles.csv)')
    (OUT/'P4_3_FREEZE_REPORT.md').write_text('\n\n'.join(lines)+'\n')

