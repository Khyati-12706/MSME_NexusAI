# MSME Nexus AI

**One platform. Four AI business services. One connected MSME ecosystem.**

MSME Nexus AI is a multi-agent, multi-LLM business platform for Indian Micro, Small and Medium Enterprises (MSMEs), connecting:

- **SupplyGuard:** Inventory monitoring, supplier risk detection, procurement assistance and alternative supplier discovery.
- **TenderPilot:** Government tender discovery, document extraction, eligibility analysis and bid preparation assistance.
- **MSME Connect:** Business networking, supplier/buyer matching and collaboration between businesses.
- **SchemeSense:** Government scheme discovery, eligibility assessment, document checklists and deadline tracking.

---

## Project Structure

```text
msme-nexus-ai/
├── frontend/                  # React + TypeScript + Vite + Tailwind CSS
├── backend/                   # Python + FastAPI + Pydantic
├── shared/
│   ├── api-contracts/         # Shared schemas / OpenAPI contracts
│   └── documentation/         # API_CONTRACTS.md and team guides
├── .gitignore
└── README.md
```

---

## Local Setup (Phase 1)

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:
- Health endpoint: `http://127.0.0.1:8000/api/health`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Frontend URL:
- App: `http://127.0.0.1:5173`

