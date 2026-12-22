# 动态绑定：实现前架构复核与验收契约

现有 YAML 支持空 clis；server.build_server 在启动时注册 Tool/Resource，ExecutionService 持有进程级、每 CLI 的并发信号量，Product Skill 是启动快照。重新读取 YAML 本身不会刷新 SDK 注册表。每次改动重建整个服务或直接修改 SDK 私有字典均不合适。

决策：保留原有静态 YAML 路径。新增可选 HTTP 管理模式；分离浏览器所有者操作、Agent 提案和服务端验证。动态 CLI 使用同一 ExecutionService、同一 MCP 结果契约；单个不可变绑定同时携带执行入口与文档，提交成功后替换映射。资源与工具使用公开的 list/read/call 接口提供。不实现任意命令安装、跨租户路由、远程 shell、源码构建、热卸载正在运行的进程或业务登录。

验收点：

- 零业务 CLI 可启动，连接方能取得普通管理页 URL；URL 本身不是管理员凭证。
- 网页提交来源及 Skill；当前 Agent 获取服务器平台、复用候选和请求，提出 existing / release / manual。仓库首页本身不构成安装计划。
- 浏览器所有者审核精确方案；下载只允许已批准仓库的版本化单文件发行物，并检查 SHA256。Skill 从固定提交的 raw Markdown 下载。可执行验证在服务端进行。
- Skill 或执行验证失败不发布；失败更新不破坏之前的绑定；冲突或过时的表单不能覆盖更新。解绑撤销 Tool 与 Resource，不删除现有程序和凭证。在途调用使用开始时的快照。
- 单进程、单写者持久化；重启恢复。客户重列 tools/resources 可见变化；不承诺所有 Host 自动刷新或自动弹浏览器。
- 测试静态兼容、未经授权不能变更、完整 HTTP CRUD、校验失败与重启；正式论文的冻结试验不作为新功能证据。

## 从空实例开始

在受信任的服务端终端执行（会显示一次随机管理密码，不要放进 MCP 配置或转发给 Agent）：

```text
python -m cli2mcp.binding_init .local/my-bindings --port 8765 --allow-release jqlang/jq
python -m cli2mcp --config .local/my-bindings/server.json --bindings-policy .local/my-bindings/policy.json
```

如果程序已部署，也可以在初始化时传入 `--existing OWNER/REPO=/absolute/path/to/program`（Windows 用实际绝对路径）。这只是指定信任来源，**不注册任何业务 Tool**。静态 YAML 不需改动；不加 `--bindings-policy` 不启动管理页或提案工具。

1. 客户端连接 `http://127.0.0.1:8765/mcp`。若无业务 CLI，可调用 `manage_clis()` 取得管理页 `/bindings`。用户用账号 `owner` 和自己的管理密码打开网页。
2. 输入 Tool 名、GitHub 仓库或版本化发行物 URL，以及指向完整 commit 的 raw Markdown URL。网页显示配置请求 ID；把 **ID** 给当前 Agent 即可，不给管理密码。
3. Agent 调用 `manage_clis(request_id=...)`，结合 OS、架构、复用候选、发行文档提出方案：`propose_cli_binding(request_id=..., mode="existing")`；或 `mode="release", asset="https://github.com/OWNER/REPO/releases/download/TAG/FILE", sha256="..."`；不支持时用 `mode="manual", reason="..."`。不安装依赖、不运行 README 安装命令。仓库和 raw Skill URL 可来自不同项目。
4. 刷新管理页，核对仓库、文件和发布方提供的校验值，再点击确认。支持 GitHub Releases **单个原生可执行文件**，最大 64 MiB；Skill 最大 512 KiB。MVP 的启动探针为固定的 `--version`；没有该选项的 CLI 应走人工配置/静态 YAML。探测成功只表示可启动，业务授权状态仍未知。
5. 客户端重新列举 Tool/Resource，或在缓存列表的 Host 中重新连接；Tool 名即网页中的名称，文档 URI 是 `cli2mcp://product/<name>`。用同名创建新请求即更新；管理页可解除绑定。旧文件保留，不触碰现有登录和已安装程序。

### 部署界限

每个实例由一个进程拥有同一持久化 state 目录；不要多 worker 共用。工作目录按 Tool 独立，升级保留。恢复时如信任策略或已验证文件哈希不匹配，对应绑定停用，其他绑定照常。state 置于受限持久卷，保留请求和历史版本；请纳入磁盘容量/备份管理，不把它当成凭证库。只运行服务所有者信任的 CLI：程序仍以服务账号运行，管理页不是 OS 沙箱。

固定版本的 Skill 也接受 GitHub 的 `/blob/<40位提交>/...md`（转为 raw URL）和 `https://cdn.jsdelivr.net/gh/OWNER/REPO@<40位提交>/...md`。一个下载最多重试一次临时网络故障；不自动重试命令。管理变更串行化，下载/验证期间业务调用继续。失败或取消的准备目录、旧版本目录可能留在持久卷；停服后核对活动引用再做清理。

GitHub 文档链接优先通过官方 Contents API 请求原始字节；遇到限流或网络错误则尝试同一提交的 raw URL。每个来源单独限制下载大小和超时。网络不可用时配置请求失败，原绑定保持不变。

existing 模式复用受信任路径而不复制程序：外部升级可能改变后续执行的文件，恢复时重新核对哈希；release 模式使用独立版本目录。SHA256 要由所有者对照发布方提供的值核实，不证明程序本身安全。启动探针会以服务账户执行程序并继承服务环境。动态模式不提供任意 env、prefix_args 或自选 cwd；需要这些的 CLI 使用静态 YAML。

默认 loopback。多设备部署时将 `public_url` 设为代理的外部 HTTPS **origin**，由代理保护业务 MCP 入口；代理同时转发 `/bindings` 并保留 Authorization 和浏览器 Origin，不要公开未保护的业务端点。管理页有独立 Basic 认证及 POST Origin 校验；旧配置模式没有这个管理入口。业务客户端持请求 ID 只能看提案信息、提交建议，不能批准、删除或获得管理密码。网页不自动唤醒已经结束的 Agent 会话。

可选的提案字段 `references` 是相对根 Skill 所在目录的 Markdown 路径列表，例如 `["references/commands.md"]`。每项沿用根文档的仓库和固定提交，最多 8 项、每项 512 KiB；只抓取显式列出的文档。所有者在确认页查看清单。客户端通过 resources/list 和 resources/read 发现和读取引用。任一引用获取或验证失败都不发布本次候选，重启时一并核验已保存的引用摘要。
