"""Перцептивный хеш изображений (difference hash / dHash).

Почему не библиотека `imagehash`: она не входит в стандартный набор и не
нужна — dHash реализуется в 15 строк на PIL+numpy, которые и так есть в
зависимостях (Pillow нужен для водяных знаков, numpy — стандартная утилита).
Меньше зависимостей — меньше что может сломаться при обновлении окружения.

dHash устойчив к небольшому сжатию/изменению размера (а Telegram пережимает
почти всё), но чувствителен к принципиально другому кадру — то есть ловит
"то же самое фото прислали снова", но не считает две разные фотографии одной
и той же тарелки похожими без оснований. Это ровно то, что нужно для кейса
"воспитатель прислал фото прошлой недели".
"""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image


def _load_image(source: "str | Path | bytes | Image.Image") -> Image.Image:
    if isinstance(source, Image.Image):
        return source
    if isinstance(source, (bytes, bytearray)):
        return Image.open(io.BytesIO(source))
    return Image.open(source)


def compute_dhash(source: "str | Path | bytes | Image.Image", hash_size: int = 8) -> str:
    """Возвращает hex-строку длиной hash_size*hash_size/4 символов.

    Алгоритм: уменьшаем картинку до (hash_size+1) x hash_size, переводим в
    градации серого, сравниваем каждый пиксель со следующим по горизонтали —
    если левый ярче правого, бит = 1, иначе 0. Получившиеся биты упаковываем
    в hex-строку.
    """
    image = _load_image(source).convert("L")
    resized = image.resize((hash_size + 1, hash_size), Image.LANCZOS)
    pixels = np.asarray(resized, dtype=np.int16)

    diff = pixels[:, 1:] > pixels[:, :-1]  # shape: (hash_size, hash_size)
    bits = diff.flatten()

    # Упаковываем биты в целое число, затем в hex фиксированной длины
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    hex_len = (hash_size * hash_size + 3) // 4
    return format(value, f"0{hex_len}x")


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """Количество различающихся бит между двумя hex-хешами одинаковой длины."""
    if len(hash_a) != len(hash_b):
        raise ValueError(f"Хеши разной длины: {len(hash_a)} vs {len(hash_b)} — сравнивать нельзя")
    int_a, int_b = int(hash_a, 16), int(hash_b, 16)
    return bin(int_a ^ int_b).count("1")


def is_duplicate(hash_a: str, hash_b: str, threshold: int = 5) -> bool:
    """threshold — максимальное расстояние Хэмминга, при котором считаем
    фото дубликатом. 5 из 64 бит (при hash_size=8) — эмпирически безопасный
    порог: ловит пережатие/лёгкую обрезку, но не путает две разные тарелки
    плова, снятые в одном и том же интерьере при одинаковом освещении.
    """
    return hamming_distance(hash_a, hash_b) <= threshold
