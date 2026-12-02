import json
import unittest
from pathlib import Path

import evaluador

CFG = json.loads((Path(__file__).parent / "config.ejemplo.json").read_text())


class PruebasEvaluador(unittest.TestCase):
    def test_placa_msi_10_pack(self):
        """El caso de @glitchaddicts: 'pack de 10' placas MSI a $327, ficha contradictoria, vendido por Amazon."""
        o = {"titulo": "MSI MAG X870E Tomahawk MAX WiFi Motherboard, ATX (10 Pack)", "actual": 327.0, "tienda": "amazon", "pct": 89}
        k = {"titulo": o["titulo"], "numberOfItems": 10, "packageQuantity": 1, "eachUnitCount": None, "promedio90": 330.0,
             "ranking": 76, "ventas_mes": 400, "caidas_ranking_30": None, "vende_amazon": True, "rootCat": 541966}
        ev = evaluador.evaluar(o, CFG, k)
        self.assertTrue(ev["error_cantidad"])
        self.assertEqual(ev["veredicto"], "APUESTA")
        self.assertLess(ev["ganancia_peor"], 0)       # si llega 1, pagaste el precio normal
        self.assertGreater(ev["ganancia_mejor"], 1500)  # si llegan 10, gran ganancia
        print("\n".join(["", f"{ev['emoji']} {ev['veredicto']}"] + ev["lineas"]))

    def test_rebaja_real_rentable(self):
        o = {"titulo": "Samsung 990 PRO 4TB NVMe SSD", "actual": 120.0, "tienda": "amazon", "pct": 60}
        k = {"titulo": o["titulo"], "numberOfItems": 1, "packageQuantity": 1, "promedio90": 300.0, "ranking": 150,
             "ventas_mes": 1000, "vende_amazon": True, "rootCat": 172282}
        ev = evaluador.evaluar(o, CFG, k)
        self.assertEqual(ev["veredicto"], "VALE LA PENA")
        self.assertFalse(ev["error_cantidad"])

    def test_descuento_que_no_deja_ganancia(self):
        o = {"titulo": "Logitech G305 Wireless Gaming Mouse", "actual": 25.0, "anterior": 35.0, "tienda": "amazon", "pct": 29}
        ev = evaluador.evaluar(o, CFG, None)
        self.assertIn(ev["veredicto"], ("NO VALE", "MARGEN BAJO"))

    def test_filtro_tecnologia(self):
        self.assertTrue(evaluador.es_tecnologia({"titulo": "AMD Ryzen 7 9800X3D Processor"}))
        self.assertTrue(evaluador.es_tecnologia({"titulo": "Algo raro", "rootCat": 541966}))
        self.assertFalse(evaluador.es_tecnologia({"titulo": "Nike Men's Calm Mule (Various Sizes)"}))
        self.assertFalse(evaluador.es_tecnologia({"titulo": "2-Pack HUGGIES Baby Pants"}))

    def test_cantidad_en_titulo(self):
        self.assertEqual(evaluador.cantidad_en_titulo("Duracell AA 24 Pack"), 24)
        self.assertEqual(evaluador.cantidad_en_titulo("Pack of 3 HDMI cables"), 3)
        self.assertEqual(evaluador.cantidad_en_titulo("RTX 5070 12GB"), 1)


if __name__ == "__main__":
    unittest.main()
