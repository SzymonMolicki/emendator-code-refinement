# JavaScript Code Refinement Rules

## Language Requirements

- Use descriptive camelCase names for local variables.
- Remove redundant assignments when safe.
- Preserve function names, parameter names, and declarations.
- Preserve existing for...of loops.
- Preserve parameter property accesses.
- Preserve coercion, evaluation order, and asynchronous behavior.
- Preserve comments, imports, exports, and object keys.
- Do not introduce new dependencies.
- Respect the supported JavaScript runtime.
- Apply General Code Refinement Rules before language-specific rules.

## Rule 1: JavaScript Naming Conventions

### Description
Unclear local variable names reduce readability.

### Refinement
Use descriptive camelCase names for local variables.

### Before
    const x = price * quantity;
    return x;

### After
    const totalPrice = price * quantity;
    return totalPrice;

### Constraints
- Rename local variables only.
- Preserve function, class, and parameter names.
- Preserve object property names and exported identifiers.
- Update references consistently within the correct scope.

## Rule 2: Variable Declarations

### Description
var introduces function-scoped variables and may cause
unexpected scope behavior.

### Refinement
Prefer const for bindings that are never reassigned and let
for bindings that require reassignment.

### Before
    var total = price * quantity;
    return total;

### After
    const total = price * quantity;
    return total;

### Constraints
- Verify that the variable is never reassigned.
- Preserve hoisting and scope behavior.
- Do not change global or externally accessible declarations.
- Remember that const does not make objects immutable.

## Rule 3: Equality Operators

### Description
Loose equality may perform implicit type conversion.

### Refinement
Use strict equality when both operands are known to have
compatible types and coercion is unnecessary.

### Before
    const count = 10;
    return count == 0;

### After
    const count = 10;
    return count === 0;

### Constraints
- Preserve intentional coercion.
- Do not assume external inputs have a specific type.
- Do not replace every loose equality operator automatically.

## Rule 4: Nullish Values

### Description
Logical OR treats all falsy values as missing values.

### Refinement
Use nullish coalescing when only null and undefined should
activate the fallback.

### Before
    const quantity = inputQuantity || 1;

### After
    const quantity = inputQuantity ?? 1;

### Constraints
- This change affects zero, false, NaN, and empty strings.
- Apply only when the intended fallback behavior is established.
- Do not change existing coercion or fallback semantics
  during behavior-preserving refinement.
- Respect runtime compatibility.

## Rule 5: Optional Chaining

### Description
Repeated null and undefined checks may obscure property access.

### Refinement
Use optional chaining when the original checks have equivalent
nullish semantics.

### Before
    const city = address == null
        ? undefined
        : address.city;

### After
    const city = address?.city;

### Constraints
- Preserve property access and evaluation order.
- Apply only when the original nullish check is equivalent.
- Do not suppress errors from required properties.
- Do not introduce unsupported syntax.

## Rule 6: Redundant Assignments

### Description
Repeated assignments may introduce unnecessary state.

### Refinement
Remove intermediate assignments when they provide no
additional behavior or readability.

### Before
    let total = 0;
    total = price * quantity;
    return total;

### After
    const total = price * quantity;
    return total;

### Constraints
- Preserve evaluation order and side effects.
- Verify that the initial value is never observed.
- Preserve variable scope.

## Rule 7: Loop Preservation

### Description
Changing iteration mechanisms may alter evaluation behavior
or introduce new API requirements.

### Refinement
Improve local names and remove redundant operations while
preserving existing for...of loops.

### Before
    let x = 0;
    for (const p of prices) {
        x += p;
    }
    return x;

### After
    let total = 0;
    for (const price of prices) {
        total += price;
    }
    return total;

### Constraints
- Do not replace for...of with reduce, map, or forEach.
- Preserve iteration order and iterable compatibility.
- Preserve break, continue, and return behavior.
- Do not introduce new parameter property accesses.

## Rule 8: Asynchronous Iteration

### Description
Array forEach does not wait for asynchronous callbacks.

### Refinement
Use awaited iteration when the intended contract requires
sequential completion.

### Before
    items.forEach(async (item) => {
        await save(item);
    });

### After
    for (const item of items) {
        await save(item);
    }

### Constraints
- The enclosing function must support await.
- This changes timing, concurrency, and error propagation.
- Apply only when sequential completion is authorized.
- Preserve existing iteration behavior during safe refactoring.

## Rule 9: Promise Handling

### Description
Unobserved promises may cause unhandled failures or incomplete
operations.

### Refinement
Await or return promises according to the established
asynchronous contract.

### Before
    async function process() {
        saveData();
    }

### After
    async function process() {
        await saveData();
    }

### Constraints
- Verify that saveData returns a promise.
- This change affects completion and rejection behavior.
- Apply only when the asynchronous correction is authorized.
- Do not remove intentional background operations.

## Rule 10: Scope and Closures

### Description
Unclear variable names inside nested scopes may cause
confusion or accidental shadowing.

### Refinement
Rename local variables without changing closure bindings.

### Before
    const x = price;
    return () => x * 2;

### After
    const basePrice = price;
    return () => basePrice * 2;

### Constraints
- Preserve captured variables and their lifetimes.
- Preserve this and arguments bindings.
- Do not automatically convert functions into arrow functions.
- Avoid identifier collisions.

## Rule 11: Object and Array Mutation

### Description
Mutating shared objects or arrays may produce unexpected
side effects.

### Refinement
Create a copy before modification when independent ownership
is explicitly required.

### Before
    const result = items;
    result.push(newItem);

### After
    const result = [...items];
    result.push(newItem);

### Constraints
- This changes reference identity and mutation behavior.
- Apply only when independent ownership is authorized.
- Preserve intentional in-place operations.
- Remember that spread syntax creates a shallow copy.

## Rule 12: Error Objects

### Description
Throwing primitive values provides limited error information.

### Refinement
Use Error objects when the established error contract permits
structured exceptions.

### Before
    throw "Invalid input";

### After
    throw new Error("Invalid input");

### Constraints
- This changes the thrown value and its type.
- Apply only when the error contract may be changed.
- Preserve existing error messages.
- Do not break callers that inspect primitive thrown values.

## Rule 13: Unsafe HTML Insertion

### Description
Inserting untrusted content through innerHTML may introduce
cross-site scripting vulnerabilities.

### Refinement
Use textContent when the intended content is plain text.

### Before
    element.innerHTML = userInput;

### After
    element.textContent = userInput;

### Constraints
- Apply only when HTML rendering is not required.
- This changes rendering behavior and requires authorization.
- Do not replace intentional HTML rendering blindly.
- Do not invent sanitization APIs.

## Rule 14: Dynamic Execution

### Description
eval and Function may execute unintended code.

### Refinement
Use direct operations when the intended expression is known.

### Before
    const result = eval("price * quantity");

### After
    const result = price * quantity;

### Constraints
- Verify that the expression is fixed and equivalent.
- Preserve scope, types, and evaluation behavior.
- Do not replace dynamic expressions with guessed logic.
- Do not introduce new dependencies.

## Rule 15: Resource and Timer Management

### Description
Timers, listeners, and subscriptions may remain active after
their intended lifetime.

### Refinement
Use descriptive local identifiers and preserve existing
cleanup operations.

### Before
    const x = setInterval(update, 1000);
    return () => clearInterval(x);

### After
    const timerId = setInterval(update, 1000);
    return () => clearInterval(timerId);

### Constraints
- Preserve timer duration and cleanup timing.
- Preserve event listener identity.
- Do not invent lifecycle hooks.
- Adding missing cleanup requires an established lifecycle contract.

## Rule 16: JSON and External Data

### Description
Parsed JSON may contain unexpected structures or values.

### Refinement
Simplify existing validation while preserving accepted data
and failure behavior.

### Before
    const x = JSON.parse(input);
    if (typeof x.name !== "string") {
        throw new Error("Invalid name");
    }
    return x;

### After
    const parsedData = JSON.parse(input);
    if (typeof parsedData.name !== "string") {
        throw new Error("Invalid name");
    }
    return parsedData;

### Constraints
- Preserve parsing and validation behavior.
- Do not assume parsed JSON has a particular structure.
- Do not introduce new validation requirements without authorization.

## Rule 17: Numeric Semantics

### Description
JavaScript numbers may involve floating-point precision,
NaN, Infinity, and implicit conversion.

### Refinement
Improve readability without changing numeric operations.

### Before
    const x = price * quantity;
    const y = x * taxRate;
    return x + y;

### After
    const subtotal = price * quantity;
    const tax = subtotal * taxRate;
    return subtotal + tax;

### Constraints
- Preserve operation order and grouping.
- Do not change floating-point precision.
- Do not convert Number to BigInt or vice versa.
- Do not introduce rounding unless requested.

## Rule 18: Runtime Compatibility

### Description
Modern syntax and APIs may not be supported by every
JavaScript environment.

### Refinement
Improve local implementation details using syntax supported
by the existing project.

### Before
    var x = price * quantity;
    return x;

### After
    var totalPrice = price * quantity;
    return totalPrice;

### Constraints
- Preserve legacy syntax when required by the runtime.
- Do not introduce unsupported browser or Node.js APIs.
- Preserve imports, exports, and module boundaries.
- Do not modify build configuration.

## Final JavaScript Checklist

- Preserve public declarations and parameter names.
- Preserve existing for...of loops.
- Preserve parameter property accesses.
- Preserve object keys and exported identifiers.
- Preserve coercion, evaluation order, and side effects.
- Preserve asynchronous behavior and resource lifetime.
- Apply only improvements permitted by the current task.