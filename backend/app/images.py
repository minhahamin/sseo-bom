"""썸네일: 올린 파일을 그대로 저장하지 않고 다시 그려서 JPEG로 저장한다(EXIF 위치정보 제거)."""
import base64
import binascii
import io

from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError

SIZE = (800, 600)


def thumbnail(data_url: str) -> bytes:
    """4:3으로 잘라 썸네일을 만든다."""
    return _jpeg(ImageOps.fit(_open(data_url), SIZE))


def detail(data_url: str) -> bytes:
    """안내 이미지는 글자가 잘리면 안 되므로 비율을 유지하고 크기만 줄인다."""
    image = _open(data_url)
    image.thumbnail((1200, 3600))
    return _jpeg(image)


def _open(data_url: str) -> Image.Image:
    try:
        raw = base64.b64decode(data_url.split(",", 1)[-1], validate=True)
        if len(raw) > 5 * 1024 * 1024:
            raise HTTPException(400, "이미지는 5MB까지 올릴 수 있습니다.")
        image = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"])
        if image.width * image.height > 25_000_000:
            raise HTTPException(400, "이미지 해상도가 너무 큽니다.")
        image = ImageOps.exif_transpose(image).convert("RGBA")
    except (binascii.Error, UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "JPG, PNG, WEBP 이미지만 올릴 수 있습니다.") from None
    flat = Image.new("RGB", image.size, "white")
    flat.paste(image, mask=image.getchannel("A"))
    return flat


def _jpeg(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()
