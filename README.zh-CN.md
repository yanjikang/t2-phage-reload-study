# T2-Phage 本地模型重载实验

单机早期研究原型。比较本地模型忙碌时的两种策略：结束第一次确认、空闲后重新确认；或保留一次确认，等推理结束后再重载。

[English](README.md) | **简体中文**

## 复跑

准备 Python 3.9+、Ollama 和已装在本机的 `qwen2.5:3b`。实测使用 Windows 与 Ollama 0.40.13。Ollama 在 PATH 上即可，也能用 `T2_OLLAMA_BIN` 指定可执行文件；模型在自定义目录时用 Ollama 自带的 `OLLAMA_MODELS` 设置。脚本另启一个只监听本机的服务、禁用云功能；不要让其他程序访问此实验实例。端口冲突可用 `T2_EXPERIMENT_PORT` 另选空闲端口。

```sh
python -B experiment.py validation-run 5
```

每轮五种情况：正常基线、正常候选，以及候选控制进程在卸载前、卸载后、加载后三个时点退出。真实推理给出首个 token 后才发出模拟确认，推理结束前不重载。实验使用真实模型服务状态和服务日志独立核实加载次数。本地会生成 JSONL、SQLite 记录和日志，仓库仅发布无敏感信息的 CSV 与汇总。

## 数据与边界

- [逐轮数据](validation-rows.csv)：首轮固定 80 token，复验覆盖 48、80 和 112 token。
- [复验汇总](replication-summary.csv)：确认次数、推理中断、额外启动及推理结束后的恢复耗时（含简短验证推理）。
- [实验方法与边界](METHOD.md)：故障位置、测量定义及相关工作。

基线是对原工程忙时结束确认逻辑的独立复现，并非完整 Linux 系统端到端重测。控制进程退出不等于 Ollama 崩溃或整机断电。样本来自单机、单模型、单控制器；确认由脚本模拟，并非真人研究。不宣称世界首创或生产级安全保证。

配套：[任务生命周期](https://github.com/yanjikang/t2-phage-task-lifecycle) · [桌面状态](https://github.com/yanjikang/t2-phage-task-status-demo) · [Linux 账户权限](https://github.com/yanjikang/t2-phage-uid-demo)

[真实 GitHub 星标](https://github.com/yanjikang/t2-phage-reload-study/stargazers) · [MIT 许可](LICENSE)
