.PHONY: test dev e2e ocena

test:
	cd backend && uv run pytest -q
	cd frontend && npx vitest run

dev:
	trap 'kill 0' EXIT INT TERM; \
	(cd backend && uv run argus --demo) & \
	(cd frontend && npm run dev) & \
	wait

e2e:
	cd frontend && npx playwright test

ocena:
	cd backend && uv run python -m argus.wiedza.ocena
