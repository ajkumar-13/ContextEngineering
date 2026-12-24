# 0004. The policy text is made from the rules

- Status: accepted
- Date: 2026-12-24

## Context

A policy as a document and checks in code drift apart, and nobody notices, because the model answers from the document.

## Decision

Each rule has its sentence beside its check. The resource `policy://deposits` and the reasons in the answers are these sentences. There is no other policy file.

## Consequences

- A sentence without a check cannot appear in the policy. That the sentence *describes* its check is for people and tests: `tests/test_rules.py` has each rule at its edge.
- The text is as dry as a list of rules. Friendlier words belong elsewhere, and are then no policy.
