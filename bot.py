import os
import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from downloader import download_single, download_playlist_zip
from premium import is_premium, get_plan, setup_payments, load_data

BOT_TOKEN = os.getenv("BOT_TOKEN")
neonpay = None


def is_playlist(url: str) -> bool:
    return "list=" in url or "/playlist" in url


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    plan = get_plan(update.effective_user.id)
    await update.message.reply_text(
        f"Plan: {plan}\n"
        "/video <url> — download video\n"
        "/audio <url> — extract MP3\n"
        "/plans — view premium plans\n"
        "/myplan — check your plan\n"
        "/premium_list — list premium users (admin)"
    )


async def plans(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    d = load_data()
    text = "**Premium Plans**\n\n"
    for pid, p in d["plans"].items():
        text += f"• {p['name']} — {p['price']} Stars / {p['days']} days\n"
    text += "• Lifetime — 500 Stars\n\nUse /buy <plan_id> to purchase."
    await update.message.reply_text(text, parse_mode="Markdown")


async def buy(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        return await update.message.reply_text("Usage: /buy basic|pro|lifetime")
    plan_id = ctx.args[0]
    if plan_id not in ("basic", "pro", "lifetime"):
        return await update.message.reply_text("Invalid plan")
    await neonpay.send_payment(update.effective_user.id, plan_id)


async def myplan(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Your plan: **{get_plan(update.effective_user.id)}**",
        parse_mode="Markdown",
    )


async def premium_list(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    admin = int(os.getenv("ADMIN_ID", "0"))
    if update.effective_user.id != admin:
        return await update.message.reply_text("Admin only.")
    d = load_data()
    lines = [
        f"`{uid}` — {u.get('plan')} — {u.get('expires', 'lifetime')}"
        for uid, u in d["users"].items()
    ]
    await update.message.reply_text(
        "Premium users:\n" + ("\n".join(lines[:50]) or "None")
    )


async def handle_url(update: Update, ctx: ContextTypes.DEFAULT_TYPE, audio: bool = False):
    url = update.message.text.strip()
    if "youtube.com" not in url and "youtu.be" not in url:
        return await update.message.reply_text("Send a YouTube link.")
    premium = is_premium(update.effective_user.id)
    playlist = is_playlist(url)

    if playlist and not premium:
        return await update.message.reply_text(
            "Playlist download is premium only. Use /plans to upgrade."
        )

    msg = await update.message.reply_text("Processing...")
    try:
        if playlist:
            path = await asyncio.to_thread(download_playlist_zip, url, audio)
            with open(path, "rb") as f:
                await update.message.reply_document(document=f, filename="playlist.zip")
        else:
            path = await asyncio.to_thread(download_single, url, audio)
            with open(path, "rb") as f:
                if audio:
                    await update.message.reply_audio(audio=f)
                else:
                    await update.message.reply_video(video=f)
        await msg.edit_text("Done ✅")
    except Exception as e:
        await msg.edit_text(f"Failed: {str(e)[:150]}")


async def video_cmd(u, c):
    await handle_url(u, c, False)


async def audio_cmd(u, c):
    if not c.args:
        return await u.message.reply_text("Usage: /audio <url>")
    u.message.text = c.args[0]
    await handle_url(u, c, True)


def main():
    global neonpay
    app = Application.builder().token(BOT_TOKEN).build()
    # ✅ setup_payments internally calls create_neonpay(application)
    neonpay = setup_payments(app)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("plans", plans))
    app.add_handler(CommandHandler("buy", buy))
    app.add_handler(CommandHandler("myplan", myplan))
    app.add_handler(CommandHandler("premium_list", premium_list))
    app.add_handler(CommandHandler("video", video_cmd))
    app.add_handler(CommandHandler("audio", audio_cmd))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, lambda u, c: handle_url(u, c, False))
    )
    app.run_polling()


if __name__ == "__main__":
    main()
