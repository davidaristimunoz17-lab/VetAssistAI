"""Pruebas unitarias para las herramientas clínicas de VetAssist-AI."""

import unittest
from tools.fluidoterapia import calcular_fluidoterapia
from tools.toxicidad import evaluar_toxicidad_chocolate
from tools.vacunacion import generar_cronograma_vacunas


class TestFluidoterapia(unittest.TestCase):
    def test_perro_normal(self):
        # 10 kg, 5% deshidratación
        # Mantenimiento perro: 50 * 10 = 500 ml
        # Déficit: 10 * 5 * 10 = 500 ml
        # Total: 1000 ml en 24h
        # Macrogotero (20 gtt/ml): 1000 * 20 / 1440 = 13.89 gotas/min
        # Microgotero (60 gtt/ml): 1000 * 60 / 1440 = 41.67 gotas/min
        res = calcular_fluidoterapia("perro", 10.0, 5.0)
        self.assertEqual(res["especie"], "perro")
        self.assertEqual(res["peso_kg"], 10.0)
        self.assertEqual(res["mantenimiento_ml"], 500.0)
        self.assertEqual(res["deficit_ml"], 500.0)
        self.assertEqual(res["total_24h_ml"], 1000.0)
        self.assertEqual(res["velocidad_goteo"]["macrogotero_gotas_min"], 13.89)
        self.assertEqual(res["velocidad_goteo"]["microgotero_gotas_min"], 41.67)

    def test_gato_fraccion_decimal(self):
        # 4 kg, 0.08 ingresado como fracción decimal -> 8%
        # Mantenimiento gato: 40 * 4 = 160 ml
        # Déficit: 4 * 8 * 10 = 320 ml
        # Total: 480 ml
        res = calcular_fluidoterapia("gato", 4.0, 0.08)
        self.assertEqual(res["especie"], "gato")
        self.assertEqual(res["porcentaje_deshidratacion"], 8.0)
        self.assertEqual(res["mantenimiento_ml"], 160.0)
        self.assertEqual(res["deficit_ml"], 320.0)
        self.assertEqual(res["total_24h_ml"], 480.0)

    def test_validaciones_seguridad(self):
        with self.assertRaises(ValueError):
            calcular_fluidoterapia("conejo", 2.0, 5.0)
        with self.assertRaises(ValueError):
            calcular_fluidoterapia("perro", -5.0, 5.0)
        with self.assertRaises(ValueError):
            calcular_fluidoterapia("perro", 10.0, 25.0)  # Deshidratación extrema


class TestToxicidadChocolate(unittest.TestCase):
    def test_chocolate_con_leche_leve(self):
        # Perro de 20 kg come 50 g de chocolate con leche (2.4 mg/g)
        # Total teobromina = 50 * 2.4 = 120 mg
        # Dosis = 120 / 20 = 6 mg/kg (< 20 mg/kg -> Leve)
        res = evaluar_toxicidad_chocolate(20.0, "chocolate con leche", 50.0)
        self.assertEqual(res["concentracion_teobromina_mg_g"], 2.4)
        self.assertEqual(res["teobromina_total_mg"], 120.0)
        self.assertEqual(res["dosis_mg_kg"], 6.0)
        self.assertIn("Leve", res["nivel_riesgo"])

    def test_chocolate_negro_grave(self):
        # Perro de 10 kg come 35 g de chocolate negro (14.0 mg/g)
        # Total = 35 * 14 = 490 mg
        # Dosis = 490 / 10 = 49 mg/kg (40 a 60 mg/kg -> Grave)
        res = evaluar_toxicidad_chocolate(10.0, "negro", 35.0)
        self.assertEqual(res["teobromina_total_mg"], 490.0)
        self.assertEqual(res["dosis_mg_kg"], 49.0)
        self.assertIn("Grave", res["nivel_riesgo"])

    def test_chocolate_reposteria_letal(self):
        # Perro de 5 kg come 50 g de repostería (14.0 mg/g)
        # Total = 50 * 14 = 700 mg
        # Dosis = 700 / 5 = 140 mg/kg (> 60 mg/kg -> Potencialmente letal)
        res = evaluar_toxicidad_chocolate(5.0, "repostería", 50.0)
        self.assertEqual(res["dosis_mg_kg"], 140.0)
        self.assertIn("Potencialmente letal", res["nivel_riesgo"])

    def test_validaciones(self):
        with self.assertRaises(ValueError):
            evaluar_toxicidad_chocolate(-10, "negro", 20)
        with self.assertRaises(ValueError):
            evaluar_toxicidad_chocolate(10, "vainilla", 20)


class TestVacunacion(unittest.TestCase):
    def test_perro_cachorro_7_semanas(self):
        # 7 semanas: en ventana de Puppy (6-8 sem)
        res = generar_cronograma_vacunas("perro", 7.0)
        self.assertEqual(res["especie"], "perro")
        self.assertEqual(len(res["cronograma_completo"]), 4)

        # Primera vacuna debe estar para aplicar ahora
        v_puppy = res["cronograma_completo"][0]
        self.assertIn("Puppy", v_puppy["vacuna"])
        self.assertEqual(v_puppy["semanas_restantes"], 0.0)
        self.assertIn("Aplicar ahora", v_puppy["estado"])

        # Segunda vacuna (9-11 sem): faltan 2 semanas
        v_polivalente = res["cronograma_completo"][1]
        self.assertEqual(v_polivalente["semanas_restantes"], 2.0)

    def test_gato_11_semanas(self):
        # 11 semanas: ventana de refuerzo triple + leucemia (11-12 sem)
        res = generar_cronograma_vacunas("gato", 11.0)
        self.assertEqual(res["especie"], "gato")
        self.assertEqual(len(res["cronograma_completo"]), 3)

        # Primera vacuna (8 sem) ya está superada
        v_triple = res["cronograma_completo"][0]
        self.assertIn("Superó la edad de inicio", v_triple["estado"])

        # Segunda vacuna está en ventana
        v_refuerzo = res["cronograma_completo"][1]
        self.assertIn("Leucemia Felina", v_refuerzo["vacuna"])
        self.assertEqual(v_refuerzo["semanas_restantes"], 0.0)

    def test_validaciones(self):
        with self.assertRaises(ValueError):
            generar_cronograma_vacunas("caballo", 8.0)
        with self.assertRaises(ValueError):
            generar_cronograma_vacunas("perro", -2.0)


if __name__ == "__main__":
    unittest.main()
