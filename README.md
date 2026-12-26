# ggg-novinky

Každých 15 minut zkontroluje oficiální příspěvky GGG a nová videa kanálu [Pavel na Netu](https://www.youtube.com/channel/UCiSamxjASqvEcwABhi1JXsw) a pošle je do Discordu. Od GGG jen to, co samo založí, žádné odpovědi. Z YouTube jen dlouhá videa, bez Shorts a streamů.

| Kanál | Zdroj | Tajná adresa (Settings → Secrets and variables → Actions) |
|---|---|---|
| `poe2-novinky` | novinky Path of Exile 2 na Steamu | `WEBHOOK_POE2_NOVINKY` |
| `poe2-patche` | patch notes a hotfixy, fórum PoE 2 přes gggtracker.com | `WEBHOOK_POE2_PATCHE` |
| `poe1-novinky` | pathofexile.com/news/rss | `WEBHOOK_POE1_NOVINKY` |
| `poe1-patche` | patch notes a hotfixy, fórum PoE 1 přes gggtracker.com | `WEBHOOK_POE1_PATCHE` |
| `yt-videa` | veřejný seznam dlouhých videí na YouTube | `WEBHOOK_YT_VIDEA` |

- Adresa webhooku je tajná: patří jen do Secrets, nikdy do souboru. Kdyby unikla, webhook v Discordu smaž a založ nový.
- Kanál bez adresy se přeskočí. První běh nic nepošle, jen si zapamatuje, co už existuje (`stav.json`).
- Každá zpráva označí roli svého kanálu (`PoE 2 patche` atd.), nic jiného označit nemůže. ID rolí jsou v `KANALY` v `novinky.py`.
- Příspěvky starší než 3 dny se neposílají.
- Když zdroj nebo Discord 2 hodiny nefunguje, běh jednou skončí chybou a GitHub pošle e-mail.
- Ruční spuštění: Actions → Novinky GGG → Run workflow. `nanecisto` jen vypíše, `ukazka` pošle do každého kanálu nejnovější příspěvek bez označení role, `zkouska` ověří označení role a zprávu hned smaže. Pole `kanal` omezí běh na jeden kanál, třeba `yt-videa`.
- Spouští ho cron-job.org přes `workflow_dispatch`, plánovač GitHubu je jen záloha, chodí s několikahodinovým zpožděním.

Neoficiální projekt, s Grinding Gear Games není nijak spojený.
