# Convenience wrapper around ./deploy/*.sh
# Usage:  make deploy | make logs | make backup | ...

.PHONY: help deploy deploy-couchbase update update-couchbase teardown purge \
        backup restore logs logs-backend logs-frontend logs-mongo health \
        shell-backend shell-frontend rebuild

help:
	@echo "Parking App — deployment targets"
	@echo "  make deploy             Build + start (mongo + backend + frontend)"
	@echo "  make deploy-couchbase   Build + start (backend + frontend, Capella)"
	@echo "  make update             Rebuild and rolling-restart"
	@echo "  make update-couchbase   Same, couchbase profile"
	@echo "  make rebuild            FORCE_REBUILD=1 (no-cache) deploy"
	@echo "  make teardown           Stop containers, KEEP data volumes"
	@echo "  make purge              Stop AND delete data volumes (irreversible)"
	@echo "  make backup             Snapshot mongo + uploads to ./backups/"
	@echo "  make restore SRC=path   Restore from ./backups/<timestamp>"
	@echo "  make health             Post-deploy smoke test"
	@echo "  make logs               Tail all logs"
	@echo "  make logs-backend       Tail backend only"
	@echo "  make logs-frontend      Tail frontend only"
	@echo "  make logs-mongo         Tail mongo only"
	@echo "  make shell-backend      Open a shell in the backend container"
	@echo "  make shell-frontend     Open a shell in the frontend container"

deploy:
	./deploy/deploy.sh

deploy-couchbase:
	./deploy/deploy.sh couchbase

rebuild:
	FORCE_REBUILD=1 ./deploy/deploy.sh

update:
	./deploy/update.sh

update-couchbase:
	./deploy/update.sh couchbase

teardown:
	./deploy/teardown.sh

purge:
	./deploy/teardown.sh --purge

backup:
	./deploy/backup.sh

restore:
	@test -n "$(SRC)" || (echo "Usage: make restore SRC=./backups/<timestamp>"; exit 1)
	./deploy/restore.sh $(SRC)

health:
	./deploy/health.sh

logs:
	./deploy/logs.sh

logs-backend:
	./deploy/logs.sh backend

logs-frontend:
	./deploy/logs.sh frontend

logs-mongo:
	./deploy/logs.sh mongo

shell-backend:
	docker compose exec backend sh

shell-frontend:
	docker compose exec frontend sh
