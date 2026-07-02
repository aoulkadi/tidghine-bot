"""
بوت تيليغرام للتحكم بمحتوى موقع تيدغين (إضافة/حذف/عرض المنتجات)
------------------------------------------------------------
"""

import json
import os
import threading
from flask import Flask, jsonify
from flask_cors import CORS
from telegram import Update, ReplyKeyboardRemove
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ConversationHandler,
    ContextTypes, filters
)

BOT_TOKEN = "8950032098:AAHtUWyoRu0Fx2s1ffuGECvNr71lDyOSwj4"
PASSWORD = "tidghinebrand2026"
DATA_FILE = os.path.join(os.path.dirname(__file__), "products.json")
AUTH_FILE = os.path.join(os.path.dirname(__file__), "authorized_users.json")
PORT = int(os.environ.get("PORT", 5000))

ASK_PASSWORD, ADD_NAME, ADD_DESC, ADD_PRICE = range(4)

def load_authorized():
    if os.path.exists(AUTH_FILE):
        with open(AUTH_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def save_authorized(users):
    with open(AUTH_FILE, "w", encoding="utf-8") as f:
        json.dump(list(users), f)

authorized_users = load_authorized()

def load_products():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_products(products):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False, indent=2)

def next_id(products):
    return (max([p["id"] for p in products], default=0)) + 1

app = Flask(__name__)
CORS(app)

@app.route("/products.json")
def serve_products():
    return jsonify(load_products())

@app.route("/")
def health():
    return "تيدغين بوت شغّال"

def run_flask():
    app.run(host="0.0.0.0", port=PORT)

def is_authorized(user_id: int) -> bool:
    return user_id in authorized_users

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if is_authorized(user_id):
        await update.message.reply_text(
            "أهلاً بك مجدداً في لوحة تحكم تيدغين\n\n"
            "/add — إضافة منتج جديد\n"
            "/list — عرض كل المنتجات\n"
            "/delete <رقم> — حذف منتج\n"
            "/cancel — إلغاء أي عملية جارية"
        )
        return ConversationHandler.END
    await update.message.reply_text("مرحباً بك في بوت تيدغين. أدخل كلمة السر:")
    return ASK_PASSWORD

async def check_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text.strip() == PASSWORD:
        authorized_users.add(update.effective_user.id)
        save_authorized(authorized_users)
        await update.message.reply_text(
            "تم التحقق بنجاح\n\n"
            "/add — إضافة منتج جديد\n"
            "/list — عرض كل المنتجات\n"
            "/delete <رقم> — حذف منتج"
        )
        return ConversationHandler.END
    await update.message.reply_text("كلمة السر غير صحيحة، حاول مجدداً:")
    return ASK_PASSWORD

async def guard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not is_authorized(update.effective_user.id):
        await update.message.reply_text("لست مصرّحاً لك. اكتب /start وأدخل كلمة السر أولاً.")
        return False
    return True

async def add_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await guard(update, context):
        return ConversationHandler.END
    await update.message.reply_text("اسم المنتج؟", reply_markup=ReplyKeyboardRemove())
    return ADD_NAME

async def add_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text("الوصف؟")
    return ADD_DESC

async def add_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["desc"] = update.message.text.strip()
    await update.message.reply_text("السعر؟ (مثال: 450 درهم)")
    return ADD_PRICE

async def add_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    products = load_products()
    new_product = {
        "id": next_id(products),
        "name": context.user_data["name"],
        "desc": context.user_data["desc"],
        "price": update.message.text.strip(),
    }
    products.append(new_product)
    save_products(products)
    await update.message.reply_text(
        f"تمت إضافة المنتج رقم {new_product['id']}: {new_product['name']}\n"
        f"سيظهر في الموقع خلال ثوانٍ."
    )
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("تم الإلغاء.")
    return ConversationHandler.END

async def list_products(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await guard(update, context):
        return
    products = load_products()
    if not products:
        await update.message.reply_text("لا توجد منتجات حالياً.")
        return
    lines = [f"#{p['id']} — {p['name']} — {p['price']}" for p in products]
    await update.message.reply_text("\n".join(lines))

async def delete_product(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await guard(update, context):
        return
    if not context.args:
        await update.message.reply_text("استخدم: /delete رقم_المنتج")
        return
    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("الرقم غير صالح.")
        return
    products = load_products()
    filtered = [p for p in products if p["id"] != target_id]
    if len(filtered) == len(products):
        await update.message.reply_text(f"لم أجد منتجاً بالرقم {target_id}.")
        return
    save_products(filtered)
    await update.message.reply_text(f"تم حذف المنتج رقم {target_id}")

def main():
    if not os.path.exists(DATA_FILE):
        save_products([])

    application = Application.builder().token(BOT_TOKEN).build()

    auth_conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={ASK_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, check_password)]},
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    add_conv = ConversationHandler(
        entry_points=[CommandHandler("add", add_start)],
        states={
            ADD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_name)],
            ADD_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_desc)],
            ADD_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_price)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    application.add_handler(auth_conv)
    application.add_handler(add_conv)
    application.add_handler(CommandHandler("list", list_products))
    application.add_handler(CommandHandler("delete", delete_product))

    threading.Thread(target=run_flask, daemon=True).start()

    print("البوت شغّال...")
    application.run_polling()

if __name__ == "__main__":
    main()
