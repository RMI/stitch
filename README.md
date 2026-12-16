# 🪡 Stitch

[![Python Checks](https://github.com/RMI/stitch/actions/workflows/python.yml/badge.svg?branch=main)](https://github.com/RMI/stitch/actions/workflows/python.yml)
[![Node Checks](https://github.com/RMI/stitch/actions/workflows/node.yml/badge.svg?branch=main)](https://github.com/RMI/stitch/actions/workflows/node.yml)
[![Docker Checks](https://github.com/RMI/stitch/actions/workflows/docker.yml/badge.svg?branch=main)](https://github.com/RMI/stitch/actions/workflows/docker.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> [!WARNING]
> **`spike/sfw-demo` branch: Stitch for Waste demo.** This throwaway branch
> replaces oil & gas with waste facilities to see what is sector-specific. It is
> never merged. See [`SPIKE_NOTES.md`](./SPIKE_NOTES.md) for what changed and what
> was learned; the rest of this README still describes oil & gas Stitch.

Stitch is a platform built by [RMI](https://rmi.org) to integrate diverse sector-specific datasets and enhance them with AI, starting with oil & gas. It consolidates fragmented upstream datasets into a single, provenance-aware view of oil & gas fields, backed by a database and exposed through a UI and API. It's built for climate researchers, energy analysts, and policy teams who need trustworthy, source-attributed data.

**What Stitch does:**

- **Consolidates** oil & gas asset data from multiple upstream sources into a unified schema
- **Enriches** records with AI-driven inference where source data is incomplete
- **Reviews** merges and enrichments through a human-in-the-loop workflow
- **Serves** curated, source-attributed data through a UI and API, with permission-aware access by source

**See it live:**
- Dev (Deployed from `main` with fake data): https://stitch-dev.rmi.org/
- Production (Deployed from `production` with real data): https://salmon-bush-05721e11e.6.azurestaticapps.net/

## Citing and crediting Stitch

Stitch is free to use under the [MIT License](./LICENSE). If you use Stitch, including its code, its API, or data you got through it, please credit RMI. It helps us show the work matters and keep it going.

**In research papers, reports, and news analysis**, please cite Stitch in your references or methods section:

> RMI. *Stitch: integrated climate and energy data* (2027). https://github.com/RMI/stitch

GitHub's "Cite this repository" button (on the right side of the repository page) also gives this citation in APA and BibTeX formats.

If you used data from Stitch, please also give the date you accessed it. Credit the original sources listed with each record too: Stitch brings those sources together but doesn't replace them.

**In software products and tools** built on Stitch's code, API, or data, please show a visible credit in the interface, such as in the footer, on an "About" page, or next to the data. For example:

> Data from [Stitch](https://github.com/RMI/stitch) by [RMI](https://rmi.org)

The MIT License only requires you to keep RMI's copyright notice with copies of the code. Crediting RMI as described above is a request, not a license condition, but we'd really appreciate it.

Using Stitch? We'd love to hear about it: [spd@rmi.org](mailto:spd@rmi.org).

## Quick start

```bash
cp env.example .env
make dev-docker
```

To wipe local volumes (including the database) and rebuild everything from scratch, use `make reboot-docker`. To stop containers and clear volumes without rebuilding, use `make clean-docker`.

Useful URLs:

- Frontend: http://localhost:3000
- API docs (Swagger): http://localhost:8000/docs
- Adminer (DB UI): http://localhost:8081

For the full development guide, see [HACKING.md](./HACKING.md).

## Make Targets

Most common operations have `make` shortcuts. Run `make <target>` from the repo root.

### Build

| Target | Description |
|---|---|
| `make all` | Build all Python packages and the frontend |
| `make build-python` | Build all discovered Python packages (under `packages/`) |
| `make build-python PKG=stitch-ogsi` | Build a single package by name |
| `make frontend` | Build the frontend |

Python package discovery is automatic — any subdirectory of `packages/` with a `pyproject.toml` is included. Builds are incremental via stamp files under `build/`.

### Check / Lint / Test

| Target | Description |
|---|---|
| `make check` | Run all checks (lint, test, format-check, lock-check) |
| `make lint` | Run Python and frontend linters |
| `make test` | Run Python and frontend tests |
| `make format` | Auto-format Python and frontend code |
| `make format-check` | Check formatting without modifying files |
| `make lock-check` | Verify `uv.lock` is up to date |

### Docker

| Target | Description |
|---|---|
| `make dev-docker` | Start the full local-dev stack |
| `make prod-docker` | Start without local-dev overrides |
| `make docker-exec SVC=api` | Open a shell in a running container |
| `make docker-run SVC=api` | Spin up a one-off container with a shell |
| `make docker-logs SVC=api` | Tail logs for a service |
| `make docker-ps` | List running containers |
| `make stop-docker` | Stop containers (keep volumes) |
| `make clean-docker` | Stop containers and delete volumes |

`SVC` defaults to `api` if omitted.

### Clean

| Target | Description |
|---|---|
| `make clean` | Run all clean targets |
| `make clean-build` | Remove `build/` and `dist/` |
| `make clean-cache` | Remove `.ruff_cache` and `.pytest_cache` |
| `make clean-docker` | Stop containers and delete volumes |
| `make frontend-clean` | Remove frontend `dist/`, `node_modules`, and stamps |

## Documentation

- [HACKING.md](./HACKING.md) — day-to-day development workflow
- [CONTRIBUTING.md](./CONTRIBUTING.md) — how to open issues and pull requests
- [ARCHITECTURE.md](./ARCHITECTURE.md) — monorepo layout and structure
- [AGENTS.md](./AGENTS.md) — instructions for AI coding agents working in this repo
