# claude-desktop-glm

[English](README.md) · [Português](README.pt-BR.md) · Español

Usa los modelos GLM de Z.ai dentro de la app de Claude en macOS, vuelve a tu cuenta de Claude con un clic y sigue con la misma tarea después del cambio.

La app de Claude ya tiene un modo de terceros que se conecta a cualquier gateway compatible con la API de Anthropic. Este proyecto lo configura para Z.ai y añade lo que le falta a la app:

- GLM Setup, una app pequeña que guarda tu clave de Z.ai en el Llavero, comprueba que funcione y escribe la configuración del gateway. No tienes que tocar el formulario de la app.
- Claude-GLM Switch, que cierra Claude, cambia el modo y lo vuelve a abrir. Tu cuenta de Claude sigue conectada.
- Traspaso de contexto entre modos. Los dos modos comparten `~/.claude` (memoria, `CLAUDE.md`, skills), pero cada uno tiene su propia lista de chats. Un hook `SessionStart` detecta cuando la última conversación en una carpeta fue en el otro modo y le pasa el final a la sesión nueva, así continúas donde lo dejaste.
- ask_glm, una herramienta MCP para preguntarle algo a GLM desde un chat normal de Claude, sin cambiar de modo.

No hay proxy ni procesos en segundo plano, y el código solo usa la biblioteca estándar de Python.

## Requisitos

- macOS y la app de Claude en una versión con inferencia de terceros (Developer → Configure Third-Party Inference)
- Una clave de API de Z.ai con saldo o con el GLM Coding Plan
- Python 3.8 o más reciente. `/usr/bin/python3` funciona después de instalar las herramientas de línea de comandos de Apple (`xcode-select --install`)

## Instalación

```bash
git clone https://github.com/SydersCuts/claude-desktop-glm.git
cd claude-desktop-glm
./install.sh --lang es
```

Opciones: `--lang en|pt-BR|es`, `--no-hook` para omitir el traspaso, `--no-mcp` para omitir ask_glm.

El instalador copia el código a `~/.local/share/claude-desktop-glm`, crea las dos apps en `/Applications` (o en `~/Applications` si no tienes permiso en la primera), agrega el hook a `~/.claude/settings.json` y registra el servidor MCP. Para actualizar, vuelve a ejecutarlo.

## Uso

1. Abre GLM Setup, pega tu clave y elige el modelo de ask_glm.
2. Abre Claude-GLM Switch cada vez que quieras cambiar de modo.
3. En el modo GLM, trabaja en la pestaña Code. El selector de modelos muestra "GLM (Z.ai)", "GLM (Z.ai) medio" y "GLM (Z.ai) rápido".

Para probar el traspaso, empieza una sesión en un modo, cambia, abre una sesión nueva en la misma carpeta y pregunta qué estabas haciendo.

## Idiomas

Las apps y los mensajes están en inglés, portugués de Brasil y español, y siguen el idioma de macOS. Para cambiarlo, usa el botón "Idioma…" en GLM Setup, pasa `--lang` al instalador o ejecuta:

```bash
python3 ~/.local/share/claude-desktop-glm/src/glmctl.py lang es
```

Para añadir un idioma, copia `locales/en.json` a `locales/<código>.json`, traduce los valores y agrega el código a `LANGUAGES` en `src/common.py`. Las pruebas comprueban que todos los archivos tengan todas las claves.

## Cómo funciona

La app guarda el modo en `~/Library/Application Support/Claude-3p/claude_desktop_config.json` (`"deploymentMode": "1p"` o `"3p"`) y la configuración del gateway en `Claude-3p/configLibrary/`. GLM Setup escribe ahí una entrada que apunta a `https://api.z.ai/api/anthropic`.

La app rechaza IDs de modelo que parezcan de otro proveedor, incluido cualquiera con `glm` en el nombre. El endpoint de Z.ai acepta IDs de modelos Claude y responde con GLM, así que la entrada lista `claude-opus-5-5`, `claude-sonnet-5-5` y `claude-haiku-5-5` con nombres de GLM. Z.ai decide qué modelo GLM responde.

Por la misma razón, el hook de traspaso no puede distinguir los modos por el nombre del modelo. Lee el campo `entrypoint` que la app escribe en cada línea de la conversación (`claude-desktop-3p` en el modo de terceros) y, si falta, usa el formato del ID del mensaje.

## Limitaciones

- Los archivos que edita este proyecto no están documentados. Una actualización de la app puede cambiarlos; si algo deja de funcionar, revisa los issues.
- En el modo de terceros, la pestaña Cowork usa una configuración propia y aislada, así que el hook y ask_glm no llegan ahí. Usa la pestaña Code.
- La app guarda la clave del gateway en texto plano en su propio archivo de configuración. Así la almacena la app.
- Las conversaciones del modo GLM muestran nombres de modelos Claude, porque esos son los IDs que se envían a Z.ai.

## Desinstalación

```bash
./uninstall.sh
```

Esto quita las apps, el hook y las entradas del MCP. Tu clave queda en el Llavero hasta que la borres; el script muestra el comando. La entrada de GLM en la app de Claude también queda, y puedes quitarla en Developer → Configure Third-Party Inference.

## Pruebas

```bash
python3 -m unittest discover tests
```

Las pruebas usan una carpeta personal temporal y nunca tocan tu configuración real ni el Llavero.

## Licencia

MIT. Sin relación con Anthropic ni con Z.ai.
