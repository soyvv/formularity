"""
Test script for Phase 1 changes to formularity_dag.py
"""
import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from formularity_dag import InputPlaceholder, ContextPlaceholder, compute

# Test: Create inputs with descriptions
price = InputPlaceholder("price", float, "Item price in USD")
quantity = InputPlaceholder("quantity", int, "Number of items")

# Test: Create context nodes
tax_rate = ContextPlaceholder("tax_rate", float, "Tax rate (e.g., 0.08 for 8%)")
discount = ContextPlaceholder("discount", float, "Discount amount in USD")

# Test: Regular state node
@compute
def subtotal(price: float, quantity: int) -> float:
    return price * quantity

# Test: State node with is_output flag
@compute(is_output=True)
def total_before_tax(subtotal: float, discount: float) -> float:
    return subtotal - discount

@compute(is_output=True)
def final_total(total_before_tax: float, tax_rate: float) -> float:
    return total_before_tax * (1 + tax_rate)

# Access the graph
import __main__
graph = __main__.__compute_graph__

print("=== Graph Metadata ===")
metadata = graph.get_node_metadata()
print(f"\nNodes ({len(metadata['nodes'])}):")
for node in metadata['nodes']:
    print(f"  - {node['name']}: {node['type']}", end="")
    if node['type'] in ['input', 'context']:
        print(f" ({node['dtype']}) - {node.get('description', 'N/A')}")
    elif node['type'] == 'state':
        print(f" (output={node['is_output']})")
    else:
        print()

print(f"\nEdges ({len(metadata['edges'])}):")
for edge in metadata['edges']:
    print(f"  - {edge['source']} -> {edge['target']} ({edge['label']})")

print("\n=== Evaluation Test ===")
inputs = {
    "price": 10.0,
    "quantity": 5,
    "tax_rate": 0.08,
    "discount": 5.0,
}

result = graph.evaluate(inputs)

print(f"\nTimestamp: {result['timestamp']}")
print(f"\nInputs: {result['inputs']}")
print(f"Context: {result['context']}")
print(f"State: {result['state']}")
print(f"Outputs: {result['outputs']}")
print(f"\nAll values: {result['all_values']}")

# Verify calculations
expected_subtotal = 10.0 * 5  # 50.0
expected_total_before_tax = 50.0 - 5.0  # 45.0
expected_final_total = 45.0 * 1.08  # 48.6

print("\n=== Verification ===")
print(f"Subtotal: {result['state']['subtotal']} (expected: {expected_subtotal})")
print(f"Total before tax: {result['outputs']['total_before_tax']} (expected: {expected_total_before_tax})")
print(f"Final total: {result['outputs']['final_total']} (expected: {expected_final_total})")

assert result['state']['subtotal'] == expected_subtotal
assert result['outputs']['total_before_tax'] == expected_total_before_tax
assert abs(result['outputs']['final_total'] - expected_final_total) < 0.001

print("\n✓ All tests passed!")
