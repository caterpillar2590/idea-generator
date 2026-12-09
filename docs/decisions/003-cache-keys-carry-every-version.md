Title: Verdict cache keys include idea, profile, rubric and config versions
Status: Accepted
Context: A cached verdict must never survive a change to the idea, the student's profile, the rubric text or the verdict rules.
Options: (1) key by idea id only with a TTL, (2) key by idea id and invalidate on every change, (3) put every version in the key
Decision: Option 3, plus explicit invalidation when an idea gets a new version. The profile version bumps only when a field really
changes, so re-saving an identical profile does not throw the cache away.
Why: Old answers become unreachable by construction instead of relying on someone remembering to invalidate. Tests change each
version separately and assert a miss.
Cost: More keys in Redis (bounded by TTL and the 128 MB LRU limit). Callers must pass all four versions or get a 422.
AI use: Drafted by AI, key format and tests to be checked by us.
