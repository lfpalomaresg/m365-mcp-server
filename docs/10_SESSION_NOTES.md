# Notas de sesión

## 2026-09-16 — Claude Code (Mac) — Revisión del trabajo de DeepSeek + endurecimiento

### Hecho
- Reconciliado con `origin/main` (`542776d`, Windows): los scripts env-sync de Windows son los canónicos; las copias locales de DeepSeek (sin trackear, distintas) se apartaron. `cred-store.sh` conserva el identificador de la entrada de Keychain ya configurada para mantener la compatibilidad local. Scripts con `+x`.
- 🔒 Token del bot: `sanitize_url` no lo enmascaraba (el `:` del token rompía la regex) y salía en claro en `dist/bot.log` en cada error de red (68 líneas del 13 al 15/09, ya redactadas). Ahora `log()` redacta siempre.
- Responder por lenguaje natural pide confirmación (`confirm_reply`); antes enviaba directamente lo que interpretaba el LLM.
- El log de lenguaje natural ya no guarda el texto ni los params (llevaban destinatarios y cuerpos).
- Avisos push con id corto propio (`a1`, `a2`…) vía `register_alert`: ya no sustituyen la última lista de `/hoy` o `/buscar`.
- `_read_token_from_cache` sin fallback a un token de otro scope.
- LLM por defecto: alias `local-fast` vía LiteLLM (`:4000`) en código y `.env`; `qwen/qwen3.8-27b` salió del stack (bloqueaba el arranque de opencode).
- `taxonomy.json` a `.gitignore` (contiene nombres de personas).
- Tests: +7 con rojo visto → verdes. Ejecutar con `cd test && python3 -m unittest test_bot` (desde la raíz, `-m unittest test.test_bot` choca con el paquete `test` de la stdlib).
- Auto-clasificación (decisión del operador, mismo día): keywords como palabra completa (antes `agua` casaba «paraguas» y `cargo` «encargo»); por defecto **propone** con botón Aplicar y no repite la misma propuesta en cada intervalo (`auto_classify_tick`); `TELEGRAM_AUTO_CLASSIFY_APPLY=true` recupera el mover sin confirmar. +4 tests con rojo visto.

### Pendiente
- En esta fecha, el fallback de `load_taxonomy()` conservaba nombres de personas. Se retiraron del código actual en la preparación OSS del 20/10/2026; el historial anterior no se ha reescrito.

### Decidido
- Todo cliente de LLM local va por alias de LiteLLM, nunca contra un modelo fijo de LM Studio.

## 2026-09-15 — DeepSeek — Optimización y lenguaje natural

### Hecho
- **Bugfix**: `sender` → `from` en `fetch_unread` y `classify_unread` (estándar Graph API)
- **taxonomy.json**: reglas de clasificación externalizadas, editables sin tocar código. Hot-reload por mtime + comando `/reload`
- **Optimizaciones de rendimiento**:
  - Token caching en Python puro (`_read_token_from_cache()`): 44ms → <1ms (847x)
  - Folder ID cache persistido (`_folder_cache.json`): evita caminar árbol de Outlook repetido
  - Keyword index O(1) con early break: `_keyword_index` plano en lugar de bucle anidado
- **Auto-clasificación**: `TELEGRAM_AUTO_CLASSIFY_INTERVAL=600` en `.env`. El bot clasifica solo cada 10 min
- **`/stats`**: nuevo comando con métricas (clasificaciones, movidos, fallidos, llamadas API, uptime)
- **Indicador de adjuntos** (📎) en `/hoy`
- **Reintento inteligente**: si `/aplicar` falla por 401, refresca token y reintenta
- **Reglas condicionales** en taxonomy.json: `if_sender`, `if_subject_contains` (AND con keywords)
- **Notificaciones push con botones inline**: Leído/Archivar/Eliminar/Responder directo en la notificación
- **Lenguaje natural**: LLM local (Qwen3-8B vía LM Studio) interpreta mensajes sin `/`. Coste cero.
  - Config: `TELEGRAM_LLM_ENABLED=true`, modelo `qwen/qwen3.8-27b` (corregido 16/09: ahora alias `local-fast` vía LiteLLM)
  - Primer mensaje tarda ~20s (warm-up), siguientes ~2-3s
  - Si falla, muestra aviso y sugiere comandos con `/`

### Pendiente
- Nada urgente. El bot está completo y funcionando.

### Decidido
- LLM local para lenguaje natural (no cloud, datos sensibles no salen del Mac)

## 2026-08-08 — Codex — Gestión segura de OneDrive

### Hecho
- Añadidas las herramientas MCP `list_onedrive_folder`, `get_onedrive_item_metadata`, `create_onedrive_folder` y `move_onedrive_item` en `src/index.ts` y `src/onedrive.ts`.
- Añadidas pruebas unitarias y de contrato MCP en `test/`; 13 pruebas y compilación en verde.
- Instalados localmente los gates pre-commit de Conclave y RGPD en `.git/hooks/`.

### Pendiente
- Reiniciar la conexión MCP de Codex/Claude para que el cliente descubra las cuatro herramientas nuevas.
- Hacer una primera lectura real del OneDrive y organizar por lotes pequeños antes de ampliar el alcance.
- Commit pendiente: `.gitignore` contenía cambios previos del operador y no se mezclaron en un commit automático.

### Decidido
- Los movimientos exigen ID, nombre y carpeta de origen esperados; cualquier cambio desde el inventario aborta la operación.
- La creación y el movimiento fallan ante conflictos; no renombran ni sustituyen silenciosamente.
- El listado pagina internamente hasta 1.000 elementos por llamada y permite continuar mediante una URL validada de Microsoft Graph.

## 2026-10-04 — Claude (Mac) — Round de 10 loops de automejora (TDD)

### Hecho
- Nuevo `src/safety.ts` (helpers puros testeados) y `src/token-cache.ts` (plugin MSAL único).
- L1 nombres de adjuntos/descargas sin path traversal ni sobrescritura · L2 literales OData escapados (correo/calendario) · L3 ids codificados en rutas Graph · L4 rango Excel validado (A1) · L5 `top` acotado · L6 caché MSAL 0600/0700 y plugin deduplicado (index/token/auth) · L7 ruta de subida OneDrive codificada y sin `..`.
- Bot: L8 `/adjuntos` sin path traversal · L9 escape Markdown en listas, `/ver`, avisos push, clasificación y confirmación de envío · L10 `_redact` cubre Bearer/JWT/`*_token=`.
- Tests: 13→28 Node, 57→68 Python, todo en verde.

### Pendiente
- Reiniciar el servidor MCP en Claude Code para cargar el `dist/` nuevo.
- `token.ts` y el bot ignoran `TOKEN_CACHE_PATH` (usan `~/.m365-mcp/` fijo); hoy coincide con `.env`, pero conviene unificar.
- `/ver` sigue cortando a 1500 chars; mensajes >4096 de Telegram no se trocean.

### Decidido
- Datos externos (nombres, asuntos, ids, rangos) se tratan como no confiables: se validan/escapan en helpers puros antes de tocar disco, URL u OData.

## 2026-10-20 — Preparación OSS: reglas de clasificación genéricas

- Eliminados nombres de personas y proveedores del fallback de `load_taxonomy()` y la ruta personal de la cabecera del bot.
- Se conservan las siete categorías de ejemplo; una taxonomía local válida sigue sustituyendo por completo esas reglas.
- La ausencia de `taxonomy.json`, un JSON inválido o un listado sin reglas válidas mantienen el fallback de ejemplo. Hay que revisar sus destinos antes de aplicar una clasificación; no representan la estructura de todos los buzones.
- Se añaden pruebas offline de la precedencia de la configuración local y del fallback ante JSON inválido. Esto no verifica movimientos reales en Outlook.

## 2026-10-21 — Endurecimiento 1.1.0: políticas, retry seguro y troceo

### Hecho
- `src/policy.ts`: scopes de una sola fuente, clasificación lectura/escritura por acción real
  (`list_lists`/`list_tasks` no son escritura), `M365_READ_ONLY`, `M365_CONFIRM_WRITES`,
  `M365_MINIMAL_SCOPES` (opt-in) y `openCommand` sin shell.
- `src/graph.ts`: cadena del SDK con `RetryHandler` propio que **no reintenta POST**;
  `Client.initWithMiddleware` ya no mezcla `authProvider` + `middleware` (lanzaba
  `AmbiguityInInitialization` en runtime).
- `auth.ts`: `spawn(argv)` en vez de `exec("open …")`; Windows por `rundll32`.
- Bot: troceo a 4096 unidades UTF-16 (emoji = 2), corte solo por saltos de línea, log de
  trozos no entregados, `/ver` sin truncar a 1500.
- Tests: 41 Node + 85 Python, verdes.

### Pendiente
- Aplicar `M365_READ_ONLY`/`M365_CONFIRM_WRITES` también al bot de Telegram (hoy solo MCP).
- `edit_telegram` no trocea (sin llamadores hoy).

### Decidido
- Por defecto no cambia nada (scopes completos, sin read-only): no invalidar sesiones ya
  concedidas. Las políticas son opt-in y se documentan como tales.

## 2026-12-23 — Bot sin red: espera creciente y log acotado

### Hecho
- Causa del log de 2,8 GB: el `continue` tras un `getUpdates` fallido saltaba la pausa del bucle, y
  `log()` repetía cada línea en stdout, que launchd guarda en un fichero sin rotación.
- Espera de 1 a 60 s entre fallos seguidos; stdout ya no repite el log si es un fichero.
- `test/test_sin_red.py`, visto en rojo antes del arreglo.
- 26/12: el tope pasa a ser estricto (Codex: la última línea podía pasarlo); se cuenta la línea antes de
  escribirla, y un disco lleno no tumba el bot.

### Pendiente
- Desplegar (reiniciar el LaunchAgent).
