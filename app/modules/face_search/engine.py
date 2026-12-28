"""Self-hosted извлечение эмбеддингов лиц через insightface (ONNX Runtime
под капотом — тот же движок, что уже используется в nsfw_filter, новой
"тяжёлой" технологии на уровень ниже не добавляем). Обработка целиком
локальная, ни один байт фотографии никуда не уходит по сети — ни к какому
внешнему API (см. обсуждение с Темурбеком: "чтобы не улетало на другие
сервера").

Почему пакет insightface, а не голый onnxruntime, как в nsfw_filter/
classifier.py: там достаточно ОДНОЙ модели (классификация "откровенно/нет"
по одному числу на выходе). Здесь нужна связка из двух моделей (детекция
лица + извлечение эмбеддинга) с выравниванием лица по ключевым точкам между
ними — реализовать это самостоятельно означало бы писать нетривиальную
геометрию (affine warp по 5 точкам) с риском тонких числовых ошибок,
которые невозможно надёжно проверить без большого набора реальных фото с
разметкой. insightface — зрелая, много лет используемая библиотека именно
для этой задачи, тоже целиком на ONNX Runtime, тоже полностью локальная.
Здесь "взять готовую библиотеку" — это и есть выбор в пользу простоты, а не
против неё (см. просьбу "не супер сложный ИИ" — переизобретение через
голый onnxruntime было бы КАК РАЗ сложнее и рискованнее).

Модели скачивает сам пакет insightface при первом обращении (см.
FACE_SEARCH_MODEL_ROOT в .env — каталог, куда они лягут) — это загрузка
файлов весов при установке, разовая операция того же характера, что и
`pip install`, а не обращение к стороннему API во время работы бота с
чьими-либо данными.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(component="face_search_engine")


class _EngineUnavailable:
    """Синглтон-маркер: попытка загрузки уже была и не удалась — не пробуем
    заново на каждое фото (тот же приём, что и
    nsfw_filter/classifier.py::_ClassifierUnavailable)."""


@lru_cache
def _load_engine():
    try:
        from insightface.app import FaceAnalysis
    except ImportError:
        logger.warning("face_engine_missing_dependency", detail="пакет insightface не установлен")
        return _EngineUnavailable()

    settings = get_settings()
    try:
        app = FaceAnalysis(
            name="buffalo_l", root=settings.face_search_model_root, providers=["CPUExecutionProvider"]
        )
        app.prepare(ctx_id=-1, det_size=(640, 640))  # ctx_id=-1 — явно CPU, без GPU
    except Exception as exc:  # noqa: BLE001 — любая ошибка загрузки не должна ронять бота целиком
        logger.warning("face_engine_load_failed", error=str(exc))
        return _EngineUnavailable()

    logger.info("face_engine_loaded", root=settings.face_search_model_root)
    return app


def get_face_embeddings(image_bytes: bytes) -> list[list[float]] | None:
    """Список эмбеддингов (по одному на каждое найденное лицо) или None,
    если движок не настроен/не смог загрузиться, либо сам файл не
    декодируется как изображение — оба случая вызывающий код трактует
    одинаково: пропустить обработку (тот же fail-open принцип, что и в
    nsfw_filter/classifier.py). Пустой список (не None) означает "движок
    отработал, лиц не найдено" — валидный, отдельный от ошибки результат.
    """
    engine = _load_engine()
    if isinstance(engine, _EngineUnavailable):
        return None

    try:
        import cv2

        array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(array, cv2.IMREAD_COLOR)
        if image is None:
            return None
        faces = engine.get(image)
    except Exception as exc:  # noqa: BLE001 — повреждённое фото не должно ронять весь пайплайн
        logger.warning("face_engine_inference_failed", error=str(exc))
        return None

    return [face.embedding.tolist() for face in faces]
