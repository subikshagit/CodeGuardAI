"""Persistent basic settings. Credentials remain in server configuration."""
import json
from contextlib import closing
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.dependencies import require_admin
from app.storage import db


class SystemSettings(BaseModel):
    ai_provider: Literal["groq", "gemini"] = "groq"
    groq_model: str = Field(min_length=1, max_length=150, pattern=r"^\S+$")
    gemini_model: str = Field(min_length=1, max_length=150, pattern=r"^\S+$")
    ai_enabled: bool = True
    max_code_chars: int = Field(ge=100, le=100000)
    allow_registration: bool = True


def read_settings() -> SystemSettings:
    with closing(db()) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS system_settings (id INTEGER PRIMARY KEY CHECK(id = 1), value TEXT NOT NULL)")
        row = conn.execute("SELECT value FROM system_settings WHERE id = 1").fetchone()
    if row:
        return SystemSettings.model_validate_json(row["value"])
    return SystemSettings(
        ai_provider=settings.llm_provider if settings.llm_provider in {"groq", "gemini"} else "groq",
        groq_model=settings.groq_model, gemini_model=settings.gemini_model,
        ai_enabled=settings.llm_enabled,
        max_code_chars=max(100, min(settings.max_code_chars, 100000)),
    )


def provider_config(provider: str, config: SystemSettings):
    return {
        "api_key": getattr(settings, f"{provider}_api_key"),
        "base_url": getattr(settings, f"{provider}_base_url").rstrip("/"),
        "model": getattr(config, f"{provider}_model"),
    }


router = APIRouter(prefix="/api/admin/settings", tags=["Settings"], dependencies=[Depends(require_admin)])


@router.get("")
def get_settings():
    return read_settings()


@router.put("")
def save_settings(config: SystemSettings):
    read_settings()  # Ensure the table exists on upgrades.
    with closing(db()) as conn, conn:
        conn.execute("INSERT INTO system_settings (id, value) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET value=excluded.value", (json.dumps(config.model_dump()),))
    return config


@router.get("/models/{provider}")
async def list_models(provider: Literal["groq", "gemini"]):
    config = provider_config(provider, read_settings())
    fallback = {"models": [config["model"]], "message": "Enter a model ID or configure the provider API key to load available models."}
    if not config["api_key"]:
        return fallback
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(config["base_url"] + "/models", headers={"Authorization": f"Bearer {config['api_key']}"})
            response.raise_for_status()
            models = sorted({item["id"] for item in response.json().get("data", []) if isinstance(item, dict) and isinstance(item.get("id"), str)})
        return {"models": models or [config["model"]], "message": "Choose a chat model, then test the connection."}
    except (httpx.HTTPError, ValueError, TypeError):
        return {**fallback, "message": "Could not load the model list. You can enter a model ID and test it."}


@router.post("/test")
async def test_connection(config: SystemSettings):
    provider = provider_config(config.ai_provider, config)
    if not provider["api_key"]:
        raise HTTPException(400, "API key is not configured for this provider on the server.")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(provider["base_url"] + "/chat/completions", headers={"Authorization": f"Bearer {provider['api_key']}"}, json={"model": provider["model"], "messages": [{"role": "user", "content": "Reply with OK."}], "max_tokens": 16})
            response.raise_for_status()
            if not response.json().get("choices"):
                raise HTTPException(502, "Provider returned an unexpected response.")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(400, f"Provider returned HTTP {exc.response.status_code}. Check the model, API key, and quota.") from None
    except (httpx.RequestError, ValueError):
        raise HTTPException(502, "Could not reach the AI provider or read its response. Try again.") from None
    return {"message": f"Connected successfully to {config.ai_provider} using {provider['model']}."}
