# Easy Memory MCP

[English](README.md) | **中文**

轻量级、本地优先的 AI Agent 个人记忆中心，基于 **LanceDB** 和 **Model Context Protocol (MCP)** 构建。

多个 Agent（Claude Code、OpenClaw、Cursor 等）连接同一个 MCP 服务器，通过语义向量搜索存取长期记忆 —— 无需任何外部数据库进程。

## 特性

- **语义搜索** — 基于 LanceDB 的向量相似度搜索，而非简单关键词匹配
- **零基础设施** — LanceDB 嵌入式运行，无需独立数据库服务
- **多 Agent 共享** — 一份记忆存储，多个 Agent 共同使用
- **命名空间隔离** — 按项目或 Agent 隔离记忆，防止上下文混淆
- **中英文支持** — 使用 `BAAI/bge-m3` 模型，高质量双语嵌入
- **本地优先** — 所有数据保存在本地 `~/memory-mcp/`，隐私安全
- **自动去重** — 保存时自动检测相似记忆，避免冗余
- **记忆整合** — 合并相似记忆，保持存储整洁

## 架构

```
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│ Claude Code  │  │  OpenClaw   │  │  Cursor ...  │
└──────┬───────┘  └──────┬──────┘  └──────┬───────┘
       │    MCP (stdio/SSE)│               │
       └─────────┬─────────┘───────────────┘
                 │
       ┌─────────▼──────────┐
       │  Easy Memory MCP    │
       │  (Python + FastMCP) │
       ├────────────────────┤
       │  Memory Manager     │  ← 去重 / 整合 / 衰减
       │  Embedding Engine   │  ← 本地模型或 API
       │  Namespace Router   │  ← 多项目隔离
       └─────────┬──────────┘
                 │
       ┌─────────▼──────────┐
       │      LanceDB        │
       │   ~/memory-mcp/     │
       │   (嵌入式, 本地)     │
       └────────────────────┘
```

## 使用场景

Easy Memory MCP 专为需要持久化、可搜索记忆的 AI Agent 设计。以下是常见场景：

- **个人开发助手** — Claude Code 跨会话记住你的编码偏好、项目决策和技术上下文，无需重复说明。
- **多 Agent 知识共享** — 多个 Agent（Claude Code、Cursor、自定义机器人）共享同一记忆存储，通过命名空间隔离实现知识互通。
- **项目上下文持久化** — 架构决策、API 约定和部署说明跨会话保留。数周后回来，Agent 已知晓项目全貌。
- **反馈循环** — Agent 保存纠正（"TypeScript 中不要用 `any`"），在未来会话中避免重复犯错。
- **参考资料库** — 构建可搜索的知识库，记录开发中发现的解决方案、代码片段和调试技巧。

详细示例请参阅 [Use Cases](docs/use-cases.md)。

## 快速开始

### 一键安装（推荐）

```bash
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp
bash install.sh
```

交互式安装器支持：包安装、Claude Code MCP 注册、systemd 服务部署、嵌入模型下载。

非交互式：

```bash
bash install.sh --install          # 完整安装
bash install.sh --download-model   # 下载嵌入模型
bash install.sh --status           # 查看状态
```

### 手动安装

```bash
pip install easy-memory-mcp
```

或从源码安装：

```bash
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp
pip install -e ".[dev]"
```

### 运行

```bash
# stdio 传输（默认，适配 Claude Code / Cursor）
python -m easy_memory_mcp

# SSE 传输（持久化服务，推荐）
python -m easy_memory_mcp --transport sse --port 8135

# Streamable HTTP 传输（最新，推荐远程访问）
python -m easy_memory_mcp --transport streamable-http --port 8135
```

SSE/HTTP 传输模式启动时会预加载嵌入模型，首次工具调用即时响应。

### 注册到 MCP 客户端

**Claude Code**（SSE，推荐 — 通过 `claude` CLI）：

```bash
claude mcp add memory -s user --transport sse http://localhost:8135/sse
```

**Claude Code**（stdio — 配置文件 `~/.claude.json` 或 `.mcp.json`）：

```json
{
  "mcpServers": {
    "memory": {
      "command": "python",
      "args": ["-m", "easy_memory_mcp"],
      "env": {
        "MEMORY_MCP_PATH": "/home/you/memory-mcp"
      }
    }
  }
}
```

**Cursor / Windsurf**（`.cursor/mcp.json`）：

```json
{
  "mcpServers": {
    "memory": {
      "url": "http://localhost:8135/sse"
    }
  }
}
```

**远程访问**（通过 HTTPS 反向代理）：

```json
{
  "mcpServers": {
    "memory": {
      "url": "https://your-domain.com/sse"
    }
  }
}
```

### 健康检查

```bash
curl http://localhost:8135/health
# {"status":"ok","uptime_seconds":123.4,"namespace":"default","storage_path":"/home/you/memory-mcp"}
```

## Agent 提示词模板

为了获得最佳效果，需要配置 AI Agent 的系统提示词/规则，使其自动检索和保存记忆。现成模板在 [`prompts/`](prompts/) 目录中：

### Claude Code

将 [`prompts/claude-code-memory.md`](prompts/claude-code-memory.md) 的内容复制到项目的 `CLAUDE.md`（或 `~/.claude/CLAUDE.md` 全局生效）。

### Cursor

Cursor 使用 [Rules](https://docs.cursor.com/context/rules) — 项目级提示词文件，会注入到每次对话中。

将 `.mdc` 文件复制到项目的 `.cursor/rules/` 目录：

| 文件 | 说明 |
|------|------|
| [`cursor-memory-light.mdc`](prompts/cursor-memory-light.mdc) | 轻量版 — 回答前搜索，有价值时保存 |
| [`cursor-memory-strict.mdc`](prompts/cursor-memory-strict.mdc) | 严格版 — 强制搜索，明确保存条件 |
| [`cursor-memory-light-cn.mdc`](prompts/cursor-memory-light-cn.mdc) | 轻量版（中文） |
| [`cursor-memory-strict-cn.mdc`](prompts/cursor-memory-strict-cn.mdc) | 严格版（中文） |

```bash
# 示例：安装轻量版
mkdir -p .cursor/rules
cp prompts/cursor-memory-light-cn.mdc .cursor/rules/memory-workflow.mdc
```

`alwaysApply: true` 前置元数据确保规则在每次对话中生效。

### 其他 Agent

对于支持系统提示词的任何 Agent，核心指令为：

1. **回答前** — 调用 `memory_search(query=<用户请求>, top_k=5)`
2. **保存时** — 调用 `memory_save(content=..., type=..., tags=[...], importance=...)`
3. **禁止保存** 凭据、一次性信息或未确认的推测

## MCP 工具

| 工具 | 说明 |
|---|---|
| `memory_save` | 保存新记忆，自动生成嵌入并检查去重 |
| `memory_search` | 语义相似度搜索，支持类型/标签/命名空间过滤 |
| `memory_get` | 按 ID 获取记忆 |
| `memory_update` | 更新记忆内容或标签（自动重新嵌入） |
| `memory_delete` | 按 ID 删除记忆 |
| `memory_list` | 列出记忆，支持按类型、标签、命名空间过滤 |
| `memory_consolidate` | 合并相似记忆，减少冗余 |

### 使用示例（Agent 调用）

```
# 保存记忆
memory_save(content="用户偏好简洁回复，不使用 emoji", type="feedback", tags=["风格"], namespace="default")

# 搜索记忆
memory_search(query="用户沟通偏好", top_k=5)

# 列出所有反馈类型记忆
memory_list(type="feedback", limit=20)
```

## 数据模型

每条记忆包含以下字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID，自动生成 |
| `content` | string | 记忆文本内容 |
| `type` | string | `user` / `feedback` / `project` / `reference` / `conversation` |
| `tags` | list[string] | 可搜索的标签 |
| `namespace` | string | 项目或 Agent 作用域（默认: `"default"`） |
| `source` | string | 创建来源（如 `"claude-code"`） |
| `importance` | float | 重要性评分 0–1，用于排序和衰减 |
| `access_count` | int | 访问次数统计 |
| `created_at` | datetime | 创建时间 |
| `updated_at` | datetime | 最后修改时间 |
| `last_accessed_at` | datetime | 最后访问时间 |

## 配置

通过环境变量配置：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `MEMORY_MCP_PATH` | `~/memory-mcp` | LanceDB 数据文件目录 |
| `MEMORY_MCP_EMBEDDING_MODEL` | `BAAI/bge-m3` | sentence-transformers 模型名称 |
| `MEMORY_MCP_EMBEDDING_DIM` | `1024` | 嵌入向量维度 |
| `MEMORY_MCP_DEDUP_THRESHOLD` | `0.95` | 去重相似度阈值（0–1） |
| `MEMORY_MCP_NAMESPACE` | `default` | 默认命名空间 |
| `MEMORY_MCP_EMBEDDING_BACKEND` | `local` | `local` 或 `openai` |
| `OPENAI_API_KEY` | _(未设置)_ | 设置后使用 OpenAI 嵌入替代本地模型 |
| `MEMORY_MCP_OPENAI_MODEL` | `text-embedding-3-small` | OpenAI 嵌入模型（使用 API 时） |
| `HF_HUB_OFFLINE` | _(未设置)_ | 设为 `1` 禁止 HuggingFace 在线检查（服务部署推荐） |

## 技术栈

- **[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)** — Model Context Protocol 服务端框架
- **[LanceDB](https://lancedb.com/)** — 嵌入式向量数据库（无需独立服务进程）
- **[sentence-transformers](https://www.sbert.net/)** — 本地嵌入模型（默认: BGE-M3）
- **[PyArrow](https://arrow.apache.org/docs/python/)** — LanceDB Schema 和数据处理

## 与同类方案对比

| 特性 | Easy Memory MCP | 官方 MCP Memory | mcp-memory-service | Mem0 |
|---|---|---|---|---|
| 向量语义搜索 | 支持 | 不支持（仅关键词） | 支持 | 支持 |
| 零外部依赖 | 是（嵌入式 DB） | 是（JSON 文件） | 否（ChromaDB） | 否（Qdrant） |
| 中文支持 | 支持（BGE-M3） | 不适用 | 不支持 | 不支持 |
| 命名空间隔离 | 支持 | 不支持 | 不支持 | 较弱 |
| 记忆整合 | 支持 | 不支持 | 支持 | 支持 |
| 本地优先 | 是 | 是 | 是 | 可选 |

## 路线图

- [x] Phase 1 — 核心功能: LanceDB 存储、嵌入引擎、7 个 MCP 工具、测试
- [x] Phase 2 — 增强功能: 命名空间隔离、去重、记忆整合、健康检查端点
- [ ] Phase 3 — 生态建设: 认证与多用户、Web UI、导入导出、重要性衰减

## 示例演示

独立的演示脚本展示核心 API — 保存、搜索、去重、更新、删除：

```bash
pip install -e ".[dev]"
python examples/demo.py
```

完整源码见 [`examples/demo.py`](examples/demo.py)。

## 参与贡献

欢迎贡献！详见 [CONTRIBUTING_CN.md](CONTRIBUTING_CN.md)：

- 开发环境搭建和代码风格
- 如何添加新 MCP 工具或嵌入后端
- 提交信息规范和 PR 指南
- 问题报告指南

## 许可证

MIT
