import os
from pathlib import Path

# Base directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Model paths - can be overridden by environment variables
ASSESSMENT_MODEL_PATH = os.getenv(
    "ASSESSMENT_MODEL_PATH",
    str(BASE_DIR / "models" / "assessment_model_local_1003.joblib"),
)


FEATURE_CONFIG_PATH = os.getenv(
    "FEATURE_CONFIG_PATH", str(BASE_DIR / "configs" / "generation_config.json")
)
