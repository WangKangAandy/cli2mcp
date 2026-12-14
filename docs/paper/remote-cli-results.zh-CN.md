# 远程 CLI 生命周期研究｜2026-12-14

**在这个实验里，集中部署的两种方案都能让第二个客户端使用同一 CLI。动态绑定改变的是服务端如何发布新能力，而非客户端是否共享地址。**

六个配对区组（其中三个区组静态先、三个区组动态先，整体顺序打乱）均使用 Windows x64、同一份 jq 1.7.1 / 1.8.1 发行文件、对应源码提交的 README 和相同业务任务。每轮从已启动的空实例和两个已初始化的 MCP 客户端开始，依次执行首次发布、错误摘要更新、正确更新和解绑。此处 README 是版本化命令知识的可核对样本，不是原生 Agent Skill 有效性测量。

| 结果 | 静态 YAML（验证后重启） | 动态绑定（提案并确认） |
|---|---:|---:|
| 四阶段全通过 | 6/6 | 6/6 |
| 首次发布至 B 正确聚合订单，中位数 | 1.83 秒 | 1.23 秒 |
| 坏校验值被拒后至 B 返回旧能力的正确结果 | 0.17 秒 | 0.22 秒 |
| 有效升级至 B 正确聚合订单 | 1.85 秒 | 1.17 秒 |
| 每轮主动重启服务次数 | 3 | 0 |
| 每轮改客户端配置 / 显式重建 MCP 会话 | 0 / 0 | 0 / 0 |

计时从脚本拿到来源并开始该阶段操作，到 B 重新列举、核对文档、得到正确业务结果；之后还核验可执行文件版本，并用 A 复查。静态组也先核验候选，再决定是否替换 YAML，因此坏候选不会破坏旧绑定。动态组每轮有 7 次所有者表单 POST 和 3 次提案调用（另有页面 GET、请求查询和发现操作）；这些不是实测的人类点击数，人工耗时未测。新旧能力均未做更新瞬间并发压测；同一个 SDK 会话继续使用不等于底层 TCP 连接没有重建。不计外网下载、人类判断和模型推理时间。

**真实 Agent 的独立补证：** 两个新的 Codex 会话分别面对“存在获准复用的程序”和“无支持路径”。前者提出 existing，网页所有者确认后 B 验证订单总数 A=5、B=5；后者提出 manual 并保持不发布。两例只验证选定策略分支，不代表任意仓库的自动安装成功率。

**原有证据的角色：** 357/360 是早期 stdio 受控调用研究的结果；8/8 是 0.1.1 DuckDB 生产 HTTP 调用与文档交付案例。均不计入 0.2.0 的生命周期成功数。

## 重算与重跑

作者包解压后，依照包根 README 安装依赖并运行 `python -m benchmark.verify_paper_package`。该命令仅使用包内数据，核对早期四份报告、HTTP 输出文件、新生命周期记录和提案案例。单独重算新主表：`python -m benchmark.lifecycle_report benchmark/results/lifecycle-20261214`。

如要重复**运行**，在 Windows x64、Python 3.12、MCP SDK 1.30.0 环境，从项目根目录执行：

```text
python -m benchmark.binding_lifecycle prepare .local/jq-cache
python -m benchmark.binding_lifecycle run .local/jq-cache benchmark/results/new-lifecycle
python -m benchmark.binding_proposals .local/jq-cache benchmark/results/new-proposals <native-codex.exe>
```

前两步不调用模型；第三步需要已配置的模型服务，运行两个会话。只能使用新的输出目录。准备步骤从发布来源获取字节，不计入计时。若不能访问 raw 文档域名，可在能访问 GitHub 的环境缓存二进制与两个标签的原始 README（使用 git show TAG:README.md，避免换行转换），分别命名 1.7.1.exe/.md、1.8.1.exe/.md。driver 在使用前逐一核验固定摘要。实测 README 字节即从这两个固定提交获得。安装包、操作系统、客户端、输入数据和模型服务差异均可能改变结果。
