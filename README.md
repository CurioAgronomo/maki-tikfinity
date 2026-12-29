# Maki · TikFinity Studio

App personal de escritorio para Windows, conectada al Event API local de TikFinity en `ws://127.0.0.1:21213/`.

## Instalación

Descarga `MakiTikFinity-Setup-1.6.8.exe`, ejecútalo y sigue los pasos. Se instala solo para tu usuario en `%LOCALAPPDATA%\Programs\MakiTikFinity`, añade Maki al menú Inicio y permite crear un acceso directo en el escritorio.

## Actualizaciones

Maki revisa la versión estable publicada en GitHub. Cuando haya una nueva versión, pulsa **Buscar actualizaciones** y acepta la instalación. El actualizador descarga el ZIP de la aplicación, prepara los archivos y reinicia Maki en la carpeta instalada. El instalador `.exe` es para la primera instalación; las actualizaciones usan el ZIP.

## Widgets

En **Widgets**, pulsa **Añadir widget** y selecciona una carpeta que tenga `index.html` en su nivel principal. Maki copia esa carpeta a tu biblioteca local. Usa **Previsualizar** para abrirla en el navegador; Cada widget recibe un puerto local libre automáticamente. Maki inicia el servidor de forma directa y abre la vista previa. Usa **Activar** y luego **Copiar URL** para agregarla a TikTok LIVE Studio como fuente **Link**. El servidor escucha únicamente en `127.0.0.1`. El servidor de Maki entrega los archivos del overlay y sus imágenes sin requerir una consola. Pulsa **Desactivar** al terminar. Usa **Eliminar** para quitar un widget de la biblioteca y **Restaurar** para recuperarlo. Los widgets importados se archivan y el widget personal se oculta sin borrar su carpeta original.

El widget REY-TREX personal del Owner se carga desde su carpeta local de Windows y no forma parte del instalador ni de la descarga pública. Otros usuarios solo verán los widgets de su propio perfil de Windows.

## Sonidos por usuario

En **Sonidos**, pulsa **Añadir**, escribe el @username de TikTok, elige un archivo WAV o MP3 y selecciona **Entrada** o **Primer mensaje**. Cada regla suena una vez por sesión. **Probar sonido** reproduce el archivo localmente y **Reiniciar sesión** permite repetir las reglas.

Para entradas, pulsa **Configurar entradas en TikFinity** y copia la URL. En TikFinity crea una acción con **Trigger Webhook**, pega la URL conservando `{username}` y asigna la acción a un evento de usuario que entra. Mantén Maki y TikFinity abiertos. La URL contiene una clave local, así que guárdala en privado. Si TikFinity no sustituye el username en la URL, usa **Primer mensaje** mediante el Event API y conecta Maki a TikFinity.

Los sonidos y las reglas se guardan en el perfil local de Windows. Para que se escuchen en el LIVE, configura la captura del audio del escritorio en TikTok LIVE Studio.

## Conexión

Abre TikFinity Desktop en esta computadora y pulsa **Conectar**. El botón **Evento de prueba** agrega un evento local para revisar la interfaz sin estar en vivo; los eventos reales se reciben desde TikFinity.

## Desarrollo

- Windows y Python 3.10 o posterior.
- Paquetes: `pip install -r requirements.txt`.
- Compilación portable: `python -m PyInstaller --noconfirm --windowed --onedir --name MakiTikFinity --icon maki.ico --add-data "maki.ico;." app.py`.
- Compilación del instalador: instala Inno Setup y compila `MakiTikFinity.iss` desde esta carpeta.



