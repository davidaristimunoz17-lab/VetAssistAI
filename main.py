"""VetAssist-AI: Asistente clínico veterinario híbrido para Telegram.

Orquestador principal del bot interactivo y motor de razonamiento clínico
con soporte de botones guiados, Procesamiento de Lenguaje Natural (NLP) coloquial
vía OpenRouter y reglas de triaje determinísticas.
"""

import json
import logging
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
import requests

# Importación segura de python-telegram-bot
try:
    from telegram import (
        InlineKeyboardButton,
        InlineKeyboardMarkup,
        Update,
    )
    from telegram.constants import ParseMode
    from telegram.ext import (
        Application,
        CallbackQueryHandler,
        CommandHandler,
        ContextTypes,
        ConversationHandler,
        MessageHandler,
        filters,
    )
    TELEGRAM_DISPONIBLE = True
except ImportError:
    TELEGRAM_DISPONIBLE = False
    Update = Any  # type: ignore

    class _ContextTypes:  # type: ignore
        DEFAULT_TYPE = Any

    ContextTypes = _ContextTypes  # type: ignore

from tools.fluidoterapia import calcular_fluidoterapia
from tools.toxicidad import evaluar_toxicidad_chocolate
from tools.vacunacion import generar_cronograma_vacunas

# Cargar variables de entorno
load_dotenv()

# Configuración de logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("VetAssist-AI")

# Directorio base del proyecto
BASE_DIR = Path(__file__).resolve().parent

# Configuración de API
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
MODELO_CONFIGURADO = os.getenv(
    "OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free"
).strip()
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Lista de modelos con fallback en caso de 404/429
MODELOS_FALLBACK = [
    MODELO_CONFIGURADO,
    "nvidia/nemotron-3.5-lightning:free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "meta-llama/llama-3.3-70b-instruct:free",
]

# Estados para ConversationHandler (Botones guiados)
(
    STATE_FLUID_PESO,
    STATE_FLUID_DESHIDRATACION,
    STATE_TOX_PESO,
    STATE_TOX_TIPO,
    STATE_TOX_GRAMOS,
    STATE_VAC_EDAD,
) = range(6)


# ==============================================================================
# LECTURA DE SKILLS Y MOTOR DE IA (OPENROUTER + FALLBACK SEGURO)
# ==============================================================================

def leer_skill(nombre_archivo: str) -> str:
    """Lee el contenido de un archivo Markdown en la carpeta /skills."""
    ruta = BASE_DIR / "skills" / nombre_archivo
    try:
        return ruta.read_text(encoding="utf-8")
    except Exception as e:
        logger.error(f"Error al leer la skill {nombre_archivo}: {e}")
        return ""


def llamar_openrouter(
    prompt_sistema: str,
    prompt_usuario: str,
    timeout: int = 15
) -> Optional[str]:
    """Envía la consulta a OpenRouter API con rotación de modelos si ocurre error."""
    if not OPENROUTER_API_KEY:
        logger.warning("OPENROUTER_API_KEY no configurada. Usando respuesta determinística local.")
        return None

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/VetAssist-AI/VetAssist-AI",
        "X-Title": "VetAssist-AI",
    }

    # Intentar con el modelo configurado y luego con la lista de fallback
    modelos_a_probar = []
    for m in MODELOS_FALLBACK:
        if m and m not in modelos_a_probar:
            modelos_a_probar.append(m)

    for modelo in modelos_a_probar:
        payload = {
            "model": modelo,
            "messages": [
                {"role": "system", "content": prompt_sistema},
                {"role": "user", "content": prompt_usuario},
            ],
            "temperature": 0.1,
            "max_tokens": 2500,
        }

        try:
            response = requests.post(
                OPENROUTER_URL, headers=headers, json=payload, timeout=timeout
            )
            if response.status_code == 200:
                datos = response.json()
                choices = datos.get("choices", [])
                if choices:
                    msg = choices[0].get("message", {})
                    contenido = msg.get("content")
                    if contenido and isinstance(contenido, str) and contenido.strip():
                        # Limpiar tags de razonamiento si vinieran incrustados
                        limpio = re.sub(r"<think>[\s\S]*?</think>", "", contenido).strip()
                        if limpio:
                            return limpio[:3800]

                    # Si es extracción de JSON y viene en reasoning, permitirlo solo si contiene la clave
                    reasoning = msg.get("reasoning")
                    if reasoning and isinstance(reasoning, str) and '"herramienta"' in reasoning:
                        return reasoning.strip()
            logger.warning(
                f"OpenRouter [{modelo}] devolvió código {response.status_code}: {response.text[:120]}"
            )
        except Exception as e:
            logger.warning(f"Excepción al conectar con OpenRouter [{modelo}]: {e}")

    return None


def formatear_respuesta_local(tipo: str, datos: Dict[str, Any]) -> str:
    """Generador de respuestas de respaldo siguiendo al 100% las directrices de las Skills."""
    if tipo == "fluidoterapia":
        pct = datos["porcentaje_deshidratacion"]
        es_urgente = pct >= 8.0

        if es_urgente:
            return (
                "🚨 **URGENCIA VETERINARIA INMEDIATA** 🚨\n\n"
                f"⚠️ **ATENCIÓN:** El paciente presenta una deshidratación estimada del **{pct}%**.\n"
                "Existe un riesgo inminente de **SHOCK HIPOVOLÉMICO**, fallo renal agudo y colapso "
                "circulatorio por hipoperfusión tisular generalizada.\n\n"
                "🏥 **ACCIÓN REQUERIDA:**\n"
                "Traslada de **inmediato** a la mascota a una clínica veterinaria con servicio de UCI o "
                "urgencias 24 horas. Requiere cateterización venosa periférica y reanimación hídrica urgente.\n\n"
                "📋 **Cálculos para el equipo médico receptor:**\n"
                f"• Especie: {datos['especie'].capitalize()} | Peso: {datos['peso_kg']} kg\n"
                f"• Mantenimiento diario (24h): {datos['mantenimiento_ml']} ml\n"
                f"• Déficit por deshidratación: {datos['deficit_ml']} ml\n"
                f"• **Volumen total a infundir (24h): {datos['total_24h_ml']} ml**\n"
                f"• Tasa de infusión horaria: {datos['tasa_infusion_ml_h']} ml/h\n"
                f"• Gotas/minuto (Macrogotero 20 gtt/ml): **{datos['velocidad_goteo']['macrogotero_gotas_min']} gtt/min**\n"
                f"• Gotas/minuto (Microgotero 60 gtt/ml): **{datos['velocidad_goteo']['microgotero_gotas_min']} gtt/min**"
            )
        else:
            return (
                "🩺 **Evaluación Clínica: Fluidoterapia y Reposición Hídrica**\n\n"
                f"Estado: **Deshidratación Leve / Moderada ({pct}%)**\n\n"
                "📊 **Desglose de requerimientos calculados:**\n"
                f"• Paciente: {datos['especie'].capitalize()} ({datos['peso_kg']} kg)\n"
                f"• Volumen de mantenimiento (24h): {datos['mantenimiento_ml']} ml\n"
                f"• Déficit estimado: {datos['deficit_ml']} ml\n"
                f"• **Volumen total para 24 horas: {datos['total_24h_ml']} ml**\n"
                f"• Velocidad en macrogotero (20 gtt/ml): {datos['velocidad_goteo']['macrogotero_gotas_min']} gotas/min\n"
                f"• Velocidad en microgotero (60 gtt/ml): {datos['velocidad_goteo']['microgotero_gotas_min']} gotas/min\n\n"
                "💡 **Recomendaciones de monitoreo:**\n"
                "1. Controlar pliegue cutáneo, humedad de encías y tiempo de llenado capilar cada 4 horas.\n"
                "2. Monitorizar pérdidas adicionales si se presentan vómitos o diarreas continuas.\n"
                "3. Consultar con su médico veterinario para verificar la vía de administración ideal."
            )

    elif tipo == "toxicidad":
        dosis = datos["dosis_mg_kg"]
        riesgo = datos["nivel_riesgo"]
        es_urgente = "Grave" in riesgo or "Potencialmente letal" in riesgo

        if es_urgente:
            return (
                "🚨 **URGENCIA VETERINARIA INMEDIATA** 🚨\n\n"
                f"⚠️ **ATENCIÓN:** Dosis ingerida calculada: **{dosis} mg/kg** ({riesgo}).\n"
                "Riesgo fisiológico inminente de **CARDIOTOXICIDAD SEVERA** (arritmias ventriculares, taquicardia) "
                "y **NEUROTOXICIDAD** (temblores continuos, hipertermia, convulsiones refractarias y paro cardíaco) "
                "inducido por la teobromina.\n\n"
                "🏥 **ACCIÓN REQUERIDA:**\n"
                "Acude **DE INMEDIATO** al hospital veterinario de urgencias más cercano. No esperes a que inicien "
                "las convulsiones. No induzcas el vómito de forma casera si el animal presenta signos neurológicos.\n\n"
                "📋 **Datos clínicos para el veterinario:**\n"
                f"• Paciente: Canino | Peso: {datos['peso_kg']} kg\n"
                f"• Tipo de chocolate: {datos['tipo_chocolate']}\n"
                f"• Gramos ingeridos: {datos['gramos_ingeridos']} g\n"
                f"• Teobromina total ingerida: {datos['teobromina_total_mg']} mg\n"
                f"• Dosis calculada: **{dosis} mg/kg**\n"
                f"• Pronóstico inicial: {datos['pronostico']}"
            )
        else:
            return (
                "🍫 **Evaluación Toxicológica: Ingesta de Chocolate**\n\n"
                f"Nivel de riesgo estimado: **{riesgo}** (Dosis: **{dosis} mg/kg**)\n\n"
                "📊 **Detalles del cálculo:**\n"
                f"• Peso del paciente: {datos['peso_kg']} kg\n"
                f"• Producto: {datos['tipo_chocolate']} ({datos['gramos_ingeridos']} g consumidos)\n"
                f"• Teobromina estimada: {datos['teobromina_total_mg']} mg en total\n"
                f"• Signos esperados: {datos['signos_clinicos_esperados']}\n\n"
                "💡 **Pautas de seguimiento domiciliario:**\n"
                f"• {datos['conducta_urgencia']}\n"
                "• Mantener al paciente hidratado y en reposo absoluto.\n"
                "• Comunicarse con su veterinario si observa vómitos repetitivos, agitación inusual o taquicardia."
            )

    elif tipo == "vacunacion":
        especie_emoji = "🐶" if datos["especie"] == "perro" else "🐱"
        lineas_vacunas = []
        for vac in datos.get("vacunas_inmediatas_o_pendientes", []):
            if vac["semanas_restantes"] == 0.0:
                tiempo_str = "¡Le corresponde justo ahora! (En edad de aplicación)"
            else:
                tiempo_str = f"En aproximadamente {vac['semanas_restantes']} semanas (a las {vac['rango_edad_sugerido']})"

            lineas_vacunas.append(
                f"• **{vac['vacuna']}**\n"
                f"  📅 *Cuándo aplicarla:* {tiempo_str}\n"
                f"  🛡️ *¿Por qué es vital?:* {vac['descripcion_tecnica']}"
            )

        vacunas_formateadas = (
            "\n\n".join(lineas_vacunas)
            if lineas_vacunas
            else "• ¡Enhorabuena! Ha superado las etapas del calendario inicial de cachorro/gatito. Recuerda su refuerzo anual."
        )

        return (
            f"🐾 {especie_emoji} **¡Hola! Cuidar el calendario de vacunas es el mejor regalo para su salud.**\n\n"
            f"Tu paciente tiene actualmente cerca de **{datos['edad_semanas']} semanas de edad**. "
            "A continuación tienes su plan de inmunización explicado paso a paso:\n\n"
            "📋 **Vacunas pendientes y recomendadas:**\n\n"
            f"{vacunas_formateadas}\n\n"
            "✨ **Consejo veterinario:**\n"
            "Antes de cada vacuna, tu veterinario de confianza realizará una revisión física completa "
            "para asegurarse de que tu consentido no tenga fiebre ni parásitos, garantizando que su cuerpecito "
            "genere defensas fuertes y duraderas. ¡Mucho amor en su crianza! ❤️"
        )

    return json.dumps(datos, indent=2, ensure_ascii=False)


def procesar_respuesta_agente(
    tipo: str,
    skill_filename: str,
    datos: Dict[str, Any]
) -> str:
    """Envía a OpenRouter con contexto de Skill y recurre al respaldo local si falla."""
    skill_content = leer_skill(skill_filename)

    prompt_sistema = (
        "Eres VetAssist-AI, un asistente clínico veterinario conectado a Telegram.\n"
        "Tu misión es redactar la respuesta para el usuario final siguiendo ESTRICTAMENTE "
        "las directrices, reglas de formato, tono y alertas de seguridad descritas en el "
        "documento de Skill provisto.\n\n"
        f"--- DOCUMENTO DE SKILL ({skill_filename}) ---\n"
        f"{skill_content}\n"
        "-----------------------------------------------\n"
        "Reglas obligatorias:\n"
        "- Si el caso es urgente (deshidratación >= 8% o toxicidad Grave/Letal), inicia SIEMPRE con '🚨 URGENCIA VETERINARIA INMEDIATA 🚨'.\n"
        "- Si es vacunación, usa tono cálido y empático, explicando de forma sencilla cada patógeno.\n"
        "- No inventes datos numéricos que contradigan el diccionario provisto."
    )

    prompt_usuario = (
        f"Por favor genera la respuesta para el usuario basándote en estos datos clínicos calculados:\n"
        f"Herramienta: {tipo}\n"
        f"Datos: {json.dumps(datos, indent=2, ensure_ascii=False)}"
    )

    # Intento con OpenRouter
    respuesta_ia = llamar_openrouter(prompt_sistema, prompt_usuario)
    if respuesta_ia:
        return respuesta_ia

    # Respaldo determinístico inmediato
    logger.info(f"Generando respuesta local determinística para '{tipo}'...")
    return formatear_respuesta_local(tipo, datos)


# ==============================================================================
# PROCESAMIENTO DE LENGUAJE NATURAL (NLP) PARA CONSULTAS COLOQUIALES
# ==============================================================================

PROMPT_SISTEMA_NLP = (
    "Eres un asistente de triaje veterinario experto en Procesamiento de Lenguaje Natural clínico.\n"
    "Tu misión es analizar la consulta de un usuario (tutor de mascota o profesional) escrita de forma "
    "libre, coloquial, con posibles errores ortográficos, jergas o unidades diversas.\n\n"
    "REGLAS DE INTERPRETACIÓN COLOQUIAL Y JERGAS:\n"
    "- Animales: 'michi', 'minino', 'gatico', 'gata' -> 'gato'. 'lomito', 'perrito', 'can', 'cachorro' -> 'perro'.\n"
    "- Tiempo y Edad: '2 meses' -> 8 semanas, '3 meses' -> 12 semanas, '1 mes' -> 4 semanas, '45 días' -> 6.5 semanas, '1 año' -> 52 semanas.\n"
    "- Peso: 'kilos', 'kg', 'k' -> peso en kg. '1 kilo y medio' -> 1.5. 'libras' -> dividir entre 2.2.\n"
    "- Chocolate: 'barra de chocolate con leche' -> 'con leche', 'chocolate amargo/negro/dark/repostería/puro' -> 'negro', 'chocolate blanco' -> 'blanco', 'semiamargo' -> 'semiamargo'.\n"
    "- Gramos ingeridos: 'media barra de 100g' -> 50, 'una tableta de 80g' -> 80, 'una barra entera de 150g' -> 150.\n"
    "- Deshidratación: '8%' -> 8, 'deshidratación del diez por ciento' -> 10.\n\n"
    "HERRAMIENTAS VÁLIDAS Y PARÁMETROS INDISPENSABLES:\n"
    "1. 'fluidoterapia': Consultas de suero, reposición de líquidos, deshidratación o velocidad de goteo.\n"
    "   * Indispensables: especie ('perro'|'gato'), peso_kg (float > 0), porcentaje_deshidratacion (float 0-15).\n"
    "2. 'toxicidad': Consultas de ingesta de chocolate o teobromina.\n"
    "   * Indispensables: peso_kg (float > 0), tipo_chocolate ('blanco'|'con leche'|'semiamargo'|'negro'), gramos_ingeridos (float > 0).\n"
    "3. 'vacunacion': Consultas de vacunas, edad de vacunación o esquema preventivo.\n"
    "   * Indispensables: especie ('perro'|'gato'), edad_semanas (float >= 0).\n"
    "4. 'ninguna': Saludos, agradecimientos o temas fuera de estas 3 herramientas clínicas.\n\n"
    "REGLAS DE SALIDA:\n"
    "- Si faltan parámetros indispensables para la herramienta detectada, colócalos en 'datos_faltantes' "
    "y escribe en 'respuesta_conversacional' un mensaje empático y breve solicitando únicamente los datos faltantes, "
    "recordando que también puede usar /start para el menú guiado.\n"
    "- Si la herramienta es 'ninguna', explica amablemente las 3 áreas clínicas disponibles o sugiere /start.\n"
    "- Si están todos los parámetros indispensables presentes, 'datos_faltantes' DEBE ser una lista vacía [] "
    "y 'respuesta_conversacional' DEBE ser vacía ''.\n\n"
    "RESPONDE ÚNICAMENTE CON UN OBJETO JSON VÁLIDO (SIN MARKDOWN NI TEXTO EXTRA) CON ESTA ESTRUCTURA:\n"
    "{\n"
    '  "herramienta": "fluidoterapia" | "toxicidad" | "vacunacion" | "ninguna",\n'
    '  "parametros": {\n'
    '    "especie": null | "perro" | "gato",\n'
    '    "peso_kg": null | float,\n'
    '    "porcentaje_deshidratacion": null | float,\n'
    '    "tipo_chocolate": null | "blanco" | "con leche" | "semiamargo" | "negro",\n'
    '    "gramos_ingeridos": null | float,\n'
    '    "edad_semanas": null | float\n'
    "  },\n"
    '  "datos_faltantes": ["peso_kg", "porcentaje_deshidratacion", ...],\n'
    '  "respuesta_conversacional": "Texto empático si falta algún dato o si herramienta es ninguna"\n'
    "}"
)


def extraer_parametros_regex(texto: str) -> Optional[Dict[str, Any]]:
    """Extractor local determinístico mediante expresiones regulares y palabras clave (sin red)."""
    texto_norm = texto.lower()

    # Detección de especie
    especie = None
    if any(k in texto_norm for k in ["michi", "minino", "gato", "gata", "gatito", "gatita", "felino", "felina"]):
        especie = "gato"
    elif any(k in texto_norm for k in ["perro", "perra", "perrito", "perrita", "can", "canino", "lomito", "cachorro", "cachorra"]):
        especie = "perro"

    # Detección de intención
    es_toxicidad = any(k in texto_norm for k in ["chocolate", "cacao", "brownie", "bombón", "bombon", "teobromina", "tableta de chocolate", "barra de chocolate"])
    es_vacuna = any(k in texto_norm for k in ["vacuna", "vacunas", "vacunacion", "vacunación", "inmuniz", "esquema", "le tocan", "ponerle"])
    es_fluidos = any(k in texto_norm for k in ["suero", "deshidratad", "deshidratacion", "deshidratación", "fluidos", "líquidos", "liquidos", "goteo", "pliegue cutaneo", "pliegue cutáneo"])

    # 1. INTENCIÓN: TOXICIDAD
    if es_toxicidad:
        peso_kg = None
        gramos = None

        m_peso = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:kilos?|kg|k\b)", texto_norm)
        if m_peso:
            peso_kg = float(m_peso.group(1).replace(",", "."))
        else:
            m_libras = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:libras?|lbs?)", texto_norm)
            if m_libras:
                peso_kg = round(float(m_libras.group(1).replace(",", ".")) / 2.2, 2)
            elif "kilo y medio" in texto_norm:
                peso_kg = 1.5

        if any(k in texto_norm for k in ["negro", "amargo", "dark", "reposteria", "repostería", "puro"]):
            tipo_choc = "negro"
        elif any(k in texto_norm for k in ["blanco", "white"]):
            tipo_choc = "blanco"
        elif any(k in texto_norm for k in ["semiamargo", "semi amargo", "semidulce"]):
            tipo_choc = "semiamargo"
        elif any(k in texto_norm for k in ["con leche", "leche", "milk"]):
            tipo_choc = "con leche"
        else:
            tipo_choc = "con leche"

        m_media_barra = re.search(r"media\s+barra\s+de\s+(\d+(?:[.,]\d+)?)\s*g", texto_norm)
        m_media_tableta = re.search(r"media\s+tableta\s+de\s+(\d+(?:[.,]\d+)?)\s*g", texto_norm)
        if m_media_barra:
            gramos = round(float(m_media_barra.group(1).replace(",", ".")) / 2.0, 1)
        elif m_media_tableta:
            gramos = round(float(m_media_tableta.group(1).replace(",", ".")) / 2.0, 1)
        else:
            m_g = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:gramos?|gr|g\b)", texto_norm)
            if m_g:
                gramos = float(m_g.group(1).replace(",", "."))

        parametros = {
            "especie": especie or "perro",
            "peso_kg": peso_kg,
            "tipo_chocolate": tipo_choc,
            "gramos_ingeridos": gramos,
        }
        faltantes = []
        if peso_kg is None:
            faltantes.append("peso del perro en kg")
        if gramos is None:
            faltantes.append("gramos consumidos")

        return {
            "herramienta": "toxicidad",
            "parametros": parametros,
            "datos_faltantes": faltantes,
            "respuesta_conversacional": "",
        }

    # 2. INTENCIÓN: VACUNACIÓN
    if es_vacuna:
        edad_semanas = None
        m_meses = re.search(r"(\d+(?:[.,]\d+)?)\s*mes(?:es)?", texto_norm)
        m_sem = re.search(r"(\d+(?:[.,]\d+)?)\s*sem(?:anas?)?", texto_norm)
        m_dias = re.search(r"(\d+(?:[.,]\d+)?)\s*d[ií]as?", texto_norm)

        if m_meses:
            meses = float(m_meses.group(1).replace(",", "."))
            if 1.8 <= meses <= 2.2:
                edad_semanas = 8.0
            elif 2.8 <= meses <= 3.2:
                edad_semanas = 12.0
            elif 0.8 <= meses <= 1.2:
                edad_semanas = 4.0
            else:
                edad_semanas = round(meses * 4.33, 1)
        elif m_sem:
            edad_semanas = float(m_sem.group(1).replace(",", "."))
        elif m_dias:
            edad_semanas = round(float(m_dias.group(1).replace(",", ".")) / 7.0, 1)

        parametros = {
            "especie": especie,
            "edad_semanas": edad_semanas,
        }
        faltantes = []
        if not especie:
            faltantes.append("especie (perro o gato)")
        if edad_semanas is None:
            faltantes.append("edad en semanas o meses")

        return {
            "herramienta": "vacunacion",
            "parametros": parametros,
            "datos_faltantes": faltantes,
            "respuesta_conversacional": "",
        }

    # 3. INTENCIÓN: FLUIDOTERAPIA
    if es_fluidos:
        peso_kg = None
        pct_deshid = None

        m_peso = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:kilos?|kg|k\b)", texto_norm)
        if m_peso:
            peso_kg = float(m_peso.group(1).replace(",", "."))

        m_pct = re.search(r"(\d+(?:[.,]\d+)?)\s*%", texto_norm)
        if m_pct:
            pct_deshid = float(m_pct.group(1).replace(",", "."))

        parametros = {
            "especie": especie,
            "peso_kg": peso_kg,
            "porcentaje_deshidratacion": pct_deshid,
        }
        faltantes = []
        if not especie:
            faltantes.append("especie (perro o gato)")
        if peso_kg is None:
            faltantes.append("peso en kg")
        if pct_deshid is None:
            faltantes.append("% de deshidratación")

        return {
            "herramienta": "fluidoterapia",
            "parametros": parametros,
            "datos_faltantes": faltantes,
            "respuesta_conversacional": "",
        }

    return None


def extraer_json_clinico(texto: str) -> Optional[Dict[str, Any]]:
    """Extrae de forma robusta el objeto JSON clínico incluso si el LLM incluye razonamiento."""
    if not texto:
        return None

    # 1. Intento directo si es JSON puro
    try:
        return json.loads(texto.strip())
    except Exception:
        pass

    # 2. Buscar bloques de código markdown ```json ... ```
    code_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", texto)
    if code_match:
        try:
            return json.loads(code_match.group(1).strip())
        except Exception:
            pass

    # 3. Localizar el objeto que contiene la clave 'herramienta' usando JSONDecoder
    idx = texto.find('"herramienta"')
    if idx != -1:
        start_brace = texto.rfind('{', 0, idx)
        if start_brace != -1:
            try:
                obj, _ = json.JSONDecoder().raw_decode(texto[start_brace:])
                if isinstance(obj, dict):
                    return obj
            except Exception:
                pass

    return None


def interpretar_consulta_coloquial(texto_usuario: str) -> Dict[str, Any]:
    """Interpreta texto libre combinando extractor regex determinístico y OpenRouter NLP."""
    # 1. Intentar primero con el extractor local por reglas y regex
    local_parsed = extraer_parametros_regex(texto_usuario)
    if local_parsed and local_parsed.get("herramienta") != "ninguna":
        faltantes_locales = verificar_parametros_herramienta(
            local_parsed["herramienta"], local_parsed.get("parametros", {})
        )
        # Si la regla local obtuvo todos los datos indispensables, retornarla inmediatamente
        if not faltantes_locales:
            return local_parsed

    # 2. Si faltan datos o no se identificó por regex, consultar a OpenRouter NLP
    respuesta_raw = llamar_openrouter(PROMPT_SISTEMA_NLP, texto_usuario)

    if respuesta_raw:
        obj = extraer_json_clinico(respuesta_raw)
        if obj and isinstance(obj, dict) and obj.get("herramienta"):
            return obj
        logger.warning(f"No se pudo extraer JSON de OpenRouter: {respuesta_raw[:150]}")

    # 3. Si OpenRouter falla o devuelve error, usar lo extraído por el extractor local
    if local_parsed:
        return local_parsed

    # 4. Fallback conversacional general
    return {
        "herramienta": "ninguna",
        "parametros": {},
        "datos_faltantes": [],
        "respuesta_conversacional": (
            "🐾 ¡Hola! Soy **VetAssist-AI**, tu asistente clínico veterinario.\n\n"
            "Puedo ayudarte con cálculos determinísticos en:\n"
            "• 💧 **Fluidoterapia:** volumen de reposición y velocidad de goteo.\n"
            "• 🍫 **Toxicidad:** riesgo por consumo de chocolate y teobromina.\n"
            "• 💉 **Vacunación:** cronograma pediátrico y patógenos prevenidos.\n\n"
            "Puedes escribirme tu caso con tus propias palabras (ej. *'Mi perro de 12kg comió 50g de chocolate con leche'*) "
            "o presionar /start para interactuar con botones guiados."
        ),
    }


def verificar_parametros_herramienta(
    herramienta: str,
    parametros: Dict[str, Any]
) -> List[str]:
    """Verifica determinísticamente si los parámetros indispensables de la herramienta están presentes."""
    faltantes: List[str] = []

    if herramienta == "fluidoterapia":
        if not parametros.get("especie") or parametros["especie"] not in ["perro", "gato"]:
            faltantes.append("especie (perro o gato)")
        if parametros.get("peso_kg") is None or parametros.get("peso_kg") <= 0:
            faltantes.append("peso en kg")
        if parametros.get("porcentaje_deshidratacion") is None or parametros.get("porcentaje_deshidratacion") < 0:
            faltantes.append("% de deshidratación")

    elif herramienta == "toxicidad":
        if parametros.get("peso_kg") is None or parametros.get("peso_kg") <= 0:
            faltantes.append("peso del perro en kg")
        if not parametros.get("tipo_chocolate"):
            faltantes.append("tipo de chocolate (blanco, con leche, semiamargo o negro)")
        if parametros.get("gramos_ingeridos") is None or parametros.get("gramos_ingeridos") <= 0:
            faltantes.append("gramos consumidos")

    elif herramienta == "vacunacion":
        if not parametros.get("especie") or parametros["especie"] not in ["perro", "gato"]:
            faltantes.append("especie (perro o gato)")
        if parametros.get("edad_semanas") is None or parametros.get("edad_semanas") < 0:
            faltantes.append("edad en semanas o meses")

    return faltantes


# ==============================================================================
# TECLADOS Y MENÚS INTERACTIVOS
# ==============================================================================

def teclado_menu_principal() -> Any:
    """Menú principal interactivo de VetAssist-AI."""
    if not TELEGRAM_DISPONIBLE:
        return None
    botones = [
        [
            InlineKeyboardButton(
                "💧 Fluidoterapia de Emergencia", callback_data="menu_fluid"
            )
        ],
        [
            InlineKeyboardButton(
                "🍫 Evaluador de Toxicidad", callback_data="menu_tox"
            )
        ],
        [
            InlineKeyboardButton(
                "💉 Cronograma de Vacunación", callback_data="menu_vac"
            )
        ],
    ]
    return InlineKeyboardMarkup(botones)


def teclado_volver_menu() -> Any:
    """Botón simple para regresar al menú principal."""
    if not TELEGRAM_DISPONIBLE:
        return None
    botones = [
        [InlineKeyboardButton("🔙 Volver al Menú Principal", callback_data="menu_main")]
    ]
    return InlineKeyboardMarkup(botones)


# ==============================================================================
# MANEJADOR DE MENSAJES LIBRES COLOQUIALES (AGENTE HÍBRIDO)
# ==============================================================================

async def enviar_o_editar_mensaje_seguro(
    mensaje_objetivo: Any,
    texto: str,
    reply_markup: Any = None
) -> None:
    """Envía o edita un mensaje en Telegram protegiendo contra Message_too_long y Markdown inválido."""
    if not texto:
        texto = "Información clínica procesada."

    # 1. Truncar si excede el límite de Telegram (4096 caracteres)
    if len(texto) > 3800:
        texto = texto[:3750] + "\n\n*(... Mensaje resumido para respetar el límite de Telegram)*"

    # 2. Intentar con ParseMode.MARKDOWN
    try:
        await mensaje_objetivo.edit_text(
            texto,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup,
        )
        return
    except Exception as e_md:
        logger.warning(f"Error con ParseMode.MARKDOWN ({e_md}). Reintentando sin formato Markdown...")

    # 3. Fallback en texto plano sin ParseMode si falló la entidad Markdown
    try:
        await mensaje_objetivo.edit_text(
            texto,
            parse_mode=None,
            reply_markup=reply_markup,
        )
    except Exception as e_plain:
        logger.error(f"Error crítico enviando mensaje seguro: {e_plain}")


async def mensaje_libre_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Procesa consultas en lenguaje natural cuando el usuario no está en un flujo guiado."""
    if not update.message or not update.message.text:
        return

    texto_usuario = update.message.text.strip()
    if not texto_usuario:
        return

    # Mensaje temporal de procesamiento
    aviso = await update.message.reply_text("🐾 Analizando tu consulta clínica...")

    # 1. Interpretar lenguaje coloquial mediante NLP / regex
    resultado_nlp = interpretar_consulta_coloquial(texto_usuario)
    herramienta = resultado_nlp.get("herramienta", "ninguna")
    params = resultado_nlp.get("parametros", {}) or {}

    # 2. Verificar determinísticamente los parámetros requeridos
    faltantes = verificar_parametros_herramienta(herramienta, params)

    # 3. Si faltan datos o es 'ninguna', responder conversacionalmente
    if herramienta == "ninguna" or faltantes:
        resp_conv = resultado_nlp.get("respuesta_conversacional", "").strip()

        if not resp_conv or faltantes:
            campos_str = ", ".join(faltantes)
            resp_conv = (
                f"Entendido. Para calcular el caso con precisión, necesito que me indiques: **{campos_str}**.\n\n"
                "*(También puedes presionar /start para usar los botones interactivos paso a paso)*"
            )

        await enviar_o_editar_mensaje_seguro(
            aviso,
            resp_conv,
            reply_markup=teclado_volver_menu(),
        )
        return

    # 4. Ejecutar la herramienta correspondiente y redactar con Skill
    try:
        if herramienta == "fluidoterapia":
            especie = params["especie"]
            peso = float(params["peso_kg"])
            pct = float(params["porcentaje_deshidratacion"])
            datos = calcular_fluidoterapia(especie, peso, pct)
            respuesta = procesar_respuesta_agente("fluidoterapia", "triaje_urgencias.md", datos)

        elif herramienta == "toxicidad":
            peso = float(params["peso_kg"])
            tipo = str(params["tipo_chocolate"])
            gramos = float(params["gramos_ingeridos"])
            datos = evaluar_toxicidad_chocolate(peso, tipo, gramos)
            respuesta = procesar_respuesta_agente("toxicidad", "triaje_urgencias.md", datos)

        elif herramienta == "vacunacion":
            especie = params["especie"]
            edad = float(params["edad_semanas"])
            datos = generar_cronograma_vacunas(especie, edad)
            respuesta = procesar_respuesta_agente("vacunacion", "comunicacion_tutores.md", datos)

        else:
            await enviar_o_editar_mensaje_seguro(
                aviso,
                "No pude identificar los parámetros clínicos con claridad. Presiona /start para el menú guiado.",
                reply_markup=teclado_volver_menu(),
            )
            return

        await enviar_o_editar_mensaje_seguro(
            aviso,
            respuesta,
            reply_markup=teclado_volver_menu(),
        )

    except ValueError as ve:
        await enviar_o_editar_mensaje_seguro(
            aviso,
            f"⚠️ **Aviso Clínico:** {ve}\n\nPor favor revisa los datos o usa el menú guiado en /start.",
            reply_markup=teclado_volver_menu(),
        )
    except Exception as e:
        logger.error(f"Error procesando herramienta '{herramienta}': {e}", exc_info=True)
        await enviar_o_editar_mensaje_seguro(
            aviso,
            "❌ Ocurrió un inconveniente al procesar los datos. Por favor intenta usando el menú guiado en /start.",
            reply_markup=teclado_volver_menu(),
        )


# ==============================================================================
# MANEJADORES DE COMANDOS Y CONVERSATION HANDLERS (BOTONES GUIADOS)
# ==============================================================================

async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Comando /start: Muestra el saludo y el menú de navegación principal."""
    context.user_data.clear()
    texto = (
        "🐾 **¡Bienvenido a VetAssist-AI!**\n\n"
        "Tu asistente clínico y farmacológico veterinario en tiempo real.\n"
        "Puedes escribirme en lenguaje natural (ej. *'Mi michi de 2 meses necesita vacunas'*) "
        "o seleccionar una herramienta guiada a continuación:"
    )

    if update.message:
        await update.message.reply_text(
            texto,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=teclado_menu_principal(),
        )
    elif update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            texto,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=teclado_menu_principal(),
        )

    return ConversationHandler.END


async def cancel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancela la operación actual y retorna al menú principal."""
    context.user_data.clear()
    texto = "Operación cancelada. Selecciona una herramienta para continuar:"

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            texto, reply_markup=teclado_menu_principal()
        )
    elif update.message:
        await update.message.reply_text(
            texto, reply_markup=teclado_menu_principal()
        )

    return ConversationHandler.END


# ------------------------------------------------------------------------------
# FLUJO 1: FLUIDOTERAPIA (GUIADO)
# ------------------------------------------------------------------------------

async def iniciar_fluidoterapia(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 1: Solicita la especie para el cálculo de fluidos."""
    query = update.callback_query
    await query.answer()

    botones = [
        [
            InlineKeyboardButton("🐶 Perro (Canino)", callback_data="fluid_esp_perro"),
            InlineKeyboardButton("🐱 Gato (Felino)", callback_data="fluid_esp_gato"),
        ],
        [InlineKeyboardButton("🔙 Cancelar", callback_data="menu_cancel")],
    ]
    await query.edit_message_text(
        "💧 **Fluidoterapia y Reposición de Déficit**\n\n"
        "Selecciona la especie del paciente:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(botones),
    )
    return STATE_FLUID_PESO


async def fluid_recibir_especie(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 2: Guarda la especie y solicita el peso corporal."""
    query = update.callback_query
    await query.answer()

    especie = "perro" if "perro" in query.data else "gato"
    context.user_data["fluid_especie"] = especie

    await query.edit_message_text(
        f"Especie seleccionada: **{especie.capitalize()}**.\n\n"
        "Por favor, escribe el **peso del paciente en kg** (por ejemplo: `12.5` o `4`):",
        parse_mode=ParseMode.MARKDOWN,
    )
    return STATE_FLUID_PESO


async def fluid_recibir_peso(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 3: Valida el peso y solicita el porcentaje de deshidratación."""
    texto = update.message.text.strip().replace(",", ".")
    try:
        peso = float(texto)
        if peso <= 0 or peso > 120:
            raise ValueError()
    except ValueError:
        await update.message.reply_text(
            "⚠️ Por favor ingresa un peso válido en kilogramos mayor a 0 y menor a 120 kg (ejemplo: `8.5`):"
        )
        return STATE_FLUID_PESO

    context.user_data["fluid_peso"] = peso

    botones = [
        [
            InlineKeyboardButton("5% (Leve)", callback_data="fluid_pct_5"),
            InlineKeyboardButton("7% (Moderada)", callback_data="fluid_pct_7"),
        ],
        [
            InlineKeyboardButton("8% (Severa 🚨)", callback_data="fluid_pct_8"),
            InlineKeyboardButton("10% (Grave 🚨)", callback_data="fluid_pct_10"),
        ],
        [
            InlineKeyboardButton("12% (Crítica 🚨)", callback_data="fluid_pct_12"),
            InlineKeyboardButton("🔙 Cancelar", callback_data="menu_cancel"),
        ],
    ]
    await update.message.reply_text(
        f"Peso registrado: **{peso} kg**.\n\n"
        "Selecciona el **% de deshidratación estimado** o escríbelo directamente (ej. `8`):",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(botones),
    )
    return STATE_FLUID_DESHIDRATACION


async def fluid_calcular_y_responder(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    pct_valor: float
) -> int:
    """Ejecuta calcular_fluidoterapia, consulta Skill/IA y envía el resultado."""
    especie = context.user_data.get("fluid_especie", "perro")
    peso = context.user_data.get("fluid_peso", 10.0)

    try:
        datos = calcular_fluidoterapia(especie, peso, pct_valor)
    except Exception as e:
        msg = f"❌ Error en el cálculo clínico: {e}"
        if update.callback_query:
            await update.callback_query.edit_message_text(
                msg, reply_markup=teclado_volver_menu()
            )
        else:
            await update.message.reply_text(
                msg, reply_markup=teclado_volver_menu()
            )
        return ConversationHandler.END

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("⏳ Procesando análisis clínico con IA...")
        mensaje_objetivo = update.callback_query.message
    else:
        aviso = await update.message.reply_text("⏳ Procesando análisis clínico con IA...")
        mensaje_objetivo = aviso

    respuesta = procesar_respuesta_agente("fluidoterapia", "triaje_urgencias.md", datos)

    await enviar_o_editar_mensaje_seguro(
        mensaje_objetivo,
        respuesta,
        reply_markup=teclado_volver_menu(),
    )
    context.user_data.clear()
    return ConversationHandler.END


async def fluid_pct_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Maneja el click en los botones rápidos de deshidratación."""
    query = update.callback_query
    pct = float(query.data.replace("fluid_pct_", ""))
    return await fluid_calcular_y_responder(update, context, pct)


async def fluid_pct_texto(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Maneja el ingreso manual por texto del % de deshidratación."""
    texto = update.message.text.strip().replace(",", "").replace("%", "")
    try:
        pct = float(texto)
        if pct < 0 or pct > 15:
            raise ValueError()
    except ValueError:
        await update.message.reply_text(
            "⚠️ Por favor ingresa un porcentaje de deshidratación entre 0 y 15 (ejemplo: `8`):"
        )
        return STATE_FLUID_DESHIDRATACION

    return await fluid_calcular_y_responder(update, context, pct)


# ------------------------------------------------------------------------------
# FLUJO 2: TOXICIDAD POR CHOCOLATE (GUIADO)
# ------------------------------------------------------------------------------

async def iniciar_toxicidad(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 1: Solicita el peso del paciente canino."""
    query = update.callback_query
    await query.answer()

    await query.edit_message_text(
        "🍫 **Evaluador de Toxicidad por Teobromina (Chocolate)**\n\n"
        "Indica el **peso del perro en kg** (por ejemplo: `10` o `25.5`):",
        parse_mode=ParseMode.MARKDOWN,
    )
    return STATE_TOX_PESO


async def tox_recibir_peso(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 2: Guarda el peso y muestra botones de tipos de chocolate."""
    texto = update.message.text.strip().replace(",", ".")
    try:
        peso = float(texto)
        if peso <= 0 or peso > 120:
            raise ValueError()
    except ValueError:
        await update.message.reply_text(
            "⚠️ Por favor ingresa un peso válido mayor a 0 kg (ejemplo: `12`):"
        )
        return STATE_TOX_PESO

    context.user_data["tox_peso"] = peso

    botones = [
        [
            InlineKeyboardButton("⚪ Blanco (0.01 mg/g)", callback_data="tox_tipo_blanco"),
            InlineKeyboardButton("🟤 Con leche (2.4 mg/g)", callback_data="tox_tipo_con leche"),
        ],
        [
            InlineKeyboardButton("🍫 Semiamargo (5.5 mg/g)", callback_data="tox_tipo_semiamargo"),
            InlineKeyboardButton("⬛ Negro/Repostería (14 mg/g)", callback_data="tox_tipo_negro"),
        ],
        [InlineKeyboardButton("🔙 Cancelar", callback_data="menu_cancel")],
    ]

    await update.message.reply_text(
        f"Peso registrado: **{peso} kg**.\n\n"
        "Selecciona el **tipo de chocolate consumido**:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(botones),
    )
    return STATE_TOX_TIPO


async def tox_recibir_tipo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 3: Guarda el tipo de chocolate y solicita los gramos consumidos."""
    query = update.callback_query
    await query.answer()

    tipo = query.data.replace("tox_tipo_", "")
    context.user_data["tox_tipo"] = tipo

    await query.edit_message_text(
        f"Tipo seleccionado: **{tipo.capitalize()}**.\n\n"
        "Por favor escribe la **cantidad aproximada ingerida en gramos** (ejemplo: `50` o `120`):",
        parse_mode=ParseMode.MARKDOWN,
    )
    return STATE_TOX_GRAMOS


async def tox_recibir_gramos(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 4: Valida los gramos, ejecuta la herramienta y responde con la Skill."""
    texto = update.message.text.strip().replace(",", ".")
    try:
        gramos = float(texto)
        if gramos <= 0:
            raise ValueError()
    except ValueError:
        await update.message.reply_text(
            "⚠️ Por favor escribe una cantidad en gramos mayor a 0 (ejemplo: `40`):"
        )
        return STATE_TOX_GRAMOS

    peso = context.user_data.get("tox_peso", 10.0)
    tipo = context.user_data.get("tox_tipo", "con leche")

    aviso = await update.message.reply_text("⏳ Evaluando nivel de toxicidad y riesgo clínico...")

    try:
        datos = evaluar_toxicidad_chocolate(peso, tipo, gramos)
    except Exception as e:
        await aviso.edit_text(
            f"❌ Error al evaluar la toxicidad: {e}",
            reply_markup=teclado_volver_menu(),
        )
        return ConversationHandler.END

    respuesta = procesar_respuesta_agente("toxicidad", "triaje_urgencias.md", datos)

    await enviar_o_editar_mensaje_seguro(
        aviso,
        respuesta,
        reply_markup=teclado_volver_menu(),
    )
    context.user_data.clear()
    return ConversationHandler.END


# ------------------------------------------------------------------------------
# FLUJO 3: CRONOGRAMA DE VACUNACIÓN (GUIADO)
# ------------------------------------------------------------------------------

async def iniciar_vacunacion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 1: Solicita la especie para el plan de inmunización."""
    query = update.callback_query
    await query.answer()

    botones = [
        [
            InlineKeyboardButton("🐶 Perro (Cachorro)", callback_data="vac_esp_perro"),
            InlineKeyboardButton("🐱 Gato (Gatito)", callback_data="vac_esp_gato"),
        ],
        [InlineKeyboardButton("🔙 Cancelar", callback_data="menu_cancel")],
    ]
    await query.edit_message_text(
        "💉 **Cronograma de Vacunación Pediátrica**\n\n"
        "Selecciona la especie del paciente:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(botones),
    )
    return STATE_VAC_EDAD


async def vac_recibir_especie(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Paso 2: Guarda la especie y solicita la edad en semanas."""
    query = update.callback_query
    await query.answer()

    especie = "perro" if "perro" in query.data else "gato"
    context.user_data["vac_especie"] = especie

    botones = [
        [
            InlineKeyboardButton("6 sem", callback_data="vac_edad_6"),
            InlineKeyboardButton("8 sem", callback_data="vac_edad_8"),
            InlineKeyboardButton("10 sem", callback_data="vac_edad_10"),
        ],
        [
            InlineKeyboardButton("12 sem", callback_data="vac_edad_12"),
            InlineKeyboardButton("16 sem", callback_data="vac_edad_16"),
            InlineKeyboardButton("🔙 Cancelar", callback_data="menu_cancel"),
        ],
    ]

    await query.edit_message_text(
        f"Especie seleccionada: **{especie.capitalize()}**.\n\n"
        "Selecciona la **edad actual en semanas** o escríbela directamente (ejemplo: `9`):",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(botones),
    )
    return STATE_VAC_EDAD


async def vac_calcular_y_responder(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    edad_valor: float
) -> int:
    """Ejecuta generar_cronograma_vacunas, aplica comunicacion_tutores.md y responde."""
    especie = context.user_data.get("vac_especie", "perro")

    try:
        datos = generar_cronograma_vacunas(especie, edad_valor)
    except Exception as e:
        msg = f"❌ Error al generar el cronograma: {e}"
        if update.callback_query:
            await update.callback_query.edit_message_text(
                msg, reply_markup=teclado_volver_menu()
            )
        else:
            await update.message.reply_text(
                msg, reply_markup=teclado_volver_menu()
            )
        return ConversationHandler.END

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("⏳ Diseñando plan de vacunación personalizado...")
        mensaje_objetivo = update.callback_query.message
    else:
        aviso = await update.message.reply_text("⏳ Diseñando plan de vacunación personalizado...")
        mensaje_objetivo = aviso

    respuesta = procesar_respuesta_agente("vacunacion", "comunicacion_tutores.md", datos)

    await enviar_o_editar_mensaje_seguro(
        mensaje_objetivo,
        respuesta,
        reply_markup=teclado_volver_menu(),
    )
    context.user_data.clear()
    return ConversationHandler.END


async def vac_edad_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Maneja el click en botones de edad."""
    query = update.callback_query
    edad = float(query.data.replace("vac_edad_", ""))
    return await vac_calcular_y_responder(update, context, edad)


async def vac_edad_texto(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Maneja el ingreso manual de semanas por texto."""
    texto = update.message.text.strip().replace(",", ".")
    try:
        edad = float(texto)
        if edad < 0:
            raise ValueError()
    except ValueError:
        await update.message.reply_text(
            "⚠️ Por favor escribe una edad en semanas válida (ejemplo: `8.5`):"
        )
        return STATE_VAC_EDAD

    return await vac_calcular_y_responder(update, context, edad)


# ==============================================================================
# INICIALIZACIÓN DE LA APLICACIÓN TELEGRAM
# ==============================================================================

def main() -> None:
    """Arranca el bot de Telegram con arquitectura híbrida (Botones + NLP)."""
    if not TELEGRAM_DISPONIBLE:
        print(
            "\n[VetAssist-AI] ⚠️ La librería 'python-telegram-bot' no está instalada.\n"
            "Instala las dependencias del proyecto ejecutando:\n"
            "   pip install -r requirements.txt\n"
        )
        return

    token = os.getenv("TELEGRAM_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")

    if not token:
        logger.error(
            "No se encontró TELEGRAM_TOKEN en las variables de entorno. "
            "Por favor configúralo en el archivo .env."
        )
        print(
            "\n[VetAssist-AI] ⚠️ ALERTA: No se encontró TELEGRAM_TOKEN en .env.\n"
            "Copia '.env.example' a '.env' y coloca el token de tu bot de @BotFather.\n"
        )
        return

    logger.info("Construyendo aplicación de Telegram híbrida...")
    application = Application.builder().token(token).build()

    # 1. ConversationHandler para los 3 flujos clínicos guiados con botones
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start_handler),
            CallbackQueryHandler(iniciar_fluidoterapia, pattern="^menu_fluid$"),
            CallbackQueryHandler(iniciar_toxicidad, pattern="^menu_tox$"),
            CallbackQueryHandler(iniciar_vacunacion, pattern="^menu_vac$"),
        ],
        states={
            STATE_FLUID_PESO: [
                CallbackQueryHandler(fluid_recibir_especie, pattern="^fluid_esp_"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, fluid_recibir_peso),
            ],
            STATE_FLUID_DESHIDRATACION: [
                CallbackQueryHandler(fluid_pct_callback, pattern="^fluid_pct_"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, fluid_pct_texto),
            ],
            STATE_TOX_PESO: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, tox_recibir_peso),
            ],
            STATE_TOX_TIPO: [
                CallbackQueryHandler(tox_recibir_tipo, pattern="^tox_tipo_"),
            ],
            STATE_TOX_GRAMOS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, tox_recibir_gramos),
            ],
            STATE_VAC_EDAD: [
                CallbackQueryHandler(vac_recibir_especie, pattern="^vac_esp_"),
                CallbackQueryHandler(vac_edad_callback, pattern="^vac_edad_"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, vac_edad_texto),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_handler),
            CallbackQueryHandler(cancel_handler, pattern="^menu_cancel$"),
            CallbackQueryHandler(start_handler, pattern="^menu_main$"),
        ],
        allow_reentry=True,
    )

    # 2. Registrar ConversationHandler primero
    application.add_handler(conv_handler)

    # 3. Registrar botón para volver al menú principal en cualquier momento
    application.add_handler(CallbackQueryHandler(start_handler, pattern="^menu_main$"))
    application.add_handler(CommandHandler("start", start_handler))

    # 4. Registrar manejador de mensajes de texto libres (NLP para lenguaje coloquial)
    # Solo se activa cuando el usuario NO está en medio de un flujo guiado de ConversationHandler
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, mensaje_libre_handler)
    )

    logger.info("Bot de VetAssist-AI iniciado correctamente. Esperando interacciones...")
    print("\n✅ [VetAssist-AI] Bot híbrido en ejecución (Polling activo). Presiona Ctrl+C para detener.\n")
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
