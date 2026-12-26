"""Posílá nové příspěvky GGG a nová videa kanálu Pavel na Netu do Discordu přes webhooky. Bez knihoven, stačí Python 3.10+.

python novinky.py            nové příspěvky pošle a uloží stav
python novinky.py --nanecisto   jen vypíše, co by poslal, nic neposílá ani neukládá
python novinky.py --ukazka      do každého kanálu pošle nejnovější příspěvek bez označení role
python novinky.py --zkouska     v každém kanálu ověří označení role a zkušební zprávu hned smaže
S --kanal=yt-videa pracuje jen s jedním kanálem.
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

STAV = Path(__file__).with_name("stav.json")
AGENT = "Mozilla/5.0 (compatible; ggg-novinky)"
TRACKER = "https://gggtracker.com/activity.json"
MAX_STARI = timedelta(days=3)      # starší příspěvky se nikdy nepošlou
STEJNY_NAZEV = timedelta(hours=24)  # GGG občas založí totéž dvakrát
CHYB_DO_HLASENI = 8                # po 2 hodinách výpadku běh jednou skončí chybou a GitHub pošle e-mail
MAX_NAJEDNOU = 5


def stahni(url):
    for pokus in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError):
            if pokus == 2:
                raise
            time.sleep(10 * (pokus + 1))


def cisty_text(kus, limit, nazev=""):
    """HTML na krátký prostý text, odrážky zůstanou."""
    kus = re.sub(r"<a\b[^>]*>\s*Read More\.?\s*</a>", "", kus or "", flags=re.I)
    kus = re.sub(r"<li\b[^>]*>", "\n• ", kus, flags=re.I)
    kus = re.sub(r"<(?:br|/p|/div|/h\d|/ul|/tr)\b[^>]*>", "\n", kus, flags=re.I)
    kus = html.unescape(re.sub(r"<[^>]+>", "", kus)).replace("\r", "")
    kus = re.sub(r"[ \t\xa0]+", " ", kus)
    kus = re.sub(r"•\s+", "• ", re.sub(r" ?\n[ \n]*", "\n", kus)).strip()
    if nazev and kus.startswith(nazev):
        kus = kus[len(nazev):].strip()
    if len(kus) > limit:
        kus = kus[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:•\n") + "…"
    return re.sub(r"([\\*_~`|\[\]])", r"\\\1", kus)


def z_rss(url):
    """Vrátí příspěvky z RSS, od nejstaršího."""
    ven = []
    for i in ET.fromstring(stahni(url)).iter("item"):
        odkaz = (i.findtext("link") or "").strip()
        obal = i.find("enclosure")
        obrazek = obal.get("url", "") if obal is not None else ""
        ven.append({
            "id": odkaz,
            "nazev": html.unescape(i.findtext("title") or "").strip(),
            "odkaz": odkaz,
            "cas": parsedate_to_datetime(i.findtext("pubDate")),
            "text": cisty_text(i.findtext("description"), 300),
            "obrazek": obrazek if obrazek.startswith("https://") else "",
        })
    if not ven:
        raise ValueError("zdroj je prázdný")
    return sorted(ven, key=lambda p: p["cas"])


def z_youtube(seznam):
    """Videa z veřejného seznamu na YouTube, od nejstaršího. Seznam UULF… má jen dlouhá videa, bez Shorts a streamů."""
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    ven = []
    for v in ET.fromstring(stahni("https://www.youtube.com/feeds/videos.xml?playlist_id=" + seznam)).iterfind("a:entry", ns):
        klic = v.findtext("yt:videoId", namespaces=ns)
        ven.append({"id": klic, "nazev": v.findtext("a:title", "", ns).strip(),
                    "odkaz": f"https://www.youtube.com/watch?v={klic}",
                    "cas": datetime.fromisoformat(v.findtext("a:published", namespaces=ns)), "text": "",
                    "obrazek": f"https://i.ytimg.com/vi/{klic}/maxresdefault.jpg", "tlacitko": "Otevři video!"})
    if not ven:
        raise ValueError("zdroj je prázdný")
    return sorted(ven, key=lambda p: p["cas"])


_aktivita = {}


def aktivita(stranek):
    """Příspěvky GGG z gggtracker.com, od nejstaršího. Druhý kanál použije stejná data."""
    if stranek not in _aktivita:
        ven, dalsi = [], ""
        for _ in range(stranek):
            data = json.loads(stahni(TRACKER + (f"?next={dalsi}" if dalsi else "")))
            ven += data["activity"]
            dalsi = data.get("next")
            if not dalsi:
                break
            time.sleep(1)
        if not ven:
            raise ValueError("zdroj je prázdný")
        _aktivita[stranek] = ven[::-1]
    return _aktivita[stranek]


def patche(hra, stranek):
    ven = {}
    for a in aktivita(stranek):
        d = a["data"]
        # Přesná sekce fóra: vynechá odpovědi podpory i kopie pro Xbox a PlayStation.
        if hra == 1 and a["type"] == "forum_post" and d.get("forum_name") == "Patch Notes":
            klic, nazev = str(d["thread_id"]), d["thread_title"]
            odkaz = f"https://www.pathofexile.com/forum/view-thread/{klic}"
        elif hra == 2 and a["type"] == "poe2_post" and d.get("post_type") == "patch_notes" and d.get("locale") == "en_US":
            klic, nazev, odkaz = str(d["id"]), d["title"], d["url"]
        else:
            continue
        p = {"id": klic, "nazev": html.unescape(nazev).strip(), "odkaz": odkaz,
             "cas": datetime.fromisoformat(d["time"].replace("Z", "+00:00")),
             "text": cisty_text(d.get("body_html"), 600, nazev), "obrazek": ""}
        # Z jednoho vlákna platí jen první příspěvek, zbytek jsou odpovědi.
        if klic not in ven or p["cas"] < ven[klic]["cas"]:
            ven[klic] = p
    return sorted(ven.values(), key=lambda p: p["cas"])


# kanál: (tajná adresa, patička, barva, ID role, kterou zpráva označí, zdroj)
KANALY = {
    "poe2-novinky": ("WEBHOOK_POE2_NOVINKY", "Path of Exile 2 · novinka", 0xC8A15A, "1585412818046292170",
                     lambda s: z_rss("https://store.steampowered.com/feeds/news/app/2694490")),
    "poe2-patche": ("WEBHOOK_POE2_PATCHE", "Path of Exile 2 · patch", 0x8B2E2E, "1585412900934262875",
                    lambda s: patche(2, s)),
    "poe1-novinky": ("WEBHOOK_POE1_NOVINKY", "Path of Exile 1 · novinka", 0xC8A15A, "1585412961332371598",
                     lambda s: z_rss("https://www.pathofexile.com/news/rss")),
    "poe1-patche": ("WEBHOOK_POE1_PATCHE", "Path of Exile 1 · patch", 0x8B2E2E, "1585413024846454966",
                    lambda s: patche(1, s)),
    "yt-videa": ("WEBHOOK_YT_VIDEA", "Pavel na Netu · nové video", 0x4BD47B, "1585348663243440210",
                 lambda s: z_youtube("UULFiSamxjASqvEcwABhi1JXsw")),
}


def vyber_nove(prispevky, videno, ted):
    """Rozdělí neviděné na ty k odeslání a ty, které se jen označí za viděné."""
    poslat, preskocit, nazvy = [], [], {}
    for v in videno.values():
        cas = datetime.fromisoformat(v["cas"])
        nazvy[v["nazev"]] = max(cas, nazvy.get(v["nazev"], cas))
    for p in prispevky:
        if p["id"] in videno:
            continue
        drive = nazvy.get(p["nazev"])
        dvojnik = drive is not None and abs(p["cas"] - drive) < STEJNY_NAZEV
        (preskocit if dvojnik or ted - p["cas"] > MAX_STARI else poslat).append(p)
        nazvy[p["nazev"]] = p["cas"]
    return poslat, preskocit


def zprava(p, paticka, barva, role=""):
    """Tělo zprávy. Označit smí jen předanou roli, nic z textu GGG."""
    vlozka = {"title": p["nazev"][:250], "url": p["odkaz"], "description": p["text"], "color": barva,
              "footer": {"text": paticka}, "timestamp": p["cas"].astimezone(timezone.utc).isoformat()}
    if p["obrazek"]:
        vlozka["image"] = {"url": p["obrazek"]}
    ven = {"content": f"<@&{role}>" if role else "", "embeds": [vlozka],
           "allowed_mentions": {"parse": [], "roles": [role] if role else []}}
    if p.get("tlacitko"):
        ven["components"] = [{"type": 1, "components": [{"type": 2, "style": 5, "label": p["tlacitko"], "url": p["odkaz"]}]}]
    return ven


def volej(webhook, telo=None, metoda="POST"):
    data = json.dumps(telo).encode() if telo is not None else None
    if telo and "components" in telo:  # bez tohohle Discord tlačítko z ručně založeného webhooku zahodí
        webhook += ("&" if "?" in webhook else "?") + "with_components=true"
    for _ in range(4):
        req = urllib.request.Request(webhook, data=data, method=metoda,
                                     headers={"Content-Type": "application/json", "User-Agent": AGENT})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                obsah = r.read()
            time.sleep(1)
            return json.loads(obsah) if obsah else None
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise RuntimeError(f"Discord odpověděl {e.code}") from None
            time.sleep(min(float(e.headers.get("Retry-After") or 5), 60))
    raise RuntimeError("Discord nás pořád brzdí")


def zkouska_role(webhook, p, paticka, barva, role):
    """Pošle zprávu s označením role, ověří ho podle odpovědi Discordu a zprávu hned smaže."""
    odpoved = volej(webhook + "?wait=true", zprava(p, paticka, barva, role))
    volej(f"{webhook}/messages/{odpoved['id']}", metoda="DELETE")
    if odpoved.get("mention_roles") != [role]:
        raise RuntimeError("Discord roli neoznačil")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    nanecisto, ukazka, zkouska = ("--" + x in sys.argv for x in ("nanecisto", "ukazka", "zkouska"))
    stav = json.loads(STAV.read_text(encoding="utf-8")) if STAV.exists() else {"kanaly": {}}
    ted, hlasit = datetime.now(timezone.utc), False
    jen = next((a[8:] for a in sys.argv if a.startswith("--kanal=")), "")
    if jen and jen not in KANALY:
        print(f"Neznámý kanál, na výběr: {', '.join(KANALY)}")
        return 1

    def uloz():
        if not (nanecisto or ukazka or zkouska):
            STAV.write_text(json.dumps(stav, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    for jmeno, (promenna, paticka, barva, role, nacti) in KANALY.items():
        if jen and jmeno != jen:
            continue
        webhook = os.environ.get(promenna, "").strip()
        if not webhook and not nanecisto:
            print(f"{jmeno}: webhook není nastavený, přeskakuji")
            continue
        if webhook and not re.fullmatch(r"https://(?:\w+\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+", webhook):
            print(f"{jmeno}: {promenna} nevypadá jako adresa webhooku z Discordu")
            hlasit = True
            continue
        k = stav["kanaly"].get(jmeno)
        try:
            if ukazka:
                volej(webhook, zprava(nacti(20)[-1], paticka, barva))
                print(f"{jmeno}: ukázka odeslána")
                continue
            if zkouska:
                zkouska_role(webhook, nacti(20)[-1], paticka, barva, role)
                print(f"{jmeno}: označení role funguje, zkušební zpráva smazána")
                continue
            # První běh jen uloží historii do hloubky, ať se pozdní odpověď ve starém vlákně nebere jako novinka.
            prispevky = nacti(3 if k else 40)
            zapis = lambda p: {"nazev": p["nazev"], "cas": p["cas"].isoformat()}
            if k is None:
                stav["kanaly"][jmeno] = {"chyb": 0, "videno": {p["id"]: zapis(p) for p in prispevky}}
                print(f"{jmeno}: první běh, {len(prispevky)} starších příspěvků označeno za viděné")
                uloz()
                continue
            poslat, preskocit = vyber_nove(prispevky, k["videno"], ted)
            for p in preskocit:
                k["videno"][p["id"]] = zapis(p)
            for p in poslat[:MAX_NAJEDNOU]:
                print(f"{jmeno}: {p['cas']:%d.%m. %H:%M} {p['nazev']} {p['odkaz']}")
                if not nanecisto:
                    volej(webhook, zprava(p, paticka, barva, role))
                k["videno"][p["id"]] = zapis(p)
                uloz()
            print(f"{jmeno}: nových {len(poslat)}")
            k["chyb"] = 0
        except Exception as e:  # výpadek jednoho zdroje nesmí zastavit ostatní
            print(f"{jmeno}: chyba {type(e).__name__}: {e}")
            if ukazka or zkouska or k is None:
                hlasit = True
            elif k["chyb"] < CHYB_DO_HLASENI:
                k["chyb"] += 1
                hlasit = hlasit or k["chyb"] == CHYB_DO_HLASENI
        uloz()
    # Jeden zápis měsíčně, aby GitHub plánovač po 60 dnech klidu nevypnul.
    if stav["kanaly"]:
        stav["mesic"] = f"{ted:%Y-%m}"
        uloz()
    return 1 if hlasit else 0


if __name__ == "__main__":
    sys.exit(main())
