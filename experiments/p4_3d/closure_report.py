"""Render the human review from the same files consumed by the gate checker."""
from dcommon import OUT,CODES,read,sha
import json

def render():
    lines=[]
    note=lines.append
    def load(name):
        return json.loads((OUT/name).read_bytes())
    def tab(names):
        note('\n| '+' | '.join(names)+' |')
        note('|'+'---|'*len(names))
    def show(*values):
        note('| '+' | '.join(map(str,values))+' |')
    a1=read(OUT/'d1_a1_ports_e2e.csv')
    cert=load('d2_optimality_cert.json')['codes']
    sweep=read(OUT/'d2_offset_sweep.csv')
    cdf=read(OUT/'d3_latency_cdf.csv')
    rates=read(OUT/'d3_sustainable.csv')
    ab=read(OUT/'d3_a4_w16_mfe.csv')
    ctrl=read(OUT/'d3_baselines_updated.csv')
    gold=load('d4_golden_traces.json')
    note("""# TASK-002D　Pre-RTL 软件收口

**建议进入 TASK-003 的分模块验证。** 使用 [d4_task003_card.json](d4_task003_card.json) 作为唯一新参数卡，替代 b4。每码一个比特流，共用参数化生成器。首版采用 Tier 1 四路、A1、K=1、每轴选 8 个基，保留 K=2 对照。W=16 只作为精度消融。目标器件 XC7Z020-2CLG400I，QC_ENABLE=0。未改 TASK-003 草案，后续派单需引用新卡和新交接时序。

研究主线是触发率驱动的两级协同。分层整数前端尽量直接完成译码，首次访问旁路去除清库，后端折叠时仍以连续触发约束缓冲和放行。所有拍数为码容量噪声、理想综合征下的模型结果。假定带标签的直接和后处理结果可独立交付，接收端持续就绪。强制顺序交付或外部背压另计。尚未进行 RTL、综合或布局布线。

## WP-D1　A1 时序和验收

L 从接受输入算到结果，未含上游等待。均值沿用 TASK-002C 负载。II 是连续触发的整机启动间隔，包含触发后放行等待。单位均为时钟周期。""")
    tab(['码','K','每轮','触发 QBP','最好 L','最坏 L','均值 .03','均值 .10','Z 推迟','额外冷却','整机 II'])
    for r in a1:
        show(r['code'],r['K'],r['per_iter'],r['L_qbp_worst'],r['L_e2e_best'],r['L_e2e_worst'],
             f"{float(r['L_e2e_avg_p003']):.2f}",f"{float(r['L_e2e_avg_p010']):.2f}",
             r['a1_deferral_cycles'],r['cooldown_cycles'],r['II_e2e'])
    note("""
- 保留 c3 的 APP / C2V 库和地址、行序与逐拍发射表。首轮 C2V 全部用 0，每个变量仅首次访问选择 CH，禁发对应 RAM 读。每条边、每个变量首轮结束均已覆盖，硬判随写回更新。CH 限为一帧内的统一先验。后续帧无清库、无 RAM 有效位表。第 1–6 轮任一匹配均直接用硬判，不读 APP 交接。
- 令 C 为每轮拍数、I 为四点字数。触发时 Q = 6C + I + 2。平均 L = 平均轮数 × C + 触发率 × (I + 2 + L_gcd)。Gross 用冻结负载得到 391.55 / 1,643.90 拍。若给每帧另摊上一帧触发后的放行等待，得到 391.56 / 1,651.15 拍。两种口径见 [d1 端口及周期表](d1_a1_ports_e2e.csv)。A3 另用独立同规模样本估计，结果会有抽样差异。
- 以 GCD 的首次 FIFO 读请求为第 0 拍。字 j 的 X 输入在 j−I，192 位 FIFO 写在 j−I+3，读在 j，Z 输入在 j+2，Z 结果在 j+5。第 0、1、2 拍同时读头三字和写尾三字，地址各异。末次 Z 结果在 I+4。选择保守的交接契约，下一帧首次 APP 请求阶段须晚于末次 Z 结果。若 lookup 推迟 D 拍，D+2 > I+4，最小 D = I+3。首个 QBP 的 soft 使用不早于 D+4。该数值对应此控制边界，未主张对所有可重叠流水都是极限。
- 触发后同时等待 Z 和后端信用，下一帧放行延迟 H = max(D, II_gcd−Q)。只有触发后才等待，无需预知下一帧结果。额外冷却 = H−D。连续触发 II = Q+H。因此 Gross 的 1,904 是 Q，整机 II 为 1,943，K=2 只降低最坏 L。R9 / R13 的 K=1 总等待分别为 289 / 297，扣除 Z 后还需 265 / 251 拍。

### 端口与逐比特检查

冻结模型 82031、p=0.10 首 24 个真实触发及零综合征早退帧，三份完整轨迹逐字节相同。每码额外抽取分别在第 1–6 轮匹配的真实样本，逐个退出模板运行连续触发 24 帧、连续匹配 24 帧和交替 48 帧。复用同一批触发帧，非独立样本。物理回放每码 576 帧、2,736 轮，跨帧保留非零污染的 RAM，逐轮比 APP、C2V、硬判和退出；触发时再比 ρ、候选、128 个 PW 与赢家。K 两档共享前端数据。

独立检查按物理库和地址预约读写，验证 last_write < read_issue、read_valid < write_issue。前端模板末拍全部退休后才允许平移拼接。逐帧检查共享 soft、逐字打包恢复、FIFO 尾部并发和后端放行，复用冻结 GCD 数据及端口检查器回放每码每 K 的七种实到间隔。三种码、两档 K 共 108 组序列检查，端口、RAW、WAR、交接、soft 及比特差异均为 0。在线分配和消元计数均为 0。负测试拒绝遗漏首次访问、掩码错误、同库双写和延后写回。见 [序列证据](d1_replay_checks.json) 与 [发射表](d1_a1_schedule.json)。

### 资源解析估算

A1 每拍增加 4 位首次访问掩码。以相同 K 的 Tier 1 为基准，四路 39 位 APP 与 10 位 C2V 的旁路各按每位一个 LUT6，另计 8 个读使能和 24 个控制 LUT6，共 +228。两级掩码对齐 8 FF、首轮标志 4 FF、控制 32 FF、先验 10 FF，共 +54。未抵扣清库控制，ΔBRAM36=0，ΔDSP48E1=0。每个 lookup 仍用两块 BRAM36。重点检查先验扇出、选择信号对齐和共享 soft 模式切换。""")
    tab(['K=1','包宽 bit','最小 RAW 拍差','LUT6','FF','BRAM36 等效','DSP48E1'])
    for r in a1:
        if r['K']=='1':
            show(*[r[k] for k in ('code','edge_lookup_packet_bits','min_raw','LUT6','FF','BRAM36_eq','DSP48E1')])
    note("""
## WP-D2　A2 排程复用和最优性

`.venv/bin/python -B experiments/p4_3d/schedule_opt.py --code gross --offset 20 --a1` 向标准输出写 JSON。省略 --a1 恢复 Tier 1 初始化与无条件交接。固定颜色集合及存储映射，保留能达到零间隔的原行序，必要时按释放时刻重排。在给定行序下，每个边界插入使所有在途写先于同址读的最小空拍。O 非 17 的行序搜索仅给出可行解。O=16 是端口敏感性点，算术需消化原先的一拍对齐余量。RTL 增加流水时须重跑完整跨帧和后端验证。

表中为每轮拍数。下界仅适用于单行上下文、四路、每连续四个物理位组内置换、冻结 XZ 层、固定 O、末层后独立综合征的约束。""")
    tab(['码','O16','O17','O18','O19','O20','O21','O22','拆拍 LB / UB','O17 每轮 LB / UB','间隙'])
    for c in CODES:
        d=cert[c]
        show(c,*[r['per_iter'] for r in sweep if r['code']==c],f"{d['stalls_LB']} / {d['stalls_UB']}",
             f"{d['per_iter_LB']} / {d['per_iter_UB']}",d['gap'])
    note("""
从第 0 拍计，B 个发射至少用到 B−1，末写最早 B−1+O，综合征从 B+O 开始。总时长下界为 B+O+6。Gross 每行 6 条边至少两拍，B=288。末发 287，末写 304，综合征 305–310，恰为 311 拍。O=17 至 20 每加一级每轮只增一拍，21 开始需要更多等待。R9 在 18 已有层间代价。

表面码按四点组逐次枚举 24 个排列。行中各库最大访问次数减一是拆拍下界。行末点入组时收费，超过冻结可行上界就剪枝。R9 / R13 中跨距最大为 3 / 4 组，未来行不依赖更早前缀。按全局库名置换归一化，仅保留相同尾部最低成本的前缀。末组缺位以无约束哑元补齐。下界放松 C2V、层序和 RAW，冻结可行排程给出上界。每码求解硬上限 290 秒。见 [搜索证书](d2_optimality_cert.json) 和 [偏移扫描](d2_offset_sweep.csv)。
""")

    note("""## WP-D3　A3 尾延迟与速率

每点 943817 独立复核，帧号 0–99,999 统计，另以 100,000–104,999 的 5,000 帧作排队预热。每个码点分别统计，两个 K 同帧。CDF 采用升序第 ⌈qN⌉ 项。每帧输出见 [分片摘要及路径](d3_samples.json)，由脚本重建。L 拍的时间为 L / f_clk。""")
    tab(['K=1','p','触发数','平均 L','P50','P90','P99','P99.9','最大 L'])
    for r in cdf:
        if r['K']=='1':
            show(r['code'],r['p'],r['trigger_count'],f"{float(r['mean_L']):.2f}",
                 *[r[k] for k in ('P50','P90','P99','P99_9','Max')])
    note("""
输入为无限 FIFO，按序接收，不丢帧。接收时刻为到达与上次前端放行的较晚者，匹配帧占用迭代拍数，触发帧占用 Q+H。响应时间包括输入等待与本帧 L。主截止线取对应码和 K 的无排队最坏 L，并加测允许再等一个 II。仅严格超过截止线计超时。周期到达固定整数间隔，泊松到达把指数间隔累计后向上取整，同拍可有多帧。固定随机序列，用整数二分及相邻拍复查，要求平均占用低于到达间隔。

表中数字为满足经验未达率的最小已测间隔 d，可持续输入速率估计为 f_clk / d。每格先列 10⁻³，后列 10⁻⁴。""")
    tab(['K=1','p','周期到达','泊松到达','周期，宽限 1 II','泊松，宽限 1 II'])
    for c in CODES:
        for p in sorted({r['p'] for r in rates if r['code']==c},key=float):
            pairs=[]
            for relaxed in (False,True):
                for pattern in ('periodic','poisson'):
                    x=[r['threshold_interval'] for r in rates if r['code']==c and r['p']==p and
                       r['K']=='1' and (int(r['deadline_slack'])>0)==relaxed and r['arrival']==pattern]
                    assert len(x)==2
                    pairs.append(' / '.join(x))
            show(c,p,*pairs)
    note("""
触发帧恰好用满主截止线，任何等待都会超时。高触发率下泊松阈值因而很保守。10⁻⁴ 在 10 万帧仅允许 10 次超时，且排队有时间相关性。这是单条可复现实验轨迹的阈值，不能作为工程保证。完整 [CDF](d3_latency_cdf.csv)、[到达与实际交付速率](d3_queueing_rate.csv)、[阈值及相邻拍](d3_sustainable.csv)。

### A4　16 基全跑

先锁定 82031 上 p=0.10 的双条件门，差值为方法 LER 减 B128，至多 −0.30 pp 且配对 95% 上界严格小于 0。10,000 帧、修复 30 且新增 0 时上界为 −0.1471 pp，门槛可达。两个 p 都跑完探索才放行 943817。每行 10,000 帧，误差分解顺序为直接误判 / 列表未命中 / 命中后选错。""")
    tab(['seed','p','W','错误数','分解','修复 / 新增','Δ pp','配对 95% 区间 pp'])
    for r in ab:
        show(r['seed'],r['p'],r['W'],r['errors'],' / '.join(r[k] for k in ('direct','miss','hit_wrong')),
             f"{r['repair']} / {r['new']}",f"{float(r['delta_pp']):+.2f}",
             f"[{float(r['low_pp']):+.4f}, {float(r['high_pp']):+.4f}]" if r['W']=='16' else '基线')
    note("""
**探索通过，独立复核同样通过。** p=0.10 复核时少 70 个 miss，多 34 个 hit_wrong，净少 36 个错误。p=0.07 未检出统计显著差异。按同一 QBP 输出及风险次序展开，检查原八基的 64 个每轴原始字、W=8 的 128 个候选及赢家、新 16 基排名和全部候选的综合征。统计口径与分级计数见 [MFE](d3_a4_w16_mfe.csv)。

每波保持 8 组，K=1 时波数 8→16，候选 128→256，list 双缓冲深度 144→288。按原 P=S=8、T=222、锚点树逐波保留，PW 157→301，GCD 新增 8×222+144=1,920 拍，L_gcd 为 4,521，最坏整机 L 为 6,425，II 从 1,943 增至 3,552。这个周期估算没有扩展到 W=16 的全后端端口认证。主卡仍选 W=8。卡中的 W 表示选中基数，W_cycles 是原后端末阶段时长。

### A6、N2、N4　对照与统计

纯 QBP 在预算耗尽仍不匹配时计未解错误，不归为列表未命中。T11 / T14 / T15 的最坏拍数为 3,421 / 4,354 / 4,665，T15 已超 K=1 预算。每个种子都按 p=0.03 / 0.05 / 0.07 / 0.10 分别跑 50,000 / 20,000 / 10,000 / 10,000 帧。下表为独立集全帧 LER。""")
    tab(['p','B128','纯 T11','纯 T14','纯 T15'])
    for p in (.03,.05,.07,.10):
        sub=[r for r in ctrl if int(r['seed'])==943817 and float(r['p'])==p and r['source']=='cold']
        assert len(sub)==4
        show(p,*[f"{float(r['LER']):.3%}" for r in sub])
    note("""
所有 Δ_pp 为方法减 B128。配对 95% 区间沿用冻结实现，分别对新增与修复计数做双侧 97.5% Clopper–Pearson 区间，交叉相减，Bonferroni 覆盖至少 95%。qOSD 沿用 b3 已有五个同帧点的配对计数，已逐点复核 B128 前端和分解。

TOST 预设 ±0.50 和 ±0.75 pp，各单侧 α=0.05，分别报告，不事后选界。用配对不一致格做保守精确检验。记新增格 X、修复格 Y，边界 m 先折算为概率。检验差≥m 的 p 值取 2×sup min{P[Bin(N,u+m)≤X], P[Bin(N,u)≥Y]}，上限为 1，0≤u≤(1−m)/2。利用单调性二分求交，等价于反演两个各用 α/2 的单侧精确界。另一方向交换 X 和 Y。两者均 <0.05 才通过。下表为独立集 p=0.10。""")
    tab(['方法','Δ pp','边界 pp','p 下','p 上','结论'])
    for r in ctrl:
        if int(r['seed'])!=943817 or float(r['p'])!=.1 or 'qOSD' not in r['method']: continue
        for tag in ('050','075'):
            show(r['method'],r['delta_pp'],f"±{int(tag)/100:.2f}",f"{float(r['p_lower_'+tag]):.6g}",
                 f"{float(r['p_upper_'+tag]):.6g}",r['conclusion_'+tag])
    note("""
[更新后的同帧对照](d3_baselines_updated.csv) 含全部双单侧 p 值、触发、迭代、饱和及归零计数。纯 QBP 的 trigger 列为未匹配数，实际 GCD 调用率为 0。未实测 Relay-BP，同帧性能优劣仍未知。见 [限时环境核查与论文引用](d3_relay_bp_check.md)。

## WP-D4　参数和黄金重建

仓库根目录运行 `bash experiments/p4_3d/run_p4_3d.sh`。该入口从源码构建，重算样本与轨迹，不读取历史分片作为答案。只重建黄金时运行 `bash experiments/p4_3d/rebuild_golden.sh`。D 脚本核验 B 标签 de9039b 对应的冻结源码和矩阵，产物位于 build/p4_3d。无需切分支，旧 build 文件存在时只作额外比对。""")
    tab(['对象','SHA-256'])
    for c,item in gold['traces'].items():
        show(c+'.integer_trace','`'+item['sha256']+'`')
    for name in ('d1_a1_schedule.json','d4_task003_card.json'):
        show(name,'`'+sha(OUT/name)+'`')
    note("""
[黄金清单](d4_golden_traces.json) 另记录历史 U9 / U13 / U15 的重建校验，三者不属于新卡。在线程序拦截 malloc、calloc、realloc、两类 new 及消元符号。噪声、真值和评分只在离线测试使用。复现与前后完整性检查见 [运行日志](p4_3d.log)。
""")
    (OUT/'P4_3D_CLOSURE_REPORT.md').write_text('\n'.join(lines))

if __name__=='__main__':
    render()
