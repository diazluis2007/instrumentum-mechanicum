# instrumentum-mechanicum

🌐 [English](./README.md) · **Español**

## Propósito

`instrumentum` es el conjunto de herramientas único de [lex-mechanicum](https://github.com/diazluis2007/lex-mechanicum). Un solo artefacto (`instrumentum.pyz`), un archivo de configuración (`instrumentum.json`) y los archivos de `templates/` dan a cualquier proyecto las compuertas de los niveles **L1**, **L2** y, para Python, **L3** (clones desde v0.3.0, auditoría en ejecución desde v0.4.0), y las compuertas de la base v1.2.0 desde v0.5.0 sin escribir código de gobernanza: ningún proyecto necesita scripts propios de trazabilidad, grafo, presupuesto de pruebas ni veredicto.

Python >= 3.11, solo biblioteca estándar. Las herramientas de terceros (ruff, shellcheck, gitleaks, …) nunca son instaladas ni ejecutadas por instrumentum: `scripts/verify` las ejecuta en contenedores con versión fijada y envía su salida a él.

El texto de este repositorio usa el inglés técnico simplificado ASD-STE100. La única excepción es este archivo, `README.es.md`, versión en español de `README.md` (ADR-4).

## Inicio rápido (adopción de un proyecto)

Detalle completo (en inglés): [`templates/README.md`](./templates/README.md).

1. Copie `instrumentum.pyz` de una etiqueta de versión a `tools/instrumentum.pyz` (`curl -fsSL https://raw.githubusercontent.com/diazluis2007/instrumentum-mechanicum/vX.Y.Z/instrumentum.pyz -o tools/instrumentum.pyz`). El `sha256sum` del archivo debe empezar por el `sha256_12` de esa versión en `releases-manifest.json` (y en el mensaje de la etiqueta). Nunca lo edite.
2. Escriba `instrumentum.json` en la raíz (parta de `templates/instrumentum.json`); liste en `hooks` las funciones que solo llama código de fuera (la API pública de una biblioteca, puntos de entrada). Las claves desconocidas son errores. Opcionalmente fije la herramienta con la clave `tool`.
3. Copie las plantillas: `AGENTS.md`, `BASE-CONFORMANCE.md`, la copia de la especificación base en `docs/base-spec/`, `scripts/verify` y `tools/Containerfile.verify`.
4. Escriba `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `CHANGELOG.md` y `README.md`; las pruebas citan requisitos con `# req: ID`. Las suites de pruebas en shell escriben JUnit XML con `templates/test/junit.sh`.
5. Siembre el grafo (L2) con `python3 tools/instrumentum.pyz graph add-node …` y `graph add-edge …`.
6. Ejecute `scripts/verify --prepare` una vez, con red; luego `scripts/verify` sin conexión. Termina en `VERIFIED (Ln)` o `UNVERIFIED (Ln)`.

El repositorio es un repositorio git cuya rama principal es `main` (`git init -b main`; otro nombre va en `oracles.main`). Añada `.tmp/` a `.gitignore`. Liste las infracciones existentes en la sección de deuda de `BASE-CONFORMANCE.md`; solo puede disminuir.

## Órdenes

```
instrumentum [--repo DIR] ORDER [ARGS]
python3 instrumentum.pyz [--repo DIR] ORDER
python3 -m instrumentum [--repo DIR] ORDER
```

| Orden | Comportamiento |
|---|---|
| `graph SUB …` | el grafo del proyecto (§4.4): `fmt [--check]`, `add-node`, `add-edge`, `remove`, `derive [--out F]`, `check`, `summary`, `neighbors`, `impact [--tests] [--commit REV]` (dependientes del cambio preparado o de REV y su línea `Impact:`, regla 27; con `--tests`, los archivos de prueba con los que iterar, §7.8) |
| `check` | cada compuerta estática del nivel declarado; imprime el conteo de deuda y un resumen por compuerta |
| `run-tests [--junit F …] [--junit-out F]` | resultado de las pruebas desde XML de JUnit, o desde el ejecutor integrado cuando no se da `--junit` |
| `evals` | escenarios dorados e invariantes |
| `lint` | salida del linter por stdin (ruff, shellcheck); un `ERA001` en una línea de cita `# req:` o de flujo no cuenta (ADR-8) |
| `secrets` | informe JSON de gitleaks por stdin |
| `verdict [--expect A,B,…]` | resúmenes por stdin → `VERIFIED (Ln)` o `UNVERIFIED (Ln)` |
| `catalog` | catálogo de capacidades generado y matriz de trazabilidad (Markdown) |
| `id` | un nuevo ID aleatorio de 6 hex que no está presente en el repositorio |
| `spec-sync [--check]` | con red: versiones más nuevas de la base y de instrumentum (`--check` es el nombre que le da la base; nunca escribe) |
| `clones` | L3: clones estructurales (regla 5b) y de comportamiento (5c, funciones puras anotadas de Python sobre entradas con semilla), menos los pares de `## Allowed clones (rule 5)` |
| `trace --out F -- CMD…` | L3: corre CMD (una corrida de pruebas de Python) con un perfilador que registra, por caso de prueba, las llamadas a funciones de Python del proyecto (subprocesos incluidos) |
| `runtime --trace F` | L3: regla 13 sumando los llamadores observados a los estáticos, regla 14 (ningún mock de un módulo del proyecto en pruebas de flujo) y regla 15 (spans declarados observados, sin desvíos no declarados con efectos) |
| `brevity --channel pr\|report` | descripción de PR o informe final de un agente por stdin, acotado fuera de los bloques cercados (§7.7, base v1.2.0); para CI o el harness del agente, fuera del veredicto |
| `dominance --trace F [--pair A~B …]` | bajo demanda: decide cada par de pruebas en disputa mutando solo las líneas que ejecutaron sus dos casos, con tope de mutantes y de tiempo (§10.2); nunca el paquete entero |
| `version` | imprime `instrumentum X.Y.Z` |

Códigos de salida: `0` éxito, `1` fallos encontrados (para `spec-sync`: nuevas versiones), `2` uso inválido (incluido un argumento que la orden no define), configuración inválida o entrada no legible.

Línea de fallo (stderr): `[FAIL] [rule R] OBJECT: expected E; observed O; action: A`.
Línea de resumen (stdout), una por compuerta: `== SUMMARY NAME: N OK, N FAIL, N SKIP ==`.
Errores de uso (stderr): `instrumentum: MESSAGE`.

### Resúmenes y niveles

El nivel proviene de la línea 1 de `AGENTS.md` (`Level: Ln`); `check` ejecuta solo las compuertas del nivel declarado.

| Resumen | Lo imprime | Nivel |
|---|---|---|
| `spec`, `testing`, `oracles`, `hygiene`, `releases` | `check` | L1 |
| `tests` | `run-tests` | L1 |
| `lint` | `lint` | L1 |
| `secrets` | `secrets` | L1 |
| `trace`, `flows` | `check` | L2 |
| `brevity` | `check` | L1, base v1.2.0 |
| `process` | `check` | L2, base v1.2.0 |
| `graph` | `scripts/verify` alrededor de `graph check` | L2 |
| `evals` | `evals` | L2 |
| `clones` | `clones` | L3 |
| `runtime` | `runtime` sobre las llamadas que `trace` registró en una segunda corrida de las pruebas | L3 |

Con la base v1.2.0 o posterior (ADR-12), `check` también mide la longitud de comentarios, docstrings y mensajes de commit (`brevity`), encuentra archivos versionados fuera de toda categoría declarada e instrucciones que citan rutas o IDs inexistentes (`hygiene`), casos de prueba redundantes (`testing` desde L2, `runtime` en L3), y desde L2 comprueba que cada instrucción de `AGENTS.md` nombra su control y que el criterio se confirmó antes que el código (`process`). Con la base v1.4.0 o posterior (ADR-14), `process` también comprueba que cada commit de la rama que edita una capacidad o un contrato existente lleve la línea `Impact:` que imprime `graph impact`.

`verdict` informa `VERIFIED (Ln)` solo cuando todos los resúmenes esperados están presentes, con cero fallos y cero omitidos, e imprime antes el conteo de deuda y los requisitos planificados. Una cabecera sin `Level` es L3: sin los resúmenes `clones` y `runtime`, que el `scripts/verify` de la plantilla corre en L3, el veredicto es `UNVERIFIED (L3)` (ADR-9). Las pruebas omitidas imprimen su radio de impacto (`[SKIP] …`).

## Configuración

Cada clave es opcional; los valores por defecto son la gramática estándar de la base. Un error tipográfico es un error de configuración (código de salida 2), nunca una compuerta desactivada en silencio.

```json
{
  "sources": ["src/**/*.py"],
  "tests": ["tests/**/test_*.py"],
  "docs": ["*.md", "docs/**/*.md"],
  "tool": {"path": "tools/instrumentum.pyz", "sha256_12": "0123456789ab", "version": "0.6.0"}
}
```

El esquema completo, con el significado de cada clave, está en [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md). La gramática propia de un proyecto (por ejemplo, nombres de campos en español, verbos y formato de requisitos) es configuración, no código: claves `grammar.*`, `testing.*` y `debt.*`. Para pasar a instrumentum los scripts de gobernanza existentes: [`docs/MIGRATION.md`](./docs/MIGRATION.md).

## Desarrollo de este repositorio

```
scripts/verify --prepare    # una vez, con red
scripts/verify              # sin conexión: termina en VERIFIED (L3) o UNVERIFIED (L3); también verifica evals/examples/minimal-l2 y minimal-l3 con las imágenes reales
scripts/build               # instrumentum.pyz reproducible (por defecto dist/instrumentum.pyz)
scripts/build --check       # dos compilaciones deben ser idénticas byte a byte
```

Resumen de [`AGENTS.md`](./AGENTS.md):

- Trabaje en su propia rama partiendo de `main`; nunca haga push, no fusione en `main` ni envíe etiquetas sin la autorización del propietario; nunca haga force push.
- Criterio primero: un requisito en `docs/REQUIREMENTS.md` y una prueba que lo cite (`# req: ID`), en rojo antes del código. Quien escribe código no edita `tests/`, `evals/` ni los requisitos; esos commits llevan `Oracle-authorized-by: <verifier>`.
- Cada función pública de nivel superior lleva una etiqueta de capacidad (ID de `instrumentum id`).
- `docs/project-graph.jsonl` solo cambia mediante `instrumentum graph`.
- Un commit que edita una capacidad existente lleva la línea `Impact:` de `graph impact`; itere con las pruebas de `graph impact --tests` y cierre con `scripts/verify`.
- Todo lo que ejecuta código se ejecuta en un contenedor efímero, sin privilegios de root y sin red.
- Todo el texto usa el inglés técnico simplificado ASD-STE100; la única excepción es `README.es.md`, la versión en español de `README.md` (ADR-4).

## Publicación de una versión

1. En una rama: incremente `VERSION` en `instrumentum/__init__.py` (una versión publicada nunca cambia) y actualice `CHANGELOG.md`.
2. `scripts/build --out instrumentum.pyz`.
3. Añada la entrada a `releases-manifest.json` con `sha256_12`, `breaking` y `migration_notes`.
4. `scripts/verify` termina en `VERIFIED (L3)`; haga commit.
5. Integre en `main` (pull request, o avance rápido con autorización del propietario) y compruebe que `git show main:instrumentum.pyz | sha256sum` empieza por el nuevo `sha256_12`.
6. Etiquete ese commit de `main`: `git tag -a vX.Y.Z -m "vX.Y.Z sha256:<12 hex>"`; envíela solo con la autorización explícita del propietario.
7. Una etiqueta publicada nunca se mueve. Una versión publicada por error se queda, marcada con `"withdrawn": true` en el manifiesto (`spec-sync` nunca la ofrece).

## Capacidades de alta importancia (regla 4)

- `[fn:1967f5]` evals.orchestrate
- `[fn:24c9b9]` granularity.verify
- `[fn:29bef4]` oracles.verify
- `[fn:2b94ae]` testing-effort.verify
- `[fn:3b8201]` stored.read
- `[fn:41c54f]` effects.verify
- `[fn:4418ec]` record.format
- `[fn:47d792]` spec-copy.verify
- `[fn:4c9864]` stored.persist
- `[fn:4f3ee0]` derived.compute
- `[fn:52fef0]` config.read
- `[fn:54fdb3]` check.orchestrate
- `[fn:58634a]` derived.fetch
- `[fn:5b4580]` tags.verify
- `[fn:5e0a77]` callers.verify
- `[fn:5e89f3]` gates.orchestrate
- `[fn:5f655f]` graph.validate
- `[fn:611cda]` modules.verify
- `[fn:6645b5]` archive.create
- `[fn:6694e0]` build.verify
- `[fn:68eef7]` secrets.search
- `[fn:6cce23]` clutter.verify
- `[fn:7496b9]` neighbors.search
- `[fn:74f970]` documents.verify
- `[fn:7614bf]` flows.verify
- `[fn:776bf2]` debt-ratchet.verify
- `[fn:8a98f8]` graph.orchestrate
- `[fn:8c665b]` node.create
- `[fn:8dcbcc]` edge.create
- `[fn:940a3f]` stored.format
- `[fn:9680c5]` releases.verify
- `[fn:9a848b]` project.read
- `[fn:a04471]` debt.verify
- `[fn:b3774a]` changelog.verify
- `[fn:b5dddf]` verdict.emit
- `[fn:b9c6a7]` secrets.verify
- `[fn:c9dfbf]` bindings.verify
- `[fn:d0e49c]` lint.verify
- `[fn:e0bd8c]` cli.orchestrate
- `[fn:e12f20]` tests.orchestrate
- `[fn:e5766f]` project-derived.compute
- `[fn:e737d8]` conformance.verify
- `[fn:fd94c4]` verify.orchestrate
- `[fn:b76f7e]` example.verify
- `[fn:a03709]` template-verify.orchestrate
- `[fn:2916ad]` clones.verify
- `[fn:7ff8e9]` behaviour.compute
- `[fn:13468e]` calls.fetch
- `[fn:9a57ca]` runtime.verify
- `[fn:e65ab2]` brevity.verify
- `[fn:f3d4d6]` file-categories.verify
- `[fn:5bfb57]` references.verify
- `[fn:b6bdf8]` instructions.verify
- `[fn:053131]` commit-order.verify
- `[fn:5405d1]` redundant-cases.verify
- `[fn:6246c6]` footprints.verify
- `[fn:253fed]` pair-dominance.compute
- `[fn:6c6853]` impact.compute
- `[fn:6cbc24]` changes.list
- `[fn:7de27b]` change-impact.fetch
- `[fn:b0e6e8]` tests.list
- `[fn:acd201]` impact.verify

## Licencia

MIT, véase [`LICENSE`](./LICENSE).
