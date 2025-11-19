# 🧾 IDRS DocPrep API

**IDRS DocPrep API** is a Django-based service for the **Intelligent Document Recognition System (IDRS)**.  
It provides document preparation, enhancement, and validation features to improve document quality and consistency.  

This project follows strict **code quality** and **commit message** standards using:
- 🧹 [Ruff](https://github.com/astral-sh/ruff) for linting and formatting  
- 💬 [Commitizen](https://github.com/commitizen-tools/commitizen) for standardized commit messages  
- 🪝 [Pre-commit](https://pre-commit.com/) hooks for automated checks  

---

## ⚙️ Prerequisites

- **Python 3.12** or higher  
- **uv** (modern Python package and environment manager)  
- **Git** (for version control)

---

## Installation

### 1. Install uv

If you don't have `uv` installed, install it using one of the following methods:

**On macOS and Linux:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**On Windows:**
```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Using pip:**
```bash
pip install uv
```

### 2. Clone the Repository

```bash
git clone <repository-url>
cd idrs-docprep-api
```

### 3. Install Dependencies

Install the project dependencies using `uv`:

```bash
uv sync
```

This will:
- Create a virtual environment
- Install all project dependencies
- Install development dependencies

## Development Setup

### Install Development Tools

Development dependencies (including pre-commit hooks, ruff, and commitizen) are automatically installed with `uv sync`.

### Set Up Pre-commit Hooks

```bash
uv run pre-commit install --hook-type commit-msg --hook-type pre-push
```

## Common Commands

### Add a New Dependency

```bash
uv add <package-name>
```

### Add a Development Dependency

```bash
uv add --dev <package-name>
```

### Remove a Dependency

```bash
uv remove <package-name>
```

### Update Dependencies

```bash
uv sync --upgrade
```

## Contributing

1. Make sure pre-commit hooks are installed
2. Follow conventional commits format (enforced by commitizen)
3. Run linting before committing: `uv run ruff check .`
4. Format code: `uv run ruff format .`
