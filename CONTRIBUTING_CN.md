# 贡献指南

[English](CONTRIBUTING.md) | **中文**

感谢你对本项目的关注！本指南将帮助你快速上手参与贡献。

## 开发环境搭建

```bash
# 克隆仓库
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp

# 以开发模式安装（含所有可选依赖）
pip install -e ".[dev]"

# 验证安装
pytest
ruff check .
```

## 代码风格

本项目使用 [Ruff](https://docs.astral.sh/ruff/) 进行代码检查和格式化。

- **目标版本**: Python 3.11+
- **行宽限制**: 100 字符
- **风格**: PEP 8，由 Ruff 强制执行

提交 PR 前，请确保代码通过检查：

```bash
ruff check .          # 代码检查
ruff format --check . # 格式检查
ruff format .         # 自动格式化
```

### 命名规范

- 函数和变量: `snake_case`
- 类名: `PascalCase`
- 常量: `UPPER_SNAKE_CASE`
- 私有方法/属性: `_leading_underscore`

### 文档字符串

公共函数和类使用 [Google 风格](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings) 文档字符串：

```python
def memory_save(content: str, type: str = "reference") -> str:
    """保存一条新记忆并自动生成嵌入向量。

    Args:
        content: 要记住的文本内容。
        type: 记忆类别（user/feedback/project/reference）。

    Returns:
        包含状态和已保存记忆记录的 JSON 字符串。
    """
```

## 运行测试

```bash
# 运行所有测试
pytest

# 详细输出
pytest -v

# 运行特定测试文件
pytest tests/test_store.py

# 运行特定测试
pytest tests/test_store.py::test_save_and_get
```

测试使用 `pytest-asyncio` 支持异步测试。测试夹具会创建临时目录用于 LanceDB 存储，不会影响真实数据。

## 项目结构

```
easy_memory_mcp/
├── __init__.py       # 版本号
├── __main__.py       # CLI 入口
├── server.py         # MCP 服务器和工具处理器
├── store.py          # LanceDB 封装（Schema、CRUD、搜索）
├── embeddings.py     # 嵌入后端抽象
└── config.py         # 环境变量配置
tests/
├── test_store.py     # 存储层测试
└── test_server.py    # MCP 工具处理器测试
```

## 提交更改

### 工作流

1. **Fork** 仓库并创建功能分支：
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **编写代码** — 保持每次提交专注且原子化。

3. **编写测试** — 为新功能或 Bug 修复添加测试。

4. **验证更改**：
   ```bash
   pytest              # 所有测试通过
   ruff check .        # 无 lint 错误
   ruff format --check . # 格式正确
   ```

5. **提交 Pull Request** — 目标分支为 `main`。

### 提交信息规范

使用清晰、描述性的提交信息：

```
feat: 添加过期记忆的重要性衰减
fix: 修复 memory_list 空标签过滤问题
docs: 添加多 Agent 使用场景示例
refactor: 简化去重阈值比较逻辑
test: 添加记忆整合边界测试
```

前缀约定：
- `feat:` — 新功能
- `fix:` — Bug 修复
- `docs:` — 仅文档变更
- `refactor:` — 代码重构（无行为变化）
- `test:` — 添加或更新测试
- `chore:` — 构建、CI 或工具变更

### Pull Request 指南

- **标题**: 简短描述性（不超过 70 字符）
- **描述**: 说明做了*什么*以及*为什么*
- **测试**: 新功能或 Bug 修复需包含测试
- **范围**: 保持 PR 聚焦 — 每个 PR 一个功能或修复
- **破坏性变更**: 在 PR 描述中注明

## 添加新 MCP 工具

1. 在 `server.py` 中使用 `@mcp.tool()` 装饰器定义工具处理器
2. 在 `store.py` 中实现存储逻辑（如需要）
3. 在 `test_server.py` 和 `test_store.py` 中添加测试
4. 在 `docs/tools.md` 和 README 工具表中补充文档
5. 如工具改变了项目接口，更新 `CLAUDE.md`

## 添加嵌入后端

1. 在 `embeddings.py` 中实现 `EmbeddingBackend` 协议
2. 在 `create_embedding_backend()` 工厂函数中添加后端选项
3. 在 `config.py` 中添加配置变量
4. 在 `docs/configuration.md` 和 README 中记录新环境变量

## 报告问题

提交 Issue 时请包含：

- **问题描述**: 实际行为 vs. 预期行为
- **复现步骤**: 触发问题的最小命令
- **环境信息**: Python 版本、操作系统、安装方式
- **日志/错误**: 完整的报错信息或堆栈跟踪

## 有疑问？

欢迎在 [Discussions](https://github.com/ibb-net/easy_memory_mcp/discussions) 中讨论或提交 Issue。

## 许可证

参与贡献即表示同意你的贡献将按 [MIT 许可证](LICENSE) 发布。
