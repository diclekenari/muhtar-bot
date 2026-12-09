import os
import importlib.util
from threading import Thread
from flask import Flask
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = os.environ.get("BOT_TOKEN", "")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "1408639693"))

app = Flask(__name__)

@app.route('/')
def home():
    return f"Muhtar Gorev Basinda! Yuklu Anket: {len(ANKETLER)}"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

Thread(target=run_web, daemon=True).start()

bot = telebot.TeleBot(TOKEN)

ANKETLER = {}
ANKET_DIR = "anketler"

def anketleri_yukle():
    ANKETLER.clear()
    if os.path.exists(ANKET_DIR):
        for filename in sorted(os.listdir(ANKET_DIR)):
            if filename.endswith(".py") and not filename.startswith("__"):
                filepath = os.path.join(ANKET_DIR, filename)
                mod_name = filename[:-3]
                spec = importlib.util.spec_from_file_location(mod_name, filepath)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if hasattr(module, "ANKET"):
                    ANKETLER[mod_name] = {
                        "data": module.ANKET,
                        "analiz_et": getattr(module, "analiz_et", None)
                    }

anketleri_yukle()

active_polls = {}
group_members = {}

def track_member(chat_id, user):
    if user.is_bot:
        return
    group_members.setdefault(chat_id, {})[user.id] = {
        "id": user.id,
        "name": user.first_name,
        "username": user.username
    }

@bot.message_handler(commands=['muhtar'])
def muhtar_panel(message):
    if message.from_user.id != ADMIN_ID:
        return

    if message.chat.type == "private":
        bot.reply_to(message, "⚠️ Muhtarlık panelini sandık kuracağın **grupta** çalıştırmalısın!", parse_mode="Markdown")
        return

    anketleri_yukle()
    chat_id = message.chat.id
    markup = InlineKeyboardMarkup(row_width=1)

    if chat_id in active_polls:
        markup.add(InlineKeyboardButton("🛑 Aktif Anketi Bitir & Fişle", callback_data="adm|finish"))
        markup.add(InlineKeyboardButton("🗑️ Anketi İptal Et (Sonuçsuz)", callback_data="adm|cancel"))
        text = "🎩 **MUHTARLIK KONTROL PANELİ**\n\nŞu an grupta devam eden bir yoklama var. Ne yapmak istersin?"
    else:
        if not ANKETLER:
            bot.reply_to(message, "⚠️ `anketler` klasöründe henüz hiç anket bulunamadı!", parse_mode="Markdown")
            return
        for key, val in ANKETLER.items():
            title = val["data"]["title"]
            markup.add(InlineKeyboardButton(f"📢 Yayınla: {title}", callback_data=f"adm|pub|{key}"))
        text = "🎩 **MUHTARLIK KONTROL PANELİ**\n\nGruba pinlemek istediğin dönemsel yoklamayı seç:"

    bot.reply_to(message, text, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data.startswith(("adm|", "poll|")))
def handle_callbacks(call):
    parts = call.data.split("|")
    prefix = parts[0]
    chat_id = call.message.chat.id
    user = call.from_user
    track_member(chat_id, user)

    if prefix == "adm":
        if user.id != ADMIN_ID:
            bot.answer_callback_query(call.id, "⛔ Mührü sadece Muhtar (Admin) basabilir!", show_alert=True)
            return

        action = parts[1]

        if action == "pub":
            anket_key = parts[2]
            if chat_id in active_polls:
                bot.answer_callback_query(call.id, "Zaten aktif bir anket var!", show_alert=True)
                return

            active_polls[chat_id] = {
                "anket_key": anket_key,
                "hub_msg_id": None,
                "participants": {}
            }

            try:
                bot.delete_message(chat_id, call.message.message_id)
            except Exception:
                pass

            hub_text = build_hub_text(chat_id)
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("🗳️ Sandığa Git / Sorularımı Gör", callback_data="poll|join"))

            sent = bot.send_message(chat_id, hub_text, reply_markup=markup, parse_mode="Markdown")
            active_polls[chat_id]["hub_msg_id"] = sent.message_id

            try:
                bot.pin_chat_message(chat_id, sent.message_id, disable_notification=False)
            except Exception as e:
                print(f"Pinleme hatası: {e}")

            bot.answer_callback_query(call.id, "✅ Anket yayınlandı ve gruba sabitlendi!")

        elif action == "cancel":
            if chat_id in active_polls:
                hub_id = active_polls[chat_id]["hub_msg_id"]
                try:
                    bot.unpin_chat_message(chat_id, hub_id)
                except Exception:
                    pass
                del active_polls[chat_id]
            bot.edit_message_text("❌ Aktif anket Muhtar tarafından iptal edildi.", chat_id, call.message.message_id)

        elif action == "finish":
            if chat_id not in active_polls:
                bot.answer_callback_query(call.id, "Aktif anket bulunamadı.", show_alert=True)
                return

            poll_state = active_polls[chat_id]
            anket_key = poll_state["anket_key"]
            hub_id = poll_state["hub_msg_id"]
            participants = poll_state["participants"]

            try:
                bot.unpin_chat_message(chat_id, hub_id)
                bot.edit_message_text("🔒 **Bu yoklama Muhtar tarafından kapatılmıştır.**", chat_id, hub_id, parse_mode="Markdown")
            except Exception:
                pass

            try:
                bot.delete_message(chat_id, call.message.message_id)
            except Exception:
                pass

            analiz_fn = ANKETLER[anket_key]["analiz_et"]
            title = ANKETLER[anket_key]["data"]["title"]

            if not participants:
                final_report = f"📢 **{title} SONUÇLANDI**\n\nKimse sandığa gitmemiş! Mahalle komple uyuyor."
            elif analiz_fn:
                final_report = f"📢 **{title} — SONUÇLAR**\n\n" + analiz_fn(participants)
            else:
                final_report = f"📢 **{title} — KATILIM ÖZETİ**\n\n"
                for p in participants.values():
                    final_report += f"👤 **{p['name']}**: {' -> '.join(p['answers'])}\n"

            del active_polls[chat_id]

            report_msg = bot.send_message(chat_id, final_report, parse_mode="Markdown")
            try:
                bot.pin_chat_message(chat_id, report_msg.message_id, disable_notification=False)
            except Exception as e:
                print(f"Sonuç pinleme hatası: {e}")

            bot.answer_callback_query(call.id, "✅ Sonuçlar yayınlandı ve pinlendi!")

    elif prefix == "poll":
        if chat_id not in active_polls:
            bot.answer_callback_query(call.id, "⚠️ Bu anket artık aktif değil.", show_alert=True)
            return

        poll_state = active_polls[chat_id]
        anket_data = ANKETLER[poll_state["anket_key"]]["data"]
        sub_action = parts[1]

        if sub_action == "join":
            p = poll_state["participants"].get(user.id)
            if p and p["done"]:
                bot.answer_callback_query(call.id, "✅ Sen oyunu zaten kullandın! Sonuç için Muhtar'ı bekle.", show_alert=True)
                return

            if not p:
                p = {
                    "name": user.first_name,
                    "step_node": anket_data["start"],
                    "answers": [],
                    "tags": [],
                    "done": False
                }
                poll_state["participants"][user.id] = p

            send_user_question(chat_id, user.id, p["name"], anket_data, p["step_node"])
            bot.answer_callback_query(call.id, "Sorun ekrana getirildi!")

        elif sub_action == "ans":
            target_uid = int(parts[2])
            if user.id != target_uid:
                bot.answer_callback_query(call.id, "⚠️ Başkasının pusulasına mühür basamazsın! Ana mesajdan kendi pusulanı aç.", show_alert=True)
                return

            p = poll_state["participants"].get(user.id)
            if not p or p["done"]:
                bot.answer_callback_query(call.id, "Oyun zaten tamamlanmış.", show_alert=True)
                return

            node_id = parts[3]
            opt_idx = int(parts[4])

            node = anket_data["nodes"][node_id]
            chosen_opt = node["options"][opt_idx]
            opt_text = chosen_opt[0]
            next_node = chosen_opt[1]
            tag = chosen_opt[2] if len(chosen_opt) > 2 else ""

            p["answers"].append(opt_text)
            if tag:
                p["tags"].append(tag)

            if next_node == "son" or next_node not in anket_data["nodes"]:
                p["done"] = True
                p["step_node"] = "son"
                done_text = (
                    f"✅ **{p['name']}** oy pusulasını sandığa attı!\n"
                    f"📝 **Tercihleri:** {' ➔ '.join(p['answers'])}"
                )
                bot.edit_message_text(done_text, chat_id, call.message.message_id, parse_mode="Markdown")
                update_hub_message(chat_id)
                bot.answer_callback_query(call.id, "Mühür basıldı! Tercihlerin kaydedildi.")
            else:
                p["step_node"] = next_node
                edit_user_question(chat_id, call.message.message_id, user.id, p["name"], anket_data, next_node)
                bot.answer_callback_query(call.id, "Cevap kaydedildi, sıradaki soruya geçildi!")

def send_user_question(chat_id, user_id, user_name, anket_data, node_id):
    node = anket_data["nodes"][node_id]
    markup = InlineKeyboardMarkup(row_width=1)
    for idx, opt in enumerate(node["options"]):
        cb = f"poll|ans|{user_id}|{node_id}|{idx}"
        markup.add(InlineKeyboardButton(opt[0], callback_data=cb))

    text = f"🗳️ **Oy Pusulası: {user_name}**\n\n{node['text']}"
    bot.send_message(chat_id, text, reply_markup=markup, parse_mode="Markdown")

def edit_user_question(chat_id, message_id, user_id, user_name, anket_data, node_id):
    node = anket_data["nodes"][node_id]
    markup = InlineKeyboardMarkup(row_width=1)
    for idx, opt in enumerate(node["options"]):
        cb = f"poll|ans|{user_id}|{node_id}|{idx}"
        markup.add(InlineKeyboardButton(opt[0], callback_data=cb))

    text = f"🗳️ **Oy Pusulası: {user_name}**\n\n{node['text']}"
    bot.edit_message_text(text, chat_id, message_id, reply_markup=markup, parse_mode="Markdown")

def build_hub_text(chat_id):
    poll_state = active_polls[chat_id]
    anket_data = ANKETLER[poll_state["anket_key"]]["data"]
    participants = poll_state["participants"]

    completed = [p["name"] for p in participants.values() if p["done"]]
    in_progress = [p["name"] for p in participants.values() if not p["done"]]

    text = (
        f"📢 **MUHTARLIK YOKLAMASI BAŞLADI!**\n"
        f"📌 **{anket_data['title']}**\n"
        f"*{anket_data.get('description', '')}*\n\n"
        f"✅ **Oyunu Tamamlayanlar ({len(completed)}):** {', '.join(completed) if completed else 'Henüz yok'}\n"
    )
    if in_progress:
        text += f"⏳ **Sandık Başındakiler:** {', '.join(in_progress)}\n"

    text += "\n👇 *Katılmak için aşağıdaki butona bas, herkesin cevabı şeffafça burada görünecek!*"
    return text

def update_hub_message(chat_id):
    if chat_id not in active_polls:
        return
    hub_id = active_polls[chat_id]["hub_msg_id"]
    if not hub_id:
        return
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🗳️ Sandığa Git / Sorularımı Gör", callback_data="poll|join"))
    try:
        bot.edit_message_text(build_hub_text(chat_id), chat_id, hub_id, reply_markup=markup, parse_mode="Markdown")
    except Exception:
        pass

@bot.message_handler(func=lambda message: True)
def catch_all(message):
    if message.chat.type in ["group", "supergroup"]:
        track_member(message.chat.id, message.from_user)

print("Muhtar baslatiliyor...")
bot.infinity_polling(timeout=10, long_polling_timeout=5, skip_pending=True)
