# Business case / Caso empresarial

**Hypothetical scenario — not a client engagement or market validation.**

A support team receives tickets after an internal order API intermittently fails. Analysts cannot tell whether the issue comes from a token, access policy, rate limit, slow upstream, or outage. Uncoordinated repeated requests may make the failure worse.

The lab trains an analyst to collect the status and elapsed time, distinguish authentication from authorization, and recommend a bounded retry or escalation. A successful simulation is evidence of expected mock behavior, not evidence that any particular real service has that root cause.

## Example exercise

1. Run `auth` with missing credentials. Confirm that 401 stops after one request and review the recommendation.
2. Run `auth` with the valid synthetic credential and compare the trace.
3. Run `transient` with three attempts. Notice that recovery happens after 503, but the report retains the availability clue.
4. Run `timeout`; distinguish the client deadline from an HTTP status.
5. Export a JSON report and write an escalation summary containing timestamp, incident ID, observed attempts, explicit uncertainty and next action.

## Product possibilities (hypotheses)

A training lab could become a support onboarding tool, a self-hosted incident triage service, or a troubleshooting component in internal integration platforms. Intended audience: junior support and operations technicians, integration analysts, and training teams. Alternatives include Postman, HTTP mocking frameworks and observability suites; unlike those broad tools, this experiment focuses on diagnostic interpretation.

Local software costs are zero beyond hardware/electricity; hosted production costs are unestimated and depend on deployment, request volume, log retention, identity and incident support. No revenue or customer traction is claimed. Validate with five voluntary technical walkthroughs using only synthetic data, evaluate task completion and troubleshooting accuracy, and prioritize improvements from observed gaps before pricing.

Recruiting relevance: support N1/N2, API integration, junior backend, IT operations or QA. Key gaps remain production deployment, secure identity, monitoring integrations, and demonstrated independent maintenance of the code.
