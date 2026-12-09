from fastapi import HTTPException, UploadFile

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}


_HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1", b"heif"}


def sniff_image_type(data: bytes) -> str | None:
    """Dosya başlığına (magic byte) göre resim türünü döndürür; tanınmazsa None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIC_BRANDS:
        return "image/heic"  # heic ve heif aynı kapsayıcı ailesidir
    return None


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
    sniffed = sniff_image_type(data)
    declared = "image/heic" if mime_type == "image/heif" else mime_type
    if sniffed is None or sniffed != declared:
        raise HTTPException(status_code=415, detail="Dosya içeriği geçerli bir resim değil.")
    return data, mime_type
