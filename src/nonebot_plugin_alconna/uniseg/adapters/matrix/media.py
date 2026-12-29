from typing import Any

from nonebot.adapters.matrix.bot import Bot as MatrixBot


async def download_matrix_media(
    bot: MatrixBot,
    *,
    uri: str | None = None,
    encrypted_file: dict[str, Any] | None = None,
) -> bytes:
    if encrypted_file is not None:
        return await bot.encryption().download_encrypted_file(encrypted_file)

    if uri is None or not uri.startswith("mxc://"):
        raise ValueError("invalid Matrix media URI")

    media_uri = uri[6:]
    server_name, separator, media_id = media_uri.partition("/")
    if not separator or not server_name or not media_id or any(char in media_id for char in "/?#"):
        raise ValueError(f"invalid Matrix media URI: {uri}")

    content = await bot.download_media(server_name=server_name, media_id=media_id)
    if not isinstance(content, bytes):
        raise TypeError("Matrix media download did not return bytes")
    return content
