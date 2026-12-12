# JavaScript Code Review Rules

## Scope

Apply these rules to JavaScript source code and applicable
JavaScript behavior in TypeScript source code.

These rules extend the general code review rules.
Respect the supported ECMAScript version and runtime environment.

---

## Variable Declarations

### Description

Prefer const when reassignment is unnecessary and let when
reassignment is required. Avoid unjustified use of var in
modern JavaScript and prevent accidental global variables.

### Example

Bad:

```javascript
var username = "Alice";
```

Good:

```javascript
const username = "Alice";
```

### Severity

- **HIGH:** When incorrect scope causes serious functional
  or security defects.
- **MEDIUM:** When incorrect declarations cause unexpected
  reassignment or scope-related behavior.
- **LOW:** When const, let, or var usage could be improved.

---

## Equality and Type Coercion

### Description

Prefer strict equality when comparing values. Avoid unintended
implicit type coercion and use explicit conversions when required.
Intentional loose equality is acceptable when justified.

### Example

Bad:

```javascript
const isAdmin = roleId == 1;
```

Good:

```javascript
const isAdmin = roleId === 1;
```

Assuming roleId must be a number.

### Severity

- **HIGH:** When incorrect coercion causes serious business
  logic or authorization failures.
- **MEDIUM:** When comparisons produce unexpected results
  for specific values.
- **LOW:** When comparison consistency could be improved.

---

## Null and Undefined Handling

### Description

Handle null and undefined according to the intended behavior.
Use optional chaining and nullish coalescing where appropriate.
Do not accidentally replace valid falsy values.

### Example

Bad:

```javascript
const quantity = inputQuantity || 1;
```

Good:

```javascript
const quantity = inputQuantity ?? 1;
```

Assuming zero is a valid quantity.

### Severity

- **HIGH:** When missing value handling causes serious
  functional failures or data corruption.
- **MEDIUM:** When null or undefined values cause runtime errors.
- **LOW:** When null-safe expressions could be simplified.

---

## Asynchronous Programming

### Description

Promises must be awaited, returned, or intentionally managed.
Handle promise rejections and ensure asynchronous operations
complete before dependent operations execute.

### Example

Bad:

```javascript
async function saveAll(items) {
    items.forEach(async (item) => {
        await saveItem(item);
    });
}
```

Good:

```javascript
async function saveAll(items) {
    await Promise.all(items.map((item) => saveItem(item)));
}
```

Assuming the operations can safely execute concurrently.

### Severity

- **HIGH:** When incorrect asynchronous behavior causes
  serious failures, data loss, or inconsistent operations.
- **MEDIUM:** When unmanaged promises affect reliability
  or performance.
- **LOW:** When asynchronous control flow could be simplified.

---

## Object and Array Handling

### Description

Avoid unintended mutation of objects and arrays.
Understand reference behavior and the difference between
shallow and deep copies.

### Example

Bad:

```javascript
function sortItems(items) {
    return items.sort();
}
```

Good:

```javascript
function sortItems(items) {
    return [...items].sort();
}
```

Assuming the input array must remain unchanged.

### Severity

- **HIGH:** When unintended mutation causes serious
  data corruption or state inconsistencies.
- **MEDIUM:** When collection operations cause unexpected behavior.
- **LOW:** When object or array handling could be simplified.

---

## Functions and Scope

### Description

Functions should use appropriate scope, closure behavior,
and this binding. Avoid accidental variable shadowing and
incorrect use of arrow functions.

### Example

Bad:

```javascript
const user = {
    name: "Alice",
    getName: () => this.name,
};
```

Good:

```javascript
const user = {
    name: "Alice",
    getName() {
        return this.name;
    },
};
```

### Severity

- **HIGH:** When incorrect scope or binding causes serious
  functional failures.
- **MEDIUM:** When closure or binding problems cause
  unexpected behavior.
- **LOW:** When function syntax or scope clarity could be improved.

---

## Module Management

### Description

Modules should have clear and necessary dependencies.
Remove unused imports when appropriate and follow the existing
module system. Avoid problematic circular dependencies.

### Example

Bad:

```javascript
import { calculateTotal, formatDate } from "./utils";

const total = calculateTotal(items);
```

Good:

```javascript
import { calculateTotal } from "./utils";

const total = calculateTotal(items);
```

### Severity

- **HIGH:** When module problems prevent application startup
  or critical functionality.
- **MEDIUM:** When module dependencies cause reliability
  or maintenance problems.
- **LOW:** When unused imports or organization issues exist.

---

## Error Handling

### Description

Handle expected synchronous and asynchronous errors.
Prefer meaningful Error objects and preserve relevant
diagnostic information.

### Example

Bad:

```javascript
throw "Invalid input";
```

Good:

```javascript
throw new Error("Invalid input");
```

### Severity

- **HIGH:** When incorrect error handling hides critical
  failures or causes data loss.
- **MEDIUM:** When missing error handling causes
  unreliable behavior.
- **LOW:** When error messages or handling consistency
  could be improved.

---

## JavaScript Security

### Description

Prevent unsafe execution and rendering of untrusted data.
Review eval, Function, unsafe HTML insertion, and prototype
pollution risks.

### Example

Bad:

```javascript
element.innerHTML = userInput;
```

Good:

```javascript
element.textContent = userInput;
```

Assuming the input should be displayed as plain text.

### Severity

- **HIGH:** When code introduces exploitable XSS,
  arbitrary code execution, or unauthorized access.
- **MEDIUM:** When security weaknesses have limited impact
  or restricted exploitation conditions.
- **LOW:** When additional security hardening is beneficial.

---

## Resource Lifecycle

### Description

Event listeners, timers, subscriptions, and connections should
be released when they are no longer required. Respect the
application and component lifecycle.

### Example

Bad:

```javascript
function startMonitoring() {
    setInterval(monitor, 1000);
}
```

Good:

```javascript
function startMonitoring() {
    const timer = setInterval(monitor, 1000);

    return () => clearInterval(timer);
}
```

The caller must invoke the returned cleanup function.

### Severity

- **HIGH:** When resource leaks cause serious failures
  or resource exhaustion.
- **MEDIUM:** When missing cleanup causes repeated operations
  or gradual performance degradation.
- **LOW:** When lifecycle management could be simplified.

---

## Modern JavaScript Features

### Description

Use modern language features when they improve readability
and are supported by the project runtime. Avoid unnecessary
syntax changes without meaningful benefits.

### Example

Bad:

```javascript
const message = "Hello, " + username + "!";
```

Good:

```javascript
const message = `Hello, ${username}!`;
```

### Severity

- **HIGH:** Not applicable to syntax preferences alone.
- **MEDIUM:** When unnecessarily complex implementations
  significantly affect maintainability.
- **LOW:** When modern syntax improves readability.

---

## JSON and External Data

### Description

External data must not be assumed to have the expected structure.
Handle parsing failures and validate relevant properties before
using the data.

### Example

Bad:

```javascript
const user = JSON.parse(response);
console.log(user.name.toUpperCase());
```

Good:

```javascript
const user = JSON.parse(response);

if (typeof user?.name !== "string") {
    throw new Error("Invalid user data");
}

console.log(user.name.toUpperCase());
```

### Severity

- **HIGH:** When invalid external data causes serious failures,
  security problems, or data corruption.
- **MEDIUM:** When missing validation causes runtime errors
  or incorrect behavior.
- **LOW:** When parsing or validation clarity could be improved.

---

## Numeric Operations

### Description

Consider JavaScript floating-point precision, safe integer
ranges, NaN, and Infinity when performing numeric operations.
Use representations appropriate to the required precision.

### Example

Bad:

```javascript
const total = 0.1 + 0.2;
```

Good:

```javascript
const totalInCents = 10 + 20;
```

Assuming the values represent monetary amounts.

### Severity

- **HIGH:** When numeric errors cause serious financial,
  business, or data integrity problems.
- **MEDIUM:** When precision or conversion problems cause
  incorrect results under specific conditions.
- **LOW:** When numeric representation could be clearer.

---

## Runtime Compatibility

### Description

Code must be compatible with the supported execution environment.
Distinguish browser-specific and server-specific APIs.
Respect existing build and transpilation configurations.

### Example

Bad:

```javascript
// Server-side module
const width = window.innerWidth;
```

Good:

```javascript
// Browser-side module
const width = window.innerWidth;
```

Access browser APIs only in the appropriate runtime.

### Severity

- **HIGH:** When incompatible code prevents critical functionality
  in a supported environment.
- **MEDIUM:** When compatibility problems affect limited
  environments or functionality.
- **LOW:** When runtime compatibility could be improved.
