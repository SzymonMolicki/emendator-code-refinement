# Python Code Review Rules

## Scope

Apply these rules only to Python source code.

These rules extend the general code review rules.
Respect the supported Python version, framework,
dependencies, and project conventions.

---

## Python Coding Conventions

### Description

Python code should follow PEP 8 and existing project conventions.
Use snake_case for functions and variables, PascalCase for classes,
and UPPER_CASE for constants.

### Example

Bad:

```python
def CalculateTotalPrice(UnitPrice, Quantity):
    return UnitPrice * Quantity
```

Good:

```python
def calculate_total_price(unit_price, quantity):
    return unit_price * quantity
```

### Severity

- **HIGH:** Not applicable to naming or formatting alone.
- **MEDIUM:** When inconsistent conventions significantly
  affect maintainability.
- **LOW:** When minor PEP 8 or formatting violations exist.

---

## Type Hints

### Description

Type hints should communicate function contracts and expected values.
Use meaningful parameter and return types, especially for public
functions and complex interfaces.

Avoid unnecessary use of Any and redundant local annotations.

### Example

Bad:

```python
def calculate_total(price, quantity):
    return price * quantity
```

Good:

```python
from decimal import Decimal

def calculate_total(
    price: Decimal,
    quantity: int,
) -> Decimal:
    return price * quantity
```

Assuming Decimal is the expected monetary representation.

### Severity

- **HIGH:** When incorrect type contracts cause serious
  functional failures.
- **MEDIUM:** When missing or inaccurate type hints introduce
  meaningful reliability risks.
- **LOW:** When type annotations could improve clarity.

---

## Mutable Default Arguments

### Description

Mutable default arguments are evaluated once when a function
is defined. Avoid them when each function call requires an
independent object.

Use None or an appropriate default factory instead.

### Example

Bad:

```python
def add_item(item, items=[]):
    items.append(item)
    return items
```

Good:

```python
def add_item(item, items=None):
    if items is None:
        items = []

    items.append(item)
    return items
```

### Severity

- **HIGH:** When shared mutable state causes serious data
  corruption or cross-user data exposure.
- **MEDIUM:** When default values cause unintended state
  sharing between function calls.
- **LOW:** When an intentionally shared default would benefit
  from clearer documentation.

---

## Exception Handling

### Description

Catch specific exceptions where possible. Avoid bare except
statements and silently suppressing unexpected failures.
Preserve exception context when raising a new exception.

### Example

Bad:

```python
try:
    value = int(user_input)
except:
    pass
```

Good:

```python
try:
    value = int(user_input)
except ValueError as exc:
    raise InvalidInputError("Expected an integer") from exc
```

### Severity

- **HIGH:** When exception handling hides critical failures
  or causes serious data integrity problems.
- **MEDIUM:** When broad or missing exception handling
  causes unreliable behavior.
- **LOW:** When exception handling clarity could be improved.

---

## Context Managers

### Description

Use context managers for resources that require reliable cleanup.
The with and async with statements should be preferred when
supported by the resource.

### Example

Bad:

```python
file = open("data.txt")
content = file.read()
file.close()
```

Good:

```python
with open("data.txt") as file:
    content = file.read()
```

### Severity

- **HIGH:** When missing cleanup can cause serious
  resource exhaustion or system failure.
- **MEDIUM:** When resources may remain open after exceptions.
- **LOW:** When context managers would simplify existing
  correct resource management.

---

## Pythonic Implementations

### Description

Prefer appropriate Python built-in functions and idiomatic
language features when they improve readability and efficiency.
Avoid unnecessarily complex comprehensions or compact expressions.

### Example

Bad:

```python
for index in range(len(items)):
    print(index, items[index])
```

Good:

```python
for index, item in enumerate(items):
    print(index, item)
```

### Severity

- **HIGH:** Not applicable to non-idiomatic code alone.
- **MEDIUM:** When unnecessarily complex implementations
  significantly affect maintenance or efficiency.
- **LOW:** When idiomatic Python features improve readability.

---

## Imports and Modules

### Description

Imports should be necessary and organized consistently.
Avoid unused imports without required side effects,
unjustified wildcard imports, and problematic circular dependencies.

### Example

Bad:

```python
import os
from math import *

result = sqrt(16)
```

Good:

```python
from math import sqrt

result = sqrt(16)
```

### Severity

- **HIGH:** When import problems prevent application startup
  or critical functionality.
- **MEDIUM:** When circular dependencies or import conflicts
  cause reliability problems.
- **LOW:** When unused imports or organization issues exist.

---

## Data Structures

### Description

Choose data structures according to the required behavior
and expected workload. Consider ordering, duplicate values,
lookup performance, and memory consumption.

### Example

Bad:

```python
allowed_ids = list(range(10000))

for user_id in requested_ids:
    if user_id in allowed_ids:
        process(user_id)
```

Good:

```python
allowed_ids = set(range(10000))

for user_id in requested_ids:
    if user_id in allowed_ids:
        process(user_id)
```

### Severity

- **HIGH:** When incorrect data structures cause serious
  data loss or functional failures.
- **MEDIUM:** When inappropriate data structures cause
  meaningful inefficiency or incorrect behavior.
- **LOW:** When collection usage could be improved.

---

## Asynchronous Programming

### Description

Asynchronous functions should avoid blocking the event loop.
Coroutines must be awaited or intentionally scheduled.
Manage asynchronous task failures and cancellation appropriately.

### Example

Bad:

```python
import time

async def wait():
    time.sleep(5)
```

Good:

```python
import asyncio

async def wait():
    await asyncio.sleep(5)
```

### Severity

- **HIGH:** When incorrect asynchronous behavior causes
  serious failures, deadlocks, or unavailable services.
- **MEDIUM:** When blocking operations or unmanaged tasks
  affect performance or reliability.
- **LOW:** When asynchronous control flow could be simplified.

---

## Unsafe Python Operations

### Description

Avoid executing or deserializing untrusted data through unsafe
Python operations. Review eval, exec, pickle, and subprocess
usage according to the origin and trust level of the input.

### Example

Bad:

```python
value = eval(user_input)
```

Good:

```python
value = int(user_input)
```

Assuming the expected input is an integer.

### Severity

- **HIGH:** When unsafe operations enable arbitrary code
  execution or command injection.
- **MEDIUM:** When unsafe operations create meaningful risks
  under restricted conditions.
- **LOW:** When additional hardening would improve protection.

---

## None and Boolean Comparisons

### Description

Distinguish None from other falsy values such as zero,
empty strings, and empty collections. Use identity comparisons
for None and equality comparisons for value comparison.

### Example

Bad:

```python
if not quantity:
    quantity = 1
```

Good:

```python
if quantity is None:
    quantity = 1
```

Assuming zero is a valid quantity.

### Severity

- **HIGH:** When incorrect comparisons cause serious
  functional or security defects.
- **MEDIUM:** When valid falsy values are incorrectly handled.
- **LOW:** When comparison style could be improved.

---

## Iteration and Mutation

### Description

Avoid unintended mutation of collections during iteration.
Consider shared references and the distinction between shallow
and deep copies when modifying objects.

### Example

Bad:

```python
for item in items:
    if not item.is_valid:
        items.remove(item)
```

Good:

```python
items = [item for item in items if item.is_valid]
```

Assuming preserving the original list identity is unnecessary.

### Severity

- **HIGH:** When mutation causes serious data corruption
  or inconsistent shared state.
- **MEDIUM:** When mutation causes skipped elements,
  unexpected behavior, or iteration failures.
- **LOW:** When mutation behavior could be clearer.

---

## Object-Oriented Design

### Description

Classes should represent meaningful responsibilities and state.
Distinguish class attributes from instance attributes.
Avoid unnecessary inheritance and prefer composition when appropriate.

### Example

Bad:

```python
class User:
    permissions = []
```

Good:

```python
class User:
    def __init__(self):
        self.permissions = []
```

Assuming permissions belong to individual users.

### Severity

- **HIGH:** When incorrect object state causes serious
  security or functional problems.
- **MEDIUM:** When class design causes unexpected behavior
  or significant maintenance difficulties.
- **LOW:** When object-oriented design could be simplified.

---

## Generators and Iterators

### Description

Generators and iterators should be used according to their
lazy evaluation behavior. Avoid unintended reuse of exhausted
iterators and unnecessary materialization of large collections.

### Example

Bad:

```python
values = (number for number in range(10))

first_total = sum(values)
second_total = sum(values)
```

Good:

```python
values = list(range(10))

first_total = sum(values)
second_total = sum(values)
```

### Severity

- **HIGH:** When iterator misuse causes serious data loss
  or resource exhaustion.
- **MEDIUM:** When exhausted iterators produce incomplete
  or incorrect results.
- **LOW:** When iteration or lazy evaluation could be improved.
