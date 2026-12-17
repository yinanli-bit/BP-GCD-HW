# P4-0 独立迁移验收

来源为 [BP_LCGCD 冻结提交](https://github.com/yinanli-bit/BP_LCGCD/tree/fdf0e470e0c68ccf559b60848b7269516f003d88)。旧报告 environment.log 的 0a4be0c 是 P2G 基点。以归档提交文件和可执行行为为准。旧 hardware.md 的层数缺端口与填排，不能代入新周期表。旧 README 的每基 64 个尾部与 128 个联合项维度不同。C8 在 cost 是固定前八、U64、steer，早期同名不同参。主元同分反向扫是**大列号先**。三位表注释中提到重量五，实际九位重量至四已有 256 个，根本不会选中重量五。

## 来源与改动

|旧路径|新路径与边界|
|---|---|
|include/bplcgcd，src/decoders/{css_gcd,multi_gcd}.cpp|reference/include 同名头，reference/src 同名实现，原字节。保留 CorePW 与原离线交换、重排及 Join|
|src/core/{gf2,systematic,quantum}.c，src/channel/quantum_channel.c，src/decoders/qbp.c|reference/src 同名文件原字节，量化宏固定关闭，仅保留所需配置类型，见 [版权](third_party_sources.md)|
|src/decoders/quantum_soft.c，include/bplcgcd/quantum_decoder.h|只留后验转 SWT 和边缘化，剔除旧候选计分、SLVA 和驱动依赖|
|src/apps/{css_experiment.hpp,multi_sim.cpp}|reference/ 同名，移除旧 Exact、LC、OSD 初始化及论文专用统计。改为直接初始化 BP，保留商空间逻辑判定、原始 emit 和 CorePW 入口|
|tools/hw_p3/matrices.py → hw_p2g/codes.py → generate_qldpc.py|codes/prepare.py、planar.py，仅 U/R。用原 codes.json 的 12 项固定证书核对秩、对易、逻辑对、距离见证及两个稠密文件 SHA256|
|tests/multi_gcd_test.cpp，tools/hw_p3/plans/{holdout,cost}.txt|verification 同名单测，reference/C64.txt，experiments/screen.txt 取对应行|
|results/bp_gcd_hw_phase3/general-v1|results/migration/holdout.jsonl 仅原 U/R，results/osd_seed2026.csv 取 osd_curves/summary.csv 的 U/R。外部对照不进入默认构建|

无根 LICENSE 授权推定，保留原作者声明。复查旧实现需旧 Git 对象和第三方 ldpc 子模块对象 d3429964cd4ffe1abfc041c6ec8b8425cb174f40（旧 CMake 依赖），新工程不需。只用 git archive 导出旧提交，再在 build/p3 配置 Release OFF，原 source.sha256 核验通过。空 main 下旧 CMake 探测 git revision 会报告 HEAD 未定义，未参与计算。原脚本生成全套矩阵，实际仅对十二个表面码译码。

## 实测

- 旧副本 200 个千帧分片的全部方法原始 stdout SHA256 逐片等于旧清单。只取方法 0/1/2（BP/CorePW/C64），按帧及方法 ID 保序比较全部 31 列，20 万帧无差异。保存[共同字段摘要](../results/migration/paired.sha256)与[汇总](../results/migration/holdout.csv)。固定分片与新方法输出不直接互比。
- 在两份临时编译单元中插入同样的只读观测点。旧版用原应用、原头与原静态库单独编译，另比未插桩旧版 stdout。新版也比插桩前后。每码 seed 6501，.10 前八帧与 .01 前两帧，120 帧。矩阵、主元/自由顺序、G/T、物理字、综合征、XYZ 后验、迭代、早返硬字、边缘硬判、排序、共享解、风险与选基顺序、基础字、S/D、交换后投影、表、组赢家、列表/损失、参考、联合项/分数、输出与逻辑结果均一致。浮点以 hexfloat 精确记录，无容差。每帧每字段有序串 SHA256，见 [gold.csv](../results/migration/gold.csv)。比较报首个不同码、p、帧、字段。早返帧没有后处理字段。所有实例均覆盖早返、触发、重复与 PW 同分，R5 有 49 次不足十二主元。
- 旧专项枚举和在线监测亦通过，12×48 次 BP，监测分配和在线消元均为零。维护禁止改写黄金，脚本 --create 仅对不存在的文件独占新建，且强制来自旧副本。日常入口 bash verification/quick.sh，带 --full 对全部共同字段摘要，另用 bash verification/old.sh 可从旧对象重新交叉检查。
