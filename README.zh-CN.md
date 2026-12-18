# CLI2MCP

[English](README.md) | 简体中文

CLI2MCP 将已有的非交互式命令行程序提供给 MCP 客户端。一个可执行程序对应一个工具，无需为每个子命令单独编写处理函数。客户端通过参数数组调用程序，取得结构化结果，并可读取配套的用法文档。启用动态绑定后，所有者可以在客户端连接后添加、更新或撤下工具。

## 本地试用

在仓库根目录，用 Python 3.12 虚拟环境运行：

    python -m pip install .
    python -m cli2mcp --config examples/config.yaml

让 MCP 客户端连接 `http://127.0.0.1:8765/mcp`，列出工具，再用 `{"args":["list"]}` 调用 `fakecli`。如果由客户端启动服务进程，在启动命令末尾加 `--transport stdio`。

| 要做什么 | 从哪里开始 |
|---|---|
| 用 YAML 注册已有 CLI | [配置示例](examples/) · [架构说明](docs/cli2mcp-architecture-design.md) |
| 先连接空实例，再通过网页和 Agent 绑定 CLI | [动态绑定指南](docs/dynamic-binding.md) |
| 运行离线测试 | 安装 Git 和 ripgrep，执行 `python -m pip install ".[dev]"` 和 `python -m pytest -q` |

同一实例共用服务账号的 CLI 环境。程序通过启动探测，不保证文档中的每条命令都适用于该版本。业务登录与租户隔离由 CLI 或部署环境负责。

## 论文与复现

**《向已连接的智能体发布远程 CLI 能力：通过 MCP 绑定可执行程序与用法文档》**  
Wang Kang，独立研究者，中国合肥。

[中文 PDF](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.zh-CN.pdf) · [中文 Word](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.zh-CN.docx) · [中文全文](docs/paper/manuscript.zh-CN.md) · [英文 PDF](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.pdf) · [英文 Word](https://github.com/WangKangAandy/cli2mcp/releases/download/bilingual-2026-12-14/paper.docx) · [英文论文固定版本](https://github.com/WangKangAandy/cli2mcp/tree/paper-review-2026-12-14)

完整实验驱动、逐次记录和复现说明保存在[论文发行页](https://github.com/WangKangAandy/cli2mcp/releases/tag/bilingual-2026-12-14)。下载 **Source code (zip)**，解压后在快照根目录运行 `python -m benchmark.verify_paper_package`。主分支仅保留[本地传输基准](benchmark/README.md)，验证器有意只放在论文快照中。

## 许可

CLI2MCP 按 [PolyForm Noncommercial License 1.0.0](LICENSE) 提供，可用于非商业研究和实验。如拟将软件用于商业用途、商业分发或集成到商业产品及服务中，且用途超出该许可证的授权范围，须另行取得版权人 Wang Kang 的商业授权：<wangkang_andy@163.com>。

具体许可范围以许可证原文为准。再分发软件时须保留[必要声明](NOTICE)。第三方材料沿用各自的许可。
