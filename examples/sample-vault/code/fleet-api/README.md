# fleet-api (synthetic)

The `fleet-api` service is a fictional FastAPI application that powers the
[[Acme Robotics]] warehouse robot fleet, exposing health checks and per-robot status
endpoints over HTTP and persisting fleet state in PostgreSQL. It is the subject of the
[[Atlas Migration]] zero-trust effort led by [[Jane Rivera]], and the included
`app.py` deliberately ships a permissive CORS configuration so cogvault's security
review has a realistic finding to surface. This code is synthetic demo data only and
is never executed by cogvault.
