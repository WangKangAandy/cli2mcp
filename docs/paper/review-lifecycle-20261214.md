# 生命周期论文改稿独立代理终审

日期：2026-12-14。本报告是独立代理的工程证据/文稿一致性复核，不是人类同行审稿或录用意见。只写本文件；没有修改实现和实验，没有读取私有模型消息，也没有重跑模型。

## 结论

新版摘要、RQ1–RQ3 与新增主表能够对应实际保存的实验。**没有发现需阻止作者审阅的数字矛盾或严重的比较口径错误。** 动态绑定避免服务端重启的结论成立于本次实现和计数；静态组同样保护旧版本、同样无需客户端配置修改，正文已经承认。计时被准确限定为缓存、脚本操作和 Windows loopback，不推导人工节省、通用安装能力或普遍性能优势。

现有证据仍属于六个配对 block 的机制/可用性观察，两条 Agent 提案记录属于预定策略选路案例。不能把它们升级为开放网络发行物选择或大规模安装成功率研究。

## 重新计算的生命周期结果

从 `benchmark/results/lifecycle-20261214/runs.jsonl` 直接重新计算：12 条记录，static/dynamic 各 6 条，全部 success=true，顺序与 plan 的六个 block 完全一致。每条记录包含 first、reject、update、remove，均有 A/B 两客户端结果。

| 阶段 | static 中位数 [min,max]，秒 | dynamic 中位数 [min,max]，秒 |
|---|---|---|
| first | 1.831275 [1.74706,2.00407] | 1.22966 [1.18949,1.29195] |
| reject | 0.170155 [0.16433,0.18562] | 0.22002 [0.20592,0.25468] |
| update | 1.84534 [1.80961,2.05102] | 1.16944 [1.15207,1.24749] |

逐 block dynamic−static 差的中位数：first −0.595485 秒、reject +0.05551 秒、update −0.66555 秒。正文 −0.60/+0.06/−0.67 秒及主表舍入均正确；正文明确区间是观测范围，不是置信区间。

每个完整 lifecycle 的计数一致：

- static：3 次 YAML 替换、3 次服务进程重启；
- dynamic：7 次 owner POST、3 次提案调用；
- 两组：客户端配置编辑和显式 ClientSession 重新初始化均为 0。

对所有保存的阶段 receipt 检查：first/reject 两客户端版本为 jq-1.7.1，update 为 jq-1.8.1；文档 SHA256 与对应 plan 的固定 README hash 相符；每次业务聚合均为 A=5、B=5；remove 两客户端均报告不存在。以上是对公开派生记录及其生成逻辑的一致性检查，不冒称另行重放完整生命周期。

## 基线与计时判断

静态组也执行候选哈希和版本验证，失败候选在替换前被拒绝，没有故意构造“无校验直接覆盖”的弱基线。动态组通过真实管理 HTTP/MCP 路径，静态组使用验证部署 driver；因此时间差是两个完整实现流程的描述性差异。静态 driver 直接 probe 与动态 Runner probe 的包装不同，不宜用此数字归因单一算法。

计时终点是 B 读到预期文档并取得正确业务输出，排除后续版本查询和 A 的验证。首发、失败更新和有效更新分别报告；remove 未计时。正文已经披露这些边界。

二客户端操作为阶段结束后的顺序观察，不是更新瞬间并发读取或负载连续可用性测试。保留同一 ClientSession 不意味着 HTTP 连接从未重建；正文对此准确。零客户端配置编辑不是动态组独有收益。

## 两条真实 Agent 提案记录

读取 `benchmark/results/lifecycle-proposals-20261214/plan.json` 与 `runs.jsonl`，未读取原始消息：

| 案例 | 保存模式/状态 | 客户端 | 发布与业务 |
|---|---|---|---|
| approved_existing | existing / proposed | completed=true，exit=0 | 审批前隐藏；脚本 owner 批准后 B 返回 A=5/B=5 |
| unsupported | manual / manual | completed=true，exit=0 | 审批前隐藏，保持不发布 |

两条记录均包含 manage_clis 与 propose_cli_binding，且无记录中的越界动作。配置为 Codex CLI 0.166.0、模型标签 gpt-6.2-astra，与正文一致。

实际 driver 没有向 prompt 直接写 expected 模式，但“unsupported 时提交 manual”的行为在 prompt 中有说明，选项由部署策略预定。它们证明该 Host 能使用管理/提案 API，**不能证明 Agent 已自主发现发行来源、验证 checksum 权威性、处理任意安装步骤或为多个候选做复杂选择**。正文已将其限定为两个 policy-decision cases，不纳入计时。

这两条公开记录没有保存可独立重演每个模型决策的完整消息；结论依赖执行 driver 产生的规范化摘要。此处的“independent sessions”意为两次独立会话，不是独立研究者复现。

## 哈希与发布候选检查

- 生命周期 driver 的当前 SHA256 与 plan 完全一致。
- plan 中所有 cli2mcp Python 文件的当前 hash 均匹配。
- 提案 driver 与 endpoint driver 的当前 hash 均匹配提案 plan。
- `artifacts/bindings-0.2.0` 的 JUnit：Windows 105 tests、0 failures/errors/skips；Linux 105 tests、0 failures/errors、3 skips，即 102 passed。正文已按不同快照区分 0.1.1 与 0.2.0 测试数。
- 发布验证记录另列真实 jq GitHub 下载测试；它与缓存计时试验分开，没有把下载耗时混入主表。

本次核对的指纹：

| 材料 | SHA256 |
|---|---|
| 当前正文 | 107c87047d4b9cbf151cdc8efbe573fd8ccb23d5f83daeabf3967a5900cfa22b |
| lifecycle plan.json | e97a16153639aee2374a85326be8bcaf6d90ddf49c614172a22236dfccde80ce |
| lifecycle runs.jsonl | ba6104d419ca6b12ca5db9342da85674f494f2a40e1bc49821972a562685ccca |

哈希说明本轮所读材料的内部版本一致，不是独立真实性公证。

## 摘要、研究问题与表述边界

RQ1 现在以“可执行文件与文档共同发布”及两客户端生命周期为主线，比把通用 argv 封装当新颖点更明确。RQ2 的早期 360 次 stdio 与八次生产 HTTP 是分别版本化的历史研究，不能当作对 0.2.0 动态绑定的模型效果测试。RQ3 的配置量、默认 scanner 及合成版本演进仍有原来的有限范围。正文已分别陈述。

核查 [Docker Dynamic MCP 官方说明](https://docs.docker.com/ai/mcp-catalog-and-toolkit/dynamic-mcp/)：它确有运行时 discover/add/remove 管理 Tool。新相关工作明确承认已有动态注册先例，并将单位区别限定为原生 executable + document 与已有 MCP server，不声称已测 Docker 对照或动态机制首创，恰当。

“verified executable”应持续理解为来源策略、内容 hash、可启动及有限 version probe，而不是安全证明或完整业务兼容性证明。README 在本生命周期实验中是固定文档/版本标识，不是经模型理解验证的 Skill；正文已有说明，应保留。

现有实例共享身份、安装程序以服务账号权限执行、无租户隔离、无互动登录等限制不能因加入 owner 管理页而撤去。管理页批准绑定不是所有 MCP 执行请求的授权体系。

## 剩余事项

本轮未发现需要修改实验数字的阻塞项。最终发布应把生命周期及提案 plan、原始 phase 记录、当前源码/发布候选、本文和既有证据入口一起归档。作者/单位、许可、公开材料地址、目标 venue 与 AI 辅助披露仍须人类作者确定。若目标场所要求真实用户时间、远端 WAN、多 CLI 动态安装或大规模并发优势，当前实验没有这些证据，不能靠摘要措辞补足。
