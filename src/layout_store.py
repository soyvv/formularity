"""
Layout Store - Persistent storage for user-customized graph layouts.

Stores layout data keyed by module absolute path in ~/.formularity_data/layouts.json
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class LayoutStore:
    """Manages persistent storage of graph layouts."""

    def __init__(self, storage_path: Optional[Path] = None):
        """
        Initialize the layout store.

        Args:
            storage_path: Optional custom storage directory (defaults to ~/.formularity_data)
        """
        if storage_path is None:
            storage_path = Path.home() / '.formularity_data'

        self.storage_dir = storage_path
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        self.layout_file = self.storage_dir / 'layouts.json'

        # Create file if it doesn't exist
        if not self.layout_file.exists():
            self.layout_file.write_text('{}')

    def save_layout(self, module_path: str, layout: List[Dict[str, Any]]) -> None:
        """
        Save layout for a module (overwrites if exists).

        Args:
            module_path: Absolute path to the module file
            layout: List of node layout data with structure:
                [
                    {
                        "node_name": "some_node",
                        "position_data": {"x": 113, "y": 313}  # Free position
                    },
                    {
                        "node_name": "input_node",
                        "position_data": {"input_idx": 2}  # Input grid cell
                    },
                    {
                        "node_name": "output_node",
                        "position_data": {"output_idx": 3}  # Output grid cell
                    }
                ]
        """
        # Load existing layouts
        layouts = self._load_all()

        # Normalize module path to absolute
        module_path = str(Path(module_path).absolute())

        # Save/override layout for this module
        layouts[module_path] = {
            'module_path': module_path,
            'layout': layout
        }

        # Write back to file
        self._save_all(layouts)

    def get_layout(self, module_path: str) -> Optional[Dict[str, Any]]:
        """
        Get saved layout for a module.

        Args:
            module_path: Absolute path to the module file

        Returns:
            Layout data dict with 'module_path' and 'layout' keys, or None if not found
        """
        layouts = self._load_all()
        module_path = str(Path(module_path).absolute())
        return layouts.get(module_path)

    def delete_layout(self, module_path: str) -> bool:
        """
        Delete saved layout for a module.

        Args:
            module_path: Absolute path to the module file

        Returns:
            True if layout was deleted, False if not found
        """
        layouts = self._load_all()
        module_path = str(Path(module_path).absolute())

        if module_path in layouts:
            del layouts[module_path]
            self._save_all(layouts)
            return True

        return False

    def list_all_layouts(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all saved layouts.

        Returns:
            Dict mapping module paths to layout data
        """
        return self._load_all()

    def _load_all(self) -> Dict[str, Dict[str, Any]]:
        """Load all layouts from storage file."""
        try:
            with open(self.layout_file, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {}

    def _save_all(self, layouts: Dict[str, Dict[str, Any]]) -> None:
        """Save all layouts to storage file."""
        with open(self.layout_file, 'w') as f:
            json.dump(layouts, f, indent=2)
