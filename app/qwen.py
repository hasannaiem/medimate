"""Qwen Cloud client wrappers — vision extraction, chat, embeddings.

All calls go through the OpenAI-compatible endpoint on Qwen Cloud
(DashScope international). One model family, three capabilities.
"""

import base64
import json
import os
import re

from openai import OpenAI

BASE_URL = os.getenv("QWEN_BASE_URL", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1")
CHAT_MODEL = os.getenv("QWEN_CHAT_MODEL", "qwen3.7-plus")
VISION_MODEL = os.getenv("QWEN_VISION_MODEL", "qwen3.7-plus")
EMBED_MODEL = os.getenv("QWEN_EMBED_MODEL", "text-embedding-v4")

_client: OpenAI | None = None


def client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.environ["DASHSCOPE_API_KEY"], base_url=BASE_URL)
    return _client


def chat(messages: list[dict], temperature: float = 0.4) -> str:
    resp = client().chat.completions.create(
        model=CHAT_MODEL, messages=messages, temperature=temperature
    )
    return resp.choices[0].message.content or ""


def chat_json(messages: list[dict]) -> dict:
    """Chat call that must return a JSON object. Strips code fences if present."""
    raw = chat(messages, temperature=0.1)
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError(f"Model returned no JSON object: {raw[:200]}")
    return json.loads(match.group(0))


def extract_from_image(image_bytes: bytes, mime: str, instruction: str) -> dict:
    """Send a medical document image to the multimodal model, get structured JSON back."""
    data_url = f"data:{mime};base64,{base64.b64encode(image_bytes).decode()}"
    resp = client().chat.completions.create(
        model=VISION_MODEL,
        temperature=0.1,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": instruction},
                ],
            }
        ],
    )
    raw = resp.choices[0].message.content or ""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError(f"Vision model returned no JSON: {raw[:200]}")
    return json.loads(match.group(0))


def embed(text: str) -> list[float]:
    resp = client().embeddings.create(model=EMBED_MODEL, input=text)
    return resp.data[0].embedding
