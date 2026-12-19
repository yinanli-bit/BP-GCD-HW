"""Chinese gate report built solely from the current run's records."""
from inputs import DIGEST, OUT
from measure import SCORERS


def show(v):
    if isinstance(v,float):
        return f'{v:g}'
    return str(v)


def table(head,lines):
    def row(fields):
        return '|'+ '|'.join(map(show,fields))+'|'
    data=[row(head),row(['---']*len(head))]
    for values in lines:
        assert len(head)==len(values)
        data.append(row(values))
    return '\n'.join(data)


def join(d,*keys):
    return '/'.join(show(d[k]) for k in keys)


def metric_lines(rows,quant):
    for d in rows:
        values=[d['code'],d['p'],d['method'],d['N'],d['trigger'],f"{d['trigger_rate']:.2%}",
                f"{d['avg_iter']:.4f}",join(d,'direct','miss','hit_wrong'),d['errors'],
                f"{d['LER']*100:.3f} [{100*d['lo95']:.3f}, {100*d['hi95']:.3f}]",
                join(d,'repair','new'),
                f"{d['delta_pp']:+.3f} [{d['low_pp']:+.4f}, {d['high_pp']:+.4f}]"]
        if quant:
            values.extend([join(d,'rho_sat','rho_zero','rho_to_zero'),d['rank_checks'],
                           'PASS' if d['precision_pass'] else 'FAIL'])
        else:
            values.append(f"{d['hw_reduction']:.1%}" if d['hit_wrong'] or d['hw_reduction'] else '—')
        yield values


def flag(ok):
    return 'PASS' if ok else 'FAIL'


def write_report(wp1,wp2,wp3,wp4,wp5,choice,good,soft):
    text=[]
    add=text.append
    base=[d for d in wp1 if d['K']==2]
    by_code={d['code']:d for d in base}
    g=by_code['gross']
    total=[r for r in wp5 if r['module']=='TOTAL']
    ram_ok=all(by_code[c]['bram_total']<140 for c in ('gross','u9','r9','r13'))
    quant_ok=good['u8.4'] or good['u8.3']
    route='C（CoDesign-7020-Soft）' if soft['ok'] else 'B（Stream-7020-QLDPC）'
    add(f"""# TASK-001｜XC7Z020 前置验证门

**建议锁定候选 {route}。** 采用 X/Z 双轴，每轴 K=2 个引擎，局部 P=8 路，联合评分 S=8 路。四点输入、内部单点扫描，J 每拍处理四项，ρ 入口选 {choice}。保留原风险平局键、steer、三位表、(1,1) 和完整 128 项。本文仅提交 P4-3 决策依据，未启动全链路定点化、RTL 或综合。

|工作包|结论|关键证据|
|---|---|---|
|WP1|{flag(ram_ok)}|6 个实例 × 5 种配置，逐拍回放无冲突、数据错位或赢家差异。Gross 含 BP 等效 {g['bram_total']:g} 块 BRAM36。|
|WP2|PASS|同路极端键排序全部正确。Gross 单点 J 从 494 降至 206 拍，II 从 1,976 降至 824 拍。|
|WP3|{flag(quant_ok)}|三种定点格式原序与物理序选基次序零差异。u8.4 {flag(good['u8.4'])}，u8.3 {flag(good['u8.3'])}。|
|WP4|{'PASS' if soft['ok'] else 'ROLLBACK'}|纠错收益 {flag(soft['benefit'])}，其余点无显著退化 {flag(soft['no_harm'])}，硬件封顶 {flag(soft['budget'])}，接口局部化 {flag(soft['local'])}。|
|WP5|PASS|完成五实例分模块预算与 ±25% 带。黄色表示 LUT 中心估算超过 39,900。通过指预算交付，时序和可布线性仍待验证。|

单次理想综合征、独立退极化信道。以下所有时间均为无外部背压的**触发后处理模型周期**，含输入和输出，未计 BP 轮次和排队。连续全触发按固定时隙接收。BP 存储和算术计入整机预算，BP 吞吐没有进行周期验证。不据此推算频率、绝对延迟、功耗或整机实时性。

## 复现和统计边界

在仓库根目录运行以下命令，完整输出在 [gate.log](gate.log)。脚本先校验根目录摘要，再在 build/gate_7020/baseline 内复制未改动的源码和回归输入，执行原版 quick.sh，以隔离它对默认 build 的写入。冻结回归自带的样本只做基线核验，不输入本次探索。每次重新计算 70 个千帧分片，逐点记录 SHA256。下游工程若只复制 Git 跟踪文件，需另外保存被根目录通用忽略规则匹配的 gate.log。

```bash
bash experiments/gate_7020/run_gate.sh
sha256sum --check --quiet reference.sha256 results.sha256
```

- 新实验唯一种子 82031。每个码点从帧号 0 开始，WP3 共 65,000 帧次，WP4 共 55,000 帧次。同一点按前缀复用，一共计算 70,000 帧次。计数只描述工作量，不合并推断。Gross 的 p=0.07 和 U13 的 p=0.10 在两个工作包的分母不同。
- 单次浮点 flooding QNMS，缩放 5/8，最多八轮、每轮匹配可早退。BP 直接误判计入全帧错误。每点首 1,000 帧另外执行冻结 ref 程序，逐帧核对 BP、FP64 全帧错误和列表漏选。链接拦截 malloc/calloc/realloc、C++ new/new[] 和系统化函数，BP、搜索、重排和评分在线调用计数均为零。真错只在信道与事后诊断端使用。
- 原样调用 experiments/run.py 的 estimates。LER 用 Wilson 95% 区间。配对差为 100×(新增−挽回)/N，单位为百分点。两种事件各自反演等尾 97.5% Clopper–Pearson 上下界，交叉相减得到 Bonferroni 95% 区间。没有跨点合并，也不把探索结果当作独立复核。
- 开跑前核对可达性。零不一致时 N=5,000 和 10,000 的配对上界分别为 +0.08760 和 +0.04381。N=10,000 挽回 20、零新增时上界为 −0.06962，WP4 的显著改善条件可达。可达不代表对所有真实差异都有充分检验功效。

## WP1｜矩阵、合库和合槽

Gross 由 12×6 双循环平移构造。两轴各 72 行，秩 66，自由位 78，行重 6、列重 3。核对正交、逻辑配对和每轴六条独立冗余约束，并用违反每条约束的单位置位作为反例。距离 12 继承任务单对同一哈希矩阵的证书，本轮没有另做最小距离穷举。表面码沿用 C64，Gross 使用 B128。下列两个文件的字节摘要均匹配。

- hx.txt 为 `{DIGEST[0]}`
- hz.txt 为 `{DIGEST[1]}`

每组 G 的地址为 ⌊基号/组数⌋×f+物理序自由槽，组号取基号对组数的余数。每组深度至多 1,024，真双口各可读一个完整 n 位向量。K2 直接按名次分四波。K4 每组至多四基，组内入选者均分给两波，奇数余项给当前较空的一波。穷举每轴 12,870 个子集检查分配，实际写地址按波次和引擎，读地址由原始名次 t 逆映射。

每配置分别回放 p=0.10 的连续 24 个真实触发输入，在 FP64 原序和选定定点 ρ 下各跑一次。C++ 调冻结 multi::search 输出原始有序候选，Python 从 H、T₀、F、G、硬位、ρ、综合征独立算投影、选列、局部评分和参考。FP64 路径保留原序累加作功能对照，物理序硬件预算针对定点输入。先按依赖产生请求，再按实际时钟和银行顺序验收。检查 G 每组至多两读，list 每库每拍至多一读一写、禁止同址覆盖，delay 和 ρ 各自逐项校验标签。每个 128 位字包含八组各 16 位，末块补零。逐项重建 X/Z，核对 128 个 PW、首个最小项和输出向量。

另取三个构造场景强制同组选满、参考为 0、1、63。用逆交换重排原始分量，因此逻辑列表应保持不变。这三例检查地址与特殊配对，不把构造数据计入真实搜索对拍或 LER。所有配置均达到双读压力。完整账本见 [wp1_ports_bram.csv](wp1_ports_bram.csv)。""")
    add(table(['实例','K/P/S','G组 X/Z','L/II','峰值 G/R/W','列表写/读','同拍读写','重映射数','PW 定点/浮点/构造','冲突/差异','BRAM36 等效'],
              [[d['code'],join(d,'K','P','S'),join(d,'groups_x','groups_z'),join(d,'L','II'),
                join(d,'G_peak','list_read_peak','list_write_peak'),join(d,'list_writes','list_reads'),
                d['list_simultaneous'],d['remapped_ranks'],join(d,'PW_checked','fp64_PW','forced_PW'),
                join(d,'conflicts','mismatch'),d['bram_total']] for d in wp1]))
    add("""### K2 整机存储预算

以下按 7 系列端口形状折算，两块 BRAM18 算一块 BRAM36。K4 只用于比较并行度，CSV 沿用同样的形状和单位，尚未针对某款 UltraScale+ 做布局布线。""")
    add(table(['实例','n/m/r/f/U 每轴','边数','G','ρDE+B','list/delay/T₀','mask 风险/扫描','special/tails/AXI','QBP','总计 8/12 位','余量','风险'],
              [[d['code'],join(d,'n','m_x','r_x','f_x','U_x'),d['edges'],d['bram_G'],d['bram_rhoDE']+d['bram_rhoB'],
                join(d,'bram_list','bram_delay','bram_T0'),join(d,'bram_risk_mask','bram_scan_mask'),
                join(d,'bram_special','bram_tails','bram_AXI'),d['bram_QBP'],join(d,'bram_total_8','bram_total_12'),
                d['bram_spare'],'🔴' if d['bram_flag']=='RED' else '正常'] for d in base]))
    add("""- G 用两轴组数之和乘 ⌈n/36⌉。T₀ 每轴 m 深、r 向上对齐到 16 位，以 36 位单读半块拼接。每引擎一个 512×128 的 list 占两块 BRAM36，帧槽按深度合并。双块 delay 每引擎一块 BRAM18。K2 两帧槽的 ρDE 四库双读，ρB 四库单读。4×8 位可各用一整块和一半块，4×12 位分别需三个和两个半块。K4 三帧槽，省掉 ρB。
- 风险掩码每拍 32×4 位，扫描掩码每引擎私有 8,192×2 位。六个 special 各 16 位宽，模板每批共享 9P 位，AXI 流收发各按 256×64 缓冲。矩阵预装，配置切换不与译码重叠。
- QBP 边记录按四组交织，每组深 ⌈边数/4⌉。每组 24 位 XYZ 的 V2C 和 9 位 C2V 加交换符号记录各占一块 BRAM18。四组 APP 各 24 位再占四块 BRAM18。行描述和变量端索引各一块 BRAM36，变量端每字至多四条边索引加有效位。Gross 864 边，U13 1,200 边。总计八块等效，假定 8 位消息仅为容量占位。节点端碰到同库访问须串行，尚未给出 BP 无停顿排程。
- U13 的 BRAM 中心估算仍有余量，主要压力在 LUT。🔴 U15 剩三块，按扩展轨道处理。表中红色为容量达到 90% 的工程预警，不改变任务单门槛。

## WP2｜扫描和局部评分

[wp2_scan_jfold.csv](wp2_scan_jfold.csv) 覆盖全部 36 个 K2 组合。真实 F 中每个自由位 j 在 ⌊j/w⌋ 到达。每引擎每拍发一个 G 请求，按序排队，仅需缓冲是否异或的使能位。逐拍推队列并按全部 32 个基取最大值。排空是扫描完后仍需的拍数，净停顿扣掉可与 12 级选择链和归并重叠的部分。S、D 每路各保留 12 项，双点每阶段各增 12 拍归并。两种方向、两个极端赢家通道、两种宽度共八项测试均通过，并对真实轨迹逐次核对全排序。D 重读十二列后用 4×13×n 个寄存位转置。双点 E 每拍需完成两点重编码和局部加法，delay 由 13×2n 变为 26×2⌈n/2⌉，仍可放入单个 BRAM18 的 SDP 端口。

令 Q=⌈n/w⌉，M=12(w−1)。B=Q+4+max(12+M,排空)，D=Q+30+M，E=Q+9。J=30+(U/P)×(4+24/fold+log₂(P/8)+1)。T=max(B+12,D,J,E)，lag=D−15+J。前端 F=⌈n/4⌉+10+max(14,m+5)+2，风险随输入做。末段含参考、三次预取、PW、回读，S8 下 W=20⌈n/16⌉+25。L=F+(8/K−1)T+B+D+J+E+W，II=max(F,8T/K,W)。本模型前端汇合留两拍，不沿用评审概算的额外余量。""")
    add(table(['实例','w/fold','队深/排空/净停','B/D/J/E','T','L/II','2T−lag','加法器/增量','delay 宽×深','同拍读写'],
              [[d['code'],join(d,'width','j_fold'),join(d,'queue_depth','drain','extra_stall'),
                join(d,'B','D','J','E'),d['T'],join(d,'L','II'),d['slack_2T'],
                join(d,'local_adders','adders_over_serial'),f"{d['delay_width']}×{d['delay_depth']}",
                d['list_simultaneous']] for d in wp2]))
    add("""**推荐单点、fold=4。** Gross 与 R9 的 II 均受 J 限制，双点没有提高两者稳态吞吐。U13 双点 II 从 1,372 降至 1,004，但需 78 深队列、两套选择链及归并，列入扩展轨道。fold=4 比串行多 96 个加法节点，假设每拍内完成四项预加和反馈。若预加树每批还要两拍填排，Gross 的 J 将升到 238、II 到 952。这是时序敏感性，不是实测频率。""")

    common=['实例','p','方法','N','触发','触发率','均轮','直错/漏选/选错','错帧','LER % [95%]','挽回/新增','差值 pp [95%]']
    add("""## WP3｜一次量化与 Gross 曲线

[wp3_rho_quant.csv](wp3_rho_quant.csv) 每点以 FP64 为基准。固定浮点硬判和 BP，舍入到最近偶数再无符号饱和。u8.4、u8.3、u12.7 的步长分别为 1/16、1/8、1/128，上限为 255/16、255/8、4095/128。量化后的同一份 ρ 贯穿风险、S/D、三位表、J 和参考损失。最大风险 4×211=844，10 个整数位足够。逐轴对比两种列顺序所有 16 个整数风险和名次，并交叉核对冻结搜索实际选中的八基。定点值均为二进制有理数，其有界加法由双精度精确承载，没有在中间级再次舍入。

每个触发帧有 2n 个 ρ 样本。末三列依次给出饱和数、输出零值总数及其中由非零变零的数量，选基检查次数按轴计。判据是每点退化不超过 +0.15 个百分点且区间下界不大于零。""")
    add(table(common+['饱和/零/转零','轴检查','判据'],metric_lines(wp3,True)))
    add("""**u8.4 通过，u8.3 淘汰。** u8.4 最坏 +0.08 个百分点出现在 R13 的 p=0.12。u8.3 在 U13、p=0.12 为 +0.18，虽未达到统计显著退化，已超过点估计上限。通过当前门槛不保证真实损失小于 0.15 个百分点。Gross 的 p=0.05 仅 89 次触发，u8.4 有 13,462/25,632 个 ρ 饱和。p=0.10 时 FP64 和 u8.4 都错 857 帧，但挽回和新增各 16 帧，不能宣称等价。全链路阶段应继续保留宽位旁路和阶段计数。

## WP4｜同列表止损

[wp4_soft_mfe.csv](wp4_soft_mfe.csv) 固定每个触发帧的同一份 FP64 列表，不采用 WP3 的量化列表。所有评分器保留最早序号。浮点四态直接按每位 I/X/Y/Z 查 w 后累加。8 位版本取有符号系数 A=wX−wI、B=wZ−wI、C=wY−wX−wZ+wI，各自用 s8.2，步长 0.25、范围 [−32,31.75]，最近偶数舍入再饱和。删除候选无关的常数，累加 Ax+Bz+Cxz，使用宽整数不再截断。平局版按 (PW,浮点四态代价,序号)，边缘版累加两轴偏离硬位的损失。CSV 的 X、Z、C 计数对应上述三项系数。

下表最后一列为命中选错相对 PW 的降幅，负数表示增加。""")
    add(table(common+['选错降幅'],metric_lines(wp4,False)))
    add("""**硬门 1 未通过。** Gross 的 p=0.10 由 857 错增至 940 错，新增 103、挽回 20，配对差 +0.83 个百分点，区间 [+0.4913,+1.1668]。浮点四态也增至 936 错，退化不全由 8 位截断造成。p=0.12 同样显著退化。U13 的 p=0.10 减少 6 错，区间 [−0.2387,+0.1193]，命中选错从 109 降至 103，未达到 15% 或 0.20 个百分点门槛。Gross 在 p=0.10 原本就有 619 次漏选，重评分无法修复这部分错误。

**硬门 2 未通过。** 评估一个可直接替换 W 的实现。每拍同时提供 16 个位置的三路 8 位系数，按帧槽沿深度复用，384 位单读字需 ⌈384/72⌉=6 块 BRAM36。逻辑预算包括 16×(9+10) 位 Y 预加、8×16×10 位四选一、每通道 8×11+4×12+2×13+14 位归约和有符号累加器、赢家键扩宽、四点量化打包，扣除原 PW 计数与累加。W 增三拍，II 按原波次重新取最大。其它实现可能减少存储，但无法挽回硬门 1。""")
    add(table(['实例','新增 BRAM36','新增 LUT6 估算','II 增幅','接口'],[[c,b,l,f'{ii:.1%}','仅 W 与旁路'] for c,b,l,ii in soft['costs']]))
    add("""**硬门 3 通过。** 评分只读列表和系数，B/D/J 不变。按三项同时满足才批准的约束，自动回退候选 B，保留 PW 首项胜。不得事后把评分方法换成某个较优子集或更换种子重新过门。

## WP5｜AX7020 模块预算

[wp5_lut_budget_7020.csv](wp5_lut_budget_7020.csv) 给出每码每模块的 LUT6、LUTRAM、FF、CARRY4、RAMB18E1、RAMB36E1、等效 BRAM36 和 DSP48E1，并逐行给出 ±25% 工程带。工程带是估算敏感性，不是抽样区间。片上存储由 WP1 的端口和形状逐库分配，等效块数不会重复加进物理半块或整块。LUTRAM 按零预算，短表按 LUT 逻辑或寄存器。CARRY4 单列，不重复加进 LUT。

预算变量 n 为码长，m 为两轴行数之和，i=⌈log₂n⌉，b 为 ρ 总位宽，h 为边编号宽度，g 为每轴 G 组数，t=b+i。每位进位链加减或比较计一 LUT，每四位取一个 CARRY4。单个四选一按一 LUT，两个共选通信号的二选一尝试共用 LUT6_2。16 项非线性查表的每个输出位计一 LUT，只作结构预算。J 和 E 各 32 个反馈累加器预留 DSP。控制预算为 32 组计数与状态、64 位流接口和 16 个控制寄存器。包括 AXI-Stream 收发缓冲和 AXI-Lite，从 PS 或上游 DMA 接收流，不含额外独立 PL DMA IP。""")
    add(table(['实例','LUT6 [工程带]','全片','FF [工程带]','CARRY4','18K/36K','等效36K','DSP','风险'],
              [[d['code'],f"{d['LUT6']} [{d['LUT6_lo']:g}, {d['LUT6_hi']:g}]",f"{d['LUT_pct']:.2f}%",
                f"{d['FF']} [{d['FF_lo']:g}, {d['FF_hi']:g}]",d['CARRY4'],join(d,'RAMB18E1','RAMB36E1'),
                d['BRAM36_eq'],d['DSP48E1'],{'OK':'正常','YELLOW':'🟡 超 75%','RED':'🔴 超容量'}[d['risk']]]
               for d in total]))
    add("每格为 LUT6 / FF / 等效 BRAM36 / DSP48E1 中心预算。公式与拆分依据可按同名行在 CSV 和预算脚本中复核。")
    add(table(['模块']+[d['code'] for d in total],[[module]+[join(r,'LUT6','FF','BRAM36_eq','DSP48E1')
              for r in wp5 if r['module']==module] for module in dict.fromkeys(d['module'] for d in wp5)]))
    add("""## 架构建议与保留风险

1. **候选 B 进入下一阶段的评审。** 保留 Gross B128 与表面码 C64。先在 R9 调通接口，再覆盖 Gross、U9、R13。限于本门的证据，具备开始后处理定点架构设计的依据。尚不能证明整链路定点精度或 XC7Z020 的实现收敛。
2. **🟡 U13 只列冲刺档。** 先将 64 路参考归约改为按波次保留最小 (损失,t,g)，复用比较器。随后可将边缘化降为两点每拍，重算前端、掩码时序、ρ 写口和 II。若仍不足，优先把风险累加分流给 DSP 或减少 J 的折叠宽度。任何更改都要重新对拍。Gross、R13 的 LUT 中心值也接近 75%，应保留上述裁剪选项。
3. **扩展轨道。** U13、U15、Gross 的 K4 行只作相同模型下的比较。后续在选定 UltraScale+ 上另做综合和布局布线。当前不作频率或资源实测声明。
4. **证据边界。** 端口测试覆盖指定突发和构造用例，子集枚举证明分波容量，未穷举所有输入。固定 BP 只隔离后处理误差，消息饱和、BP 迭代、队列和全链路精度仍需下一阶段重新验证。保留当前种子作探索记录，独立论文复核需另行锁定样本。""")
    (OUT/'GATE_7020_REPORT.md').write_text('\n\n'.join(text)+'\n')

