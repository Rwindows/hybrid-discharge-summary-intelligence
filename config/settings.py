"""Central configuration using Pydantic Settings."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings


_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # OpenAI
    openai_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_max_tokens: int = 4096
    llm_temperature: float = 0.0

    # Pipeline
    pipeline_mode: str = "deterministic"  # "hybrid" | "deterministic"
    summary_mode: str = "provider"  # "provider" | "patient" | "operational"
    save_intermediates: bool = True

    # Paths
    data_path: str = str(_PROJECT_ROOT / "mtsamples.csv")
    output_dir: str = str(_PROJECT_ROOT / "outputs")
    prompts_dir: str = str(_PROJECT_ROOT / "prompts")

    # NER
    use_scispacy: bool = False

    # Loader
    target_specialties: list[str] = ["Discharge Summary"]

    model_config = {"env_file": ".env", "env_prefix": "HDSI_"}


def get_settings() -> Settings:
    return Settings()
