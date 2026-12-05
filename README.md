# Plagiarix: Originality, verified.

**Plagiarix** is a full-stack integrity platform. Four **LangGraph agents** work together to find:

1. **Copied text**
2. **Paraphrased text**
3. **Cross-lingual text** (the same content in another language)
4. **Structurally similar source code**
5. **AI-writing indicators**

Every result comes with the **evidence** behind it and the **limitations** that apply.

> Scores show **similarity**, not misconduct. A human reviewer always makes the final judgement.

---

## 1. Architecture

```
 React + Vite + TS (Tailwind, Recharts)            FastAPI (REST + Server-Sent Events)
 ┌───────────────────────────────┐   /api   ┌──────────────────────────────────────────┐
 │ Landing · Dashboard · Upload  │ ───────► │ auth · submissions · analysis · compare  │
 │ Live monitor · Results · PDF  │ ◄─────── │ reports · admin · system                 │
 │ Doc/Code compare · History    │   SSE    └───────────────┬──────────────────────────┘
 │ Admin                         │                          │ background thread
 └───────────────────────────────┘                          ▼
                                     ┌──────────────── LangGraph workflow ────────────────┐
                                     │  START → Supervisor ──► Document Intelligence ──┐  │
                                     │             ▲   ├────► Code Intelligence ───────┤  │
                                     │             │   └────► Integrity & Reporting ───┤  │
                                     │             └────────── (follow-ups, bounded) ◄─┘  │
                                     │  Supervisor → Save results → Generate PDF → END    │
                                     └────────────────────────┬───────────────────────────┘
                                                              ▼
              PostgreSQL (users, submissions, documents, code_submissions, similarity_results,
              similarity_matches, agent_logs, reports, dataset_sources, audit_logs, system_settings)
```

### Agent workflow

```
Supervisor ── plans stages from the uploaded files (deterministic routing)
   │
   ├─► Document Intelligence: extract → detect language → chunk passages → embed
   │                          → retrieve candidates (FAISS / NumPy) → passage similarity
   │                          → cross-lingual summary
   ├─► Code Intelligence:     detect language → parse (Python AST / Tree-sitter)
   │                          → AST summary → normalise identifiers → structural comparison → score
   └─► Integrity & Reporting: AI-writing indicators → evidence validation
                              ├─ evidence incomplete? → request a follow-up (retry / exhaustive),
                              │                         at most MAX_FOLLOWUP_ROUNDS times
                              └─ complete → report data → save → PDF
```

### Workflow guarantees

1. **Scores are never set by an LLM.**
   - The optional OpenAI step only writes a plan rationale and summary wording.
   - It receives computed numbers only, never the uploaded text.
2. **No infinite loops.**
   - Follow-ups are capped and never repeated for the same file.
   - The supervisor stops after 16 steps.
   - LangGraph's recursion limit is 50.
   - Each run also has a wall-clock timeout.
3. **Every agent node and every tool call is logged** to `agent_logs`. The live monitor reads those log rows; nothing is simulated.
4. **Uploaded content is treated as data, never instructions.**
   - Code is **parsed, never executed**.
   - Students never see the text of other students' sources (it is **redacted**).

---

## 2. Technology stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, Vite, TypeScript, Tailwind CSS 3, React Router, Axios, Recharts, Lucide, React Hook Form, Vitest + Testing Library |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL, LangGraph |
| **AI / NLP** | Sentence-Transformers (default **LaBSE**), Hugging Face Transformers, scikit-learn, NumPy, Pandas, FAISS, optional OpenAI SDK |
| **Documents** | PyMuPDF, python-docx, ReportLab (+ arabic-reshaper, python-bidi for Urdu/Arabic in PDFs) |
| **Code** | Python `ast`/`tokenize`, Tree-sitter (Java, C, C++, JavaScript, TypeScript, Go), Pygments fallback |
| **Quality** | pytest (80 tests), Vitest (19 tests), Playwright E2E smoke test, Ruff, Bandit, ESLint, gitleaks, GitHub Actions |

---

## 3. Implemented features

1. **Uploads**
   - Drag-and-drop, multiple files and an upload progress bar.
   - **Type, size and empty-file validation**, plus a check that the file content matches its extension.
   - Duplicate detection within one upload and across your earlier submissions.
   - Encoding handling (UTF-8/16 BOM, cp1256, cp1252).
   - Sanitised file names and storage that **blocks path traversal**.
2. **Semantic plagiarism**
   - Passage chunking with exact character spans.
   - Embeddings compared with **cosine similarity**.
   - Document-level and passage-level scores.
   - Matches labelled **exact / paraphrase / cross-lingual**, each with an explanation.
3. **Multilingual support**
   - Script-plus-marker language identification for **English, Urdu, Pashto, Punjabi (Gurmukhi and Shahmukhi), Balochi, Saraiki and Arabic**.
   - A **reliability** level and a **model support** level for every result.
   - Arabic-script normalisation for lexical matching.
4. **Cross-lingual detection**
   - Language pair, similarity score, aligned passages, explanation and reliability.
   - Reported as **"unavailable"** when the active engine is not multilingual.
5. **Code similarity**
   - Winnowed token fingerprints (MOSS-style).
   - AST node-pattern similarity.
   - Order-insensitive statement overlap, which catches reordered code.
   - Function pairing that flags renamed functions.
   - Matching line regions.
6. **AI-writing indicators**
   - Signals: burstiness, lexical diversity, phrase repetition, English stock phrases and optional GPT-2 perplexity.
   - Three possible verdicts. **No probabilities are shown.**
   - Limitations are always displayed alongside the result.
7. **Reports**
   - PDF with submission details, chart, per-file evidence, matching passages, AI signals, agent execution summary and limitations.
8. **Live monitoring**
   - Per-agent status (pending, running, completed, failed, skipped) streamed over **SSE**.
9. **Comparison views**
   - Documents side by side, including right-to-left layout for Urdu and Arabic.
   - Code side by side with matching regions and function pairs highlighted.
10. **History**
    - Search, filters, pagination, report download and delete.
11. **Admin**
    - Platform statistics and charts.
    - Users and roles.
    - All submissions and agent logs.
    - Reference **datasets** (corpus).
    - All reports.
    - **Runtime thresholds** and the audit log.
12. **Security**
    - JWT authentication and bcrypt password hashing.
    - **Role-based access control** with admin, teacher and student roles.
    - Rate limiting, CORS and an audit log.
    - Strong secrets are **required** when `ENVIRONMENT=production`.

---

## 4. Running on Windows (VS Code + PowerShell)

### 4.1 Prerequisites

1. **Python 3.12 or 3.13**: from python.org; tick "Add to PATH" (the pinned versions were tested on 3.13).
2. **Node.js 20+**: LTS from nodejs.org.
3. **PostgreSQL 16**: from postgresql.org; remember the `postgres` password.
4. **Git**, and **VS Code** with the Python and ESLint extensions.

### 4.2 Database setup

```powershell
# Opens psql as the postgres superuser (enter the password you chose at install)
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres
```

```sql
CREATE USER plagiarism WITH PASSWORD 'plagiarism';
CREATE DATABASE plagiarism OWNER plagiarism;
CREATE DATABASE plagiarism_test OWNER plagiarism;
\q
```

### 4.3 Environment variables

```powershell
cd path\to\project-root
Copy-Item .env.example .env
# Generate strong secrets and paste them into .env for SECRET_KEY and JWT_SECRET
python -c "import secrets; print(secrets.token_urlsafe(48))"
code .env
```

| Variable | Required | Purpose |
|---|---|---|
| **`DATABASE_URL`** | yes | `postgresql+psycopg://plagiarism:plagiarism@localhost:5432/plagiarism` |
| **`SECRET_KEY`**, **`JWT_SECRET`** | yes | Long random strings; must be 32+ characters when `ENVIRONMENT=production` |
| `UPLOAD_DIRECTORY` | no | Default `data/uploads` |
| **`MODEL_NAME`** | no | Default `sentence-transformers/LaBSE` |
| `EMBEDDING_BACKEND` | no | `auto` (default), `transformer` or `lexical` |
| `OPENAI_API_KEY` | **optional** | Enables LLM wording for summaries; analysis works without it |
| `CORS_ORIGINS` | no | Default `http://localhost:5173` |

### 4.4 Backend install and run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install --upgrade pip
pip install -r requirements.txt        # includes PyTorch + sentence-transformers (~2 GB)

alembic upgrade head                   # create tables
python -m scripts.create_admin --email admin@example.edu --name "Admin"
python -m scripts.download_models      # optional: pre-download LaBSE (~1.8 GB) and Tree-sitter grammars
python -m scripts.seed_reference_corpus --admin-email admin@example.edu   # optional demo corpus

uvicorn app.main:app --reload --port 8000
```

**Backend checks**

1. API docs: <http://localhost:8000/docs>
2. Health: <http://localhost:8000/api/health>
   - The `engine` field shows whether **LaBSE** loaded.
   - If it reports the **lexical fallback**, the reason is listed in that field.

### 4.5 Frontend install and run

Open a **second** terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173> and sign in with the admin account. New registrations are students; promote them under **Administration → Users**.

### 4.6 Tests and quality checks

```powershell
# Backend (uses SQLite by default; set TEST_DATABASE_URL to test against PostgreSQL)
cd backend
$env:TEST_DATABASE_URL = "postgresql+psycopg://plagiarism:plagiarism@localhost:5432/plagiarism_test"
pytest
pip install -r requirements-dev.txt; ruff check .; bandit -c pyproject.toml -r app

# Detection evaluation on the labelled fixtures (writes data/test_datasets/evaluation_*.md/json/csv)
python -m scripts.evaluate --engine transformer
python -m scripts.evaluate --engine lexical

# Frontend
cd ..\frontend
npm test; npm run lint; npm run typecheck; npm run build

# End-to-end smoke test (backend and frontend must be running)
npm i -D playwright; npx playwright install chromium
npm run e2e
```

### 4.7 Docker (alternative)

```powershell
Copy-Item .env.example .env   # set SECRET_KEY / JWT_SECRET
docker compose up --build
docker compose exec backend python -m scripts.create_admin --email admin@example.edu
```

The frontend is then at <http://localhost:8080> and the API at <http://localhost:8000>.

---

## 5. API reference

Every endpoint except `register`, `login` and `health` needs **`Authorization: Bearer <token>`**.

- **Errors** return `{"detail": "..."}`; validation errors also include an `errors` array.
- **Lists** return `{items, total, page, page_size}`.

| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | public | Create a student account and return a token |
| POST | `/api/auth/login` | public | Return a JWT and the user (rate-limited) |
| GET | `/api/auth/me` | any | Current user |
| POST | `/api/submissions/upload` | any | Multipart `files[]`, `title`, `analysis_type` (`document`, `cross_lingual`, `code` or `combined`) and optional `language_hint` |
| GET | `/api/submissions` | any | Paginated list; params `q`, `status`, `analysis_type`, `scope=mine\|all` (`all` is staff only) |
| GET / DELETE | `/api/submissions/{id}` | owner/staff | Get one submission, or delete it with its files and report (owner or admin) |
| POST | `/api/analysis/start` | owner/staff | `{submission_id}`; queues the LangGraph workflow |
| GET | `/api/analysis/{id}/status` | owner/staff | Per-agent status and latest events |
| GET | `/api/analysis/{id}/events` | owner/staff | **SSE** stream of status updates |
| GET | `/api/analysis/{id}/results` | owner/staff | Full results (other users' source text hidden for students) |
| POST | `/api/analysis/{id}/retry` | owner/staff | Re-run the analysis |
| GET | `/api/analysis/{id}/logs` | owner/staff | Full agent log for the submission |
| GET | `/api/compare/candidates` | any | Files you may compare (`kind=document\|code`) |
| POST | `/api/compare/documents` | any | `{left_id, right_id}`: passage alignment |
| POST | `/api/compare/code` | any | `{left_id, right_id}`: structural comparison |
| GET | `/api/reports` · `/api/reports/{id}` | owner/staff | Report metadata |
| GET | `/api/reports/{id}/download` | owner/staff | PDF file |
| GET | `/api/dashboard` | any | Statistics (personal for students, institution-wide for staff) |
| GET | `/api/system/capabilities` | any | Languages, extensions, limits and engine status |
| GET | `/api/health` | public | Database and engine status |
| GET | `/api/admin/dashboard` · `/api/admin/statistics` | staff | Platform analytics |
| GET / PATCH | `/api/admin/users` · `/api/admin/users/{id}` | admin | List users; change role or active state |
| GET | `/api/admin/agents` | staff | Agent logs (filters: `agent`, `status`, `submission_id`) |
| GET | `/api/admin/audit` | admin | Audit log |
| GET / POST | `/api/admin/datasets` | staff / admin | List or create reference datasets (multipart) |
| PATCH / DELETE | `/api/admin/datasets/{id}` | admin | Enable or disable, or delete |
| GET / PUT | `/api/admin/settings` | staff / admin | Runtime thresholds; environment info |

---

## 6. Database

Migrations are in `backend/alembic/versions`. Apply them with `alembic upgrade head`.

1. **`users`**: role, active flag, bcrypt hash, last login.
2. **`submissions`**: owner, analysis type, status, run id, overall score, timings, summary (JSON).
3. **`documents`** and **`code_submissions`**: extracted text, content hash, detected language.
   - Each row belongs to **either** a submission **or** a dataset source.
4. **`similarity_results`**: one row per analysed file, with scores, AI verdict and details (JSON).
5. **`similarity_matches`**: one row per matched passage or code source, with spans and evidence.
6. **`agent_logs`**: every agent node and tool call, with status, message and duration.
7. **`reports`**: the PDF file for each submission run.
8. **`dataset_sources`**: admin-managed reference corpora.
9. **`audit_logs`**: logins, uploads, deletes, role changes and downloads.
10. **`system_settings`**: thresholds that admins can tune at runtime.

---

## 7. Known limitations

1. **Language coverage is uneven.**
   - English, Urdu, Arabic and Punjabi are in LaBSE's language list. Check Pashto against the model card for the version you install.
   - **Balochi and Saraiki are not LaBSE training languages.** Their results rely on related languages and are flagged **low confidence**.
   - Punjabi in Shahmukhi script, Saraiki and Balochi are identified by **heuristics**; the detector was tuned on this project's own small samples.
2. **Lexical fallback.** If the model cannot load (no internet, no PyTorch), the system falls back to character n-grams.
   - It still detects **copied** text.
   - Paraphrase detection is weak, and cross-lingual detection is reported **unavailable** rather than guessed.
3. **Thresholds are not calibrated.**
   - Defaults: semantic 0.75, code 60%.
   - There was no institutional dataset to calibrate them on. Use `scripts/evaluate.py` with your own labelled pairs.
4. **AI-writing indicators are heuristics.**
   - They have no validated accuracy and can misfire on formal or non-native writing.
   - The output never claims authorship.
5. **The evaluation fixtures are synthetic.**
   - The translations and the "human-style" text were written by an AI assistant and have not been checked by native speakers (see `data/test_datasets/README.md`).
   - The committed `evaluation_lexical.md` was produced **without** the transformer model, so its paraphrase and cross-lingual recall is 0 by design.
6. **PDF rendering of scripts.**
   - Urdu and Arabic are shaped in Naskh style rather than Nastaliq.
   - Gurmukhi needs a Gurmukhi font (Windows `raavi.ttf` is detected automatically); without one, the PDF shows a note instead.
7. **Scanned PDFs need OCR**, which is not included.
8. **Scaling.** Background jobs run in an in-process thread pool, and rate limiting is in-memory. Both suit a **single backend process**.
9. **Corpus size.** The corpus covers the most recent 2,000 documents and 3,000 code files.

## 8. Recommended future improvements

1. **Calibrate thresholds** on a consented, labelled institutional dataset, and publish per-language precision and recall.
2. **Fine-tune or evaluate stronger models** for Pashto, Saraiki and Balochi (for example LASER3, or e5/BGE multilingual), and add native-speaker-verified test sets.
3. **Move jobs to a durable queue**: Celery or RQ with Redis, plus Redis-backed rate limiting.
4. **Persist vectors in pgvector or a FAISS index on disk** for corpora larger than about 10k documents.
5. **Add OCR** (Tesseract with Urdu and Arabic language packs) for scanned submissions.
6. **Add instructor workflows**: course and assignment grouping, review decisions and an appeal trail.
7. **Add a trained AI-text classifier**, but only with a documented validation set and reported error rates.

---

## 9. Project structure

```
project-root/
├── backend/
│   ├── app/
│   │   ├── agents/      supervisor_agent.py, document_agent.py, code_agent.py, integrity_agent.py, graph.py, llm.py
│   │   ├── analysis/    extraction, language, preprocessing, embeddings, semantic, code_parsing, code_similarity, ai_indicators, evaluation
│   │   ├── api/         auth, submissions, analysis (SSE), compare, reports, admin, system
│   │   ├── core/        config, security, rate_limit, logging
│   │   ├── database/    session
│   │   ├── models/      SQLAlchemy entities
│   │   ├── reports/     pdf_report.py
│   │   ├── schemas/     Pydantic models
│   │   ├── services/    analysis_runner, results, corpus, ingest, storage, stats, audit, settings_service
│   │   ├── tools/       agent tools (document, code, integrity) + registry
│   │   └── main.py
│   ├── alembic/         migrations
│   ├── scripts/         create_admin, download_models, seed_reference_corpus, evaluate
│   └── tests/           80 pytest tests
├── frontend/
│   ├── src/             components, pages (9), layouts, hooks, services, context, types, utils, test
│   └── e2e/smoke.mjs    Playwright end-to-end smoke test
├── data/                uploads/, reports/, cache/, documents/, code_samples/, test_datasets/
├── docker/              Dockerfiles + nginx config
├── .github/workflows/   CI (lint, security scan, migrations, tests, build, secret scan)
├── .pre-commit-config.yaml · .env.example · docker-compose.yml · AGENTS.md
```
