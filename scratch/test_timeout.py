from google import genai
from google.genai import types
import time
import os

api_key = os.getenv("GEMINI_API_KEY")
start = time.time()
try:
    client = genai.Client(api_key=api_key, http_options={"timeout": 1})
    print("Testing timeout of 1s...")
    for model in client.models.list():
        print(model.name)
except Exception as e:
    print(f"Caught: {e}")
    print(f"Elapsed: {time.time() - start:.2f}s")
