import unittest
from pathlib import Path

import web

VZOR = Path(__file__).with_name("web").joinpath("SABLONA.md").read_text(encoding="utf-8")


class Web(unittest.TestCase):
    def test_vsechny_texty_jdou_poslat(self):
        for soubor in Path(web.TEXTY).glob("*.md"):
            with self.subTest(soubor.name):
                web.zprava(*web.z_textu(soubor.read_text(encoding="utf-8")))

    def test_dva_jazyky_a_odkazy(self):
        z = web.zprava(*web.z_textu(VZOR.replace("\n", "\r\n")))
        self.assertEqual([v["url"] for v in z["embeds"]],
                         ["https://exilebench.com/cs/poe2/nazev-nastroje", "https://exilebench.com/poe2/nazev-nastroje"])

    def test_role_jen_na_prani(self):
        self.assertEqual(web.zprava(*web.z_textu(VZOR))["allowed_mentions"], {"parse": [], "roles": []})
        z = web.zprava(*web.z_textu(VZOR.replace("Upozornit: ne", "Upozornit: ano")))
        self.assertEqual((z["content"], z["allowed_mentions"]["roles"]), (f"<@&{web.ROLE}>", [web.ROLE]))

    def test_chybny_text_neprojde(self):
        for spatny in (VZOR.replace("\n---\n", "\n"), VZOR.replace("Upozornit: ne\n", ""), VZOR.replace("# [PoE 2] Tool", "Tool")):
            with self.assertRaises(ValueError):
                web.z_textu(spatny)

    def test_dlouhy_text_neprojde(self):
        with self.assertRaises(ValueError):
            web.zprava(False, "/", ("a", "x" * 5000), ("b", "y"))


if __name__ == "__main__":
    unittest.main()
