from fastapi import HTTPException, UploadFile

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}


async def read_image_upload(file: UploadFile) -> tuple[bytes, str]:
    """Yüklenen resmi tür ve boyut sınırıyla okur."""
    mime_type = (file.content_type or "").lower()
    if mime_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Yalnızca JPEG, PNG, WEBP veya HEIC resimler yüklenebilir.")
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Resim en fazla 5 MB olabilir.")
    if not data:
        raise HTTPException(status_code=400, detail="Boş dosya yüklenemez.")
    return data, mime_type
