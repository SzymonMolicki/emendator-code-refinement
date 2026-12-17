# Python Code Refinement Rules

## Language Requirements

- Follow PEP 8 and supplied Ruff settings.
- Use descriptive snake_case names for local variables.
- Preserve numeric semantics and data types.
- Preserve exceptions, comments, and docstrings.
- Preserve imports, module statements, and function signatures.
- Preserve parameter names for keyword callers.
- Do not introduce new dependencies.
- Apply General Code Refinement Rules before language-specific rules.

## Rule 1: Python Naming Conventions

### Description
Local variable names should communicate their purpose and follow
Python naming conventions.

### Refinement
Replace unclear or inconsistent local names with descriptive
snake_case names.

### Before
    totalPrice = price * quantity
    return totalPrice

### After
    total_price = price * quantity
    return total_price

### Constraints
- Rename local variables only.
- Preserve function, class, attribute, and parameter names.
- Update every reference within the correct scope.

## Rule 2: Pythonic Iteration

### Description
Manual indexing may make iteration unnecessarily complex.

### Refinement
Iterate directly over elements when indices are not required.

### Before
    for i in range(len(values)):
        print(values[i])

### After
    for value in values:
        print(value)

### Constraints
- Apply only to collections with equivalent iteration behavior.
- Preserve iteration order.
- Do not modify collections during iteration.
- Preserve the index when it is used elsewhere.

## Rule 3: Enumerate

### Description
Manual index management may introduce unnecessary state.

### Refinement
Use enumerate when both the index and value are required.

### Before
    index = 0
    for value in values:
        print(index, value)
        index += 1

### After
    for index, value in enumerate(values):
        print(index, value)

### Constraints
- Preserve the initial index.
- Ensure the final index is not required after the loop.
- Preserve loop behavior and ordering.

## Rule 4: List Comprehensions

### Description
Simple collection-building loops may be expressed more clearly
using comprehensions.

### Refinement
Use a list comprehension for straightforward transformations
without additional side effects.

### Before
    result = []
    for value in values:
        result.append(value * 2)

### After
    result = [value * 2 for value in values]

### Constraints
- Preserve list type, order, and duplicates.
- Ensure the loop variable is not needed afterward.
- Avoid complex or deeply nested comprehensions.
- Do not hide side effects inside comprehensions.

## Rule 5: Built-in Functions

### Description
Manual implementations of standard operations may introduce
unnecessary complexity.

### Refinement
Use Python built-in functions when their behavior is equivalent.

### Before
    count = 0
    for value in values:
        if value > 0:
            count += 1

### After
    count = sum(1 for value in values if value > 0)

### Constraints
- Preserve numeric types and precision.
- Preserve iteration and exception behavior.
- Do not assume floating-point reductions are interchangeable.

## Rule 6: Appropriate Collections

### Description
An unsuitable collection may make operations unnecessarily
expensive or difficult to understand.

### Refinement
Use a collection appropriate for the required operation when
its semantics are equivalent.

### Before
    allowed_values = [1, 2, 3]
    return value in allowed_values

### After
    allowed_values = {1, 2, 3}
    return value in allowed_values

### Constraints
- Apply only when values are known to be hashable.
- Preserve membership semantics.
- Do not change ordering or duplicate behavior when observable.
- Do not change externally visible collection types.

## Rule 7: None Handling

### Description
None and other falsy values represent different conditions.

### Refinement
Use explicit identity checks when the intended condition is None.

### Before
    if value == None:
        return default

### After
    if value is None:
        return default

### Constraints
- Apply only when custom equality behavior is not required.
- Do not treat zero, False, or empty collections as None.
- Preserve the original missing-value contract.

## Rule 8: Mutable Default Arguments

### Description
Mutable default arguments may retain state between function calls.

### Refinement
When independent state is explicitly required, initialize the
mutable object inside the function.

### Before
    def collect(value, items=[]):
        items.append(value)
        return items

### After
    def collect(value, items=None):
        if items is None:
            items = []
        items.append(value)
        return items

### Constraints
- This example changes the function signature and behavior.
- Apply only when signature and behavior changes are authorized.
- Under normal safe-refactoring restrictions, leave this code unchanged.
- Do not assume shared state is unintended.

## Rule 9: Mutable Object Aliasing

### Description
Unintended aliases may cause changes to affect multiple references.

### Refinement
Create an independent collection when independent ownership
is explicitly required.

### Before
    result = values
    result.append(new_value)

### After
    result = values.copy()
    result.append(new_value)

### Constraints
- This change alters mutation behavior.
- Apply only when independent ownership is established and authorized.
- Do not replace intentional in-place modifications.
- Distinguish shallow copying from deep copying.

## Rule 10: Exception Handling

### Description
Broad exception handlers may hide unexpected failures.

### Refinement
Catch specific exceptions when the expected failure conditions
are known and changing the error contract is permitted.

### Before
    try:
        return int(value)
    except:
        return 0

### After
    try:
        return int(value)
    except (ValueError, TypeError):
        return 0

### Constraints
- Narrowing exception handling changes observable behavior.
- Apply only when the intended exception contract is established.
- Preserve existing exceptions during behavior-preserving refinement.
- Do not suppress unexpected failures.

## Rule 11: Context Managers

### Description
Manual resource cleanup can increase implementation complexity.

### Refinement
Use context managers for resources that support equivalent
automatic cleanup.

### Before
    file = open(path, encoding="utf-8")
    try:
        return file.read()
    finally:
        file.close()

### After
    with open(path, encoding="utf-8") as file:
        return file.read()

### Constraints
- Preserve file mode and encoding.
- Preserve resource lifetime and exception behavior.
- Do not close externally managed resources.

## Rule 12: Unsafe Dynamic Execution

### Description
eval and exec may execute unintended or malicious code.

### Refinement
Replace dynamic execution with a restricted operation when
the intended input format is explicitly known.

### Before
    number = eval(user_input)

### After
    number = int(user_input)

### Constraints
- The example assumes decimal integer input.
- This change restricts accepted inputs and changes behavior.
- Apply only when the input contract and security fix are authorized.
- Do not introduce new imports or dependencies without permission.

## Rule 13: Asynchronous Operations

### Description
Missing await expressions may prevent asynchronous operations
from producing their intended results.

### Refinement
Await asynchronous calls when the function contract requires
their completed result.

### Before
    async def get_result():
        result = fetch_data()
        return result

### After
    async def get_result():
        result = await fetch_data()
        return result

### Constraints
- Verify that fetch_data returns an awaitable object.
- This change affects execution behavior and requires authorization.
- Preserve cancellation and exception propagation.
- Do not introduce asynchronous execution unnecessarily.

## Rule 14: Iterator Exhaustion

### Description
Iterators may be consumed after a single traversal.

### Refinement
Avoid unnecessary repeated consumption of iterators.

### Before
    iterator = iter(values)
    result = list(iterator)
    count = len(list(iterator))

### After
    iterator = iter(values)
    result = list(iterator)
    count = len(result)

### Constraints
- Apply only when count is intended to represent result length.
- This example corrects behavior and requires authorization.
- Do not materialize infinite or large iterators unnecessarily.
- Preserve lazy evaluation when required.

## Rule 15: Mutation During Iteration

### Description
Changing a collection while iterating over it may skip elements
or produce runtime errors.

### Refinement
Use a separate iteration snapshot when all original elements
must be processed.

### Before
    for value in values:
        if value < 0:
            values.remove(value)

### After
    for value in values[:]:
        if value < 0:
            values.remove(value)

### Constraints
- Apply only to compatible list objects.
- This change may alter results and requires authorization.
- Preserve intentional in-place mutation.
- Do not introduce unnecessary copies.

## Rule 16: Type Contracts

### Description
Refinement must preserve existing type annotations and return
value contracts.

### Refinement
Simplify implementation details without changing annotations
or accepted parameter types.

### Before
    def calculate_total(values: list[int]) -> int:
        x = sum(values)
        return x

### After
    def calculate_total(values: list[int]) -> int:
        total = sum(values)
        return total

### Constraints
- Preserve existing parameter and return annotations.
- Do not introduce incompatible type syntax.
- Respect the supported Python version.
- Do not assume annotations guarantee runtime types.

## Final Python Checklist

- Preserve function signatures and parameter names.
- Preserve imports, comments, and docstrings.
- Follow PEP 8 and supplied Ruff settings.
- Preserve numeric and exception semantics.
- Preserve iteration order and mutation behavior.
- Do not change asynchronous or resource-management contracts.
- Apply only improvements permitted by the current task.