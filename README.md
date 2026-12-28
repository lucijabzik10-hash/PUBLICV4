# CROW Ranch

Discord bot za 7 vrsta sadnje. Jedna poruka sa slikom predstavlja jednu sadnju.

## Pokretanje

1. Dodaj bota na server. U Discord Developer Portalu uključi Message Content Intent.
2. Omogući pregled i povijest poruka te slanje poruka u sva četiri kanala. Za vodu, berbu i završetak bot označava samo osobu koja je poslala sliku.
3. Na hostingu poveži GitHub repozitorij s jednim stalno aktivnim pozadinskim procesom (worker). Koristi Dockerfile ili Python 3.12.
4. U tajne na hostingu dodaj DISCORD_TOKEN s vrijednošću bot tokena. Nikada ne objavljuj token u GitHubu.
5. Za trajnu pohranu spoji disk na /data i postavi DATA_DIR=/data. Ako prelaziš sa stare verzije, ugasi je i kopiraj crow.sqlite3 na taj disk. Bez postavljene varijable izvan Dockera baza se sprema uz skriptu.
6. Za Python bez Dockera instaliraj ovisnosti naredbom `python -m pip install -r requirements.txt` i pokreni `python main.py`.

## Upotreba

Pošalji sliku u kanal 1587176974659363007. Odaberi vrstu i upiši koliko je ostalo do berbe, npr. 3:37 ili 217. Za vodu upiši 0 za odmah, broj minuta do obavijesti ili ostavi prazno ako je zaliveno. Vrijeme se računa od potvrde obrasca. Bot ne očitava igru.

Rancher ili autor slike potvrđuje zalijevanje i preuzimanje. Završna poruka označava autora slike.
