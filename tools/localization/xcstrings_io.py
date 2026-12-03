"""Read/write .xcstrings exactly the way Xcode formats them (so a scripted
edit produces a minimal diff)."""
import json
import re


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def dumps(data):
    text = json.dumps(data, indent=2, ensure_ascii=False, separators=(",", " : "))
    # Xcode writes an empty object as "{\n\n<indent>}".
    return re.sub(r'(\n( *)[^\n]*: )\{\}', lambda m: m.group(1) + "{\n\n" + m.group(2) + "}", text)


def save(path, data):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(dumps(data))
