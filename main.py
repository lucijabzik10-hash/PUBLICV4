"""CROW Ranch • GitHub • Python 3.11+"""
import os, time, sqlite3, logging
from pathlib import Path
import discord as d
from discord.ext import tasks

SADNJA = 1587176974659363007
VODA = 1587229633584046323
BERBA = 1587230013990764774
KRAJ = 1587230230551072848
RANCHER = 1579254055295783015
VRSTE = ["Pšenica", "Zob", "Kukuruz", "Ječam", "Šljive", "Bundeve", "Crveno grožđe"]
IKONE = ["🌾", "🌱", "🌽", "🌾", "🟣", "🎃", "🍇"]
folder = Path(os.getenv("DATA_DIR") or Path(__file__).parent)
folder.mkdir(parents=True, exist_ok=True)
db = sqlite3.connect(folder / "crow.sqlite3", isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("""CREATE TABLE IF NOT EXISTS sadnje(
 foto INTEGER PRIMARY KEY, vlasnik INTEGER, link TEXT, biljka TEXT,
 voda INTEGER, berba INTEGER, voda_msg INTEGER, berba_msg INTEGER,
 zalio INTEGER, pokupio INTEGER, kraj_msg INTEGER)""")

def jedan(sql, broj):
    return db.execute("SELECT * FROM sadnje WHERE "+sql, (broj,)).fetchone()

def minute(s):
    s = s.strip()
    if s.isdecimal():
        return int(s)
    h, sep, m = s.partition(":")
    if sep and h.isdecimal() and m.isdecimal() and int(m)<60:
        return int(h)*60+int(m)
    raise ValueError

def tekst(r):
    return (f"**{r['biljka']}** • Sadnja od <@{r['vlasnik']}>\n"
            f"[Pogledaj sliku]({r['link']}) • Berba <t:{r['berba']}:t> (<t:{r['berba']}:R>)")

class Vrijeme(d.ui.Modal, title="CROW Ranch • Prijavi sadnju"):
    rast = d.ui.TextInput(label="Do berbe od sada (h:mm ili minute)",
                          placeholder="Primjer 3:37 ili 217", max_length=7)
    voda = d.ui.TextInput(label="Voda za koliko min? 0 odmah, prazno zaliveno",
                          required=False, placeholder="0", max_length=7)

    def __init__(self, foto, biljka):
        super().__init__(timeout=600)
        self.foto, self.biljka = foto, biljka

    async def on_submit(self, i):
        try:
            b = minute(self.rast.value)
            v = minute(self.voda.value) if self.voda.value.strip() else None
            if not 1 <= b <= 43200 or (v is not None and v >= b):
                raise ValueError
        except ValueError:
            return await i.response.send_message(
                "Ponovno odaberi biljku. Berba mora biti za 1 min do 30 dana, a voda prije berbe. Koristi 3:37 ili minute.", ephemeral=True)
        sada = int(time.time())
        ok = db.execute("""UPDATE sadnje SET biljka=?, voda=?, berba=?
             WHERE foto=? AND vlasnik=? AND biljka IS NULL""",
             (self.biljka, None if v is None else sada+v*60, sada+b*60,
              self.foto, i.user.id)).rowcount
        if not ok:
            return await i.response.send_message("Sadnja je već prijavljena.", ephemeral=True)
        r = jedan("foto=?",self.foto)
        status = "Već zaliveno" if v is None else f"Podsjetnik za vodu <t:{r['voda']}:R>"
        await i.response.edit_message(content="🌱 **CROW RANCH • Sadnja prijavljena**\n"+tekst(r)+"\n💧 "+status,
                                      view=None, allowed_mentions=d.AllowedMentions.none())

class Izbor(d.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @d.ui.select(custom_id="crow:vrsta", placeholder="Što je posađeno?",
        options=[d.SelectOption(label=f"{j+1}. {ime}", value=ime, emoji=IKONE[j])
                 for j,ime in enumerate(VRSTE)])
    async def odaberi(self,i,select):
        ref = i.message.reference
        r = jedan("foto=?",ref.message_id) if ref else None
        if not r or i.user.id != r["vlasnik"]:
            return await i.response.send_message("Vrstu bira osoba koja je poslala sliku.",ephemeral=True)
        if r["biljka"]:
            return await i.response.send_message("Već prijavljeno.",ephemeral=True)
        await i.response.send_modal(Vrijeme(r["foto"],i.data["values"][0]))

class Potvrda(d.ui.View):
    def __init__(self, voda):
        super().__init__(timeout=None)
        self.voda = voda
        gumb = d.ui.Button(label="Zaliveno" if voda else "Pokupljeno",
            emoji="💧" if voda else "🧺", style=d.ButtonStyle.success,
            custom_id="crow:voda" if voda else "crow:berba")
        gumb.callback = self.potvrdi
        self.add_item(gumb)

    async def potvrdi(self,i):
        uvjet = "voda_msg=?" if self.voda else "berba_msg=?"
        r = jedan(uvjet,i.message.id)
        if not r:
            return await i.response.send_message("Pokušaj ponovno za trenutak.",ephemeral=True)
        if i.user.id != r["vlasnik"] and not any(x.id==RANCHER for x in i.user.roles):
            return await i.response.send_message("Potvrditi može Rancher ili osoba koja je sadila.",ephemeral=True)
        if r["pokupio"] or (self.voda and (r["zalio"] or time.time()>=r["berba"])):
            return await i.response.send_message("Ova je akcija završena.",ephemeral=True)
        polje = "zalio" if self.voda else "pokupio"
        db.execute(f"UPDATE sadnje SET {polje}=? WHERE foto=?", (i.user.id,r["foto"]))
        naziv = "💧 Zaliveno" if self.voda else "🧺 Pokupljeno"
        await i.response.edit_message(content=f"**{naziv}** • <@{i.user.id}>\n"+tekst(r),
                                      view=None,allowed_mentions=d.AllowedMentions.none())

class Crow(d.Client):
    async def setup_hook(self):
        for view in (Izbor(),Potvrda(True),Potvrda(False)):
            self.add_view(view)
        provjeri.start()

    async def on_ready(self):
        print(f"CROW Ranch online • {self.user}",flush=True)

    async def on_message(self,m):
        if m.author.bot or m.channel.id != SADNJA or not m.guild:
            return
        if not any((a.content_type or "").startswith("image/") or
                   a.filename.lower().endswith((".png",".jpg",".jpeg",".webp",".gif"))
                   for a in m.attachments):
            return
        db.execute("INSERT OR IGNORE INTO sadnje(foto,vlasnik,link) VALUES(?,?,?)",
                   (m.id,m.author.id,m.jump_url))
        await m.reply("🌱 **CROW RANCH** • Odaberi vrstu za ovu sliku.",
                      view=Izbor(),mention_author=False)

intents = d.Intents.default()
intents.message_content = True
bot = Crow(intents=intents,allowed_mentions=d.AllowedMentions.none())

async def posalji(r,sada):
    if r["pokupio"]:
        kanal, polje, view = KRAJ, "kraj_msg", None
        poruka = (f"✅ **Sadnja završena za <@{r['vlasnik']}>**\n"
                  f"🌱 {r['biljka']} • Urod pokupio/la <@{r['pokupio']}>\n"
                  f"[Slika sadnje]({r['link']})")
        ping = d.AllowedMentions(users=[d.Object(id=r["vlasnik"])],roles=False,everyone=False)
    else:
        voda = sada < r["berba"]
        kanal, polje = (VODA,"voda_msg") if voda else (BERBA,"berba_msg")
        view = Potvrda(voda)
        naslov = "💧 Potrebna voda" if voda else "🧺 Vrijeme je za berbu"
        poruka = f"**{naslov}**\n"+tekst(r)
        ping = d.AllowedMentions(users=[d.Object(id=r["vlasnik"])],roles=False,everyone=False)
    msg = await bot.get_partial_messageable(kanal).send(poruka,view=view,allowed_mentions=ping)
    db.execute(f"UPDATE sadnje SET {polje}=? WHERE foto=?", (msg.id,r["foto"]))
    if kanal == BERBA and r["voda_msg"] and not r["zalio"]:
        try:
            await bot.get_partial_messageable(VODA).get_partial_message(r["voda_msg"]).edit(
                content="⌛ Vrijeme za zalijevanje je prošlo.\n"+tekst(r),view=None)
        except d.HTTPException:
            logging.warning("Nije moguće ukloniti stari gumb za vodu.")

@tasks.loop(seconds=5)
async def provjeri():
    await bot.wait_until_ready()
    ids = db.execute("SELECT foto FROM sadnje WHERE berba IS NOT NULL AND kraj_msg IS NULL").fetchall()
    for item in ids:
        r = jedan("foto=?",item["foto"])
        sada = int(time.time())
        if not r["pokupio"]:
            if sada >= r["berba"]:
                if r["berba_msg"]:
                    continue
            elif r["voda"] is None or r["voda"]>sada or r["voda_msg"] or r["zalio"]:
                continue
        try:
            await posalji(r,sada)
        except (d.HTTPException,OSError):
            logging.exception("Provjeri kanal i dozvole za sadnju %s",r["foto"])

if __name__=="__main__":
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token:
        raise SystemExit("U postavkama hostinga dodaj tajnu DISCORD_TOKEN.")
    bot.run(token)
