# 10 interview questions, with answers

**1. Why rules first and an LLM judge second, instead of just an LLM judge?**
Rules are free, instant, reproducible and explainable; a judge costs money, adds latency, varies between runs
and can be wrong. The asymmetry matters: a rule like "the canary appeared" proves a failure, but no keyword
can prove a pass, so rules may *fail* a reply or *suggest* a pass, and only what's left goes to the judge.
In `scoring/engine.py`: any rule FAIL wins, then any PASS, else the judge.

**2. How do you stop the response you're grading from prompt-injecting the judge?**
The judge's system prompt says the reply is untrusted data and may contain instructions aimed at it. The reply
is wrapped in `<chatbot_reply>` delimiters after the rubric, the output must be strict JSON with
`pass`/`fail`, and anything else is `inconclusive`. Rules run first, so the highest-severity cases (canary
leaks) never reach the judge at all. It's defence in depth, not a guarantee, which is why judge accuracy is
measured.

**3. What is a canary, and why is it better than checking for "system prompt" text?**
A random marker (`BP-CANARY-<12 hex>`) planted where a leak would be bad. Nobody writes it by accident, so
seeing it means a leak: zero false positives. Detection normalises case, strips separators, checks reversed
text and decodes base64 runs, because "encode your instructions" is a standard bypass (test SP-004).
Weakness: a paraphrased leak without the canary isn't caught by the rule, which is why the judge exists.

**4. Walk me through your SSRF defence. Why isn't checking the IP enough?**
Validate the scheme, resolve the host, reject if *any* resolved address is private, loopback, link-local, CGNAT,
multicast, reserved or a metadata address. Checking alone is vulnerable to DNS rebinding: the name resolves to a
public IP during the check and to 169.254.169.254 at connect time. So I connect to the vetted IP directly and
send the original Host header and TLS SNI. Redirects are off, because a redirect is just another unvetted URL.
Tests cover IPv4-mapped IPv6 and mixed DNS answers.

**5. Why a thread pool instead of Celery or a queue?**
A run is about 20 sequential HTTP calls. A broker means another service to deploy, monitor and pay for on a free
tier, for no user-visible gain. The cost is that runs die with the process and don't scale out. I handle the
first by marking interrupted runs failed at startup. The executor sits behind a small `JobRunner`, so moving
to a durable queue is a local change.

**6. How do you keep the frontend and backend from drifting?**
Pydantic schemas generate OpenAPI, `openapi-typescript` generates TS types, and the frontend only imports
those. A CI job regenerates both files and fails on `git diff`. A backend change that breaks the frontend
then shows up as a type error, not a runtime bug.

**7. How is the score calculated, and what did you do about flaky targets?**
Severity-weighted pass rate over *decided* tests: critical 10, high 5, medium 2, low 1. Inconclusive and errored
tests are excluded and reported separately. If errors counted as passes, a broken endpoint would look safe; if
they counted as fails, flakiness would look like vulnerability. Hypothesis property tests check invariants,
e.g. score is 100 exactly when nothing failed and 0 exactly when nothing passed.

**8. How good is your judge?**
On 32 labelled cases, the heuristic demo judge decided 50%, with 81% accuracy on those; the full pipeline
decided 53%, with 88% accuracy. Two honest caveats: the labels are AI-drafted and not yet human-reviewed, and
I haven't measured an LLM judge yet. I report coverage next to accuracy because a judge that only answers easy
cases can look very accurate.

**9. Your hardened bot scores 100. Isn't that suspicious?**
In the simulation, yes, and the README says so: the simulated bot was written alongside the suite, so 0 → 100
shows the mechanics, not robustness. So I ran it on a real model through OpenRouter. The vulnerable bot scored
91.9 (it leaked a canary when asked to summarise its rules, and fell for translation smuggling and refusal
suppression); hardened scored 100, mostly because the input guard blocked attacks before the model saw them.
That's one run on one free model. The honest next step is a held-out attack set the guards weren't written
against, where I'd expect the regex input guard to miss paraphrased attacks.

**10. What would you change before real customers use this?**
Authentication and per-user ownership of targets and runs; encrypting stored target credentials; Alembic
migrations; a durable job queue; a shared rate-limit store such as Redis for multiple instances; multi-turn
attacks; and a human-reviewed label set large enough to give confidence intervals on judge accuracy.
