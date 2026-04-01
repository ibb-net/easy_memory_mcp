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

## 快速开始

### 安装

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

# SSE 传输（适配 Web Agent）
python -m easy_memory_mcp --transport sse --port 8765
```

### 在 Claude Code 中注册

在 MCP 配置文件中添加（`~/.claude.json` 或项目 `.mcp.json`）：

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
| `MEMORY_EMBEDDING_MODEL` | `BAAI/bge-m3` | sentence-transformers 模型名称 |
| `MEMORY_EMBEDDING_DIM` | `1024` | 嵌入向量维度 |
| `MEMORY_DEDUP_THRESHOLD` | `0.95` | 去重相似度阈值（0–1） |
| `MEMORY_DEFAULT_NAMESPACE` | `default` | 默认命名空间 |
| `OPENAI_API_KEY` | _(未设置)_ | 设置后使用 OpenAI 嵌入替代本地模型 |
| `MEMORY_OPENAI_MODEL` | `text-embedding-3-small` | OpenAI 嵌入模型（使用 API 时） |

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

- [x] Phase 1 — 核心功能: LanceDB 存储、嵌入引擎、6 个 MCP 工具、测试
- [ ] Phase 2 — 增强功能: 命名空间隔离、去重、记忆整合、重要性衰减
- [ ] Phase 3 — 生态建设: SSE 传输、Claude Code hooks 集成、导入导出、Web UI

## 许可证

MIT
