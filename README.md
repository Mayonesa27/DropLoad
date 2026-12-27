<div align="center">

<img src="assets/logo2.png" alt="DropLoad" width="140">

# DropLoad

**Tu descargador de vídeo y audio, en el escritorio.**

![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=flat-square&logo=windows11&logoColor=white)
![64 bits](https://img.shields.io/badge/arquitectura-x64%20%2F%2064%20bits-4B5563?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/Interfaz-PyQt6-41CD52?style=flat-square)
![yt-dlp](https://img.shields.io/badge/Motor-yt--dlp-ff0000?style=flat-square)
![FFmpeg](https://img.shields.io/badge/Medios-FFmpeg-007808?style=flat-square)

Pega un enlace, mira lo que hay, elige la calidad y a la cola.

</div>

---

> Descarga solo contenido sobre el que tengas derechos y respeta las condiciones de cada
> sitio.

## ✨ Qué hace

Es una interfaz de escritorio sobre `yt-dlp`. Comprueba título, autor, duración,
miniatura y calidades reales antes de descargar. Cada tarea corre en su propio hilo y se
puede cancelar o reanudar.

## 🚀 Características

| Caracteristica | Descripción |
| --- | --- |
| **Vista previa** | Título, autor, duración y calidades antes de descargar. |
| **Cola simultánea** | Varias descargas a la vez, con progreso, velocidad y tiempo. |
| **Cola persistente** | Las tareas pendientes se recuperan al abrir. |
| **Reanudables** | Continúa desde el archivo parcial. |
| **Vídeo o audio** | MP4 o solo audio, con formato y bitrate. |
| **Listas** | Completas o por rango (`1-5,8`). |
| **Varias URLs** | Una por línea, sin duplicados. |
| **Perfiles por sitio** | Recuerda formato y calidad por dominio. |
| **Subtítulos y miniaturas** | Idiomas elegibles, incrustadas o como archivo. |
| **Portapapeles** | Opcional: rellena el campo, no descarga solo. |
| **Espacio libre** | Aviso antes de empezar. |
| **Historial** | Exportable a CSV y modo consola. |

## 🧰 Tecnologías

| Capa | Herramienta |
| --- | --- |
| Lenguaje | Python 3.10+ |
| Interfaz | PyQt6 |
| Descargas | yt-dlp |
| Medios | FFmpeg |
| Datos | JSON y FFmpeg en `%APPDATA%\DropLoad\` |
| Ejecutable | PyInstaller |

## 📖 Uso

1. Abre **DropLoad**.
2. Pega un enlace y pulsa **Analizar**.
3. Elige calidad, formato y carpeta de destino.
4. Pulsa **Añadir a la cola**.

> FFmpeg va dentro del ejecutable. La primera vez que arranca se copia a
> `%APPDATA%\DropLoad\ffmpeg_bin`, así que no hay carpetas que colocar al lado.

---

<div align="center">

Hecho por [Mayonesa_72](https://github.com/Mayonesa27)

</div>
