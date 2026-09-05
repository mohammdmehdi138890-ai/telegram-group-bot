import logging
import os
import threading
from datetime import timedelta

from flask import Flask
from telegram import Update, ChatPermissions
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

# ------------------------------------------------------------------
# یه سرور وب کوچیک فقط برای اینکه Render فکر کنه این یه Web Service
# است (پلن رایگان Render فقط به Web Service میده، نه Background Worker)
# ------------------------------------------------------------------
web_app = Flask(__name__)


@web_app.route("/")
def home():
    return "ربات روشنه و کار می‌کنه ✅"


def run_web_server():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port)

# ------------------------------------------------------------------
# تنظیمات
# ------------------------------------------------------------------
BOT_TOKEN = os.environ.get("BOT_TOKEN", "TOKEN_KHODETO_INJA_BEZAR")

# فقط این آیدی عددی اجازه‌ی اجرای دستورات ربات رو داره
OWNER_ID = int(os.environ.get("OWNER_ID", "6283311763"))

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# تعداد اخطارها برای هر کاربر (در حافظه؛ با ری‌استارت پاک میشه)
warnings = {}


# ------------------------------------------------------------------
# توابع کمکی
# ------------------------------------------------------------------
async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """چک می‌کنه فرستنده دستور، مالک ربات هست یا نه (فقط OWNER_ID مجازه)"""
    user = update.effective_user
    return user.id == OWNER_ID


def get_target_user(update: Update):
    """کاربر هدف رو از روی ریپلای پیدا می‌کنه"""
    if update.message.reply_to_message:
        return update.message.reply_to_message.from_user
    return None


# ------------------------------------------------------------------
# دستورات
# ------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سلام! من ربات مدیریت گروه هستم.\n"
        "دستورات: /ban /kick /mute /unmute /warn /help"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "📋 دستورات ربات (فقط برای صاحب ربات):\n\n"
        "🔴 /ban — روی پیام کاربر ریپلای کن و بزن (بن دائم)\n"
        "🟠 /kick — روی پیام کاربر ریپلای کن و بزن (حذف، امکان جوین مجدد)\n"
        "🔇 /mute [دقیقه] — سکوت کاربر (ریپلای کن). اگه دقیقه ندی، نامحدود میشه\n"
        "🔊 /unmute — رفع سکوت (ریپلای کن)\n"
        "⚠️ /warn — اخطار به کاربر (ریپلای کن). ۳ اخطار = بن خودکار\n"
    )
    await update.message.reply_text(text)


async def ban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ فقط صاحب ربات می‌تونه این کارو انجام بده.")
        return

    target = get_target_user(update)
    if not target:
        await update.message.reply_text("❗ باید روی پیام کاربر مورد نظر ریپلای کنی.")
        return

    chat_id = update.effective_chat.id
    await context.bot.ban_chat_member(chat_id, target.id)
    await update.message.reply_text(f"🔴 {target.first_name} بن شد.")


async def kick_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ فقط صاحب ربات می‌تونه این کارو انجام بده.")
        return

    target = get_target_user(update)
    if not target:
        await update.message.reply_text("❗ باید روی پیام کاربر مورد نظر ریپلای کنی.")
        return

    chat_id = update.effective_chat.id
    # بن و آنبن سریع = حذف بدون بن دائم
    await context.bot.ban_chat_member(chat_id, target.id)
    await context.bot.unban_chat_member(chat_id, target.id)
    await update.message.reply_text(f"🟠 {target.first_name} از گروه حذف شد.")


async def mute_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ فقط صاحب ربات می‌تونه این کارو انجام بده.")
        return

    target = get_target_user(update)
    if not target:
        await update.message.reply_text("❗ باید روی پیام کاربر مورد نظر ریپلای کنی.")
        return

    chat_id = update.effective_chat.id
    permissions = ChatPermissions(can_send_messages=False)

    until_date = None
    if context.args:
        try:
            minutes = int(context.args[0])
            until_date = update.message.date + timedelta(minutes=minutes)
        except ValueError:
            await update.message.reply_text("❗ عدد دقیقه رو درست وارد کن. مثال: /mute 30")
            return

    if until_date:
        await context.bot.restrict_chat_member(
            chat_id, target.id, permissions=permissions, until_date=until_date
        )
        await update.message.reply_text(
            f"🔇 {target.first_name} به مدت {minutes} دقیقه سکوت داده شد."
        )
    else:
        await context.bot.restrict_chat_member(chat_id, target.id, permissions=permissions)
        await update.message.reply_text(f"🔇 {target.first_name} سکوت داده شد (نامحدود).")


async def unmute_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ فقط صاحب ربات می‌تونه این کارو انجام بده.")
        return

    target = get_target_user(update)
    if not target:
        await update.message.reply_text("❗ باید روی پیام کاربر مورد نظر ریپلای کنی.")
        return

    chat_id = update.effective_chat.id
    permissions = ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )
    await context.bot.restrict_chat_member(chat_id, target.id, permissions=permissions)
    await update.message.reply_text(f"🔊 سکوت {target.first_name} برداشته شد.")


async def warn_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ فقط صاحب ربات می‌تونه این کارو انجام بده.")
        return

    target = get_target_user(update)
    if not target:
        await update.message.reply_text("❗ باید روی پیام کاربر مورد نظر ریپلای کنی.")
        return

    chat_id = update.effective_chat.id
    key = (chat_id, target.id)
    warnings[key] = warnings.get(key, 0) + 1
    count = warnings[key]

    if count >= 3:
        await context.bot.ban_chat_member(chat_id, target.id)
        await update.message.reply_text(
            f"🔴 {target.first_name} به دلیل رسیدن به ۳ اخطار، بن شد."
        )
        warnings[key] = 0
    else:
        await update.message.reply_text(
            f"⚠️ {target.first_name} اخطار گرفت. ({count}/3)"
        )


# ------------------------------------------------------------------
# اجرای ربات
# ------------------------------------------------------------------
def main():
    # سرور وب رو توی یه ترد جدا اجرا کن تا Render سرویس رو زنده بدونه
    threading.Thread(target=run_web_server, daemon=True).start()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("ban", ban_user))
    app.add_handler(CommandHandler("kick", kick_user))
    app.add_handler(CommandHandler("mute", mute_user))
    app.add_handler(CommandHandler("unmute", unmute_user))
    app.add_handler(CommandHandler("warn", warn_user))

    logger.info("ربات در حال اجراست...")
    app.run_polling()


if __name__ == "__main__":
    main()
