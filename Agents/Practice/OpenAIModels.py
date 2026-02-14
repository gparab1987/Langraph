import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Fetch the list of models
models = client.models.list()

# Print just the model IDs
for model in models:
    print(model.id)