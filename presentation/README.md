# Presentación del proyecto (etapa T7)

Deck animado en HTML para explicar el proyecto desde el contexto hasta lo técnico, perfil y entrevista.

## Abrir

- **Archivo listo para compartir:** `urgencias-respiratorias-deck.standalone.html` (un solo archivo, sin dependencias).
- **Fuente editable:** `urgencias-respiratorias-deck.html` + scripts companions (`deck-stage.js`, `deck-enhance.js`, `deck-narration.js`, `deck-export.js`, `narration-script.js`).

## Controles

- `→` / `Espacio` / clic: avanzar paso o slide.
- `←`: retroceder.
- `F`: pantalla completa.
- `S`: vista de slides / rail de miniaturas.
- Pasar el mouse sobre términos con línea punteada muestra tooltips.
- Cada slide incluye **speaker notes** (`data-speaker-notes`) y el texto de narración está en `narration-script.js` (opcional: generar audio con el Audio Studio del deck).

## Estructura (15 slides)

1. Portada
2. Contexto y relevancia actual
3. Pregunta rectora
4. Fuentes de datos
5. Arquitectura end-to-end
6. Capa de datos y calidad
7. Modelo de pronóstico probabilístico
8. Resultados por horizonte
9. Alertas
10. Escenarios de frío
11. Capa de IA Gemini con guardarraíles
12. Dashboard + app
13. Traducción GCP → AWS
14. Perfil y habilidades demostradas
15. Cierre y guion de entrevista

## Reconstruir el standalone

```bash
node /Users/julio/.config/opencode/skills/opendeck/assets/build-standalone.mjs \
  urgencias-respiratorias-deck.html
```
