# Adopción de instrumentum en un proyecto

🌐 [English](./README.md) · **Español**

Un archivo fijado (`instrumentum.pyz`), un archivo de configuración y los archivos de este directorio dan a un proyecto todas las compuertas de su nivel.

0. **Un repositorio git en `main`:** `git init -b main` (otro nombre de rama principal va en la clave `oracles.main`); la compuerta de oráculos compara cada commit con `main`.
1. **Copie el artefacto** de una etiqueta de versión de instrumentum-mechanicum a `tools/instrumentum.pyz` (`mkdir -p tools && curl -fsSL https://raw.githubusercontent.com/diazluis2007/instrumentum-mechanicum/vX.Y.Z/instrumentum.pyz -o tools/instrumentum.pyz`). Compruébelo: `sha256sum tools/instrumentum.pyz` debe empezar por el `sha256_12` de esa versión en `releases-manifest.json` (y en el mensaje de la etiqueta). Nunca edite el archivo.
2. **Escriba `instrumentum.json`** en la raíz (parta de `templates/instrumentum.json`): `sources`, `tests`, `docs` y, si sus convenciones difieren, las claves de `docs/ARCHITECTURE.md`. Liste en `hooks` las funciones que solo llama código de fuera del repositorio (la API pública de una biblioteca, un punto de entrada de CLI, callbacks de un framework): la regla 13 exige un llamador de producción para cualquier otra función. Las claves desconocidas son errores. Agregue `"tool": {"path": "tools/instrumentum.pyz", "sha256_12": "…", "version": "X.Y.Z"}` para fijarlo.
3. **Copie las plantillas:**
   - `templates/AGENTS.md` → `AGENTS.md` y `templates/BASE-CONFORMANCE.md` → `BASE-CONFORMANCE.md`; complete los `<placeholders>`, la línea 1 (perfil, módulos, nivel, sha256 de la copia de la especificación; la misma línea en los dos archivos) y los estados de M1–M16.
   - Copie la especificación base desde su etiqueta: `mkdir -p docs/base-spec && curl -fsSL https://raw.githubusercontent.com/diazluis2007/lex-mechanicum/v1.1.0/BASE-TECHNICAL-SPECIFICATION.md -o docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md`; su `sha256sum` (12 primeros hex) va en la línea 1 y debe coincidir con el `sha256_12` de esa versión en el `releases-manifest.json` de lex-mechanicum.
   - `templates/scripts/verify` → `scripts/verify` (manténgalo ejecutable) y `templates/Containerfile.verify` → `tools/Containerfile.verify`. Edite las variables del principio del script (`IMG`, `RUFF_PATHS`, `SHELL_FILES`, `TEST_CMD`, y `CONTAINER_STEPS`/`HOST_STEPS`/`SKIP_GATES` para pasos propios, en el contenedor de verificación o, cuando necesitan el host, como una prueba contra infraestructura real, en el host: imprimen líneas `== SUMMARY NAME: …`; liste los nombres nuevos en `verify.extra_summaries`).
   - Si sus pruebas son scripts de shell, copie `templates/test/junit.sh` junto a su ayudante de pruebas para que cada suite escriba JUnit XML (`junit_case NAME MS [fail|skip MENSAJE]`, `junit_write ARCHIVO SUITE`).
   - Copie `templates/hooks/pre-commit` a `.git/hooks/pre-commit` (ejecutable): revisa los cambios preparados en busca de secretos con la imagen fijada de gitleaks, sin red, y bloquea el commit ante un hallazgo (§8).
   - Pruebas de integración en archivos propios: lístelas en `testing.integration` (globs); tienen su propio presupuesto de 5 casos por requisito y 5 s por caso (§7.1). Para la granularidad por defecto de la base (también las unidades privadas con efectos llevan marca) ponga `rules.granularity` en `base`.
   - El nivel L3 necesita los resúmenes `clones` (reglas 5b–5c) y `runtime` (reglas 13–15 en ejecución), que instrumentum todavía no produce: apórtelos como `CONTAINER_STEPS`/`HOST_STEPS` o declare L2; si no, el veredicto es `UNVERIFIED (L3)`.
4. **Escriba los documentos:** `docs/REQUIREMENTS.md` (`[req:ID] title · criterion: … · method: T · priority: high · status: active`), `docs/ARCHITECTURE.md` (flujos), `CHANGELOG.md`, `README.md`. Las pruebas citan requisitos con `# req: ID`. Desde L2, `evals/` tiene al menos un escenario dorado (`evals/scenarios/NOMBRE/steps.json` + `expected.txt`) o un invariante con semilla (funciones `invariant_*` en `evals/invariants.py`). La gramática puede estar en otro idioma (por ejemplo, en español): se describe en `instrumentum.json` (claves `grammar.*`, `testing.*`, `debt.*`), sin código.
5. **Siembre el grafo** (L2): `python3 tools/instrumentum.pyz graph add-node …` y `graph add-edge …` para los módulos y sus dependencias; `docs/project-graph.jsonl` nunca se edita a mano.
6. **Verifique:** `scripts/verify --prepare` una vez, con red (construye la imagen de verificación y descarga las imágenes fijadas de lint y de secretos); luego `scripts/verify` sin conexión. Termina en `VERIFIED (Ln)` o `UNVERIFIED (Ln)`.
7. **Infracciones existentes:** lístelas en la sección `## Shrinking debt (rule 11)` de `BASE-CONFORMANCE.md`; la lista solo se achica.

Agregue `.tmp/` a `.gitignore`: todo lo que se monta en un contenedor desde un directorio temporal debe vivir dentro del repositorio.

Un proyecto completo hecho así, verificado con las imágenes reales en cada cambio de instrumentum: [`evals/examples/minimal-l2/`](../evals/examples/minimal-l2/).

Para pasar a instrumentum una gobernanza propia ya existente (scripts de trazabilidad, de grafo o de verificación): [`docs/MIGRATION.md`](../docs/MIGRATION.md) (en inglés).
