# Production Incident Response Runbook
Doc ID: ENG-RUN-209 | Access Level: Engineering

## Error Code NEXA-503: Upstream Payment Gateway Timeout
- **Symptom:** Checkout service returns HTTP 503 with log tag `NEXA-503-GW-TIMEOUT`.
- **Root Cause:** Connection pool exhaustion on `payment-worker-v2` pods during traffic spikes.
- **Immediate Mitigation:**
  1. Run `kubectl rollout restart deployment/payment-worker-v2 -n prod-payments`.
  2. Temporarily increase `MAX_POOL_SIZE` from `50` to `120` in Consul KV (`config/payments/pool`).
  3. Drain stale Redis locks using `redis-cli --scan --pattern "pay_lock:*" | xargs redis-cli del`.

## Error Code AUTH-401-SKEW: JWT Signature Rejection
- **Symptom:** Mobile clients receive 401 errors immediately after key rotation.
- **Mitigation:** Verify NTP clock drift across `auth-service` nodes does not exceed 500ms and flush the JWKS public key cache via `POST /internal/v1/jwks/refresh`.

## On-Call Escalation Matrix
- **SEV-1 (Customer-facing outage):** Page Primary On-Call via PagerDuty; escalate to VP of Engineering if unresolved after 20 minutes.