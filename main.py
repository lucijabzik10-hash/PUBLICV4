"""CROW Ranch • GitHub • Python 3.11+"""
import asyncio
import os, time, sqlite3, logging
from pathlib import Path
import discord as d
osvjezi = asyncio.Event()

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

# Nove prijave koriste dva roka. Stare zadržavaju ranije dogovorene termine.
ROK = 59 * 60
KONTROLA = 90 * 60

TIHO = d.AllowedMentions.none()
stupci = {x["name"] for x in db.execute("PRAGMA table_info(sadnje)")}
for ime in "start kartica prva_voda prvo_gnojivo kasni sat alarm kontrola izmjena osvjezeno minuta_sat minuta_rast kolicina trajanje proslo".split():
    if ime not in stupci:
        db.execute(f"ALTER TABLE sadnje ADD COLUMN {ime} INTEGER")

def preostalo(t):
    m = max(0,(t-int(time.time())+59)//60)
    return (f"{m//60} h {m%60:02} min" if m >= 60 else f"{m} min")


for polje in ("slika","izbor"):
    if polje not in stupci:
        db.execute(f"ALTER TABLE sadnje ADD COLUMN {polje} TEXT")

def nedostaje(r):
    return " i ".join(ime for k,ime in (("prva_voda","voda"),("prvo_gnojivo","đubrivo")) if not r[k])

def kartica(r,naslov,status,boja=0x40bc73,napomena=False):
    e=d.Embed(title=naslov,color=boja)
    if r["slika"] and r["slika"]!="-":
        e.set_image(url=r["slika"])
    e.add_field(name="🌿 Vrsta",value=(r["biljka"] or r["izbor"] or "Odaberi") + (" (Treba za životinje)" if (r["biljka"] or r["izbor"]) in VRSTE[:4] else ""))
    e.add_field(name="📦 Količina",value=str(r["kolicina"] or 1))
    e.add_field(name="🕒 Početak",value=f"<t:{r['start']}:f>" if r["start"] else "—")
    e.add_field(name="⏰ Berba",value=f"<t:{r['berba']}:f>" if r["berba"] else "Odaberi vrijeme")
    e.add_field(name="👤 Sadnja",value=f"<@{r['vlasnik']}>")
    e.add_field(name="⏳ Status",value=status,inline=False)
    if napomena:
        e.add_field(name="⚠️ Važno",value="Voda i đubrivo moraju ostati na **60 % ili više**. Ispod 60 % rast staje.",inline=False)
    e.set_footer(text="CROW RANCH  •  "+str(r["foto"])[-6:])
    return e

def sadnja(r,sad):
    rok=r["start"]+ROK
    fali=nedostaje(r)
    if fali:
        stanje=(f"Potvrdi oboje do <t:{rok}:t> · još {preostalo(rok)}" if sad<rok
                else "🔴 Rok je prošao. Nedostaje potvrda za " + fali + ".")
    else:
        stanje="✅ Oboje potvrđeno "+("u roku." if max(r["prva_voda"],r["prvo_gnojivo"])<=rok else "nakon roka.")
    status=(f"Do berbe još **{preostalo(r['berba'])}**" if sad<r["berba"] else "Provjeri je li urod spreman za berbu.")
    status+="\n"+("✅" if r["prva_voda"] else "⬜")+" Voda    "+("✅" if r["prvo_gnojivo"] else "⬜")+" Đubrivo\n"+stanje
    return kartica(r,"🌱 Sadnja u toku" if sad<r["berba"] else "🌾 Vrijeme za berbu",status,napomena=True)

def odbrojavanje(r):
    t=r["start"]+KONTROLA
    ostalo=max(0,(t-int(time.time())+59)//60)
    return kartica(r,"💧 Voda i đubrivo",f"Do provjere još **{ostalo} min** · <t:{t}:t>\nDo berbe još **{preostalo(r['berba'])}**",0x479cf6,True)

def alarm(r):
    return kartica(r,"🔔 Prošlo je 90 minuta","Provjeri vodu i đubrivo u igri. Dopuni ako treba, zatim potvrdi.",0xf5ab39,True)

def ping(r):
    return d.AllowedMentions(users=[d.Object(id=r["vlasnik"])], roles=False,
                             everyone=False, replied_user=False)

def spremi(foto, polje, vrijednost):
    db.execute(f"UPDATE sadnje SET {polje}=? WHERE foto=?", (vrijednost,foto))

class Njega(d.ui.View):
    def __init__(self, provjera=False, r=None):
        super().__init__(timeout=None)
        opcije = [("kontrola","Provjereno • oboje ≥ 60 %","✅")] if provjera else [
            ("prva_voda","Ima vodu","💧"),("prvo_gnojivo","Ima đubrivo","🌿")]
        for polje,natpis,emoji in opcije:
            gotovo = bool(r and r[polje])
            gumb = d.ui.Button(label=natpis, emoji=emoji, disabled=gotovo,
                style=d.ButtonStyle.success if gotovo or provjera else d.ButtonStyle.primary,
                custom_id="crow:"+polje)
            async def klik(i, k=polje):
                await self.potvrdi(i,k)
            gumb.callback = klik
            self.add_item(gumb)

    async def potvrdi(self,i,k):
        kontrola = k == "kontrola"
        r = jedan("alarm=?" if kontrola else "kartica=?",i.message.id)
        if not r or i.user.id != r["vlasnik"] and not any(x.id==RANCHER for x in i.user.roles):
            return await i.response.send_message("Potvrditi može autor sadnje ili Rancher.",ephemeral=True)
        sad = int(time.time())
        if r[k] or r["pokupio"] or sad >= r["berba"]:
            return await i.response.send_message("Već potvrđeno ili je vrijeme za berbu.",ephemeral=True)
        if kontrola:
            spremi(r["foto"],k,i.user.id)
            return await i.response.edit_message(content=None,embed=kartica(r,"✅ Voda i đubrivo provjereni",f"Potvrdio/la <@{i.user.id}> · oboje ≥ 60 %"),view=None,allowed_mentions=TIHO)
        db.execute(f"UPDATE sadnje SET {k}=?, izmjena=izmjena+1 WHERE foto=?",(sad,r["foto"]))
        await i.response.defer()
        osvjezi.set()


MAX_MIN = 4 * 60
MAX_KOM = 5
GNOJIVA = {217: "Kvalitetno đubrivo", 240: "Obično đubrivo"}
LIMIT = "Od sadnje do berbe smije proći najviše 4 sata. Provjeri proteklo i preostalo vrijeme."

def valjano(b,a):
    return b >= 1 and a >= 0 and b+a <= MAX_MIN

def izbornik(r):
    e=d.Embed(title="🌱 Nova sadnja",description="Odaberi vrstu, količinu i đubrivo. Kvalitetno traje **3 h 37 min**, obično **4 h**. Za drugi termin unesi vrijeme ručno. Najviše **5 komada** i **4 h** po sadnji.",color=0x40bc73)
    e.add_field(name="👤 Sadnja",value=f"<@{r['vlasnik']}>")
    e.add_field(name="💧 Provjera",value="Automatski nakon 90 min")
    e.add_field(name="🕒 Prošlo od sadnje",value=f"{r['proslo'] or 0} min")
    if r["slika"] and r["slika"]!="-":
        e.set_image(url=r["slika"])
    return e

async def odabir(i,**vrijednosti):
    r=jedan("kartica=?",i.message.id)
    if not r or r["biljka"] or r["vlasnik"]!=i.user.id:
        return await i.response.send_message("Prijava je završena ili nije tvoja.",ephemeral=True)
    if "kolicina" in vrijednosti and not 1<=vrijednosti["kolicina"]<=MAX_KOM:
        return await i.response.send_message("Odaberi 1 do 5 komada.",ephemeral=True)
    if "trajanje" in vrijednosti and not valjano(vrijednosti["trajanje"],vrijednosti.get("proslo",r["proslo"] or 0)):
        return await i.response.send_message(LIMIT,ephemeral=True)
    for k,v in vrijednosti.items():
        spremi(r["foto"],k,v)
    r=jedan("foto=?",r["foto"])
    await i.response.edit_message(content=None,embed=izbornik(r),view=Izbor(r),allowed_mentions=TIHO)

def hm(n):
    return f"{n//60}:{n%60:02}"

class Detalji(d.ui.Modal,title="Detalji sadnje"):
    def __init__(self,r):
        super().__init__()
        self.broj=d.ui.TextInput(label="Količina (1–5)",default=str(min(r["kolicina"] or 1,MAX_KOM)),max_length=1)
        self.rast=d.ui.TextInput(label="Do berbe (h:mm ili minute, najviše 4 h)",default=hm(r["trajanje"]) if r["trajanje"] else None,placeholder="3:37 ili 217",max_length=7)
        self.ranije=d.ui.TextInput(label="Prošlo minuta od sadnje",default=str(r["proslo"] or 0),max_length=5)
        for polje in (self.broj,self.rast,self.ranije):
            self.add_item(polje)
    async def on_submit(self,i):
        try:
            n,b,a=int(self.broj.value),minute(self.rast.value),int(self.ranije.value)
            if not (1<=n<=MAX_KOM and b>=1 and a>=0):
                raise ValueError
        except ValueError:
            return await i.response.send_message("Upiši količinu od 1 do 5, vrijeme do berbe i 0 ili broj proteklih minuta.",ephemeral=True)
        await odabir(i,kolicina=n,trajanje=b,proslo=a)

class Izbor(d.ui.View):
    def __init__(self,r=None):
        super().__init__(timeout=None)
        for k,naslov,niz in [
            ("izbor","1. Odaberi vrstu",[(ime,f"{j+1}. {ime}" + (" (Treba za životinje)" if j<4 else ""),IKONE[j]) for j,ime in enumerate(VRSTE)]),
            ("kolicina","2. Količina",[(n,str(n),"📦") for n in range(1,MAX_KOM+1)]),
            ("trajanje","3. Đubrivo ili vrijeme do berbe",
             [(n,f"{ime} · {hm(n)}","🌿") for n,ime in GNOJIVA.items()] +
             [(n,hm(n),"⏰") for n in [30,60,90,120,150,180,192,210,216]])]:
            v=r[k] if r else None
            if k=="trajanje" and v and v>MAX_MIN: v=None
            if k=="kolicina" and not (v and 1<=v<=MAX_KOM): v=1
            if v and not any(x[0]==v for x in niz):
                niz.append((v,hm(v) if k=="trajanje" else str(v),"✏️"))
            if k=="trajanje" and r and r["proslo"] and v:
                niz.append(("ostatak",f"Preostalo · {hm(v)}","🕒"))
                v="ostatak"
            opts=[d.SelectOption(label=l,value=str(b),emoji=emoji,default=b==v) for b,l,emoji in niz]
            sel=d.ui.Select(custom_id="crow:vrsta" if k=="izbor" else "crow:"+k,placeholder=naslov,options=opts,row=len(self.children))
            async def klik(i,key=k):
                val=i.data["values"][0]
                if val=="ostatak": return await i.response.defer()
                if key=="trajanje" and int(val) in GNOJIVA:
                    red=jedan("kartica=?",i.message.id)
                    ostalo=int(val)-(red["proslo"] or 0)
                    if ostalo<=0:
                        return await i.response.send_message("Vrijeme za ovo đubrivo je isteklo. Provjeri unos.",ephemeral=True)
                    return await odabir(i,trajanje=ostalo)
                await odabir(i,**{key:val if key=="izbor" else int(val)})
            sel.callback=klik
            self.add_item(sel)
        for label,ident,cb,style in [("Druga količina ili vrijeme","detalji",self.detalji,d.ButtonStyle.secondary),
                                     ("Potvrdi sadnju","prijavi",self.prijavi,d.ButtonStyle.success)]:
            btn=d.ui.Button(label=label,custom_id="crow:"+ident,row=3,style=style)
            btn.callback=cb
            self.add_item(btn)

    async def interaction_check(self,i):
        r=jedan("kartica=?",i.message.id)
        if not r and i.message.reference:
            db.execute("UPDATE sadnje SET kartica=? WHERE foto=? AND kartica IS NULL AND vlasnik=?",(i.message.id,i.message.reference.message_id,i.user.id))
            r=jedan("kartica=?",i.message.id)
        if r and r["vlasnik"]==i.user.id and not r["biljka"]:
            return True
        await i.response.send_message("Izbornik koristi autor slike prije potvrde sadnje.",ephemeral=True)
        return False

    async def detalji(self,i):
        await i.response.send_modal(Detalji(jedan("kartica=?",i.message.id)))

    async def prijavi(self,i):
        r=jedan("kartica=?",i.message.id)
        if not r["izbor"] or not r["trajanje"]:
            return await i.response.send_message("Odaberi vrstu i preostalo vrijeme do berbe.",ephemeral=True)
        if r["kolicina"] is not None and not 1<=r["kolicina"]<=MAX_KOM:
            return await i.response.send_message("Ponovno odaberi količinu od 1 do 5 komada.",ephemeral=True)
        if not valjano(r["trajanje"],r["proslo"] or 0):
            return await i.response.send_message(LIMIT,ephemeral=True)
        sad=int(time.time())
        ok=db.execute("""UPDATE sadnje SET biljka=izbor,kolicina=coalesce(kolicina,1),start=?,berba=?,izmjena=1,osvjezeno=0
            WHERE foto=? AND vlasnik=? AND biljka IS NULL""",(sad-60*(r["proslo"] or 0),sad+60*r["trajanje"],r["foto"],i.user.id)).rowcount
        if not ok:
            return await i.response.send_message("Već prijavljeno.",ephemeral=True)
        osvjezi.set()
        await i.response.defer()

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
        osvjezi.set()
        await i.response.edit_message(content=None,embed=kartica(r,naziv,f"Potvrdio/la <@{i.user.id}>"),view=None,allowed_mentions=TIHO)

class Crow(d.Client):
    async def setup_hook(self):
        for view in (Njega(),Njega(True),Izbor(),Potvrda(True),Potvrda(False)):
            self.add_view(view)
        self.radnik = asyncio.create_task(rad())

    async def on_ready(self):
        print(f"CROW Ranch online • {self.user}",flush=True)

    async def on_message(self,m):
        if m.author.bot or m.channel.id != SADNJA or not m.guild:
            return
        a=next((x for x in m.attachments if x.filename.lower().endswith((".png",".jpg",".jpeg",".webp",".gif")) or
                x.content_type in ("image/png","image/jpeg","image/gif","image/webp")),None)
        if not a:
            return
        if not db.execute("INSERT OR IGNORE INTO sadnje(foto,vlasnik,link,slika) VALUES(?,?,?,?)",
                          (m.id,m.author.id,m.jump_url,a.url.split("?")[0])).rowcount:
            return
        r=jedan("foto=?",m.id)
        msg=await m.reply(embed=izbornik(r),view=Izbor(r),mention_author=False)
        spremi(m.id,"kartica",msg.id)

intents = d.Intents.default()
intents.message_content = True
bot = Crow(intents=intents,allowed_mentions=d.AllowedMentions.none())

async def posalji(r,sada):
    if r["pokupio"]:
        await objavi(r,KRAJ,"kraj_msg",kartica(r,"✅ Sadnja završena",f"Urod pokupio/la <@{r['pokupio']}>"))
    elif sada < r["berba"]:
        await objavi(r,VODA,"voda_msg",kartica(r,"💧 Potrebna voda","Zalij biljku i potvrdi."),True,Potvrda(True))
    else:
        await objavi(r,BERBA,"berba_msg",kartica(r,"🌾 Vrijeme za berbu","Provjeri urod u igri. Nakon berbe klikni Pokupljeno.",0xefad3d),True,Potvrda(False))

async def objavi(r,kanal,polje,e,oznaci=True,view=None):
    poruka=f"<@{r['vlasnik']}>" if oznaci else None
    if kanal==KRAJ: poruka="✅ Sadnja završena za "+poruka
    msg=await bot.get_partial_messageable(kanal).send(content=poruka,embed=e,view=view,allowed_mentions=ping(r) if oznaci else TIHO)
    spremi(r["foto"],polje,msg.id)

async def uredi(kanal,broj,e,view=None):
    try:
        await bot.get_partial_messageable(kanal).get_partial_message(broj).edit(content=None,embed=e,view=view,allowed_mentions=TIHO)
    except d.NotFound:
        logging.warning("Poruka %s je obrisana.",broj)

async def njega(r,sad):
    foto = r["foto"]
    proteklo = sad - r["start"]
    if sad >= r["berba"]:
        if not r["berba_msg"]:
            await posalji(r,sad)
        if r["osvjezeno"] != -1:
            await uredi(SADNJA,r["kartica"],sadnja(r,sad))
            if r["sat"] and r["sat"]>0:
                await uredi(VODA,r["sat"],kartica(r,"🌾 Završeno odbrojavanje","Provjeri urod."))
            if r["alarm"] and not r["kontrola"]:
                await uredi(VODA,r["alarm"],kartica(r,"⌛ Provjera nije potvrđena","Vrijeme je za berbu."))
            spremi(foto,"osvjezeno",-1)
        if r["pokupio"]:
            await posalji(r,sad)
        return
    minuta = proteklo // 60
    if r["sat"] and r["sat"]>0 and proteklo < KONTROLA and r["minuta_sat"] != minuta:
        await uredi(VODA,r["sat"],odbrojavanje(r))
        spremi(foto,"minuta_sat",minuta)
    if not r["sat"] and proteklo < KONTROLA:
        await objavi(r,VODA,"sat",odbrojavanje(r),False)
        spremi(foto,"minuta_sat",minuta)
    r = jedan("foto=?",foto)
    if proteklo >= ROK and not r["kasni"] and nedostaje(r):
        if proteklo < KONTROLA:
            await objavi(r,SADNJA,"kasni",kartica(r,"⏰ Isteklo je 59 minuta","Nedostaje potvrda za "+nedostaje(r)+". Potvrdi na kartici sadnje.",0xe86351,True))
        else:
            spremi(foto,"kasni",-1)
        db.execute("UPDATE sadnje SET izmjena=izmjena+1 WHERE foto=?",(foto,))
    if proteklo >= KONTROLA and not r["alarm"]:
        await objavi(r,VODA,"alarm",alarm(r),True,Njega(True))
    r = jedan("foto=?",foto)
    if r["izmjena"] != r["osvjezeno"] or r["minuta_rast"] != minuta:
        await uredi(SADNJA,r["kartica"],sadnja(r,sad),Njega(False,r) if nedostaje(r) else None)
        spremi(foto,"osvjezeno",r["izmjena"])
        spremi(foto,"minuta_rast",minuta)
    if r["alarm"] and r["sat"] and r["sat"]>0:
        await uredi(VODA,r["sat"],kartica(r,"💧 Voda i đubrivo","Odbrojavanje je završeno. Provjera je poslana."))
        spremi(foto,"sat",-r["sat"])

async def rad():
    while not bot.is_closed():
        await bot.wait_until_ready()
        osvjezi.clear()
        try:
            await provjeri()
        except Exception:
            logging.exception("Greška pri provjeri sadnji")
        try:
            await asyncio.wait_for(osvjezi.wait(),timeout=5)
        except asyncio.TimeoutError:
            pass

async def provjeri():
    ids = db.execute("SELECT foto FROM sadnje WHERE berba IS NOT NULL AND kraj_msg IS NULL").fetchall()
    for item in ids:
        r = jedan("foto=?",item["foto"])
        sada = int(time.time())
        if not r["slika"]:
            try:
                original=await bot.get_partial_messageable(SADNJA).fetch_message(r["foto"])
                if original.attachments:
                    spremi(r["foto"],"slika",original.attachments[0].url.split("?")[0])
                    r=jedan("foto=?",r["foto"])
                else:
                    spremi(r["foto"],"slika","-")
            except d.HTTPException:
                spremi(r["foto"],"slika","-")
        if r["start"] is not None:
            try:
                await njega(r,sada)
            except Exception:
                logging.exception("Provjeri dozvole i kanale za sadnju %s",r["foto"])
            continue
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
