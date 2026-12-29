"""Pošle do kanálu web-updates schválenou novinku z exilebench.com. Bez knihoven, stačí Python 3.10+.

python web.py item-regex               pošle text z web/item-regex.md
python web.py item-regex --nanecisto   jen ho vypíše a zkontroluje délku
python web.py item-regex --zkouska     pošle ho bez označení role a hned smaže

Podoba textu je ve web/SABLONA.md.
"""
import os
import re
import sys
from pathlib import Path

import novinky

TEXTY = Path(__file__).with_name("web")
WEB = "https://exilebench.com"
ROLE = "1587275596050866306"   # role ExileBench Web, není tajná
BARVA = 0xC8A15A
MAX_NADPIS, MAX_POPIS, MAX_CELKEM = 256, 4096, 6000   # limity Discordu


def z_textu(text):
    """Vrátí (označit roli, cesta na webu, (český nadpis, text), (anglický nadpis, text))."""
    m = re.fullmatch(r"Upozornit: *(ano|ne)\nStránka: *(/[a-z0-9/-]*)\n+(.+?)\n---[ \t]*\n(.+)",
                     text.replace("\r\n", "\n").strip("\ufeff\n "), re.S)
    jazyky = [re.fullmatch(r"# ([^\n]+)\n+(.+)", c.strip(), re.S) for c in m.groups()[2:]] if m else []
    if not m or not all(jazyky):
        raise ValueError("text nemá podobu podle web/SABLONA.md")
    return m[1] == "ano", m[2], *((j[1].strip(), j[2].strip()) for j in jazyky)


def zprava(oznacit, cesta, cesky, anglicky):
    vlozky = []
    for (nadpis, text), odkaz, slovo in ((cesky, f"{WEB}/cs{cesta}", "Otevřít"), (anglicky, WEB + cesta, "Open")):
        popis = f"{text}\n\n**[{slovo}]({odkaz})**"
        if len(nadpis) > MAX_NADPIS or len(popis) > MAX_POPIS:
            raise ValueError(f"{nadpis[:40]}: nadpis nebo text je delší, než Discord dovolí")
        vlozky.append({"title": nadpis, "url": odkaz, "description": popis, "color": BARVA})
    if sum(len(v["title"]) + len(v["description"]) for v in vlozky) > MAX_CELKEM:
        raise ValueError(f"zpráva je delší než {MAX_CELKEM} znaků")
    return {"content": f"<@&{ROLE}>" if oznacit else "", "embeds": vlozky,
            "allowed_mentions": {"parse": [], "roles": [ROLE] if oznacit else []}}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    jmeno = next((a for a in sys.argv[1:] if not a.startswith("--")), "")
    nanecisto, zkouska = "--nanecisto" in sys.argv, "--zkouska" in sys.argv
    if not re.fullmatch(r"[a-z0-9-]+", jmeno):
        sys.exit("Chybí jméno textu bez přípony, třeba item-regex")
    oznacit, *zbytek = z_textu((TEXTY / f"{jmeno}.md").read_text(encoding="utf-8"))
    telo = zprava(oznacit and not zkouska, *zbytek)
    if nanecisto:
        print("Označí roli ExileBench Web" if oznacit else "Nikoho neoznačí")
        for v in telo["embeds"]:
            print(f"\n=== {v['title']}\n{v['description']}")
        return
    webhook = os.environ.get("WEBHOOK_WEB_UPDATES", "").strip()
    if not re.fullmatch(r"https://(?:\w+\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+", webhook):
        sys.exit("WEBHOOK_WEB_UPDATES chybí nebo nevypadá jako adresa webhooku")
    odpoved = novinky.volej(webhook + "?wait=true", telo)
    if zkouska:
        novinky.volej(f"{webhook}/messages/{odpoved['id']}", metoda="DELETE")
    print("Zkouška v pořádku, zpráva smazaná" if zkouska else f"{jmeno}: odesláno")


if __name__ == "__main__":
    main()
