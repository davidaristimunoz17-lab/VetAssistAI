# 🐾 VetAssist-AI: Asistente Clínico Veterinario Híbrido

[![Python Version](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![Telegram Bot](https://img.shields.io/badge/Telegram-@VetAssistAIbot-0088cc.svg?logo=telegram)](https://t.me/VetAssistAIbot)
[![GitHub Pages](https://img.shields.io/badge/Landing_Page-GitHub_Pages-0d9488.svg)](https://davidaristimunoz17-lab.github.io/VetAssistAI/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests: Pytest](https://img.shields.io/badge/Tests-10%2F10%20Passing-brightgreen.svg)](tests/)

> **VetAssist-AI** es un asistente clínico y farmacológico veterinario en tiempo real conectado a Telegram. Implementa una **arquitectura híbrida** que combina herramientas matemáticas y determinísticas en Python puro con razonamiento asistido por Modelos de Lenguaje (OpenRouter) y criterios clínicos estructurados en *Skills* de triaje.

---

## 👨‍⚕️ Información Académica del Proyecto

* **Autor:** David Aristizábal Muñoz
* **Programa:** Medicina Veterinaria
* **Institución:** Corporación Universitaria Unilasallista
* **Asignatura:** IA en la Formación Profesional
* **Repositorio Oficial:** [github.com/davidaristimunoz17-lab/VetAssistAI](https://github.com/davidaristimunoz17-lab/VetAssistAI)
* **Bot de Telegram:** [@VetAssistAIbot](https://t.me/VetAssistAIbot)
* **Landing Page Pública:** [davidaristimunoz17-lab.github.io/VetAssistAI](https://davidaristimunoz17-lab.github.io/VetAssistAI/)

---

## 🎯 Problema Clínico Abordado

En la práctica clínica veterinaria de urgencias y consulta externa, los profesionales y tutores enfrentan desafíos críticos:
1. **Riesgo de error en cálculos bajo estrés:** Errores de dosificación hídrica o mala estimación del goteo en deshidrataciones graves pueden desembocar en shock hipovolémico o sobrecarga circulatoria.
2. **Intoxicaciones agudas por metilxantinas:** La ingesta accidental de chocolate requiere calcular la dosis exacta en $\text{mg/kg}$ de teobromina según el tipo de producto para diferenciar un cuadro gastrointestinal leve de una emergencia cardiotóxica y convulsiva letal.
3. **Brecha de comunicación con los tutores:** Los planes de vacunación a menudo contienen términos técnicos complejos que dificultan el entendimiento de la importancia de prevenir patógenos letales como el Parvovirus o la Panleucopenia felina.

**VetAssist-AI** resuelve este problema mediante un sistema desacoplado: los cálculos clínicos son determinísticos y matemáticamente exactos en Python puro, mientras que la IA se encarga de la empatía, el lenguaje coloquial y la pedagogía médica.

---

## 🏛️ Arquitectura Híbrida del Sistema

```text
                                  ┌──────────────────────────────┐
                                  │   Usuario en Telegram        │
                                  └──────────────┬───────────────┘
                                                 │
                                                 ▼
                                      ┌────────────────────┐
                                      │      main.py       │
                                      └──────────┬─────────┘
                                                 │
                      ┌──────────────────────────┴──────────────────────────┐
                      ▼                                                     ▼
           [Canal 1: Botones Guiados]                           [Canal 2: Chat Libre / NLP]
          (ConversationHandler /start)                     (Jergas: "michi", "media barra", etc.)
                      │                                                     │
                      │                                                     ▼
                      │                                       ┌───────────────────────────┐
                      │                                       │ Extractor Regex Local +   │
                      │                                       │ OpenRouter API (NLP)      │
                      │                                       └─────────────┬─────────────┘
                      │                                                     │
                      └──────────────────────────┬──────────────────────────┘
                                                 ▼
                                      ┌────────────────────┐
                                      │   /tools (Python)  │
                                      └──────────┬─────────┘
                                                 │
                                 ┌───────────────┼───────────────┐
                                 ▼               ▼               ▼
                          fluidoterapia.py  toxicidad.py   vacunacion.py
                                 └───────────────┼───────────────┘
                                                 │ (Diccionario clínico exacto)
                                                 ▼
                                      ┌────────────────────┐
                                      │  /skills (Markdown)│
                                      └──────────┬─────────┘
                                                 │
                                 ┌───────────────┴───────────────┐
                                 ▼                               ▼
                        triaje_urgencias.md             comunicacion_tutores.md
                      (Alertas Shock ≥ 8% y            (Explicación empática de
                       Cardiotoxicidad > 40 mg/kg)      patógenos según WSAVA)
                                 └───────────────┬───────────────┘
                                                 │
                                                 ▼
                                      ┌────────────────────┐
                                      │ Redacción con IA   │
                                      │ (OpenRouter / Fall)│
                                      └──────────┬─────────┘
                                                 │ (Mensaje Seguro < 4096 char)
                                                 ▼
                                  ┌──────────────────────────────┐
                                  │   Respuesta en Telegram      │
                                  └──────────────────────────────┘
```

---

## 🛠️ Herramientas Clínicas y Reglas de Triaje

| Herramienta | Parámetros Requeridos | Fórmulas Clínicas / Criterios | Regla Crítica de Triaje |
| :--- | :--- | :--- | :--- |
| **`tools/fluidoterapia.py`** | `especie`, `peso_kg`, `porcentaje_deshidratacion` | • Mantenimiento: $50\text{ ml/kg/d}$ (canino), $40\text{ ml/kg/d}$ (felino).<br>• Déficit: $\text{peso} \times \%_{\text{deshid}} \times 10\text{ ml}$.<br>• Macrogotero ($20\text{ gtt/ml}$) y Microgotero ($60\text{ gtt/ml}$). | **Si $\% \ge 8\%$:** Activa alerta roja `🚨 URGENCIA VETERINARIA INMEDIATA`, advierte riesgo de shock hipovolémico y colapso renal antes de mostrar los volúmenes. |
| **`tools/toxicidad.py`** | `peso_kg`, `tipo_chocolate`, `gramos_ingeridos` | • Blanco ($0.01\text{ mg/g}$), Leche ($2.4\text{ mg/g}$), Semiamargo ($5.5\text{ mg/g}$), Negro ($14\text{ mg/g}$).<br>• Dosis calculada: $\text{mg teobromina} / \text{peso kg}$. | **Si dosis $> 40\text{ mg/kg}$:** Activa alerta roja `🚨 URGENCIA VETERINARIA INMEDIATA` por riesgo de cardiotoxicidad (arritmias ventriculares) y neurotoxicidad (convulsiones). |
| **`tools/vacunacion.py`** | `especie`, `edad_semanas` | • Perro: Puppy (6-8s), Polivalente (9-11s), Refuerzo+Lepto (12-14s), Rabia (16s).<br>• Gato: Triple (8s), Refuerzo+FeLV (11-12s), Rabia (16s). | Presenta fechas sugeridas y traduce patógenos biomédicos a lenguaje cálido y empático para el tutor. |

---

## 📁 Estructura del Repositorio

```text
VetAssist-AI/
├── docs/                        # Landing page web para GitHub Pages
│   └── index.html               # Presentación moderna (HTML5/CSS3) con Giscus
├── skills/                      # Directrices clínicas y guardarraíles para la IA
│   ├── triaje_urgencias.md      # Protocolos de shock y cardiotoxicidad
│   ├── comunicacion_tutores.md  # Diccionario pedagógico de patógenos
│   └── README.md
├── tools/                       # Algoritmos determinísticos en Python puro
│   ├── __init__.py              # Exportación modular de herramientas
│   ├── fluidoterapia.py         # Mantenimiento, deshidratación y velocidades
│   ├── toxicidad.py             # Toxicocinética de teobromina
│   └── vacunacion.py            # Protocolos WSAVA pediátricos
├── tests/                       # Suite de pruebas automatizadas
│   └── test_tools.py            # 10 tests unitarios con validaciones límite
├── .env.example                 # Plantilla pública de variables de entorno
├── .gitignore                   # Exclusión estricta de .env, venv y cachés
├── main.py                      # Orquestador del bot de Telegram y motor NLP
├── pytest.ini                   # Configuración de ejecución para pytest
├── requirements.txt             # Dependencias del proyecto
└── README.md                    # Documentación oficial
```

---

## 🚀 Instalación y Puesta en Marcha Local

### 1. Clonar el repositorio
```bash
git clone https://github.com/davidaristimunoz17-lab/VetAssistAI.git
cd VetAssistAI
```

### 2. Crear y activar el entorno virtual
* **En Windows:**
  ```bash
  python -m venv venv
  venv\Scripts\activate
  ```
* **En Linux / macOS:**
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```

### 3. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 4. Configurar las variables de entorno
Copia la plantilla `.env.example` a un archivo local `.env`:
```bash
# En Windows (PowerShell):
Copy-Item .env.example .env

# En Linux / macOS:
cp .env.example .env
```
Edita `.env` con tus credenciales:
```env
TELEGRAM_TOKEN="tu_token_de_botfather"
OPENROUTER_API_KEY="tu_api_key_de_openrouter"
OPENROUTER_MODEL="nvidia/nemotron-3.5-lightning:free"
```

### 5. Ejecutar la suite de pruebas unitarias
```bash
pytest
```
*Resultado esperado: `10 passed in 0.03s`.*

### 6. Iniciar el Asistente en Telegram
```bash
python main.py
```
Abre Telegram, busca **[@VetAssistAIbot](https://t.me/VetAssistAIbot)** y envía `/start`.

---

## 💬 Demostración de Uso en Telegram

### Modo 1: Flujo Guiado con Botones
1. Envía `/start`.
2. Selecciona `💧 Fluidoterapia de Emergencia`, `🍫 Evaluador de Toxicidad` o `💉 Cronograma de Vacunación`.
3. Sigue los botones interactivos paso a paso.

### Modo 2: Chat Libre con Lenguaje Coloquial
El bot comprende modismos, unidades cotidianas y faltas de ortografía:
* *"Mi michi tiene 2 meses, ¿qué vacunas le tocan?"* $\rightarrow$ Detecta especie felina, 8 semanas de edad y genera el cronograma empático.
* *"Mi perrito de 10 kilos se comió media barra de 100g de chocolate negro"* $\rightarrow$ Detecta canino de 10 kg, 50 g de chocolate negro ($14\text{ mg/g}$), calcula $70\text{ mg/kg}$ y activa alerta `🚨 URGENCIA VETERINARIA INMEDIATA`.
* *"Hola, mi perrita necesita suero"* $\rightarrow$ Detecta intención de fluidoterapia y solicita empáticamente únicamente el peso y el % estimado.

---

## ⚠️ Descargo de Responsabilidad Clínica

Este software es un proyecto de investigación y desarrollo académico enmarcado en el programa de **Medicina Veterinaria** de la **Corporación Universitaria Unilasallista**. Los cálculos y sugerencias emitidos por **VetAssist-AI** constituyen herramientas de soporte referencial y en ningún caso sustituyen la evaluación médica presencial, diagnóstico ni tratamiento de un Médico Veterinario matriculado.

---

## 📄 Licencia

Este proyecto está bajo la Licencia MIT. Consulta el archivo `LICENSE` para más detalles.
