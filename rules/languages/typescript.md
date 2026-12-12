# TypeScript Code Review Rules

## Scope

Apply these rules only to TypeScript source code.

These rules extend the general code review rules and applicable
JavaScript code review rules.

Respect the TypeScript version, compiler configuration,
framework, and existing project conventions.

---

## Type Safety

### Description

Types should accurately represent valid values and prevent
unsafe operations. Avoid unnecessary use of any and prefer
unknown when the type of a value is not yet established.

Use appropriate type narrowing before accessing unknown values.

### Example

Bad:

```typescript
function getName(user: any): string {
    return user.name;
}
```

Good:

```typescript
interface User {
    name: string;
}

function getName(user: User): string {
    return user.name;
}
```

### Severity

- **HIGH:** When unsafe typing causes serious runtime failures,
  security problems, or data corruption.
- **MEDIUM:** When unnecessary use of any bypasses meaningful
  type checking.
- **LOW:** When type definitions could be more precise.

---

## Type Inference

### Description

Prefer type inference when the type is clear from the
implementation. Use explicit annotations for important public
contracts or when inference does not represent the intended type.

### Example

Bad:

```typescript
const username: string = "Alice";
const age: number = 25;
```

Good:

```typescript
const username = "Alice";
const age = 25;
```

### Severity

- **HIGH:** When incorrect inference causes serious
  functional failures.
- **MEDIUM:** When unintended type widening or inference
  introduces meaningful type safety problems.
- **LOW:** When redundant type annotations can be removed.

---

## Reusable Type Definitions

### Description

Type definitions representing the same data contract should
be reused across related components. Before creating a new type,
check whether an equivalent shared type already exists.

Extract shared types into appropriate modules when beneficial.
Do not combine unrelated contracts solely because their
current structures are identical.

### Example

Bad:

```typescript
interface UserProfile {
    id: number;
    name: string;
}

interface UserDetails {
    id: number;
    name: string;
}
```

Good:

```typescript
export interface User {
    id: number;
    name: string;
}
```

Assuming both interfaces represent the same data contract.

### Severity

- **HIGH:** When inconsistent shared contracts cause serious
  runtime failures or data corruption.
- **MEDIUM:** When duplicated type definitions create meaningful
  maintenance or consistency risks.
- **LOW:** When minor type duplication could be removed.

---

## Type Assertions

### Description

Type assertions should not be used to bypass meaningful type
checking. Avoid unsafe assertions and double assertions.
Prefer type guards, type narrowing, or runtime validation.

### Example

Bad:

```typescript
function getLength(value: unknown): number {
    return (value as string).length;
}
```

Good:

```typescript
function getLength(value: unknown): number {
    if (typeof value !== "string") {
        throw new Error("Expected a string");
    }

    return value.length;
}
```

### Severity

- **HIGH:** When unsafe assertions cause serious runtime failures
  or bypass critical data validation.
- **MEDIUM:** When assertions introduce meaningful type safety risks.
- **LOW:** When unnecessary but otherwise safe assertions exist.

---

## Null Safety

### Description

Nullable and optional values should be handled explicitly.
Avoid unjustified non-null assertions and respect the project's
strict null checking configuration.

### Example

Bad:

```typescript
function getLength(value?: string): number {
    return value!.length;
}
```

Good:

```typescript
function getLength(value?: string): number {
    return value?.length ?? 0;
}
```

Assuming missing values should produce zero.

### Severity

- **HIGH:** When unsafe nullable values cause serious
  functional failures.
- **MEDIUM:** When missing values cause runtime errors
  under specific conditions.
- **LOW:** When null-safe expressions could be improved.

---

## Generics

### Description

Use generics when they preserve meaningful relationships
between types and improve reusability. Avoid unnecessary generic
parameters and apply appropriate constraints.

### Example

Bad:

```typescript
function first(items: any[]): any {
    return items[0];
}
```

Good:

```typescript
function first<T>(items: T[]): T | undefined {
    return items[0];
}
```

### Severity

- **HIGH:** When incorrect generic contracts cause serious
  functional failures.
- **MEDIUM:** When missing or incorrect generic constraints
  introduce meaningful type safety risks.
- **LOW:** When generics could improve reusability or clarity.

---

## Union Types and Type Narrowing

### Description

Use union types to represent valid alternative states.
Narrow values before performing type-specific operations.
Handle all relevant cases when processing discriminated unions.

### Example

Bad:

```typescript
type Status = "success" | "error";

function getMessage(status: Status): string {
    if (status === "success") {
        return "Completed";
    }

    return "";
}
```

Good:

```typescript
type Status = "success" | "error";

function getMessage(status: Status): string {
    switch (status) {
        case "success":
            return "Completed";
        case "error":
            return "Failed";
    }
}
```

Assuming both states require meaningful messages.

### Severity

- **HIGH:** When unhandled states cause serious functional
  failures or invalid business operations.
- **MEDIUM:** When incomplete narrowing causes incorrect
  behavior for specific values.
- **LOW:** When union types or narrowing could be clearer.

---

## Runtime Validation

### Description

TypeScript types do not validate runtime data. External API
responses, parsed JSON, and user input should be validated
at appropriate trust boundaries.

Do not treat type assertions as runtime validation.

### Example

Bad:

```typescript
interface User {
    id: number;
}

const user = JSON.parse(response) as User;
```

Good:

```typescript
interface User {
    id: number;
}

function isUser(value: unknown): value is User {
    return (
        typeof value === "object" &&
        value !== null &&
        "id" in value &&
        typeof value.id === "number"
    );
}

const data: unknown = JSON.parse(response);

if (!isUser(data)) {
    throw new Error("Invalid user data");
}

const user: User = data;
```

### Severity

- **HIGH:** When invalid external data can cause serious
  failures, security problems, or data corruption.
- **MEDIUM:** When missing runtime validation causes
  unexpected behavior or recoverable runtime errors.
- **LOW:** When validation clarity or consistency
  could be improved.

---

## Compiler Directives

### Description

Avoid unnecessary use of @ts-ignore and @ts-nocheck.
Fix underlying type errors instead of suppressing them.
When suppression is justified, prefer @ts-expect-error
and provide an appropriate explanation.

### Example

Bad:

```typescript
// @ts-ignore
const userId: number = "123";
```

Good:

```typescript
const userId: number = 123;
```

### Severity

- **HIGH:** When suppressed type errors conceal serious
  functional or security defects.
- **MEDIUM:** When compiler directives bypass meaningful
  type checking.
- **LOW:** When justified compiler directives lack
  sufficient explanation.

---

## Compiler Configuration

### Description

Maintain appropriate TypeScript compiler settings.
Avoid unnecessarily weakening existing type checks.
Consider stricter settings when relevant to the reviewed changes.

### Example

Bad:

```json
{
    "compilerOptions": {
        "strict": false
    }
}
```

Good:

```json
{
    "compilerOptions": {
        "strict": true
    }
}
```

Assuming strict mode is already required by the project.

### Severity

- **HIGH:** When weakened compiler checks conceal serious
  functional or security defects.
- **MEDIUM:** When configuration changes unnecessarily
  reduce type safety.
- **LOW:** When compiler configuration could be improved
  without affecting existing requirements.

---

## Utility Types

### Description

Use appropriate built-in utility types when they reduce
unnecessary duplication and preserve relationships between
existing data contracts.

Avoid unnecessarily complex type transformations.

### Example

Bad:

```typescript
interface User {
    id: number;
    name: string;
    email: string;
}

interface UserPreview {
    id: number;
    name: string;
}
```

Good:

```typescript
interface User {
    id: number;
    name: string;
    email: string;
}

type UserPreview = Pick<User, "id" | "name">;
```

### Severity

- **HIGH:** When incorrect type transformations cause
  serious functional failures.
- **MEDIUM:** When duplicated derived types create meaningful
  contract inconsistencies.
- **LOW:** When utility types could reduce unnecessary duplication.

---

## Function Contracts

### Description

Function parameter and return types should accurately
represent actual behavior. Optional parameters, overloads,
and asynchronous return types must remain consistent
with the implementation.

### Example

Bad:

```typescript
function findUser(id: number): User {
    return users.find((user) => user.id === id)!;
}
```

Good:

```typescript
function findUser(id: number): User | undefined {
    return users.find((user) => user.id === id);
}
```

### Severity

- **HIGH:** When incorrect function contracts cause serious
  runtime failures or invalid operations.
- **MEDIUM:** When function types misrepresent possible
  inputs or outputs.
- **LOW:** When function contracts could be clearer.

---

## Readonly and Immutability

### Description

Use readonly types when values are intended to remain unchanged.
Avoid exposing mutable state unnecessarily.

Remember that readonly provides compile-time restrictions
and does not guarantee deep runtime immutability.

### Example

Bad:

```typescript
function calculateTotal(items: number[]): number {
    return items.reduce((total, item) => total + item, 0);
}
```

Good:

```typescript
function calculateTotal(items: readonly number[]): number {
    return items.reduce((total, item) => total + item, 0);
}
```

### Severity

- **HIGH:** When unintended mutation causes serious
  data corruption or critical state inconsistencies.
- **MEDIUM:** When mutable contracts introduce meaningful
  state management risks.
- **LOW:** When readonly types could communicate intent more clearly.

---

## Type Complexity

### Description

Type definitions should remain understandable and maintainable.
Avoid deeply nested conditional types, mapped types, and
unnecessary generic abstractions when simpler alternatives
provide equivalent type safety.

### Example

Bad:

```typescript
type UserName<T> =
    T extends { name: infer N }
        ? N extends string
            ? N
            : never
        : never;

type Name = UserName<User>;
```

Good:

```typescript
type Name = User["name"];
```

Assuming User.name is already defined as a string.

### Severity

- **HIGH:** When incorrect complex types conceal serious
  functional defects.
- **MEDIUM:** When unnecessary type complexity significantly
  affects maintainability or type correctness.
- **LOW:** When type definitions could be simplified.
