"""
Test script for Phase 2 - Persistence Layer
"""
import sys
from pathlib import Path
import tempfile
import shutil

# Add src to path
src_path = Path(__file__).parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from formularity_dag import InputPlaceholder, ContextPlaceholder, compute
from persistence import Evaluation, EvaluationStore

# Create a temporary directory for testing
test_dir = Path(tempfile.mkdtemp())
test_storage = test_dir / "test_evaluations.json"

print(f"=== Test storage: {test_storage} ===\n")

# Create a simple formula for testing
price = InputPlaceholder("price", float, "Item price")
quantity = InputPlaceholder("quantity", int, "Quantity")
tax_rate = ContextPlaceholder("tax_rate", float, "Tax rate")

@compute
def subtotal(price: float, quantity: int) -> float:
    return price * quantity

@compute(is_output=True)
def total(subtotal: float, tax_rate: float) -> float:
    return subtotal * (1 + tax_rate)

# Get the graph
import __main__
graph = __main__.__compute_graph__

# Test 1: Create evaluations
print("=== Test 1: Creating Evaluations ===")
result1 = graph.evaluate({
    "price": 10.0,
    "quantity": 5,
    "tax_rate": 0.08
})

eval1 = Evaluation.from_evaluation_result(result1, "test_formula")
print(f"Evaluation 1 created: ID={eval1.id[:8]}...")
print(f"  Timestamp: {eval1.timestamp}")
print(f"  Inputs: {eval1.inputs}")
print(f"  Context: {eval1.context}")
print(f"  State: {eval1.state_values}")
print(f"  Outputs: {eval1.outputs}")

result2 = graph.evaluate({
    "price": 20.0,
    "quantity": 3,
    "tax_rate": 0.10
})

eval2 = Evaluation.from_evaluation_result(result2, "test_formula")
print(f"\nEvaluation 2 created: ID={eval2.id[:8]}...")
print(f"  Total output: {eval2.outputs['total']}")

# Test 2: Save to store
print("\n=== Test 2: Saving to Store ===")
store = EvaluationStore(test_storage)
print(f"Store initialized at: {store.storage_path}")
print(f"Initial count: {store.count()}")

id1 = store.save(eval1)
print(f"Saved evaluation 1: {id1[:8]}...")
print(f"Count after save: {store.count()}")

id2 = store.save(eval2)
print(f"Saved evaluation 2: {id2[:8]}...")
print(f"Count after save: {store.count()}")

# Test 3: Load all
print("\n=== Test 3: Loading All Evaluations ===")
all_evals = store.load_all()
print(f"Loaded {len(all_evals)} evaluations")
for i, e in enumerate(all_evals, 1):
    print(f"  {i}. ID={e.id[:8]}... total={e.outputs.get('total', 'N/A')}")

# Test 4: Get by IDs
print("\n=== Test 4: Get by IDs ===")
retrieved = store.get_by_ids([id1])
print(f"Retrieved {len(retrieved)} evaluation(s)")
assert len(retrieved) == 1
assert retrieved[0].id == id1
print(f"  Retrieved evaluation: ID={retrieved[0].id[:8]}... total={retrieved[0].outputs['total']}")

# Test 5: Update existing
print("\n=== Test 5: Update Existing Evaluation ===")
# Modify eval1 and save again
eval1_updated = Evaluation(
    id=eval1.id,
    timestamp=eval1.timestamp,
    formula_module_name="test_formula_v2",
    inputs=eval1.inputs,
    context=eval1.context,
    state_values=eval1.state_values,
    outputs=eval1.outputs
)
store.save(eval1_updated)
print(f"Updated evaluation 1 with new formula name")
print(f"Count after update: {store.count()} (should still be 2)")

retrieved_updated = store.get_by_ids([id1])[0]
print(f"  Updated formula name: {retrieved_updated.formula_module_name}")
assert retrieved_updated.formula_module_name == "test_formula_v2"

# Test 6: Delete
print("\n=== Test 6: Delete Evaluation ===")
deleted = store.delete(id1)
print(f"Delete evaluation 1: {deleted}")
print(f"Count after delete: {store.count()}")
assert store.count() == 1

# Verify it's really gone
remaining = store.load_all()
print(f"Remaining evaluation IDs: {[e.id[:8] + '...' for e in remaining]}")
assert all(e.id != id1 for e in remaining)

# Test 7: Add more evaluations
print("\n=== Test 7: Add Multiple Evaluations ===")
for i in range(3):
    result = graph.evaluate({
        "price": 15.0 + i,
        "quantity": 2 + i,
        "tax_rate": 0.05 + i * 0.01
    })
    eval_new = Evaluation.from_evaluation_result(result, f"formula_batch_{i}")
    store.save(eval_new)
    print(f"  Saved evaluation {i+1}: total={eval_new.outputs['total']:.2f}")

print(f"\nTotal evaluations now: {store.count()}")

# Test 8: Clear all
print("\n=== Test 8: Clear All Evaluations ===")
print(f"Count before clear: {store.count()}")
store.clear()
print(f"Count after clear: {store.count()}")
assert store.count() == 0

# Test 9: Verify file persistence
print("\n=== Test 9: File Persistence ===")
# Create new store with same path
store2 = EvaluationStore(test_storage)
print(f"Created new store instance")
print(f"Count in new instance: {store2.count()}")

# Add evaluation to first store
result = graph.evaluate({
    "price": 100.0,
    "quantity": 1,
    "tax_rate": 0.15
})
eval_persist = Evaluation.from_evaluation_result(result, "persistence_test")
store.save(eval_persist)
print(f"Saved to first store, count: {store.count()}")

# Reload from second store
loaded = store2.load_all()
print(f"Loaded from second store: {len(loaded)} evaluation(s)")
assert len(loaded) == 1
assert loaded[0].id == eval_persist.id
print(f"  Verified: ID matches, total={loaded[0].outputs['total']}")

# Cleanup
print("\n=== Cleanup ===")
shutil.rmtree(test_dir)
print(f"Removed test directory: {test_dir}")

print("\n✓ All Phase 2 tests passed!")
