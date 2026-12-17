# TypeScript Code Refinement Rules

## Language Requirements

- Apply General Code Refinement Rules.
- Apply relevant JavaScript Code Refinement Rules.
- Preserve runtime behavior and public type contracts.
- Preserve function signatures, parameter names, and return types.
- Preserve exported interfaces and type declarations.
- Respect the existing TypeScript version and compiler settings.
- Do not weaken type safety.
- Do not introduce new dependencies.
- Do not assume static types guarantee runtime validity.

## Rule 1: Avoid Unnecessary Any

### Description
The any type disables important compile-time type checking.

### Refinement
Replace unnecessary local any annotations with accurate types
when the value's type is known.

### Before
    const total: any = price * quantity;
    return total;

### After
    const total: number = price * quantity;
    return total;

### Constraints
- Verify that the expression produces a number.
- Preserve public type contracts.
- Do not replace any with an invented or inaccurate type.
- Do not change parameter types without authorization.

## Rule 2: Type Inference

### Description
Redundant type annotations may increase code verbosity.

### Refinement
Use type inference when the inferred type is equivalent to
the existing type and no explicit contract is required.

### Before
    let total: number = 0;
    total += price;
    return total;

### After
    let total = 0;
    total += price;
    return total;

### Constraints
- Preserve the effective variable type.
- Do not remove meaningful type annotations.
- Preserve public and exported type declarations.
- Consider literal widening and narrowing behavior.

## Rule 3: Unsafe Type Assertions

### Description
Type assertions may hide incompatible values without
performing runtime validation.

### Refinement
Remove assertions when the correct type is already established.

### Before
    const total = (price * quantity) as number;
    return total;

### After
    const total = price * quantity;
    return total;

### Constraints
- Verify that the inferred type is already number.
- Do not remove assertions required by an established contract.
- Do not replace assertions with any.
- Do not invent runtime guarantees.

## Rule 4: Non-Null Assertions

### Description
The non-null assertion operator may hide null or undefined
values from the compiler.

### Refinement
Remove redundant non-null assertions when an existing guard
already establishes the value's presence.

### Before
    if (name !== undefined) {
        return name!.length;
    }
    return 0;

### After
    if (name !== undefined) {
        return name.length;
    }
    return 0;

### Constraints
- The example assumes name has type string | undefined.
- Verify that control-flow narrowing is sufficient.
- Do not add fallback values without authorization.
- Preserve existing null and undefined behavior.

## Rule 5: Union Type Narrowing

### Description
Union types require safe handling of their possible variants.

### Refinement
Use existing type guards instead of redundant assertions.

### Before
    if (typeof value === "string") {
        const result = (value as string).trim();
        return result;
    }
    return value;

### After
    if (typeof value === "string") {
        const result = value.trim();
        return result;
    }
    return value;

### Constraints
- Preserve all existing union alternatives.
- Preserve return types and runtime behavior.
- Do not discard valid union members.
- Do not assume unverified external data matches the union.

## Rule 6: Generic Types

### Description
Explicit generic arguments may be redundant when the compiler
can infer an equivalent type.

### Refinement
Remove unnecessary generic arguments from calls when inference
produces the same type.

### Before
    const result = identity<number>(42);
    return result;

### After
    const result = identity(42);
    return result;

### Constraints
- Apply only when the inferred type is equivalent.
- Consider literal types and overload resolution.
- Preserve generic declarations and constraints.
- Do not weaken type relationships.

## Rule 7: Reusable Type Definitions

### Description
Repeated structural type definitions may increase maintenance
cost and create inconsistencies.

### Refinement
Reuse an existing compatible type definition when it represents
the same contract.

### Before
    const user: { id: number; name: string } = data;

### After
    const user: User = data;

### Constraints
- User must already exist and represent an equivalent type.
- Do not invent type definitions.
- Preserve optional and readonly properties.
- Do not modify exported declarations without authorization.

## Rule 8: Utility Types

### Description
Repeated property definitions may become inconsistent with
their original source type.

### Refinement
Use existing compatible utility types when they express the
same type contract.

### Before
    const summary: {
        id: number;
        name: string;
    } = data;

### After
    const summary: Pick<User, "id" | "name"> = data;

### Constraints
- User must already exist with compatible properties.
- Preserve optional and readonly modifiers.
- Do not change public type definitions.
- Avoid unnecessary type-level complexity.

## Rule 9: Runtime Validation

### Description
Type assertions do not validate external data at runtime.

### Refinement
Use unknown and existing validation logic when external data
must be checked before use.

### Before
    const user = JSON.parse(input) as User;
    return user.name;

### After
    const user: unknown = JSON.parse(input);

    if (!isUser(user)) {
        throw new Error("Invalid user");
    }

    return user.name;

### Constraints
- isUser must already exist and correctly validate User.
- This introduces a new failure path and changes behavior.
- Apply only when runtime validation is authorized.
- Do not invent validators or import new dependencies.

## Rule 10: TypeScript Suppression Directives

### Description
ts-ignore and ts-nocheck may hide genuine type errors.

### Refinement
Correct the underlying type mismatch when the intended type
and runtime behavior are established.

### Before
    // @ts-ignore
    const total: number = "10";

### After
    const total: number = 10;

### Constraints
- This example changes a runtime string into a number.
- Apply only when the intended numeric value is established
  and the correction is authorized.
- Preserve comments when required by the current task.
- Do not introduce suppression directives to bypass errors.
- Do not remove suppression directives without verification.

## Rule 11: Return Type Contracts

### Description
Refinement must not accidentally change the type returned
by a function.

### Refinement
Improve local implementation details while preserving
the declared return type.

### Before
    function calculateTotal(prices: number[]): number {
        let x = 0;
        for (const p of prices) {
            x += p;
        }
        return x;
    }

### After
    function calculateTotal(prices: number[]): number {
        let total = 0;
        for (const price of prices) {
            total += price;
        }
        return total;
    }

### Constraints
- Preserve the function name and signature.
- Preserve parameter names and return annotations.
- Preserve existing iteration behavior.
- Do not introduce new parameter property accesses.

## Rule 12: Readonly Contracts

### Description
Readonly types communicate restrictions on mutation.

### Refinement
Improve local operations without weakening readonly guarantees.

### Before
    function calculateTotal(values: readonly number[]): number {
        let x = 0;
        for (const v of values) {
            x += v;
        }
        return x;
    }

### After
    function calculateTotal(values: readonly number[]): number {
        let total = 0;
        for (const value of values) {
            total += value;
        }
        return total;
    }

### Constraints
- Preserve readonly modifiers.
- Do not cast readonly values to mutable types.
- Preserve intentional mutation where permitted.
- Do not change public parameter types.

## Rule 13: Discriminated Unions

### Description
Discriminated unions allow safe access to variant-specific
properties.

### Refinement
Use existing discriminant checks instead of redundant
type assertions.

### Before
    if (shape.kind === "circle") {
        return (shape as Circle).radius;
    }
    return 0;

### After
    if (shape.kind === "circle") {
        return shape.radius;
    }
    return 0;

### Constraints
- Verify that shape is an appropriate discriminated union.
- Preserve all valid variants.
- Preserve existing branches and fallback behavior.
- Do not invent discriminant values.

## Rule 14: Type Complexity

### Description
Unnecessary type-level expressions can reduce readability.

### Refinement
Use simpler equivalent types when they preserve the same
effective type contract.

### Before
    const values: Array<number> = [1, 2, 3];

### After
    const values: number[] = [1, 2, 3];

### Constraints
- Follow existing project conventions.
- Preserve readonly and generic semantics.
- Do not simplify meaningful conditional or mapped types.
- Avoid changes that provide no practical benefit.

## Rule 15: Compiler Configuration

### Description
Type errors should not be hidden by weakening compiler settings.

### Refinement
Keep existing compiler settings and improve local code only
when its type contract remains valid.

### Before
    const result = value as string;
    return result;

### After
    const result = value;
    return result;

### Constraints
- Apply only when value is already known to be a string.
- Do not disable strict or strictNullChecks.
- Do not modify tsconfig.json.
- Do not introduce any to bypass type checking.
- Preserve the supported TypeScript version.

## Final TypeScript Checklist

- Preserve runtime behavior and public type contracts.
- Preserve function signatures and parameter names.
- Preserve exported interfaces and declarations.
- Preserve generic constraints and type relationships.
- Preserve readonly and nullability contracts.
- Do not introduce unsafe assertions or unnecessary any.
- Do not introduce compiler suppression directives.
- Do not weaken compiler configuration.
- Apply only improvements permitted by the current task.