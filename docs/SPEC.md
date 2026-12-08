# HelixReview: especificación completa

Autor: Daniel Valdez <hello@daniel-valdez.com> · Estado al 2026-12-08

## 1. Objetivo
Plataforma que recibe papers científicos de cualquier campo, con sus datos, suplementos y código, y **reproduce su análisis**. Lee todo, extrae los claims principales, rehace los cálculos cuando es posible y genera **un dossier por paper** y **un resumen de la colección**. Cada hallazgo cita su fuente exacta. Si falta evidencia, el resultado es **"Cannot be assessed"**; nunca se inventa.

## 2. Principios (alineados con la rúbrica)
| Principio | Criterio | Implementación |
|---|---|---|
| Trazabilidad primero | Traceability (25) | Locator en cada chunk; verificador de citas en Rust; las citas inválidas se descartan |
| Reproducir, no resumir | Review quality (30) | Workers en sandbox con los datos montados; los agentes recalculan |
| Juicio calibrado | Judgment (10) | Sin evidencia verificada → Cannot be assessed; confianza por veredicto; en empate, Contradicted |
| Rápido | Speed (10) | Rust + rayon, agentes en paralelo, límite de pasos, caché |
| Barato | Cost (10) | Modelo flash para tareas simples, pro solo para razonar; presupuesto en USD y tokens por paper |
| Reproducible | Reproducibility (10) | `./run.sh <carpeta>`, Docker, Python sin dependencias |
| Claridad | Writeup (5) | README, fallo documentado, transcripciones de agentes |

## 3. Stack
- **Rust** (`core/`): ingesta, segmentación, índice vectorial, verificador, sandbox, navegador propio y API HTTP/SSE.
- **Python** (`agents/`): orquestador, agentes, LLM (Gemini por REST), literatura y dossier.
- **React** (`web/`): Vite + TypeScript + Tailwind. Estilo dashboard limpio: sidebar con módulos y buscador, breadcrumbs, tarjetas KPI, tarjeta destacada en azul y búsqueda ⌘K.
- **Base de datos vectorial embebida**: matriz f32 + metadatos jsonl por paper, búsqueda híbrida (coseno + léxica). Sin servidor externo. Los metadatos estructurados permiten citas exactas.
- **Todo configurable con variables de entorno** (`.env.example`).

## 4. Proyectos
- Un proyecto es un espacio independiente para cada caso.
- Campos libres: descripción, tema, preguntas e instrucciones ("qué quieres que haga").
- Carga de PDF, CSV/XLSX, código, suplementos e imágenes, con **descripción opcional por archivo**.
- Importación de una carpeta con la estructura del hackatón.

## 5. Fase 1: ingesta y segmentación
Clasificación de archivos · texto por página · secciones · captions de tablas y figuras · **extracción y separación de imágenes** · hojas normalizadas a CSV con estadísticas · código por líneas · chunks con Locator · indexado · `inventory.json`.

## 6. Fase 2: investigación
1. El **orquestador** extrae los claims y **decide qué agentes crear** (catálogo + uno a medida de dominio), dentro del presupuesto.
2. **Agentes**: methods_reviewer, stats_reproducer, data_auditor, code_reproducer, figure_checker, literature_scout y domain_expert_*.
3. **Workers**: bloques de código que escriben los agentes; Rust los ejecuta aislados, con límites de CPU, tiempo y salida. Cada worker deja una carpeta con el código, stdout, stderr, resultados y archivos generados.
4. **Explorador web propio** (sin Chrome): HTTP → texto, PDF → texto, caché, límite de tasa y búsqueda web por clave-libre.
5. **Integraciones**: PubMed y NCBI E-utilities (esearch, esummary, efetch con errata y retracciones), NCBI Gene y OpenAlex (metadatos, retracciones, trabajos que lo citan).
6. **Verificador de citas** antes de redactar.

## 7. Fase 3: dossier por paper
1. Summary (150 palabras o menos, recortado por código) · 2. Main claims numerados · 3. Evidence check (veredicto + confianza + citas) · 4. Data and code check (verificado / falló / no se pudo ejecutar) · 5. Reporting gaps (problemas documentados separados de información faltante) · 6. Preguntas para los autores · 7. Recomendación + confianza.

## 8. Fase 4: resumen de la colección
Tabla de veredictos por paper, hallazgos contradictorios, estudios que comparten datos o cohortes, evidencia adicional necesaria y tiempo y costo total.

## 9. Registro y transparencia
`events.jsonl` único (Rust y Python) transmitido por SSE a la UI. **Todo lo que se produce es un archivo**: páginas, tablas, imágenes, transcripciones de agentes, workers, caché web, dossiers y citas rechazadas.

## 10. Interfaz
Sidebar: Proyectos, Documentos, Agentes, Workers, Explorador web, Archivos, Dossiers, Colección, Biología molecular y Configuración. Dashboard con KPIs (papers, claims, verified/contradicted/no evaluables, costo, tiempo). Dossier con citas clicables que abren el PDF en la página correspondiente. Grafo de agentes en vivo.

## 11. Biología molecular (extra, fase final)
Visor 3D interactivo de proteínas y moléculas (Mol* / 3Dmol.js, desde PDB o AlphaFold) · fichas de genes y proteínas (NCBI Gene, UniProt, Ensembl) · docking molecular con AutoDock Vina en un worker y visualización de las poses. Fuera del camino crítico de evaluación.

## 12. Entregables del hackatón
Repo público con instrucciones · README con el funcionamiento · fallo documentado · modelos, versiones, APIs, tiempo y costo · video · dossiers de ejemplo de los 5 papers.

## 13. Estado
| Componente | Estado |
|---|---|
| Core Rust (ingesta, índice, verificador, sandbox, navegador, API) | ✅ |
| Agentes Python (orquestador, especialistas, literatura, dossier, colección) | ✅ (falta probar con Gemini) |
| Runner de un comando + Docker | ✅ |
| UI React | ⏳ siguiente |
| Medición de costo con Gemini real | ⏳ falta la key |
| Biología molecular 3D / docking | ⏳ extra |
