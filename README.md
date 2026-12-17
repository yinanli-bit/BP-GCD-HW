# BP-GCD-HW

表面码理想综合征译码，P4-0 至 P4-2。**结论为可进入全面定点化，当前止于架构冻结。** 新仓库包含冻结的 P3 浮点参考、等价 C++ 优化模型、独立 Python 事件与端口模型、验证和实验。没有 RTL 或整链路定点实现。

从 [冻结报告与 P4-3 交接](docs/freeze.md) 开始，阅读 [主架构规格、框图和逐拍实例](docs/architecture.md)、[实验和不利结果](docs/experiments.md)、[迁移报告](docs/migration.md)。[进度](PROGRESS.md) 记录恢复入口。旧项目来源与第三方声明见 [迁移映射](docs/migration.md) 和 [版权记录](docs/third_party_sources.md)。

默认 [Stream](architecture/default.json) 用两个并行轴，每轴 4 个基引擎、每引擎 16 条局部通道，末级 16 路 PW。U13 的后处理服务为 2015 拍，II 为 686 拍。相同并行度的串行 C64 模型为 2504/2504 拍，主要记录位增加 12.71%。数字为时钟排程估计，未综合。新种子 40 万帧中触发 346874 次，完整候选和赢家逐项一致。

## 运行

从项目根目录用 Bash 执行。实测 WSL2 x86-64、GCC/G++ 13.3.0、CMake 3.28.3、Python 3.12.3。默认 Release，C11/C++17，不使用 fast-math。Python 核心只依赖标准库。保持断言开启。常规运行无需旧工作树、子模块、网络或 Python 绘图环境。

```bash
bash verification/quick.sh
bash verification/quick.sh --full
python3 verification/frozen.py
python3 verification/extra.py
```

第一条从空构建目录开始，生成 12 套矩阵、检查冻结摘要、运行边界测试和 120 帧内部轨迹。第二条追加 20 万帧共同输出验证。后两条用默认配置核查时序、银行、跨帧数据和候选。可用 `bash verification/clean.sh` 在 build 内创建新的独立目录做一次干净验收。

完整复算包括绘图，Python 版本见 [锁定文件](requirements.lock)。分片保存在 build/shards 下，重复执行检查输入、程序、源码、计划和缓存摘要，跳过已完成片。可用 PLOT_PYTHON 指定另一套已装绘图依赖的 Python。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
bash verification/all.sh
```

单步入口如下，使用相同的 build/bin 及 build/matrices。仿真参数依次是 hx、hz、p、零基起点、帧数、seed、计划和保留的零标志。仿真 CSV 字段为 frame、method、fail、iterations、first、winner、pw、min_correct_pw、duplicate、L、hash。BP 行 fail 为直接误判，first 位置存触发标志。方法行按触发帧给出，位置从 1 计，first=0 表示未命中。所有真值和诊断只存在试验端。

```bash
build/bin/trial_320 build/matrices/u13/{hx,hz}.txt .1 3 1 6501 reference/C64.txt 0
python3 architecture/baseline.py
python3 verification/scheduled.py
python3 architecture/study.py
python3 verification/frozen.py
python3 verification/extra.py
python3 architecture/activity.py
python3 experiments/run.py screen
python3 experiments/run.py final
.venv/bin/python experiments/report.py
sha256sum --check --quiet reference.sha256 results.sha256
```

可选 `bash verification/old.sh "$HOME/BP_LCGCD_CProject"` 在 quick 之后从旧库和已获取的 ldpc 子模块导出指定 Git 对象，在 build/p3 单独编译并逐帧检查旧完整输出。旧副本不用新工程答案。只有此操作需要旧对象库。qOSD 和动态 LCOSD 使用旧归档性能表，不进入正式译码通路。

## 数据索引

- [旧表面码 holdout](results/migration/holdout.csv)、[独立干净构建摘要](results/clean.txt)、[冻结轨迹与校验](reference.sha256)。
- [实验协议](experiments/protocol.md)、[筛选](results/screen.csv)、[复核](results/final.csv)、[BP](results/final_bp.csv)、[错误样例](results/final_cases.csv)。清单 [screen](results/screen_manifest.csv)、[final](results/final_manifest.csv) 中 p 用整数百分数，inputs 是每帧 BP 记录串的 SHA256，记录含物理字、综合征和双精度后验的 64 位指纹，output 是未压缩完整 stdout 的 SHA256。失配时重放对应分片。跨编译器的标准库哈希不保证相同。
- [调度比较](results/study.csv)、[同通道消融](results/ablation_cost.csv)、[默认时序](results/timing.csv)、[存储](results/memory.csv)、[端口](results/ports.csv)、[服务和排队](results/service.csv)、[活动量](results/activity.csv)。[结果校验清单](results.sha256) 覆盖紧凑数据和证据，图像可从 CSV 再生。
- 讨论中的所有性能数字均限于本工作负载。不能用程序耗时或逻辑层数推导硬件时间。
