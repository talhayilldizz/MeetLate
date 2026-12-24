from src.schemas.model_schema import ModelCatalogItem
from src.core.config import DEFAULT_TRANSLATION_MODEL
from src.agents.agent_config import AgentConfig


class ModelCatalog:

    STT_MODELS = {
        "tiny": "Lowest resource usage",
        "base": "Lightweight speech recognition",
        "small": "Fast speech recognition",
        "medium": "Balanced speed and accuracy",
        "large-v3": "Higher accuracy and resource usage",
        "turbo": "Optimized speech recognition"
    }

    @classmethod
    def get_models(cls) -> list[ModelCatalogItem]:

        models = [
            ModelCatalogItem(
                id="translategemma-4b",
                name="TranslateGemma 4B",
                category="translation",
                provider="ollama",
                model_name=DEFAULT_TRANSLATION_MODEL,
                description="Real-time meeting translation",
                required=True
            ),
            ModelCatalogItem(
                id="qwen3-8b",
                name="Qwen3 8B",
                category="agent",
                provider="ollama",
                model_name=AgentConfig().model,
                description="Multi-agent meeting intelligence",
                required=True
            )
        ]

        for model_name, description in cls.STT_MODELS.items():

            models.append(
                ModelCatalogItem(
                    id=f"whisper-{model_name}",
                    name=f"Whisper {model_name.title()}",
                    category="stt",
                    provider="faster-whisper",
                    model_name=model_name,
                    description=description,
                    selectable=True
                )
            )

        models.extend([
            ModelCatalogItem(
                id="piper-tr",
                name="Piper Turkish",
                category="tts",
                provider="piper",
                model_name="tr_TR-dfki-medium",
                description="Turkish voice synthesis",
                language="tr",
                required=True
            ),
            ModelCatalogItem(
                id="piper-en",
                name="Piper English",
                category="tts",
                provider="piper",
                model_name="en_US-lessac-medium",
                description="English voice synthesis",
                language="en",
                required=True
            )
        ])

        return models

    @classmethod
    def get_model(
        cls,
        model_id: str
    ) -> ModelCatalogItem:

        for model in cls.get_models():
            if model.id == model_id:
                return model

        raise ValueError(
            f"Unsupported model: {model_id}"
        )