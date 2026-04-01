import httpx
import json

payload = {"task": "delete AutoCAD 2013 64-BIT directory"}

try:
    with httpx.Client() as client:
        # stream the SSE response
        with client.stream("POST", "http://localhost:8000/api/task", json=payload, timeout=60) as response:
            for line in response.iter_lines():
                if line:
                    print(line)
except Exception as e:
    print("Error:", e)
