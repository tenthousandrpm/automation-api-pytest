# API Test Framework

A black-box test suite that checks whether a RealWorld backend behaves as the RealWorld project says it should.

## Language

**Official Spec**:
The API definition published by the RealWorld project. It decides what correct behaviour is.
_Avoid_: Docs, generated schema, Swagger

**Backend**:
The RealWorld API implementation being tested. Its current behaviour is never proof of correctness.
_Avoid_: SUT, server, app

**Agreed Behaviour**:
An expectation we wrote down because the **Official Spec** is silent or ambiguous.
_Avoid_: Assumption, convention

**Backend Bug**:
Any **Backend** behaviour that contradicts the **Official Spec** or an **Agreed Behaviour**. A 500 response is always one.
_Avoid_: Quirk, known issue
