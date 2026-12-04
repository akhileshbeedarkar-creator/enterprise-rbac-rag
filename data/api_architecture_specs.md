# NexaCorp Core API & Microservices Specification
Doc ID: ENG-ARCH-112 | Access Level: Engineering

## Authentication & Rate Limiting
- Internal service-to-service calls use mTLS certificates issued by HashiCorp Vault (24-hour TTL).
- External partner API requests are authenticated via OAuth2 Bearer tokens (`RS256`).
- Default rate limits: **600 requests/minute** for Standard tier clients and **3,000 requests/minute** for Enterprise tier clients. Exceeding this returns `HTTP 429` with a `Retry-After` header.

## Database & Caching Architecture
- Primary transactional store: PostgreSQL 16 (Multi-AZ active-standby in `ap-south-1`).
- Read-heavy catalog queries are cached in Redis Cluster with a strict 300-second TTL.
- Direct SQL queries against the production primary replica are forbidden; engineers must use the read-only analytics replica (`analytics-ro.db.internal`).