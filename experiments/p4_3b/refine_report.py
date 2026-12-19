"""Chinese report and the proposed TASK-003 parameter card."""
import json
from infra import OUT,BUILD,digest


def table(header,rows):
    fields=header.split()
    out=['| '+' | '.join(fields)+' |','|'+'---|'*len(fields)]
    for row in rows:
        assert len(row)==len(fields)
        out.append('| '+' | '.join('—' if x=='' else str(x) for x in row)+' |')
    return '\n'.join(out)+'\n'


def percent(x):
    return '—' if x=='' else f'{x*100:.5f}'


def ci(d,suffix=''):
    lo,hi=(d[k+'_pp'+suffix] for k in ('low','high'))
    return f'[{lo:+.5f}, {hi:+.5f}]'


def accuracy(rows):
    return table('种子 p N 方法 错 direct miss hit_wrong 未满足综合征且无后处理 LER% Wilson95% BP未收敛 轮数 repair new Δpp 配对95%pp',
        ([d['seed'],d['p'],d['N'],d['method'],d['errors'],d['direct'],d['miss'],d['hit_wrong'],
          d['unresolved'],percent(d['LER']),f"[{percent(d['lo95'])}, {percent(d['hi95'])}]",
          d['trigger'],f"{d['avg_iter']:.5f}",d['repair'],d['new'],f"{d['delta_pp']:+.5f}",ci(d)]
         for d in rows))


def report(schedules,totals,alt,enriched,u9,ctrl):
    proof=json.loads((OUT/'b1_rom_equiv.json').read_text())
    timing={(d['code'],d['K']):d for d in schedules}
    budget={(d['code'],d['K']):d for d in totals}
    g=timing['gross',1]
    b=budget['gross',1]
    card=dict(device='XC7Z020-2CLG400I',QC_ENABLE=0,profile='Gross [[144,12,12]] B128',
              K=1,P=8,S=8,j_fold=4,scan_per_cycle=1,parallel_axes=2,DOA_REG=1,read_latency=2,
              qbp='Layered-Check-Color-XZ_6_8_6',lanes=4,channel_bits=10,c2v_bits=10,
              lambda_bits=10,app_bits=13,v2c_bits=13,frac=5,swt_bits=13,rho='u8.4',
              soft_rom=[256,14],soft_rom_ports=8,marginal_shared=True,
              handoff_bits=192,handoff_beats=g['fifo_peak_beats'],anchor_cycles=g['anchor_cycles'],
              anchor_key=['loss','t','g'],PW='popcount(X OR Z), lowest index',
              **{k:g[k] for k in ('front','B','D','J','E','W','T','L_gcd','II_gcd',
                                  'L_qbp_per_iter','L_e2e_worst','II_e2e')})
    (OUT/'b4_task003_card.json').write_text(json.dumps(card,indent=2)+'\n')
    p=[]
    add=p.append
    add(f"""# TASK-002B ｜ P4-3 精修报告

**建议通过软件验收，进入 XC7Z020-2CLG400I 的最小核摸底。** 首版选 K=1 与 u8.4，保留 K=2 作为低延迟对照。五个实例的饱和流启动间隔都保持不变。Gross 的最坏延迟多 {g['delta_L_worst_vs_K2']} 拍，资源中心估算降到 {b['LUT6']:,} LUT6、{b['BRAM36_eq']:g} 块 BRAM36 等效与 {b['DSP48E1']} 个 DSP。实验边界为理想综合征、码容量噪声。尚无 RTL、综合或布局布线结果。

|工作包|结论|证据|
|---|---|---|
|2B.1 PASS|ROM 全域无差异，K=1 可排程|[等价证明](b1_rom_equiv.json)、[时序](b1_k1_ports_e2e.csv)、[模块预算](b1_k1_budget_7020.csv)|
|2B.2 PASS|维持 u8.4，U9 补充异常未复现|[固定帧数富集](b2_rho_enriched.csv)、[独立复核](b2_u9_verify.csv)|
|2B.3 PASS|同前端对齐，纯 QBP 延长至 11 轮仍有明显差距|[逐点配对结果](b3_same_frontend_baselines.csv)|
|2B.4|冷启动入口、模型和参数|[完整日志](p4_3b.log)、[TASK-003 参数卡](b4_task003_card.json)|

## 1　K 折叠、ROM 和资源

### 1.1　时序与正确性

DOA_REG=1，读响应比请求晚两拍。每轴 K 台引擎，8/K 波，每波按 (loss,t,g) 保留一个锚点，末波比较延迟为 ⌈log₂(8K)⌉+1。两轴并发，每点 1 拍。T=max(B+12,D,J,E)，lag=D−16+J，双缓冲余量为 2T−lag。后端延迟为 front+(8/K−1)T+B+D+J+E+W。K 从 2 减到 1，增加四波并节省一拍锚点归约，净增加 4T−1。下表的 L 和 II 均为时钟周期。

每行按后端最小 II 压入同一批 24 个真实触发帧（82031，p=0.10），另测强制锚点 0、1、63。逐帧检查 APP、ρ、128 个 PW、首个最小项和两轴恢复字。每行普通回放核验 3,072 项 PW，构造回放另核验 384 项。冲突、RAW、锚点及结果差异全部为零。""")
    add(table('码 K 波数 锚点 余量 QBP满轮 GCD_L GCD_II 最好L 平均L 最坏L 较K2增量 整机II',
        ([d['code'],d['K'],8//d['K'],d['anchor_cycles'],d['slack_2T'],d['L_qbp_worst'],d['L_gcd'],
          d['II_gcd'],d['L_e2e_best'],round(d['L_e2e_avg'],2),d['L_e2e_worst'],d['delta_L_worst_vs_K2'],d['II_e2e']]
         for d in schedules)))
    add("""平均 L 沿用冻结 P4-3 的 p=0.10 工作负载，按 QBP 平均拍数加触发率乘 GCD 延迟。Gross、R13、U13 用独立集，R9、U9、U15 用探索或补充集。U9 的新复核单列在第 2 节。整机 II=max(QBP 满轮周期,GCD II)。单 QBP 上下文中，连续触发完成间隔至少为一次满轮 QBP，因此峰值一个后验帧足够。假设接收端持续就绪并允许带标签的直接结果和后处理结果独立交付。外部背压与强制按序交付需另计。K=4 仅作中端器件对照。

### 1.2　ROM 替换与共享窗口""")
    add(f"""用冻结源码的 PWL 实现作为直接裁判，整数自变量 d=0…16,383，逐点比较 Q14 修正量，并检查负偏移和输入交换。表内 256 项，d≥256 返回 0。最大绝对差 {proof['max_abs_err']}，不一致 {proof['mismatch_count']}。重新编译冻结程序并与新 ROM 程序逐字节比较 Gross 的 24 帧轨迹，含矩阵、早退、后验、输入和候选，总长 {proof['trace_bytes']:,} 字节，双方 SHA256 均为 `{proof['tagged_sha256']}`。

四条 QBP 边通道各需两次并行 soft。采用 8 份单读口分布式常量 ROM，每份 14×4 个 LUT6，总计 448 LUT6、224 个 MUXF7、112 个 MUXF8。这里的 ROM 使用组合逻辑，未计为可写 LUTRAM。Q14 差值保留 24 位，直到最终最近偶数舍入。两段原先估算的 20+40 个 DSP 全部撤掉。原型综合时需核对 ROM 推断及进位链。

令 I=⌈n/4⌉，GCD 接收第一个交接读请求时记为 0。四点同拍，先在 APP 返回窗口 −I…−1 计算 X 边缘量，三拍后将 4×(3×13+1+8)=192 位一起写交接 FIFO。第 j 拍读第 j 字，j+2 拍获得 APP 和 X，再将相同八个端口用于 Z，最后一拍计算早于下一帧 QBP 初始化结束。X 写时刻 j−I+3 小于 j。末尾三拍读写不同地址，要求 FIFO 使用独立读写口并允许流式读取。三块 72 位宽 RAMB36 容纳数据，综合征和标签另存。每个触发帧独立重算两个窗口并逐点复核，未新增等待。见 [存储请求](b1_memory.csv)。

### 1.3　底层模块估算

按结构计价，E=2K 台引擎，B_S、D_keys 各 12E 个保留单元。D 转置为 13En 个数据位。J 与 E 各 8E 个 DSP。W_anchor 为两棵 8K 输入树并各保留一个历史最小元组，PW 始终 8 通道。G 与 T0 保留完整码本。下表 Δ 全部相对已打标的 P4-3 K=2，±25% 为分析敏感性带。""")
    add(table('码 K LUT6 LUT占比% LUT区间 FF BRAM36 DSP ΔLUT ΔFF ΔBRAM ΔDSP',
        ([r['code'],r['K'],r['LUT6'],round(r['LUT_pct'],2),f"{r['LUT6_lo']:.0f}–{r['LUT6_hi']:.0f}",r['FF'],
          r['BRAM36_eq'],r['DSP48E1'],*[int(r['delta_'+k]) for k in ('LUT','FF','BRAM36','DSP')]] for r in totals)))
    add("""K=2 单独替换 ROM 并共享边缘化后，每点净省 584 LUT6、1,152 FF 和 60 个 DSP。Gross 折到 K=1 后，相对新 K=2 再省 13,344 LUT6。U13 K=1 的 LUT 中心值已低于 75%，但 BRAM36 等效仍为 92，高于 84 的内部预警线。继续作为冲刺档。详细公式、RAMB18E1 拆分与工程带见模块 CSV。另列 [K=4 形状](b1_k4_shapes.csv) 和 [u9.4 增量对照](b1_u9_alternative.csv)。

## 2　ρ 位宽决策与 U9 复核

每个 Gross 低噪点固定帧数，不根据错误数或触发数提前停止。每帧只执行一次整数 QBP，失败后把同一个后验分别交给三种宽度。小数步长都为 1/16，差别只有上限。u16.4 的 REL 饱和数逐分片断言为 0。下表的一致率只使用触发帧，要求全部 144 个位置的 Pauli 恢复完全一致，逐位核对 X、Z 两平面。通过 BP 的帧不用于稀释差异。""")
    add(table('种子 p 总帧 触发 格式 相同帧 一致% 饱和/项数 饱和% 零 非零转零',
        ([r['seed'],r['p'],r['N'],r['trigger'],r['method'],r['exact_recovery_matches'],percent(r['exact_recovery_match_rate']),
          f"{r['Q_REL_sat']}/{r['Q_REL_count']}",percent(r['Q_REL_sat_rate']),r['Q_REL_zero'],r['Q_REL_to_zero']] for r in enriched)))
    add('下表在每一点单独比较 u9.4 与 u8.4。恢复不一致率用触发帧作分母，LER 用全帧作分母。差值均为 u9.4 减 u8.4，负号表示 u9.4 较好。')
    add(table('种子 p 不一致率Δpp 95%配对pp LERΔpp 95%配对pp',
        ([r['seed'],r['p'],round(r['mismatch_delta_pp_vs_u8'],6),
          f"[{r['mismatch_low_pp_vs_u8']:+.5f}, {r['mismatch_high_pp_vs_u8']:+.5f}]",
          round(r['delta_pp_vs_u8'],6),ci(r,'_vs_u8')] for r in enriched if r['method']=='u9.4')))
    add("""u9.4 的恢复一致率点估计在四组中均更高，但指定的配对区间都跨零。u8.4 相对 u16.4 的 LER 也没有显著差异。不能把这解释为逐帧等价。4×9 和 4×8 都能装入同一物理宽度，BRAM36 增量为零。加宽仍会增加选择器、累加器与比较器，Gross K=1 约多 908 LUT6。按任务单的决策规则维持 **u8.4**，u9.4 留作可配置备选。

### U9，独立种子 943817，p=0.10

FP64 基准也采用相同分层顺序。三种 Q4 格式在 7,810 个触发帧中与 u16.4 的恢复完全一致。u12.7 与 u16.4 有 490 帧恢复不同，但全帧 LER 只少 0.02 pp，配对区间跨零。小数精度会影响候选选择，尚无证据显示会系统性损害 LER。原先探索点 +0.18 pp 未在独立集复现，结果更符合小样本波动。""")
    add(accuracy(u9))
    add('### Gross 富集全帧统计，基准为 u16.4')
    add(accuracy(enriched))


    add("""## 3　同前端对照

六种后处理共享同一帧的分层整数 QBP 后验、硬判和综合征。前端为 XZ、α=6/8、γ=8/8、Tmax=6。B128 直接接整数，离线比较器将同一后验各分量除以 32，无损转入 QbpResult。全部 100,000 帧的触发、迭代、直接误判逐帧一致。与第 2 节重叠的 70,000 帧另外核对两种 B128 判决。不合并样本量。

离线比较器从只读老仓编入 quantum_osd.cpp 并链接四个静态库。OSD-0 固定全部信息位为硬判，qOSD-7 仅枚举前 7 位，其余固定，qOSD-10 枚举 10 位。三者复用同一有序消元结果，选辛重量最小的首项。逐帧核对 qOSD-10 与公开接口的恢复相同。LCOSD 用 δ=8、128 候选和 PRIOR_WEIGHT。只读记录代价函数收到的候选，离线统计列表命中。上述消元与分配仅在对照区执行。未为这些对照假设硬件周期或同面积。

纯 QBP 保持相同整数规则，禁用 GCD，最多 9 或 11 轮。每帧未满足综合征即为一次失败，列入“未满足综合征且无后处理”，不算列表 miss。9 轮最坏 216+9×534+38=5,060 拍，比 K=2 少 112 拍。11 轮最坏 6,128 拍，比 K=1 多 69 拍。两组均为近似等最坏时延预算。下表以 B128-u8.4 为配对基准，Δ 为各方法 LER 减去基准。

**解读**　独立 p=0.10 下 B128 错 758 帧，qOSD-7 错 786 帧、qOSD-10 错 747 帧。两个差异都未显著。LCOSD 错 639 帧，显著更好。纯 QBP 的 9 轮与 11 轮分别错 1,314 和 1,190 帧。对应 11 轮，B128 额外纠正 459 帧、另引入 27 帧错误，净减少 432 帧。论文可据此主张在该预算下保留 GCD 有价值，不宜主张同前端显著优于 qOSD 或 LCOSD。""")
    add(accuracy(ctrl))
    add("""## 4　TASK-003 参数卡与风险

|项目|建议|
|---|---|
|目标器件|XC7Z020-2CLG400I，工业级 −2。首个样本用 Gross [[144,12,12]]，B128，双轴各 72 行、秩 66、自由位 78|
|前端|4-lane，8 色 X 后 Z，每色 18 行，α=3/4，无阻尼，最多 6 轮，每轮 534 拍|
|位宽|CH、λ、C2V 为有符号 10 位，APP 和临时 V2C 为有符号 13 位，均为 5 位小数。SWT 无符号 13 位，ρ 为 u8.4，最近偶数舍入|
|后端|Stream-7020-QLDPC 候选 B，K=1，P=S=8，双轴，1 点/拍，j_fold=4，QC_ENABLE=0。16 基选 8，8 波，锚点 4 拍，PW 首个最小项胜|
|存储|DOA_REG=1，2 拍读，8 份 256×14 分布式常量 ROM，分时复用。交接 FIFO 一帧，Gross 共 36 个 192 位字|
|功能与时序|Gross 满轮 QBP 3,458 拍，GCD 2,601 拍，端到端最坏 6,059 拍，II 3,458 拍。另保留 K=2 的 5,172 拍延迟对照|

**准入意见**　未发现新的软件级阻断项。首轮 Vivado 至少检查三处。第一，ROM 地址高位截断判零、MUXF7/F8 与 24 位差分进位链能否在三拍内完成。第二，交接 FIFO 末三拍的并发读写和下一帧初始化窗口能否满足共享时序，严禁等待整帧写完才开始读。第三，D 转置与 G 总线跨列布线、J 折叠反馈和扇出。若实现需要增加寄存级，须回放新的周期模型。U13 的 BRAM 仍标黄。72×144 在线 GE 的独立综合留给 TASK-003。

## 5　复现与度量口径

根目录执行 `bash experiments/p4_3b/run_p4_3b.sh`。入口激活 .venv，在 build/p4_3b 隔离构建和冷分片，前后校验冻结哈希及 p4-3-task002-pass。原有 P4-3 工作树和结果仅用于读取，包括从标签源码重编的 PWL 对照。每片 1,000 帧，分片摘要顺序为文件名、原始字节 SHA256、gzip 字节 SHA256。只允许 82031 探索与 943817 独立复核。下表不含当前日志自身的哈希，日志关闭后由入口向终端打印。

逐点使用 experiments/run.py 的 Wilson 95% LER 区间、等尾 97.5% Clopper–Pearson 对 repair 和 new 分别反演并作 Bonferroni 组合。repair 为修正基准错误，new 为新增错误，Δpp=100(new−repair)/N。CSV 中率为 0…1，百分点列用 pp。BP 未收敛列为未满足综合征帧数，纯 QBP 的 gcd_trigger_rate 始终为 0。整数七级 count、sat、zero、to_zero 和对应比例随点保存。未调用的整数后处理级计数为 0，比例留空，离线 OSD 使用自身浮点软信息处理。真值只用于试验区评估。所有在线二进制检查六个拦截符号，逐片要求 allocations=0 ge=0。""")
    add(table('实验 分片 清单SHA256',([stage,len(path.read_bytes().splitlines()),digest(path.read_bytes())]
            for stage in ('enrich','verify','controls') for path in [BUILD/'shards'/stage/'sha256.txt'])))
    (OUT/'P4_3B_REFINE_REPORT.md').write_text('\n\n'.join(p)+'\n')

