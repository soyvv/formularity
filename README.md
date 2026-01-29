# Formularity

A Python-based interactive formula management desktop app with visual DAG (Directed Acyclic Graph) computation.

## Overview

Formularity lets you define computation graphs declaratively in Python and visualize/evaluate them through an interactive UI. It consists of two main components:

1. **formularity-dag**: A standalone Python package for defining computation DAGs
2. **Formularity App**: A NiceGUI-based desktop application for visualizing and evaluating formulas

## Features

- Declarative formula definitions using Python decorators
- Automatic dependency resolution between computation nodes
- Interactive D3.js graph visualization
- Support for dataclasses with JSON serialization
- Enum types with dropdown UI widgets
- Context parameters for environment configuration
- Export evaluation results to CSV
- Native desktop app (macOS) via pywebview

## Installation

```bash
# Clone the repository
git clone https://github.com/zzk/formularity.git
cd formularity

# Install dependencies with uv
uv sync
```

## Quick Start

### 1. Define a Formula

Create a Python file with your computation graph:

```python
from formularity_dag import InputPlaceholder, ContextPlaceholder, compute, formula_dataclass

# Define structured data
@formula_dataclass
class Config:
    tax_rate: float = 0.1

# Declare inputs
price = InputPlaceholder("price", float, "Item price", default_val=10.0)
quantity = InputPlaceholder("quantity", int, "Number of items", default_val=1)

# Declare context parameters
config = ContextPlaceholder("config", Config, "Configuration", default_val=Config())

# Define computations
@compute
def subtotal(price, quantity):
    return price * quantity

@compute(is_output=True)
def total(subtotal, config):
    return subtotal * (1 + config.tax_rate)
```

### 2. Run the App

```bash
uv run python src/app_v2.py
```

### 3. Import and Evaluate

1. Click "Import Module" to load your formula file
2. Fill in input values in the "Inputs" tab
3. Click "Evaluate" to compute results
4. View the computation graph and results

## Project Structure

```
formularity/
├── packages/
│   └── formularity-dag/          # Standalone DAG package (pip installable)
│       ├── src/formularity_dag/
│       │   ├── __init__.py
│       │   ├── graph.py          # ComputeGraph, StateNode
│       │   ├── nodes.py          # InputNode, ContextNode
│       │   ├── placeholders.py   # InputPlaceholder, ContextPlaceholder
│       │   ├── decorators.py     # @compute, @formula_dataclass
│       │   └── utils.py          # Dataclass utilities
│       └── pyproject.toml
├── src/
│   ├── app_v2.py                 # Main NiceGUI application
│   ├── module_manager.py         # Dynamic module loading
│   ├── persistence.py            # Evaluation history storage
│   ├── layout_store.py           # Graph layout persistence
│   ├── export.py                 # CSV export functionality
│   ├── sample_formula.py         # Example formula
│   └── static/
│       └── graph_viz_v2.js       # D3.js graph visualization
├── tests/                        # Test suite
├── pyproject.toml                # Root project config
└── build_macos.py                # macOS app builder
```

## Building the macOS App

```bash
# Install build dependencies
uv sync --extra build

# Build the app bundle
uv run python build_macos.py
```

The app will be created at `dist/Formularity.app`.

## formularity-dag Package

The core DAG engine is available as a standalone package:

```bash
pip install formularity-dag

# With JSON serialization support (recommended)
pip install formularity-dag[json]
```

See [packages/formularity-dag/README.md](packages/formularity-dag/README.md) for detailed API documentation.

## Development

```bash
# Run the app in development mode
uv run python src/app_v2.py

# Run tests
uv run pytest tests/
```

## License

MIT
