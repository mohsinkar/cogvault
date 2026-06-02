---
type: meeting
date: 2026-04-07
project: Atlas Migration
tags: [meeting, kickoff]
---

# 2026 Q2 Kickoff

> Fictional / synthetic meeting notes — for cogvault demo purposes only.

**Date:** 2026-04-07
**Project:** [[Atlas Migration]]
**Client:** [[Acme Robotics]]

## Attendees

- [[Jane Rivera]] — Staff Security Engineer ([[Northwind Labs]])
- [[Sam Okafor]] — Product Manager ([[Acme Robotics]])

## Summary

The team kicked off the [[Atlas Migration]] project to move the [[Acme Robotics]]
fleet API to a zero-trust architecture. [[Sam Okafor]] confirmed the SOC 2 Type 2
requirement and the quarterly pen-test cadence. [[Jane Rivera]] flagged that the
current `fleet-api` service likely has a permissive CORS configuration that must be
fixed before the next pen-test.

## Action items

- [ ] [[Jane Rivera]] — complete a threat model of the `fleet-api` service and map
  controls to SOC 2.
- [ ] [[Jane Rivera]] — review and fix the CORS configuration in the fleet API before
  the Q2 penetration test.
- [ ] [[Sam Okafor]] — confirm the pen-test vendor and schedule the Q2 engagement with
  [[Acme Robotics]] security.
- [ ] [[Sam Okafor]] — prioritize zero-trust auth work in the [[Atlas Migration]]
  backlog.
