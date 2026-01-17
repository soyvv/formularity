"""
CSV Export Module for Formularity

Exports evaluation results to CSV format.
"""

import csv
from pathlib import Path
from typing import List

from persistence import EvaluationStore


def export_evaluations_to_csv(
    store: EvaluationStore,
    eval_ids: List[str],
    output_path: Path
) -> Path:
    """
    Export selected evaluations to a CSV file.

    Args:
        store: The evaluation store to read from
        eval_ids: List of evaluation IDs to export
        output_path: Path where CSV file will be written

    Returns:
        The output path

    CSV Format:
        Columns: eval_id, timestamp, node_name, node_type, value
        Each row represents one node value from one evaluation
    """
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Retrieve evaluations
    evaluations = store.get_by_ids(eval_ids)

    # Open CSV for writing
    with output_path.open('w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)

        # Write header
        writer.writerow(['eval_id', 'timestamp', 'formula', 'node_name', 'node_type', 'value'])

        # Write data rows
        for eval_obj in evaluations:
            eval_id_short = eval_obj.id[:8]

            # Export inputs
            for name, value in eval_obj.inputs.items():
                writer.writerow([
                    eval_id_short,
                    eval_obj.timestamp,
                    eval_obj.formula_module_name,
                    name,
                    'input',
                    _serialize_value(value)
                ])

            # Export context
            for name, value in eval_obj.context.items():
                writer.writerow([
                    eval_id_short,
                    eval_obj.timestamp,
                    eval_obj.formula_module_name,
                    name,
                    'context',
                    _serialize_value(value)
                ])

            # Export state
            for name, value in eval_obj.state_values.items():
                node_type = 'output' if name in eval_obj.outputs else 'state'
                writer.writerow([
                    eval_id_short,
                    eval_obj.timestamp,
                    eval_obj.formula_module_name,
                    name,
                    node_type,
                    _serialize_value(value)
                ])

    return output_path


def _serialize_value(value):
    """Serialize a value for CSV export."""
    if isinstance(value, (list, dict)):
        import json
        return json.dumps(value)
    return str(value)
