<!-- Template for the rest kind's traceability.md. Requirements and screens are cited by ID and name, never copied. -->

# Traceability - {apiTitle}

> Design of {date}. Requirements: {requirementsSource}. Screens: {screensSource}

## Screen to operation

| Screen       | Element or action  | Operation              | Requirement      |
| ------------ | ------------------ | ---------------------- | ---------------- |
| {screenName} | {elementOrAction}  | {method} {path}        | {requirementId}  |

## Requirement to operation

| Requirement      | Where it is stated   | Operations             |
| ---------------- | -------------------- | ---------------------- |
| {requirementId}  | {requirementSource}  | {method} {path}        |

## Reverse coverage

<!-- Every operation names at least one requirement, screen or decision ID; every requirement and screen action names at least one operation. List each gap; never fill one. -->

- Operations with no requirement, screen or decision: {uncoveredOperationsOrNone}
- Requirements with no operation: {uncoveredRequirementsOrNone}
- Screen actions with no operation: {uncoveredActionsOrNone}
