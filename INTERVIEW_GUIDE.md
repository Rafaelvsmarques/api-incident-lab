# Interview and learning guide

This prototype was developed with AI assistance; a candidate should not claim independent authorship or mastery without being able to explain, run and modify it.

## Prepare to demonstrate

1. Start the application without assistance, run all tests, and use the dashboard.
2. Explain the control flow from POST /api/diagnose to the mock endpoint, then the incident history.
3. Show why the authentication error is not retried, why 429 is different, and how the time budget works.
4. Trace a transient response from 503 to a recovered 200.
5. State what is not implemented: durable storage, actual external APIs, production authentication, tracing integration, and browser end-to-end validation.

## Questions and concepts

- **401 vs 403?** The first indicates an authentication issue; the second indicates a permission refusal. A diagnosis must still be confirmed against the upstream contract.
- **Timeout vs HTTP 503?** Timeout is a client-observed elapsed deadline; 503 is an actual HTTP response indicating temporary unavailability.
- **Why retry only safe operations?** Retrying a mutation can duplicate effects. This MVP uses only read-only GET, caps attempts, and backs off.
- **Why monotonic time?** System clock adjustments should not distort latency calculations.
- **Why bounded history?** It prevents unbounded growth, while sacrificing persistence and complete lifetime metrics.
- **How to prevent SSRF?** No URL input, fixed loopback paths, fixed upstream and disabled proxy selection. Reassess when moving to arbitrary destinations.
- **Why no third-party dependencies?** Simpler zero-cost reproducibility; trade-offs include limitations of the built-in server.
- **How are metrics validated?** Tests compare counts and report history; they do not represent live service availability.

## Practical exercises

- Add a 502 mock scenario, classify the result and intentionally decide whether to retry; add tests before modifying implementation.
- Write a test for expiration of the quota window using an injectable clock rather than a long sleep.
- Add JSON schema validation to a new response scenario and explain what changes in the diagnostic output.
- Describe a migration to SQLite, identify sensitive fields, and define retention policy.

## Truthful profile wording

PT: "Laboratório local de diagnóstico de APIs, desenvolvido com assistência de IA, para praticar análise de códigos HTTP, retentativas, autenticação sintética, métricas e testes de integração."

EN: "AI-assisted local API diagnostics lab for practicing HTTP failure analysis, bounded retries, synthetic authentication, metrics and integration testing."

Use only after personal review; do not claim production customers, SLAs or independent mastery.
