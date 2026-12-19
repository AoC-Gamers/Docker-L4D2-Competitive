# Docker-L4D2-Competitive

Docker-L4D2-Competitive es el framework base para desplegar y operar entornos competitivos de Left 4 Dead 2 sobre LinuxGSM y Docker.

El diseño actual separa tres capas:

1. `container/`: bootstrap del contenedor y runtime base.
2. `installer/`: comandos y librerias del framework de instalacion.
3. `stack/`: catalogo instalable, perfiles y hooks.

## Inicio Rapido

```bash
git clone https://github.com/AoC-Gamers/Docker-L4D2-Competitive.git
cd Docker-L4D2-Competitive
cp .env.example .env
cp .env.secrets.example .env.secrets
docker-compose up -d
```

El volumen `data:/data` sigue siendo obligatorio para persistir serverfiles, configuraciones, logs y estado del installer.

La imagen usa Ubuntu 26.04 e instala sus dependencias durante el build. El
bootstrap verifica paquetes y archivos de bibliotecas sin instalar ni actualizar
nada. Consulta [Ubuntu 26.04 y artefacto local para AoC](docs/ubuntu-26.04.md).

## Modelo de Arquitectura

### Arbol principal

```text
Docker-L4D2-Competitive/
├── container/
│   ├── entrypoint.sh
│   ├── entrypoint-user.sh
│   ├── runtime.py
│   ├── root/
│   └── bootstrap/
├── installer/
│   ├── bin/
│   ├── lib/
│   └── config/
├── stack/
│   ├── manifests/
│   ├── profiles/
│   ├── hooks/
│   └── preserve-paths.json
├── config-lgsm/
└── docs/
```

### Flujo de arranque

```mermaid
graph LR
    A[Docker Compose] --> B[Bootstrap protegido root]
    B --> SSH[OpenSSH root]
    B --> C[Runtime linuxgsm sin capacidades y con NNP]
    C --> D[entrypoint-user.sh y bootstrap operativo]
    D --> E[installer/bin/deploy_stack.sh]
    E --> F[installer/bin/menu_stack.sh]
    F --> G[Servidores listos]
```

## Conceptos Clave

### Installer

El framework operativo vive en `installer/`.

- `installer/bin/install_stack.sh`: resuelve e instala o actualiza el stack.
- `installer/bin/deploy_stack.sh`: orquesta el deploy completo del runtime.
- `installer/bin/sync_instances.sh`: sincroniza multiples instancias sobre la instancia primaria.
- `installer/bin/menu_stack.sh`: control operativo del runtime.
- `installer/lib/tools_stack.sh`: utilidades compartidas.

### Stack

El perfil público `default` instala [L4D2 Competitive Refined](https://github.com/AoC-Gamers/L4D2-Competitive-Refined) para Linux x86 desde `channel/latest`. Para probar `channel/develop`, configura `STACK_PROFILE=develop`. Los dos perfiles usan [el mismo hook](stack/hooks/refined.default.sh). Consulta los [archivos que conserva el instalador](docs/configuration.md#refined).

- `stack/manifests/components.json`: define el catalogo completo de componentes y sus fuentes.
- `stack/profiles/*.json`: selecciona componentes y overrides por entorno.
- `stack/hooks/*.sh`: hooks por componente.

### Overrides de entorno

El bootstrap soporta dos formas de seleccionar variantes:

1. `STACK_PROFILE`: elige el perfil completo.
2. `BRANCH_*` y `RELEASE_TAG_*`: aplican overrides puntuales durante la compilacion del stack.

### Flujo operativo actual

El deploy ya no se limita a "instalar y arrancar". El comportamiento actual es:

1. `deploy_stack.sh` resuelve el stack efectivo y registra su hash.
2. instala o repara L4D2 segun `L4D2_INSTALL`.
3. aplica `install_stack.sh install|update` si el stack cambio o si es fresh install.
4. sincroniza instancias con `L4D2_ADDITIONAL_INSTANCES`.
5. arranca solo si `L4D2_AUTOSTART=true`.

`install_stack.sh` mantiene:

- cache persistente de estado por perfil en `/data/installer/state/cache/`
- cache persistente de fuentes y artifacts materializados en `/data/installer/state/sources/`
- copias de trabajo por perfil y componente bajo `/data/installer/cache/work/install_stack/`

## Variables Importantes

| Variable | Descripcion | Ejemplo |
|----------|-------------|---------|
| `LGSM_PASSWORD` | Contrasena SSH | `mi_password_seguro` |
| `SSH_PORT` | Puerto SSH | `2222` |
| `STEAM_USER` | Usuario Steam para instalacion oficial | `mi_usuario_steam` |
| `STEAM_PASSWD` | Contrasena Steam | `mi_contrasena` |
| `L4D2_INSTALL` | Modo de instalacion base: `normal`, `skip`, `force` | `normal` |
| `L4D2_AUTOSTART` | Controla el inicio automatico del servidor | `true` |
| `L4D2_ADDITIONAL_INSTANCES` | Cantidad de instancias adicionales a sincronizar | `0` |
| `L4D2_STACK_AUTOUPDATE` | Con `true`, actualiza el stack antes del arranque; con `false`, omite descarga, preparación y publicación automáticas en instalaciones existentes, incluso tras cambiar la imagen. La instalación inicial y los comandos manuales siguen disponibles | `false` |
| `L4D2_UPDATER` | Activa la actualización automática de Valve al arrancar o reintentar SRCDS. Con `false`, LinuxGSM arranca el motor instalado | `true` |
| `NPM_CONFIG_AUDIT` | Deshabilita por defecto la auditoria interactiva de npm durante comandos LinuxGSM/GameDig | `false` |
| `STACK_PROFILE` | Perfil de stack a materializar | `default` |
| `HOST_REPO_RESOURCES_DIR` | Carpeta local montada de forma read-only dentro del contenedor | `./resources` |
| `REPO_RESOURCES_DIR` | Ruta interna para artefactos locales del repo | `/data/resources` |
| `GIT_FORCE_DOWNLOAD` | Fuerza redescarga de fuentes remotas | `false` |
| `GITHUB_TOKEN` | Token opcional para releases/API | `ghp_xxx` |

Credenciales sensibles, como `STEAM_PASSWD`, deben ir en `.env.secrets`. `GEOIPUPDATE_LICENSE_KEY` se mantiene en `.env` para que el updater pueda ejecutarse manualmente en runtime.

Los dos archivos Compose del repo consumen la misma base de variables de entorno. La diferencia entre `docker-compose.yml` y `docker-compose.dev.yml` queda en el origen de la imagen o el build local, no en un segundo juego de variables `DEV_*`.

`BASE_IMAGE` en `.env` selecciona la imagen padre al construir con
`docker-compose.dev.yml`. Su valor por defecto es
`gameservermanagers/linuxgsm:ubuntu-26.04`; admite etiquetas o un digest
(`imagen@sha256:...`). Compose lo pasa al argumento `BASE_IMAGE` del Dockerfile.
La imagen hija publicada se selecciona con `IMAGE_TAG`.

## Documentacion

- `docs/quick-start.md`: instalacion basica.
- `docs/configuration.md`: variables, perfiles y configuracion avanzada.
- `docs/scripts.md`: mapa del bootstrap, installer y stack.
- `docs/api-reference.md`: contratos tecnicos y variables internas.
- [Fiabilidad, migración y recuperación](docs/reliability.md).
- `docs/l4d2-updater.md`: actualizaciones automaticas del binario del juego.

## Licencia

Distribuido bajo la licencia MIT. Consulta `LICENSE`.

## Contexto y privilegios

Leer [CONTEXT.md](CONTEXT.md) y [AGENTS.md](AGENTS.md) al trabajar con asistentes.
La [guía de bootstrap API 2](docs/bootstrap-security.md) describe los privilegios,
las imágenes padre, la migración SSH y la conservación de datos/instancias.
El [plan de aceptación](docs/root-bootstrap-plan.md) registra las pruebas y la
cadena publicada por digest.

## Calidad de código

[Sonar manual con Makefile y scripts; ShellCheck en CI](docs/sonar.md).

## Caché opcional de la descarga de Valve

Desactivada por defecto. Permite reutilizar una copia limpia entre instalaciones
nuevas de Competitive, AoC y Vanilla del mismo host. No modifica juegos existentes
ni sus actualizaciones. Ver [configuración, Make y ciclo de vida](docs/valve-cache.md).
