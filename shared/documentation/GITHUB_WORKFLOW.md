# MSME Nexus AI — GitHub Collaboration & Branching Guide

This repository is structured for **three independent developers** working in parallel without blocking or overwriting each other's code.

---

## 1. Branching Strategy

```text
main
├── feature/core-platform              # Developer 1 (Lead): Auth, Business Profile, Dashboard, LLM Layer, Orchestrator
├── feature/supplyguard-msme-connect   # Developer 2: SupplyGuard + MSME Connect
└── feature/tenderpilot-schemesense    # Developer 3: TenderPilot + SchemeSense
```

### Module & Folder Ownership Rules

| Developer | Branch | Owned Folders / Files |
| :--- | :--- | :--- |
| **Developer 1 (Lead)** | `feature/core-platform` | `backend/app/core/`, `backend/app/database/`, `backend/app/integrations/llm/`, `backend/app/agents/`, core routes (`auth`, `business`, `dashboard`, `notifications`, `orchestrator`), `frontend/` core pages/layouts/context |
| **Developer 2** | `feature/supplyguard-msme-connect` | `backend/app/api/routes/supplyguard.py`, `backend/app/api/routes/msme_connect.py`, `backend/app/services/supplyguard_service.py`, `backend/app/services/msme_connect_service.py`, `backend/app/schemas/supplyguard.py`, `backend/app/schemas/msme_connect.py`, `backend/supabase/migrations/003_supplyguard_msme_connect.sql`, `frontend/src/pages/SupplyGuard*`, `frontend/src/pages/MsmeConnect*` |
| **Developer 3** | `feature/tenderpilot-schemesense` | `backend/app/api/routes/tenderpilot.py`, `backend/app/api/routes/schemesense.py`, `backend/app/services/tenderpilot_service.py`, `backend/app/services/schemesense_service.py`, `backend/app/schemas/tenderpilot.py`, `backend/app/schemas/schemesense.py`, `backend/supabase/migrations/004_tenderpilot_schemesense.sql`, `frontend/src/pages/TenderPilot*`, `frontend/src/pages/SchemeSense*` |

- **Rule 1:** Only edit files inside your assigned module folders.
- **Rule 2:** `shared/documentation/API_CONTRACTS.md` and `shared/api-contracts/` must only be changed after agreement from all three developers.
- **Rule 3:** Never commit `.env`, API keys, Supabase service-role keys, or personal data.

---

## 2. Initial Git Setup & Branch Creation

Clone the repository and create your assigned branch from `main`:

```powershell
git clone <repository-url>
cd MSME_NexusAI
git checkout main
git pull origin main
```

**Developer 1 (Core Platform):**
```powershell
git checkout -b feature/core-platform
git push -u origin feature/core-platform
```

**Developer 2 (SupplyGuard + MSME Connect):**
```powershell
git checkout -b feature/supplyguard-msme-connect
git push -u origin feature/supplyguard-msme-connect
```

**Developer 3 (TenderPilot + SchemeSense):**
```powershell
git checkout -b feature/tenderpilot-schemesense
git push -u origin feature/tenderpilot-schemesense
```

---

## 3. Environment Setup (Each Developer's Laptop)

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
Fill in `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and your assigned LLM API key (`GROQ_API_KEY` for Developer 2; `GEMINI_API_KEY` for Developer 3; all keys for Lead Developer) in `backend/.env`.

### Frontend
```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

---

## 4. Daily Sync, Pull Request & Merge Workflow

1. **Before starting work each day**, sync `main` into your feature branch:
   ```powershell
   git fetch origin
   git merge origin/main
   ```
2. **Stage and commit small, focused changes:**
   ```powershell
   git status
   git add <your-module-files>
   git commit -m "feat(supplyguard): implement /api/supplyguard/analyze"
   git push
   ```
3. **Open a Pull Request (PR)** on GitHub targeting `main`:
   - Confirm backend tests pass (`cd backend && .\.venv\Scripts\pytest.exe`).
   - Confirm frontend TypeScript & Vite build pass (`cd frontend && npm run build`).
   - Confirm `git diff` does not include `.env` files or unrelated modules.
4. **Merge order:**
   - Merge `feature/core-platform` first when core contract updates occur.
   - Module branches merge via GitHub PR review (Squash and Merge or Merge Commit).

---

## 5. Conflict Resolution Guidelines

Common places where two developers may touch the same file:
- `backend/app/main.py` (mounting a new `APIRouter`)
- `frontend/src/App.tsx` (updating route wiring)
- `backend/app/agents/orchestrator.py` (marking a module `connected=True`)

If a merge conflict occurs:
```powershell
git fetch origin
git merge origin/main
```
1. Open the conflicted file and resolve `<<<<<<<`, `=======`, `>>>>>>>` markers so **both** developers' router registrations / imports are preserved.
2. Never delete another developer's router or schema import.
3. Re-run `pytest` (backend) and `npm run build` (frontend) before committing the merge resolution:
   ```powershell
   git add .
   git commit -m "chore: resolve merge conflict with main"
   git push
   ```

