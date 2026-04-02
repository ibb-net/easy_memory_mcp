# Contributing to Easy Memory MCP

**English** | [中文](CONTRIBUTING_CN.md)

Thank you for your interest in contributing! This guide will help you get started.

## Development Setup

```bash
# Clone the repository
git clone https://github.com/ibb-net/easy_memory_mcp.git
cd easy_memory_mcp

# Install in development mode with all extras
pip install -e ".[dev]"

# Verify the setup
pytest
ruff check .
```

## Code Style

This project uses [Ruff](https://docs.astral.sh/ruff/) for linting and formatting.

- **Target**: Python 3.11+
- **Line length**: 100 characters
- **Style**: PEP 8, enforced by Ruff

Before submitting a PR, ensure your code passes:

```bash
ruff check .          # Lint
ruff format --check . # Format check
ruff format .         # Auto-format (if needed)
```

### Naming Conventions

- Functions and variables: `snake_case`
- Classes: `PascalCase`
- Constants: `UPPER_SNAKE_CASE`
- Private methods/attributes: `_leading_underscore`

### Docstrings

Use [Google-style](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings) docstrings for public functions and classes:

```python
def memory_save(content: str, type: str = "reference") -> str:
    """Store a new memory with automatic embedding.

    Args:
        content: The text content to remember.
        type: Memory category (user/feedback/project/reference).

    Returns:
        JSON string with status and saved memory record.
    """
```

## Running Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run a specific test file
pytest tests/test_store.py

# Run a specific test
pytest tests/test_store.py::test_save_and_get
```

Tests use `pytest-asyncio` for async test support. Test fixtures create temporary directories for LanceDB storage to avoid polluting real data.

## Project Structure

```
easy_memory_mcp/
├── __init__.py       # Version
├── __main__.py       # CLI entry point
├── server.py         # MCP server & tool handlers
├── store.py          # LanceDB wrapper (schema, CRUD, search)
├── embeddings.py     # Embedding backend abstraction
└── config.py         # Configuration from env vars
tests/
├── test_store.py     # Storage layer tests
└── test_server.py    # MCP tool handler tests
```

## Making Changes

### Workflow

1. **Fork** the repository and create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make changes** — keep commits focused and atomic.

3. **Write tests** for new functionality or bug fixes.

4. **Verify** your changes:
   ```bash
   pytest              # All tests pass
   ruff check .        # No lint errors
   ruff format --check . # Formatting OK
   ```

5. **Submit a Pull Request** against the `main` branch.

### Commit Messages

Use clear, descriptive commit messages:

```
feat: add importance decay for stale memories
fix: handle empty tag list in memory_list filter
docs: add use case examples for multi-agent setup
refactor: simplify dedup threshold comparison
test: add edge case tests for consolidation
```

Prefix conventions:
- `feat:` — new feature
- `fix:` — bug fix
- `docs:` — documentation only
- `refactor:` — code restructuring (no behavior change)
- `test:` — adding or updating tests
- `chore:` — build, CI, or tooling changes

### Pull Request Guidelines

- **Title**: Short and descriptive (under 70 characters)
- **Description**: Explain *what* changed and *why*
- **Tests**: Include tests for new features or bug fixes
- **Scope**: Keep PRs focused — one feature or fix per PR
- **Breaking changes**: Document in the PR description

## Adding a New MCP Tool

1. Define the tool handler in `server.py` using the `@mcp.tool()` decorator
2. Implement the storage logic in `store.py` (if needed)
3. Add tests in both `test_server.py` and `test_store.py`
4. Document the tool in `docs/tools.md` and the README tool table
5. Update `CLAUDE.md` if the tool changes the project's interface

## Adding an Embedding Backend

1. Implement the `EmbeddingBackend` protocol in `embeddings.py`
2. Add the backend option to `create_embedding_backend()` factory
3. Add configuration variables to `config.py`
4. Document new env vars in `docs/configuration.md` and the README

## Reporting Issues

When opening an issue, include:

- **Description**: What happened vs. what you expected
- **Steps to reproduce**: Minimal commands to trigger the issue
- **Environment**: Python version, OS, install method
- **Logs/errors**: Full traceback or error output

## Questions?

Open a [Discussion](https://github.com/ibb-net/easy_memory_mcp/discussions) or an issue for questions about the codebase or architecture.

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
