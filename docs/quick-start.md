# Guia de Inicio Rapido

## Requisitos Previos

- Docker y Docker Compose instalados
- Git
- Acceso a internet para descargar L4D2, releases y contenido opcional del Workshop

## Instalacion Basica

### 1. Clonacion del repositorio

```bash
git clone https://github.com/AoC-Gamers/Docker-L4D2-Competitive.git
cd Docker-L4D2-Competitive
```

### 2. Configuracion del entorno

```bash
cp example.env .env
```

Variables minimas recomendadas:

```env
LGSM_PASSWORD=mi_password_seguro
SSH_PORT=2222
L4D2_INSTALL=normal
L4D2_AUTOSTART=true
L4D2_ADDITIONAL_INSTANCES=0
L4D2_STACK_AUTOUPDATE=false
NPM_CONFIG_AUDIT=false
STACK_PROFILE=default
```

Si vas a resolver releases privadas o a usar la API de GitHub con limites mas altos:

```env
GITHUB_TOKEN=ghp_xxx
```

Credenciales sensibles como `STEAM_PASSWD` deben ir en `.env.secrets`. `GEOIPUPDATE_LICENSE_KEY` se mantiene en `.env` para que el updater siga operativo en runtime.

### 3. Arranque del contenedor

```bash
docker-compose up -d
```

### 4. Verificacion del estado

```bash
docker-compose ps
docker-compose logs -f l4d2
docker-compose exec --user linuxgsm --workdir /data l4d2 /usr/local/libexec/l4d2/login-shell -c './l4d2server details'
```

## Que ocurre al arrancar

El flujo actual es:

1. El bootstrap protegido prepara identidad, permisos y SSH como root.
2. Un supervisor separado inicia el runtime como linuxgsm, sin capacidades y con `no_new_privs`.
3. `container/entrypoint-user.sh` valida dependencias, crea symlinks y ejecuta `deploy_stack.sh` sin privilegios.
4. `deploy_stack.sh` instala o repara L4D2 si hace falta.
5. en una instalación fresca, `deploy_stack.sh` aplica `install_stack.sh install`. En una instalación existente, `L4D2_STACK_AUTOUPDATE=false` omite el instalador, incluso si cambió la imagen o el perfil; con `true`, permite aplicar esos cambios.
6. se sincronizan instancias segun `L4D2_ADDITIONAL_INSTANCES`.
7. si `L4D2_STACK_AUTOUPDATE=true`, se permite un update pre-start solo cuando el stack no fue reaplicado ya en ese deploy.
8. `installer/bin/menu_stack.sh` opera las instancias.

## Operacion Basica

### Acceso al contenedor

```bash
docker-compose exec --user linuxgsm --workdir /data l4d2 /usr/local/libexec/l4d2/login-shell
```

### Acceso SSH

```bash
ssh linuxgsm@localhost -p 2222
```

### Comandos utiles

```bash
/data/installer/bin/menu_stack.sh start
/data/installer/bin/menu_stack.sh stop
/data/installer/bin/menu_stack.sh restart
/data/installer/bin/menu_stack.sh update
```

## Stack y perfiles

El framework ya no parte de un archivo unico de fuentes como modelo canonico. El flujo correcto es:

1. `stack/manifests/components.json`
2. `stack/profiles/{STACK_PROFILE}.json`
3. `install_stack.sh`

### Reinstalar o actualizar el stack

```bash
docker-compose exec --user linuxgsm --workdir /data l4d2 /usr/local/libexec/l4d2/login-shell -c '/data/installer/bin/install_stack.sh update'
```

## Workshop

En LinuxGSM 26.4.0 o posterior, configura `workshopmods` en
`/data/config-lgsm/l4d2server/common.cfg`. Acepta IDs de artículos y
colecciones separados por espacios. Deja la lista vacía si no usas Workshop.

Si usabas el descargador anterior, reúne los IDs de `WORKSHOP_ITEMS` y
`WORKSHOP_COLLECTIONS` en esa lista y cambia las comas por espacios. Si el descargador escribía en
`left4dead2/addons`, comprueba después de la actualización que el VPK de
cada ID migrado sea un enlace al archivo instalado en `serverfiles/workshop`.

```bash
workshopmods="123456789 987654321"
```

Para aplicar la lista, ejecuta el comando de LinuxGSM en una ventana de
mantenimiento. Puede reiniciar el servidor si hay cambios.

```bash
docker compose exec --user linuxgsm l4d2 /usr/local/libexec/l4d2/login-shell -c '/app/l4d2server workshop-update'
```

El comando habitual `update` de LinuxGSM también actualiza los mods.
[Documentación de Workshop de LinuxGSM](https://docs.linuxgsm.com/steamcmd/workshop).

## Problemas Comunes

### El contenedor no inicia

- revisa `docker-compose logs l4d2`
- confirma que el volumen persistente este creado
- confirma que el puerto SSH no este ocupado

### `install_stack.sh` falla

- verifica que exista el profile seleccionado por `STACK_PROFILE`
- verifica que `jq` este disponible dentro del contenedor
- revisa `stack/manifests/components.json` y `stack/profiles/*.json`
- revisa `/data/installer/state/current/install_stack.log`
- revisa si falta acceso a GitHub o si el installer entro en modo degradado reutilizando cache local

### La instancia primaria no arranca

- revisa `docker-compose logs -f l4d2`
- revisa el estado de LinuxGSM con `./l4d2server details`
- valida que la instalacion inicial de L4D2 haya terminado

## Siguientes pasos

- leer `configuration.md`
- revisar `scripts.md`
- revisar `api-reference.md`
