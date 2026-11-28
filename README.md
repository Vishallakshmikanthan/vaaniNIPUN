# VaaniNIPUN

Voice-first, multilingual oral reading fluency assessment for Indian classrooms.

## Project Structure

- `apps/web`: Progressive Web App (React + TypeScript + Vite + Tailwind)
- `apps/api`: FastAPI backend service
- `packages/engine`: Language-agnostic reading fluency scoring & alignment engine
- `packs/`: Language packs (Hindi, English-India, Tamil, Telugu, Bengali, Marathi)
- `eval/`: Evaluation harnesses and fixtures
- `infra/`: Deployment configurations
- `docs/`: Technical specifications and ADRs

## Quick Start

```bash
docker compose up
```

Access the application at `http://localhost:3000`.
Zero-key boot: runs with browser speech and demo simulator out of the box.
