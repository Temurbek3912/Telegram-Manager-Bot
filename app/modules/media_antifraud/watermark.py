"""Водяной знак на принятых фото — дата/время приёма ботом и название группы.

Важно: штамп ставится по времени ПОЛУЧЕНИЯ ботом (server-side, доверенное),
а не по EXIF (который может отсутствовать или быть подделан). Это и есть
неподдельная метка, которую видно невооружённым глазом на самом фото —
дополнительная защита поверх dHash-дедупликации.
"""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def add_watermark(
    source: "str | Path | bytes | Image.Image",
    *,
    group_title: str,
    received_at: datetime,
    output_path: "str | Path | None" = None,
) -> bytes:
    """Возвращает JPEG-байты изображения с наложенным штампом.

    Если output_path задан — дополнительно сохраняет файл на диск (для
    локального MEDIA_STORAGE_BACKEND=local, см. app/config.py).
    """
    image = _load_image(source).convert("RGB")
    draw = ImageDraw.Draw(image, "RGBA")

    text = f"{group_title} • {received_at.strftime('%d.%m.%Y %H:%M')}"
    font = _load_font(size=max(14, image.width // 40))

    padding = 8
    text_bbox = draw.textbbox((0, 0), text, font=font)
    text_w = text_bbox[2] - text_bbox[0]
    text_h = text_bbox[3] - text_bbox[1]

    box_x0 = image.width - text_w - padding * 3
    box_y0 = image.height - text_h - padding * 3
    draw.rectangle(
        [box_x0, box_y0, image.width, image.height],
        fill=(0, 0, 0, 140),
    )
    draw.text(
        (box_x0 + padding, box_y0 + padding),
        text,
        font=font,
        fill=(255, 255, 255, 255),
    )

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    result_bytes = buffer.getvalue()

    if output_path is not None:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(result_bytes)

    return result_bytes


def _load_image(source: "str | Path | bytes | Image.Image") -> Image.Image:
    if isinstance(source, Image.Image):
        return source
    if isinstance(source, (bytes, bytearray)):
        return Image.open(io.BytesIO(source))
    return Image.open(source)


def _load_font(size: int) -> "ImageFont.FreeTypeFont | ImageFont.ImageFont":
    # На сервере может не быть DejaVu — в таком случае откатываемся на
    # встроенный битмап-шрифт Pillow, чтобы модуль не падал из-за окружения.
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()
