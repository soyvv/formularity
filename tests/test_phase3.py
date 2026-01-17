"""
Test script for Phase 3 - Evaluation Engine and Export
"""
import sys
from pathlib import Path
import tempfile
import shutil

# Add src to path
src_path = Path(__file__).parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from eval_engine import EvaluationEngine
from export import export_evaluations_to_csv

# Create temporary directory for testing
test_dir = Path(tempfile.mkdtemp())
print(f"=== Test directory: {test_dir} ===\n")

# Test 1: Initialize engine
print("=== Test 1: Initialize Evaluation Engine ===")
engine = EvaluationEngine(storage_path=test_dir / "test_evals.json")
print(f"Engine initialized")
print(f"Graph loaded: {engine.graph is not None}")
print(f"Ready to evaluate: {engine.is_ready_to_evaluate()}")

# Test 2: Load sample formula
print("\n=== Test 2: Load Sample Formula ===")
sample_path = Path(__file__).parent / "sample_formula.py"
result = engine.load_module(sample_path)
print(f"Load result: {result}")
print(f"Module: {engine.module_name}")
print(f"Node count: {len(engine.graph.nodes)}")

# Test 3: Get node metadata
print("\n=== Test 3: Get Node Metadata ===")
metadata = engine.get_graph_metadata()
print(f"Nodes: {len(metadata['nodes'])}")
for node in metadata['nodes']:
    print(f"  - {node['name']}: {node['type']}")

print(f"Edges: {len(metadata['edges'])}")
for edge in metadata['edges'][:5]:  # Show first 5
    print(f"  - {edge['source']} -> {edge['target']}")

# Test 4: Get input nodes
print("\n=== Test 4: Get Input Nodes ===")
input_nodes = engine.get_input_nodes()
print(f"Found {len(input_nodes)} input nodes:")
for node in input_nodes:
    print(f"  - {node['name']}: {node['dtype']} = {node['value']} ('{node['description']}')")

# Test 5: Set input values
print("\n=== Test 5: Set Input Values ===")
engine.set_input_value("int_val", 10)
engine.set_input_value("float_val", 5.5)
engine.set_input_value("str_val", "Hello")
engine.set_input_value("bool_val", True)
engine.set_input_value("list_val", [1, 2, 3, 4, 5])

print("Set all input values:")
for node in engine.get_input_nodes():
    print(f"  - {node['name']} = {node['value']}")

print(f"\nReady to evaluate: {engine.is_ready_to_evaluate()}")

# Test 6: Evaluate
print("\n=== Test 6: Evaluate Graph ===")
eval_result = engine.evaluate()
print(f"Timestamp: {eval_result['timestamp']}")
print(f"Inputs: {eval_result['inputs']}")
print(f"State: {eval_result['state']}")
print(f"Outputs: {eval_result['outputs']}")

# Verify calculations
expected_sum = 10 + 5.5  # 15.5
expected_length = 5
expected_message = "Hello!"
expected_score = 15.5 + 5  # 20.5
expected_report = f"Hello! score=20.5"
expected_flag = "pass"

print("\n=== Verification ===")
assert eval_result['state']['sum_numbers'] == expected_sum
assert eval_result['state']['list_length'] == expected_length
assert eval_result['state']['message'] == expected_message
assert eval_result['state']['score'] == expected_score
assert eval_result['outputs']['final_report'] == expected_report
assert eval_result['outputs']['final_flag'] == expected_flag
print("✓ All calculations correct!")

# Test 7: Save evaluation
print("\n=== Test 7: Save Evaluation ===")
eval_id1 = engine.save_evaluation()
print(f"Saved evaluation: {eval_id1[:8]}...")

# Do another evaluation with different values
engine.set_input_value("int_val", 20)
engine.set_input_value("float_val", 10.0)
eval_result2 = engine.evaluate()
eval_id2 = engine.save_evaluation()
print(f"Saved second evaluation: {eval_id2[:8]}...")

# Test 8: Get all evaluations
print("\n=== Test 8: Get All Evaluations ===")
all_evals = engine.get_all_evaluations()
print(f"Total evaluations: {len(all_evals)}")
for i, e in enumerate(all_evals, 1):
    print(f"  {i}. {e.id[:8]}... - {e.formula_module_name} - {e.outputs}")

# Test 9: Export evaluations to CSV
print("\n=== Test 9: Export to CSV ===")
csv_path = test_dir / "export.csv"
export_evaluations_to_csv(engine.store, [eval_id1, eval_id2], csv_path)
print(f"Exported to: {csv_path}")

# Read and display CSV content
with csv_path.open('r') as f:
    lines = f.readlines()
    print(f"CSV has {len(lines)} lines")
    print("First 10 lines:")
    for line in lines[:10]:
        print(f"  {line.strip()}")

# Test 10: Reload module
print("\n=== Test 10: Reload Module ===")
reload_result = engine.reload_module()
print(f"Reload result: {reload_result}")
print(f"Module still loaded: {engine.module_name}")
print(f"Graph still exists: {engine.graph is not None}")

# Test 11: Get state nodes
print("\n=== Test 11: Get State Nodes ===")
state_nodes = engine.get_state_nodes()
print(f"Found {len(state_nodes)} state nodes:")
for node in state_nodes:
    output_mark = "⭐" if node['is_output'] else ""
    print(f"  - {node['name']}: {node['value']} {output_mark}")

# Test 12: Delete evaluation
print("\n=== Test 12: Delete Evaluation ===")
deleted = engine.delete_evaluation(eval_id1)
print(f"Deleted {eval_id1[:8]}...: {deleted}")
remaining = engine.get_all_evaluations()
print(f"Remaining evaluations: {len(remaining)}")

# Cleanup
print("\n=== Cleanup ===")
shutil.rmtree(test_dir)
print(f"Removed test directory: {test_dir}")

print("\n✓ All Phase 3 component tests passed!")
