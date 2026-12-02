import json
import unittest
from pathlib import Path

import publicar_telegram
import publicar_x

CFG = json.loads((Path(__file__).parent / "config.ejemplo.json").read_text())
CX, CT = CFG["x"], CFG["telegram_canal"]
NIKE = {"tienda": "amazon", "titulo": "Nike Men's Air Max 270 Sneakers $59.97 (Reg. $160) + Free Shipping", "actual": 59.97, "anterior": 160.0,
        "pct": 62.5, "url": "https://slickdeals.net/f/123", "url_producto": "https://www.amazon.com/dp/B0TESTNIKE"}
EV = {"veredicto": "VALE LA PENA", "costo_panama": 68.22, "peso_lb": 3.0, "error_cantidad": False}


class PruebasPublicacion(unittest.TestCase):
    def test_firma_vector_oficial_de_twitter(self):
        """Ejemplo de la documentación de Twitter 'Creating a signature' (OAuth 1.0a)."""
        params = {
            "status": "Hello Ladies + Gentlemen, a signed OAuth request!", "include_entities": "true",
            "oauth_consumer_key": "xvz1evFS4wEEPTGEFPHBog", "oauth_nonce": "kYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg",
            "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": "1318622958",
            "oauth_token": "370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9EyMZeS9weJAEb", "oauth_version": "1.0",
        }
        firma = publicar_x.firma_oauth1("POST", "https://api.twitter.com/1.1/statuses/update.json", params,
                                        "kAcSOqF21Fu85e7zjz7ZN2U4ZRhfV3WpwPAoE3Z7kBw", "LswwdoUaIvS8ltyTt5jkRh4J50vUPVVHtR2YPi5kE")
        self.assertEqual(firma, "hCtSmYh+iHYCEqBWrE7C7hYmtUk=")

    def test_x_con_enlace_del_producto_y_sin_panama(self):
        t = publicar_x.redactar(NIKE, EV, CX)
        self.assertIn("https://www.amazon.com/dp/B0TESTNIKE", t)
        self.assertNotIn("Panam", t)
        self.assertNotIn("#ad", t)  # sin tag de afiliado no es publicidad
        self.assertLessEqual(publicar_x._largo_x(t), 280)
        print("\n--- X (modo producto) ---\n" + t)

    def test_x_modo_telegram_sin_enlace(self):
        t = publicar_x.redactar(NIKE, EV, {**CX, "enlace": "telegram"})
        self.assertNotIn("http", t)
        self.assertIn("Telegram", t)
        print("\n--- X (modo telegram) ---\n" + t)

    def test_x_afiliado(self):
        t = publicar_x.redactar(NIKE, EV, {**CX, "tag_amazon": "miofertas-20"})
        self.assertIn("https://www.amazon.com/dp/B0TESTNIKE?tag=miofertas-20", t)
        self.assertIn("#ad", t)
        self.assertLessEqual(publicar_x._largo_x(t), 280)

    def test_telegram(self):
        texto, enlace = publicar_telegram.redactar(NIKE, EV, CT)
        self.assertEqual(enlace, "https://www.amazon.com/dp/B0TESTNIKE")
        self.assertIn("<s>$160.00</s>", texto)
        self.assertNotIn("Panam", texto)
        texto_af, enlace_af = publicar_telegram.redactar(NIKE, EV, {**CT, "tag_amazon": "miofertas-20"})
        self.assertIn("?tag=miofertas-20", enlace_af)
        self.assertIn("comisión", texto_af)
        print("\n--- Telegram ---\n" + texto + f"\n[botón 🛒 Ver oferta] {enlace}")


if __name__ == "__main__":
    unittest.main()
