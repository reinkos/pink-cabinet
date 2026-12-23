"""Validate and normalize small raster images; never load remote URLs."""
import base64
import binascii
import io
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError


def normalize_avatar(value: str | None) -> str | None:
    if value is None:
        return None
    header, sep, encoded = value.partition(",")
    if not sep or header not in ("data:image/png;base64", "data:image/jpeg;base64", "data:image/webp;base64"):
        raise ValueError("Выберите PNG, JPEG или WebP")
    if len(encoded) > 2_800_000:
        raise ValueError("Размер изображения не должен превышать 2 МБ")
    try:
        blob = base64.b64decode(encoded, validate=True)
        if len(blob) > 2 * 1024 * 1024:
            raise ValueError("Размер изображения не должен превышать 2 МБ")
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(blob)) as image:
                if image.format not in ("PNG", "JPEG", "WEBP") or image.width * image.height > 16_000_000:
                    raise ValueError("Недопустимый формат или размер изображения")
                image = ImageOps.exif_transpose(image).convert("RGB")
                image = ImageOps.fit(image, (256, 256), method=Image.Resampling.LANCZOS)
                output = io.BytesIO()
                image.save(output, format="JPEG", quality=85)
        return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    except (binascii.Error, OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Не удалось прочитать изображение") from exc
