# Check response shapes against the spec, not hand-written models

Response shapes are checked directly against the Official Spec's `openapi.yml`. Typed response models are the more common choice, but they would be a second, hand-maintained copy of the spec that could be wrong or drift from it.

The comparison is done by `openapi-core`, because it reports every wrong field with its path, and reports status codes the spec doesn't list.

## Consequences

- The Backend's own generated schema is not used: most of its endpoints do not declare a response shape.
- A shape check does not prove values are right, so tests still assert the values that matter.
- Tests read responses as plain JSON, without typed attributes or editor completion.
