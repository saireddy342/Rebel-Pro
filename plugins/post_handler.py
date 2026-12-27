import asyncio
import logging
import re
from pyrogram import Client, filters
from pyrogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    Message,
    LinkPreviewOptions,
)
from pyrogram.errors import MessageNotModified, MessageTooLong
from plugins.Dreamxfutures.Imdbposter import get_movie_detailsx
from info import ADMINS, MOVIE_UPDATE_CHANNEL, ABOVE_PREVIEW
from utils import temp

# code is created by @bharath_boy for public use so atleast don't remove credits
logger = logging.getLogger(__name__)

post_sessions = {}

USE_GETFILE_BUTTON_BY_DEFAULT = True
DEFAULT_WATERMARK = "<b>Pᴏᴡᴇʀᴇᴅ Bʏ [Pᴀᴋʜɪʀ Bᴏᴛ](https://t.me/pakhirrobot)</b>"
DEFAULT_BOT_MENTION = "@RebelSearchBot"
DEFAULT_CHANNEL_MENTION = "@Rebel_CR"
SEASON_EPISODE_FORMAT = "\n➥ 📺 <b>Season/Episode :</b> <code>{season_episode}</code>"
LANGUAGES_FORMAT = "\n➥ <b>Languages :</b> <code>{langs}</code>"
RESOLUTIONS_FORMAT = "\n➥  <b>Qualities :</b> <code>{resolutions}</code>"
OTT_FORMAT = "\n➥ <b>Available on :</b> <code>{otts}</code>"

TEMPLATES = {
    "rebel": """<b>🎥 {title} ({year})</b>
    
- - - - - - - - - - - - - - - - - -
<b>🍅 Rating:</b> {rating}/10
<b>🎭 Genres:</b> {genres}
- - - - - - - - - - - - - - - - - -
<b>💬 Plot Summary :</b>
<blockquote expandable><i>{plot}</i></blockquote>
{season_episode_line}
""",
    "classic_emoji": """<b>{title} ({year})</b>
⭐️ <b>Rating:</b> {rating}/10
🎭 <b>Genre:</b> {genres}
💬 <b>Plot:</b> {plot}
{season_episode_line}
""",
    "minimalist": """🎬 <b>{title}</b>
🗓 <b>Year:</b> {year}
🌟 <b>Rating:</b> {rating}/10
🎭 <b>Genre:</b> {genres}
💬 <b>Plot:</b> {plot}
{season_episode_line}
""",
    "sparkle_header": """✨ <b>{title}</b> ✨

<b>🗓 Year:</b> {year} | <b>⭐️ Rating:</b> {rating}/10
<b>🎭 Genres:</b> {genres}

<blockquote><i>{plot}</i></blockquote>
{season_episode_line}
""",
    "markdown_style": """🎥 <b>{title}({year})</b> 

• <b>Rating:</b> {rating}/10 🌟
• <b>Genres:</b> {genres}

<b>Plot Summary:</b>
<blockquote>{plot}</blockquote>
{season_episode_line}
""",
    "divider_list": """🎬 <b>{title} ({year})</b>
━━━━━━━━━━━━━━━━━━
➥ <b>Rating :</b> <code>★ {rating}/10</code>
➥ <b>Genres :</b> <code>{genres}</code>
➥ <b>Plot :</b> <blockquote expandable><i>{plot}</i></blockquote>
{season_episode_line}
""",
    "dashed_box": """- - - - - - - - - - - - - - - - - -
🎥 <b>{title}</b>
- - - - - - - - - - - - - - - - - -

➛ <b>Year ∥</b> {year}
➛ <b>Rating ∥</b> {rating}/10
➛ <b>Genres ∥</b> {genres}

<b><u>Synopsis</u></b>
<blockquote expandable><i>{plot}</i></blockquote>
{season_episode_line}
""",
    "chevron_details": """<b>{title}</b>

» <b>Year ➣</b> {year}
» <b>Rating ➣</b> ★ {rating}/10
» <b>Genres ➣</b> {genres}

<b>∥ PLOT ∥</b>
└─ <i>{plot}</i>
{season_episode_line}
""",
    "bullet_points": """✨ <b><u>{title} ({year})</u></b> ✨

● <b>Rating :</b> {rating}/10
● <b>Genres :</b> {genres}

<b>💬 Plot Summary:</b>
<i><blockquote expandable>{plot}</i></blockquote>
{season_episode_line}
""",
    "clean_grid": """🎬 <b>{title} ({year})</b>

🗓️ <b>Year ∥</b> {year}
⭐️ <b>Rating ∥</b> {rating}/10
🎭 <b>Genres ∥</b> {genres}

<b><blockquote>➣ <i>{plot}</i></blockquote></b>
{season_episode_line}
""",
}

LANGUAGES = [
    "Bengali", "English", "Gujarati", "Hindi", "Kannada", "Malayalam",
    "Marathi", "Punjabi", "Tamil", "Telugu", "Urdu", "Bangla", "Chinese",
    "Arabic", "French", "German", "Italian", "Japanese", "Korean",
    "Mandarin", "Portuguese", "Russian", "Spanish", 
]

RESOLUTIONS = [
    "144p", "240p", "360p", "480p", "540p", "720p", "1080p", "1440p", "2160p", "4320p", "4K",
    "BluRay", "BDRip", "WEB-DL", "VOD", "WEBRip", "HDTV", "HDRip",
    "DVDRip", "DVDScr", "TS", "CAM",
    "AV1", "HEVC", "x264",
]

OTT_PLATFORMS = [
    "Aha", "ALTBalaji", "JioHotstar", "Eros Now", "Hoichoi", "JioCinema",
    "MX Player", "SonyLIV", "Sun NXT", "Voot", "Zee5", "ETV Win", "Tata Play",
    "Amazon Prime Video", "Apple TV+", "Crunchyroll", "Discovery+", "Apple Tv",
    "HBO Max", "Hulu", "Netflix", "Paramount+", "Peacock", "YouTube Premium",
]

MENU_LISTS = {
    "languages": (LANGUAGES, "custom_languages", "sl", "format_lang"),
    "resolutions": (RESOLUTIONS, "custom_resolutions", "sr", "format_res"),
    "otts": (OTT_PLATFORMS, "custom_otts", "so", "format_ott"),
}


def _escape_html(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _normalize_mention(mention: str) -> str:
    mention = (mention or "").strip()
    if not mention:
        return ""
    if mention.startswith(("http://", "https://", "t.me/")):
        return mention
    return mention if mention.startswith("@") else f"@{mention}"


def _build_getfile_url(movie_details: dict, season_episode: str = "") -> str:
    title = movie_details.get("title", "movie")
    year = movie_details.get("year", "")
    parts = [title, str(year) if year else "", season_episode.strip()]
    slug = re.sub(r"[ *:\.]", "-", " ".join(p for p in parts if p).strip())
    return f"https://telegram.me/{temp.U_NAME}?start=getfile-{slug}"


def _truncate_caption(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    suffix = "…"
    return text[: max(0, limit - len(suffix))] + suffix


@Client.on_message(filters.command("post") & filters.user(ADMINS), group=-4)
async def post_command(client: Client, message: Message):
    if len(message.command) == 1:
        return await message.reply_text(
            "Please provide a movie/series name. Usage: `/post The Dark Knight`"
        )

    movie_name = " ".join(message.command[1:])
    user_id = message.from_user.id
    logger.info(f"User {user_id} initiated post for '{movie_name}'")
    await start_post_session(client, message, user_id, movie_name)


# code is created by @bharath_boy for public use so atleast don't remove credits
async def start_post_session(client: Client, message: Message, user_id: int, movie_name: str):
    movie_details = await get_movie_detailsx(movie_name)
    if not movie_details:
        return await message.reply_text("Could not fetch details for the movie/series.")

    logger.info(f"User {user_id} is starting post session for '{movie_name}'.")

    if user_id in post_sessions and post_sessions[user_id].get("last_preview_message_id"):
        try:
            await client.delete_messages(
                message.chat.id, post_sessions[user_id]["last_preview_message_id"]
            )
        except Exception:
            pass

    bot_default = f"@{temp.U_NAME}" if getattr(temp, "U_NAME", None) else DEFAULT_BOT_MENTION
    channel_default = (
        f"@{MOVIE_UPDATE_CHANNEL}"
        if isinstance(MOVIE_UPDATE_CHANNEL, str) and not MOVIE_UPDATE_CHANNEL.lstrip("-").isdigit()
        else DEFAULT_CHANNEL_MENTION
    )

    post_sessions[user_id] = {
        "movie_name": movie_name,
        "caption": None,
        "season_episode": "",
        "season_episode_format": SEASON_EPISODE_FORMAT,
        "bot_mention": bot_default,
        "channel_mention": channel_default,
        "buttons": [],
        "photo_mode": False,
        "use_landscape": bool(movie_details.get("backdrop_url")),
        "custom_languages": [],
        "custom_resolutions": [],
        "custom_otts": [],
        "last_preview_message_id": None,
        "original_message_id": message.id,
        "custom_poster": None,
        "watermark": DEFAULT_WATERMARK,
        "lang_format": LANGUAGES_FORMAT,
        "res_format": RESOLUTIONS_FORMAT,
        "ott_format": OTT_FORMAT,
        "active_template": "rebel",
        "movie_details": movie_details,
    }

    if USE_GETFILE_BUTTON_BY_DEFAULT:
        url = _build_getfile_url(movie_details)
        post_sessions[user_id]["buttons"].append(
            [InlineKeyboardButton("📂 Get Files ", url=url),
            InlineKeyboardButton(text="RᴇQᴜᴇꜱᴛ Gʀᴏᴜᴘ", url="https://t.me/+FaugzRUDmR05N2E1",),    
        ]
        )
        logger.info(f"Default 'Get Files' button added for session {user_id}")

    await update_post_preview(client, user_id, message.chat.id, force_resend=True)


async def _build_final_post_content(session: dict, session_id: int):
    movie_details = session["movie_details"]
    if not movie_details:
        return None, None, None

    raw_genres = movie_details.get("genres") or []
    genres_str = raw_genres if isinstance(raw_genres, str) else ", ".join(raw_genres)

    se_raw = (session.get("season_episode") or "").strip()
    se_line = (
        session.get("season_episode_format", SEASON_EPISODE_FORMAT).format(
            season_episode=_escape_html(se_raw)
        )
        if se_raw
        else ""
    )

    if not session.get("caption"):
        session["caption"] = TEMPLATES[session["active_template"]].format(
            title=_escape_html(movie_details.get("title", "N/A")),
            year=_escape_html(movie_details.get("year", "N/A")),
            rating=_escape_html(movie_details.get("rating", "N/A")),
            genres=_escape_html(genres_str or "N/A"),
            plot=_escape_html(movie_details.get("plot", "N/A")),
            season_episode_line=se_line,
        )

    final_caption = session["caption"]

    if session.get("custom_languages"):
        final_caption += session["lang_format"].format(
            langs=_escape_html(", ".join(session["custom_languages"]))
        )
    if session.get("custom_resolutions"):
        final_caption += session["res_format"].format(
            resolutions=_escape_html(", ".join(session["custom_resolutions"]))
        )
    if session.get("custom_otts"):
        final_caption += session["ott_format"].format(
            otts=_escape_html(", ".join(session["custom_otts"]))
        )

    mentions = []
    bot_mention = _normalize_mention(session.get("bot_mention", ""))
    channel_mention = _normalize_mention(session.get("channel_mention", ""))
    if bot_mention:
        mentions.append(f"🤖 <b>Sᴇᴀʀᴄʜ Bot:</b> <b>{_escape_html(bot_mention)}</b>")
    if channel_mention:
        mentions.append(f"🔥 <b>Uᴘʟᴏᴀᴅᴇᴅ Bʏ</b> <b>{_escape_html(channel_mention)}</b>")
    if mentions:
        final_caption += "\n\n" + " | ".join(mentions)

    if session.get("watermark"):
        final_caption += f"\n\n{session['watermark']}"

    keyboard = build_keyboard(session, session_id)
    poster_to_use = session.get("custom_poster") or (
        movie_details.get("backdrop_url")
        if session.get("use_landscape")
        else movie_details.get("poster_url")
    )

    return final_caption, keyboard, poster_to_use


# code is created by @bharath_boy for public use so atleast don't remove credits
async def update_post_preview(
    client: Client, session_id: int, chat_id: int, force_resend: bool = False
):
    session = post_sessions.get(session_id)
    if not session:
        return

    is_new = not session.get("last_preview_message_id")

    if is_new or force_resend:
        if not is_new:
            try:
                await client.delete_messages(chat_id, session["last_preview_message_id"])
            except Exception:
                pass
        status_msg = await client.send_message(
            chat_id,
            "<i>Fetching details...</i>",
            reply_to_message_id=session["original_message_id"],
        )
        session["last_preview_message_id"] = status_msg.id

    final_caption, keyboard, poster_to_use = await _build_final_post_content(
        session, session_id
    )

    if not final_caption:
        return await client.edit_message_text(
            chat_id,
            session["last_preview_message_id"],
            "Could not find details for this movie/series.",
        )

    try:
        if session["photo_mode"] and poster_to_use:
            photo_caption = _truncate_caption(final_caption, 1024)
            if force_resend:
                await client.delete_messages(chat_id, session["last_preview_message_id"])
                sent_message = await client.send_photo(
                    chat_id,
                    photo=poster_to_use,
                    caption=photo_caption,
                    reply_markup=keyboard,
                    reply_to_message_id=session["original_message_id"],
                )
                session["last_preview_message_id"] = sent_message.id
            else:
                await client.edit_message_caption(
                    chat_id,
                    session["last_preview_message_id"],
                    caption=photo_caption,
                    reply_markup=keyboard,
                )
        else:
            text_caption = _truncate_caption(final_caption, 4000)
            text_content = (
                f"<a href='{poster_to_use}'>&#8205;</a>{text_caption}"
                if poster_to_use
                else text_caption
            )
            await client.edit_message_text(
                chat_id,
                session["last_preview_message_id"],
                text_content,
                reply_markup=keyboard,
                link_preview_options=LinkPreviewOptions(
                    is_disabled=False, show_above_text=ABOVE_PREVIEW
                ),
            )
    except MessageNotModified:
        pass
    except Exception as e:
        logger.error(f"Error updating preview: {e}", exc_info=True)


def build_keyboard(session: dict, session_id: int):
    rows = []
    if session.get("buttons"):
        rows.extend(session["buttons"])

    rows.extend([
        [
            InlineKeyboardButton("✏️ Buttons", callback_data=f"post:buttons_menu:{session_id}"),
            InlineKeyboardButton("✏️ Caption", callback_data=f"post:edit_caption:{session_id}"),
            InlineKeyboardButton("🎞️ S/E", callback_data=f"post:set_se:{session_id}"),
        ],
        [
            InlineKeyboardButton("🖼️ Poster", callback_data=f"post:set_poster:{session_id}"),
            InlineKeyboardButton("✨ Templates", callback_data=f"post:templates:{session_id}"),
            InlineKeyboardButton("💧 Watermark", callback_data=f"post:set_watermark:{session_id}"),
        ],
        [
            InlineKeyboardButton("🤖 Rebel Bot", callback_data=f"post:set_bot:{session_id}"),
            InlineKeyboardButton("📢 Customize Channel", callback_data=f"post:set_channel:{session_id}"),
        ],
        [
            InlineKeyboardButton("🗣️ Languages", callback_data=f"post:languages:{session_id}"),
            InlineKeyboardButton("📺 Qualities", callback_data=f"post:resolutions:{session_id}"),
            InlineKeyboardButton("🌐 OTT", callback_data=f"post:otts:{session_id}"),
        ],
        [
            InlineKeyboardButton(
                f"Mode: {'Photo' if session['photo_mode'] else 'Text'}",
                callback_data=f"post:toggle_preview:{session_id}",
            ),
            InlineKeyboardButton(
                f"Poster: {'Landscape' if session['use_landscape'] else 'Portrait'}",
                callback_data=f"post:toggle_poster:{session_id}",
            ),
        ],
        [
            InlineKeyboardButton("✅ Post", callback_data=f"post:finalize:{session_id}"),
            InlineKeyboardButton("❌ Cancel", callback_data=f"post:cancel:{session_id}"),
        ],
    ])
    return InlineKeyboardMarkup(rows)


# code is created by @bharath_boy for public use so atleast don't remove credits
@Client.on_callback_query(filters.regex(r"^post:"), group=-4)
async def post_callbacks(client: Client, query: CallbackQuery):
    data_parts = query.data.split(":")
    if len(data_parts) < 3 or not data_parts[2].isdigit():
        return await query.answer("Invalid action.", show_alert=True)

    action = data_parts[1]
    session_id = int(data_parts[2])
    extra_data = data_parts[3:]

    if query.from_user.id != session_id:
        return await query.answer("This is not for you!", show_alert=True)

    session = post_sessions.get(session_id)
    if not session:
        await query.answer("Session expired or was cancelled.", show_alert=True)
        try:
            return await query.message.delete()
        except Exception:
            return

    force_resend = False

    if action == "back":
        await query.answer()

    elif action in [
        "languages", "resolutions", "otts", "templates", "buttons_menu", "remove_buttons_menu"
    ]:
        await query.answer()
        if action in MENU_LISTS:
            await show_selection_menu(query, session_id, action)
        elif action == "templates":
            await handle_templates_menu(query, session)
        elif action == "buttons_menu":
            await handle_buttons_menu(query, session_id)
        elif action == "remove_buttons_menu":
            await handle_remove_buttons_menu(query, session)
        return

    elif action in ["sl", "sr", "so"]:
        await query.answer()
        if not extra_data or not extra_data[0].isdigit():
            return
        idx = int(extra_data[0])
        menu_map = {"sl": "languages", "sr": "resolutions", "so": "otts"}
        menu_type = menu_map[action]
        items, key, _, _ = MENU_LISTS[menu_type]
        if 0 <= idx < len(items):
            item = items[idx]
            if item in session[key]:
                session[key].remove(item)
            else:
                session[key].append(item)
            await show_selection_menu(query, session_id, menu_type)
        return

    else:
        if action == "edit_buttons":
            await handle_edit_buttons(client, query, session)
        elif action == "add_get_files":
            await handle_add_get_files(session)
            await query.answer("✅ 'Get Files' button added!")
        elif action == "edit_caption":
            await handle_edit_caption(client, query, session)
        elif action == "set_se":
            await handle_set_season_episode(client, query, session)
        elif action == "set_poster":
            force_resend = await handle_set_poster(client, query, session)
        elif action == "set_bot":
            await handle_set_bot_mention(client, query, session)
        elif action == "set_channel":
            await handle_set_channel_mention(client, query, session)
        elif action == "remove_button":
            await handle_remove_button(session, extra_data)
            await handle_remove_buttons_menu(query, session)
            return
        elif action == "select_template":
            await handle_select_template(session, extra_data[0])
        elif action == "toggle_preview":
            force_resend = await handle_toggle_preview(query, session)
        elif action == "toggle_poster":
            force_resend = await handle_toggle_poster(session)
        elif action == "set_watermark":
            await handle_set_watermark(client, query, session)
        elif action == "format_lang":
            await handle_format_lang(client, query, session)
        elif action == "format_res":
            await handle_format_res(client, query, session)
        elif action == "format_ott":
            await handle_format_ott(client, query, session)
        elif action == "finalize":
            return await finalize_and_post(client, query, session_id)
        elif action == "cancel":
            return await handle_cancel(client, query, session_id)

    await update_post_preview(client, session_id, query.message.chat.id, force_resend)


# code is created by @bharath_boy for public use so atleast don't remove credits
async def show_selection_menu(query: CallbackQuery, session_id: int, menu_type: str):
    session = post_sessions.get(session_id)
    if not session or menu_type not in MENU_LISTS:
        return

    items, key, prefix, format_action = MENU_LISTS[menu_type]
    selected = session[key]

    buttons = [
        InlineKeyboardButton(
            f"✅ {item}" if item in selected else item,
            callback_data=f"post:{prefix}:{session_id}:{idx}",
        )
        for idx, item in enumerate(items)
    ]
    keyboard = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    keyboard.append([
        InlineKeyboardButton("⚙️ Change Format", callback_data=f"post:{format_action}:{session_id}")
    ])
    keyboard.append([
        InlineKeyboardButton("✅ Done", callback_data=f"post:back:{session_id}")
    ])
    await query.edit_message_reply_markup(InlineKeyboardMarkup(keyboard))


async def get_user_input(client, query, session, prompt_text):
    ask_msg = await client.send_message(
        chat_id=query.message.chat.id,
        text=prompt_text,
        reply_to_message_id=session.get("original_message_id"),
    )
    try:
        response = await client.listen(
            chat_id=query.message.chat.id, user_id=query.from_user.id, timeout=300
        )
        await ask_msg.delete()
        if response:
            await response.delete()
            return response
    except asyncio.TimeoutError:
        await ask_msg.edit("Timeout (5 minutes). The operation was cancelled.")
        await asyncio.sleep(5)
        try:
            await ask_msg.delete()
        except Exception:
            pass
    return None


async def handle_buttons_menu(query, session_id):
    buttons = [
        [InlineKeyboardButton("➕ Add/Edit Layout", callback_data=f"post:edit_buttons:{session_id}")],
        [InlineKeyboardButton("📥 Add 'Get Files' Button", callback_data=f"post:add_get_files:{session_id}")],
        [InlineKeyboardButton("🗑️ Remove a Button", callback_data=f"post:remove_buttons_menu:{session_id}")],
        [InlineKeyboardButton("Back", callback_data=f"post:back:{session_id}")],
    ]
    await query.edit_message_reply_markup(InlineKeyboardMarkup(buttons))


async def handle_edit_buttons(client: Client, query: CallbackQuery, session: dict):
    response = await get_user_input(
        client,
        query,
        session,
        "Send the button layout. Format:\n`Button 1 - URL1 | Button 2 - URL2` (same row)\n`Button 3 - URL3` (new row)",
    )
    if response and response.text:
        new_layout = []
        for row_str in response.text.strip().split("\n"):
            row_btns = [
                InlineKeyboardButton(text.strip(), url=url.strip())
                for btn_str in row_str.split("|")
                if " - " in btn_str
                for text, url in [btn_str.split(" - ", 1)]
            ]
            if row_btns:
                new_layout.append(row_btns)
        session["buttons"] = new_layout


# code is created by @bharath_boy for public use so atleast don't remove credits
async def handle_add_get_files(session):
    movie_details = session["movie_details"]
    if movie_details:
        url = _build_getfile_url(movie_details, session.get("season_episode", ""))
        session["buttons"].append([InlineKeyboardButton("📂 Get Files ", url=url)])


async def handle_edit_caption(client: Client, query: CallbackQuery, session: dict):
    response = await get_user_input(
        client,
        query,
        session,
        "Send the new caption text (HTML supported). Send `/reset` to rebuild from template.",
    )
    if response and response.text:
        session["caption"] = None if response.text == "/reset" else response.text


async def handle_set_season_episode(client: Client, query: CallbackQuery, session: dict):
    prompt = (
        "Send the Season / Episode info (e.g. `S01: E01-E08`, `S01 EP(01-08)`, `Season 2`, `S03E05`).\n"
        "• Send `/clear` to remove it."
    )
    response = await get_user_input(client, query, session, prompt)
    if response and response.text:
        text = response.text.strip()
        session["season_episode"] = "" if text == "/clear" else text
        session["caption"] = None


async def handle_set_bot_mention(client: Client, query: CallbackQuery, session: dict):
    prompt = (
        "Send the bot mention or username (e.g. `@pakhirrobot`,`@RebelSearchRoBot`,`@RebelSearchBot`).\n"
        "• Send `/clear` to remove it."
    )
    response = await get_user_input(client, query, session, prompt)
    if response and response.text:
        text = response.text.strip()
        session["bot_mention"] = "" if text == "/clear" else text


async def handle_set_channel_mention(client: Client, query: CallbackQuery, session: dict):
    prompt = (
        "Send the channel mention or username (e.g. `@pakhirupdates`, `@pakhirrobot`, `@Rebel_CR`).\n"
        "• Send `/clear` to remove it."
    )
    response = await get_user_input(client, query, session, prompt)
    if response and response.text:
        text = response.text.strip()
        session["channel_mention"] = "" if text == "/clear" else text


async def handle_set_poster(client: Client, query: CallbackQuery, session: dict):
    response = await get_user_input(
        client,
        query,
        session,
        "Send a custom poster photo or an image URL. Send `/reset` to use the default poster.",
    )
    if response:
        if response.photo:
            session["custom_poster"] = response.photo.file_id
            if not session["photo_mode"]:
                session["photo_mode"] = True
                await query.answer(
                    "Switched to Photo mode as you uploaded a custom poster.", show_alert=True
                )
        elif response.text and response.text.startswith(("http://", "https://")):
            session["custom_poster"] = response.text.strip()
        elif response.text and response.text.strip() == "/reset":
            session["custom_poster"] = None
    return True


async def handle_set_watermark(client, query, session):
    prompt_text = (
        "Send the watermark text (HTML supported).\n\n"
        "• Send `/reset` to remove the watermark.\n"
        "• Send `/default` to use the default watermark."
    )
    response = await get_user_input(client, query, session, prompt_text)
    if response and response.text:
        if response.text == "/reset":
            session["watermark"] = ""
        elif response.text == "/default":
            session["watermark"] = DEFAULT_WATERMARK
        else:
            session["watermark"] = response.text


# code is created by @bharath_boy for public use so atleast don't remove credits
async def handle_format_lang(client, query, session):
    response = await get_user_input(
        client,
        query,
        session,
        "Send the format for languages. Use `{langs}` as placeholder. `/reset` for default.\n\nCurrent: "
        + session["lang_format"],
    )
    if response and response.text:
        session["lang_format"] = (
            LANGUAGES_FORMAT if response.text == "/reset" else response.text
        )


async def handle_format_res(client, query, session):
    response = await get_user_input(
        client,
        query,
        session,
        "Send the format for qualities. Use `{resolutions}` as placeholder. `/reset` for default.\n\nCurrent: "
        + session["res_format"],
    )
    if response and response.text:
        session["res_format"] = (
            RESOLUTIONS_FORMAT if response.text == "/reset" else response.text
        )


async def handle_format_ott(client, query, session):
    response = await get_user_input(
        client,
        query,
        session,
        "Send the format for OTT. Use `{otts}` as placeholder. `/reset` for default.\n\nCurrent: "
        + session["ott_format"],
    )
    if response and response.text:
        session["ott_format"] = OTT_FORMAT if response.text == "/reset" else response.text


async def handle_templates_menu(query, session):
    buttons = []
    for name in TEMPLATES:
        text = f"✅ {name}" if session.get("active_template") == name else name
        buttons.append([
            InlineKeyboardButton(
                text, callback_data=f"post:select_template:{query.from_user.id}:{name}"
            )
        ])
    buttons.append([InlineKeyboardButton("Back", callback_data=f"post:back:{query.from_user.id}")])
    await query.edit_message_reply_markup(InlineKeyboardMarkup(buttons))


async def handle_select_template(session, template_name):
    if template_name in TEMPLATES:
        session["active_template"] = template_name
        session["caption"] = None


# code is created by @bharath_boy for public use so atleast don't remove credits
async def handle_remove_buttons_menu(query, session):
    buttons = []
    for i, row in enumerate(session["buttons"]):
        for j, btn in enumerate(row):
            buttons.append([
                InlineKeyboardButton(
                    f"❌ {btn.text}",
                    callback_data=f"post:remove_button:{query.from_user.id}:{i}:{j}",
                )
            ])
    if not buttons:
        buttons.append([InlineKeyboardButton("No buttons to remove", callback_data="noop")])
    buttons.append([InlineKeyboardButton("Back", callback_data=f"post:back:{query.from_user.id}")])
    await query.edit_message_reply_markup(InlineKeyboardMarkup(buttons))


async def handle_remove_button(session, extra_data):
    try:
        row_i, col_i = int(extra_data[0]), int(extra_data[1])
        session["buttons"][row_i].pop(col_i)
        if not session["buttons"][row_i]:
            session["buttons"].pop(row_i)
    except (IndexError, ValueError):
        logger.warning("Tried to remove a button that does not exist.")


async def handle_toggle_preview(query: CallbackQuery, session: dict):
    if session.get("custom_poster") and not session["custom_poster"].startswith(("http://", "https://")):
        await query.answer(
            "Cannot switch to Text mode with an uploaded photo.", show_alert=True
        )
        return False
    session["photo_mode"] = not session["photo_mode"]
    return True


async def handle_toggle_poster(session):
    session["use_landscape"] = not session["use_landscape"]
    return True


async def handle_cancel(client: Client, query: CallbackQuery, session_id: int, _=None):
    if session := post_sessions.pop(session_id, None):
        if session.get("last_preview_message_id"):
            try:
                await client.delete_messages(
                    query.message.chat.id, session["last_preview_message_id"]
                )
            except Exception:
                pass
    target_msg = query.message.reply_to_message or query.message
    await target_msg.reply_text("Post creation cancelled.")


async def finalize_and_post(client: Client, query: CallbackQuery, session_id: int, _=None):
    session = post_sessions.get(session_id)
    if not session:
        logger.warning(f"Finalize called for expired/invalid session_id: {session_id}")
        return

    target_msg = query.message.reply_to_message or query.message
    status_msg = await target_msg.reply_text("<i>Finalizing and posting...</i>")

    final_caption, _, poster_to_use = await _build_final_post_content(session, session_id)
    final_keyboard = InlineKeyboardMarkup(session["buttons"]) if session["buttons"] else None

    if not final_caption:
        logger.error(
            f"Failed to fetch movie details for '{session['movie_name']}' during finalization."
        )
        return await status_msg.edit("Could not fetch movie details to post. Aborting.")

    mode = "Photo" if session["photo_mode"] and poster_to_use else "Text"
    try:
        if mode == "Photo":
            await client.send_photo(
                chat_id=MOVIE_UPDATE_CHANNEL,
                photo=poster_to_use,
                caption=_truncate_caption(final_caption, 1024),
                reply_markup=final_keyboard,
            )
        else:
            text_caption = _truncate_caption(final_caption, 4000)
            text_content = (
                f"<a href='{poster_to_use}'>&#8205;</a>{text_caption}"
                if poster_to_use
                else text_caption
            )
            await client.send_message(
                chat_id=MOVIE_UPDATE_CHANNEL,
                text=text_content,
                reply_markup=final_keyboard,
                link_preview_options=LinkPreviewOptions(
                    is_disabled=False, show_above_text=ABOVE_PREVIEW
                ),
            )

        post_sessions.pop(session_id, None)
        if session.get("last_preview_message_id"):
            try:
                await client.delete_messages(
                    query.message.chat.id, session["last_preview_message_id"]
                )
            except Exception:
                pass

        await status_msg.edit("✅ Post has been sent to the update channel.")
        logger.info(f"Successfully posted '{session['movie_name']}' to the update channel.")

    except MessageTooLong:
        error_text = (
            "<b>Post Failed</b>\n\n"
            "The final caption is too long for Telegram (1024 chars for photos, 4096 for text)."
        )
        await status_msg.edit(error_text)
        logger.error(f"Failed to post '{session['movie_name']}': MessageTooLong.", exc_info=True)
    except Exception as e:
        error_text = f"Failed to post to update channel.\n<b>Error:</b> <code>{_escape_html(e)}</code>"
        await status_msg.edit(error_text)
        logger.error(
            f"Unexpected error posting '{session['movie_name']}':", exc_info=True
        )
