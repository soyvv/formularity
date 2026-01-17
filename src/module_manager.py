"""
Module Manager - Manages multiple loaded formula modules.

Supports loading and managing multiple formula modules with a configurable limit.
"""

import sys
from importlib import util
from pathlib import Path
from typing import Any, Dict, List, Optional

from formularity_dag import ComputeGraph, InputNode, ContextNode, StateNode, is_dataclass_type
from persistence import Evaluation, EvaluationStore
from layout_store import LayoutStore


class ModuleSession:
    """Represents a single loaded module session with its state."""

    def __init__(self, module_path: Path, module_name: str, graph: ComputeGraph):
        self.module_path = module_path
        self.module_name = module_name
        self.graph = graph

        # Session-specific values
        self.input_values: Dict[str, Any] = {}
        self.context_values: Dict[str, Any] = {}
        self.last_result: Optional[Dict[str, Any]] = None

        # Initialize default values
        self._initialize_values()

    def _initialize_values(self) -> None:
        """Initialize input and context values with appropriate defaults."""
        self.input_values = {}
        self.context_values = {}

        for node in self.graph.nodes.values():
            if isinstance(node, ContextNode):
                # Use node's default_val if provided, otherwise use type-based default
                default_value = node.default_val if node.default_val is not None else self._get_default_value(node.dtype)
                self.context_values[node.name] = default_value
            elif isinstance(node, InputNode):
                # Use node's default_val if provided, otherwise use type-based default
                default_value = node.default_val if node.default_val is not None else self._get_default_value(node.dtype)
                self.input_values[node.name] = default_value

    def _get_default_value(self, dtype: type) -> Any:
        """Get a sensible default value for a data type."""
        if dtype == int:
            return 0
        elif dtype == float:
            return 0.0
        elif dtype == str:
            return ""
        elif dtype == bool:
            return False
        elif dtype == list:
            return []
        elif dtype == dict:
            return {}
        elif is_dataclass_type(dtype):
            return {}
        else:
            return None

    def set_input_value(self, name: str, value: Any) -> None:
        """Set the value for an input node."""
        if name not in self.graph.nodes:
            raise ValueError(f"No node named '{name}'")

        node = self.graph.nodes[name]
        if isinstance(node, ContextNode):
            self.context_values[name] = value
        elif isinstance(node, InputNode):
            self.input_values[name] = value
        else:
            raise ValueError(f"Node '{name}' is not an input or context node")

    def get_input_value(self, name: str) -> Any:
        """Get the current value for an input or context node."""
        if name in self.input_values:
            return self.input_values[name]
        elif name in self.context_values:
            return self.context_values[name]
        else:
            raise ValueError(f"No input/context node named '{name}'")

    def evaluate(self) -> Dict[str, Any]:
        """Evaluate the graph with current input/context values."""
        all_inputs = {**self.input_values, **self.context_values}
        result = self.graph.evaluate(all_inputs)
        self.last_result = result
        return result

    def is_ready_to_evaluate(self) -> bool:
        """Check if all inputs have non-None values."""
        for node in self.graph.nodes.values():
            if isinstance(node, InputNode):
                value = self.get_input_value(node.name)
                if value is None:
                    return False
        return True


class ModuleManager:
    """
    Manages multiple loaded formula modules.

    Supports loading multiple modules with a configurable limit.
    Each module has its own session with independent state.
    """

    def __init__(self, max_modules: int = 5, storage_path: Optional[Path] = None):
        """
        Initialize the module manager.

        Args:
            max_modules: Maximum number of modules that can be loaded
            storage_path: Optional directory path for storage (defaults to ~/.formularity_data)
        """
        self.max_modules = max_modules
        self.sessions: Dict[str, ModuleSession] = {}  # module_name -> session
        self.active_module: Optional[str] = None

        # If storage_path is provided, use it as the directory; otherwise both stores use their defaults
        if storage_path is None:
            storage_dir = Path.home() / ".formularity_data"
        else:
            storage_dir = storage_path

        self.store = EvaluationStore(storage_dir / "evaluations.json")
        self.layout_store = LayoutStore(storage_dir)

    def load_module(self, file_path: Path) -> Dict[str, Any]:
        """
        Load a formula module from a Python file.

        Args:
            file_path: Path to the Python formula file

        Returns:
            Dict with status and metadata

        Raises:
            RuntimeError if max modules limit reached or loading fails
        """
        # Ensure the file exists
        if not file_path.exists():
            raise FileNotFoundError(f"Formula file not found: {file_path}")

        module_name = file_path.stem

        # Check if already loaded
        if module_name in self.sessions:
            # Reload the existing module
            return self.reload_module(module_name)

        # Check max modules limit
        if len(self.sessions) >= self.max_modules:
            raise RuntimeError(
                f"Maximum {self.max_modules} modules can be loaded. "
                f"Close a module before loading a new one."
            )

        # Add parent directory to sys.path if needed
        parent_dir = str(file_path.parent.absolute())
        if parent_dir not in sys.path:
            sys.path.insert(0, parent_dir)

        # Load the module
        spec = util.spec_from_file_location(module_name, file_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Failed to load module spec from {file_path}")

        module = util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

        # Extract the compute graph
        graph = getattr(module, "__compute_graph__", None)
        if graph is None:
            raise RuntimeError(
                f"Module {module_name} does not have a __compute_graph__ attribute. "
                "Ensure you're using InputPlaceholder and @compute decorator."
            )

        # Create session
        session = ModuleSession(file_path, module_name, graph)
        self.sessions[module_name] = session
        self.active_module = module_name

        return {
            'status': 'success',
            'module_name': module_name,
            'module_path': str(file_path),
            'node_count': len(graph.nodes),
        }

    def reload_module(self, module_name: str) -> Dict[str, Any]:
        """
        Reload a specific module.

        Args:
            module_name: Name of the module to reload

        Returns:
            Dict with status and metadata
        """
        if module_name not in self.sessions:
            raise ValueError(f"Module '{module_name}' not loaded")

        session = self.sessions[module_name]
        module_path = session.module_path

        # Remove from sys.modules to force reload
        if module_name in sys.modules:
            del sys.modules[module_name]

        # Remove session
        del self.sessions[module_name]

        # Load again
        return self.load_module(module_path)

    def close_module(self, module_name: str) -> bool:
        """
        Close a loaded module.

        Args:
            module_name: Name of the module to close

        Returns:
            True if closed successfully
        """
        if module_name not in self.sessions:
            return False

        del self.sessions[module_name]

        # Update active module
        if self.active_module == module_name:
            self.active_module = next(iter(self.sessions.keys()), None)

        return True

    def get_session(self, module_name: Optional[str] = None) -> Optional[ModuleSession]:
        """Get a specific session or the active one."""
        if module_name is None:
            module_name = self.active_module

        if module_name is None:
            return None

        return self.sessions.get(module_name)

    def get_all_module_names(self) -> List[str]:
        """Get list of all loaded module names."""
        return list(self.sessions.keys())

    def set_active_module(self, module_name: str) -> None:
        """Set the active module."""
        if module_name not in self.sessions:
            raise ValueError(f"Module '{module_name}' not loaded")
        self.active_module = module_name

    def save_evaluation(self, module_name: Optional[str] = None) -> str:
        """Save the last evaluation result for a module."""
        session = self.get_session(module_name)
        if session is None:
            raise RuntimeError("No session available")

        if session.last_result is None:
            raise RuntimeError("No evaluation result to save. Run evaluate() first.")

        # Create evaluation
        eval_obj = Evaluation.from_evaluation_result(
            session.last_result,
            session.module_name
        )

        # Save to store
        return self.store.save(eval_obj)

    def get_all_evaluations(self) -> List[Evaluation]:
        """Get all saved evaluations from storage."""
        return self.store.load_all()

    def delete_evaluation(self, eval_id: str) -> bool:
        """Delete an evaluation from storage."""
        return self.store.delete(eval_id)

    def save_layout(self, module_name: Optional[str], layout: List[Dict[str, Any]]) -> None:
        """
        Save graph layout for a module.

        Args:
            module_name: Name of the module (None for active module)
            layout: List of node layout data with structure:
                [
                    {
                        "node_name": "some_node",
                        "position_data": {"x": 113, "y": 313}
                    },
                    {
                        "node_name": "input_node",
                        "position_data": {"input_idx": 2}
                    },
                    {
                        "node_name": "output_node",
                        "position_data": {"output_idx": 3}
                    }
                ]
        """
        session = self.get_session(module_name)
        if session is None:
            raise RuntimeError("No session available")

        # Use absolute path as key
        module_path = str(session.module_path.absolute())
        self.layout_store.save_layout(module_path, layout)

    def get_layout(self, module_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get saved layout for a module.

        Args:
            module_name: Name of the module (None for active module)

        Returns:
            Layout data dict with 'module_path' and 'layout' keys, or None if not found
        """
        session = self.get_session(module_name)
        if session is None:
            return None

        module_path = str(session.module_path.absolute())
        return self.layout_store.get_layout(module_path)

    def delete_layout(self, module_name: Optional[str] = None) -> bool:
        """
        Delete saved layout for a module.

        Args:
            module_name: Name of the module (None for active module)

        Returns:
            True if layout was deleted, False if not found
        """
        session = self.get_session(module_name)
        if session is None:
            return False

        module_path = str(session.module_path.absolute())
        return self.layout_store.delete_layout(module_path)
