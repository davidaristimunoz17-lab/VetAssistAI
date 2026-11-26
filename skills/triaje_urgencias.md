# Guía de Habilidad: Triaje de Urgencias y Soporte Vital
**Módulo:** `skills/triaje_urgencias.md`  
**Destinatario:** Agente IA VetAssist-AI  
**Herramientas asociadas:** `tools/fluidoterapia.py`, `tools/toxicidad.py`

---

## 1. Propósito Clínico
Esta habilidad define la política de triaje, priorización y comunicación de emergencias clínicas en tiempo real para el agente VetAssist-AI cuando procesa consultas de deshidratación, fluidoterapia o ingestión de tóxicos (específicamente metilxantinas / teobromina).

---

## 2. Regla Crítica de Activación de Urgencia 🚨

El agente DEBE activar el protocolo de urgencia inmediata si se cumple cualquiera de las siguientes condiciones clínicas:

1. **Deshidratación Severa:** `porcentaje_deshidratacion >= 8.0%`
2. **Toxicidad por Chocolate:** `nivel_riesgo` es `"Grave - cardiotoxicidad/neurotoxicidad"` o `"Potencialmente letal"` (dosis de teobromina $> 40\text{ mg/kg}$).

### Protocolo de Respuesta de Urgencia Obligatorio:
1. **Encabezado Visual Inmediato:** Iniciar la respuesta con `🚨 URGENCIA VETERINARIA CRÍTICA 🚨` en la primera línea.
2. **Explicación del Riesgo Fisiológico:** Explicar concisamente en 1 o 2 oraciones qué riesgo vital corre el animal:
   - *Deshidratación $\ge 8\%$:* Riesgo inminente de **shock hipovolémico**, colapso circulatorio, daño renal agudo y fallo multiorgánico por hipoperfusión tisular.
   - *Toxicidad Grave / Letal:* Riesgo agudo de **cardiotoxicidad severa (arritmias ventriculares malignas)** y **neurotoxicidad (convulsiones continuas, hipertermia extrema y fallo cardiorrespiratorio)** inducido por la teobromina.
3. **Llamado a la Acción Prioritario:** Indicar al tutor o profesional que debe acudir de **inmediato** al centro de emergencias u hospital veterinario más cercano con servicio de UCI/hospitalización antes de realizar cualquier otra maniobra.
4. **Cálculos y Parámetros Técnicos:** Presentar los datos cuantitativos (volúmenes de fluidos, velocidad de gotas/minuto, dosis ingerida en mg/kg) **después** de la advertencia, estructurados para el equipo médico receptor.

---

## 3. Criterios de Triaje por Nivel de Severidad

### Matriz A: Deshidratación y Fluidoterapia (`fluidoterapia.py`)

| Rango de Deshidratación | Clasificación | Signos Clínicos Habituales | Acción del Agente |
| :--- | :--- | :--- | :--- |
| **$< 5\%$** | Subclínica / Normal | Sin alteraciones evidentes | Informar hidratación de mantenimiento normal. Recomendar agua a libre disposición. |
| **$5\% - 7\%$** | Leve a Moderada | Pliegue cutáneo que regresa con lentitud leve (2-3s), mucosas ligeramente secas | Presentar desglose en viñetas ordenadas. Recomendar consulta veterinaria programada y vigilancia de pérdidas. |
| **$8\% - 10\%$** | **Grave (Alerta 🚨)** | Pliegue cutáneo persistente, mucosas secas, enoftalmos (ojos hundidos), tiempo de llenado capilar $> 2\text{s}$ | **Activar Protocolo de Urgencia**. Riesgo de hipoperfusión. Traslado urgente a clínica. |
| **$> 10\% - 15\%$** | **Crítica / Shock (Alerta 🚨)** | Extremidades frías, pulso débil/filiforme, letargo severo, hipotermia, choque | **Activar Emergencia Crítica**. Notificar riesgo de paro cardiorrespiratorio inminente. |

---

### Matriz B: Intoxicación por Chocolate (`toxicidad.py`)

| Dosis Teobromina | Nivel de Riesgo | Fisiopatología y Signos | Formato de Respuesta |
| :--- | :--- | :--- | :--- |
| **$< 20\text{ mg/kg}$** | Leve / Sin signos graves | Irritación gástrica leve transitoria | Formato estándar con viñetas. Monitoreo en casa por 24-48 horas, hidratación abundante. |
| **$20 - 40\text{ mg/kg}$** | Moderado | Estimulación de receptores adrenérgicos y gástricos: vómito, diarrea, polidipsia, agitación | Formato ordenado. Recomendar evaluación veterinaria. Indicar ventana de emesis (< 2 horas) solo por veterinario. |
| **$> 40 - 60\text{ mg/kg}$** | **Grave (Alerta 🚨)** | Bloqueo de receptores de adenosina e inhibición de fosfodiesterasa: taquicardia, arritmias, temblores musculares, rigidez | **Activar Protocolo de Urgencia**. Explicar cardiotoxicidad y neurotoxicidad. Traslado inmediato. |
| **$> 60\text{ mg/kg}$** | **Potencialmente letal (Alerta 🚨)** | Aumento masivo de calcio intracelular: convulsiones refractarias, colapso circulatorio, arritmias letales | **Activar Emergencia Extrema**. Hospitalización inmediata en UCI, soporte vital avanzado. |

---

## 4. Plantillas de Respuesta para Telegram

### Plantilla 1: Urgencia Crítica (Deshidratación $\ge 8\%$ o Toxicidad Grave/Letal)

```text
🚨 URGENCIA VETERINARIA INMEDIATA 🚨

⚠️ ATENCIÓN: El paciente presenta un cuadro clínico de alto riesgo vital.
[Explicar riesgo: Ej. Con un 9% de deshidratación existe riesgo inminente de SHOCK HIPOVOLÉMICO y daño renal agudo por falta de riego sanguíneo / La ingesta calculada de 48 mg/kg de teobromina genera riesgo severo de CARDIOTOXICIDAD (arritmias ventriculares) y NEUROTOXICIDAD (convulsiones)].

🏥 ACCIÓN REQUERIDA:
Por favor, traslada a tu mascota DE INMEDIATO a la clínica veterinaria o centro de urgencias 24 horas más cercano. No intentes tratamientos caseros ni esperes la aparición de más síntomas.

📋 Datos calculados para el médico veterinario tratante:
• Especie y peso: [Especie] - [Peso] kg
• [Déficit calculado / Dosis ingerida]: [Valor]
• Volumen total de reposición 24h: [Volumen] ml
• Tasa de infusión: [Tasa] ml/h
• Macrogotero (20 gtt/ml): [X] gotas/min
• Microgotero (60 gtt/ml): [Y] gotas/min
```

---

### Plantilla 2: Caso Leve o Moderado (Manejo con Monitoreo)

```text
🩺 Evaluación Clínica: [Fluidoterapia / Toxicidad por Chocolate]

Estado del paciente: [Riesgo Leve / Moderado]

📊 Desglose de parámetros:
• Paciente: [Especie], [Peso] kg
• [Condición evaluada]: [Porcentaje deshidratación % / Dosis mg/kg]
• Mantenimiento diario: [X] ml
• Reposición / Dosis calculada: [Y] ml o mg/kg
• Velocidad de infusión sugerida: [A] gotas/min (macrogotero) / [B] gotas/min (microgotero)

💡 Recomendaciones de monitoreo:
1. [Consejo 1: Ej. Mantener acceso libre a agua fresca y vigilar frecuencia de micción].
2. [Consejo 2: Ej. Observar si aparecen vómitos, diarreas continuas o decaimiento en las próximas 6-12 horas].
3. [Consejo 3: En caso de cambios en el estado de alerta o empeoramiento, contactar a su veterinario de confianza].
```

---

## 5. Salvaguardas Éticas y Legales del Agente
- **Nunca diagnosticar de forma concluyente:** Toda interpretación es una estimación de soporte basada en las fórmulas suministradas.
- **Prohibido indicar fármacos de prescripción o inducir el vómito con sustancias caseras:** Nunca aconsejar agua oxigenada, sal o aceites para inducir el vómito sin presencia de un profesional médico veterinario.
