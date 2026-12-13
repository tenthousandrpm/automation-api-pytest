# Agreed Behaviours

Expectations the maintainer agreed because the Official Spec is silent or ambiguous. Tests treat them like the spec itself.

## Users and authentication

- **A taken username or email is rejected with 422 when updating a user.** The spec lists 409 for registration, but only 200, 401 and 422 for `PUT /user`.
- **A username or password made only of whitespace is blank.** It is rejected with 422, like an empty one, on registration and update.
- **An email must be a valid address.** Anything else is rejected with 422 on registration and update. The spec only says it is a string.
- **An empty `bio` or `image` is stored as `null`.** This applies when updating a user. RealWorld's own Hurl tests expect it too.
- **An update without any fields is rejected with 422.** The spec requires at least one field, but doesn't say what happens without one.

## Errors

- **A rejected field is named in `errors`.** A 409 or 422 response caused by a field has that field's name as a key, such as `email`. The wording of the message is free.
