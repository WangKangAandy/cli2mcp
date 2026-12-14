# CLI2MCP 架构设计

状态：MVP 架构基线草案（已完成独立代理架构评审）；本轮实现补充见下方及[扩展性评估](google-reference-and-extensibility.md)，已验证范围以[证据索引](https://github.com/WangKangAandy/cli2mcp/releases/tag/bilingual-2026-12-14)为准。

2026-12-12 实现补充：生产和研究接口共用独立 `ExecutionService`；支持配置多个 CLI、每 CLI 一个 Tool、Tool 别名与严格配置校验；Framework/Product Skill 及显式引用文档在启动时快照读取；Windows 使用 Job Object，Unix 使用进程组处理超时和取消。执行成功、非零退出、启动失败和超时均保留结构化执行结果；调用进入处理函数之前的协议或 Schema 错误由 MCP SDK 返回。交互登录、后台任务和租户路由仍不在现有执行契约内。下文的可选功能或未来扩展不等于已经实现。

本文定义 CLI2MCP 的产品边界、组件职责、协议映射、配置模型、执行语义、部署方式和验证范围。本文只描述架构与可验证的系统契约，不包含具体实现代码。

## 1. 产品定义

CLI2MCP 是一个通用的远程 CLI 调用适配层：

> 将部署环境中已经存在的 CLI，以 MCP Tool 的形式暴露给远程或本地 AI Agent，并保留 CLI 的原生命令语义。

核心映射关系是：

```text
MCP Tool Call
    ↓
CLI name + args[]
    ↓
configured executable + argv[]
    ↓
existing CLI process
    ↓
stdout + stderr + exit_code
    ↓
MCP Tool Result
```

系统分为两个平面：

```text
Control Plane
  配置加载 → 配置校验 → CLI 注册 → Tool/Resource 注册 → 传输启动

Data Plane
  tools/call → Tool 查找 → 请求校验 → Process Runner → Result Adapter → MCP Result
```

Control Plane 决定服务器暴露什么；Data Plane 只执行已经注册的 CLI。请求不能改变 Control Plane 的 executable、cwd、env、timeout 或 Tool 注册表。

CLI2MCP 不重新实现 CLI 的业务能力，也不把 CLI 转换成 API 业务模型。它只负责协议适配、进程启动、结果封装和 Skill 资源暴露。

## 2. MVP 冻结范围

### 2.0 范围守则

CLI2MCP 的本质是一个轻量 MCP 封装器。任何新增设计都必须先回答：它是否是“把已配置 CLI 通过 MCP 暴露并执行”所必需的。如果只是为了治理、运营、计费、身份管理、审计或平台化而增加，则不属于 MVP。

超时、输出截断、stdio 日志隔离和进程回收等内容，只是为了让这个封装器正确完成一次调用的运行时契约；它们不是独立的安全或治理产品能力。

以下内容明确属于非目标：网关路由、工具编排、任务队列、会话存储、沙箱、多租户、统一认证、凭证托管、权限策略、审计平台和计费系统。

### 2.1 必须支持

- 每个 CLI 注册为一个独立 MCP Tool；
- Tool 参数为 `args: string[]`；
- stdio MCP 传输，用于本地集成；
- Streamable HTTP MCP 传输，用于远程部署；
- 一次 Tool 调用对应一个 CLI 进程；
- 非交互式命令；
- 参数数组直传，不拼接 Shell 命令字符串；
- 配置驱动的 CLI 注册；
- Framework Skill Resource；
- Product Skill Resource；
- 返回 `stdout`、`stderr`、`exit_code`、执行耗时和超时状态；
- 配置启动校验；
- 一个 fake CLI 测试夹具；
- 至少三个真实 CLI 的接入验证。

### 2.2 明确不支持

- TTY 或交互式终端；
- 浏览器登录和交互式认证流程；
- 持久 Shell Session；
- 后台任务和任务队列；
- 长任务轮询协议；
- 文件上传下载协议；
- 统一身份认证体系；
- 多租户隔离；
- 凭证托管；
- CLI 权限策略引擎；
- CLI 业务逻辑重写；
- 每个子命令单独生成结构化 Tool；
- Web 管理控制台；
- SaaS 计费和租户管理。

## 3. 总体架构

```text
+------------------------------------------------------------------+
|                           AI Agent                               |
|        LLM + MCP Client + Framework/Product Skill Context        |
+--------------------------------+---------------------------------+
                                 |
                                 | MCP
                    +------------+-------------+
                    |                          |
              stdio transport          Streamable HTTP transport
              local process            remote deployment
                    |                          |
+-------------------+--------------------------+-------------------+
|                         CLI2MCP Server                           |
|                                                                   |
|  +---------------+  +----------------+  +----------------------+ |
|  | Config Loader |  | Tool Registrar  |  | Skill Resource Store | |
|  +-------+-------+  +--------+-------+  +----------+-----------+ |
|          |                   |                     |              |
|          +-------------------+---------------------+              |
|                              |                                    |
|                    +---------v----------+                         |
|                    | Execution Service  |                         |
|                    +---------+----------+                         |
|                              |                                    |
|                    +---------v----------+                         |
|                    | Process Runner     |                         |
|                    +---------+----------+                         |
+------------------------------|------------------------------------+
                               | configured executable + argv[]
                               v
              +------------------------------------------+
              | Existing CLI Runtime                    |
              | dws / gh / gcloud / kubectl / fakecli    |
              +------------------------------------------+
```

## 4. 组件职责

### 4.1 Config Loader

负责：

- 读取 YAML 配置；
- 解析 CLI 注册项；
- 解析默认工作目录、环境变量和超时；
- 解析 Skill 文件路径；
- 检查字段类型和必填字段；
- 在服务器启动阶段拒绝无效配置。

不负责：

- 登录 CLI；
- 读取或刷新第三方 Token；
- 判断 CLI 业务权限；
- 解析 CLI 子命令。

### 4.2 Tool Registrar

负责根据配置动态注册 MCP Tool。每个配置项对应一个 Tool：

```text
registry entry: dws
MCP tool:       dws(args: string[])

registry entry: gh
MCP tool:       gh(args: string[])
```

Tool 描述只包含 CLI 级别的信息和调用方式，不复制完整 Product Skill。

### 4.3 Skill Resource Store

负责暴露只读 Skill Resource：

```text
cli2mcp://framework/remote-cli
cli2mcp://product/dws
cli2mcp://product/gh
```

MVP 的 Product Skill 来源是本地 Markdown 文件。服务器启动时读取并校验文件，Resource 读取时返回内容。

### 4.4 Execution Service

负责：

- 根据 Tool 名称查找注册项；
- 校验 `args` 是字符串数组；
- 合并命令、固定参数、环境变量和工作目录；
- 调用 Process Runner；
- 将执行结果转换为 MCP Tool Result。

它不解析 CLI 的业务参数，也不把参数转换为 JSON API 字段。

### 4.5 Process Runner

负责一次性启动和回收 CLI 子进程：

```text
configured_command + configured_prefix_args + request.args[]
```

执行必须使用操作系统的 argv 形式。默认禁止 Shell 解释器，避免把 MCP 请求重新拼成命令字符串。

### 4.6 Transport Adapter

MCP 业务组件与传输层解耦：

- stdio：由本地 MCP Host 启动 CLI2MCP 进程；
- Streamable HTTP：由部署环境监听 HTTP 端口；
- SSE：不作为新实现目标，仅在未来需要兼容旧客户端时单独评估。

## 5. CLI 注册模型

推荐配置：

```yaml
schema_version: 1

server:
  name: cli2mcp
  version: 0.1.0
  transport: streamable-http
  host: 127.0.0.1
  port: 8000
  endpoint: /mcp

clis:
  - name: dws
    tool_name: dws
    command: dws
    prefix_args: []
    cwd: /workspace
    env: {}
    timeout_seconds: 120
    max_output_bytes: 1048576
    max_concurrency: 1
    skill:
      product: ./skills/dws/SKILL.md

  - name: gh
    tool_name: gh
    command: gh
    prefix_args: []
    cwd: /workspace
    env: {}
    timeout_seconds: 120
    max_output_bytes: 1048576
    skill:
      product: ./skills/gh/SKILL.md
```

字段语义：

| 字段 | 语义 |
|---|---|
| `name` | CLI 注册标识，用于资源关联和诊断 |
| `tool_name` | MCP Tool 名称，默认等于 `name` |
| `command` | 可执行文件名或绝对路径 |
| `prefix_args` | 每次调用前附加的固定参数 |
| `cwd` | 子进程工作目录 |
| `env` | 额外环境变量，覆盖规则由运行时定义 |
| `timeout_seconds` | 单次执行超时 |
| `max_output_bytes` | stdout/stderr 单流返回结果截断上限 |
| `max_concurrency` | 同一个 CLI 允许的最大并发进程数，默认 1 |
| `skill.product` | Product Skill 本地 Markdown 路径 |

### 5.1 启动校验规则

启动时必须拒绝：

- `name` 或 `tool_name` 重复；
- `command` 为空；
- `timeout_seconds <= 0`；
- `max_output_bytes <= 0`；
- Product Skill 路径不存在；
- `cwd` 配置存在但不是目录；
- Tool 名称不符合 MCP/运行时允许的命名规则。
- `schema_version` 不受支持；
- `max_concurrency < 1`。

相对路径统一相对于配置文件所在目录解析，而不是相对于当前 Shell 目录。环境变量配置只允许声明变量名和值，不允许写入凭证或可执行脚本。

启动后不自动热加载配置。MVP 通过重启应用配置变更，避免运行中 Tool 列表和 Skill 列表发生隐式变化。

## 6. MCP Tool 契约

### 6.1 Tool 发现

服务器通过 `tools/list` 返回每个 CLI 一个 Tool。Tool 描述必须包含：

- CLI 的用途；
- `args[]` 的语义；
- 一个原生命令到数组的示例；
- 对应 Product Skill Resource URI。

这样即使客户端不会自动读取 Resource，模型仍能看到最小可用调用说明。

```json
{
  "name": "dws",
  "description": "Execute the configured DWS CLI. Pass native DWS command arguments as an argv array.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "args": {
        "type": "array",
        "items": { "type": "string" },
        "description": "Native DWS CLI arguments without the executable name. Example: [\"contact\", \"user\", \"get-self\", \"-f\", \"json\"]. Read cli2mcp://product/dws for command knowledge."
      }
    },
    "required": ["args"],
    "additionalProperties": false
  }
}
```

### 6.2 调用示例

原生命令：

```text
dws contact user get-self -f json
```

MCP 调用：

```json
{
  "name": "dws",
  "arguments": {
    "args": ["contact", "user", "get-self", "-f", "json"]
  }
}
```

服务器执行：

```text
executable = configured command: dws
argv       = ["contact", "user", "get-self", "-f", "json"]
shell      = false
```

### 6.3 Tool 不负责的语义

Tool 层不负责：

- 判断命令是否符合某个 Product Skill 的业务流程；
- 重新生成 CLI 参数 Schema；
- 自动加入 Shell 管道或重定向；
- 自动猜测缺失参数；
- 自动执行失败命令的重试。

Agent 是否重试由返回的错误结果和 Product Skill 决定。

## 7. Skill 协议

### 7.1 Framework Skill

Framework Skill 是 CLI2MCP 固定提供的调用说明，职责只有三项：

1. 原生命令如何映射到对应 MCP Tool；
2. 命令如何拆成 `args[]`；
3. 如何解释 `stdout`、`stderr`、`exit_code` 和超时。

核心内容：

```markdown
# Remote CLI Usage

When a registered CLI is available as an MCP tool:

1. Do not run the CLI through a local shell.
2. Select the MCP tool whose name matches the CLI.
3. Remove the executable name from the native command.
4. Preserve argument order and pass each argument as one array element.
5. Inspect stdout, stderr, and exit_code.
6. If exit_code is non-zero, use stderr and the product skill to decide what to do.
7. Do not add pipes, redirects, command substitution, or shell operators.
```

### 7.2 Product Skill

Product Skill 由 CLI 所属产品或部署者提供，描述：

- CLI 能力；
- 子命令；
- 参数和选项；
- 业务工作流；
- JSON 输出约定；
- 常见错误及处理方式。

它可以保留原生 CLI 命令示例，但必须通过 Framework Skill 建立远程 Tool 映射。

### 7.3 Skill 的协议落点与发现路径

MCP 没有独立的标准“Skill”对象。CLI2MCP 的 Skill 是一种项目约定，具体落在两种 MCP 能力上：

- Server Instructions：传递简短、稳定的框架调用规则；
- Resources：提供完整 Framework Skill 和 Product Skill 文档。

不能假设所有 MCP Client 会自动读取 Resource。因此 Tool description 必须包含对应 Resource URI，README 和客户端适配层也必须说明如何主动调用 `resources/read`。

Server Instructions 只提供简短、稳定的入口：

```text
This server exposes configured CLI tools.
Read cli2mcp://framework/remote-cli before calling them.
Available product skills: dws, gh.
```

完整内容通过 MCP Resources 读取。Server Instructions 是使用提示，不是权限控制或强制执行机制；实际执行约束必须由确定性的配置和 Process Runner 实现。

### 7.4 Skill 与 Tool 的绑定

CLI 注册项是绑定的唯一来源：

```text
registry.name        → Resource URI segment
registry.tool_name   → MCP Tool name
registry.skill.product → Product Skill Resource content
```

不会根据 Skill 内容自动推断可执行文件，也不会因为 Skill 中出现某个命令就自动注册 CLI。

## 8. 执行生命周期

```text
1. Server starts
2. Load and validate config
3. Resolve Product Skill files
4. Register one MCP Tool per CLI
5. Register Framework/Product Resources
6. Start stdio or Streamable HTTP transport
7. Client lists tools/resources
8. Client reads Framework Skill and Product Skill
9. Client calls CLI Tool with args[]
10. Validate request shape
11. Build executable + argv[] + cwd + env
12. Spawn one non-interactive process
13. Capture stdout/stderr
14. Enforce timeout and output limits
15. Wait for exit
16. Return normalized result
```

## 9. 执行结果契约

成功示例：

```json
{
  "stdout": "{\"name\":\"Alice\"}\n",
  "stderr": "",
  "exit_code": 0,
  "duration_ms": 842,
  "timed_out": false,
  "stdout_truncated": false,
  "stderr_truncated": false
}
```

CLI 业务失败示例：

```json
{
  "stdout": "",
  "stderr": "repository not found\n",
  "exit_code": 1,
  "duration_ms": 213,
  "timed_out": false,
  "stdout_truncated": false,
  "stderr_truncated": false
}
```

超时示例：

```json
{
  "stdout": "partial output\n",
  "stderr": "",
  "exit_code": null,
  "duration_ms": 120000,
  "timed_out": true,
  "stdout_truncated": false,
  "stderr_truncated": false
}
```

可执行文件无法启动时，结果的 `error_type` 为 `spawn_error`，`exit_code` 为 null，`stderr` 保存操作系统返回的诊断文本。

### 9.1 错误分层

| 层级 | 示例 | 返回方式 |
|---|---|---|
| 请求校验错误 | `args` 不是字符串数组 | MCP Tool Error |
| 注册错误 | Tool 不存在 | MCP Tool Error |
| 启动错误 | executable 不存在 | 结构化结果 + `isError` |
| 进程错误 | 无法创建进程 | 结构化结果 + `isError` |
| CLI 业务错误 | exit code 非零 | 保留 stdout/stderr/exit_code |
| 超时 | 超过 timeout | `timed_out=true` |
| 输出限制 | 超过最大字节 | 保留截断标记 |

### 9.2 编码、信号和截断规则

- 默认按 UTF-8 解码；无法解码的字节使用替换字符，并设置 `encoding_replaced=true`；
- stdout 和 stderr 分别按字节限制，超过限制后停止继续缓存对应流；
- 结果必须返回 `stdout_truncated` 和 `stderr_truncated`；
- 子进程被信号终止时，`exit_code` 为 null，并返回 `signal` 字段；
- 超时时终止整个进程组或进程树，而不是只终止父进程；
- Windows 使用 Job Object 或等价进程树终止机制，Unix 使用进程组；
- 二进制输出不在 MVP 中提供专门的 Blob 协议，按 UTF-8 替换策略返回文本结果。

## 10. 传输与部署

### 10.1 stdio

适用于：

- Claude Desktop、Codex、IDE 等本地 Host；
- CLI2MCP 与 Agent 在同一台机器；
- 需要复用本地 CLI 登录状态的场景。

stdio 下，Host 启动 CLI2MCP 子进程，MCP 消息使用 stdin/stdout；CLI2MCP 的日志必须写 stderr，不能污染 stdout 协议流。

### 10.2 Streamable HTTP

适用于：

- Agent 在远端；
- CLI2MCP 部署在企业服务器或工作节点；
- 需要通过反向代理、VPN 或网关接入。

MVP 采用无业务状态的请求模型。单次 Tool 调用不会依赖上一次 Tool 调用在服务器内存中留下的 Shell 会话状态。部署时优先使用 stateless Streamable HTTP；不引入 MCP session affinity、服务端任务状态或持久连接语义。

### 10.3 访问保护边界

CLI2MCP 的默认信任模型：

```text
部署者信任 CLI2MCP 进程所在环境
部署者负责 CLI 的安装、登录和权限
部署者负责 HTTP 入口保护
CLI2MCP 负责 MCP 协议和 CLI 转发
```

默认监听 `127.0.0.1`。如果部署者绑定公网地址，应由反向代理、API Gateway、VPN 或服务网格提供访问保护。MVP 不把用户身份映射到 CLI 账号，也不管理凭证。

可选的静态 Bearer Token 只能作为入口保护便利功能，不构成身份管理、多租户隔离或权限治理。

## 11. 安全与信任边界

即使不建设治理平台，MVP 仍需遵守以下执行安全约束：

- executable 来自服务端注册配置，不能由请求动态指定；
- 参数使用 argv 数组，不经过 Shell；
- 不从请求中拼接环境变量脚本；
- 不允许请求改变 cwd；
- 不允许请求改变 timeout 或输出限制；
- 子进程继承服务进程环境，并由配置 `env` 覆盖同名变量；不把环境变量值写入结果或日志；
- Tool 调用不自动继承交互式终端；
- 服务端日志不记录环境变量值和敏感输出。

这些是适配层正确执行的必要约束，不等同于 CLI2MCP 提供独立权限系统。

## 12. 并发模型

MVP 为每个 CLI 提供可配置的并发上限，默认 `max_concurrency=1`。超过上限的调用在 Semaphore 中等待，不实现独立任务队列；每个调用拥有独立的：

- 子进程；
- stdout/stderr 缓冲；
- 超时计时器；
- 结果对象。

MVP 不实现跨调用事务。如果某个 CLI 依赖串行状态，应由部署者保持默认并发上限，或在未来增加显式的会话/锁扩展。

## 13. 客户端兼容矩阵

| 能力 | MVP 要求 | 兼容说明 |
|---|---|---|
| stdio | 必须 | 本地 MCP Host 使用 |
| Streamable HTTP | 必须 | 远程部署首选 |
| 旧 HTTP+SSE | 不实现 | 只在后续兼容需求明确时增加 |
| Server Instructions | 提供 | 客户端可能展示、注入或忽略 |
| `resources/list` / `resources/read` | 提供 | 客户端不一定自动读取 |
| `tools/list` Tool description | 提供完整最小说明 | 作为 Skill 不自动加载时的兜底 |
| MCP structuredContent | 提供 | 客户端不支持时保留 text 摘要 |

客户端兼容性测试至少覆盖一个本地 stdio Host、一个支持 Streamable HTTP 的远程 Host，以及一个不会自动读取 Resource 的 Host。不能把“Resource 已暴露”误认为“Agent 一定已经读到 Skill”。

## 14. 测试架构

### 13.1 fakecli

先实现独立测试 CLI，而不是直接依赖真实账号：

```text
fakecli list
fakecli get <id>
fakecli create --name <name>
fakecli fail
fakecli sleep <seconds>
fakecli emit-large-output
```

覆盖：

- 动态 Tool 注册；
- 参数顺序和特殊字符；
- stdout/stderr 分流；
- 非零退出码；
- 超时和进程终止；
- 输出截断；
- Skill Resource 读取；
- stdio 调用；
- Streamable HTTP 调用。

### 13.2 真实 CLI 验证

fakecli 通过后，再接入：

- DWS；
- `gh`；
- `gcloud`。

真实 CLI 只用于验证兼容性，不把真实账号和凭证写入自动化测试仓库。

## 15. 验收标准

MVP 只有在以下条件全部满足时才算完成：

1. 新增一个 CLI 只需要配置和 Product Skill，不修改服务端代码；
2. 每个注册 CLI 都出现在 `tools/list`；
3. Tool 名称和配置映射稳定；
4. Agent 能读取 Framework Skill 和 Product Skill；
5. `args[]` 按原顺序传给 CLI；
6. 不经过 Shell 字符串拼接；
7. stdout、stderr、exit code 正确返回；
8. 超时和输出限制可验证；
9. stdio 和 Streamable HTTP 都能调用同一 CLI；
10. 配置错误能在启动阶段被发现；
11. fakecli 测试全部通过；
12. 至少三个真实 CLI 成功接入；
13. 未实现的 TTY、后台任务和持久会话没有被隐式支持。

## 16. 后续扩展点

以下能力不进入 MVP，但架构应保留扩展位置：

- CLI 版本和能力信息；
- Skill 自动生成或版本校验；
- Skill 按需检索；
- 任务取消和后台任务；
- 长任务状态 Resource；
- TTY/交互式会话；
- 多 CLI 工作流；
- 外部身份透传；
- 运行时策略插件；
- OpenTelemetry 追踪；
- 多实例和负载均衡。

这些扩展不能反向改变 MVP 的基本契约：Tool 仍然以 CLI 为边界，CLI 业务逻辑仍由 CLI 自己负责。

## 17. 架构决策记录

### ADR-001：每个 CLI 一个 MCP Tool

选择：`dws(args[])`、`gh(args[])`、`gcloud(args[])`。

原因：让 Tool 名称与 Product Skill 建立直接映射，避免所有 CLI 共用一个语义过宽的执行入口，同时不需要为每个子命令重新建模。

### ADR-002：参数使用 argv 数组

选择：MCP 请求传 `args: string[]`，Process Runner 使用非 Shell argv 执行。

原因：保留 CLI 原生命令边界，避免引入 Shell 解析和额外的命令拼接语义。

### ADR-003：双层 Skill

选择：Framework Skill 由框架维护，Product Skill 由 CLI 产品或部署者提供。

原因：将远程调用方式与 CLI 业务知识分离，避免框架复制每个 CLI 的业务文档。

### ADR-004：无状态单次进程

选择：一次 Tool 调用启动一次非交互式 CLI 进程。

原因：实现简单、边界清晰、易于测试和水平扩展；TTY、长任务和持久会话另行设计。

### ADR-005：CLI2MCP 不接管身份

选择：沿用部署环境和 CLI 自身的认证、凭证和权限机制。

原因：保持通用适配层边界，不把项目扩展为身份治理平台。

## 18. 外部依据

- [MCP Python SDK：运行方式与传输](https://py.sdk.modelcontextprotocol.io/run/)
- [MCP Python SDK：客户端传输](https://py.sdk.modelcontextprotocol.io/client/transports/)
- [MCP Server Instructions](https://blog.modelcontextprotocol.io/posts/2025-11-03-using-server-instructions/)
- [MCP TypeScript SDK：Server、Tools、Resources 与 transports](https://ts.sdk.modelcontextprotocol.io/server)

