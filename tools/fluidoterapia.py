"""Módulo de fluidoterapia veterinaria.

Cálculo de tasas de mantenimiento, reposición de déficit por deshidratación
y velocidades de infusión para caninos y felinos domésticos.
"""

from typing import Dict, Any, Union


def calcular_fluidoterapia(
    especie: str,
    peso_kg: Union[int, float],
    porcentaje_deshidratacion: Union[int, float]
) -> Dict[str, Any]:
    """Calcula los requerimientos hídricos y velocidad de goteo en 24 horas.

    Fórmulas aplicadas:
    - Mantenimiento diario:
        * Perro: 50 ml/kg/día
        * Gato: 40 ml/kg/día
    - Déficit por deshidratación:
        * peso_kg * porcentaje_deshidratacion * 10 (en ml)
        Nota: Si se introduce como fracción decimal (ej. 0.08 en vez de 8%),
        se normaliza automáticamente al valor porcentual.
    - Total 24 horas: mantenimiento_ml + deficit_ml
    - Velocidad de goteo (gotas/minuto):
        * Macrogotero estándar: 20 gotas/ml
        * Microgotero estándar: 60 gotas/ml

    Args:
        especie (str): 'perro'/'canino' o 'gato'/'felino'.
        peso_kg (float): Peso corporal del animal en kilogramos (debe ser > 0).
        porcentaje_deshidratacion (float): Estimación clínica de deshidratación
            en porcentaje (0 a 15%).

    Returns:
        Dict[str, Any]: Diccionario estructurado con los volúmenes en ml,
        tasas horarias y calibración de goteros.

    Raises:
        ValueError: Si la especie no es soportada, el peso es inválido
            o el porcentaje de deshidratación se encuentra fuera de rangos
            fisiológicos viables.
    """
    # 1. Validación y normalización de la especie
    if not isinstance(especie, str):
        raise ValueError("El parámetro 'especie' debe ser una cadena de texto ('perro' o 'gato').")

    especie_norm = especie.strip().lower()
    tasas_mantenimiento = {
        "perro": 50.0,
        "canino": 50.0,
        "gato": 40.0,
        "felino": 40.0,
    }

    if especie_norm not in tasas_mantenimiento:
        raise ValueError(
            f"Especie '{especie}' no reconocida. Especies válidas: 'perro' o 'gato'."
        )

    tasa_diaria = tasas_mantenimiento[especie_norm]
    especie_formal = "perro" if tasa_diaria == 50.0 else "gato"

    # 2. Validación de peso corporal
    if not isinstance(peso_kg, (int, float)) or peso_kg <= 0:
        raise ValueError(f"El peso debe ser un número positivo mayor a 0 kg. Valor recibido: {peso_kg}")

    if peso_kg > 120.0:
        # Alerta de seguridad clínica para animales pequeños
        raise ValueError(
            f"El peso ingresado ({peso_kg} kg) excede el rango usual de caninos/felinos domésticos. "
            "Por seguridad clínica, verifique el valor ingresado."
        )

    # 3. Validación y normalización de deshidratación
    if not isinstance(porcentaje_deshidratacion, (int, float)) or porcentaje_deshidratacion < 0:
        raise ValueError("El porcentaje de deshidratación debe ser un número mayor o igual a 0.")

    # Si el usuario ingresa 0.05 para representar 5%, se auto-ajusta a 5%
    pct = float(porcentaje_deshidratacion)
    if 0 < pct <= 0.20:
        # Interpretado como decimal si es menor o igual a 0.20
        # (deshidratación clínica > 15% es incompatible con la vida/shock terminal)
        pct = pct * 100.0

    if pct > 15.0:
        raise ValueError(
            f"Un porcentaje de deshidratación de {pct}% es crítico o incompatible con la vida "
            "(rango clínico habitual: 0% a 15%). Requiere reanimación agresiva por shock."
        )

    # 4. Cálculos clínicos
    mantenimiento_ml = tasa_diaria * peso_kg
    deficit_ml = peso_kg * pct * 10.0
    total_24h_ml = mantenimiento_ml + deficit_ml

    # Conversión a tasas horarias y goteo (24 horas = 1440 minutos)
    ml_por_hora = total_24h_ml / 24.0

    # Gotas por minuto: (Volumen ml * Factor goteo) / Minutos totales (1440)
    # Macrogotero: 20 gtt/ml -> (ml * 20) / 1440 = ml / 72
    macrogotero_gpm = (total_24h_ml * 20.0) / 1440.0
    # Microgotero: 60 gtt/ml -> (ml * 60) / 1440 = ml / 24
    microgotero_gpm = (total_24h_ml * 60.0) / 1440.0

    return {
        "especie": especie_formal,
        "peso_kg": round(float(peso_kg), 2),
        "porcentaje_deshidratacion": round(pct, 2),
        "mantenimiento_ml": round(mantenimiento_ml, 2),
        "deficit_ml": round(deficit_ml, 2),
        "total_24h_ml": round(total_24h_ml, 2),
        "tasa_infusion_ml_h": round(ml_por_hora, 2),
        "velocidad_goteo": {
            "macrogotero_gotas_min": round(macrogotero_gpm, 2),
            "microgotero_gotas_min": round(microgotero_gpm, 2),
        },
        "detalles_equipo": {
            "macrogotero_factor": "20 gotas/ml (recomendado para animales > 10 kg)",
            "microgotero_factor": "60 gotas/ml (recomendado para animales < 10 kg o gatos)",
        },
        "alerta_clinica": (
            "No contempla pérdidas continuas (vómito/diarrea). "
            "Reevaluar turgencia cutánea y hematocrito cada 6-12 horas."
        ),
    }
