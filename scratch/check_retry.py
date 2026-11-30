from google import genai
from google.genai import types

try:
    options = types.HttpOptions(
        timeout=60,
        retry_options=types.RetryOptions(max_attempts=1)
    )
    print(f"Options: {options}")
except Exception as e:
    print(f"Error: {e}")
