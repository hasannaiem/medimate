# 🩺 MediMate — the health assistant that remembers you

**Track: MemoryAgent** · Global AI Hackathon Series with Qwen Cloud

Half the world leaves the doctor's office holding a piece of paper they can't read.
Handwritten prescriptions, cryptic lab abbreviations, drug names in a foreign language —
and no one to ask. In Bangladesh, where I live, this is daily reality for millions.

MediMate turns a photo of any prescription or lab report into a plain-language
explanation — in English or বাংলা — **and it never forgets your history**. Upload a
prescription in March, and in July it warns you that your new medication interacts
with the one you're still taking.

## What it does

1. **📄 Reads any medical document** — snap a photo of a prescription or lab report;
   Qwen's multimodal model (`qwen3.7-plus`) extracts medications, dosages, diagnoses,
   and lab values — including handwriting.
2. **🗣️ Explains in plain language** — 8th-grade reading level, English or Bangla,
   with specific questions to ask your doctor.
3. **⚠️ Cross-session interaction warnings** — every new medication is screened against
   your *entire remembered medication history*, not just today's paper.
4. **🧠 Persistent tiered memory** — the agent learns you across sessions and shows you
   exactly what it remembers (full transparency panel in the UI).

## Memory architecture (the MemoryAgent core)

MediMate implements a three-tier memory system modeled on cognitive architecture:

| Tier | Holds | Write path | Read path |
|---|---|---|---|
| **Episodic** | Events: uploaded reports, notable exchanges | Auto-summarized on every document upload | Embedded with `text-embedding-v4`, retrieved by cosine similarity per query |
| **Semantic** | Durable patient facts: conditions, allergies, family history | LLM **reflection step** distills facts from every conversation | Always loaded into context |
| **Procedural** | Preferences: language, detail level, style | Same reflection step | Always loaded into context |

Plus a **structured medication table** — because drug-interaction checking needs exact
rows (name, dose, first_seen), not fuzzy recall. This hybrid of vector memory +
structured memory is what makes the cross-session interaction warning reliable.

The reflection step runs after every chat turn: a second Qwen call decides what is
worth remembering forever versus what is chit-chat. Memory is never a transcript dump.

## Architecture

```mermaid
flowchart LR
    U[Patient<br/>web UI] -->|photo / chat| API[FastAPI on<br/>Alibaba Cloud<br/>Function Compute]
    API -->|vision extraction| QV[qwen3.7-plus<br/>multimodal]
    API -->|explain / chat / reflect| QC[qwen3.7-plus<br/>chat]
    API -->|embed memories| QE[text-embedding-v4]
    API --> MEM[(Tiered Memory<br/>SQLite on NAS<br/>episodic · semantic · procedural<br/>+ medication table)]
    MEM -->|recall bundle| API
    subgraph Qwen Cloud
        QV
        QC
        QE
    end
    subgraph Alibaba Cloud
        API
        MEM
    end
```

**Request flow (document upload):** image → multimodal extraction → interaction check
(new meds × remembered meds × known conditions) → personalized explanation (grounded in
recalled history) → memory writes (episodic record + medication upsert).

**Request flow (chat):** query → embed → recall bundle (top-k episodic + all semantic +
all procedural) → grounded reply → reflection → new memories persisted.

## Stack

- **Models:** `qwen3.7-plus` (vision + chat), `text-embedding-v4` (memory retrieval) — via Qwen Cloud OpenAI-compatible API
- **Backend:** Python / FastAPI, single container
- **Memory:** SQLite on Alibaba Cloud NAS (persists across serverless cold starts)
- **Deployment:** Alibaba Cloud Function Compute 3.0 (see [`deploy/s.yaml`](deploy/s.yaml)) with image on Alibaba Cloud Container Registry

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env        # add your DASHSCOPE_API_KEY
uvicorn app.main:app --port 9000
```

Open http://localhost:9000 — upload a prescription photo, then come back "tomorrow"
and ask about it. Deployment guide: [deploy/README.md](deploy/README.md).

## Safety

MediMate explains — it never diagnoses and never advises changing medication.
Every interaction warning routes the user to their doctor or pharmacist. A permanent
disclaimer is shown in the UI and returned by every API response.

## License

MIT — see [LICENSE](LICENSE).
