from fastapi import HTTPException, UploadFile

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}


_HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1", b"heif"}


def sniff_image_type(data: bytes) -> str | None:
    """Returns the image type based on the file header (magic bytes); None if unrecognized."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIC_BRANDS:
        return "image/heic"  # heic and heif belong to the same container family
    return None


async def read_image_upload(file: UploadFile) -> tuple[bytes, str]:
    """Reads the uploaded image, enforcing type and size limits."""
    mime_type = (file.content_type or "").lower()
    if mime_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, WEBP or HEIC images can be uploaded.")
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Images can be at most 5 MB.")
    if not data:
        raise HTTPException(status_code=400, detail="Empty files cannot be uploaded.")
    sniffed = sniff_image_type(data)
    declared = "image/heic" if mime_type == "image/heif" else mime_type
    if sniffed is None or sniffed != declared:
        raise HTTPException(status_code=415, detail="The file content is not a valid image.")
    return data, mime_type
