# Agreed Behaviours

Expectations the maintainer agreed because the Official Spec is silent or ambiguous. Tests treat them like the spec itself.

## Users and authentication

- **A taken username or email is rejected with 422 when updating a user.** The spec lists 409 for registration, but only 200, 401 and 422 for `PUT /user`.
- **A username or password made only of whitespace is blank.** It is rejected with 422, like an empty one, on registration and update.
- **An email must be a valid address.** Anything else is rejected with 422 on registration and update. The spec only says it is a string.
- **Emails that differ only in case are the same when registering.** If `a@example.com` is registered, registering `A@example.com` is rejected with 409.
- **An empty `bio` or `image` is stored as `null`.** This applies when updating a user. RealWorld's own Hurl tests expect it too.
- **An update without any fields is rejected with 422.** The spec requires at least one field, but doesn't say what happens without one.
- **A rejected update changes nothing.** If one field is invalid, the valid fields sent with it aren't saved either.
- **Login with a blank or missing field is rejected with 401 or 422.** The spec lists both without saying when each applies, so either is correct and the error doesn't have to name the field.

## Articles

- **Articles can share a title.** Each one gets its own slug, whoever the author is, and an article can be renamed to a title that is already used. The spec lists 409 for creating an article without saying when. RealWorld's own Hurl tests expect repeated titles to be accepted.
- **Changing the title may change the slug.** Either is correct, as long as the article can be read at the slug the update returns.
- **A title, description or body made only of whitespace is blank.** It is rejected with 422, like an empty one, on creation and update.
- **A blank tag is rejected with 422.** This applies to an empty tag and one made only of whitespace, on creation and update.
- **A tag sent twice is kept once.**
- **Tags can be returned in any order.**
- **A very long title or tag is either kept in full or rejected with 422.** The spec sets no limit, so either is correct.
- **An update without any fields succeeds with 200 and changes no content.** Unlike for users, the spec doesn't require a field.
- **A rejected update changes nothing.** If one field is invalid, the valid fields sent with it aren't saved either.
- **An update moves `updatedAt` forward and leaves `createdAt` as it was.** RealWorld's own Hurl tests expect it too.
- **An invalid token is ignored when reading a single article.** The response is the same as without a login, because the spec doesn't list 401 for `GET /articles/{slug}`.

## Errors

- **A rejected field is named in `errors`.** A 409 or 422 response caused by a field has that field's name as a key, such as `email`. The wording of the message is free. Login is the exception described above.
