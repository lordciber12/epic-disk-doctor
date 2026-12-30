<p align="center"><img src="assets/banner.svg" alt="Epic Disk Doctor banner" width="100%"></p>

<p align="center"><img src="assets/logo.svg" alt="Epic Disk Doctor logo" width="96" height="96"></p>

<p align="center"><b>Find the Epic games that would re-download, repair install records, and reclaim cache/orphan space - safely.</b><br>
<b>Encuentra los juegos de Epic que se volverían a descargar, repara los registros y recupera espacio, sin riesgo.</b></p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-3776ab?logo=python&logoColor=white">
  <img alt="Windows | Linux (Heroic)" src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20(Heroic)-555">
  <img alt="Free" src="https://img.shields.io/badge/price-free-3fb950">
  <img alt="Status: alpha" src="https://img.shields.io/badge/status-alpha-orange">
  <a href="https://github.com/lordciber12/epic-disk-doctor/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/lordciber12/epic-disk-doctor?include_prereleases"></a>
  <a href="https://github.com/lordciber12/epic-disk-doctor/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/lordciber12/epic-disk-doctor?style=flat"></a>
</p>

<p align="center"><sub>Unofficial tool, not affiliated with Epic Games, Inc. or Heroic Games Launcher · Herramienta no oficial, sin afiliación con Epic Games, Inc. ni con Heroic Games Launcher.</sub></p>

<h3 align="center">⬇️ DOWNLOAD · DESCARGAR</h3>

<p align="center"><a href="https://github.com/lordciber12/epic-disk-doctor/releases/latest"><img alt="Download latest release" src="https://img.shields.io/badge/Download-latest%20release-3fb950?style=for-the-badge&logo=github"></a></p>

<p align="center"><b>Quick install · Instalación rápida</b></p>

```
pip install git+https://github.com/lordciber12/epic-disk-doctor.git
epic-disk-doctor scan
```

<p align="center"><sub>Read-only scan, changes nothing · Escaneo de solo lectura, no cambia nada. (Requires Python 3.8+ and git · Requiere Python 3.8+ y git.)</sub></p>

<p align="center">⭐ <b>Star the repo / Dale una estrella al repo</b> if it saves you a re-download · si te ahorra una descarga.</p>

<p align="center"><a href="#english">English ↓</a> · <a href="#espanol">Español ↓</a> · <a href="#support-the-project">Support · Apoya ♥</a></p>

<a id="espanol"></a>

# Epic Disk Doctor

**Español primero · English below** ([ir al inglés](#english))

Herramienta gratuita y de código abierto (MIT), solo Python 3.8+ y biblioteca estándar. Sin red, sin telemetría, sin dependencias de pago.
Autor: Anthony Atencio (Elementx Corporation).

> ⚠️ **Estado: v0.1 (motor + CLI + GUI + marca).** Probada solo con estructuras de carpetas *simuladas* en pruebas automáticas. **Aún NO verificada contra un Epic Games Launcher real de Windows ni contra un Heroic real.** Lee las [limitaciones](#limitaciones) antes de usar `--apply`.

## Descarga

1. **Descarga:** ve a la [última release](https://github.com/lordciber12/epic-disk-doctor/releases/latest) o instala con `pip install git+https://github.com/lordciber12/epic-disk-doctor.git`. Las releases de GitHub incluyen el archivo del código fuente (zip/tar.gz); si aún no hay ninguna publicada, usa `pip`. **Todavía no ofrecemos un ejecutable ni un zipapp** (no se ha construido ni probado).
2. **Ejecuta el escaneo (solo informe):** `epic-disk-doctor scan` no cambia nada.
3. **Revisa antes de arreglar:** mira el simulacro de `repair`/`clean`; solo con `--apply` se actúa, con copia de seguridad y **cuarentena, nunca borrado**.

Requisito: Python 3.8+ (solo biblioteca estándar). La interfaz gráfica necesita `tkinter`.

## ✨ Por qué te va a gustar

- 🌙 **Interfaz oscura** con tarjetas de resumen y barras de GB (ver mockups abajo).
- 🧪 **Simulacro por defecto:** nada cambia hasta que añades `--apply`.
- 🛟 **Cuarentena, no borrado:** todo se puede restaurar.
- 🖥️🐧 **Windows + Linux/Heroic** en una sola herramienta.
- 🌍 **Español / English** (`--lang es|en`).

⭐ **¿Te sirve? Dale una estrella al repo.**

## Qué hace y por qué

Si mueves, renombras o cambias de letra de unidad la carpeta de un juego, Epic Games Launcher (Windows) o Heroic (Linux) cree que el juego ya no está instalado y te propone **volver a descargar decenas de GB**. Además, cachés, logs, restos de descargas parciales y carpetas huérfanas ocupan disco sin que lo notes.

1. **`scan`** (solo lectura): encuentra juegos "movidos" (la carpeta registrada no existe, pero el juego está en otro sitio, identificado por `.egstore/<InstallationGuid>.manifest`), carpetas huérfanas y cachés, con GB y ordenado por tamaño. Admite `--json`.
2. **`repair`**: corrige solo los campos de ruta de los registros del launcher. Simulacro por defecto; con `--apply` hace antes una copia de seguridad de todos los registros.
3. **`clean`**: mueve cachés u huérfanos a una **cuarentena** (nunca borra). Simulacro por defecto.
4. **`restore`** y **`quarantine list|restore`**: deshacen lo anterior.

## Promesas de seguridad

- **Simulacro por defecto.** Nada cambia sin `--apply`.
- **Nunca borra.** El código no contiene `os.remove`/`rmtree`/`unlink` (un test lo comprueba; única excepción: limpiar su propio archivo temporal). `clean --apply` *mueve* a cuarentena con un diario `quarantine.json`. No hay comando de purga: borra tú la carpeta de cuarentena cuando estés seguro.
- **Copia de seguridad antes de reparar** en `~/.epic-disk-doctor/backups/<UTC>/` con `manifest.json` y SHA-256.
- **Escritura atómica** (temporal + `os.replace`); se conservan BOM, saltos de línea, orden de claves y el resto de bytes.
- **No lee credenciales.** Solo abre una lista blanca (`*.item`, `LauncherInstalled.dat`, `installed.json`). Nunca `user.json`, `GameUserSettings.ini`, tokens, cookies… (lo verifica un test).
- **Se niega a trabajar con el launcher abierto** (`tasklist` / `pgrep`) salvo `--force`; los huérfanos nunca se mueven con el launcher abierto.
- **Sin red ni telemetría** (un test comprueba que no se importan `socket`/`urllib`/`http`).
- Los huérfanos solo se mueven con `--only orphans` explícito y nunca si algún registro los referencia.
- No sigue enlaces simbólicos y tolera errores de permisos.

## Instalación

```
python -m pip install .          # o sin instalar:  python -m epic_disk_doctor ...
```

Comando: `epic-disk-doctor`. Idioma: `--lang es|en` (por defecto según `LANG`).

## Uso en Windows

Cierra Epic Games Launcher (también en la bandeja) y ejecuta:

```
epic-disk-doctor scan --library-root D:\Juegos --library-root E:\Epic
epic-disk-doctor repair                 # simulacro: cambios exactos campo a campo
epic-disk-doctor repair --apply         # copia de seguridad + reescritura
epic-disk-doctor clean                  # simulacro de limpieza de cachés
epic-disk-doctor clean --apply          # mueve cachés a cuarentena
epic-disk-doctor clean --apply --only orphans --item orphan-1a2b3c4d
```

Lee `ProgramData\Epic\EpicGamesLauncher\Data\Manifests\*.item` y `ProgramData\Epic\UnrealEngineLauncher\LauncherInstalled.dat`; cachés en `%LOCALAPPDATA%\EpicGamesLauncher\Saved` (`webcache*`, `Logs`, `Crashes`) y `.egstore\bps` de cada juego.

## Uso en Linux / Heroic

```
epic-disk-doctor scan --library-root /mnt/disco2/Games
epic-disk-doctor repair --apply
epic-disk-doctor scan --heroic-config ~/.config/heroic     # ruta no estándar
```

Busca `legendaryConfig/legendary/installed.json` en `$XDG_CONFIG_HOME/heroic`, `~/.config/heroic` y Flatpak (`~/.var/app/com.heroicgameslauncher.hgl/config/heroic`). Logs de Heroic de más de 30 días y carpetas de caché; los prefijos de Wine solo se *listan* (informativo).

## Interfaz gráfica / GUI

```
epic-disk-doctor gui
```

Ventana con tema oscuro (necesita `tkinter`), tarjetas de resumen, barras de GB por elemento y animaciones. **Simulacro activado por defecto:** las acciones solo muestran una vista previa hasta que lo desactivas y confirmas. Usa las mismas funciones que la CLI (copia de seguridad, cuarentena, nunca borra).

> ⚠️ **Honestidad:** las imágenes siguientes son **ilustraciones (mockups) con datos de ejemplo, no capturas reales**. La GUI **aún no se ha verificado en una pantalla real, ni en Windows, ni con Heroic.**

![Resumen (mockup ilustrativo, no captura real)](assets/mockup-summary.svg)
![Juegos (mockup ilustrativo, no captura real)](assets/mockup-games.svg)
![Limpieza (mockup ilustrativo, no captura real)](assets/mockup-clean.svg)

## Restaurar

```
epic-disk-doctor restore --backup latest            # simulacro
epic-disk-doctor restore --backup latest --apply    # devuelve los bytes originales
epic-disk-doctor quarantine list
epic-disk-doctor quarantine restore all             # o un id; nunca sobrescribe
```

Opciones comunes (útiles en pruebas): `--platform`, `--programdata`, `--localappdata`, `--heroic-config`, `--library-root` (repetible), `--state-dir`, `--home`, `--json`, `--lang`.
Códigos de salida: 0 correcto, 1 error o fallo parcial, 2 rechazado (launcher abierto, selección inválida).

## Herramientas relacionadas

Existen otras herramientas útiles para parte de este problema (todas solo Windows):

- [EpicLibraryToolExplode](https://github.com/badjuice/EpicLibraryToolExplode)
- [game-relocator](https://github.com/Gabarsolon/game-relocator)
- [epic-linker](https://github.com/Yarflam/epic-linker)

Epic Disk Doctor añade soporte para **Heroic/Linux**, un informe de GB multiplataforma (cachés, huérfanos, juegos movidos) y **cuarentena** con diario en lugar de borrar. No copiamos código de ellas ni hicimos una comparación línea a línea; consulta sus proyectos para sus funciones actuales.

## Limitaciones

- **No verificada contra un Epic Games Launcher real de Windows ni contra Heroic real todavía.** Los formatos (`.item`, `LauncherInstalled.dat`, `installed.json`) no son públicos ni estables y pueden cambiar.
- Cierra el launcher antes de reparar o limpiar.
- El juego movido se identifica por el GUID de `.egstore`; si falta o hay varias coincidencias, no se toca nada.
- La búsqueda es superficial (2 niveles bajo cada raíz); usa `--library-root`.
- Mover a cuarentena entre discos distintos implica copiar y luego quitar el origen (lo hace la biblioteca estándar); con `--quarantine` en el mismo disco es instantáneo.
- Los GB se calculan en GiB (1024³).
- No afiliada a Epic Games, Inc. ni a Heroic Games Launcher.

## Hoja de ruta

- Interfaz gráfica (`gui`) y marca incluidas, pero la GUI aún sin verificar en pantalla real, Windows ni Heroic.
- Verificación con instalaciones reales de Windows y Heroic.
- Idea futura, solo como texto de hoja de ruta: una edición opcional "Pro" de pago único con extras de comodidad. **Hoy no se vende nada y este repositorio no contiene código de cobro** (solo el enlace de donación opcional de arriba); el núcleo seguirá siendo gratuito y MIT.

<a id="apoya-el-proyecto"></a>

## Apoya el proyecto

Epic Disk Doctor es gratuito y seguirá siéndolo. Si te ha resultado útil y te apetece, puedes invitarme a un café; es totalmente opcional y no hay ninguna presión. No se promete ningún ingreso ni se espera nada a cambio: tu uso, tus comentarios y tu estrella ya ayudan mucho. ¡Gracias!

<p align="center">[![Donate with PayPal](https://img.shields.io/badge/Donate-PayPal-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://www.paypal.com/donate/?business=selementx12%40gmail.com&no_recurring=0&currency_code=USD)</p>

Ko-fi / GitHub Sponsors: próximamente / coming soon

Más: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) · [docs/EXAMPLE_OUTPUT.md](docs/EXAMPLE_OUTPUT.md) (DATOS FALSOS) · [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md)

---

<a id="english"></a>

<p align="center"><img src="assets/logo.svg" alt="Epic Disk Doctor logo" width="120"></p>

# Epic Disk Doctor (English)

License: MIT · Python 3.8+ · Windows + Linux/Heroic · stdlib only (see badges at the top)

Free, open-source (MIT) tool; pure Python 3.8+, standard library only. No network, no telemetry, no paid dependencies.
Author: Anthony Atencio (Elementx Corporation).

> ⚠️ **Status: v0.1 (core engine + CLI + GUI + branding).** Tested only against *simulated* folder layouts in automated tests. **NOT yet verified against a real Windows Epic Games Launcher or a real Heroic install.** Read the [limitations](#limitations) before using `--apply`.

## Download

1. **Download:** go to the [latest release](https://github.com/lordciber12/epic-disk-doctor/releases/latest) or install with `pip install git+https://github.com/lordciber12/epic-disk-doctor.git`. GitHub releases include the source archive (zip/tar.gz); if none is published yet, use `pip`. **We do not offer an executable or a zipapp yet** (none has been built or tested).
2. **Run the scan (report only):** `epic-disk-doctor scan` changes nothing.
3. **Review before fixing:** look at the `repair`/`clean` dry-run first; only `--apply` acts, with a backup and **quarantine, never deletion**.

Requirement: Python 3.8+ (standard library only). The GUI needs `tkinter`.

## ✨ Why you will like it

- 🌙 **Dark UI** with summary cards and GB bars (see the mockups below).
- 🧪 **Dry-run by default:** nothing changes until you add `--apply`.
- 🛟 **Quarantine, not delete:** everything can be restored.
- 🖥️🐧 **Windows + Linux/Heroic** in one tool.
- 🌍 **Español / English** (`--lang es|en`).

⭐ **Useful? Star the repo.**

## What and why

If you move, rename or change the drive letter of a game folder, Epic Games Launcher (Windows) or Heroic (Linux) believes the game is no longer installed and offers to **re-download tens of GB**. Meanwhile caches, logs, partial-download leftovers and orphaned folders quietly eat disk space.

1. **`scan`** (read-only): finds "moved" games (recorded folder missing, game found elsewhere through `.egstore/<InstallationGuid>.manifest`), orphan folders and caches, with GB, sorted by size. Supports `--json`.
2. **`repair`**: rewrites only the path fields in the launcher's records. Dry-run by default; `--apply` first backs up every record file.
3. **`clean`**: moves caches or orphans to a **quarantine** (never deletes). Dry-run by default.
4. **`restore`** and **`quarantine list|restore`**: undo the above.

## Safety promises

- **Dry-run by default.** Nothing changes without `--apply`.
- **Never deletes.** The code contains no `os.remove`/`rmtree`/`unlink` (a test greps for it; the single exception is cleaning up its own temp file). `clean --apply` *moves* items to quarantine with a `quarantine.json` journal. There is no purge command: delete the quarantine folder yourself when you are sure.
- **Backup before repair** in `~/.epic-disk-doctor/backups/<UTC>/` with `manifest.json` and SHA-256 sums.
- **Atomic writes** (temp file + `os.replace`); BOM, line endings, key order and all other bytes are preserved.
- **Never reads credentials.** Only an allowlist is opened (`*.item`, `LauncherInstalled.dat`, `installed.json`); never `user.json`, `GameUserSettings.ini`, tokens, cookies… (a test verifies it).
- **Refuses to run while the launcher is open** (`tasklist` / `pgrep`) unless `--force`; orphans are never moved while the launcher runs.
- **No network, no telemetry** (a test checks that `socket`/`urllib`/`http` are never imported).
- Orphans are moved only with an explicit `--only orphans`, and never if any record references them.
- No symlink following; tolerant of permission errors.

## Install

```
python -m pip install .          # or without installing:  python -m epic_disk_doctor ...
```

Command: `epic-disk-doctor`. Language: `--lang es|en` (default from `LANG`).

## Windows usage

Close Epic Games Launcher (including the tray icon), then:

```
epic-disk-doctor scan --library-root D:\Games --library-root E:\Epic
epic-disk-doctor repair                 # dry-run: exact field-by-field changes
epic-disk-doctor repair --apply         # backup + rewrite
epic-disk-doctor clean                  # dry-run of cache cleanup
epic-disk-doctor clean --apply          # moves caches to quarantine
epic-disk-doctor clean --apply --only orphans --item orphan-1a2b3c4d
```

Reads `ProgramData\Epic\EpicGamesLauncher\Data\Manifests\*.item` and `ProgramData\Epic\UnrealEngineLauncher\LauncherInstalled.dat`; caches under `%LOCALAPPDATA%\EpicGamesLauncher\Saved` (`webcache*`, `Logs`, `Crashes`) and each game's `.egstore\bps`.

## Linux / Heroic usage

```
epic-disk-doctor scan --library-root /mnt/disk2/Games
epic-disk-doctor repair --apply
epic-disk-doctor scan --heroic-config ~/.config/heroic     # non-standard location
```

Looks for `legendaryConfig/legendary/installed.json` under `$XDG_CONFIG_HOME/heroic`, `~/.config/heroic` and Flatpak (`~/.var/app/com.heroicgameslauncher.hgl/config/heroic`). Heroic logs older than 30 days and cache folders; Wine prefixes are only *listed* (informational).

## GUI

```
epic-disk-doctor gui
```

Dark-theme window (needs `tkinter`) with summary cards, per-item GB bars and animations. **Dry-run is ON by default:** actions only show a preview until you switch it off and confirm. It uses the same functions as the CLI (backup first, quarantine, never deletes).

> ⚠️ **Honesty note:** the images below are **illustrative mockups with sample data, not real screenshots**. The GUI has **not yet been verified on a real display, on Windows, or with Heroic.**

![Summary (illustrative mockup, not a real screenshot)](assets/mockup-summary.svg)
![Games (illustrative mockup, not a real screenshot)](assets/mockup-games.svg)
![Cleanup (illustrative mockup, not a real screenshot)](assets/mockup-clean.svg)

## Restore

```
epic-disk-doctor restore --backup latest            # dry-run
epic-disk-doctor restore --backup latest --apply    # puts the original bytes back
epic-disk-doctor quarantine list
epic-disk-doctor quarantine restore all             # or one id; never overwrites
```

Common options (handy for tests): `--platform`, `--programdata`, `--localappdata`, `--heroic-config`, `--library-root` (repeatable), `--state-dir`, `--home`, `--json`, `--lang`.
Exit codes: 0 ok, 1 error or partial failure, 2 refused (launcher running, invalid selection).

## Related tools

Other useful tools cover part of this problem (all Windows-only):

- [EpicLibraryToolExplode](https://github.com/badjuice/EpicLibraryToolExplode)
- [game-relocator](https://github.com/Gabarsolon/game-relocator)
- [epic-linker](https://github.com/Yarflam/epic-linker)

Epic Disk Doctor adds **Heroic/Linux** support, a cross-platform GB report (caches, orphans, moved games) and **quarantine** with a journal instead of deleting. We did not copy code from them nor do a line-by-line comparison; see their projects for current features.

## Limitations

- **Not verified against a real Windows Epic Games Launcher or a real Heroic yet.** The formats (`.item`, `LauncherInstalled.dat`, `installed.json`) are not public or stable and may change.
- Close the launcher before repairing or cleaning.
- A moved game is identified by its `.egstore` GUID; if it is missing or matches several folders, nothing is touched.
- Folder search is shallow (2 levels below each root); use `--library-root`.
- Quarantining across different drives means copy, then the standard library removes the source; `--quarantine` on the same drive is an instant move.
- GB are computed as GiB (1024³).
- Not affiliated with Epic Games, Inc. or Heroic Games Launcher.

## Roadmap

- GUI (`gui`) and branding are included, but the GUI is not yet verified on a real display, Windows or Heroic.
- Verification on real Windows and Heroic installs.
- Future idea, roadmap text only: an optional one-time-payment "Pro" edition with convenience extras. **Nothing is sold today; this repository contains no payment-processing code** (only the optional donation link above), and the core stays free and MIT.

<a id="support-the-project"></a>

## Support the project

Epic Disk Doctor is free and will stay free. If it helped you and you feel like it, you can buy me a coffee; it is entirely optional and there is no pressure. No income is promised and nothing is expected in return: your use, feedback and stars already help a lot. Thank you!

<p align="center">[![Donate with PayPal](https://img.shields.io/badge/Donate-PayPal-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://www.paypal.com/donate/?business=selementx12%40gmail.com&no_recurring=0&currency_code=USD)</p>

Ko-fi / GitHub Sponsors: coming soon / próximamente

More: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) · [docs/EXAMPLE_OUTPUT.md](docs/EXAMPLE_OUTPUT.md) (FAKE DATA) · [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md)

## License

MIT — Copyright (c) 2026 Anthony Atencio (Elementx Corporation).
