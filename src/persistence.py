"""
Persistence layer for Formularity evaluations.

Stores evaluation results to a local JSON file for later retrieval and export.
"""

import json
import uuid
from dataclasses import dataclass, asdict, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class FormularityJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles Enums and dataclasses."""

    def default(self, obj):
        if isinstance(obj, Enum):
            return obj.value
        if is_dataclass(obj):
            return asdict(obj)
        return super().default(obj)


@dataclass
class Evaluation:
    """
    Represents a single evaluation of a compute graph.

    Attributes:
        id: Unique identifier (UUID)
        timestamp: ISO format timestamp
        formula_module_name: Name of the formula module that was evaluated
        inputs: Dict of input node values
        context: Dict of context node values
        state_values: Dict of all state node values
        outputs: Dict of output-tagged state node values only
    """
    id: str
    timestamp: str
    formula_module_name: str
    inputs: Dict[str, Any]
    context: Dict[str, Any]
    state_values: Dict[str, Any]
    outputs: Dict[str, Any]

    @staticmethod
    def from_evaluation_result(
        result: Dict[str, Any],
        formula_module_name: str,
        eval_id: Optional[str] = None
    ) -> 'Evaluation':
        """
        Create an Evaluation from a ComputeGraph.evaluate() result.

        Args:
            result: The dict returned by ComputeGraph.evaluate()
            formula_module_name: Name of the formula module
            eval_id: Optional ID (auto-generated if not provided)

        Returns:
            Evaluation instance
        """
        return Evaluation(
            id=eval_id or str(uuid.uuid4()),
            timestamp=result['timestamp'],
            formula_module_name=formula_module_name,
            inputs=result['inputs'],
            context=result['context'],
            state_values=result['state'],
            outputs=result['outputs']
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'Evaluation':
        """Create from dictionary (JSON deserialization)."""
        return Evaluation(**data)


class EvaluationStore:
    """
    Manages storage and retrieval of evaluations in a local JSON file.

    The store uses a JSON Lines format for efficient append operations.
    Each line is a complete JSON object representing one evaluation.
    """

    def __init__(self, storage_path: Optional[Path] = None):
        """
        Initialize the evaluation store.

        Args:
            storage_path: Path to the JSON storage file. If None, uses default location.
                         Default is ~/.formularity_data/evaluations.json in the user's home directory.
        """
        if storage_path is None:
            storage_path = Path.home() / ".formularity_data" / "evaluations.json"
        else:
            # If a directory is provided, append the filename
            if storage_path.is_dir() or not storage_path.suffix:
                storage_path = storage_path / "evaluations.json"

        self.storage_path = storage_path
        self._ensure_storage_exists()

    def _ensure_storage_exists(self) -> None:
        """Create storage directory and file if they don't exist."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            self.storage_path.write_text("")

    def save(self, evaluation: Evaluation) -> str:
        """
        Save an evaluation to storage.

        Args:
            evaluation: The evaluation to save

        Returns:
            The evaluation ID
        """
        # Read existing evaluations
        evaluations = self._read_all()

        # Check if ID already exists (update vs create)
        existing_ids = {e.id for e in evaluations}
        if evaluation.id in existing_ids:
            # Update: remove old and add new
            evaluations = [e for e in evaluations if e.id != evaluation.id]

        # Add new evaluation
        evaluations.append(evaluation)

        # Write back to file
        self._write_all(evaluations)

        return evaluation.id

    def load_all(self) -> List[Evaluation]:
        """
        Load all evaluations from storage.

        Returns:
            List of all evaluations, sorted by timestamp (newest first)
        """
        evaluations = self._read_all()
        # Sort by timestamp, newest first
        evaluations.sort(key=lambda e: e.timestamp, reverse=True)
        return evaluations

    def get_by_ids(self, ids: List[str]) -> List[Evaluation]:
        """
        Retrieve specific evaluations by their IDs.

        Args:
            ids: List of evaluation IDs to retrieve

        Returns:
            List of evaluations matching the IDs (may be shorter if some IDs not found)
        """
        evaluations = self._read_all()
        id_set = set(ids)
        return [e for e in evaluations if e.id in id_set]

    def delete(self, eval_id: str) -> bool:
        """
        Delete an evaluation by ID.

        Args:
            eval_id: The evaluation ID to delete

        Returns:
            True if deleted, False if not found
        """
        evaluations = self._read_all()
        original_count = len(evaluations)
        evaluations = [e for e in evaluations if e.id != eval_id]

        if len(evaluations) < original_count:
            self._write_all(evaluations)
            return True
        return False

    def _read_all(self) -> List[Evaluation]:
        """Read all evaluations from the JSON file."""
        if not self.storage_path.exists() or self.storage_path.stat().st_size == 0:
            return []

        evaluations = []
        try:
            content = self.storage_path.read_text()
            if content.strip():
                # Try JSON array format first (for backward compatibility)
                try:
                    data = json.loads(content)
                    if isinstance(data, list):
                        evaluations = [Evaluation.from_dict(item) for item in data]
                except json.JSONDecodeError:
                    # Try JSON Lines format
                    for line in content.strip().split('\n'):
                        if line.strip():
                            evaluations.append(Evaluation.from_dict(json.loads(line)))
        except Exception as e:
            print(f"Warning: Error reading evaluations: {e}")
            return []

        return evaluations

    def _write_all(self, evaluations: List[Evaluation]) -> None:
        """Write all evaluations to the JSON file (as a JSON array for simplicity)."""
        data = [e.to_dict() for e in evaluations]
        self.storage_path.write_text(json.dumps(data, indent=2, cls=FormularityJSONEncoder))

    def count(self) -> int:
        """Return the total number of stored evaluations."""
        return len(self._read_all())

    def clear(self) -> None:
        """Delete all evaluations from storage."""
        self.storage_path.write_text("")
