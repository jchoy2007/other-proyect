import json
import unittest
from pathlib import Path

import evaluador

CFG = json.loads((Path(__file__).parent / "config.ejemplo.json").read_text())


class PruebasEvaluador(unittest.TestCase):
    def test_placa_msi_10_pack_a_panama(self):
        """Caso real de @glitchaddicts: 'pack de 10' placas MSI a $327, ficha contradictoria, 4.89 lb, vendido por Amazon."""
        o = {"titulo": "MSI MAG X870E Tomahawk MAX WiFi Motherboard, ATX (10 Pack)", "actual": 327.0, "tienda": "amazon", "pct": 89}
        k = {"titulo": o["titulo"], "numberOfItems": 10, "packageQuantity": 1, "promedio90": 330.0, "ranking": 76, "ventas_mes": 400,
             "vende_amazon": True, "rootCat": 541966, "peso_lb": 4.89, "fuente_peso": "ficha de Amazon (Keepa)"}
        ev = evaluador.evaluar(o, CFG, k)
        self.assertTrue(ev["error_cantidad"])
        self.assertEqual(ev["veredicto"], "APUESTA")
        self.assertEqual(ev["peso_lb"], 4.89)
        # 327 + casillero 5 lb × 2.75 (impuestos desactivados por defecto; se pueden activar en config "panama")
        self.assertAlmostEqual(ev["costo_panama"], 340.75, places=2)
        con_impuestos = {**CFG, "panama": {**CFG["panama"], "impuesto_ventas_eeuu_pct": 7, "arancel_pct": 10, "itbms_pct": 7}}
        self.assertAlmostEqual(evaluador.evaluar(o, con_impuestos, k)["costo_panama"], 423.96, places=1)
        print("\n" + "\n".join([f"{ev['emoji']} {ev['veredicto']}"] + ev["lineas"]))

    def test_zapatillas_bajo_100_sin_impuestos_panama(self):
        o = {"titulo": "Nike Air Jordan 1 Mid Sneakers", "actual": 60.0, "anterior": 135.0, "tienda": "amazon", "pct": 56}
        ev = evaluador.evaluar(o, CFG, None)
        self.assertEqual(ev["peso_lb"], 3)
        self.assertAlmostEqual(ev["costo_panama"], 60 + 3 * 2.75, places=2)
        self.assertEqual(ev["veredicto"], "VALE LA PENA")
        self.assertIn("zapatillas", evaluador.intereses_de(o, CFG))
        print("\n" + "\n".join([f"{ev['emoji']} {ev['veredicto']}"] + ev["lineas"]))

    def test_tv_pesada_no_vale(self):
        """Una TV grande con descuento modesto: el casillero por libra se come la ganancia."""
        o = {"titulo": "Samsung 65-Inch Class QLED 4K TV", "actual": 480.0, "anterior": 600.0, "tienda": "amazon", "pct": 20}
        ev = evaluador.evaluar(o, CFG, None)
        # 480 + 35 lb × 2.75 = 576.25 puesto en Panamá; revendida a 600 deja ~24: no llega al mínimo de 30, no se notifica
        self.assertIn(ev["veredicto"], ("MARGEN BAJO", "NO VALE"))

    def test_newegg_peso_desde_json(self):
        self.assertEqual(evaluador._buscar_peso({"MainItem": {"Spec": {"ShippingWeight": "6.50 lbs"}}}), 6.5)
        self.assertEqual(evaluador.convertir_peso("2.2 kg"), 4.85)

    def test_intereses_y_categorias(self):
        self.assertEqual(evaluador.intereses_de({"titulo": "AMD Ryzen 7 9800X3D Processor"}, CFG), ["tecnología"])
        self.assertEqual(evaluador.intereses_de({"titulo": "Carhartt Men's Hoodie"}, CFG), ["ropa"])
        self.assertEqual(evaluador.intereses_de({"titulo": "Cualquier cosa", "rootCat": 7141123011}, CFG), ["ropa"])
        self.assertEqual(evaluador.intereses_de({"titulo": "KitchenAid Stand Mixer"}, CFG), [])

    def test_pesos_estimados(self):
        self.assertEqual(evaluador.estimar_peso("American Bass Godfather 15\" Car Subwoofer"), 40)
        self.assertEqual(evaluador.estimar_peso("KOGATA Projector 4K"), 8)

    def test_cantidad_en_titulo(self):
        self.assertEqual(evaluador.cantidad_en_titulo("Duracell AA 24 Pack"), 24)
        self.assertEqual(evaluador.cantidad_en_titulo("RTX 5070 12GB"), 1)


if __name__ == "__main__":
    unittest.main()
