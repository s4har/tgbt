
# ================== БОТ В ОДНОМ ФАЙЛЕ ==================
import asyncio, random, time, json, os
from pyrogram import Client, filters
from pyrogram.enums import ChatType
from pyrogram.types import Message

# ================== CONFIG ==================
API_ID = 36520755          # 👉 сюда свой API_ID
API_HASH = "70c6373b59865192f6d493cdd4a001ed" # 👉 сюда свой API_HASH
SESSION_NAME = "session1"

TARGET_CHATS = [-1002035824875,-1001999706682]  # список ID каналов/групп
REPLY_TO_POSTS = True
REPLY_TO_COMMENTS = True

DAILY_LIMIT_GLOBAL = 50
DAILY_LIMIT_PER_CHAT = 10
CHAT_COOLDOWN = (30, 90)   # задержка между ответами в секундах
POST_DELAY = (10, 30)      # задержка перед комментом к посту

DB_FILE = "state.json"

# ================== STORAGE ==================
def _load():
    if not os.path.exists(DB_FILE): return {}
    with open(DB_FILE, "r", encoding="utf-8") as f:
        try: return json.load(f)
        except: return {}

def _save(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def day_key(): return time.strftime("%Y-%m-%d")

def get_counts(chat_id):
    d = _load(); day = day_key()
    dd = d.get("counts", {}).get(day, {"global":0, "chats":{}})
    return dd["global"], dd["chats"].get(str(chat_id), 0)

def inc_counts(chat_id):
    d = _load(); day = day_key()
    counts = d.setdefault("counts", {}).setdefault(day, {"global":0, "chats":{}})
    counts["global"] += 1
    cid = str(chat_id)
    counts["chats"][cid] = counts["chats"].get(cid, 0) + 1
    _save(d)
    return counts["global"], counts["chats"][cid]

def get_last_time(chat_id):
    d = _load()
    return d.get("last_time", {}).get(str(chat_id), 0.0)

def set_last_time(chat_id, ts):
    d = _load()
    d.setdefault("last_time", {})[str(chat_id)] = ts
    _save(d)

# ================== COMMENT GENERATOR ==================
EMOJI = ["🔥","🎯","🧠","💡","🤝","⚡"]
TEMPLATES = [
    "Лол, все думают, что сложно, а я собрал это за вечер.",
    "Кто реально пробовал? У меня результат вышел неожиданный.",
    "Кто тестил на практике? Там есть нюанс, без него не взлетит.",
    "Тут много мелочи, без неё схема не живая.",
    "Все упускают один шаг — он решает всё.",
    "Я проверил — работает, если знать один момент.",
    "Если зайти не по учебнику — выходит быстрее.",
    "Ну да, все так делают… потом удивляются, что не работает.",
    "Есть нюанс, который решает всё. Без него пусто.",
    "Начал ещё в школе — и нормально зашло.",
]

def fallback_comment():
    return f"{random.choice(TEMPLATES)} {random.choice(EMOJI)}"

async def gen_comment(context: str):
    ctx = context.lower()
    if any(w in ctx for w in ("схема","заработок","деньги","работает","тема","темка","кейс")):
        return f"Проверял сам — реально работает. {random.choice(EMOJI)}"
    if "?" in ctx or any(w in ctx for w in ("как","где","когда","сколько","почему","зачем")):
        return f"Есть нюанс, без него не взлетит. {random.choice(EMOJI)}"
    return fallback_comment()

# ================== BOT LOGIC ==================
client = Client(SESSION_NAME, API_ID, API_HASH)

def within_limits(chat_id):
    g, c = get_counts(chat_id)
    if g >= DAILY_LIMIT_GLOBAL or c >= DAILY_LIMIT_PER_CHAT:
        return False
    cooldown = random.randint(*CHAT_COOLDOWN)
    if time.time() - get_last_time(chat_id) < cooldown:
        return False
    return True

async def safe_reply(msg, text):
    try:
        await msg.reply(text, disable_web_page_preview=True)
        print(f"[REPLY TEXT] {text}")
    except Exception as e:
        print("Ошибка ответа:", e)

@client.on_message(filters.chat(TARGET_CHATS) & filters.channel)
async def on_channel_post(_, message: Message):
    if not REPLY_TO_POSTS:
        print("[POST] skip: REPLY_TO_POSTS=false"); return
    if message.chat.type != ChatType.CHANNEL:
        print(f"[POST] skip: not channel, type={message.chat.type}"); return
    if not message.text:
        print("[POST] skip: no text"); return
    if not within_limits(message.chat.id):
        print("[POST] skip: limits reached or cooldown"); return

    delay = random.randint(*POST_DELAY)
    print(f"[POST] {message.chat.title} id={message.id} delay={delay}s")
    await asyncio.sleep(delay)

    try:
        disc_msg = await client.get_discussion_message(message.chat.id, message.id)
    except Exception as e:
        print("[POST] discussion fetch failed:", e)
        disc_msg = message

    ctx = message.text.replace("\n", " ")
    reply_text = await gen_comment(ctx)
    await safe_reply(disc_msg, reply_text)
    inc_counts(message.chat.id)
    set_last_time(message.chat.id, time.time())
    print(f"[POST] replied to {message.chat.title} id={message.id}")

@client.on_message(filters.chat(TARGET_CHATS) & filters.group)
async def on_comment(_, message: Message):
    if not REPLY_TO_COMMENTS:
        print("[COMMENT] skip: REPLY_TO_COMMENTS=false"); return
    if message.chat.type not in (ChatType.SUPERGROUP, ChatType.GROUP):
        print(f"[COMMENT] skip: not group, type={message.chat.type}"); return
    if not message.text:
        print("[COMMENT] skip: no text"); return
    if message.from_user and message.from_user.is_bot:
        print("[COMMENT] skip: author is bot"); return
    if not within_limits(message.chat.id):
        print("[COMMENT] skip: limits reached or cooldown"); return

    t = message.text.lower()
    is_question = "?" in t or any(w in t for w in ("как","где","когда","сколько","почему","зачем"))
    has_keys = any(w in t for w in ("схема","заработок","деньги","работает","тема","темка","кейс"))
    if not (is_question or has_keys):
        print("[COMMENT] skip: no triggers"); return

    delay = random.randint(*CHAT_COOLDOWN)
    print(f"[COMMENT] {message.chat.title} msg_id={message.id} delay={delay}s")
    await asyncio.sleep(delay)

    ctx = message.text.replace("\n", " ")
    reply_text = await gen_comment(ctx)
    await safe_reply(message, reply_text)
    inc_counts(message.chat.id)
    set_last_time(message.chat.id, time.time())
    print(f"[COMMENT] replied in {message.chat.title} msg_id={message.id}")

def run():
    print("Бот запущен")
    client.run()

if __name__ == "__main__":
    run()
