"""Tiered persistent memory for MediMate.

Three memory tiers, modeled on cognitive architecture:
- episodic:   things that happened (uploaded reports, notable exchanges) — retrieved by semantic similarity
- semantic:   durable patient facts (conditions, allergies, history) — always loaded
- procedural: interaction preferences (language, detail level) — always loaded

Medications get their own structured table because interaction checking
needs exact rows, not fuzzy recall.

Storage: SQLite. Embeddings: Qwen text-embedding-v4, stored as JSON,
compared with cosine similarity in-process (fine at personal-health scale).
"""

import json
import math
import sqlite3
import time
import uuid
from dataclasses import dataclass

from . import qwen

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    tier TEXT NOT NULL CHECK (tier IN ('episodic', 'semantic', 'procedural')),
    content TEXT NOT NULL,
    embedding TEXT,
    source TEXT,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_user ON memories (user_id, tier);

CREATE TABLE IF NOT EXISTS medications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    dosage TEXT,
    frequency TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    source TEXT,
    first_seen REAL NOT NULL,
    last_seen REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_meds_user ON medications (user_id, status);
"""


@dataclass
class Memory:
    id: str
    tier: str
    content: str
    source: str | None
    created_at: float
    score: float | None = None


class MemoryStore:
    def __init__(self, db_path: str):
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    # ---- writes ----

    def remember(self, user_id: str, tier: str, content: str, source: str | None = None) -> str:
        embedding = json.dumps(qwen.embed(content)) if tier == "episodic" else None
        mem_id = str(uuid.uuid4())
        self.db.execute(
            "INSERT INTO memories (id, user_id, tier, content, embedding, source, created_at) VALUES (?,?,?,?,?,?,?)",
            (mem_id, user_id, tier, content, embedding, source, time.time()),
        )
        self.db.commit()
        return mem_id

    def upsert_medication(self, user_id: str, name: str, dosage: str | None,
                          frequency: str | None, source: str | None) -> None:
        now = time.time()
        row = self.db.execute(
            "SELECT id FROM medications WHERE user_id=? AND lower(name)=lower(?)",
            (user_id, name),
        ).fetchone()
        if row:
            self.db.execute(
                "UPDATE medications SET dosage=?, frequency=?, last_seen=?, status='active' WHERE id=?",
                (dosage, frequency, now, row[0]),
            )
        else:
            self.db.execute(
                "INSERT INTO medications (id, user_id, name, dosage, frequency, status, source, first_seen, last_seen) "
                "VALUES (?,?,?,?,?,'active',?,?,?)",
                (str(uuid.uuid4()), user_id, name, dosage, frequency, source, now, now),
            )
        self.db.commit()

    # ---- reads ----

    def recall(self, user_id: str, query: str, top_k: int = 5) -> dict:
        """Full recall bundle: top-k relevant episodic + all semantic + all procedural."""
        episodic = self._search_episodic(user_id, query, top_k)
        semantic = self._all(user_id, "semantic")
        procedural = self._all(user_id, "procedural")
        return {"episodic": episodic, "semantic": semantic, "procedural": procedural}

    def medications(self, user_id: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT name, dosage, frequency, source, first_seen FROM medications "
            "WHERE user_id=? AND status='active' ORDER BY first_seen",
            (user_id,),
        ).fetchall()
        return [
            {"name": r[0], "dosage": r[1], "frequency": r[2], "source": r[3],
             "first_seen": time.strftime("%Y-%m-%d", time.localtime(r[4]))}
            for r in rows
        ]

    def dump(self, user_id: str) -> dict:
        """Everything the agent remembers — powers the 'What I know about you' demo view."""
        return {
            "medications": self.medications(user_id),
            "semantic": [m.__dict__ for m in self._all(user_id, "semantic")],
            "procedural": [m.__dict__ for m in self._all(user_id, "procedural")],
            "episodic": [m.__dict__ for m in self._all(user_id, "episodic")],
        }

    # ---- internals ----

    def _all(self, user_id: str, tier: str) -> list[Memory]:
        rows = self.db.execute(
            "SELECT id, tier, content, source, created_at FROM memories "
            "WHERE user_id=? AND tier=? ORDER BY created_at",
            (user_id, tier),
        ).fetchall()
        return [Memory(*r) for r in rows]

    def _search_episodic(self, user_id: str, query: str, top_k: int) -> list[Memory]:
        rows = self.db.execute(
            "SELECT id, tier, content, source, created_at, embedding FROM memories "
            "WHERE user_id=? AND tier='episodic' AND embedding IS NOT NULL",
            (user_id,),
        ).fetchall()
        if not rows:
            return []
        q = qwen.embed(query)
        scored = []
        for r in rows:
            mem = Memory(*r[:5])
            mem.score = _cosine(q, json.loads(r[5]))
            scored.append(mem)
        scored.sort(key=lambda m: m.score, reverse=True)
        return scored[:top_k]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0


def render_memories(bundle: dict) -> str:
    """Format a recall bundle for prompt injection."""
    lines = []
    for tier in ("semantic", "procedural", "episodic"):
        for m in bundle.get(tier, []):
            date = time.strftime("%Y-%m-%d", time.localtime(m.created_at))
            lines.append(f"- [{tier} | {date}] {m.content}")
    return "\n".join(lines) if lines else "(no prior history — first session)"
