from dotenv import load_dotenv
from google import genai
from google.genai.errors import APIError
from google.genai import types
from httpx2 import TimeoutException
from pydantic import BaseModel
import os

from src.models import Card, Deck


class GeneratedCardSchema(BaseModel):
    front: str
    back: str


class GeneratedDeckSchema(BaseModel):
    cards: list[GeneratedCardSchema]


class AIServiceError(RuntimeError):
    """Raised when the Gemini API request fails."""


class AIService:
    model_name = "gemini-4-hydrogen"
    request_timeout_ms = 60_000

    def __init__(self) -> None:
        load_dotenv()

    @staticmethod
    def configured_api_key() -> str | None:
        return os.getenv("GEMINI_API_KEY") or None

    def generate_deck(
        self, topic: str, deck_name: str, card_count: int, api_key: str
    ) -> Deck:
        if not topic.strip():
            raise ValueError("Topik tidak boleh kosong.")
        if not 5 <= card_count <= 30:
            raise ValueError("Jumlah kartu harus antara 5 dan 30.")
        if not api_key.strip():
            raise ValueError("Kunci API Gemini diperlukan.")

        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=self.request_timeout_ms),
        )
        try:
            response = client.models.generate_content(
                model=self.model_name,
                contents=(
                    f"Buat tepat {card_count} kartu belajar yang akurat dan ringkas "
                    f"tentang topik berikut: {topic.strip()}. "
                    "Seluruh pertanyaan, jawaban, dan penjelasan harus menggunakan "
                    "bahasa Indonesia yang alami. Pertahankan nama, istilah teknis, "
                    "sintaks, dan potongan kode sesuai bentuk aslinya; jelaskan "
                    "istilah penting dalam bahasa Indonesia. Setiap kartu harus "
                    "memiliki pertanyaan yang jelas di sisi depan dan jawaban "
                    "mandiri di sisi belakang."
                ),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=GeneratedDeckSchema,
                ),
            )
        except APIError as error:
            if error.code == 504:
                message = (
                    "Gemini tidak menyelesaikan permintaan sebelum batas waktu "
                    "(HTTP 504)."
                )
            else:
                message = (
                    f"Permintaan ke API Gemini gagal (HTTP {error.code}, "
                    f"status {error.status})."
                )
            raise AIServiceError(message) from error
        except TimeoutException as error:
            raise AIServiceError(
                "Permintaan ke Gemini melewati batas waktu 60 detik. "
                "Periksa koneksi internet, lalu coba lagi."
            ) from error
        if not response.text:
            raise ValueError("Gemini mengirimkan respons kosong.")
        generated = GeneratedDeckSchema.model_validate_json(response.text)
        if len(generated.cards) != card_count:
            raise ValueError(
                f"Gemini mengirimkan {len(generated.cards)} kartu, "
                f"sedangkan {card_count} kartu diminta."
            )
        if not deck_name.strip():
            raise ValueError("Nama dek tidak boleh kosong.")
        return Deck(
            name=deck_name.strip(),
            cards=[Card(front=item.front.strip(), back=item.back.strip()) for item in generated.cards],
        )
