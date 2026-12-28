"""Сравнение эмбеддингов лиц: обычная линейная алгебра, без ML-библиотек —
поэтому тестируется напрямую, в отличие от engine.py (нужен insightface).

Важно понимать разницу с криптографическим хешем (SHA-256 и т.п.): у двух
почти одинаковых входов хеш-функция специально даёт совершенно разные,
несравнимые значения — так и задумано, для хеша "похожесть" не имеет
смысла. Эмбеддинг — наоборот: у двух похожих лиц векторы близки друг к
другу в пространстве, и именно это позволяет искать "похожее", а не только
точное совпадение.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Порог для ArcFace-подобных эмбеддингов (см. engine.py) на косинусном
# сходстве — эмпирический стандарт для этого семейства моделей, не взят с
# потолка: ниже 0.35-0.4 у таких моделей уже заметно растёт число случайных
# совпадений разных людей, выше 0.5-0.6 — начинает пропускать реальные
# совпадения при плохом освещении/ракурсе на фото из чата (не студийные
# портреты). Придётся откалибровать на реальных данных, как только они
# появятся — см. HANDOFF.md.
DEFAULT_MATCH_THRESHOLD = 0.45


@dataclass
class FaceCandidate:
    """Минимум данных о зарегистрированном ребёнке, нужный для сравнения —
    так matching.py не зависит от db/models.py (SQLAlchemy) и остаётся
    чистой логикой."""

    child_id: int
    embedding: list[float]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError(f"Embeddings must be the same length, got {len(a)} and {len(b)}")

    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def find_best_match(
    embedding: list[float], candidates: list[FaceCandidate], threshold: float = DEFAULT_MATCH_THRESHOLD
) -> tuple[int, float] | None:
    """Возвращает (child_id, score) лучшего совпадения выше порога, или None,
    если ни один кандидат не подошёл. Перебор без индекса (не pgvector,
    не FAISS) — сознательно: см. ARCHITECTURE.md, при реалистичном для этого
    продукта размере группы (десятки-сотни детей, не миллионы) полный
    перебор быстрее, чем сложность поддержки векторного индекса.
    """
    best_child_id: int | None = None
    best_score = -1.0

    for candidate in candidates:
        score = cosine_similarity(embedding, candidate.embedding)
        if score > best_score:
            best_score = score
            best_child_id = candidate.child_id

    if best_child_id is None or best_score < threshold:
        return None
    return best_child_id, best_score
