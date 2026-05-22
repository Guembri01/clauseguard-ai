"""Whisper Large v3 via DeepInfra — voice attorney clause-review intake."""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

import openai

from app.config import get_settings


class WhisperService:
    def __init__(self) -> None:
        settings = get_settings()
        env_mock = os.environ.get("MOCK_WHISPER", "").lower() in {"1", "true", "yes"}
        self.mock_mode = env_mock

        if self.mock_mode:
            self.client: Optional[openai.AsyncOpenAI] = None
            self.model = "mock-whisper"
            self.provider = "mock"
        elif getattr(settings, "DEEPINFRA_API_KEY", ""):
            self.client = openai.AsyncOpenAI(
                api_key=settings.DEEPINFRA_API_KEY,
                base_url="https://api.deepinfra.com/v1/openai",
            )
            self.model = "openai/whisper-large-v3"
            self.provider = "deepinfra"
        elif getattr(settings, "OPENAI_API_KEY", ""):
            self.client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            self.model = "whisper-1"
            self.provider = "openai"
        else:
            self.client = None
            self.model = "mock-whisper"
            self.provider = "mock"
            self.mock_mode = True

    async def transcribe_audio(self, audio_file_path: str, language: str = "en") -> Dict[str, Any]:
        if self.mock_mode or self.client is None:
            return _mock_transcript(audio_file_path)
        try:
            with open(audio_file_path, "rb") as f:
                resp = await self.client.audio.transcriptions.create(
                    model=self.model, file=f, language=language, temperature=0.0,
                )
        except FileNotFoundError:
            return {"error": f"Audio file not found: {audio_file_path}"}
        except Exception as e:
            return {"error": f"Transcription failed ({self.provider}): {e}"}
        return {
            "transcript": getattr(resp, "text", "") or "",
            "language": language,
            "status": "completed",
            "provider": self.provider,
            "model": self.model,
        }


def _mock_transcript(audio_file_path: str) -> Dict[str, Any]:
    name = os.path.basename(audio_file_path) or "review.wav"
    transcript = (
        "Reviewing the master services agreement with Acme Corp. The limitation of "
        "liability cap is $50,000 — way below our $1 million standard. The "
        "indemnification clause is one-sided, only the vendor is indemnified. "
        "Governing law is New York but we have a Delaware exclusive jurisdiction "
        "clause too — that's a conflict. There's no force majeure clause at all. "
        "The data protection clause is ambiguous on cross-border transfers. "
        "Recommend not signing without revisions to LoL and indemnification."
    )
    return {
        "transcript": transcript,
        "language": "en",
        "status": "completed",
        "provider": "mock",
        "model": "mock-whisper",
        "source_file": name,
    }
