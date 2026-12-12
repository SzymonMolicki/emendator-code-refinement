# General Code Review Rules

## Scope

These rules apply to all programming languages.

Evaluate each rule according to the project context, intended
behavior, existing architecture, and technical requirements.

The examples are illustrative and do not represent mandatory
implementation patterns.

Assign severity according to the actual impact of the finding.
Do not report valid implementations simply because an alternative
implementation exists.

---

## Code Correctness

### Description

Code must perform its intended functionality and produce correct
results. Review business logic, control flow, boundary conditions,
and unexpected side effects. Ensure that the implementation handles
both normal and exceptional scenarios appropriately.

### Example

Bad:

```text
function isAdult(age):
    return age > 18
```

Good:

```text
function isAdult(age):
    return age >= 18
```

Assuming the minimum adult age is 18.

### Severity

- **HIGH:** When incorrect logic breaks core functionality,
  corrupts data, or produces serious business errors.
- **MEDIUM:** When incorrect behavior occurs under specific
  conditions or edge cases.
- **LOW:** When minor logical redundancy exists without
  meaningful functional impact.

---

## Naming Conventions

### Description

Variables, functions, classes, and modules should have descriptive
names that clearly communicate their purpose. Naming should remain
consistent with the existing project and language conventions.

### Example

Bad:

```text
function calc(x, y):
    return x * y
```

Good:

```text
function calculateTotalPrice(unitPrice, quantity):
    return unitPrice * quantity
```

### Severity

- **HIGH:** When misleading naming demonstrably causes serious
  misuse of critical functionality.
- **MEDIUM:** When unclear or inconsistent naming significantly
  affects code understanding and maintenance.
- **LOW:** When names could be more descriptive or consistent.

---

## Code Readability

### Description

Code should be easy to understand and maintain. Avoid unnecessary
nesting, complicated expressions, and overly complex control flow.
Prefer straightforward implementations that communicate their intent.

### Example

Bad:

```text
function process(user):
    if user exists:
        if user.isActive:
            if user.hasPermission:
                execute()
```

Good:

```text
function process(user):
    if user does not exist:
        return

    if not user.isActive or not user.hasPermission:
        return

    execute()
```

### Severity

- **HIGH:** When confusing control flow conceals a serious
  functional defect.
- **MEDIUM:** When unnecessary complexity significantly affects
  maintainability or understanding.
- **LOW:** When minor simplification would improve readability.

---

## Code Duplication and Reusability

### Description

Duplicated logic representing the same responsibility should be
extracted into reusable functions, helpers, or modules. Before
creating a new implementation, check whether an existing utility
already provides the required functionality.

Avoid extracting trivial duplication or combining unrelated
business logic solely because its implementation is similar.

### Example

Bad:

```text
function calculateProductTax(price):
    return price * TAX_RATE

function calculateServiceTax(price):
    return price * TAX_RATE
```

Good:

```text
function calculateTax(price):
    return price * TAX_RATE
```

Assuming both operations follow the same tax policy.

### Severity

- **HIGH:** When duplicated logic causes serious inconsistencies
  in critical business operations.
- **MEDIUM:** When significant duplication increases maintenance
  effort or the risk of inconsistent behavior.
- **LOW:** When minor duplicated logic could be extracted
  into an existing or shared helper.

---

## Separation of Concerns

### Description

Functions, classes, and modules should have clear responsibilities.
Business logic, data access, presentation, and infrastructure
concerns should be separated where appropriate.

Follow the existing architecture and avoid unnecessary abstraction.

### Example

Bad:

```text
function registerUser(data):
    validate(data)
    executeDatabaseQuery(data)
    generateEmailContent(data)
    sendEmail(data)
```

Good:

```text
function registerUser(data):
    user = userService.create(data)
    notificationService.sendWelcomeEmail(user)
```

### Severity

- **HIGH:** When incorrect responsibility boundaries cause
  serious security, functional, or reliability problems.
- **MEDIUM:** When mixed responsibilities significantly affect
  maintainability or testability.
- **LOW:** When component organization could be improved.

---

## Type Safety and Data Contracts

### Description

Data types should accurately represent expected values and behavior.
Shared data contracts should be defined consistently and reused
where appropriate.

Avoid unsafe conversions, ambiguous types, and duplicated type
definitions representing the same contract.

### Example

Bad:

```text
function calculateTotal(price: Any, quantity: Any): Any
```

Good:

```text
function calculateTotal(price: Decimal, quantity: Integer): Decimal
```

### Severity

- **HIGH:** When incorrect types cause serious runtime failures,
  data corruption, or security problems.
- **MEDIUM:** When weak or inconsistent types introduce meaningful
  reliability or maintenance risks.
- **LOW:** When type definitions or annotations could be clearer.

---

## Error Handling

### Description

Expected failures should be handled at the appropriate level.
Errors must not be silently ignored when they affect application
behavior. Preserve useful diagnostic information and ensure
failures do not leave the application in an inconsistent state.

Allow errors to propagate when another layer is responsible
for handling them.

### Example

Bad:

```text
try:
    saveData()
catch error:
    doNothing()
```

Good:

```text
try:
    saveData()
catch error:
    logger.error(error)
    throw DataSaveError(cause=error)
```

### Severity

- **HIGH:** When incorrect error handling causes data loss,
  serious system failures, or security problems.
- **MEDIUM:** When expected failures are not handled correctly
  or useful error information is lost.
- **LOW:** When error messages or handling consistency
  could be improved.

---

## Security

### Description

Code must protect sensitive information and prevent unauthorized
operations. Review authentication, authorization, credential
management, injection vulnerabilities, and unsafe operations
involving untrusted data.

Security findings must be supported by sufficient evidence.

### Example

Bad:

```text
query = "SELECT * FROM users WHERE id = " + userInput
database.execute(query)
```

Good:

```text
database.execute(
    "SELECT * FROM users WHERE id = ?",
    parameters=[userInput]
)
```

### Severity

- **HIGH:** When code introduces an exploitable vulnerability,
  credential exposure, or unauthorized access.
- **MEDIUM:** When a security weakness has limited impact
  or restricted exploitation conditions.
- **LOW:** When additional security hardening would improve
  protection without an established vulnerability.

---

## Input Validation

### Description

External and untrusted input should be validated before being used
in important operations. Validation should cover expected types,
formats, ranges, and required values.

Perform validation at appropriate trust boundaries rather than
repeatedly validating already trusted data.

### Example

Bad:

```text
function withdraw(amount):
    balance = balance - amount
```

Good:

```text
function withdraw(amount):
    if amount <= 0 or amount > balance:
        throw InvalidAmountError()

    balance = balance - amount
```

### Severity

- **HIGH:** When invalid input can cause serious security
  problems, data corruption, or financial loss.
- **MEDIUM:** When invalid input causes recoverable failures
  or unexpected behavior.
- **LOW:** When validation clarity or consistency
  could be improved.

---

## Performance

### Description

Code should use computational and system resources appropriately
for its expected workload. Review unnecessary computations,
inefficient algorithms, redundant database queries, and excessive
memory consumption.

Do not recommend premature optimization without meaningful benefits.

### Example

Bad:

```text
for user in users:
    orders = database.getOrders(user.id)
```

Good:

```text
ordersByUser = database.getOrdersForUsers(userIds)

for user in users:
    orders = ordersByUser[user.id]
```

### Severity

- **HIGH:** When performance problems make critical functionality
  unusable or cause serious resource exhaustion.
- **MEDIUM:** When meaningful inefficiencies affect response times
  or resource consumption.
- **LOW:** When minor optimization opportunities exist.

---

## Resource Management

### Description

Files, connections, subscriptions, and other resources should be
released when they are no longer required. Resource cleanup must
also be considered when operations fail.

Respect the ownership and lifecycle of externally managed resources.

### Example

Bad:

```text
connection = database.connect()
connection.execute(query)
```

Good:

```text
connection = database.connect()

try:
    connection.execute(query)
finally:
    connection.close()
```

### Severity

- **HIGH:** When resource leaks can cause system failure
  or serious resource exhaustion.
- **MEDIUM:** When missing cleanup causes gradual degradation
  or unreliable behavior.
- **LOW:** When resource management could be simplified
  without affecting correctness.

---

## Constants and Configuration

### Description

Meaningful fixed values should be represented by descriptive
constants or configuration properties. Environment-specific
configuration should not be unnecessarily embedded in business logic.

Avoid creating constants for obvious literals that do not
benefit from additional abstraction.

### Example

Bad:

```text
if failedAttempts >= 5:
    lockAccount()
```

Good:

```text
MAX_LOGIN_ATTEMPTS = 5

if failedAttempts >= MAX_LOGIN_ATTEMPTS:
    lockAccount()
```

### Severity

- **HIGH:** When incorrect hardcoded values cause serious
  functional or security problems.
- **MEDIUM:** When duplicated or inflexible configuration
  creates meaningful maintenance risks.
- **LOW:** When magic numbers or strings could be replaced
  with descriptive constants.

---

## Documentation and Comments

### Description

Documentation and comments should explain important behavior,
assumptions, limitations, and non-obvious implementation decisions.
They must remain consistent with the actual implementation.

Avoid comments that merely repeat obvious code.

### Example

Bad:

```text
// Increment counter by one
counter = counter + 1
```

Good:

```text
// Count failed attempts across consecutive requests.
counter = counter + 1
```

### Severity

- **HIGH:** When incorrect documentation causes serious misuse
  of critical functionality.
- **MEDIUM:** When missing or misleading documentation
  significantly affects correct usage.
- **LOW:** When comments or documentation could be clearer.

---

## Testing

### Description

Important functionality should be supported by meaningful tests.
Tests should verify expected behavior, boundary conditions,
invalid input, and relevant failure scenarios.

Do not assume tests are missing when they are outside
the available review context.

### Example

Bad:

```text
test calculateDiscount:
    assert calculateDiscount(100) is not null
```

Good:

```text
test calculateDiscount:
    assert calculateDiscount(100) == 10
    assert calculateDiscount(0) == 0
    assert calculateDiscount(-1) raises InvalidAmountError
```

Assuming a ten-percent discount and non-negative input.

### Severity

- **HIGH:** When missing or incorrect tests create a demonstrable
  serious regression risk in critical functionality.
- **MEDIUM:** When important behavior or failure scenarios
  lack meaningful verification.
- **LOW:** When minor test coverage or organization
  improvements are possible.

---

## Backward Compatibility

### Description

Changes should preserve existing supported behavior unless
a breaking change is intentional. Review public interfaces,
function signatures, data contracts, and existing consumers.

Intentional breaking changes should include appropriate
migration information.

### Example

Bad:

```text
// Existing public interface
getUser(id)

// Replacement without updating existing consumers
getUser(id, requiredRegion)
```

Good:

```text
getUser(id, region=DEFAULT_REGION)
```

Assuming a default region preserves the existing behavior.

### Severity

- **HIGH:** When unintended breaking changes affect critical
  consumers or existing functionality.
- **MEDIUM:** When compatibility problems affect limited
  consumers or use cases.
- **LOW:** When compatibility or migration documentation
  could be improved.

---

## Dependency Management

### Description

Dependencies should be necessary, compatible, and appropriate
for the project. Reuse existing dependencies or standard language
features when they provide sufficient functionality.

Do not claim dependency vulnerabilities without supporting evidence.

### Example

Bad:

```text
import externalMathLibrary

maximum = externalMathLibrary.max(values)
```

Good:

```text
maximum = standardLibrary.max(values)
```

### Severity

- **HIGH:** When a verified dependency issue causes serious
  security or functional problems.
- **MEDIUM:** When unnecessary or incompatible dependencies
  create meaningful maintenance or reliability risks.
- **LOW:** When dependency usage could be simplified.

---

## Logging

### Description

Logging should provide meaningful diagnostic information without
exposing sensitive data. Follow the existing logging conventions
and use appropriate logging levels.

Remove unnecessary debugging statements and avoid excessive logging.

### Example

Bad:

```text
logger.info("Login request", username, password)
```

Good:

```text
logger.info("Login request", username)
```

Assuming the username is permitted by the logging policy.

### Severity

- **HIGH:** When logging exposes credentials or sensitive data.
- **MEDIUM:** When missing or excessive logging significantly
  affects monitoring and troubleshooting.
- **LOW:** When logging levels, messages, or formatting
  could be improved.

---

## Concurrency and State Management

### Description

Concurrent operations should preserve consistent application state.
Review shared mutable state, race conditions, synchronization,
atomic operations, and concurrent failures.

Use synchronization mechanisms appropriate to the execution model.

### Example

Bad:

```text
if balance >= amount:
    balance = balance - amount
```

Good:

```text
atomic:
    if balance >= amount:
        balance = balance - amount
```

Assuming multiple operations can access the same balance.

### Severity

- **HIGH:** When race conditions cause serious failures,
  data corruption, or financial loss.
- **MEDIUM:** When concurrency problems affect limited
  operations or execution conditions.
- **LOW:** When state management clarity could be improved.
