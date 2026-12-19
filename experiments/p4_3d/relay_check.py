"""Record the bounded, read-only A6 survey. No network required on replay."""
import importlib.util
from dcommon import OUT

def survey():
    names=('relay_bp','ldpc','bposd','stim','scipy','ortools','pulp','z3')
    installed=[n for n in names if importlib.util.find_spec(n) is not None]
    text="""# A6　Relay-BP 参照范围

**本轮结论为未运行同帧对照。** 依 TASK-002D 的 30 分钟上限，完成本地和公开入口核查后即止。没有安装包、修改依赖、单独调参或把外部结果填入本机 LER 表。

- 本次运行只读探测的模块为 `NAMES`。可导入项为 FOUND。
- 首次调研在只读老仓源码、头文件、第三方目录中查找 Relay-BP、relay_bp 和 Relay Belief，在本地缓存检查文件名及 pip wheel / ZIP 内路径。未检出可直接使用的实现。本次脚本重跑不要求旧仓、缓存或网络存在。
- 公开参考实现见 [trmue/relay](https://github.com/trmue/relay) 和 [relay-bp 发布页](https://pypi.org/project/relay-bp/)。有 Python 接口及可选的 Stim 接入。环境中缺少可直接调用的包。此任务限定标准库、NumPy 和自包含 C++，未引入额外运行时。
- 硬件论文引用 Maurer 等 [Real-time decoding of the gross code memory with FPGAs，arXiv:2510.21600](https://arxiv.org/abs/2510.21600)。算法来源为 Müller 等 [Improved belief propagation is sufficient for real-time decoding of quantum memory，arXiv:2506.01779](https://arxiv.org/abs/2506.01779)。前者在 Gross 存储实验中研究电路噪声下的 Relay-BP。本轮仅模拟单轮码容量噪声与理想综合征，分母、观测量和工作量均不同。

**论文边界**　可用来说明同一码族具有纯消息传递硬件路线。禁止以跨噪声模型数字宣称精度、吞吐或资源胜负。若在相同总迭代预算下 Relay-BP 降低未收敛率，固定基后处理的相对收益可能减小。后续同帧实验需要锁定同一校验矩阵、Pauli 联合先验、样本、逻辑类评分、重启及记忆参数、累计迭代与未收敛计错口径。T11、T14、T15 在本轮均为常规纯分层整数 QBP 对照。
"""
    text=text.replace('NAMES',', '.join(names)).replace('FOUND',', '.join(installed) or '无')
    (OUT/'d3_relay_bp_check.md').write_text(text)
    print('A6 offline environment check',installed,'no Relay-BP comparison or installation')

