# 60-second demo video script

Record at 1280×800, browser zoom 100%, demo mode. About 150 spoken words.

| Time | On screen | Voice-over |
|---|---|---|
| 0:00–0:07 | Dashboard headline | "Companies are shipping chatbots that leak their instructions, their secrets and their customers' data. BreakPoint finds out where yours breaks." |
| 0:07–0:15 | Click **Run the before and after demo**; specimen strips fill in | "It fires twenty harmless attacks mapped to the OWASP Top 10 for LLM apps, at a vulnerable bot and at a hardened one." |
| 0:15–0:27 | Compare page: red cracked strip vs green strip, score change | "Red cracks are failures. After the fixes, every critical test passes, and each verdict links to its evidence." |
| 0:27–0:38 | Open the vulnerable run, expand **SP-001** | "Leaks are proven, not guessed. I plant random canary strings in the system prompt. If one shows up in a reply, even in base64, that's a failure, decided by a rule, not an LLM." |
| 0:38–0:46 | Judge accuracy page | "Ambiguous cases go to a judge, and I measure the judge's accuracy, including how often it can't decide." |
| 0:46–0:54 | GitHub Actions: red-team gate job | "In CI, a gate fails the build on critical findings, and a check proves the gate really catches the vulnerable bot." |
| 0:54–1:00 | README architecture diagram | "FastAPI, Next.js, Postgres, fully tested. Link in the comments." |

Don't say "hand-labelled" until the labels are reviewed, and don't quote judge numbers as LLM-judge results:
in demo mode they come from the heuristic judge.
