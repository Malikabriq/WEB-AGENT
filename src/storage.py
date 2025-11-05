import json
import os

def save_docs(docs, json_path, append=True):
    data = []
    if append and os.path.exists(json_path):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except:
            pass

    for d in docs:
        data.append({"page_content": d.page_content, "metadata": d.metadata})

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return len(data)

def load_docs(json_path):
    if not os.path.exists(json_path):
        return []
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)