# cogvault sample vault (synthetic)

This is a **completely fictional, synthetic example corpus** shipped with cogvault so
that first-time users have something realistic to ingest and explore. Nothing here
describes a real person, company, client, or project — **all names, companies,
contacts, and events are invented** for demonstration purposes only.

## Try it

From the root of the cogvault repo:

```
cogvault ingest examples/sample-vault --vault demo
```

Then explore the resulting knowledge graph, e.g.:

```
cogvault build-graph --vault demo
cogvault answer "What are the security requirements for Acme Robotics?" --vault demo
```

From inside Claude Code, the equivalent slash commands are `/cogvault:graph` and
`/cogvault:ask "What are the security requirements for Acme Robotics?"`.

## What's in here

- `people/jane-rivera.md` — fictional staff security engineer profile.
- `people/sam-okafor.md` — fictional product manager profile.
- `clients/acme-robotics.md` — fictional client dossier.
- `projects/atlas-migration.md` — fictional project note.
- `meetings/2026-q2-kickoff.md` — fictional kickoff meeting notes with action items.
- `code/fleet-api/app.py` — a tiny fictional FastAPI snippet that **intentionally**
  contains a CORS misconfiguration, so the security-review story has something to find.
- `code/fleet-api/README.md` — one-paragraph description of the fictional service.

The markdown files use `[[wiki-link]]`-style references (e.g. `[[Jane Rivera]]`,
`[[Atlas Migration]]`) so the knowledge graph has edges to discover.

> Note: `code/fleet-api/app.py` is **data only**. cogvault performs static analysis
> on ingested code and **never executes it**.
