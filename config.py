from __future__ import annotations
import os
from dotenv import load_dotenv

REQUIRED_VARS = [
    "AZURE_DOCINTEL_ENDPOINT",
    "AZURE_DOCINTEL_KEY",
    "AZURE_TRAIN_CONTAINER_URL",
    "AZURE_RESULT_CONTAINER_SAS_URL",
    "CLASSIFIER_ID"
]

class Settings:
    def __init__(self) -> None:
        load_dotenv()
        self.dry_run_flag = os.getenv("DRY_RUN", "false").lower() == "true"
        missing = [v for v in REQUIRED_VARS if not os.getenv(v)]
        if missing and not self.dry_run_flag:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

        # Use placeholders when dry-run to allow script to execute discovery logic safely
        self.endpoint = (os.getenv("AZURE_DOCINTEL_ENDPOINT") or "https://placeholder.cognitiveservices.azure.com").rstrip('/')
        self.key = os.getenv("AZURE_DOCINTEL_KEY") or "PLACEHOLDER_KEY"
        self.train_container_url = (os.getenv("AZURE_TRAIN_CONTAINER_URL") or "https://placeholder.blob.core.windows.net/container").rstrip('/')
        self.result_container_sas_url = os.getenv("AZURE_RESULT_CONTAINER_SAS_URL") or "https://placeholder.blob.core.windows.net/container?sig=placeholder"
        self.classifier_id = os.getenv("CLASSIFIER_ID") or "dry_run_classifier"
        self.pages = os.getenv("PAGES", "1-5")
        self.locale = os.getenv("LOCALE", "en-US")
        self.string_index_type = os.getenv("STRING_INDEX_TYPE", "textElements")
        self.api_version = os.getenv("DOCINTEL_API_VERSION", "2024-11-30")

settings = Settings()
