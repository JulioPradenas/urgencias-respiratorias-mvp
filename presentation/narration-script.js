window.__NARRATION = {
  voiceId: "",
  modelId: "eleven_multilingual_v2",
  gapSeconds: 0.5,
  slides: [
    {
      lines: [
        "Bienvenidos. Este proyecto convierte una pregunta de gestión pública en un sistema reproducible de datos, pronóstico y decisión."
      ]
    },
    {
      lines: [
        "Cada invierno, la red asistencial decide turnos, camas y derivaciones con semanas de anticipación.",
        "La presión es estacional: picos de consultas respiratorias por frío y contaminación, con capacidad acotada.",
        "Los datos públicos existen, pero solos no son señal: el valor está en modelarlos y convertirlos en decisiones.",
        "La capa de inteligencia artificial acerca los datos a las personas, pero las alertas y el pronóstico salen de lógica medible y auditable."
      ]
    },
    {
      lines: [
        "La pregunta rectora es cuántas consultas respiratorias esperar por Servicio de Salud y semana en las próximas cuatro semanas, con qué incertidumbre y cuándo alertar.",
        "Primero, ¿dónde? Trabajamos a nivel de Servicio de Salud, desde los establecimientos.",
        "Segundo, ¿cuándo? Semana epidemiológica y horizontes de una a cuatro semanas.",
        "Tercero, ¿cuánto? Usamos la mediana P50 como estimación central.",
        "Cuarto, ¿cuándo es riesgo? Usamos P90 y P95 para medir exceso potencial sobre la línea base."
      ]
    },
    {
      lines: [
        "Usamos dos fuentes públicas y gratuitas: DEIS SADU y Open-Meteo.",
        "DEIS publica once años de atenciones por establecimiento, semana, causa y edad: tres punto ocho millones de filas.",
        "Open-Meteo aporta climatología histórica diaria para dieciséis regiones sin API key.",
        "Es importante ser honestos: no hay dato público de camas. Aproximamos saturación como exceso sobre línea base estacional."
      ]
    },
    {
      lines: [
        "La arquitectura tiene cinco responsabilidades claras, desde la fuente hasta el consumo.",
        "Ingesta en Python: descarga consciente del WAF, reintentos y Parquet local.",
        "Luego cargamos por lotes a BigQuery Sandbox en datasets aislados: bronze, silver y gold.",
        "dbt transforma con contratos, vistas, tablas intermedias y marts, respaldados por tests.",
        "La capa analítica entrena el modelo cuantílico, calibra y genera alertas y escenarios.",
        "El consumo ocurre en Streamlit: dashboard ejecutivo y una pestaña de inteligencia artificial con guardarraíles."
      ]
    },
    {
      lines: [
        "La capa de datos está separada en bronze, silver y gold.",
        "Bronze guarda los agregados crudos conformados y la dimensión de servicios.",
        "Plata tipa, pivotea causas y calcula cobertura semanal.",
        "Oro expone hechos de urgencias, clima semanal, pronóstico, alertas y escenarios.",
        "El build de dbt pasa cincuenta y un pruebas: cero duplicados, cero negativos, cuarenta y ocho filas en cuarentena y detección de semanas parciales."
      ]
    },
    {
      lines: [
        "El modelo es probabilístico: P50 es el centro y P10-P90 es el riesgo.",
        "Diseñé features sin fuga: lags, medias móviles, clima de la semana origen y calendario objetivo, con backtest temporal.",
        "La calibración conformal mejora la cobertura de cero sesenta y tres a cero setenta y tres, pero aún está bajo el ochenta por ciento nominal. Lo reconocemos como siguiente ajuste."
      ]
    },
    {
      lines: [
        "En el backtest, el error crece con el horizonte, como es esperable: de trescientos sesenta y cuatro a setecientos doce en MAE; y usamos pinball loss para evaluar los cuantiles, no solo el promedio."
      ]
    },
    {
      lines: [
        "Para pasar de pronóstico a acción, definimos un baseline estacional con años anteriores, sin fuga.",
        "La regla de alerta es el cuociente P90 sobre baseline, con cuatro niveles: verde, amarilla, naranja y roja.",
        "En el holdout, la regla obtiene buen recall, ochenta y cuatro por ciento, pero baja precisión, treinta y tres por ciento.",
        "Eso significa que sobre-dispara: es útil como priorización, pero hay que endurecer el umbral antes de usarla operativamente."
      ]
    },
    {
      lines: [
        "Los escenarios de frío son sensibilidad observacional, no causal.",
        "Comparamos semanas frías versus suaves en invierno por servicio y obtenemos una razón que va de uno a uno coma veintinueve.",
        "La aplicamos al pronóstico en tres escenarios: normal, frío moderado y frío extremo.",
        "Sirve para conversar capacidad y priorización con supuestos explícitos, nunca como una política."
      ]
    },
    {
      lines: [
        "La capa de IA con Gemini es un traductor controlado de preguntas a SQL de solo lectura.",
        "El usuario pregunta en español, Gemini genera SQL sobre gold_resp y la app lo valida y ejecuta.",
        "Los guardarraíles bloquean DML, DDL, múltiples sentencias, comentarios y limitan a mil filas y cincuenta megas.",
        "La inteligencia artificial no decide alertas ni escribe datos: las decisiones siguen siendo reproducibles y auditables."
      ]
    },
    {
      lines: [
        "La app reúne dos preguntas en un solo lugar: el dashboard responde qué está pasando y qué esperar; la pestaña de Gemini permite preguntar en lenguaje natural con SQL validado y trazable."
      ]
    },
    {
      lines: [
        "Para llevar esto a AWS, lo importante no es memorizar servicios, sino traducir por función: S3 y Redshift Serverless reemplazan a BigQuery, COPY con rol IAM reemplaza al load job, dbt-redshift mantiene los contratos y la lógica de pronóstico y alertas queda igual."
      ]
    },
    {
      lines: [
        "Este proyecto demuestra un perfil híbrido.",
        "En Data Engineering: ingesta resiliente, modelado por capas, dbt, calidad y control de costos.",
        "En BI y analítica: traducción de una pregunta pública a KPIs, métricas correctas y narrativa visual.",
        "En Data Science aplicado: pronóstico probabilístico, calibración conformal, backtest temporal, alertas y gobernanza de IA."
      ]
    },
    {
      lines: [
        "En una frase: convertí una pregunta de gestión pública en un sistema reproducible de datos, pronóstico y decisión. Gracias."
      ]
    }
  ]
};
