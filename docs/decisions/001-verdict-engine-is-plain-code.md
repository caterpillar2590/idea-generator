Title: The verdict comes from code, not from a model
Status: Accepted
Context: Models drift and cannot be unit tested; close weighted totals flip with small changes.
Options: (1) LLM outputs the verdict, (2) LLM outputs scores and code decides, (3) fully manual rubric
Decision: Option 2. M11 is plain Python, rules in a ConfigMap.
Why: Same input gives same output; every gate, threshold edge and what-if is covered by a unit test.
Cost: Thresholds must be tuned by hand on a labelled set (Guide section 10).
AI use: Drafted by AI, options checked by us. (Fill in when you edit.)
