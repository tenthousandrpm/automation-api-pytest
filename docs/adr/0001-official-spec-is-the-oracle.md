# Test over HTTP only, with the Official Spec as the judge

Tests talk to the Backend only through HTTP, and the Official Spec decides what is correct. Where it is silent we write down an Agreed Behaviour. We chose this because expectations copied from the Backend's current behaviour could never reveal a Backend Bug.

## Considered Options

- **Accept the Backend's current behaviour as correct**: only detects changes, not existing bugs.
- **Set up or verify data through the database or Django code**: faster, but ties the suite to one implementation.

## Consequences

- All test data is created through the API. Users cannot be deleted through it, so tests never clean up and never assume an empty database.
- Backend Bugs are logged as issues in this repo, and their tests are strict expected failures linked to the issue.
