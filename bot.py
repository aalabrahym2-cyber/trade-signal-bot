import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from analyzer import scan_all_pairs
from config import (
    CHAT_ID,
    DEFAULT_PAYOUT,
    INITIAL_BALANCE,
    MAX_DAILY_LOSS,
    MAX_DAILY_PROFIT,
    MAX_DAILY_TRADES,
    OTC_WATCHLIST,
    PAIRS,
    PLATFORM_NAME,
    TELEGRAM_BOT_TOKEN,
    TRADE_AMOUNT,
)

payouts_state = {pair: DEFAULT_PAYOUT for pair in PAIRS}
daily_stats = {
    "balance": INITIAL_BALANCE,
    "pnl": 0.0,
    "trades": 0,
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        f"أهلاً بك في بوت إشارات {PLATFORM_NAME}\n\n"
        "الأوامر المتاحة:\n"
        "/scan - فحص الأزواج وإرسال إشارة\n"
        "/status - عرض الرصيد وإدارة رأس المال\n"
        "/otc - قائمة أزواج OTC للمراقبة"
    )
    await update.message.reply_text(text)


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        f"المنصة: {PLATFORM_NAME}\n"
        f"الرصيد الحالي: {daily_stats['balance']:.2f}$\n"
        f"ربح/خسارة اليوم: {daily_stats['pnl']:+.2f}$\n"
        f"الصفقات المنفذة: {daily_stats['trades']}/{MAX_DAILY_TRADES}\n"
        f"حجم الصفقة: {TRADE_AMOUNT:.2f}$\n"
        f"حد الخسارة اليومي: -{MAX_DAILY_LOSS:.2f}$\n"
        f"حد الربح اليومي: +{MAX_DAILY_PROFIT:.2f}$"
    )
    await update.message.reply_text(text)


async def otc(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    pairs_list = "\n".join(f"- {p}" for p in OTC_WATCHLIST)
    await update.message.reply_text(
        f"أزواج OTC (للمراقبة فقط بدون ربط بيانات حية):\n{pairs_list}"
    )


async def scan(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if daily_stats["trades"] >= MAX_DAILY_TRADES:
        await update.message.reply_text("تم الوصول إلى الحد الأقصى للصفقات اليومية.")
        return
    if daily_stats["pnl"] <= -MAX_DAILY_LOSS:
        await update.message.reply_text("تم الوصول إلى حد الخسارة اليومي.")
        return
    if daily_stats["pnl"] >= MAX_DAILY_PROFIT:
        await update.message.reply_text("تم الوصول إلى حد الربح اليومي.")
        return

    await update.message.reply_text("جاري فحص الأزواج...")
    results = await asyncio.to_thread(scan_all_pairs, payouts_state)
    actionable = [r for r in results if r.get("signal") in ("CALL", "PUT")]

    if not actionable:
        await update.message.reply_text("لا توجد إشارة واضحة حالياً (WAIT).")
        return

    best = max(actionable, key=lambda x: x.get("win_rate", 0))
    msg = (
        f"إشارة {PLATFORM_NAME}\n"
        f"الزوج: {best['pair']}\n"
        f"الاتجاه: {best['signal']}\n"
        f"المدة: {best['expiry']}\n"
        f"RSI: {best['rsi']}\n"
        f"نسبة النجاح التاريخية: {best['win_rate']}%\n"
        f"العائد: {best['payout']}%\n"
        f"السعر: {best['price']}"
    )
    await update.message.reply_text(msg)


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("يرجى ضبط متغير البيئة TELEGRAM_BOT_TOKEN قبل التشغيل.")

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("otc", otc))
    app.add_handler(CommandHandler("scan", scan))

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
