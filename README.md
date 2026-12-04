# MSME Nexus AI

**One platform. Four AI business services. One connected MSME ecosystem.**

MSME Nexus AI is a multi-agent, multi-LLM business platform for Indian Micro, Small and Medium Enterprises (MSMEs). It connects four specialist AI services through a shared business profile, Supabase PostgreSQL database, central AI orchestrator, and unified enterprise dashboard:

- **SupplyGuard** (`Groq`): Inventory monitoring, supplier risk detection, procurement assistance, and alternative supplier discovery.
- **TenderPilot** (`Google Gemini`): Government tender discovery, PDF requirement extraction, eligibility analysis, and bid preparation.
- **MSME Connect** (`Groq`): Business networking, supplier/buyer capability matching, and B2B collaboration.
- **SchemeSense** (`Google Gemini`): Government scheme discovery, eligibility assessment, document checklists, and deadline tracking.

---

## Architecture Overview

| Layer | Technology | Responsibility |
| :--- | :--- | :--- |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Lucide | Landing page, Auth, Business onboarding, Unified Dashboard, AI Assistant |
| **Backend** | Python 3.11, FastAPI, Pydantic, HTTPX | REST APIs, JWT auth verification, Central Orchestrator, Multi-LLM clients |
| **Database & Auth** | Supabase (PostgreSQL + Auth + Storage + Realtime) | Row-Level Security (`RLS`), user accounts, business profiles, documents, logs |
| **AI Routing** | OpenRouter, Groq, Google Gemini | OpenRouter orchestrates; Groq powers SupplyGuard/Connect; Gemini powers Tenders/Schemes |

---

## Project Structure

```text
MSME_NexusAI/
├── frontend/
│   ├── src/
│   │   ├── components/        # StatusBadge, ModulePlaceholder, BusinessFormFields
│   │   ├── context/           # AuthContext (JWT & business state)
│   │   ├── hooks/             # useAuth
│   │   ├── layouts/           # Responsive DashboardLayout + sidebar
│   │   ├── pages/             # Landing, Login, Register, BusinessRegister, Dashboard pages
│   │   ├── routes/            # ProtectedRoute
│   │   ├── services/          # Axios client + API service wrappers
│   │   ├── types/             # TypeScript API models
│   │   └── App.tsx
│   └── package.json
│
├── backend/
│   ├── app/
│   │   ├── agents/            # Central AI Orchestrator (orchestrator.py)
│   │   ├── api/
│   │   │   ├── deps.py        # Supabase JWT verification dependency
│   │   │   └── routes/        # health, auth, business, dashboard, notifications, orchestrator
│   │   ├── core/              # Settings config, structured logging, global error handlers
│   │   ├── database/          # Supabase anon / user-RLS / admin clients & health check
│   │   ├── integrations/
│   │   │   └── llm/           # base.py, openrouter_client.py, groq_client.py, gemini_client.py, factory.py
│   │   ├── schemas/           # Pydantic v2 request/response schemas
│   │   ├── services/          # auth, business, dashboard, notifications services
│   │   └── main.py
│   ├── supabase/
│   │   ├── migrations/        # 001_core_schema.sql, 002_future_module_integration.sql
│   │   └── README.md
│   ├── tests/                 # Automated pytest suite
│   ├── requirements.txt
│   └── .env.example
│
└── shared/
    ├── api-contracts/         # module-contract-schema.json
    └── documentation/         # API_CONTRACTS.md & GITHUB_WORKFLOW.md
```

---

## Setup Instructions (Windows)

### 1. Supabase Database & Auth Setup
Follow [backend/supabase/README.md](backend/supabase/README.md):
1. Create a Supabase project.
2. Run `backend/supabase/migrations/001_core_schema.sql` and `002_future_module_integration.sql` in the **Supabase SQL Editor**.
3. Copy your `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` into `backend/.env`.

### 2. Backend Setup (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Add your Supabase and LLM keys (`OPENROUTER_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY`) to `backend/.env`. Never expose API keys or `SUPABASE_SERVICE_ROLE_KEY` to the frontend.

Run the backend server:
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:
- Health check: `http://127.0.0.1:8000/api/health`
- Supabase connectivity check: `http://127.0.0.1:8000/api/health/db`
- LLM provider status: `http://127.0.0.1:8000/api/orchestrator/providers`
- Swagger UI: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup (React + Vite)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Frontend URL: `http://127.0.0.1:5173`

---

## Running Tests & Verification

**Backend unit & API tests:**
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

**Frontend TypeScript & production build check:**
```powershell
cd frontend
npm run build
```

---

## Team Collaboration & Shared Contracts

- **API Contracts for Module Developers:** [shared/documentation/API_CONTRACTS.md](shared/documentation/API_CONTRACTS.md)
- **JSON Schema:** [shared/api-contracts/module-contract-schema.json](shared/api-contracts/module-contract-schema.json)
- **Git Branching & PR Workflow:** [shared/documentation/GITHUB_WORKFLOW.md](shared/documentation/GITHUB_WORKFLOW.md)

Branch structure:
```text
main
├── feature/core-platform
├── feature/supplyguard-msme-connect
└── feature/tenderpilot-schemesense
```
