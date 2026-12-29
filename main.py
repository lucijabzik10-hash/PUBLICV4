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
