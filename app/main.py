"""MediMate — health-literacy agent with persistent memory on Qwen Cloud.

Endpoints:
  POST /api/report        — upload prescription/lab report image → extraction + explanation + interaction warnings
  POST /api/chat          — converse; agent recalls patient history, then reflects new facts into memory
  GET  /api/memory/{user} — everything the agent remembers (transparency view)
  GET  /                  — web UI
"""

import json
import os

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import prompts, qwen
from .memory import MemoryStore, render_memories

app = FastAPI(title="MediMate")
store = MemoryStore(os.getenv("MEDIMATE_DB", "medimate.db"))

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

DISCLAIMER = (
    "MediMate explains medical documents — it is not a doctor. "
    "Always confirm with your physician or pharmacist before acting."
)


class ChatRequest(BaseModel):
    user_id: str
    message: str
    language: str = "English"


@app.post("/api/report")
async def upload_report(
    user_id: str = Form(...),
    language: str = Form("English"),
    file: UploadFile = File(...),
):
    image = await file.read()
    extraction = qwen.extract_from_image(
        image, file.content_type or "image/jpeg", prompts.EXTRACT_DOCUMENT
    )

    existing_meds = store.medications(user_id)
    recall = store.recall(user_id, json.dumps(extraction.get("diagnoses", [])) or "medical history")

    # Interaction check BEFORE the new meds enter the store, so new-vs-existing is clean.
    warnings = []
    new_meds = extraction.get("medications") or []
    if new_meds and existing_meds:
        conditions = [m.content for m in recall["semantic"]]
        check = qwen.chat_json([{
            "role": "user",
            "content": prompts.INTERACTION_CHECK.format(
                new_meds=json.dumps(new_meds),
                existing_meds=json.dumps(existing_meds),
                conditions=json.dumps(conditions),
            ),
        }])
        warnings = check.get("warnings", [])

    explanation = qwen.chat([{
        "role": "user",
        "content": prompts.EXPLAIN_DOCUMENT.format(
            extraction=json.dumps(extraction, indent=2),
            memories=render_memories(recall),
            medications=json.dumps(existing_meds, indent=2),
            language=language,
        ),
    }])

    # Persist: episodic record of the document + structured medication rows.
    source = f"{extraction.get('doc_type', 'document')} dated {extraction.get('date') or 'unknown'}"
    summary_bits = []
    if extraction.get("diagnoses"):
        summary_bits.append("diagnoses: " + ", ".join(extraction["diagnoses"]))
    if new_meds:
        summary_bits.append("prescribed: " + ", ".join(m.get("name", "?") for m in new_meds))
    abnormal = [v for v in extraction.get("lab_values") or [] if v.get("flag") in ("high", "low")]
    if abnormal:
        summary_bits.append("abnormal labs: " + ", ".join(f"{v['test']} {v['flag']}" for v in abnormal))
    store.remember(user_id, "episodic", f"Uploaded {source}. " + "; ".join(summary_bits), source)
    for med in new_meds:
        if med.get("name"):
            store.upsert_medication(user_id, med["name"], med.get("dosage"), med.get("frequency"), source)

    return {
        "extraction": extraction,
        "explanation": explanation,
        "warnings": warnings,
        "disclaimer": DISCLAIMER,
    }


@app.post("/api/chat")
async def chat(req: ChatRequest):
    recall = store.recall(req.user_id, req.message)
    meds = store.medications(req.user_id)

    reply = qwen.chat([
        {"role": "system", "content": prompts.CHAT_SYSTEM.format(
            language=req.language,
            memories=render_memories(recall),
            medications=json.dumps(meds, indent=2),
        )},
        {"role": "user", "content": req.message},
    ])

    # Reflection: distill durable facts from this exchange into memory.
    stored_facts = []
    try:
        reflection = qwen.chat_json([{
            "role": "user",
            "content": prompts.REFLECT.format(user_message=req.message, assistant_reply=reply),
        }])
        for fact in reflection.get("facts", []):
            if fact.get("type") in ("semantic", "procedural") and fact.get("content"):
                store.remember(req.user_id, fact["type"], fact["content"], "chat reflection")
                stored_facts.append(fact)
    except ValueError:
        pass  # reflection is best-effort; never fail the user's reply over it

    return {
        "reply": reply,
        "memories_used": [
            {"tier": m.tier, "content": m.content, "score": m.score}
            for tier in ("episodic", "semantic", "procedural")
            for m in recall[tier]
        ],
        "new_memories": stored_facts,
        "disclaimer": DISCLAIMER,
    }


@app.get("/api/memory/{user_id}")
async def memory_dump(user_id: str):
    return store.dump(user_id)


@app.get("/")
async def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
