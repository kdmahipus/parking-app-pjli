# Docker Deployment Guide — Cebuana Lhuillier Parking Reservation

> **Scope.** This guide walks through deploying the full stack (FastAPI backend + React frontend + database) using Docker Compose. It covers both configurations: **MongoDB in-container** (self-contained demo/staging) and **Couchbase Capella in the cloud** (production-grade).

---

## 1. Is it ready for Dockerized deployment?

**Short answer:** Yes, with the files provided in this repo. The app was built to be 12-factor-friendly, and the remaining tightenings have been applied.

| Area | Status | Notes |
|------|--------|-------|
| Stateless backend | ✅ Ready | No in-process state beyond the upload volume. |
| Env-driven config | ✅ Ready | All URLs, secrets, ports, DB choice via env vars. |
| Health check endpoint | ✅ Ready | `GET /health` returns `{ "status": "healthy" }`. |
| DB abstraction | ✅ Ready | `DB_TYPE` toggles MongoDB ↔ Couchbase at boot. |
| Upload persistence | ✅ Ready | `UPLOAD_DIR` env var points at a mounted volume. |
| HTTPS / Secure cookies | ⚠️ Configurable | `COOKIE_SECURE=true` in prod (behind TLS), `false` for local plain-http testing. |
| Frontend production build | ✅ Ready | `yarn build` via craco; served by nginx in the frontend container. |
| Same-origin API | ✅ Ready | nginx in the frontend container reverse-proxies `/api/*` to the backend — no CORS drama. |
| Frontend env baking | ⚠️ CRA limitation | `REACT_APP_BACKEND_URL` is baked into the JS bundle at build time. The same-origin proxy approach sidesteps this. |
| TLS termination | ❌ Out of scope | Terminate TLS in front of Compose (Caddy, Traefik, nginx-proxy, AWS ALB, GCP LB, etc.). |
| Secrets management | ⚠️ Manual | Put real secrets in `.env` (never commit); for production, prefer Docker Secrets, AWS SSM, or Vault. |
| Egress IP allowlisting for Capella | ⚠️ External | Your prod host's egress IP must be in Capella's Allowed IPs list. |

---

## 2. What's in the box

```
/app
├── backend/
│   ├── Dockerfile              # python:3.11-slim + uvicorn
│   └── .dockerignore
├── frontend/
│   ├── Dockerfile              # multi-stage: node:20 build -> nginx:1.27 runtime
│   ├── nginx.conf              # SPA + /api reverse proxy
│   └── .dockerignore
├── docker-compose.yml          # backend + frontend + optional mongo
└── .env.example                # copy to .env and fill in secrets
```

---

## 3. Deployment scenarios

### Scenario A — Self-contained stack on one host (MongoDB)

Use this for staging, internal demos, or on-prem deployments where you want zero external dependencies.

```bash
cd /app
cp .env.example .env

# EDIT .env — at minimum:
#   JWT_SECRET=<openssl rand -hex 64>
#   DB_TYPE=mongodb
#   COOKIE_SECURE=false        # if behind plain http (dev/demo only)
#   COOKIE_SECURE=true         # if behind TLS (recommended)

docker compose up -d --build
docker compose logs -f backend
```

The stack exposes:

- Frontend (nginx + React SPA): `http://localhost:3000`
- Backend (direct, for health checks): `http://127.0.0.1:8001/health`
- MongoDB (container-internal only)

The default admin account `admin.test@cebuana.com / Test123!` is seeded on first boot if no admin exists.

### Scenario B — Production against Couchbase Capella

Use this when your dataset lives in Capella (or an on-prem Couchbase Enterprise cluster). The Mongo container is skipped.

```bash
cp .env.example .env

# EDIT .env:
#   DB_TYPE=couchbase
#   COUCHBASE_CONNECTION_STRING=couchbases://<cluster>.cloud.couchbase.com
#   COUCHBASE_BUCKET=<your_bucket>
#   COUCHBASE_USERNAME=<db_user>
#   COUCHBASE_PASSWORD=<db_password>
#   JWT_SECRET=<openssl rand -hex 64>
#   COOKIE_SECURE=true         # must be true behind TLS

# Start only backend+frontend (Mongo is disabled via profile):
docker compose --profile couchbase up -d --build
```

**Before first start**, ensure the Capella cluster has:

1. **Allowed IPs** includes the host's public egress IP (`curl https://ifconfig.me`).
2. **Scopes + collections** provisioned. Run this once from a developer machine that can reach Capella:

   ```bash
   cd /app/backend
   pip install -r requirements.txt
   pip install emergentintegrations --extra-index-url https://d33sy5i8bnduwe.cloudfront.net/simple/
   python scripts/provision_couchbase_collections.py
   ```

   Or do it from inside the backend container:

   ```bash
   docker compose exec backend python scripts/provision_couchbase_collections.py
   ```

3. **Existing Mongo data** migrated into Capella (if applicable):

   ```bash
   # From a machine that can reach BOTH Mongo and Capella:
   cd /app/backend
   python scripts/migrate_mongo_to_couchbase.py --wipe
   ```

   Or from inside the running backend container:

   ```bash
   docker compose exec backend python scripts/migrate_mongo_to_couchbase.py --wipe
   ```

   The admin UI also exposes a one-click **"Sync now: Mongo → Couchbase"** button on the Dashboard's Database Health card — handy during cutover.

---

## 4. TLS / HTTPS

The Compose stack intentionally stops at plain-http on port 3000. For production, terminate TLS in front of it. Three common recipes:

### 4.1 Caddy (simplest, auto-HTTPS)

```Caddyfile
parking.example.com {
    reverse_proxy frontend:80
}
```

Add Caddy as a service to `docker-compose.yml` or run it separately and put Compose services on a shared Docker network.

### 4.2 Traefik (label-driven)

Add labels to the `frontend` service:

```yaml
labels:
  - "traefik.enable=true"
  - "traefik.http.routers.parking.rule=Host(`parking.example.com`)"
  - "traefik.http.routers.parking.entrypoints=websecure"
  - "traefik.http.routers.parking.tls.certresolver=letsencrypt"
  - "traefik.http.services.parking.loadbalancer.server.port=80"
```

### 4.3 Cloud load balancers

On AWS / GCP / Azure, put the Compose stack behind an ALB / GLB and let the LB handle TLS. Make sure the LB passes `X-Forwarded-Proto: https` — the backend is started with `--proxy-headers --forwarded-allow-ips='*'` so it will honor it.

---

## 5. Secrets management

For anything beyond a demo, don't put real secrets in `.env` on disk.

- **Docker Swarm** — use `docker secret create` and reference via `secrets:` in the service definition.
- **Kubernetes** — use a `Secret` object and mount as env vars or files.
- **AWS ECS** — pull from **AWS Secrets Manager** or **SSM Parameter Store** via task definition `secrets`.
- **HashiCorp Vault** — sidecar injects secrets at runtime.

At minimum, rotate `JWT_SECRET` per-environment and never share it across prod/staging.

---

## 6. Persistent state

Two Docker volumes are used:

| Volume | Purpose | Contents |
|--------|---------|----------|
| `mongo_data` | MongoDB WiredTiger storage | Only when `DB_TYPE=mongodb` |
| `parking_uploads` | Floor-layout images uploaded by admins | Always |

Back them up with your usual Docker volume backup strategy (e.g., `docker run --rm -v parking_uploads:/data -v $PWD:/backup alpine tar czf /backup/uploads.tgz -C /data .`).

In Couchbase mode you only need to back up `parking_uploads` — the database is managed by Capella.

---

## 7. Operations cheat sheet

```bash
# Tail backend logs
docker compose logs -f backend

# Execute a one-off command
docker compose exec backend bash

# Run a regression pytest from the container
docker compose exec backend pytest -q

# Flip to Couchbase without rebuilding
echo "DB_TYPE=couchbase" >> .env
docker compose up -d --no-deps --force-recreate backend

# Rebuild just the frontend (e.g., after a UI change)
docker compose up -d --no-deps --build frontend

# Roll back to the previous image
docker compose up -d --no-deps backend --image parking-backend:<prev-tag>

# Verify which DB is active (admin JWT required)
curl -H "Authorization: Bearer $TOKEN" http://localhost:3000/api/system/db-info
```

---

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `401` on login with correct password | `COOKIE_SECURE=true` but browser is on plain http | Set `COOKIE_SECURE=false` for dev, or front with TLS for prod |
| Backend keeps restarting, logs show `ConnectError` to Capella | Host's egress IP not allowlisted in Capella | Add `curl https://ifconfig.me` output to Capella → Settings → Allowed IPs |
| `CollectionAlreadyExistsException` during provisioning | Harmless; re-running is idempotent | Ignore |
| Frontend calls hit `/api/...` with 502 from nginx | Backend container is down or not healthy yet | `docker compose logs backend`; wait for `Application startup complete.` |
| Slow startup on Couchbase (first boot) | GSI indexes being created in parallel (~10–30 s one-time) | Normal on fresh bucket; subsequent starts are instant |
| Uploaded images disappear after redeploy | Forgot to mount the `parking_uploads` volume | Don't remove the named volume when redeploying |

---

## 9. Minimum production checklist

Before flipping DNS:

- [ ] `.env` has a strong, unique `JWT_SECRET`
- [ ] `COOKIE_SECURE=true` and TLS is terminated in front of the stack
- [ ] Capella `Allowed IPs` includes the host's egress IP (if `DB_TYPE=couchbase`)
- [ ] `parking_uploads` volume is backed up nightly
- [ ] A default admin password was changed from the seeded `Test123!`
- [ ] Log shipping configured (`docker compose logs -f` → your log store)
- [ ] Uptime monitoring pings `GET /health` and `GET /healthz` (frontend)
- [ ] `docker compose exec backend pytest` passes against the production image
