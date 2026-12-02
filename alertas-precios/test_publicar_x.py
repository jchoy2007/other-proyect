import json
import unittest
from pathlib import Path

import publicar_x

CX = json.loads((Path(__file__).parent / "config.ejemplo.json").read_text())["x"]


class PruebasX(unittest.TestCase):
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

    def test_redaccion_sin_enlace_cabe_en_280(self):
        o = {"tienda": "amazon", "titulo": "Nike Air Jordan 1 Mid Men's Sneakers, White/Black/Gym Red, Size 10 $60 + Free Shipping",
             "actual": 60.0, "anterior": 135.0, "pct": 56, "url": "https://www.amazon.com/dp/B0TEST1234"}
        ev = {"veredicto": "VALE LA PENA", "costo_panama": 68.25, "peso_lb": 3.0, "error_cantidad": False}
        t = publicar_x.redactar(o, ev, {**CX, "enlace": "ninguno"})
        self.assertLessEqual(publicar_x._largo_x(t), 280)
        self.assertNotIn("http", t)
        print("\n" + t)

    def test_redaccion_con_afiliado(self):
        o = {"tienda": "amazon", "titulo": "MSI MAG X870E Tomahawk MAX WiFi Motherboard (10 Pack)", "actual": 327.0, "pct": 89, "error": True,
             "url": "https://slickdeals.net/f/1", "url_producto": "https://www.amazon.com/dp/B0FK8VWJ5Q"}
        ev = {"veredicto": "APUESTA", "costo_panama": 340.75, "peso_lb": 4.9, "error_cantidad": True}
        t = publicar_x.redactar(o, ev, {**CX, "enlace": "afiliado", "tag_amazon": "miofertas-20"})
        self.assertIn("https://www.amazon.com/dp/B0FK8VWJ5Q?tag=miofertas-20", t)
        self.assertIn("#ad", t)
        self.assertLessEqual(publicar_x._largo_x(t), 280)
        print("\n" + t)


if __name__ == "__main__":
    unittest.main()
