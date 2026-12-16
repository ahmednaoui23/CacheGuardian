import math
from sentence_transformers import CrossEncoder, SentenceTransformer, util

A = "Quel est le tarif de l'offre Pro en 2023 ?"
B = "Combien coûte l'offre Pro en 2023 ?"
C = "Quel est le tarif de l'offre Pro en 2024 ?"  # different year, must stay blocked

emb = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
ce = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
for name, (x, y) in {"paraphrase": (A, B), "other year": (A, C)}.items():
    sim = float(util.cos_sim(emb.encode(x), emb.encode(y)))
    raw = float(ce.predict([(x, y)])[0])
    print(f"{name:11} cosine={sim:.3f}  cross-encoder confidence={1/(1+math.exp(-raw)):.3f}")