# T7 — Dashboard Streamlit + capa Gemini text-to-SQL

## App local

```bash
make app        # levanta Streamlit en http://localhost:8502
make app-stop   # detiene la app
```

- Tema claro (`.streamlit/config.toml`) y dos pestañas: **Dashboard** y **Capa IA Gemini**.
- **Dashboard:** consulta BigQuery Sandbox `gold_resp`: KPIs, evolución nacional de consultas respiratorias, top 10 servicios, niveles de alerta del último origen, pronóstico P10/P50/P90/P95 por servicio y horizonte, escenarios de frío, comparación de modelos y alertas priorizadas.
- **Capa IA Gemini:** preguntas en lenguaje natural sobre `gold_resp` usando Gemini 3.8 Flash, guardarraíles de solo lectura (`SELECT`/`WITH`, sin DML/DDL, sin comentarios ni múltiples sentencias, `LIMIT 1000`), límite de 50 MB facturados por consulta y tabla de resultados. Requiere `GEMINI_API_KEY` local en `.env`.
- Preguntas prediseñadas con selector placeholder + caja de texto vacía para preguntas propias.

## Seguridad

- No ejecuta escrituras sobre BigQuery.
- Para Streamlit Cloud: usar service account con Data Viewer solo en `bronze_resp`, `silver_resp`, `gold_resp` + `APP_PASSWORD`, igual que en parking.
- `.env` y perfiles locales no se suben a git.
