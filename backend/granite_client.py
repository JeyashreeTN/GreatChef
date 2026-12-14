
import os
from pathlib import Path

from dotenv import load_dotenv
from ibm_watsonx_ai import APIClient, Credentials
from ibm_watsonx_ai.foundation_models import ModelInference

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def create_granite_model():
    credentials = Credentials(
        url=os.environ["WATSONX_URL"],
        api_key=os.environ["WATSONX_API_KEY"]
    )

    client = APIClient(
        credentials=credentials,
        project_id=os.environ["WATSONX_PROJECT_ID"]
    )

    model = ModelInference(
        api_client=client,
        model_id="ibm/granite-4-h-small"
    )

    return model
