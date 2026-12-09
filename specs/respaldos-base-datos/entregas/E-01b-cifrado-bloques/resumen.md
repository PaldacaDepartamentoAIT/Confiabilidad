# Entrega E-01b · Cifrado autenticado en origen (`AES-256-GCM`) con anillo de claves activas e históricas

Rama: `feat/respaldos-base-datos-cifrado-bloques` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#172](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/172) ·
Líneas de código y tests: 389 (límite: 400).

## Qué se hizo
- **Motor de cifrado autenticado por bloques en streaming** (`RF-002`): se creó `backend/apps/backups/crypto.py` con el formato binario versionado `CONFBKP1`, que cifra en streaming mediante `AES-256-GCM` usando las primitivas `aesgcm_encrypt` y `aesgcm_decrypt` alojadas en `backend/apps/core/fingerprints.py` (el punto único criptográfico vigilado por `test_fingerprint_guard.py`), con nonce aleatorio de 96 bits por bloque y datos asociados (AAD) vinculados a `key_id`, índice de bloque y marcador de bloque final, impidiendo truncamientos, reordenamientos o manipulaciones.
- **Gestor de clave activa y claves históricas de descifrado** (`RF-002`): `BackupKeyRing` valida la clave activa (`BACKUP_ENCRYPTION_ACTIVE_KEY`) y el anillo opcional de claves históricas (`BACKUP_ENCRYPTION_LEGACY_KEYS`) en formato `<key_id>:<base64_32bytes>`, rechazando claves vacías, mal formadas o duplicadas con `BackupCryptoError` y permitiendo descifrar respaldos antiguos tras una rotación sin re-cifrarlos.
- **Cero salidas parciales en claro** (`RF-002`): tanto `encrypt_file` como `decrypt_file` escriben en archivo temporal y solo realizan `os.replace` tras autenticar todos los bloques y verificar el bloque final, eliminando el temporal en `except` ante cualquier error.
- **Tests añadidos**: `backend/apps/backups/tests/test_crypto.py` verifica cifrado/descifrado multibloque, rotación de claves (`k1` -> `k2` con `k1` en `legacy_keys`), archivo vacío, fallo explícito ante clave faltante/corta/duplicada/desconocida, manipulación de bytes, encabezado inválido y truncamiento exacto en límite de bloque.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-002 | Implementar cifrado autenticado por bloques (`AES-256-GCM`) y gestor de claves activas e históricas | `4e866e2` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md)).

Ejecuta los tests de cifrado (sin umbral global de cobertura por ser una ejecución parcial) y la suite completa con cobertura:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests/test_crypto.py
```
Deberías ver los 3 tests de `test_crypto.py` en verde.

```bash
docker compose exec backend pytest
```
Deberías ver toda la suite en verde con cobertura ≥ 80 %.

Comprueba tipos, lint y formato en el backend:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

## Marco teórico
### Por qué cifrar por bloques con AAD en lugar de un único bloque AES-GCM
Cifrar todo un volcado de base de datos en una sola llamada de `AESGCM` obligaría a cargar todo el archivo completo en memoria RAM. Dividir el flujo en bloques de tamaño fijo (4 MiB por defecto) mantiene el consumo de memoria constante sin importar cuánto crezca la base de datos. Además, incluir en los datos autenticados (AAD) de cada bloque el `key_id`, el índice de bloque y la bandera `is_final` garantiza matemáticamente que nadie pueda reordenar bloques ni truncar el final del archivo en un límite exacto de bloque sin que el descifrado falle antes de exponer datos parciales.
