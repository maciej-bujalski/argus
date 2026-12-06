.PHONY: test dev

test:
	cd backend && uv run pytest -q
	cd frontend && npx vitest run

dev:
	trap 'kill 0' EXIT INT TERM; \
	(cd backend && uv run argus --demo) & \
	(cd frontend && npm run dev) & \
	wait
