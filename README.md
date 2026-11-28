# NOVA FACTURE — AI-assisted invoicing with the human in control

**BWAI 2026 hackathon (Benin Workshop on Artificial Intelligence, IFRI-UAC) · Use case 2: invoicing automation**

NOVA FACTURE turns a supplier quote or invoice (PDF) into a **verifiable draft invoice**, flags every error before it
costs money, and keeps a human in charge of every decision: approval, issuing, credit notes and payment reminders.
Everything runs **on a single laptop, offline**, including the AI model.

> **Golden rule.** Extraction *proposes*. Code *verifies and computes* (exact decimals). A human *corrects and decides*.
> The system *logs everything*. No amount ever depends on free model output.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/figures/key_figures_dark.svg">
    <img alt="Key figures: 40/40 fields on the target layout, 10/10 expected anomalies detected with 0 false alarms, 0 invented values kept by the AI, 124 to 132 of 144 fields on unseen layouts, 81 automated tests plus a 17-step UI test, 100 % local" src="docs/figures/key_figures_light.svg" width="880">
  </picture>
</p>

*French version for the jury: [README.fr.md](README.fr.md). The application UI, the jury report and the demo script are in
French (the hackathon targets Beninese SMEs).*

---

## Contents
[What it does](#what-it-does) · [Screenshots](#screenshots) · [Architecture](#architecture) ·
[End-to-end journey](#end-to-end-journey) · [Invoice lifecycle](#invoice-lifecycle) · [Targeted AI under a guard](#targeted-ai-under-a-guard) ·
[Concurrency and idempotency](#concurrency-idempotency-and-audit) · [Controls](#controls-and-anomaly-severities) ·
[Roles](#roles-and-test-accounts) · [Quick start](#quick-start) · [Tests and measurements](#tests-and-measurements) ·
[Limitations](#known-limitations) · [Licenses](#licenses) · [Repository layout](#repository-layout)

## What it does

Every item of the hackathon's mandatory scope (use case 2) is implemented and tested:

| Requirement (terms of reference) | How NOVA FACTURE meets it | Proof |
|---|---|---|
| Extract identifiers, lines, quantities, prices, **discounts**, dates, **payment terms**; show the source of each field; never invent | Deterministic rules first, local LLM only for what rules missed; each value keeps its source line and page; missing = empty and flagged | `src/document_parser.py`, `tests/test_ia_guard.py` |
| Check against reference data: unknown client, duplicate, unusual price, **inconsistency between documents**, **ordered vs delivered** | 20+ controls in three severities; delivery note compared line by line; mismatch blocks approval (test T09) | `src/validation.py`, `tests/test_tdr_socle.py` |
| Recompute bases, discounts, taxes, rounding, totals with a deterministic engine | Python `Decimal`, discount before VAT, per-line VAT, rounding to the franc (FCFA); printed totals are only a control point | `src/calculations.py` |
| DRAFT document, human validation, unique number, simulated issue **on a channel** | `DRAFT` watermark PDF, approval by the approver role, final number `FAC-YYYY-NNNNN` assigned once, simulated email / SMS / WhatsApp with a **fictitious** mobile money reference | `src/invoice_service.py` |
| Idempotency and **concurrent validations**; issued document unchanged; corrections via a **linked credit note** and, if needed, **a new invoice**; full audit trail | Versioned invoices (stale decisions refused), SHA-256 import dedupe, idempotent issue and credit notes, SQL triggers for immutability and append-only audit, corrective invoice | `tests/test_tdr_socle.py`, `tests/test_workflow.py` |
| Protected data and access, test accounts | Login, hashed passwords, HttpOnly session, three roles enforced server-side, refused accesses logged | `backend/main.py`, `tests/test_api.py` |

## Screenshots

| Extraction review: every field shows its source line | Delivery note check: 4 invoiced, 3 delivered → blocked |
|---|---|
| ![Extraction review](docs/captures/02_extraction.png) | ![Delivery note mismatch](docs/captures/03_facture_livraison.png) |
| **Issued invoice: WhatsApp (simulated), fictitious mobile money ref, credit note** | **Targeted AI on a WhatsApp order the rules cannot read** |
| ![Issued invoice with credit note](docs/captures/05_facture_emise_avoir.png) | ![AI-assisted extraction](docs/captures/08_extraction_ia.png) |

## Architecture

```mermaid
flowchart TB
    subgraph L1["Browser"]
        UI["React 18 UI · role-aware screens<br/>login · documents · review · invoices · anomalies · reminders · audit"]
    end
    subgraph L2["API · FastAPI on 127.0.0.1:8000 · works offline"]
        API["HttpOnly session + role checks<br/>author of every action = session user"]
    end
    subgraph L3["Business engine · Python"]
        SVC["Invoice service<br/>lifecycle · versions · idempotency"]
        EXT["Extraction<br/>deterministic rules"]
        LLM["Local LLM<br/>qwen2.5:3b via Ollama"]
        GRD["Guard<br/>keeps only values written in the PDF"]
        VAL["Controls<br/>critical · major · minor"]
        CALC["Decimal engine<br/>discount before VAT · FCFA rounding"]
        PDF["PDF output<br/>DRAFT watermark"]
    end
    subgraph L4["Storage"]
        DB[("SQLite WAL · single file<br/>immutability + append-only audit triggers")]
    end
    UI -- "REST /api" --> API --> SVC
    SVC --> EXT
    EXT -. "only when rules miss fields" .-> LLM --> GRD --> EXT
    SVC --> VAL --> CALC
    SVC --> PDF
    SVC --> DB
```

| Layer | Technology (tested versions) |
|---|---|
| Interface | React 18.3, Vite 5.4, Tailwind 3.4, TypeScript 5.6 (mock-up started with Bolt, then connected to the API) |
| API | FastAPI 0.165, Uvicorn 0.54, Pydantic 2.14, Python 3.14 |
| Storage | SQLite 3.50 (single file, WAL, `BEGIN IMMEDIATE` transactions, triggers) |
| Documents | PyMuPDF 1.28 (text), ReportLab 5.1 (PDF output) |
| AI (optional) | Ollama 0.40 + `qwen2.5:3b` (Q4_K_M), CPU only, temperature 0 |

## End-to-end journey

✋ marks the steps where a human decides.

```mermaid
flowchart TD
    A["Supplier quote or invoice (PDF)"] --> B{"Same file already imported?<br/>SHA-256"}
    B -- yes --> B1["Existing file reused<br/>no duplicate"]
    B -- no --> C["Text extraction<br/>PyMuPDF"]
    C --> D["Field extraction<br/>rules + targeted AI"]
    D --> E["Confidence per field<br/>valid · to check · inconsistent<br/>+ source line and page"]
    E --> F["✋ Review next to the PDF<br/>data-entry role"]
    F --> G["Draft invoice PROV-00012"]
    G --> H["✋ Delivery note<br/>ordered vs delivered"]
    H --> I{"Blocking anomaly<br/>or stale version?"}
    I -- yes --> J["Approval refused<br/>and logged"]
    J --> F
    I -- no --> K["✋ Approval<br/>approver role"]
    K --> L["Simulated issue · email / SMS / WhatsApp<br/>final number FAC-2026-00005 assigned once"]
    L --> M["✋ Credit note AV-2026-00001<br/>then corrective invoice if needed"]
    L --> N["Simulated payment<br/>transfer · cash · cheque · mobile money"]
    L --> O["✋ Graduated reminders<br/>D+1 · D+15 · D+30"]
```

## Invoice lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft: manual entry or corrective invoice
    [*] --> PendingApproval: created from a document
    Draft --> PendingApproval: saved
    PendingApproval --> PendingApproval: edit creates a new version
    PendingApproval --> Approved: approver, no blocking anomaly, current version
    Approved --> PendingApproval: any edit cancels the approval
    PendingApproval --> Rejected: approver
    Approved --> Issued: final number assigned once
    Issued --> Issued: replay ignored, same number
    Issued --> CreditNote: the only way to correct it
    CreditNote --> Draft: corrective invoice if needed
    Issued --> Paid: simulated payment
    Rejected --> [*]
    Paid --> [*]
```

An issued invoice can be neither modified nor deleted: SQL triggers refuse it even if the code tried.

## Targeted AI under a guard

The model is called **only when the rules could not read the document** (unknown layout, WhatsApp message, two-column
header…), and it may only fill **the fields the rules missed**. The code then checks every proposal against the PDF.

```mermaid
flowchart TD
    A["PDF text"] --> B["Deterministic rules"]
    B --> C{"Lines and key fields<br/>all found?"}
    C -- yes --> Z["Done in about 5 ms<br/>no AI call"]
    C -- no --> D{"Local model<br/>available?"}
    D -- no --> Y["Rules output kept<br/>missing fields flagged"]
    D -- yes --> E["qwen2.5:3b proposes a JSON<br/>offline · temperature 0"]
    E --> F{"Is the value written<br/>in the document?"}
    F -- "yes: dates and numbers exact,<br/>in the item line" --> G["Kept and marked TO CHECK<br/>with its source line"]
    F -- "no, or not a real payment term" --> H["Rejected<br/>reason shown to the user"]
    G --> I["Fills only the missing fields"]
    I --> J["✋ Human confirms<br/>then the same controls apply"]
```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/figures/ai_accuracy_dark.svg">
    <img alt="Correct fields on a held-out test set of 144 fields: rules only 68 and 68, model alone 126 and 114, hybrid 132 and 124; invented values kept: 0, 6 and 0 per run" src="docs/figures/ai_accuracy_light.svg" width="880">
  </picture>
</p>

| Held-out test set (9 documents, 144 fields), two runs | Correct fields | Invented values kept | Errors shown as "valid" |
|---|---|---|---|
| Rules only | 68 · 68 | 0 · 0 | 0 · 0 |
| Model alone (raw output) | 126 · 114 | 6 · 6 | — |
| **Hybrid (what the app runs)** | **132 · 124** | **0 · 0** | **0 · 0** |

Honest reading: the documents and their ground truth were written by the team (no real invoices yet); the model's
answers vary between runs despite temperature 0; two guard defects on payment terms were **found on the test set,
fixed and declared** in the AI fact sheet. Model answers are stored, so results can be replayed exactly without Ollama:
`python -m scripts.evaluate_ia --rejouer docs/resultats_ia.json`.

## Concurrency, idempotency and audit

```mermaid
sequenceDiagram
    autonumber
    actor K as Koffi (data entry)
    actor A as Awa (approver)
    participant S as Server
    participant DB as SQLite
    K->>S: Edit PROV-00012 while viewing version 2
    S->>DB: BEGIN IMMEDIATE, save version 3, audit entry
    A->>S: Approve PROV-00012 while viewing version 2
    S-->>A: 409 refused, modified in the meantime (logged as failure)
    A->>S: Approve version 3
    S->>DB: re-run all controls, approve, version 4
    A->>S: Issue via WhatsApp (version 4)
    S->>DB: assign FAC-2026-00005 once, lock the invoice
    A->>S: Issue again (double click or network replay)
    S-->>A: same FAC-2026-00005, replay ignored, nothing sent twice
```

Tested with truly simultaneous threads: one approval or rejection wins, the other is refused; four simultaneous
issue calls produce one number.

## Controls and anomaly severities

| Severity | Examples | Effect |
|---|---|---|
| **Critical** | missing client, date, quantity, price or lines; invalid discount; duplicate source number from the same supplier | Blocks approval; cannot be accepted, only fixed |
| **Major** | unknown client or supplier; price outside catalogue tolerance (±10 %); VAT different from the catalogue; discount above 15 %; printed total ≠ recomputed total; missing or inconsistent due date (vs payment terms); **invoiced ≠ delivered quantity**, item not delivered, different client on the delivery note | Blocks until an approver accepts (justified) or rejects (false alarm) it, or the data is fixed |
| **Minor** | product not in catalogue; delivered but not invoiced; no MECeF tax code detected | Information; accepted at issue time in the name of the issuer |

Controls re-run on every creation, edit, approval and issue, and whenever reference data changes.

## Roles and test accounts

All accounts and data are **fictitious** (created on first launch from `data/seed.json`).

| Login | Test password | Person (fictitious) | Role | Can |
|---|---|---|---|---|
| `awa` | `awa-bwai2026` | Awa Traoré | approver | everything: approve, reject, issue, credit notes, corrective invoices, reminders, reference data, accept an anomaly |
| `koffi` | `koffi-bwai2026` | Koffi Mensah | data entry | import, correct, create and edit invoices, attach a delivery note, record a payment |
| `afi` | `afi-bwai2026` | Afi Houngbo | read only | browse invoices, documents and the audit log |

Passwords are stored hashed (PBKDF2-SHA256, random salt); the session is an HttpOnly, SameSite=Strict cookie (8 h);
5 failed logins lock an identifier for 5 minutes; the author written to the audit log is always the session user.
Optional **four-eyes rule**: `NOVA_QUATRE_YEUX=1` forbids approving an invoice you entered yourself.

## Quick start

Requirements: **Python 3.14** (tested; exact library versions in `requirements.txt`). The compiled interface is
included, so **Node.js is only needed to modify the UI**. Optional: [Ollama](https://ollama.com) with `qwen2.5:3b`.

```powershell
python -m pip install -r requirements.txt
ollama pull qwen2.5:3b      # optional (1.9 GB): AI for unknown layouts
.\lancer.ps1                # Windows   ·   macOS/Linux: sh lancer.sh
```

Open **http://127.0.0.1:8000** and sign in with a test account. Reset the demo: stop the server (Ctrl+C), run
`.\reinitialiser.ps1` (deletes `var\`; the fictitious data set is reloaded and numbering restarts).

| Variable | Default | Purpose |
|---|---|---|
| `NOVA_EXTRACTION` | `hybride` | `regles` (rules only), `hybride` (rules, then local model for what is missing), `ollama` (model only) |
| `NOVA_OLLAMA_MODEL` / `NOVA_OLLAMA_URL` | `qwen2.5:3b` / `http://127.0.0.1:11434` | local model and its address |
| `NOVA_DB`, `NOVA_UPLOADS`, `NOVA_SEED` | `var/nova.db`, `var/uploads`, `data/seed.json` | storage and demo data |
| `NOVA_QUATRE_YEUX` | `0` | `1` enables the four-eyes rule |

Demo documents (`data/demo_pdfs/`): `1_…` clean invoice · `2_…` invoice with five deliberate errors and a 5 % discount ·
`2b_…` its delivery note (3 of 4 desks delivered) · `3_…` quote with an unknown client and a missing quantity.
`data/corpus_ia/test/` holds nine documents in other layouts for the AI.

## Tests and measurements

```powershell
python -m pytest -q                  # 81 tests: calculations, test plan T01–T12, mandatory scope, roles, HTTP API, AI guard
python -m scripts.test_interface     # the full demo journey replayed by clicking the real UI (headless Edge, 17 steps)
python -m scripts.evaluate           # business results -> docs/RESULTATS_EVALUATION.md
python -m scripts.evaluate_ia        # AI results with Ollama (~7 min) -> docs/RESULTATS_IA.md
python -m scripts.evaluate_ia --rejouer docs/resultats_ia.json   # same AI results without Ollama
python -m scripts.make_figures       # README figures from the measured results
python -m scripts.build_report       # French jury report -> docs/RAPPORT.pdf
cd Interface; npm run typecheck; npm run lint; npm run build
```

| Business results (rules, fictitious corpus) | Result |
|---|---|
| Fields read correctly on the target layout | **40 / 40** (discount included) |
| Expected anomalies detected (incl. delivered ≠ invoiced) | **10 / 10**, no false alarm |
| Correct blocking decisions | **4 / 4** |
| Processing time (import + extraction + controls + invoice) | **4–5 ms** median per document |

The manual baseline (typing the same documents by hand) is not measured yet: no time saving is claimed.

## Known limitations
- Rules read one documented layout; elsewhere the local model helps, at ~28 s per document on CPU, with run-to-run variation. No real invoices tested yet.
- Scanned PDFs (OCR) are wired in but not installed or evaluated. French documents only.
- 18 % VAT and the MECeF requirement are parameters to confirm with the Beninese tax code.
- Credit notes credit line quantities, not free amounts. Demo accounts: no password change, no HTTPS (local run).
- `qwen2.5:3b` is under the Qwen Research License (non-commercial): switch to Qwen2.5-1.5B or 7B (Apache-2.0) and re-evaluate for commercial use.

## Licenses
Prototype code: MIT (`LICENSE`). Dependencies: FastAPI, Starlette, Uvicorn, Pydantic, React, Vite, Tailwind (MIT/BSD/Apache);
**PyMuPDF is AGPL-3.0** (or commercial license); ReportLab BSD; SQLite public domain. Model: Qwen Research License.
Full list: annex B of the jury report. The UI mock-up was started with Bolt (pre-existing component, declared).

## Repository layout
```
backend/            FastAPI app (routes, sessions, roles)
src/                business engine: service, extraction + AI guard, controls, Decimal calculations, PDFs, reminders
tests/              81 pytest tests
scripts/            demo PDFs, AI corpus, evaluations, UI test, figures, report build
Interface/          React UI (compiled build in Interface/dist)
data/               fictitious seed (Benin), demo PDFs, AI corpus (dev / test + ground truth)
docs/               jury report (FR), AI fact sheet, demo video script, jury Q&A, results, architecture, figures, screenshots
```

Hackathon deliverables (French): [jury report](docs/RAPPORT.pdf) · [demo video script](docs/DEMO_SCRIPT.md) ·
[jury Q&A](docs/QUESTIONS_JURY.md) · [AI results](docs/RESULTATS_IA.md) · [business results](docs/RESULTATS_EVALUATION.md) ·
[terms of reference](TDR_Hackathon_BWAI2026.pdf).
