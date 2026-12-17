import os
from typing import Literal

from mistralai.vibe.harness.runtime.completion import CompletionConfigBase, CompletionProvider
from mistralai.vibe.harness.runtime.completion.providers.openai import OpenAICompletionProvider

from omni import config


class OllamaConfig(CompletionConfigBase):
    type: Literal["omni_ollama"] = "omni_ollama"
    model: str = config.MODEL
    base_url: str = config.OLLAMA_BASE_URL

    def build_provider(self) -> CompletionProvider:
        return OpenAICompletionProvider(
            api_key=os.environ.get("OLLAMA_API_KEY", "ollama"),
            model=self.model,
            base_url=self.base_url,
        )
