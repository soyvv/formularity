"""Basic tests for formularity_dag package."""

import pytest
from formularity_dag import (
    ComputeGraph,
    InputPlaceholder,
    ContextPlaceholder,
    compute,
    formula_dataclass,
    field,
    is_dataclass_type,
    dataclass_to_dict,
    dict_to_dataclass,
)


def test_imports():
    """Test that all public exports are importable."""
    from formularity_dag import (
        ComputeGraph,
        Node,
        Port,
        InputNode,
        ContextNode,
        StateNode,
        InputPlaceholder,
        ContextPlaceholder,
        compute,
        formula_dataclass,
        field,
        is_dataclass_type,
        dataclass_to_dict,
        dict_to_dataclass,
    )


def test_formula_dataclass():
    """Test the formula_dataclass decorator."""
    @formula_dataclass
    class TestData:
        name: str
        value: int = 0

    obj = TestData(name="test", value=42)
    assert obj.name == "test"
    assert obj.value == 42


def test_dataclass_to_dict():
    """Test dataclass serialization."""
    @formula_dataclass
    class TestData:
        name: str
        value: int = 0

    obj = TestData(name="test", value=42)
    result = dataclass_to_dict(obj)
    assert result == {"name": "test", "value": 42}


def test_dict_to_dataclass():
    """Test dataclass deserialization."""
    @formula_dataclass
    class TestData:
        name: str
        value: int = 0

    data = {"name": "test", "value": 42}
    obj = dict_to_dataclass(data, TestData)
    assert obj.name == "test"
    assert obj.value == 42


def test_compute_graph_basic():
    """Test basic ComputeGraph operations."""
    graph = ComputeGraph()

    # Add input nodes
    graph.add_input("x", int, "First number", default_val=1)
    graph.add_input("y", int, "Second number", default_val=2)

    # Add compute node
    def add(x, y):
        return x + y

    graph.add_state(add)

    # Evaluate
    result = graph.evaluate({"x": 3, "y": 4})
    assert result["state"]["add"] == 7


def test_compute_graph_with_output():
    """Test ComputeGraph with output marking."""
    graph = ComputeGraph()

    graph.add_input("a", float, default_val=1.0)
    graph.add_input("b", float, default_val=2.0)

    def multiply(a, b):
        return a * b

    graph.add_state(multiply, is_output=True)

    result = graph.evaluate({"a": 3.0, "b": 4.0})
    assert result["outputs"]["multiply"] == 12.0


def test_is_dataclass_type():
    """Test is_dataclass_type utility."""
    @formula_dataclass
    class TestData:
        value: int = 0

    assert is_dataclass_type(TestData) is True
    assert is_dataclass_type(int) is False
    assert is_dataclass_type(None) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
