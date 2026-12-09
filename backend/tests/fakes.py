import hashlib
import math

from app.matching.text import normalize_description


class HashEmbedder:
    """Embeddings falsos y deterministas: bolsa de palabras con hashing."""

    dimensions = 1536

    def embed(self, texts):
        out = []
        for text in texts:
            v = [0.0] * self.dimensions
            for word in normalize_description(text).split():
                h = int(hashlib.md5(word.encode()).hexdigest(), 16)
                v[h % self.dimensions] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out


class KeywordChooserLLM:
    """Elige el primer candidato que comparte una palabra con el ingrediente."""

    def __init__(self):
        self.calls = 0

    def generate_structured(self, *, system, user, schema):
        self.calls += 1
        choices = []
        current = None
        for line in user.splitlines():
            if line.startswith("["):
                idx = int(line[1 : line.index("]")])
                words = set(line[line.index("]") + 1 : line.index(":")].lower().split())
                current = {"ingredient_index": idx, "product_id": None, "reason": "test"}
                choices.append(current)
            elif "id=" in line and current and current["product_id"] is None:
                pid = line.split("id=")[1].split(" |")[0]
                desc = normalize_description(line.split(" | ")[1])
                if words & set(desc.split()):
                    current["product_id"] = pid
        return schema.model_validate({"choices": choices})
