import json
for line in open("api_out.txt"):
    if line.startswith("data: "):
        try:
            data = json.loads(line[6:])
            if data.get("type") == "error":
                print("ERROR FOUND:", data.get("error"))
        except Exception as e:
            pass
