Title: One controlled exit to the internet, with layered checks
Status: Accepted
Context: Scouts fetch third-party pages that can contain instructions aimed at models, and a fetch tool is a classic SSRF target.
Options: (1) scouts call the internet directly, (2) shared helper library inside each scout, (3) one tool-layer service plus a NetworkPolicy
Decision: Option 3 (M5). Checks in order: https-only allow-list, cache, robots.txt, rate limit, run budget, public-IP check, GET with
every redirect re-checked and a size cap, content-type check, sanitiser. NetworkPolicy lets only pods labelled app=tools leave the cluster.
Why: Code checks can be bypassed by a bug; the NetworkPolicy still holds. Either layer alone is weaker than both.
Cost: One extra hop per fetch. Rate-limit buckets and run budgets live in the pod, so M5 runs with 1 replica until they move to Redis.
Known gaps: (a) hosts flagged "api": true in config/tools.json skip robots.txt because they are official APIs governed by terms and rate
limits, not crawlers; set "api": false to enforce it. (b) The public-IP check resolves DNS separately from the connection, so DNS
rebinding is not fully closed in code; the NetworkPolicy's private-range blocks cover it.
AI use: Drafted by AI. Review the two known gaps and decide whether you accept them.
