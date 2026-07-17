.PHONY: install test lint typecheck build dev verify

install:
	pnpm install
	cd apps/api && uv sync --all-groups

test:
	pnpm test

lint:
	pnpm lint

typecheck:
	pnpm typecheck

build:
	pnpm build

dev:
	pnpm dev

verify:
	pnpm verify
