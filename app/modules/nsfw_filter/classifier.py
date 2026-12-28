"""Инференс модели классификации откровенного контента.

Единственный файл во всём проекте, которому нужен настоящий файл весов
модели — его нет и не может быть в песочнице (нет доступа в интернет, см.
network_configuration). Поэтому этот файл сознательно написан так, чтобы
ОТСУТСТВИЕ модели не роняло бота: score_image() возвращает None, если
модель не настроена или не смогла загрузиться, а вызывающий код
(middleware.py) в этом случае просто пропускает фото без проверки — фичи
эффективно нет, пока файл весов не появится, но остальной бот работает.

Какую модель использовать — решение вне этого кода. Реалистичный
кандидат — открытая модель наподобие GantMan/nsfw_model (MIT-лицензия,
давно используется в продакшене многими проектами именно для этой задачи),
сконвертированная в ONNX, либо любая другая модель с похожим интерфейсом
(один RGB-кадр на входе, скор "откровенности" на выходе). Константы ниже
(INPUT_SIZE, EXPLICIT_CLASS_INDEX) подобраны под типичный классификатор
такого рода и почти наверняка потребуют подстройки под конкретный выбранный
файл — смотрите на его официальную документацию/README, а не считайте эти
числа истиной в последней инстанции.
"""
from __future__ import annotations

import io
from functools import lru_cache

import numpy as np
from PIL import Image

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(component="nsfw_classifier")

INPUT_SIZE = 224  # сторона квадрата в пикселях — стандарт для большинства лёгких классификаторов такого рода

# Если выходной слой модели — softmax по нескольким классам (например, у
# GantMan/nsfw_model: drawings/hentai/neutral/porn/sexy), это индекс
# класса(ов), которые считаются "откровенными". Если модель отдаёт готовый
# единственный скор (sigmoid), этот путь в score_image() не используется —
# см. ветку len(raw) == 1 ниже.
EXPLICIT_CLASS_INDICES = (1, 3)  # hentai, porn — под раскладку GantMan/nsfw_model


class _ClassifierUnavailable:
    """Синглтон-маркер: попытка загрузки уже была и не удалась — не пробуем
    заново на каждое фото, но и не молчим полностью (см. _load_session)."""


@lru_cache
def _load_session():
    settings = get_settings()
    if not settings.nsfw_model_path:
        logger.info("nsfw_classifier_not_configured", detail="NSFW_MODEL_PATH не задан в .env")
        return _ClassifierUnavailable()

    try:
        import onnxruntime as ort
    except ImportError:
        logger.warning("nsfw_classifier_missing_dependency", detail="onnxruntime не установлен")
        return _ClassifierUnavailable()

    try:
        session = ort.InferenceSession(settings.nsfw_model_path, providers=["CPUExecutionProvider"])
    except Exception as exc:  # noqa: BLE001 — любая ошибка загрузки не должна ронять бота
        logger.warning("nsfw_classifier_load_failed", path=settings.nsfw_model_path, error=str(exc))
        return _ClassifierUnavailable()

    logger.info("nsfw_classifier_loaded", path=settings.nsfw_model_path)
    return session


def _preprocess(image_bytes: bytes) -> np.ndarray:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((INPUT_SIZE, INPUT_SIZE))
    array = np.asarray(image, dtype=np.float32) / 255.0
    array = np.transpose(array, (2, 0, 1))  # HWC -> CHW
    return np.expand_dims(array, axis=0)  # добавляем batch-размерность


def score_image(image_bytes: bytes) -> float | None:
    """Возвращает скор "откровенности" в диапазоне [0, 1] или None, если
    классификатор не настроен/не смог загрузиться, либо сам файл не
    декодируется как изображение (битые данные, неподдерживаемый формат) —
    None в обоих случаях трактуется вызывающим кодом одинаково: пропустить
    проверку, не блокировать сообщение."""
    session = _load_session()
    if isinstance(session, _ClassifierUnavailable):
        return None

    try:
        input_tensor = _preprocess(image_bytes)
        input_name = session.get_inputs()[0].name
        raw = session.run(None, {input_name: input_tensor})[0][0]
    except Exception as exc:  # noqa: BLE001 — повреждённое фото не должно ронять весь middleware
        logger.warning("nsfw_classifier_inference_failed", error=str(exc))
        return None

    if len(raw) == 1:
        return float(raw[0])
    return float(sum(raw[i] for i in EXPLICIT_CLASS_INDICES if i < len(raw)))
