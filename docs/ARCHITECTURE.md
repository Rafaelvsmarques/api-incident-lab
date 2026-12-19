# Architecture decisions and roadmap

## ADR-001 — Python standard library and loopback

**Decision:** use Python's HTTP server/client, unittest, JSON and static browser APIs instead of introducing runtime dependencies. The target is a low-resource, inexpensive local learning lab that works on Windows and Linux.

**Trade-off:** a development-grade server is adequate for this constrained simulation, not for production. For a later multi-user service, migrate to an ASGI framework, formal request schemas, deployment-grade server, authentication and access controls. Do not expose this version publicly.

## ADR-002 — Deterministic mock faults plus genuine HTTP

The failure scenarios are deterministic; however the client makes actual HTTP connections, receives real status codes, measures elapsed time with a monotonic clock and enforces a socket timeout. The transient simulation selects the returned status by attempt number; it does not emulate an unpredictable production outage.

Retry is safe in this lab because requests are read-only GETs. The maximum is three attempts, retryable statuses are 429/500/503, and short integer Retry-After values are honored. Delay starts at 100 ms and doubles. An upstream requesting over one second backoff would stop the current diagnosis. The quota endpoint separately permits two calls in a five-second fixed window; its state is process-global, intentionally not a production per-tenant limiter.

No user-specified URLs exist, and proxy resolution is disabled in the diagnostic client. This protects the lab against being repurposed for arbitrary host requests. The client does not follow redirects in practice because every mock endpoint is controlled and never returns 3xx. If generalized, disable redirects explicitly and revisit egress controls.

## ADR-003 — Bounded ephemeral history

A locked deque retains at most 100 completed reports. Metrics use that window, not a lifetime counter. The history disappears on restart, with exported JSON as a manual record. A later durable system should model incidents and attempts in SQLite/PostgreSQL, implement retention and avoid recording sensitive request metadata.

## Tests and indicator definitions

- Diagnostics: report count in latest 100.
- Successful: final 200, whether recovered or first-attempt success.
- Recovered: final 200 after a preceding failed attempt.
- Failure: final status other than 200.
- Average duration: sum of end-to-end run times divided by report count (includes backoff).
- Attempt latency: monotonic wall-clock interval around a synthetic HTTP request.

Validation: run `python -m unittest discover -v`; test fixtures create a loopback server on an OS-assigned ephemeral port. The tests do not establish throughput, SLA, availability or external security guarantees.

## Backlog (not implemented)

| Priority | Item | Acceptance criterion |
|---|---|---|
| High | Browser automation | Verify form submission, attempt trace rendering and JSON download on desktop and narrow viewport |
| High | Incident persistence | SQLite schema, migration and configurable retention; tests verify restart recovery |
| High | Harden request handling | Explicit concurrent request budget, robust timeouts and independent abuse tests before any public deployment |
| Medium | OpenTelemetry export | Local tracing collection for synthetic spans; reproducible setup and redaction review |
| Medium | Additional response schemas | Simulate malformed JSON, TLS errors using isolated fixtures; add classification coverage |
| Later | Scheduled active monitoring | Periodic checks, alert deduplication, service policy, multi-user storage and authorization |

These items are intentionally not claimed as delivered.
