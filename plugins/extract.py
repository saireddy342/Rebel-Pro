import asyncio
import html
import logging
import os
import tempfile
import uuid

import aiofiles
from pymediainfo import MediaInfo
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
import requests
from telegraph import Telegraph
from telegraph.exceptions import TelegraphException

from database.ia_filterdb import get_file_details
from dreamxbotz.util.file_properties import get_name
from info import BIN_CHANNEL

logger = logging.getLogger(__name__)

# Prefer setting TELEGRAPH_ACCESS_TOKEN in your environment.
TELEGRAPH_ACCESS_TOKEN = (
    os.environ.get("TELEGRAPH_ACCESS_TOKEN")
    or "38a8ac190ac77ad863fa0c3fa98bdf0bb563fa200211b168062e5313b401"
)

telegraph = Telegraph(access_token=TELEGRAPH_ACCESS_TOKEN)


def _create_telegraph_page(title: str, html_content: str, author_name: str = "DreamxBotz") -> dict:
    global telegraph
    try:
        return telegraph.create_page(
            title=title,
            html_content=html_content,
            author_name=author_name,
        )
    except TelegraphException as exc:
        # If the configured access token is invalid/revoked, fall back to a fresh account once.
        if "ACCESS_TOKEN_INVALID" in str(exc):
            logger.warning("Telegraph access token invalid; creating a fallback account.")
            fallback = Telegraph()
            fallback.create_account(short_name="DreamxBotz")
            telegraph = fallback
            return telegraph.create_page(
                title=title,
                html_content=html_content,
                author_name=author_name,
            )
        raise


WAIT_CALLBACK_DATA = "wait_data"


def format_track(lang: str | None, title: str | None) -> str:
    lang = (lang or "").strip()
    title = (title or "").strip()

    if lang and lang.lower() != "und":
        if title and title.lower() != lang.lower():
            return f"{lang} ({title})"
        return lang

    if title:
        return title

    return "und"


def _replace_button(
    markup: InlineKeyboardMarkup | None,
    target_callback_data: str,
    replacement: InlineKeyboardButton,
) -> InlineKeyboardMarkup | None:
    if not markup or not getattr(markup, "inline_keyboard", None):
        return None

    new_keyboard = [
        [
            replacement if btn.callback_data == target_callback_data else btn
            for btn in row
        ]
        for row in markup.inline_keyboard
    ]
    return InlineKeyboardMarkup(new_keyboard)


def _sanitize_title(file_name: str | None) -> str:
    if not file_name:
        return "Media Tracks"

    cleaned = file_name
    for ch in "._-[]()":
        cleaned = cleaned.replace(ch, " ")
    for ext in (".mkv", ".mp4", ".avi", ".webm", "mkv", "mp4"):
        cleaned = cleaned.replace(ext, " ")

    cleaned = " ".join(cleaned.split())
    return (cleaned or "Media Tracks")[:200]


def _extract_media_size(msg) -> int:
    if not msg or not getattr(msg, "media", None):
        return 0
    media_value = getattr(msg.media, "value", None)
    if not media_value:
        return 0
    media_obj = getattr(msg, media_value, None)
    return int(getattr(media_obj, "file_size", 0) or 0)


@Client.on_callback_query(filters.regex(r"^extract_data:"), group=2)
async def extract_data_handler(client: Client, query: CallbackQuery):
    try:
        await query.answer("Fetching Details...", show_alert=False)
    except Exception:
        pass

    if not query.data or ":" not in query.data:
        return

    _, file_id = query.data.split(":", 1)

    original_markup = query.message.reply_markup if query.message else None
    wait_markup = _replace_button(
        original_markup,
        query.data,
        InlineKeyboardButton("ᴘʟᴇᴀꜱᴇ ᴡᴀɪᴛ... ⏳", callback_data=WAIT_CALLBACK_DATA),
    )

    if wait_markup and query.message:
        try:
            await query.edit_message_reply_markup(reply_markup=wait_markup)
        except Exception:
            pass

    user_id = query.from_user.id if query.from_user else 0
    msg_id = query.message.id if query.message else 0
    temp_path = os.path.join(
        tempfile.gettempdir(),
        f"acc_{user_id}_{msg_id}_{uuid.uuid4().hex}.tmp",
    )

    sent_cached = False
    log_msg = None
    succeeded = False

    try:
        files_ = await get_file_details(file_id)
        if not files_:
            if query.message:
                await query.message.reply_text("❌ File not found in DB.")
            return

        if query.message and query.message.media:
            log_msg = query.message
        else:
            log_msg = await client.send_cached_media(
                chat_id=BIN_CHANNEL,
                file_id=file_id,
            )
            sent_cached = True

        file_name = get_name(log_msg)
        safe_title = _sanitize_title(file_name)

        file_size = _extract_media_size(log_msg)
        chunk_limit = 5 if file_size > 200 * 1024 * 1024 else 4

        async with aiofiles.open(temp_path, "wb") as f:
            async for chunk in client.stream_media(log_msg, limit=chunk_limit):
                await f.write(chunk)

        lib_path = (
            os.path.abspath("MediaInfo.dll")
            if os.path.exists("MediaInfo.dll")
            else None
        )

        try:
            media_info = await asyncio.wait_for(
                asyncio.to_thread(MediaInfo.parse, temp_path, library_file=lib_path),
                timeout=6,
            )
        except asyncio.TimeoutError:
            if query.message:
                await query.message.reply_text("⚠️ Timed out reading media headers.")
            return

        video_info: list[str] = []
        audio_tracks: list[dict[str, str | None]] = []
        subtitle_tracks: list[dict[str, str | None]] = []
        seen_audio: set[tuple[str, str | None]] = set()
        seen_subs: set[tuple[str, str | None]] = set()

        for track in media_info.tracks:
            ttype = (track.track_type or "").lower()

            if ttype == "video":
                codec = track.format or track.codec_id or "Unknown"
                width = track.width or "?"
                height = track.height or "?"
                video_info.append(f"{codec} {width}x{height}")

            elif ttype == "audio":
                lang = (
                    track.other_language[0]
                    if getattr(track, "other_language", None)
                    else track.language or "und"
                )
                key = (lang, track.title)
                if key not in seen_audio:
                    seen_audio.add(key)
                    audio_tracks.append({"language": lang, "title": track.title})

            elif ttype in ("text", "subtitle"):
                lang = (
                    track.other_language[0]
                    if getattr(track, "other_language", None)
                    else track.language or "und"
                )
                key = (lang, track.title)
                if key not in seen_subs:
                    seen_subs.add(key)
                    subtitle_tracks.append({"language": lang, "title": track.title})

        parts = ["<h3>Available Tracks</h3>"]

        if video_info:
            parts.append("<p><b>Video Track:</b></p><ul>")
            parts.extend(f"<li>{html.escape(v)}</li>" for v in video_info)
            parts.append("</ul>")

        if audio_tracks:
            parts.append(f"<p><b>Audio Tracks ({len(audio_tracks)}):</b></p><ul>")
            parts.extend(
                f"<li>{html.escape(format_track(a['language'], a['title']))}</li>"
                for a in audio_tracks
            )
            parts.append("</ul>")
        else:
            parts.append("<p><b>Audio Tracks:</b> None</p>")

        if subtitle_tracks:
            parts.append(f"<p><b>Subtitle Tracks ({len(subtitle_tracks)}):</b></p><ul>")
            parts.extend(
                f"<li>{html.escape(format_track(s['language'], s['title']))}</li>"
                for s in subtitle_tracks
            )
            parts.append("</ul>")
        else:
            parts.append("<p><b>Subtitle Tracks:</b> None</p>")

        parts.append(
            '<p>Powered by <a href="https://t.me/pakhirrobot">PakhiR Bot</a></p>'
        )

        try:
            response = await asyncio.to_thread(
                _create_telegraph_page,
                safe_title,
                "".join(parts),
                "DreamxBotz",
            )
        except (requests.exceptions.ConnectionError, requests.exceptions.ReadTimeout, TelegraphException):
            if query.message:
                await query.message.reply_text("⚠️ Telegraph is busy. Try again later.")
            return

        telegraph_url = response["url"]
        success_markup = _replace_button(
            original_markup,
            query.data,
            InlineKeyboardButton("📝 ᴠɪᴇᴡ ᴛʀᴀᴄᴋꜱ 📝", url=telegraph_url),
        )

        if success_markup and query.message:
            await query.edit_message_reply_markup(reply_markup=success_markup)
            succeeded = True

    except Exception as e:
        logger.exception("Error extracting media tracks: %s", e)
        if query.message:
            await query.message.reply_text(f"Error: {e}")

    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                logger.warning("Failed to remove temp file: %s", temp_path)

        if sent_cached and log_msg:
            try:
                await client.delete_messages(BIN_CHANNEL, log_msg.id)
            except Exception:
                pass

        if not succeeded and original_markup and query.message:
            try:
                current = query.message.reply_markup
                has_wait = any(
                    btn.callback_data == WAIT_CALLBACK_DATA
                    for row in (current.inline_keyboard if current else [])
                    for btn in row
                )
                if has_wait:
                    await query.edit_message_reply_markup(reply_markup=original_markup)
            except Exception:
                pass
