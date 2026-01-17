"""
Test script for dataclass support in Formularity.
"""
import sys
import json
from pathlib import Path
from dataclasses import dataclass
from dataclasses_json import dataclass_json

# Add src to path
src_path = Path(__file__).parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from eval_engine import EvaluationEngine

print("=== Test 1: Load sample formula with dataclass ===")
engine = EvaluationEngine()
sample_path = Path(__file__).parent / "sample_formula.py"
result = engine.load_module(sample_path)
print(f"✓ Module loaded: {result['module_name']}")
print(f"✓ Node count: {result['node_count']}")

print("\n=== Test 2: Check input nodes ===")
input_nodes = engine.get_input_nodes()
print(f"Found {len(input_nodes)} input nodes:")
for node in input_nodes:
    dc_mark = " [DATACLASS]" if node.get('is_dataclass') else ""
    print(f"  - {node['name']}: {node['dtype']}{dc_mark}")

print("\n=== Test 3: Set values including dataclass ===")
engine.set_input_value("int_val", 10)
engine.set_input_value("float_val", 5.5)
engine.set_input_value("str_val", "Hello")
engine.set_input_value("bool_val", True)
engine.set_input_value("list_val", [1, 2, 3, 4, 5])

# Set dataclass as dict - will be converted during evaluation
person_dict = {
    "name": "Alice",
    "age": 30,
    "email": "alice@example.com"
}
engine.set_input_value("person", person_dict)
print(f"✓ Set person value: {person_dict}")

print("\n=== Test 4: Evaluate graph ===")
eval_result = engine.evaluate()
print(f"✓ Timestamp: {eval_result['timestamp']}")
print(f"✓ Inputs: {eval_result['inputs']}")
print(f"✓ State nodes: {list(eval_result['state'].keys())}")
print(f"✓ Outputs: {eval_result['outputs']}")

print("\n=== Test 5: Verify dataclass was used ===")
greeting = eval_result['state']['greeting']
print(f"Greeting: {greeting}")
assert "Alice" in greeting, "Dataclass name should be in greeting"
assert "30" in greeting, "Dataclass age should be in greeting"
print("✓ Dataclass was correctly deserialized and used!")

print("\n=== Test 6: Check final outputs ===")
final_report = eval_result['outputs']['final_report']
final_flag = eval_result['outputs']['final_flag']
print(f"Final report: {final_report}")
print(f"Final flag: {final_flag}")
assert "Alice" in final_report, "Final report should include person name"
assert final_flag == "pass", "Final flag should be pass"

print("\n✓ All dataclass tests passed!")
