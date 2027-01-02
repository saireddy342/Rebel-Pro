import os
import aiohttp
from pyrogram import Client, filters
from pyrogram.types import Message

IMGBB_API_KEY = "d4cc3d793cb68b2c6cdc2197588e895c"
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
}


def _is_supported_image(reply: Message) -> bool:
    if reply.photo or reply.animation:
        return True
    if reply.document and reply.document.mime_type in IMAGE_MIME_TYPES:
        return True
    return False


def _get_file_size(reply: Message) -> int:
    if reply.photo:
        return reply.photo.file_size or 0
    if reply.animation:
        return reply.animation.file_size or 0
    if reply.document:
        return reply.document.file_size or 0
    return 0


@Client.on_message(filters.command(["img", "cup", "telegraph"], prefixes="/") & filters.reply)
async def c_upload(client: Client, message: Message):
    reply = message.reply_to_message
    if not reply or not _is_supported_image(reply):
        return await message.reply_text("Reply to an image or image document to upload it.")

    if _get_file_size(reply) > MAX_FILE_SIZE:
        return await message.reply_text("File size limit is 5 MB.")

    msg = await message.reply_text("Processing...")
    downloaded_media = None

    try:
        downloaded_media = await reply.download()
        if not downloaded_media:
            return await msg.edit_text("Something went wrong during download.")

        with open(downloaded_media, "rb") as f:
            img_bytes = f.read()

        data = aiohttp.FormData()
        data.add_field("key", IMGBB_API_KEY)
        data.add_field("image", img_bytes, filename=os.path.basename(downloaded_media) or "image.jpg")

        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post("https://api.imgbb.com/1/upload", data=data) as resp:
                result = await resp.json(content_type=None)
                if resp.status != 200:
                    error_msg = (
                        result.get("error", {}).get("message")
                        if isinstance(result, dict)
                        else f"HTTP {resp.status}"
                    )
                    return await msg.edit_text(f"Upload failed: {error_msg}")

        if isinstance(result, dict) and result.get("success") and result.get("data", {}).get("url"):
            await msg.edit_text(result["data"]["url"])
        else:
            error_msg = (
                result.get("error", {}).get("message", "Please try again later.")
                if isinstance(result, dict)
                else "Please try again later."
            )
            await msg.edit_text(f"Upload failed: {error_msg}")

    except Exception as e:
        await msg.edit_text(f"Error: {e}")
    finally:
        if downloaded_media and os.path.exists(downloaded_media):
            try:
                os.remove(downloaded_media)
            except OSError:
                pass
