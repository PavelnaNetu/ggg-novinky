import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import novinky

TED = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)


def p(id, nazev, hodin):
    return {"id": id, "nazev": nazev, "cas": TED - timedelta(hours=hodin)}


def forum(id, vlakno, nazev, sekce="Patch Notes"):
    return {"type": "forum_post", "data": {"id": id, "thread_id": vlakno, "thread_title": nazev, "forum_name": sekce,
            "body_html": f"text {id}", "time": f"2026-12-11T05:{id:02}:00-08:00"}}


def poe2(id, nazev, typ="patch_notes", jazyk="en_US"):
    return {"type": "poe2_post", "data": {"id": id, "title": nazev, "post_type": typ, "locale": jazyk, "body_html": "",
            "url": f"https://pathofexile2.com/community/post/{id}", "time": "2026-12-23T04:21:44Z"}}


class Testy(unittest.TestCase):
    def test_posle_jen_nove_a_bez_dvojniku(self):
        videno = {"1": {"nazev": "A", "cas": (TED - timedelta(hours=5)).isoformat()}}
        poslat, preskocit = novinky.vyber_nove(
            [p("0", "Stare", 100), p("1", "A", 5), p("2", "A", 4), p("3", "B", 3), p("4", "B", 2), p("5", "C", 1)], videno, TED)
        self.assertEqual([x["id"] for x in poslat], ["3", "5"])
        self.assertEqual([x["id"] for x in preskocit], ["0", "2", "4"])

    def test_stejny_nazev_po_case_projde(self):
        videno = {"1": {"nazev": "Server Maintenance", "cas": (TED - timedelta(days=30)).isoformat()}}
        poslat, _ = novinky.vyber_nove([p("2", "Server Maintenance", 1)], videno, TED)
        self.assertEqual(len(poslat), 1)

    def test_patche_vynechaji_odpovedi_konzole_a_podporu(self):
        data = [forum(1, 10, "3.30.0f Patch Notes"), forum(2, 10, "3.30.0f Patch Notes"),
                forum(3, 11, "3.30.0f Patch Notes", "Xbox Patch Notes"), forum(4, 12, "need help", "Help and Information"),
                poe2(5, "1.0.1 Patch Notes"), poe2(6, "News", "announcement"), poe2(7, "Notes de patch", jazyk="fr_FR")]
        with mock.patch.object(novinky, "aktivita", lambda s: data):
            jedna, dva = novinky.patche(1, 1), novinky.patche(2, 1)
        self.assertEqual([(x["id"], x["text"]) for x in jedna], [("10", "text 1")])
        self.assertEqual([x["id"] for x in dva], ["5"])

    def test_oznaci_jen_svou_roli(self):
        role = [k[3] for k in novinky.KANALY.values()]
        self.assertEqual(len(set(role)), len(novinky.KANALY))
        self.assertTrue(all(r.isdigit() for r in role))
        q = {"nazev": "@everyone", "odkaz": "https://x", "cas": TED, "text": "<@&1>", "obrazek": ""}
        z = novinky.zprava(q, "p", 1, role[0])
        self.assertEqual((z["content"], z["allowed_mentions"]), (f"<@&{role[0]}>", {"parse": [], "roles": [role[0]]}))
        self.assertEqual(novinky.zprava(q, "p", 1)["allowed_mentions"], {"parse": [], "roles": []})

    def test_zkouska_zpravu_smaze(self):
        q = {"nazev": "A", "odkaz": "https://x", "cas": TED, "text": "", "obrazek": ""}
        with mock.patch.object(novinky, "volej", side_effect=[{"id": "9", "mention_roles": []}, None]) as v:
            with self.assertRaises(RuntimeError):
                novinky.zkouska_role("https://w", q, "p", 1, "5")
        self.assertEqual(v.call_args, mock.call("https://w/messages/9", metoda="DELETE"))

    def test_videa(self):
        feed = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"><title>Videos</title>
        <entry><yt:videoId>bbb</yt:videoId><title>Druh\xc3\xa9 &amp; nov\xc3\xa9</title><published>2026-12-11T18:26:52+00:00</published></entry>
        <entry><yt:videoId>aaa</yt:videoId><title>Prvn\xc3\xad</title><published>2026-12-10T07:00:00+00:00</published></entry></feed>"""
        with mock.patch.object(novinky, "stahni", lambda url: feed):
            v = novinky.z_youtube("UULF")
        self.assertEqual([(x["id"], x["nazev"]) for x in v], [("aaa", "První"), ("bbb", "Druhé & nové")])
        tlacitko = novinky.zprava(v[1], "p", 1)["components"][0]["components"][0]
        self.assertEqual((tlacitko["style"], tlacitko["url"]), (5, "https://www.youtube.com/watch?v=bbb"))
        self.assertNotIn("components", novinky.zprava(dict(v[1], tlacitko=""), "p", 1))

    def test_jen_jeden_kanal(self):
        volano = []
        kanaly = {j: ("NENI", "p", 1, "5", lambda s, j=j: volano.append(j) or [p(j, j, 1)]) for j in ("a", "b")}
        with mock.patch.object(novinky, "KANALY", kanaly), mock.patch("builtins.print"), mock.patch.object(novinky.sys, "stdout"):
            with mock.patch.object(novinky.sys, "argv", ["x", "--nanecisto", "--kanal=b"]):
                self.assertEqual(novinky.main(), 0)
            with mock.patch.object(novinky.sys, "argv", ["x", "--nanecisto", "--kanal=c"]):
                self.assertEqual(novinky.main(), 1)
        self.assertEqual(volano, ["b"])

    def test_tlacitko_potrebuje_parametr(self):
        with mock.patch("urllib.request.urlopen") as u, mock.patch("time.sleep"):
            u.return_value.__enter__.return_value.read.return_value = b""
            for adresa, telo in (("https://w", {"components": []}), ("https://w?wait=true", {"components": []}), ("https://w", {})):
                novinky.volej(adresa, telo)
        self.assertEqual([c.args[0].full_url for c in u.call_args_list],
                         ["https://w?with_components=true", "https://w?wait=true&with_components=true", "https://w"])

    def test_text(self):
        self.assertEqual(novinky.cisty_text("<p>Oprava *x*</p><ul><li><p>jedna</p></li><li>dva</li></ul>", 100),
                         "Oprava \\*x\\*\n• jedna\n• dva")
        self.assertTrue(novinky.cisty_text("slovo " * 100, 50).endswith("slovo…"))


if __name__ == "__main__":
    unittest.main()
