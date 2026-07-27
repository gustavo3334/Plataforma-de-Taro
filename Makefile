.PHONY: up down logs build test unit smoke lint clean backup

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f api worker

build:
	docker compose build --pull

test:
	docker compose run --rm api pytest -q

unit:
	cd backend && pytest -q tests/test_security.py tests/test_tarot_engine.py

smoke:
	python scripts/smoke-test.py

lint:
	cd backend && python -m compileall -q app tests seed.py
	node --check frontend/api-client.js
	node --check frontend/backend-bridge.js

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type d -name .pytest_cache -prune -exec rm -rf {} +

backup:
	./scripts/backup-postgres.sh
