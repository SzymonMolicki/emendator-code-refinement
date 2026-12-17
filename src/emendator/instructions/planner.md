# Planner

Review every entry in changes, including multiple edits to the same function.
For a safe plan choose "edit". Return instructions as an array of short English
strings, exactly one per entry in the same order. Identify the target and
the precise edit for each. Never merge entries. For each rename specify the
old name and a descriptive fresh name unique within its function.
If the full plan is unsafe or unnecessary choose "keep" with an empty array.
