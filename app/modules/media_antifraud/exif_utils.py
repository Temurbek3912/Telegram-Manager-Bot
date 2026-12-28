"""EXIF — вспомогательный сигнал антифрода, не основной (см. dedup.py и
docs/ARCHITECTURE.md, "Спорное решение №1").

Важно понимать ограничение: Telegram обычно вырезает EXIF при отправке
через sendPhoto. Метаданные доживают в среднем только когда файл отправлен
как "документ" (sendDocument) без сжатия. Поэтому весь код здесь написан
так, чтобы отсутствие EXIF было ОЖИДАЕМЫМ и не считалось признаком подлога —
это принципиально отличается от наивной реализации, которая трактовала бы
"нет EXIF" как "подозрительно".
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import ExifTags, Image

_DATETIME_TAG = 306          # "DateTime"
_DATETIME_ORIGINAL_TAG = 36867  # внутри Exif sub-IFD, "DateTimeOriginal"
_GPS_LAT_REF, _GPS_LAT, _GPS_LON_REF, _GPS_LON = 1, 2, 3, 4


@dataclass
class ExifData:
    has_exif: bool
    datetime_original: datetime | None
    gps_lat: float | None
    gps_lon: float | None
    camera_model: str | None


def _load_image(source: "str | Path | bytes | Image.Image") -> Image.Image:
    if isinstance(source, Image.Image):
        return source
    if isinstance(source, (bytes, bytearray)):
        return Image.open(io.BytesIO(source))
    return Image.open(source)


def _parse_exif_datetime(value: str) -> datetime | None:
    # Стандартный формат EXIF: "YYYY:MM:DD HH:MM:SS"
    try:
        return datetime.strptime(value, "%Y:%m:%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def _dms_to_decimal(dms: tuple, ref: str) -> float | None:
    try:
        degrees, minutes, seconds = (float(x) for x in dms)
    except (TypeError, ValueError):
        return None
    decimal = degrees + minutes / 60 + seconds / 3600
    if ref in ("S", "W"):
        decimal = -decimal
    return decimal


def extract_exif(source: "str | Path | bytes | Image.Image") -> ExifData:
    """Никогда не бросает исключение из-за отсутствия метаданных — просто
    возвращает has_exif=False. Бросает исключение только если файл вообще
    не открывается как изображение (это уже проблема выше по стеку).
    """
    image = _load_image(source)
    exif = image.getexif()

    if not exif:
        return ExifData(False, None, None, None, None)

    datetime_original = None
    camera_model = exif.get(272)  # "Model"

    try:
        exif_ifd = exif.get_ifd(ExifTags.IFD.Exif)
        raw_dt = exif_ifd.get(_DATETIME_ORIGINAL_TAG)
        if raw_dt:
            datetime_original = _parse_exif_datetime(raw_dt)
    except (KeyError, AttributeError, ValueError):
        pass

    if datetime_original is None:
        raw_dt = exif.get(_DATETIME_TAG)
        if raw_dt:
            datetime_original = _parse_exif_datetime(raw_dt)

    gps_lat = gps_lon = None
    try:
        gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
        if gps_ifd:
            lat_dms, lat_ref = gps_ifd.get(_GPS_LAT), gps_ifd.get(_GPS_LAT_REF)
            lon_dms, lon_ref = gps_ifd.get(_GPS_LON), gps_ifd.get(_GPS_LON_REF)
            if lat_dms and lat_ref:
                gps_lat = _dms_to_decimal(lat_dms, lat_ref)
            if lon_dms and lon_ref:
                gps_lon = _dms_to_decimal(lon_dms, lon_ref)
    except (KeyError, AttributeError, ValueError):
        pass

    has_any = any([datetime_original, gps_lat, gps_lon, camera_model])
    return ExifData(has_any, datetime_original, gps_lat, gps_lon, camera_model)


def is_stale(exif: ExifData, received_at: datetime, max_age_hours: int = 6) -> bool | None:
    """True/False только если есть данные для суждения. None означает
    "нечего сказать" — вызывающий код должен в этом случае полагаться на
    dedup-хеш, а не показывать пользователю ложную уверенность.
    """
    if not exif.has_exif or exif.datetime_original is None:
        return None
    age_hours = (received_at - exif.datetime_original).total_seconds() / 3600
    return age_hours > max_age_hours
