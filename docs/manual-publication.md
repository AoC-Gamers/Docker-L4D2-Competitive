# Publicación sin respaldos automáticos

El flujo normal conserva tres fases: obtener originales verificados, preparar y
validar el candidato, publicar. Se conserva la caché persistente bajo
`/data/installer/cache`; no se limpia el servidor durante las dos primeras fases.

## Rutas actuales y migración

| Ruta anterior | Comportamiento nuevo |
|---|---|
| `serverfiles/.stack-transaction` | Candidato/plan en `installer/state/publication/<hash-destino>` |
| `serverfiles/.stack-transaction.last` | No se genera; recibos legacy terminados se archivan fuera del juego |
| `addons/.instance-data/sourcemodN` | Datos devueltos por rename a `addons/sourcemodN`; se conservan inodos y contenido |
| `addons/sourcemodN.previous` / `.next` | No se generan; solo se retiran layouts legacy que no contengan archivos físicos |

La migración ocurre bajo el bloqueo del destino. No requiere borrar cachés ni
volúmenes. Los conflictos y archivos no identificados se conservan y detienen la
operación para revisión. Las instancias retiradas conservan configuración y
archivos particulares. Las copias físicas estáticas no excluidas se sustituyen
por enlaces al origen compartido y se retiran sus archivos obsoletos; no se
conservan binarios locales implícitos fuera del JSON. `instances_exclude.json` y `preserve-paths.json` mantienen
su autoridad; los logs y datos vivos nunca se respaldan/restauran como estáticos.

Una publicación v1 interrumpida conserva su backup existente. El operador usa
`recover_stack.sh` una vez para restaurar ese legado y después ejecuta un
despliegue completo. Las publicaciones nuevas no crean backups.

## Fallo de publicación nueva

No hay rollback automático. Un error puede dejar una mezcla de versiones,
aunque el reemplazo de cada archivo individual utiliza un temporal y rename.
El estado queda fallido; un nuevo arranque detecta la publicación pendiente y se
detiene. Las instancias afectadas permanecen detenidas hasta la reparación.

Como usuario LinuxGSM, con el entorno del contenedor:

```bash
# Inspeccionar estado y progreso; corregir la causa (espacio, permisos, E/S).
jq '{status,last_error,recovery}' "$DIR_INSTALLER_STATE/current/deploy-state.json"
jq '{phase,resume_pending}' "$DIR_INSTALLER_STATE"/publication/*/journal.json

# Repetir candidato: sin descargar fuentes ni ejecutar hooks de componentes.
bash "$DIR_INSTALLER_BIN/recover_stack.sh"

# Si falta material o cambió la lógica, abandonar explícitamente y preparar otra vez.
bash "$DIR_INSTALLER_BIN/recover_stack.sh" rebuild
STACK_REUSE_SOURCES=true bash "$DIR_INSTALLER_BIN/install_stack.sh" update
```

Rebuild restablece únicamente los recibos de procedencia de las fuentes a la
última selección confirmada, si una copia parcial había alcanzado esos recibos.
No restaura archivos operativos. Un reintento completo confirma la publicación,
sincroniza/reconcilia las instancias y respeta su selección de arranque y
`L4D2_AUTOSTART=false`, incluyendo sus variantes en mayúsculas. Tras confirmar se elimina el candidato y queda un recibo
pequeño. No borrar el candidato ni el progreso de una publicación pendiente. Si se edita
una configuración local después de preparar, el reintento detecta el cambio y
exige rebuild para incorporarlo, evitando sobrescribir la reparación manual.

Los recibos nuevos registran el `deployment_id` y quién puede finalizar el
despliegue. Si una instalación directa se interrumpe después del commit,
`recover_stack.sh` termina la reanudación pendiente y confirma `ready` solo para
ese mismo despliegue. También cubre el corte posterior al reconocimiento de la
reanudación, sin volver a arrancar las instancias. Un error al arrancar mantiene
`failed` y la intención pendiente.

Si el instalador fue invocado por `deploy_stack.sh`, el reintento publica pero
deja las instancias detenidas y el estado pendiente de finalizar: ejecutar
`bash "$DIR_INSTALLER_BIN/deploy_stack.sh"` para completar las fases del padre.
Los recibos anteriores sin propietario explícito y los de otro despliegue
tampoco permiten declarar `ready` ni reanudar automáticamente desde el comando
de recuperación. La selección pendiente se conserva para el siguiente deploy.
El reintento conserva el perfil y los metadatos originales. Una publicación
pendiente con ID ajeno rechaza `retry` y `rebuild` antes de tocar el árbol, el
candidato o el estado actual. Los argumentos inválidos y el rechazo de rebuild
de un recibo confirmado tampoco convierten un despliegue sano en fallido.

Antes del commit se repiten la sincronización y la extensión `after-sync`, incluso
si una ejecución anterior de esa extensión quedó a medias. La extensión debe ser
idempotente y tolerar reintentos; puede realizar E/S o acceder a la red según su
implementación. La recuperación no garantiza estar completamente aislada de la
red: lo que evita es resolver/descargar fuentes y repetir hooks de componentes.
Un error de `after-sync` mantiene la publicación pendiente y no permite `ready`.

La sincronización rechaza enlaces externos en los padres de rutas particulares,
tanto si el archivo ya existe como si falta. La migración también rechaza una
raíz de instancia simbólica y padres simbólicos en el origen legacy antes de
renombrar sus archivos. El enlace y los datos externos se conservan para revisión;
no deben borrarse como remedio automático. `--migrate-all` comprueba el origen
SourceMod físico antes de mover datos de cualquier instancia.

## Caché y permisos

El bootstrap habilita ejecución solo para entrypoints conocidos. No modifica
recursivamente los permisos de `/data`, ZIP, fuentes ni cachés. Los checkouts
históricos alterados solo por chmod se normalizan si contenido/índice están
intactos y el commit coincide con el seleccionado. Una alteración real se rechaza
o provoca obtener de nuevo la fuente, según el modo solicitado.

El snapshot Git completo sigue verificándose. La caché preparada se identifica
por commit y contenido fuera de `.git`, evitando invalidaciones por transporte.
`install` y `update` conservan claves distintas: un hook puede comportarse de
forma diferente en cada modo. Cambios de lógica, recursos, entorno declarado o
capas anteriores también invalidan la preparación deliberadamente.

Las expansiones ZIP/TAR usan una identidad de filesystem versionada que incluye
tipos, permisos y directorios vacíos, incluida la raíz, y excluye timestamps. Un
marcador antiguo o una expansión alterada provoca reextraer el original ya
verificado de la caché, sin volver a descargarlo. Se conserva la identidad
histórica de snapshots y pins para permitir su reutilización sin red.

## Verificación de este cambio

- Base: `bash scripts/test-stack.sh`, 96 pruebas Python y sintaxis Bash.
- AoC: `bash scripts/test-stack.sh ../Docker-L4D2-Competitive`, 9 pruebas y fixtures Bash del reconciliador.
- Vanilla: el mismo comando, 6 pruebas.
- Validación anterior, no repetida en esta auditoría: contenedor desechable sin red, repositorio montado de solo lectura y `/tmp` efímero, 9 pruebas de sincronización, permisos y reutilización de caché.

La [auditoría iterativa del flujo](flow-audit.md) detalla los nueve issues cerrados,
las revisiones cruzadas y los límites de las 111 pruebas finales.

Se cubren interrupciones por SIGKILL, fallos de copia, reintento sin descargas
de fuentes ni hooks de componentes,
rechazo de candidatos modificados, migración legacy, conservación de inodos,
archivos privados y logs, retiro de instancias, exclusiones finales y caché.
No se recreó el contenedor del servidor ni se migraron sus volúmenes reales.
No se ejecutó SRCDS ni se construyeron/publicaron imágenes nuevas. El healthcheck
sigue comprobando SSH y estado administrativo; no mide disponibilidad SRCDS.

Integrar primero todos los commits de la base, luego construir AoC contra su
digest y finalmente Vanilla contra el digest de AoC. Las hijas solo actualizan
fixtures/documentación en este cambio; su comportamiento hereda la base.

## Configuraciones de la distribución y de la instancia

`left4dead2/cfg/` se publica desde el artefacto remoto, incluso si sus archivos
fueron modificados localmente. Esto incluye `autoexec.override.cfg` y los CFG por
modo. En `addons/sourcemod/configs/` solo se conservan archivos o directorios
existentes declarados en `stack/preserve-paths.json` o
`installer/config/instances_exclude.json` (grupo `configs`). Declara allí las
credenciales e identidades particulares que deban sobrevivir a una actualización.
No se decide preservación por hashes ni se importan automáticamente CFG locales
al candidato, tampoco durante la primera migración.

El instalador escribe `addons/sourcemod/configs/databases.cfg` únicamente durante una instalación limpia si falta el archivo. En instalaciones existentes el operador gestiona los cambios de conexión manualmente.

Publicar `cfg/` superpone los archivos remotos: no vacía el directorio ni elimina
archivos ausentes del artefacto nuevo, aunque aparecieran en manifiestos anteriores.
La limpieza automática solo abarca los directorios SourceMod `extensions`,
`gamedata`, `configs`, `plugins`, `scripting` y `translations` dentro de `addons/`.
Las exclusiones puntuales de `final-policy.json` siguen aplicándose a sus rutas
exactas, incluidas las de cargadores competitivos retirados de Vanilla.
