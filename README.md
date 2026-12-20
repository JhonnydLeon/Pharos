
<p align="center">
  <img src="assets/logo/logo.png" alt="Pharos Logo" width="150"/>
</p>

<h1 align="center">Pharos</h1>

<p align="center">
  <b>Interfaz gráfica moderna para descargar videos y audio usando <a href="https://github.com/yt-dlp/yt-dlp">yt-dlp</a> y <a href="https://ffmpeg.org/">ffmpeg</a>.</b><br>
  Pega el link, elige la calidad o formato y descarga — sin comandos.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.3.0-red?style=flat-square"/>
  <img src="https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square"/>
  <img src="https://img.shields.io/badge/platform-Windows-lightgrey?style=flat-square"/>
  <img src="https://img.shields.io/badge/powered%20by-yt--dlp%20%2B%20ffmpeg-orange?style=flat-square"/>
  <img src="https://img.shields.io/badge/license-MIT-green?style=flat-square"/>
</p>

<p align="center">
  <a href="#-características">Características</a> •
  <a href="#-interfaz">Interfaz</a> •
  <a href="#-estructura-del-proyecto">Estructura</a> •
  <a href="#-instalación">Instalación</a> •
  <a href="#-crear-ejecutable-exe">Crear .exe</a> •
  <a href="#-licencia">Licencia</a>
</p>

---

## ✨ Características

| Función | Descripción |
|---|---|
| 🎨 **Interfaz moderna** | Diseño oscuro con acento rojo/blanco |
| 🌐 **Multiidioma** | Español e inglés (seleccionable en ⚙ Preferencias) |
| ▶ **Vista previa** | Muestra título, canal y duración del video antes de descargar |
| 📋 **Ventana de Logs** | Registros detallados en ventana separada |
| 🔄 **Buscar actualizaciones** | Botón manual + verificación automática al iniciar |
| ⛶ **Pantalla completa** | Botón y atajo `F11`; `Esc` para salir |
| 🗕 **Minimizar** | Botón directo en la barra de título |
| 📁 **Calidades** | 1080p, 720p, 480p (mp4) y solo audio (mp3) |
| ⚙ **Preferencias persistentes** | Idioma y comportamiento al arrancar guardados en `pharos_settings.json` |

---

## 🖼 Interfaz






<img width="1920" height="1080" alt="Screenshot (102)" src="https://github.com/user-attachments/assets/29dcbc79-21a1-4974-93f7-dfe252530a4e" />





https://github.com/user-attachments/assets/a60a5000-fed7-4983-8314-36872b9f4a53












---

## 🏗 Estructura del proyecto

```
Pharos/
├── main.py                        # ▶ Punto de entrada — ejecuta esto
├── pharos/                        # Paquete principal
│   ├── constants.py               # Colores, calidades, versión
│   ├── i18n.py                    # Traducciones (Translator)
│   ├── settings.py                # Preferencias JSON (SettingsManager)
│   ├── updater.py                 # Actualizaciones GitHub (Updater)
│   ├── downloader.py              # Lógica yt-dlp (Downloader)
│   └── ui/
│       ├── styles.py              # Tema visual (ThemeManager)
│       ├── log_window.py          # Ventana de logs
│       ├── settings_window.py     # Ventana de preferencias
│       └── app.py                 # Ventana principal (App)
├── pharos_settings.json           # Preferencias guardadas (auto-generado)
└── README.md
```

> Arquitectura SOLID: cada módulo tiene una única responsabilidad y las dependencias se inyectan, no se crean internamente.

---

## 🔧 Requisitos

- **Windows 10 u 11**
- **Python 3.10 o superior** ([descargar](https://www.python.org/downloads/)) — marca **Add Python to PATH**
- **yt-dlp** y **ffmpeg**
- *(Opcional)* **Pillow** — para mostrar miniatura en la vista previa

---

## 🚀 Instalación

### 1. Clona el repositorio

```bash
git clone https://github.com/JhonnydLeon/Pharos.git
cd Pharos
```

### 2. Instala yt-dlp y ffmpeg

```bash
winget install yt-dlp.yt-dlp
winget install Gyan.FFmpeg
```

> Cierra y vuelve a abrir la terminal tras instalarlos.

### 3. *(Opcional)* Instala Pillow para miniaturas

```bash
pip install Pillow
```

### 4. Ejecuta el programa

```bash
python main.py
```

---

## 📦 Crear ejecutable .exe
Los siguientes comandos tienen que ejecutarse dentro de la carpeta que se crea al clonarse el repositorio
la ruta del directorio o carpeta es: `\Pharos`

```bash
pip install pyinstaller
python -m PyInstaller --onefile --noconsole --icon=assets\logo\logo.ico main.py --name Pharos
```

El ejecutable quedará en `dist\Pharos.exe`.

---

## 🌐 Idiomas

Cambia el idioma en **⚙ Preferencias** — el cambio se aplica de inmediato y se guarda para la próxima sesión.

---

## 🔄 Actualizaciones

1. **Automáticamente al iniciar** — activa/desactiva en ⚙ Preferencias.
2. **Manual** — botón **Buscar actualizaciones** en la interfaz principal.

---

## ⚠ Aviso

Pharos es una herramienta de uso personal y educativo. Úsala solo con contenido que tengas derecho a descargar: videos propios, con licencia Creative Commons, de dominio público o con autorización de su autor. Descargar contenido de YouTube puede infringir sus Términos de Servicio, y cada usuario es responsable del uso que haga del programa. Este proyecto no está afiliado a yt-dlp, ffmpeg ni YouTube.

---

## 📄 Licencia

MIT
