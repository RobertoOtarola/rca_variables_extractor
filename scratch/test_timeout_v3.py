from google import genai
from google.genai import types
import time
import os

api_key = os.getenv("GEMINI_API_KEY")
start = time.time()
try:
    # Set timeout to 10000. If it's ms, it's 10s.
    client = genai.Client(api_key=api_key, http_options={"timeout": 10000})
    print("Testing timeout of 10000...")
    for model in client.models.list():
        print(model.name)
        break
except Exception as e:
    print(f"Caught: {e}")
    print(f"Elapsed: {time.time() - start:.2f}s")
