"""
Sample formula definitions with 5 inputs and 2 final outputs in one graph.
"""
from enum import Enum

from formularity_dag import InputPlaceholder, compute, formula_dataclass


# Example enums
class Priority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Status(Enum):
    PENDING = 1
    ACTIVE = 2
    COMPLETED = 3
    CANCELLED = 4


# Example dataclass
@formula_dataclass
class PersonInfo:
    name: str
    age: int
    email: str


int_val = InputPlaceholder("int_val", int, "An integer value", default_val=10)
float_val = InputPlaceholder("float_val", float, "A floating point value", default_val=1.5)
str_val = InputPlaceholder("str_val", str, "A text message", default_val="hello")
bool_val = InputPlaceholder("bool_val", bool, "A boolean flag", default_val=True)
list_val = InputPlaceholder("list_val", list, "A list of items", default_val=[1])
person = InputPlaceholder("person", PersonInfo, "Person information", default_val=PersonInfo(name="alice", age=20, email="test@gmail.com"))
priority = InputPlaceholder("priority", Priority, "Task priority level", default_val=Priority.MEDIUM)
status = InputPlaceholder("status", Status, "Current status", default_val=Status.PENDING)


@compute
def sum_numbers(int_val: int, float_val: float) -> float:
    return int_val + float_val


@compute
def list_length(list_val: list) -> int:
    return len(list_val)


@compute
def message(str_val: str, bool_val: bool) -> str:
    return str_val + ("!" if bool_val else ".")


@compute
def score(sum_numbers: float, list_length: int) -> float:
    return sum_numbers + list_length


@compute
def greeting(person: PersonInfo, message: str) -> str:  
    return f"{message} {person.name} (age {person.age})"


@compute
def priority_multiplier(priority: Priority) -> float:
    """Get a score multiplier based on priority."""
    multipliers = {
        Priority.LOW: 0.5,
        Priority.MEDIUM: 1.0,
        Priority.HIGH: 1.5,
        Priority.CRITICAL: 2.0,
    }
    return multipliers.get(priority, 1.0)


@compute
def status_label(status: Status) -> str:
    """Get a display label for the status."""
    return f"[{status.name}]"


@compute(is_output=True)
def final_report(score: float, greeting: str, priority_multiplier: float, status_label: str) -> str:
    adjusted_score = score * priority_multiplier
    return f"{status_label} {greeting} - score={adjusted_score:.1f}"


@compute(is_output=True)
def final_flag(score: float, bool_val: bool, priority: Priority) -> str:
    if priority == Priority.CRITICAL:
        return "urgent"
    return "pass" if bool_val and score > 0 else "fail"
