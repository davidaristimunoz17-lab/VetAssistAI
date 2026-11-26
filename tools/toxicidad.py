"""Módulo de evaluación toxicológica veterinaria.

Cálculo de dosis de teobromina ingerida tras el consumo accidental de chocolate
en perros y clasificación de severidad de riesgo clínico.
"""

from typing import Dict, Any, Union
import unicodedata


def _normalizar_texto(texto: str) -> str:
    """Normaliza cadenas eliminando tildes y espacios sobrantes."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).strip().lower()


def evaluar_toxicidad_chocolate(
    peso_kg: Union[int, float],
    tipo_chocolate: str,
    gramos_ingeridos: Union[int, float]
) -> Dict[str, Any]:
    """Evalúa el nivel de toxicidad por ingestión de chocolate según la concentración de teobromina.

    Concentraciones de referencia de teobromina por gramo de producto:
    - Chocolate blanco: 0.01 mg/g
    - Chocolate con leche: 2.4 mg/g
    - Chocolate semiamargo: 5.5 mg/g
    - Chocolate negro / repostería / cacao puro: 14.0 mg/g

    Estratificación toxicológica (mg de teobromina por kg de peso):
    - < 20 mg/kg: Leve / Sin signos graves
    - 20 a 40 mg/kg: Moderado - signos gastrointestinales
    - > 40 a 60 mg/kg: Grave - cardiotoxicidad y neurotoxicidad
    - > 60 mg/kg: Potencialmente letal

    Args:
        peso_kg (float): Peso del paciente en kilogramos (> 0).
        tipo_chocolate (str): Categoría del chocolate consumido.
        gramos_ingeridos (float): Cantidad total ingerida en gramos (> 0).

    Returns:
        Dict[str, Any]: Diccionario con dosis calculada (mg/kg), nivel de riesgo,
        signos esperados y medidas de primeros auxilios recomendadas.

    Raises:
        ValueError: Si los valores numéricos son negativos/cero o el tipo de
            chocolate no corresponde a una categoría conocida.
    """
    # 1. Validaciones de peso y cantidad
    if not isinstance(peso_kg, (int, float)) or peso_kg <= 0:
        raise ValueError(f"El peso del animal debe ser un número mayor a 0 kg. Valor: {peso_kg}")

    if not isinstance(gramos_ingeridos, (int, float)) or gramos_ingeridos <= 0:
        raise ValueError(f"Los gramos ingeridos deben ser un número positivo. Valor: {gramos_ingeridos}")

    if not isinstance(tipo_chocolate, str) or not tipo_chocolate.strip():
        raise ValueError("El tipo de chocolate debe ser una cadena de texto válida.")

    # 2. Concentraciones de teobromina (mg de teobromina por gramo de chocolate)
    CONCENTRACIONES = {
        "blanco": 0.01,
        "con leche": 2.4,
        "semiamargo": 5.5,
        "negro": 14.0,
        "reposteria": 14.0,
    }

    tipo_norm = _normalizar_texto(tipo_chocolate)

    # Detección inteligente de variantes y sinónimos
    mg_por_g = None
    tipo_etiqueta = ""

    if "blanco" in tipo_norm or "white" in tipo_norm:
        mg_por_g = CONCENTRACIONES["blanco"]
        tipo_etiqueta = "Chocolate blanco (0.01 mg/g)"
    elif "leche" in tipo_norm or "milk" in tipo_norm:
        mg_por_g = CONCENTRACIONES["con leche"]
        tipo_etiqueta = "Chocolate con leche (2.4 mg/g)"
    elif "semiamargo" in tipo_norm or "semidulce" in tipo_norm or "semi-amargo" in tipo_norm:
        mg_por_g = CONCENTRACIONES["semiamargo"]
        tipo_etiqueta = "Chocolate semiamargo (5.5 mg/g)"
    elif any(term in tipo_norm for term in ["negro", "amargo", "dark", "reposteria", "repostero", "puro", "cacao"]):
        mg_por_g = CONCENTRACIONES["negro"]
        tipo_etiqueta = "Chocolate negro / repostería (14.0 mg/g)"
    else:
        opciones_validas = "blanco, con leche, semiamargo, negro/repostería"
        raise ValueError(
            f"Tipo de chocolate '{tipo_chocolate}' no reconocido. Opciones válidas: {opciones_validas}"
        )

    # 3. Cálculos de teobromina
    teobromina_total_mg = float(gramos_ingeridos) * mg_por_g
    dosis_mg_kg = teobromina_total_mg / float(peso_kg)

    # 4. Clasificación de riesgo clínico
    if dosis_mg_kg < 20.0:
        nivel_riesgo = "Leve / Sin signos graves"
        pronostico = "Excelente con monitorización en casa."
        signos_esperados = (
            "Generalmente asintomático o leves molestias digestivas (polidipsia leve, heces blandas)."
        )
        conducta_urgencia = (
            "Vigilancia clínica domiciliaria durante 24-48 horas. Hidratación a libre demanda."
        )
    elif 20.0 <= dosis_mg_kg <= 40.0:
        nivel_riesgo = "Moderado - signos gastrointestinales"
        pronostico = "Favorable con tratamiento oportuno."
        signos_esperados = (
            "Vómitos, diarrea, salivación excesiva, polidipsia, poliuria y distensión abdominal."
        )
        conducta_urgencia = (
            "Consulta veterinaria recomendada. Si han transcurrido menos de 2 horas desde la ingesta, "
            "se puede indicar emesis inducida bajo supervisión profesional y carbón activado."
        )
    elif 40.0 < dosis_mg_kg <= 60.0:
        nivel_riesgo = "Grave - cardiotoxicidad/neurotoxicidad"
        pronostico = "Reservado a delicado. Requiere hospitalización inmediata."
        signos_esperados = (
            "Taquicardia, arritmias ventriculares, hiperactividad, temblores musculares, ataxia, "
            "hipertermia y rigidez."
        )
        conducta_urgencia = (
            "¡URGENCIA VETERINARIA! Traslado inmediato a clínica. Hospitalización, fluidoterapia IV "
            "para favorecer eliminación urinaria, monitorización ECG y control de arritmias."
        )
    else:  # dosis_mg_kg > 60.0
        nivel_riesgo = "Potencialmente letal"
        pronostico = "Crítico / Muy grave."
        signos_esperados = (
            "Convulsiones epileptiformes, arritmias cardíacas malignas, hipertermia severa, "
            "paro cardiorrespiratorio y colapso circulatorio."
        )
        conducta_urgencia = (
            "¡EMERGENCIA CRÍTICA INMEDIATA! Hospitalización en UCI veterinaria, soporte vital avanzado, "
            "anticonvulsivos (diazepam/midazolam), betabloqueantes y protección gástrica continua."
        )

    return {
        "peso_kg": round(float(peso_kg), 2),
        "tipo_chocolate": tipo_etiqueta,
        "gramos_ingeridos": round(float(gramos_ingeridos), 2),
        "concentracion_teobromina_mg_g": mg_por_g,
        "teobromina_total_mg": round(teobromina_total_mg, 2),
        "dosis_mg_kg": round(dosis_mg_kg, 2),
        "nivel_riesgo": nivel_riesgo,
        "pronostico": pronostico,
        "signos_clinicos_esperados": signos_esperados,
        "conducta_urgencia": conducta_urgencia,
    }
