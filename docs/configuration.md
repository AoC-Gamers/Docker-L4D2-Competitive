# Configuracion Avanzada

## Variables principales

```env
LGSM_PASSWORD=mi_password_seguro
SSH_PORT=2222
STEAM_USER=mi_usuario_steam
STEAM_PASSWD=mi_contrasena_steam
L4D2_INSTALL=normal
L4D2_AUTOSTART=true
L4D2_ADDITIONAL_INSTANCES=0
L4D2_STACK_AUTOUPDATE=false
L4D2_UPDATER=true
NPM_CONFIG_AUDIT=false
STACK_PROFILE=default
GIT_FORCE_DOWNLOAD=false
GITHUB_TOKEN=ghp_xxx
```

`docker-compose.yml` y `docker-compose.dev.yml` comparten esta misma base de variables. La diferencia operativa entre ambos queda en si consumen una imagen publicada o un build local del repo.

Para artefactos locales montados desde el host:

```env
HOST_REPO_RESOURCES_DIR=./resources
REPO_RESOURCES_DIR=/data/resources
```

## Control de instalacion y arranque

- `L4D2_INSTALL=normal`: instala solo si el servidor base no existe.
- `L4D2_INSTALL=skip`: no instala automaticamente.
- `L4D2_INSTALL=force`: fuerza la ruta de instalacion o reparacion del servidor base.
- `L4D2_AUTOSTART=true|false`: controla si el runtime arranca automaticamente despues del deploy.
- `L4D2_ADDITIONAL_INSTANCES=0..N`: define cuantas instancias adicionales debe materializar y mantener sincronizadas el deploy.
- `L4D2_STACK_AUTOUPDATE=true|false`: con `true`, ejecuta `install_stack.sh update` antes de iniciar los gameservers. Con `false`, una instalación existente omite adquisición, preparación y publicación del stack, incluyendo la reutilización de paquetes cacheados y la reaplicación tras cambiar la imagen, hooks o perfil. Esos cambios quedan pendientes hasta una actualización manual. La instalación inicial sigue aplicando el stack; los comandos manuales `install_stack.sh install|update` no dependen de esta variable. Un volumen existente sin un despliegue confirmado requiere instalación o actualización manual. No modifica `L4D2_UPDATER` ni la sincronización y selección de arranque de instancias.
- `L4D2_UPDATER=true|false`: selecciona el lanzador de LinuxGSM en volúmenes nuevos y existentes. Con `false`, los arranques gestionados usan `srcds_run` y la versión Valve ya instalada. Consulta la [actualización de Valve](l4d2-updater.md).
- `NPM_CONFIG_AUDIT=false`: evita que los comandos de LinuxGSM queden esperando el endpoint de auditoria de npm cuando GameDig ejecuta `npm install` o `npm update`. La auditoria debe realizarse separadamente durante CI o la construccion de la imagen.

## GeoIP

- `GEOIPUPDATE_ENABLED=true|false`: habilita la actualizacion del GeoIP de MaxMind durante `install_stack.sh install|update`.
- `GEOIPUPDATE_ACCOUNT_ID`: account ID de MaxMind.
- `GEOIPUPDATE_LICENSE_KEY`: licencia para descargar GeoLite. Se define en `.env` para que el updater siga funcionando en runtime.
- `GEOIPUPDATE_EDITION_ID`: edicion a descargar, por defecto `GeoLite2-City`.

Cuando esta habilitado, el installer deja el `.mmdb` actualizado en:

```text
/data/serverfiles/left4dead2/addons/sourcemod/configs/geoip/
```

## Configuracion del Stack

La configuracion del stack se divide en tres piezas:

1. `stack/manifests/components.json`: catalogo de componentes.
2. `stack/profiles/*.json`: seleccion por entorno.

### Perfil activo

`STACK_PROFILE` controla el perfil consumido por `install_stack.sh`.

Ejemplo:

```yaml
environment:
  - STACK_PROFILE=default
```

### Refined

| `STACK_PROFILE` | Canal | Archivo |
|---|---|---|
| `default` | `channel/latest` | `l4d2cr-linux-latest.zip` |
| `develop` | `channel/develop` | `l4d2cr-linux-dev.zip` |

Elige el perfil para cambiar de canal. Cada canal publica un ZIP con nombre propio.
El instalador comprueba la plataforma Linux x86 e ignora el catálogo de
componentes del manifiesto. Verifica que ambas capas incluyan archivos en `addons/` y que
su contenido coincida con las sumas SHA-256 declaradas. Refined define las rutas
y valida los binarios y sus VDF al crear el ZIP. El instalador prepara `base/` y después `competitive/` en
cada instalación o actualización para que la publicación transaccional disponga
del árbol completo de SourceMod. Solo incorpora `addons/`, `cfg/` y `scripts/`.

El hook público deja fuera las DLL, las plantillas, `cfg/autoexec.cfg` y
`cfg/server.cfg`. Instala `confogl_personalize.cfg`, `confogl_rates.cfg`,
`sharedplugins.cfg` y `protectedplugins.cfg` en `cfg/` cuando faltan.
Revisa tus listas de plugins al actualizar Refined. La caché del ZIP sigue
disponible. La preparación se repite para respetar los archivos locales.
En SourceMod, [las rutas preservadas](../stack/preserve-paths.json) incluyen
la configuración de administradores y `core.cfg`. El instalador protege
`databases.cfg` por separado. Verifica que el juego tenga su propio
`left4dead2/whitelist.cfg` para `sv_consistency_fix.smx`.

### Overrides dinamicos

Para componentes personalizados puedes definir `BRANCH_<CARPETA>` o
`RELEASE_TAG_<CARPETA>`. El instalador combina el catálogo, el perfil
y finalmente los overrides del entorno.

## Tipos de fuente soportados

### Git

Los componentes de tipo `git` usan `repo_url`, `folder` y `branch`.

### GitHub Release

```json
{
  "source_type": "github_release",
  "github_repo": "AoC-Gamers/L4D2-Competitive-Refined",
  "folder": "refined",
  "branch": "default",
  "release_tag": "channel/latest",
  "asset_name": "l4d2cr-linux-latest.zip"
}
```

`github_token_env` es opcional. Si se define, el installer toma el token desde esa variable de entorno solo para ese componente `github_release`. Si no se define, usa `GITHUB_TOKEN` como fallback global.

Configura `GITHUB_TOKEN` en `.env.secrets` para evitar agotar el cupo compartido
de peticiones anónimas al instalar varios releases. Un token de componente no
se reutiliza automáticamente para los demás componentes. Si el token declarado
por `github_token_env` falta, la instalación se detiene sin recurrir al token
global. La resolución correcta de metadata evita repetir su consulta antes de
descargar; los errores de autenticación, permisos y rate limit se escriben en
stderr, también cuando el installer captura stdout.

La regresión del resolver se verifica sin red ni credenciales reales con
`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s installer/tests -v`.

## Rutas relevantes

```text
/app/container/bootstrap/
/app/installer/bin/
/app/installer/lib/
/app/stack/manifests/
/app/stack/profiles/
/app/stack/hooks/
/data/installer/
/data/installer/state/cache/
/data/installer/state/sources/
/data/stack/
/data/serverfiles/
```

## Operacion manual util

### Reinstalar o actualizar el stack

```bash
docker-compose exec l4d2 bash /data/installer/bin/install_stack.sh update
```

### Reinstalar L4D2Updater

```bash
docker-compose exec l4d2 bash /app/container/bootstrap/l4d2_updater.sh
```

## Recomendaciones

- usa `STACK_PROFILE` como mecanismo principal
- reserva `BRANCH_*` y `RELEASE_TAG_*` para testing puntual
- documenta nuevos componentes en manifest y profile, no solo en compose
