# 执行记录
- 现场核对完成。WSL2，8C16T，7.4GiB，main 无提交，origin 空，未发现适用 AGENTS.md。旧库 ~/BP_LCGCD_CProject HEAD=fdf0e470e0c68ccf559b60848b7269516f003d88，git archive 隔离至 build/p3，ldpc 同法 d342996，原 source.sha256 通过。已读任务书及指定 P3 文档和证据。
- P4-0 进行中。旧副本 cmake Release OFF → out/multi_sim_{192,320,448}，python3 tools/hw_p3/matrices.py out。先验证原片与插桩，再比独立迁移。
- 后续 P4-1 有限端口事件模型，P4-2 先登记筛选规则再独立验证，冻结并停止。无阻塞。
- P4-0 PASS。python3 verification/replay_old.py，bash verification/trace_old.sh，python3 verification/regression.py --full --old --create，见 build/verify.log 与 results/migration，冻结 reference.sha256。下一步 P4-1。
- P4-1 串行调度 PASS。python3 architecture/baseline.py，python3 verification/scheduled.py。证据 results/baseline*.csv，含逐段人工时序、矩阵尺寸推导、端口和候选检查。P4-2 筛选前协议 experiments/protocol.md。准备同帧消融与波次流水。
- P4-2。U15 筛选千帧测 CPU 2.42 s。python3 experiments/run.py screen，python3 architecture/study.py。单端口假设修正为 rho 两基共一双读，重算基准。已锁定 architecture/default.json，启动 final。
- P4-2 PASS。python3 experiments/run.py final → results/final*.csv，正式 400×1000 帧。verification/frozen.py、extra.py → 124+218 次逐帧事件验证，另有 24 帧连续压力。格式化后复跑筛选和复核，424 个输入和输出摘要无变化。bash verification/clean.sh 通过，摘录 results/clean.txt。bash verification/all.sh 通过，见 build/all.log，sha256sum --check --quiet reference.sha256 results.sha256。
- 已停止于 P4-2。文档 docs/{migration,architecture,experiments,freeze}.md。无阻塞，后续风险见冻结报告。如中断核验，根目录 bash verification/all.sh 可恢复。未进入 P4-3，未写 RTL，未提交或推送。
