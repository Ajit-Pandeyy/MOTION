<div align="center">

# M O T I O N

### Stay in the motion.

**Your campus. Your opportunities. Your next move.**

A smarter way to discover what matters on campus.

![Status](https://img.shields.io/badge/status-in_development-111111?style=flat-square)
![React](https://img.shields.io/badge/React-TypeScript-111111?style=flat-square&logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-111111?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/database-PostgreSQL-111111?style=flat-square&logo=postgresql&logoColor=white)

[The product](#the-product) · [How it works](#how-it-works) · [Architecture](#architecture) · [Development](#development)

</div>

<!-- Add a real screenshot of the MOTION landing page or personalized dashboard here.
     Example: ![MOTION dashboard](docs/images/dashboard.png)
     Check that the image contains only synthetic or approved public data. -->

---

## The product

College inboxes are full of opportunities. Finding the right ones shouldn't be another task on a student's to-do list.

**MOTION brings campus announcements, internships, hackathons, events and academic updates into one organized workspace, designed around each student's interests and academic journey.**

Instead of scrolling through repetitive emails, students can discover relevant information, understand why it matters, track deadlines and decide what to do next.

## Built around students

| Discover | Personalize | Take action |
| :--- | :--- | :--- |
| Browse a unified, searchable campus feed. | Find opportunities matched to academic context and interests. | Save announcements and stay on top of important deadlines. |
| Explore hackathons, internships, events and academic updates. | Get transparent, explainable recommendations. | Prioritize meaningful actions through **Your Next Moves**. |

## How it works

MOTION is designed to process announcement information once and make it useful to many students, without requiring everyone to connect their own inbox.

1. **Collect** — Acquire announcements from authorized institutional sources.
2. **Understand** — Normalize, filter, deduplicate and extract structured information.
3. **Validate** — Check dates, eligibility and privacy before content can be published.
4. **Discover** — Deliver approved announcements through common and personalized feeds.

## Architecture

A modular monolith with asynchronous processing, shared announcement storage and explicit privacy boundaries.

```mermaid
flowchart TD
    A["Authorized Outlook source / file import (planned live intake)"] --> B["Normalization & relevance filtering"]
    B --> C["Deduplication"]
    C --> D["Structured extraction"]
    D --> E["Validation & privacy checks"]
    E --> F["Human moderation (planned interface)"]
    F --> G[("Canonical announcements · PostgreSQL")]
    G --> H["FastAPI · Announcement API"]
    I["Student profiles & preferences"] --> J["Explainable recommendation engine"]
    G --> J
    H --> K["MOTION · React dashboard"]
    J --> K
```

### Engineering principles

- **Canonical announcements:** Separate private source emails from student-facing records.
- **Cost-aware intelligence:** Filter and deduplicate before invoking external AI, with a deterministic extraction fallback.
- **Explainable personalization:** Rank opportunities using eligibility, interests, academic context and urgency.
- **Privacy by design:** Enforce ownership and visibility at the backend, with human-controlled shared publication as the intended model.
- **Reliable processing:** PostgreSQL-backed background jobs, concurrency-safe claiming, retries and idempotency.

## Technology

| Layer | Stack |
| :--- | :--- |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Data | PostgreSQL, SQLAlchemy, Alembic |
| Intelligence | Rule-based filtering, structured extraction, model-independent LLM adapters |
| Integrations | MSAL, Microsoft Graph (mock-verified; live authorization pending) |
| Quality | Pytest, Vitest, Ruff, TypeScript |

## Development

MOTION is under active development, with an initial controlled campus pilot planned.

- [x] Database foundation and modular backend
- [x] Announcement intelligence pipeline and offline email evaluation
- [x] Responsive dashboard and public landing page
- [x] Announcement APIs, search, filters and pagination
- [x] Persistent profiles, preferences and bookmarks
- [x] Explainable recommendation and next-action engine
- [ ] Independent student authentication and account approval
- [ ] Administrative dashboard and moderation workflow
- [ ] Manual email import and authorized live Outlook integration
- [ ] Controlled pilot and deployment validation

The dashboard currently supports synthetic development data. Live Outlook ingestion and external LLM validation remain pending. Offline evaluation has been performed on a small representative dataset; it is not evidence of production-level accuracy.

### Run locally

With Python, Node.js, Docker and the repository dependencies installed, configure the development environment using the repository's `.env.example` and start PostgreSQL:

```bash
docker compose up -d postgres
```

Start the backend in one terminal, with the configured backend virtual environment:

```bash
cd backend
source .venv/bin/activate
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Use the local URL printed by Vite. Never commit credentials, token caches or private email fixtures.

---

<div align="center">

**More clarity. More opportunities. Less noise.**

*Stay in the motion.*

Built by **Ajit Pandey**

</div>
