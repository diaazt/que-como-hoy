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
    """Acepta los candidatos que comparten una palabra con el ingrediente.

    El puntaje de salud sale de `health` (palabra -> puntaje), 3 por defecto.
    """

    def __init__(self, health=None):
        self.calls = 0
        self.health = health or {}

    def _score(self, desc):
        for word, score in self.health.items():
            if word in desc:
                return score
        return 3

    def generate_structured(self, *, system, user, schema):
        self.calls += 1
        ratings = []
        current = None
        words = set()
        for line in user.splitlines():
            if line.startswith("["):
                idx = int(line[1 : line.index("]")])
                words = set(line[line.index("]") + 1 : line.index(":")].lower().split())
                words -= {"de", "para", "con", "sin"}
                current = {"ingredient_index": idx, "options": []}
                ratings.append(current)
            elif "id=" in line and current is not None:
                pid = line.split("id=")[1].split(" |")[0]
                desc = normalize_description(line.split(" | ")[1])
                if words & set(desc.split()):
                    current["options"].append(
                        {
                            "product_id": pid,
                            "health_score": self._score(desc),
                            "sold_by_weight": False,
                        }
                    )
        return schema.model_validate({"ratings": ratings})
