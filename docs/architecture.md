# Architecture

The mobile app talks only to core-api. core-api calls ai-service and portal with `X-Internal-Key`.
One Neon Postgres, three schemas; cross-service reads go through views in `public`.

```mermaid
flowchart LR
  M[Mobile app] -->|HTTPS + JWT| C[core-api]
  C --> WA[WhatsApp Cloud API]
  C --> R[Resend]
  C --> CL[Cloudinary]
  C -->|X-Internal-Key| AI[ai-service] --> G[Gemini]
  C -->|X-Internal-Key| P[portal]
  C -->|Prisma| DB[(Neon: public / portal / ai)]
  P -->|read-only views| DB
  AI --> DB
  GH[GitHub Actions nightly] --> P
  L[Lender] -->|verify page| P
```

Contract rules: errors use `{"error":{"code","message","details"}}`; dates ISO 8601; money in INR with two decimals; contract in `docs/openapi.yaml`.
