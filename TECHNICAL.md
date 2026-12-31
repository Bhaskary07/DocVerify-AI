# DocVerify-AI

AI-Assisted Document Verification, Retrieval-Augmented Validation & Human-in-the-Loop Triage

DocVerify-AI helps reviewers verify official documents (academic transcripts, certificates, IDs) by combining automated field extraction, retrieval-augmented generation (RAG) grounded in a local knowledge base, tamper/integrity checks, and structured pass/fail/re-upload recommendations.

## 🎥 Recorded Video Presentation (10–15 Minutes)

Video Link: https://drive.google.com/file/d/1OG-tW1_DZTxdzR8OLC7S9zNTDjM9a-Mm/view?usp=sharing

Demo Coverage: Problem & vision → Live demo (upload → AI verification → report → human review) → Architecture, CI/CD & RAG pipeline → Phase 4 evaluation & prompt optimization → Lessons learned & future work.

## 🏗️ System Architecture

```mermaid
flowchart LR
    U[Reviewer / User] --> FE[Frontend UI<br/>frontend/index.html + app.js<br/>Port 3000]
    FE -->|REST API| BE[FastAPI Backend<br/>backend/main.py<br/>Port 8000]

    subgraph Services ["Backend Service Layer"]
        EX[extractor.py<br/>Text & Metadata Extraction]
        RAG[rag_service.py<br/>Knowledge Base Retrieval]
        AI[ai_service.py<br/>Few-Shot LLM Validation]
        TMP[tamper_service.py<br/>Integrity & Consistency Checks]
        TRG[triage_service.py<br/>Pass / Fail / Review Logic]
        REU[reupload_service.py<br/>Re-Upload Guidance]
    end

    BE --> EX
    EX --> RAG
    RAG --> AI
    EX --> TMP
    AI --> TRG
    TMP --> TRG
    TRG --> REU
    REU --> BE

    KB[(Local Knowledge Base<br/>grade_conversion.md<br/>templates_and_language.md)] --> RAG
    FS[(Uploads / Fixtures<br/>uploads/ & tests/fixtures/)] <--> EX
```

## 🗄️ Entity-Relationship (ER) Diagram
```mermaid
erDiagram
    DOCUMENT ||--o{ EXTRACTED_FIELD : contains
    DOCUMENT ||--o| VERIFICATION_RESULT : produces
    VERIFICATION_RESULT ||--o{ RETRIEVED_RULE : grounded_by
    VERIFICATION_RESULT ||--o{ REUPLOAD_REQUEST : may_trigger
    EVALUATION_RUN ||--o{ CONFIG_METRIC : records

    DOCUMENT {
        string doc_id PK
        string filename
        string file_type
        string status
        datetime uploaded_at
    }

    EXTRACTED_FIELD {
        string field_id PK
        string doc_id FK
        string field_name
        string field_value
        float confidence
    }

    VERIFICATION_RESULT {
        string result_id PK
        string doc_id FK
        string decision
        boolean tamper_flag
        boolean expired_flag
        boolean inconsistency_flag
        string summary_reason
        float latency_ms
    }

    RETRIEVED_RULE {
        string rule_id PK
        string result_id FK
        string source_file
        string snippet
    }

    REUPLOAD_REQUEST {
        string request_id PK
        string result_id FK
        string reason
        string user_guidance
    }

    EVALUATION_RUN {
        string run_id PK
        string dataset_path
        datetime executed_at
    }

    CONFIG_METRIC {
        string config_name PK
        string run_id FK
        float field_extraction_acc
        float classification_acc
        float f1_score
        float hallucination_rate
        float latency_ms
        float cost_per_doc_usd
    }

```
## 🤖 RAG & AI Pipeline Architecture
```mermaid
flowchart TD
    A[Uploaded Document<br/>PDF / Image] --> B[Text & Metadata Extraction<br/>extractor.py]
    B --> C[Query Builder<br/>Extracted Fields + Doc Type]
    C --> D[Local Knowledge Base Retrieval<br/>rag_service.py<br/>Top-k = 3 chunks]
    KB[(backend/knowledge_base/<br/>grade_conversion.md<br/>templates_and_language.md)] --> D
    D --> E[Prompt Assembly<br/>few_shot_k3 Template<br/>3 Representative Examples]
    E --> F[AI Validation & Classification<br/>ai_service.py]
    B --> G[Tamper & Consistency Checks<br/>tamper_service.py]
    F --> H[Triage Decision Engine<br/>triage_service.py]
    G --> H
    H --> I[Structured Report & Human Review<br/>Pass / Fail / Re-Upload]
```

## Prompt Optimization Summary (`reports/phase4_eval_results.json`)

Note: Metrics below are from the synthetic/deterministic evaluation harness (`tests/fixtures/synthetic_docs.json`) rather than live production traffic.

| Config | Field Extraction | Classification | Precision / Recall / F1 | Hallucination Rate | Latency / Doc | Cost / Doc |
| --- | --- | --- | --- | --- | --- | --- |
| `zero_shot_k3` | 80% (0.8) | 100% (1.0) | 1.00 / 1.00 / 1.00 | 20% (0.20) | 120 ms | $0.0021 |
| `few_shot_k3` (Selected) | 100% (1.0) | 100% (1.0) | 1.00 / 1.00 / 1.00 | 0% (0.00) | 180 ms | $0.0028 |
| `few_shot_k5` | 100% (1.0) | 100% (1.0) | 1.00 / 1.00 / 1.00 | 0% (0.00) | 180 ms | $0.0034 |

Why `few_shot_k3` was selected: Adding three representative examples (`k=3`) raised field extraction accuracy from 80% to 100% and eliminated hallucinations (0% vs. 20%) compared to `zero_shot_k3`, while matching `few_shot_k5` on accuracy, F1, hallucination rate, and latency (180 ms) at a lower cost per document ($0.0028 vs. $0.0034).

## API Documentation

When the backend is running locally, interactive Swagger / OpenAPI documentation is available at:

- `http://127.0.0.1:8000/docs`

Core backend flows exposed by `backend/main.py`:

- **Health / Status:** Confirms the FastAPI service is active.
- **Document Upload & Verification:** Accepts uploaded PDF/image files, executes extraction (`extractor.py`), RAG retrieval (`rag_service.py`), AI validation (`ai_service.py`), tamper/consistency checks (`tamper_service.py`), and returns a structured triage result (`triage_service.py`) plus re-upload guidance (`reupload_service.py`) when required.

## CI/CD Pipeline (GitHub Actions)

Workflow file: `.github/workflows/phase4-tests.yml`

On pushes and pull requests to `main` (e.g., PR #25), GitHub Actions runs:

1. `lint-and-test` — Installs dependencies and runs backend tests.
2. `test-and-evaluate` — Installs `backend/requirements.txt`, `pytest`, `fastapi`, and `httpx`, executes `pytest` (local run: 16 passed, 1 warning), runs `scripts/evaluate_phase4.py`, and uploads the `phase4-eval-results` artifact.
3. `docker-build` — Verifies container builds cleanly.

- **Passing CI Run:** https://github.com/Bhaskary07/DocVerify-AI/actions/runs/50625100855/job/156211199576
- **Evaluation Artifact:** https://github.com/Bhaskary07/DocVerify-AI/blob/main/reports/phase4_eval_results.json

## Setup & Deployment Steps

### Option 1: Run Locally (Fastest)

Terminal 1 — Backend (FastAPI on port 8000)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```


Terminal 2 — Frontend (Static server on port 3000)
```bash
cd frontend
python3 -m http.server 3000
```

Open http://localhost:3000 in your browser (API docs at http://127.0.0.1:8000/docs).

Option 2: Docker Compose

From the repository root:
```bash
docker compose up --build
```

Stop containers with Ctrl+C or:
```bash
docker compose down
```

Running Tests & Evaluation Locally
```bash
pytest
python3 scripts/evaluate_phase4.py
```

## 📂 Repository Structure
```text
DocVerify-AI/
├── .github/workflows/phase4-tests.yml   # GitHub Actions CI pipeline
├── backend/
│   ├── main.py                          # FastAPI entry point
│   ├── requirements.txt                 # Python dependencies
│   ├── knowledge_base/                  # RAG reference docs (.md)
│   └── services/                     # extractor, rag, ai, tamper, triage, reupload
├── frontend/
│   ├── index.html                       # Web UI
│   ├── app.js                           # Client logic
│   └── styles.css                       # Styling
├── reports/
│   └── phase4_eval_results.json         # Evaluation metrics artifact
├── scripts/
│   └── evaluate_phase4.py               # Phase 4 evaluation runner
├── tests/
│   └── fixtures/synthetic_docs.json     # Labeled synthetic test dataset
└── docker-compose.yml                   # Containerized setup
```

## 👤 Author & Contributions

Bhaskar Yadav — End-to-end architecture integration, backend verification services, RAG knowledge-base setup, synthetic test dataset, GitHub Actions CI/CD pipeline, usability testing, evaluation reporting, and video presentation.
