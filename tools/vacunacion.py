"""Módulo de inmunización y cronograma de vacunación veterinaria.

Generación de planes de vacunación preventiva para cachorros y gatitos según
edad en semanas y directrices de inmunoprofilaxis para animales de compañía.
"""

from typing import Dict, Any, List, Union


# Protocolos de inmunización pediátrica
PROTOCOLO_CANINO = [
    {
        "id": "vacuna_puppy",
        "edad_min_semanas": 6.0,
        "edad_max_semanas": 8.0,
        "nombre": "Puppy / Parvovirus + Moquillo",
        "patogenos": ["Parvovirus canino tipo 2", "Virus del distemper canino (Moquillo)"],
        "descripcion_tecnica": (
            "Inmunización primaria frente a Parvovirus canino (causante de enteritis hemorrágica aguda "
            "y deshidratación severa) y Distemper canino (infección multisistémica letal con cuadro "
            "respiratorio, gastrointestinal y desmielinización neurológica irreversible)."
        ),
    },
    {
        "id": "vacuna_polivalente_1",
        "edad_min_semanas": 9.0,
        "edad_max_semanas": 11.0,
        "nombre": "Polivalente (DHPPI) + Tos de perreras",
        "patogenos": [
            "Distemper canino",
            "Adenovirus canino tipo 1 y 2 (Hepatitis infecciosa canina y laringotraqueítis)",
            "Parvovirus canino",
            "Parainfluenza canina",
            "Bordetella bronchiseptica",
        ],
        "descripcion_tecnica": (
            "Protege contra el complejo de enfermedades virales mayores y el complejo respiratorio infeccioso "
            "canino (Tos de las perreras), reduciendo traqueobronquitis contagiosa en cachorros en socialización."
        ),
    },
    {
        "id": "vacuna_polivalente_refuerzo",
        "edad_min_semanas": 12.0,
        "edad_max_semanas": 14.0,
        "nombre": "Refuerzo Polivalente + Leptospira",
        "patogenos": [
            "Refuerzo DHPPI",
            "Leptospira interrogans (serovariedades Canicola, Icterohaemorrhagiae, etc.)",
        ],
        "descripcion_tecnica": (
            "Refuerzo de seroconversión tras la declinación de anticuerpos maternos y protección frente "
            "a Leptospira interrogans, zoonosis bacteriana que genera insuficiencia renal y hepática aguda "
            "grave con potencial contagio a seres humanos."
        ),
    },
    {
        "id": "vacuna_rabia_canina",
        "edad_min_semanas": 16.0,
        "edad_max_semanas": 16.0,
        "nombre": "Rabia",
        "patogenos": ["Virus de la rabia (Lyssavirus)"],
        "descripcion_tecnica": (
            "Inmunización obligatoria legal y sanitaria contra el virus rábico, zoonosis viral neurotrópica "
            "mortal al 100% una vez iniciada la sintomatología clínica. Requiere refuerzo anual según normativa."
        ),
    },
]

PROTOCOLO_FELINO = [
    {
        "id": "vacuna_triple_felina_1",
        "edad_min_semanas": 8.0,
        "edad_max_semanas": 8.0,
        "nombre": "Triple Felina (Trivalente: Panleucopenia, Calicivirus, Rinotraqueítis)",
        "patogenos": [
            "Panleucopenia felina (Parvovirus felino)",
            "Calicivirus felino (FCV)",
            "Herpesvirus felino tipo 1 (FHV-1 / Rinotraqueítis viral)",
        ],
        "descripcion_tecnica": (
            "Previene la panleucopenia (gastroenteritis viral con aplasia medular grave) y los dos agentes "
            "primarios del complejo respiratorio felino (ulceraciones orales, conjuntivitis, rinitis y neumonía)."
        ),
    },
    {
        "id": "vacuna_refuerzo_triple_felv",
        "edad_min_semanas": 11.0,
        "edad_max_semanas": 12.0,
        "nombre": "Refuerzo Triple Felina + Leucemia Felina (FeLV)",
        "patogenos": [
            "Refuerzo Triple Felina",
            "Virus de la Leucemia Felina (FeLV)",
        ],
        "descripcion_tecnica": (
            "Consolidación de inmunidad respiratoria/digestiva y protección contra el retrovirus FeLV, agente "
            "causal de inmunodeficiencia progresiva, anemia no regenerativa y linfomas. Previo a su colocación, "
            "se recomienda test serológico negativo."
        ),
    },
    {
        "id": "vacuna_rabia_felina",
        "edad_min_semanas": 16.0,
        "edad_max_semanas": 16.0,
        "nombre": "Rabia",
        "patogenos": ["Virus de la rabia (Lyssavirus)"],
        "descripcion_tecnica": (
            "Vacunación antirrábica preventiva obligatoria en gatos. Previene la transmisión de la encefalomielitis "
            "vírica aguda zoonótica altamente fatal."
        ),
    },
]


def generar_cronograma_vacunas(
    especie: str,
    edad_semanas: Union[int, float]
) -> Dict[str, Any]:
    """Genera el cronograma de vacunación con estado actual y vacunas pendientes.

    Determina las vacunas correspondientes, aquellas pendientes o que deben ser
    aplicadas de inmediato, el tiempo en semanas hasta la siguiente fecha de aplicación
    y la justificación técnica de la enfermedad prevenida.

    Args:
        especie (str): 'perro'/'canino' o 'gato'/'felino'.
        edad_semanas (float): Edad del paciente en semanas (debe ser >= 0).

    Returns:
        Dict[str, Any]: Diccionario con el listado detallado de vacunas del protocolo,
        separando vacunas pendientes a futuro, vacunas en ventana de aplicación inmediata
        y vacunas cuya fecha de ventana ya expiró (atrasadas si no fueron inoculadas).

    Raises:
        ValueError: Si la especie no es soportada o la edad es negativa.
    """
    if not isinstance(especie, str):
        raise ValueError("El parámetro 'especie' debe ser una cadena ('perro' o 'gato').")

    especie_norm = especie.strip().lower()
    if especie_norm in ["perro", "canino"]:
        protocolo = PROTOCOLO_CANINO
        especie_formal = "perro"
    elif especie_norm in ["gato", "felino"]:
        protocolo = PROTOCOLO_FELINO
        especie_formal = "gato"
    else:
        raise ValueError(f"Especie '{especie}' no válida. Use 'perro' o 'gato'.")

    if not isinstance(edad_semanas, (int, float)) or edad_semanas < 0:
        raise ValueError(f"La edad en semanas debe ser un número mayor o igual a 0. Recibido: {edad_semanas}")

    edad = float(edad_semanas)

    cronograma_completo: List[Dict[str, Any]] = []
    vacunas_pendientes: List[Dict[str, Any]] = []
    vacunas_actuales: List[Dict[str, Any]] = []
    vacunas_pasadas: List[Dict[str, Any]] = []

    for item in protocolo:
        min_sem = item["edad_min_semanas"]
        max_sem = item["edad_max_semanas"]
        nombre = item["nombre"]
        descripcion = item["descripcion_tecnica"]

        if edad < min_sem:
            semanas_para_aplicacion = round(min_sem - edad, 1)
            estado = "Pendiente a futuro"
            rango_str = f"{min_sem:g} sem" if min_sem == max_sem else f"{min_sem:g}-{max_sem:g} sem"
            detalle = {
                "vacuna": nombre,
                "rango_edad_sugerido": rango_str,
                "semanas_restantes": semanas_para_aplicacion,
                "estado": estado,
                "descripcion_tecnica": descripcion,
            }
            cronograma_completo.append(detalle)
            vacunas_pendientes.append(detalle)

        elif min_sem <= edad <= max_sem:
            rango_str = f"{min_sem:g} sem" if min_sem == max_sem else f"{min_sem:g}-{max_sem:g} sem"
            detalle = {
                "vacuna": nombre,
                "rango_edad_sugerido": rango_str,
                "semanas_restantes": 0.0,
                "estado": "Aplicar ahora (En ventana de vacunación)",
                "descripcion_tecnica": descripcion,
            }
            cronograma_completo.append(detalle)
            vacunas_actuales.append(detalle)
            vacunas_pendientes.append(detalle)

        else:
            # edad > max_sem
            semanas_transcurridas = round(edad - max_sem, 1)
            rango_str = f"{min_sem:g} sem" if min_sem == max_sem else f"{min_sem:g}-{max_sem:g} sem"
            detalle = {
                "vacuna": nombre,
                "rango_edad_sugerido": rango_str,
                "semanas_transcurridas": semanas_transcurridas,
                "estado": "Superó la edad de inicio (Verificar si ya fue aplicada)",
                "descripcion_tecnica": descripcion,
            }
            cronograma_completo.append(detalle)
            vacunas_pasadas.append(detalle)

    # Evaluación clínica general
    if edad > 16.0:
        recomendacion = (
            "El paciente supera la edad de primovacunación de cachorros (>16 semanas). "
            "Si no tiene vacunas previas, requiere protocolo de inicio tardío para adultos "
            "con refuerzo a las 3-4 semanas y revacunación anual obligatoria."
        )
    elif vacunas_actuales:
        nombres_ahora = ", ".join(v["vacuna"] for v in vacunas_actuales)
        recomendacion = (
            f"El paciente está en la edad ideal para recibir: {nombres_ahora}. "
            "Asegurarse de que esté clínicamente sano y desparasitado antes de la inoculación."
        )
    elif vacunas_pendientes:
        prox = vacunas_pendientes[0]
        recomendacion = (
            f"Próxima vacuna programada: '{prox['vacuna']}' en {prox['semanas_restantes']} semanas "
            f"(edad sugerida: {prox['rango_edad_sugerido']})."
        )
    else:
        recomendacion = "Esquema inicial de cachorro completado. Planificar revacunación anual."

    return {
        "especie": especie_formal,
        "edad_semanas": round(edad, 1),
        "total_vacunas_protocolo": len(protocolo),
        "vacunas_inmediatas_o_pendientes": vacunas_pendientes,
        "vacunas_superadas_en_edad": vacunas_pasadas,
        "cronograma_completo": cronograma_completo,
        "recomendacion_clinica": recomendacion,
    }
