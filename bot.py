
import os, random, sqlite3, asyncio, json
from datetime import datetime, timedelta, timezone
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
ADMIN_USER_ID = 1588572749708918939
DB_PATH = os.getenv("DATABASE_PATH", "crimson_cards.db")
DRAW_COOLDOWN_MINUTES = int(os.getenv("DRAW_COOLDOWN_MINUTES", "30"))
MAX_CARD_USES = 3

# Replace or expand this starter collection in cards.json.
with open("cards.json", "r", encoding="utf-8") as f:
    CARD_POOL = json.load(f)

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          user_id INTEGER PRIMARY KEY, points INTEGER NOT NULL DEFAULT 0,
          last_draw TEXT, active_card_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS cards(
          id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL,
          name TEXT NOT NULL, rarity TEXT NOT NULL, power INTEGER NOT NULL,
          uses INTEGER NOT NULL DEFAULT 0, protected_until TEXT
        );
        CREATE TABLE IF NOT EXISTS votes(
          guild_id INTEGER PRIMARY KEY, theme TEXT NOT NULL, ends_at TEXT NOT NULL,
          active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS events(
          guild_id INTEGER PRIMARY KEY, title TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1
        );
        """)

def ensure_user(uid):
    with db() as con:
        con.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (uid,))

def get_card(card_id):
    with db() as con:
        return con.execute("SELECT * FROM cards WHERE id=?", (card_id,)).fetchone()

def rarity_color(rarity):
    return {"عادي": 0x9AA0A6, "نادر": 0x3498DB, "ملحمي": 0x9B59B6, "أسطوري": 0xF1C40F}.get(rarity, 0xB3263E)

def card_embed(card, owner=None):
    e = discord.Embed(title=f"🃏 {card['name']}", color=rarity_color(card["rarity"]))
    e.add_field(name="الندرة", value=card["rarity"])
    e.add_field(name="القوة", value=str(card["power"]))
    e.add_field(name="الاستخدامات", value=f"{card['uses']}/{MAX_CARD_USES}")
    if owner:
        e.set_footer(text=f"المالك: {owner}")
    return e

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    init_db()
    try:
        synced = await bot.tree.sync()
        print(f"Logged in as {bot.user}; synced {len(synced)} commands.")
    except Exception as ex:
        print("Command sync failed:", ex)

@bot.tree.command(name="draw", description="اسحب بطاقة عشوائية من كريمزون كاردز")
async def draw(interaction: discord.Interaction):
    uid = interaction.user.id
    ensure_user(uid)
    with db() as con:
        row = con.execute("SELECT last_draw FROM users WHERE user_id=?", (uid,)).fetchone()
        if row["last_draw"]:
            last = datetime.fromisoformat(row["last_draw"])
            remaining = timedelta(minutes=DRAW_COOLDOWN_MINUTES) - (datetime.now(timezone.utc)-last)
            if remaining.total_seconds() > 0:
                mins = int(remaining.total_seconds() // 60) + 1
                return await interaction.response.send_message(f"⏳ انتظر {mins} دقيقة قبل السحب مرة ثانية.", ephemeral=True)
        item = random.choice(CARD_POOL)
        cur = con.execute("INSERT INTO cards(owner_id,name,rarity,power) VALUES(?,?,?,?)",
                          (uid,item["name"],item["rarity"],int(item["power"])))
        con.execute("UPDATE users SET last_draw=? WHERE user_id=?",
                    (datetime.now(timezone.utc).isoformat(), uid))
        card = con.execute("SELECT * FROM cards WHERE id=?", (cur.lastrowid,)).fetchone()
    await interaction.response.send_message("🎉 حصلت على بطاقة جديدة!", embed=card_embed(card, interaction.user.display_name))

@bot.tree.command(name="mycards", description="اعرض بطاقاتك")
async def mycards(interaction: discord.Interaction):
    ensure_user(interaction.user.id)
    with db() as con:
        cards = con.execute("SELECT * FROM cards WHERE owner_id=? ORDER BY id DESC LIMIT 20",
                            (interaction.user.id,)).fetchall()
    if not cards:
        return await interaction.response.send_message("ما عندك بطاقات حالياً. استخدم /draw للسحب.")
    e = discord.Embed(title=f"🗂️ بطاقات {interaction.user.display_name}", color=0xB3263E)
    for c in cards:
        e.add_field(name=f"#{c['id']} — {c['name']}", value=f"{c['rarity']} • القوة {c['power']} • {c['uses']}/{MAX_CARD_USES}", inline=False)
    await interaction.response.send_message(embed=e, ephemeral=True)

@bot.tree.command(name="assign", description="عيّن بطاقة لتظهر في خريطة البطاقات")
@app_commands.describe(card_id="رقم البطاقة من /mycards")
async def assign(interaction: discord.Interaction, card_id: int):
    ensure_user(interaction.user.id)
    with db() as con:
        c = con.execute("SELECT id FROM cards WHERE id=? AND owner_id=?", (card_id, interaction.user.id)).fetchone()
        if not c:
            return await interaction.response.send_message("ما لقيت بطاقة بهذا الرقم في مجموعتك.", ephemeral=True)
        con.execute("UPDATE users SET active_card_id=? WHERE user_id=?", (card_id, interaction.user.id))
    await interaction.response.send_message("✅ تم تعيين بطاقتك بنجاح.")

@bot.tree.command(name="delete", description="احذف بطاقة من مجموعتك")
@app_commands.describe(card_id="رقم البطاقة")
async def delete_card(interaction: discord.Interaction, card_id: int):
    with db() as con:
        c = con.execute("SELECT id FROM cards WHERE id=? AND owner_id=?", (card_id, interaction.user.id)).fetchone()
        if not c:
            return await interaction.response.send_message("هذه البطاقة ليست ضمن مجموعتك.", ephemeral=True)
        con.execute("DELETE FROM cards WHERE id=?", (card_id,))
        con.execute("UPDATE users SET active_card_id=NULL WHERE user_id=? AND active_card_id=?", (interaction.user.id, card_id))
    await interaction.response.send_message("🗑️ تم حذف البطاقة.")

@bot.tree.command(name="protect", description="احمِ بطاقة من السرقة لمدة ساعة")
@app_commands.describe(card_id="رقم البطاقة")
async def protect(interaction: discord.Interaction, card_id: int):
    with db() as con:
        c = con.execute("SELECT id FROM cards WHERE id=? AND owner_id=?", (card_id, interaction.user.id)).fetchone()
        if not c:
            return await interaction.response.send_message("هذه البطاقة ليست ضمن مجموعتك.", ephemeral=True)
        until = (datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()
        con.execute("UPDATE cards SET protected_until=? WHERE id=?", (until, card_id))
    await interaction.response.send_message("🛡️ تم تفعيل الحماية لمدة ساعة.")

@bot.tree.command(name="battle", description="تحدَّ لاعباً ببطاقاتك النشطة")
@app_commands.describe(opponent="اللاعب الذي تريد تحديه")
async def battle(interaction: discord.Interaction, opponent: discord.Member):
    if opponent.bot or opponent.id == interaction.user.id:
        return await interaction.response.send_message("اختر لاعباً آخر.", ephemeral=True)
    with db() as con:
        a = con.execute("SELECT c.* FROM users u JOIN cards c ON c.id=u.active_card_id WHERE u.user_id=?", (interaction.user.id,)).fetchone()
        b = con.execute("SELECT c.* FROM users u JOIN cards c ON c.id=u.active_card_id WHERE u.user_id=?", (opponent.id,)).fetchone()
    if not a or not b:
        return await interaction.response.send_message("لازم أنت والخصم تعيّنون بطاقة أولاً باستخدام /assign.")
    av, bv = a["power"]+random.randint(1,10), b["power"]+random.randint(1,10)
    winner = interaction.user if av >= bv else opponent
    with db() as con:
        con.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (winner.id,))
        con.execute("UPDATE users SET points=points+10 WHERE user_id=?", (winner.id,))
    await interaction.response.send_message(f"⚔️ **نتيجة القتال**\n{interaction.user.mention}: {a['name']} — {av}\n{opponent.mention}: {b['name']} — {bv}\n🏆 الفائز: {winner.mention} (+10 نقاط)")

@bot.tree.command(name="steal", description="حاول سرقة بطاقة عشوائية من لاعب")
@app_commands.describe(target="اللاعب المستهدف")
async def steal(interaction: discord.Interaction, target: discord.Member):
    if target.bot or target.id == interaction.user.id:
        return await interaction.response.send_message("اختر لاعباً آخر.", ephemeral=True)
    with db() as con:
        cards = con.execute("SELECT * FROM cards WHERE owner_id=?", (target.id,)).fetchall()
        if not cards:
            return await interaction.response.send_message("هذا اللاعب لا يملك بطاقات.")
        now = datetime.now(timezone.utc)
        available = [c for c in cards if not c["protected_until"] or datetime.fromisoformat(c["protected_until"]) < now]
        if not available:
            return await interaction.response.send_message("🛡️ كل بطاقات اللاعب محمية حالياً.")
        if random.random() > 0.35:
            return await interaction.response.send_message("❌ فشلت محاولة السرقة!")
        chosen = random.choice(available)
        con.execute("UPDATE cards SET owner_id=? WHERE id=?", (interaction.user.id, chosen["id"]))
    await interaction.response.send_message(f"🎭 نجحت السرقة! أخذت بطاقة **{chosen['name']}** من {target.mention}.")

@bot.tree.command(name="gift", description="أهدِ بطاقة للاعب آخر")
@app_commands.describe(card_id="رقم البطاقة", target="المستلم")
async def gift(interaction: discord.Interaction, card_id: int, target: discord.Member):
    if target.bot or target.id == interaction.user.id:
        return await interaction.response.send_message("اختر لاعباً آخر.", ephemeral=True)
    with db() as con:
        c = con.execute("SELECT id,name FROM cards WHERE id=? AND owner_id=?", (card_id, interaction.user.id)).fetchone()
        if not c:
            return await interaction.response.send_message("ما تملك هذه البطاقة.", ephemeral=True)
        con.execute("UPDATE cards SET owner_id=?, protected_until=NULL WHERE id=?", (target.id, card_id))
    await interaction.response.send_message(f"🎁 تم إهداء **{c['name']}** إلى {target.mention}.")

@bot.tree.command(name="profile", description="اعرض ملفك وإحصائياتك")
async def profile(interaction: discord.Interaction):
    ensure_user(interaction.user.id)
    with db() as con:
        u = con.execute("SELECT points FROM users WHERE user_id=?", (interaction.user.id,)).fetchone()
        count = con.execute("SELECT COUNT(*) n FROM cards WHERE owner_id=?", (interaction.user.id,)).fetchone()["n"]
    e = discord.Embed(title=f"👤 ملف {interaction.user.display_name}", color=0xB3263E)
    e.add_field(name="النقاط", value=str(u["points"]))
    e.add_field(name="عدد البطاقات", value=str(count))
    await interaction.response.send_message(embed=e, ephemeral=True)

@bot.tree.command(name="leaderboard", description="اعرض صدارة النقاط")
async def leaderboard(interaction: discord.Interaction):
    with db() as con:
        rows = con.execute("SELECT user_id,points FROM users ORDER BY points DESC LIMIT 10").fetchall()
    if not rows:
        return await interaction.response.send_message("لا توجد نتائج بعد.")
    lines = [f"**{i}.** <@{r['user_id']}> — {r['points']} نقطة" for i,r in enumerate(rows,1)]
    await interaction.response.send_message(embed=discord.Embed(title="🏆 صدارة كريمزون", description="\n".join(lines), color=0xB3263E))

@bot.tree.command(name="map", description="اعرض خريطة البطاقات المعيّنة في السيرفر")
async def map_cards(interaction: discord.Interaction):
    with db() as con:
        rows = con.execute("""SELECT u.user_id,c.name,c.rarity,c.power FROM users u
                              JOIN cards c ON c.id=u.active_card_id
                              ORDER BY c.power DESC LIMIT 25""").fetchall()
    if not rows:
        return await interaction.response.send_message("ما فيه بطاقات معيّنة حتى الآن. استخدم /assign.")
    lines = [f"<@{r['user_id']}> — **{r['name']}** ({r['rarity']}، قوة {r['power']})" for r in rows]
    await interaction.response.send_message(embed=discord.Embed(title="🗺️ خريطة بطاقات كريمزون", description="\n".join(lines), color=0xB3263E))

@bot.tree.command(name="vote", description="ابدأ تصويتاً لاختيار عالم البطاقات")
@app_commands.describe(theme="اسم العالم أو التصنيف", hours="مدة التصويت بالساعات")
async def vote(interaction: discord.Interaction, theme: str, hours: app_commands.Range[int,1,72]=6):
    if not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("هذا الأمر للإدارة فقط.", ephemeral=True)
    end = datetime.now(timezone.utc)+timedelta(hours=hours)
    with db() as con:
        con.execute("INSERT OR REPLACE INTO votes(guild_id,theme,ends_at,active) VALUES(?,?,?,1)",
                    (interaction.guild_id,theme,end.isoformat()))
    e = discord.Embed(title="🗳️ تصويت اختيار عالم البطاقات", description=f"**العالم المقترح:** {theme}\nينتهي بعد {hours} ساعة.\n\nاستخدم التفاعلات للتصويت.", color=0xB3263E)
    msg = await interaction.response.send_message(embed=e)
    message = await interaction.original_response()
    await message.add_reaction("👍")
    await message.add_reaction("👎")

@bot.tree.command(name="event", description="إعلان فعالية كريمزون")
@app_commands.describe(title="عنوان الفعالية")
async def event(interaction: discord.Interaction, title: str):
    if not interaction.user.guild_permissions.manage_guild:
        return await interaction.response.send_message("هذا الأمر للإدارة فقط.", ephemeral=True)
    e = discord.Embed(title="🎉 فعالية كريمزون", description=title, color=0xB3263E)
    await interaction.response.send_message(content="@here", embed=e)

@bot.tree.command(name="help", description="عرض أوامر كريمزون كاردز")
async def help_command(interaction: discord.Interaction):
    e = discord.Embed(title="🟥 CRIMSON CARDS — المساعدة", color=0xB3263E)
    e.add_field(name="أساسي", value="`/draw` سحب بطاقة\n`/mycards` بطاقاتي\n`/assign` تعيين بطاقة\n`/delete` حذف بطاقة\n`/protect` حماية بطاقة", inline=False)
    e.add_field(name="تفاعل", value="`/battle` قتال\n`/steal` سرقة\n`/gift` هدية\n`/vote` تصويت", inline=False)
    e.add_field(name="إحصائيات", value="`/profile` ملفي\n`/leaderboard` الصدارة\n`/map` خريطة البطاقات", inline=False)
    e.add_field(name="فعاليات", value="`/event` إعلان فعالية (للإدارة)", inline=False)
    await interaction.response.send_message(embed=e, ephemeral=True)
@bot.event
async def on_message(message):
    if message.author.bot or message.guild is not None:
        return

    if message.author.id != ADMIN_USER_ID:
        return

    parts = message.content.split(maxsplit=2)

    if not parts:
        return

    if parts[0] == "!servers":
        guilds = "\n".join(
            f"{g.name} — {g.id}" for g in bot.guilds
        )
        await message.channel.send(guilds or "لا توجد سيرفرات.")

    elif parts[0] == "!channels" and len(parts) >= 2:
        guild = bot.get_guild(int(parts[1]))
        if not guild:
            return await message.channel.send("السيرفر غير موجود.")

        channels = "\n".join(
            f"#{c.name} — {c.id}" for c in guild.text_channels
        )
        await message.channel.send(channels or "لا توجد رومات.")

    elif parts[0] == "!send" and len(parts) == 3:
        channel = bot.get_channel(int(parts[1]))

        if not channel:
            return await message.channel.send("الروم غير موجود.")

        await channel.send(parts[2])
        await message.channel.send("✅ تم الإرسال.")
if not TOKEN:
    print("Set DISCORD_TOKEN in .env before starting the bot.")
else:
    bot.run(TOKEN)
