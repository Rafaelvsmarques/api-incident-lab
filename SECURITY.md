# Security policy and limitations

This is a synthetic, single-user, local training prototype, not a production or publicly exposed system.

- Bind strictly to 127.0.0.1; no remote upstreams or arbitrary URL input.
- Only fixed, synthetic 'valid' or 'invalid' credentials are supported. Never send real credentials, customer data, or private records.
- Host allowlist, same-origin checks for browser POSTs, 4 KiB fixed-length JSON input cap, rejection of duplicate JSON fields or ambiguous request framing, predefined scenario allowlist, bounded history, and bounded attempts reduce the attack surface.
- Default HTTP request logging is disabled; structured diagnostic logs include scenario, generated ID, outcome, attempts and elapsed time only.
- No secret configuration file, TLS, real access control, durable audit logs, authentication for local users or production resource/concurrency limits.
- The /mock/quota endpoint uses one global in-memory quota solely for demonstration.
- Browser rendering uses textContent for dynamic output, fixed static asset paths, and a restrictive Content Security Policy.
- Local applications can still access local endpoints. Do not run on a shared or untrusted machine.

## Risks

| Threat | MVP mitigation | Residual risk |
|---|---|---|
| Arbitrary outbound requests | Fixed loopback URL and server-controlled paths | Must be reassessed if mock targets are generalized |
| Credential leakage | Synthetic fixed tokens; no user token field or header logging | Direct endpoint accepts headers; never submit real data |
| Browser cross-origin interaction | Host validation, same-origin POST, JSON-only | Local apps can make requests; not an identity boundary |
| Excessive resource use | Bounded request body, attempts, sockets and history | Threads are not globally bounded; local abuse may overwhelm server |
| Misleading root-cause conclusion | Report labels a hypothesis and describes simulated scenarios | Real production problems need independent log/evidence verification |

Report suspected vulnerabilities privately to the repository owner; avoid including secrets in any report. Use GitHub private vulnerability reporting if enabled. The initial prototype has not undergone third-party penetration testing.
