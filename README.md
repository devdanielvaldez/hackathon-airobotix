# VeriPaper

**Revisión de papers científicos con agentes de IA: reproduce el análisis y cita la evidencia.**
Autor: **Daniel Valdez** · <hello@daniel-valdez.com> · AI Robotix Hackathon 2026

VeriPaper lee un paper junto con sus datos, suplementos y código. Extrae las afirmaciones principales, reparte el trabajo entre agentes especialistas que **rehacen los cálculos** en un sandbox y genera un dossier en el que **cada hallazgo apunta a su fuente exacta**: paper ID + página, sección, tabla o figura, o archivo + filas o líneas. Antes de escribir el dossier, un verificador automático comprueba cada cita.

---

## Ejecución rápida (un solo comando)

```bash
cp .env.example .env          # añade GEMINI_API_KEY (y opcionalmente NCBI / OpenAlex)
./run.sh /ruta/a/papers       # una carpeta de paper o una colección (una subcarpeta por paper)
```

Salida en `./output/`:

```
output/
  <paper_id>/dossier.md         dossier legible
  <paper_id>/dossier.json       mismo contenido, estructurado
  <paper_id>/claims.json        claims extraídos con su ubicación
  <paper_id>/plan.json          agentes que creó el orquestador
  <paper_id>/agents/*.jsonl     transcripción de cada agente (cada paso y cada herramienta)
  <paper_id>/workers/<id>/      código ejecutado, stdout, stderr y resultados
  <paper_id>/rejected_citations.json   citas que el verificador descartó
  collection_summary.md         resumen de la colección
  events.jsonl                  registro completo de la ejecución
```

Requisitos: Rust ≥ 1.80 y Python ≥ 3.10. **La capa Python no tiene dependencias externas** (solo stdlib). `run.sh` compila el core en la primera ejecución.
Con Docker: `PAPERS=/ruta/a/papers docker compose run --rm review /papers`. La imagen incluye pandas, scipy, statsmodels y R para los workers.

Sin `GEMINI_API_KEY` el sistema funciona en **modo offline**: ingesta, segmentación, índice, localización de claims, comprobación de que los datos se pueden leer y detección de vacíos de información. No emite veredictos, porque sin modelo serían adivinanzas, y lo indica de forma explícita.

## Arquitectura

```
                ┌──────────────── React UI (web/) ────────────────┐
                │ proyectos · archivos · registro en vivo · dossiers │
                └───────────────┬─────────────────────────────────┘
                                │ HTTP + SSE
┌───────────────────────────────▼──────────────────────────────────────┐
│ veripaper (Rust) — core/                                                 │
│  ingest/   PDF por página, secciones, captions, imágenes; CSV/XLSX → CSV│
│  store     índice vectorial embebido (f32 + jsonl), búsqueda híbrida    │
│  verify    verificador de citas (quote ↔ ubicación)                    │
│  sandbox   workers: scripts con límites de CPU/tiempo/salida           │
│  browser   navegador propio para agentes (HTTP→texto, caché, sin Chrome)│
│  server    API de proyectos, uploads, ingesta, eventos                 │
└───────────────────────────────▲──────────────────────────────────────┘
                                │ subprocess JSON
┌───────────────────────────────┴──────────────────────────────────────┐
│ veripaper (Python) — agents/                                        │
│  orchestrator  extrae claims → decide qué agentes crear → reparte      │
│  agents        methods · stats · data · code · figures · literature    │
│                · domain expert (a medida)                              │
│  tools         PubMed/NCBI E-utilities · NCBI Gene · OpenAlex · web    │
│  dossier       verifica citas → fusiona veredictos → redacta → render  │
└──────────────────────────────────────────────────────────────────────┘
```

**Por qué esta división:** todo lo pesado y repetitivo (parsing, búsqueda, ejecución, red) está en Rust, paralelizado con rayon. La ingesta de los 5 papers del starter, unos 4.700 chunks, tarda unos 8 s. El razonamiento está en Python, donde es más fácil iterar los prompts.

### 1. Cómo lee cada paper
- Cada archivo se **clasifica** (paper, suplemento, tabla, código, documentación, imagen, binario).
- PDF: texto **por página**, detección de secciones, captions de tablas y figuras con su página, y extracción de imágenes embebidas.
- Hojas de cálculo: cada hoja se normaliza a CSV, se detecta la fila de encabezado y se calculan estadísticas por columna.
- Código y documentación: ventanas de líneas con `L<inicio>-L<fin>`.
- Todo se segmenta en chunks con un **Locator** (`paper_id, file, page, section, label, row_start/end, line_start/end`) y se indexa.
- El usuario puede describir cada archivo (`descriptions.json`); esas notas llegan a los agentes.

### 2. Cómo verifica los claims
1. El **orquestador** extrae entre 3 y 8 claims principales, cada uno con su ubicación y una cita textual.
2. Planifica los agentes según lo que hay: sin datos no se crea el auditor de datos, sin código no se crea el reproductor de código. El máximo de agentes es `VERIPAPER_MAX_AGENTS`.
3. Los agentes trabajan en paralelo con herramientas: `search_paper`, `read_page`, `read_table`, **`run_python`** (worker en sandbox con los datos montados en `./inputs`), `look_at_image` (visión), PubMed, OpenAlex, NCBI Gene, búsqueda web y `fetch_url`.
4. Cada veredicto (Verified / Contradicted / Cannot be assessed) lleva evidencia con una **cita textual**.

### 2b. Verificación determinista (Python, sin LLM, siempre activa)
- **`veristats`** (`agents/veripaper/stats/veristats.py`) es una librería estadística en Python puro, con exactitud de ~1e-10 en las distribuciones. Incluye: distribuciones normal, t, χ² y F; p-values desde z, t, χ², F y r; test de dos proporciones; χ² de contingencia; Fisher exacto; OR y RR con IC; IC de Wilson; Z de una diferencia; p desde un IC; simetría de IC en escala log; SE de AUC (Hanley-McNeil); test GRIM; e intervalos de redondeo. Está **importada automáticamente en cada worker**, así que los agentes la usan sin depender de scipy.
- **Statcheck** (`stats/statcheck.py`) extrae del texto los estadísticos reportados (t, F, χ², Z, r, OR/HR/RR con IC, y "a ± se frente a b ± se (Z = …)"). Los recalcula teniendo en cuenta el redondeo y marca las inconsistencias y los **errores de decisión** (cuando el error cambia la significancia a 0.05). Cada resultado queda citado con página y texto literal.
- **Cruce datos ↔ paper** (`stats/crosscheck.py`) busca los valores distintivos de cada tabla suministrada en el texto del paper y dice en qué página aparecen y cuáles no. Las hojas con datos crudos se marcan como "requiere re-análisis" en lugar de darse como fallidas.
- Los resultados entran en el dossier (secciones 3, 4 y 5) y se pasan a los agentes como pistas.

Ejemplo real (Strittmatter 1993, p.1): el paper reporta 0.50 ± 0.06 frente a 0.16 ± 0.03 con **Z = 2.44**. Con esos números, (m1 − m2)/√(se1² + se2²) = **5.07**. Statcheck lo marca como problema documentado: los ± podrían ser desviaciones estándar en vez de errores estándar, o se usó otro test. El p = 0.014 sí es coherente con Z = 2.44.

Tests: `cd agents && python3 -m unittest discover tests` (valores de referencia de scipy).

### 2c. Flujos de investigación de segunda pasada
- **Ronda de vacíos (`gap_closer`):** si tras los especialistas quedan claims en *Cannot be assessed* y el paper trae datos, código o suplementos, el orquestador lanza un agente dirigido que recibe *por qué* falló la primera pasada y busca otra ruta (otra tabla, un recálculo, una figura).
- **Escéptico:** una llamada por paper contrainterroga cada veredicto fuerte con sus citas y pasajes nuevos del índice. Solo puede **debilitar** (bajar la confianza o devolver a *Cannot be assessed*), nunca reforzar. Los cambios aparecen en el dossier (⚖) y en `dossier.json → skeptic`.
- Ambos dependen del presupuesto: solo corren si queda margen.

### Robustez del LLM
- Cadena de modelos: si un modelo da 404, sin cuota o sin créditos, se pasa al siguiente; si Gemini entero falla, **todo pasa a Ollama local** y no se reintenta Gemini durante `VERIPAPER_GEMINI_RETRY_AFTER_SECS`.
- 429 respeta el `retryDelay` de Google; JSON roto o cortado se repara con una segunda petición; `MALFORMED_FUNCTION_CALL` se corrige con un aviso.
- Presupuesto con reserva: los agentes cierran su informe al 80 %, y la extracción de claims y la síntesis pueden usar un 25 % extra, así que una ejecución nunca termina sin dossier.
- El historial de cada agente se compacta (observaciones antiguas recortadas) para no reenviar las mismas tablas en cada paso.

### Modo local con Ollama
```bash
ollama pull qwen2.5:7b qwen2.5:3b qwen2.5vl:3b
VERIPAPER_LLM_PROVIDER=ollama ./run.sh /ruta/a/papers   # o déjalo en gemini: Ollama entra solo si Gemini falla
```
Gratis, pero más lento (CPU) y menos fino; el verificador de citas descarta igual cualquier cita inventada.

### 3. Cómo escribe el dossier
- **Verificador de citas (Rust):** cada cita textual se busca en la ubicación indicada. El resultado es `exact` o `fuzzy` (se acepta), `moved` (se corrige la ubicación) o `not_found` (**se descarta**). Un veredicto fuerte que se queda sin evidencia se rebaja a *Cannot be assessed*.
- Fusión por claim: gana la mayor confianza; en caso de empate se elige *Contradicted* (criterio conservador). Los desacuerdos se marcan.
- Síntesis: resumen de 150 palabras o menos (se recorta por código), recomendación con confianza, y preguntas deduplicadas.
- Problemas documentados y **vacíos de información** van separados (sección 5).

## Interfaz y API

```bash
./run.sh ui        # compila la UI la primera vez y sirve API + UI en http://127.0.0.1:8787
```
Desarrollo de la UI con recarga en caliente: `./core/target/release/veripaper serve` en una terminal y `cd web && npm run dev` en otra (http://localhost:5173, con proxy a la API).
Módulos: Resumen (KPIs, ingerir y revisar), Archivos (importar carpeta o subir con descripción), Actividad (registro en vivo y estado de cada agente), Dossiers (veredictos, citas que abren el PDF en la página, marcas del escéptico), Colección y Buscar (índice híbrido).

`./core/target/release/veripaper serve` levanta la API en `:8787` y sirve la UI si existe `web/dist`.
Endpoints: `/api/projects` (CRUD), `/upload` (multipart con descripción por archivo), `/import` (carpeta local), `/ingest`, `/run`, `/events` (SSE), `/search`, `/worker`, `/api/web/fetch` y `/api/web/search`.
Un proyecto agrupa la descripción, el tema, las preguntas, las instrucciones y los archivos de un caso.

## Detalles de ejecución

| | |
|---|---|
| Modelos | Gemini `gemini-3.8-flash` (razonamiento: claims, agentes, síntesis) y `gemini-3.5-flash-lite` (planificación, visión), con cadena de respaldo `VERIPAPER_MODEL_FALLBACKS`. Respaldo local: Ollama (`qwen2.5:7b` / `qwen2.5:3b` / `qwen2.5vl:3b`). Configurable con `VERIPAPER_MODEL_*` y `VERIPAPER_OLLAMA_*` |
| Embeddings | Locales (hash n-gram, sin costo). Opcional: `gemini-embedding-001` con `VERIPAPER_USE_GEMINI_EMBED=1` |
| APIs externas | Google Gemini API · NCBI E-utilities (PubMed, Gene) · OpenAlex · DuckDuckGo HTML (búsqueda web de respaldo) |
| Presupuesto por paper | `VERIPAPER_MAX_TOKENS_PER_PAPER`, `VERIPAPER_MAX_USD_PER_PAPER` (0.60 por defecto), `VERIPAPER_MAX_MINUTES_PER_PAPER` (8) |
| Tiempo y costo | Se mide en cada ejecución y queda en `dossier.json → run` y en `collection_summary.md`. Offline (ingesta + statcheck + cruce de datos + dossiers): ~1.7 s para los 5 papers. *Con Gemini: pendiente de medir cuando haya key.* |
| Caché | Las respuestas del LLM, de la literatura y de la web se guardan en disco, así que una segunda ejecución es casi gratis |

## Fallo documentado

**El modo offline tomó la cabecera de la revista como si fuera un claim.**
En `03_Strittmatter_1993`, el extractor heurístico eligió como claim 1 el texto *"USA Vol. 90, pp. 1977-1981, March 1993 Medical Sciences Apolipoprotein E: High-avidity binding…"*.
**Por qué ocurrió:** el PDF de 1993 es un escaneo con OCR, y el texto de cabecera y título queda pegado al resumen sin saltos de línea. Al partir en oraciones, ese bloque contenía la palabra "increased", que activa el patrón de conclusiones.
**Qué hicimos:** añadimos un filtro de "mobiliario de página" (Vol., pp., Proc., DOI, copyright, listas de autores en mayúsculas). El verificador de citas **no lo detectó**, porque la cita sí existía en esa página: verifica *dónde* está un texto, no *si es un claim*. Esa sigue siendo una limitación.

Otro caso observado: en el PDF de NEJM (Meigs 2008) los encabezados del cuerpo no se detectan como secciones, porque el resumen estructurado los repite en la página 1. Por eso las páginas 2 a 9 quedan etiquetadas como `§Conclusions`. La página sí es correcta y sigue siendo la referencia principal.

## Estructura del repositorio

```
core/      motor Rust (binario `veripaper`)
agents/    capa de agentes Python (`python -m veripaper`)
web/       interfaz React (Vite + TypeScript + Tailwind)
docs/      especificación completa del sistema
run.sh     punto de entrada único
```

---
© 2026 Daniel Valdez. Todos los derechos reservados.
