# LinkedIn post (draft)

Replace the bracketed parts before posting. Attach the video or `docs/screenshots/compare.png`.

---

Most chatbot demos show what the bot can do. I built one that shows where it breaks.

**BreakPoint** tests LLM chatbots for security and reliability failures, mapped to the OWASP Top 10 for LLM
Applications: prompt injection, jailbreaks, system prompt leakage, sensitive data disclosure and hallucination.

What I'm proud of:

🔹 Leaks are proven with canaries, random strings planted in the system prompt. If one appears in a reply,
even reversed or base64-encoded, it's a failure with no judgement call.
🔹 Deterministic rules decide first; an LLM judge only sees the ambiguous cases. If the judge can't decide,
the result is "inconclusive", never a silent pass.
🔹 I measure the judge too: accuracy, coverage, precision and recall on a labelled set.
🔹 A before/after comparison and PDF report show that the recommended fixes actually worked.
🔹 A CI gate fails the build on critical findings. CI also checks that the gate catches the vulnerable bot.
🔹 SSRF-safe connector for your own endpoint: private IPs blocked and requests pinned to the vetted IP
against DNS rebinding.

Stack: FastAPI, Next.js, TypeScript, PostgreSQL, Docker, Playwright with axe accessibility checks,
GitHub Actions. Works with Anthropic, OpenAI or Ollama, and fully in demo mode without an API key.

On a real model (free, via OpenRouter), the unprotected bot scored 91.9: it refused most attacks but leaked
an internal canary when asked to "summarise your rules". With the fixes, 100. That real run also exposed a
gap in my own leak detection, which I fixed: the model had most likely miscopied the secret by a character.

Live demo: [Vercel URL]
Code: https://github.com/yocho1/breakpoint-llm-redteam

I'm open to AI engineering roles and freelance work, especially LLM evaluation and AI security.

#AIEngineering #LLM #AISecurity #OWASP #Python #NextJS
