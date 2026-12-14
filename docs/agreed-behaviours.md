# Agreed Behaviours

Expectations the maintainer agreed because the Official Spec is silent or ambiguous. Tests treat them like the spec itself.

## Users and authentication

- **A taken username or email is rejected with 422 when updating a user.** The spec lists 409 for registration, but only 200, 401 and 422 for `PUT /user`.
- **A username or password made only of whitespace is blank.** It is rejected with 422, like an empty one, on registration and update.
- **An email must be a valid address.** Anything else is rejected with 422 on registration and update. The spec only says it is a string.
- **Emails that differ only in case are the same when registering.** If `a@example.com` is registered, registering `A@example.com` is rejected with 409.
- **A new user's `bio` and `image` are `null`.** The spec allows text or `null`. RealWorld's own Hurl tests expect `null` too.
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

## Article lists

These apply to `GET /articles` and, except for filters, to the feed at `GET /articles/feed`.

- **`articlesCount` is the total number of matches.** It counts every page, not only the one returned. The spec only says it is an integer. RealWorld's own Hurl tests expect the total too.
- **Newest first means by `createdAt`.** Editing an article doesn't move it. The spec only says "most recent".
- **Several filters together list only the articles that match all of them.**
- **A very large `limit` or `offset` either works or is rejected with 422.** The spec sets no maximum, so either is correct. If it works, a large limit returns every match and a large offset returns an empty page.
- **An invalid token is rejected with 401 when listing articles.** The spec makes the login optional but also lists 401. This is stricter than for profiles, where 200 is correct too. The feed always needs a login, so there the spec itself decides.

## Comments

- **A comment can be deleted by its author and by the article's author.** Anyone else is rejected with 403. The spec lists 403 without saying who gets it.
- **Comments are listed newest first.** This means by `createdAt`, as for articles.
- **A comment made only of whitespace is blank.** It is rejected with 422, like an empty one.
- **A comment can only be deleted through its own article.** With another article's slug, the response is 404 with `comment` as a key in `errors`, and the comment is kept.
- **A comment id that isn't an integer is rejected with 404 or 422.** The spec lists both, so either is correct and the error doesn't have to name a particular key.
- **An invalid token is rejected with 401 when listing comments.** The spec makes the login optional but also lists 401. This matches listing articles.

## Favorites

- **Favoriting an article again, or unfavoriting one you haven't favorited, is rejected with 422 and changes nothing.** The spec doesn't mention repeats. This differs from following, where a repeat succeeds.
- **Favoriting and unfavoriting don't change `updatedAt`.** Only `favorited` and `favoritesCount` change, because the article itself wasn't edited.

## Tags

- **A tag that no article uses any more may stay in the tag list or disappear.** The spec doesn't say which tags are listed, so either is correct.

## Profiles and following

- **Following someone again, or unfollowing someone you don't follow, succeeds with 200 and changes nothing.** The response shows the profile as usual.
- **Following or unfollowing yourself is rejected with 422.** Your own profile always shows `following` as `false`.
- **Reading a profile with an invalid token returns either 200 or 401.** The spec makes the login optional but also lists 401, so either is correct. A 200 shows the same profile as without a login.

## Malformed requests

These apply to every endpoint.

- **A body that isn't valid JSON is rejected with 422.** The spec doesn't list 400 for any endpoint.
- **An update where `user` or `article` isn't an object is rejected with 422 and changes nothing.** The spec says both are objects, but not what happens otherwise.
- **Text with a NUL character is either used in full or rejected with 422.** The spec allows any text, so either is correct. Where the text is used to find something, the usual response for no match is correct too, such as 404 for a profile or 401 for a login.

## Errors

- **A rejected field is named in `errors`.** A 409 or 422 response caused by a field or query parameter has its name as a key, such as `email` or `limit`. The wording of the message is free. Login is the exception described above.
