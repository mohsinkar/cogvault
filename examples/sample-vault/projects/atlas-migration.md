---
type: project
status: in progress
client: Acme Robotics
tags: [project, security, zero-trust]
---

# Atlas Migration

> Fictional / synthetic project note — for cogvault demo purposes only.

## Goal

Migrate the [[Acme Robotics]] warehouse fleet API to a **zero-trust architecture**,
removing implicit network trust and enforcing authentication and authorization on
every request.

## Status

**In progress.** Phase 1 (API hardening and CORS lockdown) is underway; the team is
reviewing the existing `fleet-api` service for misconfigurations.

## Team

- [[Jane Rivera]] — security lead ([[Northwind Labs]]); owns threat modeling and the
  SOC 2 control mapping.
- [[Sam Okafor]] — product manager and sponsor ([[Acme Robotics]]).

## Tech stack

- **Python**
- **FastAPI** — the `fleet-api` service framework.
- **PostgreSQL** — fleet state and telemetry storage.

## Related

- Client: [[Acme Robotics]]
- Kickoff: [[2026 Q2 Kickoff]]
