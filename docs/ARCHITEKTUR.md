# tilebert – Architektur-Übersicht (Nachschlagewerk)

Stand: Version 0.20.28, Abschnitt 0 und Split-Pane-Ausbau 0.21.8 (Dateigrößen 2026-10-16; einzelne Zeilennummern stammen aus 0.19.114 und driften). Zeilennummern = Anhaltspunkt;
bei Zweifel `grep -n`. Pfade relativ zu `/home/dietpi/projekte/loxohnepanel`. Kürzel: `W` = `config/app/bin/webvisu.py`,
`P` = `config/app/webfrontend/html/panel.html`, `C` = `.../config.html`.

## 0. Umbau auf Module: Zielbild und Regeln (ab 0.21.8)

Plan mit Begründungen: `docs/plans/2026-12-01-umbau-module-sip-android.md`. Dieser Abschnitt ist die
verbindliche Kurzfassung; die Zeilennummern weiter unten gelten für den Stand vor dem Umbau.

**Server (`config/app/bin/`), Stand nach Schritt 1.5:**
```
webvisu.py     Start: Logging, Middleware, main() (Routen eintragen, Dienste starten)
app.py         App: Zustand und die Methoden, die direkt daran hängen (Werte, Profile, Symbole, Alarme, Befehl)
gemeinsam.py   Konstanten und reine Helfer
konfig.py      Pfade an EINER Stelle; Laden und Speichern der Dateien
pruefen.py     Prüfen vor dem Speichern (_sanitize_*), über gemeinsam und konfig
miniserver.py  Verbindung, Token, Struktur, Stream, gesicherte Befehle
mszeit.py      Zeitbasis des Miniservers (_MS_OFF, _IRC_BASE): Zustand NUR dort, Leser nutzen mszeit._X
verteilung.py  Takt, Rendern und Senden je Verbindung, Drosseln, Push
zugang.py      Passwortschutz, Admin-Sitzungen, CGI-Token, Herkunftsprüfung
bausteine/     je Familie: Kachel (@kachel), Detail (@detail), Typ-Helfer fn(app, ...)
seiten/        tabs (Tabs, Widgets, Blöcke), ansicht (Rendern), zentral, modus (Nacht/Sonne)
dienste/       statistik, front, audio, kamera (CamHub, MJPEG), geraete (adb/Agent/Kiosk; darf fehlen)
routen/        HTTP-Handler je Thema und ws (WebSocket), dünn (URLs und Antworten bleiben gleich)
```
Themen-Funktionen haben die Form `fn(app, ...)` (früher App-Methoden). Ausnahmen in `App`: `start`,
`command`, `render` (gleicher Name an anderen Objekten) und die Rückrufe `_on_value`, `_on_weather`,
`_on_token_refreshed`.

**Importregeln:** Kein Modul importiert `webvisu` (läuft als `__main__`). Blattmodule (`gemeinsam`,
`konfig`, `mszeit`, `zugang`, `pruefen`, Bibliotheken) per `from x import name`. Themenmodule
untereinander nur als Modul (`import dienste.geraete`, Aufruf `dienste.geraete.device_list(app)`):
zirkelfest, weil der Name erst beim Aufruf gesucht wird. `App` in Typangaben über `TYPE_CHECKING`.
Zustand über `app`; Modul-Zustand (`global`) nur im eigenen Modul und von außen nur zur Laufzeit
lesen (`mszeit._MS_OFF`), nie per `from`-Import (sonst veraltete Kopie). Keine Mixins: Typ-Helfer sind Funktionen
mit `app` als erstem Parameter. Pfade zu LoxBerry/Docker/adb nur in `konfig.py` bzw. `dienste/geraete`
(Voraussetzung für den Server in der Android-App).

**Frontend:** klassische Skripte mit gemeinsamem globalem Scope, keine ES-Module (Shelly-WebView), kein
Build-Schritt. Quelle in `webfrontend/html/<seite>/*.css|*.js`; die Seite bindet sie per Zeile
`<!--#teil <seite>/<datei>-->` ein, der Server setzt sie beim Laden ein (`konfig.seite_bauen`) und liefert
weiter EINE Datei aus (byte-gleich, ein Request, ETag über das Ganze; Cache und Build-Kennung über
`seite_stand`, also auch bei Änderung nur eines Teils). Der Testproxy (`tools/proxy/lpproxy.mjs`) setzt
die Teile genauso ein. Prüfungen lesen Seiten nur über `pageFiles()`/`pageText()` in
`qa/quickcheck/lib.mjs`, Server-Quellen über `pyFiles()`.

**Je Schritt:** ein Commit, mechanisch verschieben (Skript), nicht gleichzeitig umschreiben.
Vorher `qa/golden/run.sh save`, danach `qa/golden/run.sh check` (0 Abweichungen außer Simulator-Drift
„Wartung in X h“) und `qa/quickcheck/qc.sh pre`. Der Golden-Master deckt 4 Profile, alle Ansichten,
Detailseiten mit Parametern, die Startnachrichten und den Aufbau der GET-Schnittstellen ab.

## 1. Gesamtbild

```
Browser/Kiosk (P) <--WebSocket /ws + HTTP--> webvisu.py (aiohttp, Port 8099 im Container, 8098 am Host, einstellbar)
Config-Browser (C) <--HTTP /api/*-----------> webvisu.py <--WS/HTTP--> Loxone Miniserver (loxone_ws.py, loxone-api)
                                                        <--WS 7091--> Audioserver (audioserver*.py)
                                                        <-- iCal / Open-Meteo (front_info.py)
Android-Panel: TbView/Kiosk.java (WebView) lädt P; Server installiert APK per adb.
```

### LoxBerry-Plugin (Repo-Wurzel)
| Datei | Zweck |
|---|---|
| `plugin.cfg` | NAME/FOLDER=`loxpanelfav` (nie ändern!), VERSION, AUTOUPDATE (RELEASECFG auf GitHub `main`), ARCH, REBOOT=false |
| `release.cfg`, `prerelease.cfg` | VERSION + ARCHIVEURL (GitHub-Release-ZIP) + INFOURL; stabiler bzw. Prerelease-Kanal; muss bei jedem Release hoch (SemVer rein numerisch) |
| `preroot.sh` | root, vor Install: Docker nachinstallieren, Container stoppen, Config+Backups nach `/tmp` sichern, `bin/version.json` (Commit/Zeit) stempeln |
| `postroot.sh` | root, nach Install: Config/Backups zurückspielen, Container per `loxpanel-ctl.sh start` (als `loxberry`) |
| `preupgrade.sh`/`postupgrade.sh` | No-ops (Logik liegt in pre/postroot) |
| `daemon/daemon` | Boot: `loxpanel-ctl.sh check` |
| `cron/cron.05min` | alle 5 min `loxpanel-ctl.sh check` (Neustart, wenn Container unerwartet weg; bewusst gestoppt bleibt aus) |
| `bin/loxpanel-ctl.sh` | start/stop/restart/check/portcheck/backup/restore; Host-Port aus `loxpanelfav.cfg` (`LOXPANEL_PORT`, per `--env-file`, weil sudo die Umgebung verwirft); Start nur, wenn der Port frei ist, sonst Grund in `loxpanelfav_portbelegt.cfg`; `REPLACELBP*`-Platzhalter werden beim Install ersetzt |
| `config/docker-compose.yml` | Service `loxpanelfav`, `build: ./app`, Port `${LOXPANEL_PORT:-8098}:8099`, Volume `REPLACELBPDATADIR/config:/app/config`, Healthcheck `/api/version` |
| `webfrontend/htmlauth/index.cgi` | Perl-LoxBerry-Seite: Status, Miniserver übernehmen, Panel einrichten (Android/Shelly), Backups/Log; spricht den Container per `.cgi_token` an (W:10924) |
| `sudoers/`, `uninstall/` | sudo-Rechte für docker, Aufräumen |
| `icons/icon.svg`, `design-system/` | Plugin-Icon bzw. Design-Tokens/Komponenten-Doku (nicht Laufzeit) |

### Docker (`config/app/`)
- `Dockerfile:1-49`: python:3.12-slim, `requirements.txt` (loxone-api/aiohttp/cryptography), `adb` aus apt, `COPY . .`, `ENV LOXPANEL_PORT=8099`, `CMD python bin/webvisu.py`.
- Persistenz nur `/app/config` (Volume): `loxpanel.cfg`, `panels.json`, `theme.json`, `devinfo.json`, `scene_light.json`, `pushlog.json`, `diag.log*`, `sounds/`, `bg/`, `adb/` (adbkey + Fully-APKs), `.cgi_token`.
- Mitgeliefert: `android/LoxPanel-Launcher.apk` + `.version` (versionCode), `agent/` (Linux-Panel-Agent), `deploy/` (kiosk.sh, systemd), `tools/` (Diagnose-Skripte, nicht im Image: `.dockerignore`; nicht im Plugin-ZIP: `.gitattributes`).
- Testserver: Docker `lpdev` Port 8099 mit eingebundenem Quellcode (siehe CLAUDE.md).

### Android-Launcher / TbView (`android/panel-launcher/`, Java ohne Gradle)
- `build.sh` (aapt/javac/r8/apksigner/zipalign) → schreibt `config/app/android/LoxPanel-Launcher.apk`; `launcher.keystore` nie ersetzen; bei Änderungen `versionCode`/`versionName` im `AndroidManifest.xml` (aktuell 19 / 5.14).
- `src/de/loxpanel/launcher/`: `Main.java` (Moduswahl tbview|fully), `Kiosk.java` (810 Z., WebView + JS-Brücke, Näherung/Licht/Helligkeit; `@JavascriptInterface` ab Z.487), `Fully.java`, `Home.java`/`StockHome.java` (HOME-Launcher-Altbestand).
- JS-Brücke `window.TbView` (Kiosk.java:487-550): `turnScreenOn/Off`, `isScreenOn`, `getDeviceId`, `setDisplayOff`, `setSaver`, `setDisplayBrightness(%)`→bool, `setAutoBrightness(on,min,max)`, `setProximityWake`, `getProximity`, `getLightLevel`, `getDeviceInfo`, `reload`. App→Panel: `window.lpHost._ev('prox'|'light'|'screen', wert)`.
- Details/Gerätetests: `docs/TBVIEW.md`. Panel-Seite: `lpHost` (P:4141), `applySensors` (P:5913), `applyNight` (P:5875).

## 2. Server `config/app/bin/webvisu.py` (11 391 Z.)

### Nachbarmodule
| Datei | Inhalt |
|---|---|
| `loxone_ws.py` (328) | `LoxoneWS` (:103): Binär-WS zum Miniserver (Value-/Text-/Weather-States, Keepalive), `describe_close`, `format_uuid` |
| `loxone_weather.py` (470) | Wetter aus Miniserver-Wetterserver (Kennung 7) → gleiche Form wie `front_info.fetch_weather`; `build` (:234), `sun_times` (:136) |
| `front_info.py` (852) | Kalender (iCal, RRULE/EXDATE, `fetch_events` :535) + Open-Meteo (`fetch_weather` :625), `load_front` (:766) |
| `adapters.py` (132) | `LightControllerV2Adapter`, `JalousieAdapter` (alt, `W:184-185`: `LIGHT`, `JAL`) |
| `audioserver.py` (125) | `LoxoneAudioServerBackend` (Befehle, WS 7091), `make_backend` (:115) |
| `audioserver_auth.py` (93) | Gen-2-Anmeldung (RSA/AES-JWT) |
| `audioserver_events.py` (435) | `AudioEventClient` (:41): Now-Playing/Favoriten per Push |
| `bausteine/` (13 Familien) | Kachel-Funktionen je Bausteinfamilie, Registry `kachel_fuer(t)` (`@kachel`, `@kachel_wenn`, Rang = alte Reihenfolge); Regeln im Docstring von `bausteine/__init__.py` |
| `theme_colors.py` (442) | `derive(grundfarbe)` (:276) WCAG-Theme aus einer Farbe, `DESIGN_PRESETS/KEYS`, `clean_design` (:389), `design_vars` (:411) |

### Konstanten/Hilfen (Auswahl)
`APP_VERSION` (:79), Pfade `_CFGDIR/PANELS_FILE/CFG_FILE` (:86-91), `_atomic_write` (:153), `VALID_TABS` (:188), `DEVICE_MODELS` (:195),
`_is_tab/_FREE_TAB/_MULTI_TAB` (:449-472; Tab-IDs `favoriten|zentral|raeume|kategorien|free:x|raeume:x|room:<uuid>|cat:<uuid>`),
`STAT_*` (:488-506, Statistik), `MS_*` (:512-520, Retry/Offline), `SAVER_SIZES` (:660), `GRID_SIZES` (:683), `SAVER_WIDE_SIZES` (:693),
`THEME_UI_KEYS` (:907), `BIG_TYPES` (:607), `AMBIENT_*` (:897), `NEULADEN_STUNDE=3` (:896), `_ADMIN_*` (:10893).

### Klasse `App` (:1595-8835, ~7 200 Z.) – Zuständigkeiten
| Bereich | Methoden (Zeile) |
|---|---|
| Init/Zustand | `__init__` (1484: controls/rooms/cats/states, `conn_*`-Dicts je WebSocket, `_last_sent`, Caches), `housekeeping` (1751), `drop_conn` (1667) |
| Miniserver-Verbindung | `start` (1912), `reconnect` (1941), `_connect_ws` (1994), `_renew_token` (2010), `_ms_http/_ms_jdev` (2029/2048), `stream_task` (8049), `_apply_structure/_adopt_structure/_refresh_structure` (1795/1887/1899), `ms_ok` (8207) |
| Werte-Eingang | `_on_value` (7920), `_on_weather` (8000), `push_record/push_uuid` (7980/7990), `_state/_text/_json_state` (2086-2095) |
| Befehle | `command` (7823), `_secured_command` (7893) – Whitelist `_UUID_CMD_RE/_CMD_OK_RE` (:10118) |
| Profil/Theme | `resolve_profile` (2671), `_theme_vars` (2591), `_resolve_ids` (2564), `_panel_export` (4045), `_sanitize_panels` (4119), `_sanitize_theme_ui` (4617), `_sanitize_devices` (4560), `_write_panels/_write_theme/_write_devices` (4401/4688/4539) |
| Tabs/Layouts/Widgets | `_tab_seed` (3026), `_tab_layout` (3076), `_tab_meta` (3340), `_widgets_data` (2959), `_folder_item` (3010), `saver_data` (2753), `status_data/status_chip` (2923/2810) |
| Ansichten (Server rendert Blöcke!) | `render` (7673) → `_view_tab` (5641) / `_view_group` (5653) / `_view_control` (6200) → `_view_control_body` (6609-7672, ~60 Bausteintypen, `if t == "…"`-Kette) / `_view_sources` (5686) / `_view_links` (7696); Kachel: `_control_item` (5066/5082-5566) |
| Hilfsansichten | Raumregler `_irc*` (2187-2380), Audio `_audio_view/_audio_favs` (6145/2393), Wecker `_alarm_*` (4820-4945), Zentral `_central_view/_central_do` (6399/6458), Lichtszenen `_scene_light*` (6489-6575), Anlagenschema `_view_scheme` (6103) |
| Statistik/Charts | `_stat_load/_stat2_load` (4731/4762), `_stat_blocks/chart_blocks/_stat_spark` (5849/5903/5941) |
| Push-Zyklus | `broadcaster` (8442) → `_broadcast_tick` (8234) → `_push_conn` (8312) pro Panel, `_send_or_drop/_send_all` (8137/8171) |
| Nachtmodus | `_night_now` (3471), `_sun_minutes` (3444), `panel_night` (3380), `panel_sensors` (3393), `night_control_options` (3408), `_opmode_active` (3430) |
| Display/Geräte | `panel_dpms` (3371), `panel_reload` (3495), `device_list` (3515), `display_drivers/_drive_display` (3576/3597), `device_detect` (4416), `effective_scale` (4528), `switch_mode` (3983), `kiosk_restart` (3838), `device_brightness` (3796), `device_touch_sound` (3768), `device_adblog` (3912), `launcher_version` (3889), `fully_install/_fully_apk` (3736/3687), `_nightly_restarts` (8221) |
| Front (Wetter/Kalender) | `front_task` (8575), `_front_payload/_front_wetter/_front_nur_wetter/_front_keep` (8455-8517), `_loxone_weather` (8028) |
| Audio | `audio_events_task` (7706), `_audio_client_for` (7768), `_audio_backend_for` (7803), `prime_favs` (2437), `fetch_cover` (4798) |
| Sicherheitsalarm | `sec_alarm_wanted/msg/alarms_active` (2899-2920) |

Sonstige Klassen: `CamHub` (:10393) – teilt EINE Kameraverbindung pro URL auf alle Betrachter (`subscribe/unsubscribe`, `_run`, `_frames`).

### HTTP-Routen (`main()` W:11097+, Registrierung 11106-11181)
Admin = per Passwort geschützt, wenn gesetzt (`_needs_admin` W:10952; Präfixliste W:10894). `security_mw` (W:10987) prüft Fremd-Origin bei POST/WS.
| Pfad | Handler (Zeile) | Zweck |
|---|---|---|
| `/` | `index` 8695 | Panel (`panel.html`) |
| `/config`, `/settings` | `config_index` 8748, `settings_index` 8869 | Konfig-Seite (`settings.html` = Stub/Redirect) |
| `/i18n.js`, `/fonts/{n}`, `/appicon/{s}.png`, `/manifest.webmanifest` | 8752, 10299, 10061, 10073 | Assets |
| `/install-agent.sh` | 8873 | Linux-Agent-Installer |
| `/api/version`, `/api/update` | 8730, 8711 | laufender Stand, neuere Version in release.cfg? |
| `/api/meta` | 8757 | Räume/Kategorien/Controls/Profile/Theme/Gerätemodelle/Designvorlagen für C |
| `POST /api/panels`, `/api/theme` | 8821, 8846 | Profile bzw. globale Darstellung speichern (+ `{t:'reload'}` an alle Panels) |
| `GET /api/settings`, `/api/msstatus`, `/api/types`, `/api/msio` | 8882, 8959, 8977, 9656 | Einstellungsstand, MS-Status, Typ-Diagnose, MS-Ein-/Ausgang lesen |
| `POST /api/settings/{miniserver,cmdwatch,diag,intercom,night,audiometa,calendar,weather}` | 9008, 9050, 9077, 9182, 9125, 9152, 9384, 9348 | je ein Block in `loxpanel.cfg` |
| `/api/settings/diag/{download,clear}`, `/api/settings/intercom/sound[/delete]`, `GET /api/sound` | 9099, 9110, 9261, 9316, 9334 | Diagnose-Log, Klingelton |
| `/api/agent/announce`, `/api/agent/command` | 9478, 9517 | Linux-Panel-Agent |
| `/api/devices` GET/POST | 9601, 9567 | Geräteliste (Betriebsmodus-Zuordnung, Modell, Skalierung) |
| `/api/device/{switch,name,rename,delete,adblog}` | 9608, 9634, 9678, 9739, 9764 | Geräteaktionen |
| `/api/panel/bg`, `/bg/{pid}` | 9689, 9730 | Dashboard-Hintergrundbild |
| `/api/kiosk/{restart,fully,fully/source,fully/upload,brightness,touchsound}` | 9778-9841 | adb-/Fully-Aktionen |
| `/api/panel/launcher[/version]` | 10203, 10196 | Launcher per adb installieren/prüfen |
| `/api/display` | 9886 | Display an/aus (Loxone nutzbar, nicht Admin) |
| `/api/mode[/{mode}]` | 9545 | Betriebsmodus von Loxone → Profil je Gerät umschalten (`switch`) |
| `/api/reload`, `/api/goto`, `/api/notify` | 9936, 9946, 9967 | Panel neu laden / Seite öffnen / Hinweis (aus Loxone) |
| `/api/testtone`, `/api/testring` | 9990, 10010 | Ton-/Klingeltest |
| `/api/meta` `rev`, `/api/panels`, `/api/theme` | `routen/konfig.py` `konf_rev` | Stand von Panels und Design (ohne Geräte). Speichern mit veraltetem `rev` → 409 `konflikt`, ohne `rev` wie früher; im Browser nur über `konfPost()` |
| `/api/tablayout` | 9749 | wirksame Tab-Belegung für Editor-Vorschau |
| `/icon`, `/loxlib`, `/api/loxicons`, `/cover`, `/mjpeg` | 10325, 10346, 10340, 10380, 10539 | Icons (Miniserver-Proxy), Loxone-Bibliothek, Albumcover, Kamera-MJPEG (`?id=&fps=`) |
| `/ws` | `ws_handler` 10625 | Panel-WebSocket |
| `/api/admin/{status,login,logout,password}` | 11011-11043 | Passwortschutz (Hash in `loxpanel.cfg` `admin`) |

### WebSocket-Protokoll (JSON, Feld `t`)
Verbindung: `/ws?panel=<profilId>&device=<Name>&uid=<DEVICE_UID>&kiosk=tbview|fully` (W:10625). Beim Connect schickt der Server der Reihe nach:
`theme`, `view`(Startroute), `front` (falls geladen), `saver`, `ms`, `cmdwatch`, `diag`, `clock`, ggf. `ring`/`secalarm`.

Server → Panel:
| `t` | Felder | Handler im Panel |
|---|---|---|
| `theme` | `vars{--css}`, `tabs[]`, `tabMeta`, `title`, `lang`, `fill`, `split`, `phone`, `scale`, `wake`, `lite`, `dpmsOff`, `reloadHours`, `reloadAt`, `night{dim,wake,on}`, `sensors{prox,auto,min,max,nightCam,darkNight}`, `screensaverCam`, `camCrop`, `motion`, `contrast`, `sceneLight`, `iconAnim`, `saver{items,exit,…}`, `ambBg`, `ambClock`, `bgImg`, `agent`, `missing` | P:4343 |
| `view` | `route`, `title`, `layout:'cells'\|'scheme'`/`items[]`/`blocks[]`, … | P:4420ff |
| `front` | `weather`, `events`, `calName`, ggf. `part:'weather'` (nur Wetter) | P:4390 |
| `saver` | Live-Daten der Dashboard-Belegung | `renderSaverGrid` |
| `night` | `on` | `setNight` P:5884 |
| `ring` | `id,on,sound,soundUrl` | Klingel: wake + nav auf Türstation |
| `alarm` | `id,on` | Wecker |
| `secalarm` | Sicherheitsalarm-Vollbild (`secAlarm` P:2438) |
| `notify` | `text,level,secs` | `showNotify` |
| `goto` | `route` | wake + nav |
| `display` | `on` | `screenOn/Off` |
| `reload` / `switch{panel}` | Seite neu laden / Profil live wechseln |
| `scale`, `camcrop`, `clock{now,tz,utcoff,build}`, `pong{at,…}` | Skalierung, Kamera-Ausschnitt, Serverzeit (`build` ≠ → Reload) |
| `ms{ok,since}`, `cmdwatch{on}`, `diag{on}`, `cmdack{id,ok}`, `cmdresult{ok}` | Status/Monitoring |
| `setdevice{name}` / `forget` | Gerät benannt / in Config gelöscht |
| `testtone` | Ton testen |

Panel → Server (`ws_handler`, Schleife W:10744ff): `nav{route}`, `cmd{uuid,cmd[,pin][,id]}` (serielle Queue je Panel), `ping{at}`, `devinfo{info}`, `clog{msg}`, `idle`.
Routen (`route`): `{view:'tab',tab}`, `{view:'group',…}`, `{view:'control',id[,range,chart,entry]}`, `{view:'sources',id}`, `{view:'links',id}`.

### Konfigurationsdateien (`config/`-Volume)
- **loxpanel.cfg** (JSON, `_load_cfg` W:143 / `_write_cfg` W:182): `miniserver{host,user,pass,port,verify_tls,msno}`, `intercom{<uuid|cam_x>:{url,user,pass,sound,…}}`, `audio{host,port}`, `audiometa{off[] (abgeschaltete Hosts), addr{<serverUUID>:"host[:port]"} (eigene Audioserver-Adresse, Vorrang vor der Loxone-Adresse), retry_interval, response_timeout,…}`, `night{source,control,from,to}` (control: `<uuid>` oder `opmode:<Id>`), `calendar{sources[],holiday_url,name,colors,sv_events,lat,lon,days,fore_days,weather_ms,…}`, `cmdwatch{on}`, `diag{on}`, `fully{url}`, `admin{hash}`. (Beispieldatei enthält tote Blöcke `loxone/mqtt/web/lms`.) Umgebung: `LOXPANEL_MS_HOST/USER/PASS/PORT/VERIFY_TLS`, `LOXPANEL_PORT`.
- **panels.json**: `panels{<id>:Profil}` + `devices{<Gerät>:{auto,modes{Modus→Profil},display,model,fully,nrestart,scale}}`.
  Profil: `title`, `tabs[≤4]`, `rooms[]`, `cats[]`, `roomCats`, `hide[]`, `favorites[]`, `alarmPop{uuid:bool}`, `alarmTone`, `tileOrder{scope:[uuid]}`, `saver{items[],exit[]}` (Dashboard), `layouts{tab:{…}}`, `tabIcons`, `tiles{uuid:{iconColor,textColor,bg,border,font,bold,italic,icon,big,chart,chartStyle}}`, `states{active,good,warn,crit}`, `ui{…}`.
- **theme.json**: `states`, `categories{uuid:farbe}`, `ui` (nur `THEME_UI_KEYS`: iconSize, nameSize, subSize, saverFcSize, tileShadow, font, fontNum, textColor, baseColor, design, bold, lang, alarmsEnabled, motion, contrast, sceneLight, dblTapOff, iconAnim, bigValues). Fehlt die Datei → `theme.example.json`.
- Weitere: `devinfo.json` (uid→Name/Steckbrief), `scene_light.json` (gelernte Lichtszenen), `pushlog.json`, `diag.log`.

### Profil-UI-Schlüssel `ui.*` (Sanitizing: `_sanitize_panels` W:4119, ui-Teil ab ~4194; global `_sanitize_theme_ui` W:4617)
Nur im Profil (nicht global): `cols`(2|3), `rows`(2|3), `fill`, `split`(false), `phone`, `grid`(2), `nudgeX`(±40), `dpmsOff`(0-3600 s), `reloadHours`(0-168), `nightDim`(0-90 %), `nightWake`(0-300 s),
`prox`(open|off; Standard wake wird nicht gespeichert), `autoBright`(false), `brightMin/Max`(1-100), `nightCam`(false), `darkNight`(true), `player`, `ambBg`(light|temp|image), `ambClock`(light|temp).
Profil-Override ODER global: `iconSize/nameSize/subSize/saverFcSize` (8-80, saverFc ≤32), `tileShadow`, `font`, `fontNum`, `textColor`, `baseColor`, `design`, `bold`, `lang`, `motion`(off|mid|full), `contrast`, `sceneLight`, `iconAnim`, `bigValues`.
Konvention: nur Abweichung vom Standard speichern (Standard-Werte werden verworfen).
Auflösung: `ui = {**theme.ui, **profil.ui}` in `resolve_profile` (W:2671), `panel_night/dpms/sensors/reload`. `lang` kommt NUR aus theme.

### Gerätemodelle, Erkennung
- `DEVICE_MODELS` (W:195): `shelly-x2`, `shelly-x1`, `nspro86`, `nspro120`, `sm41-android`, `sm41-debian`, `sm55`, `tablet`, `ipad`, `phone`, `other`; Felder `label, os(android|linux|browser), scale(off|auto), panes, wake, shelly, tips`.
- Erkennung: Panel schickt `devinfo` (P `deviceInfo` :4177: UA, Bildschirm, Fully-/TbView-Steckbrief) → `device_detect` (W:4416) / `guess_device_model` (W:351) / `device_auto_name` (W:383); uid→Name in `devinfo.json`. UID: `tb-<ANDROID_ID>`, `fk-…`, sonst `lp-<random>` (P:4163).
- Typ in Geräteliste: `agent` > `tbview` > `fully` > `browser` (`device_list` W:3515); `caps` (kioskrestart/fullyinstall/brightness/reboot) nur Android.

### Geräte-Einstellungen `devices[name].prefs` (Etappe 1 von 4, 0.20.x)
Fehlender Schlüssel = Standard. Felder: `sound{ring,alarm,wake,notify,touch}` (bool), `nightDim` (0–100, 0 = aus, fehlt = Panel), `prox`, `autoBright` (bool), `brightMin`/`brightMax` (1–100), `dpmsOff` (s), `panel` (am Gerät gewählt). Whitelist `_clean_prefs`, in `_sanitize_devices`; Typ-Vorgaben `DEVICE_MODELS[..]["defaults"]` (Handy/PC), sonst `BASE_SOUND`. Auflösung `App.effective_prefs`: Gerät → Typ-Vorgabe (nur wo definiert, damit Handy/PC nie abdunkeln) → Panel (`ui`) → Global → fest; Herkunft `standard|geändert`. `theme`-Nachricht trägt die wirksamen Werte (`prefs{sound,chg,caps}`, `night.dim`, `sensors`, `dpmsOff`), live per `{t:'prefs'}` (`prefs_push`). API `GET/POST /api/device/prefs` (admin; POST = Teiländerung, `null` = Standard, `reset:true`). `POST /api/devices` ohne `prefs`-Feld lässt vorhandene prefs stehen. Sensor-Fähigkeiten: TbViewer `getDeviceInfo` (prox, light) → `devinfo.info.tbview` → `device_caps`. Panel: `sndOn(k)` an Klingel/Wecker/Alarm/Hinweis, Handy-UA-Fallback; Auto-Helligkeit nur mit `lpHost.light`. Tests: `audit/scripts/prefs-test.py`, `prefs-panel.mjs`.

### Einstellungen am Gerät (Etappe 4, 0.20.x)
Overlay im Panel (`panel.html`, Block „Einstellungen am Geraet“: `dsOpen/dsClose/dsMain/dsSet`, CSS `.ds*`), eine Seite ohne Navigation: Panel wählen, Töne, Nachts abdunkeln, Präsenzerkennung, Helligkeit Auto/Fest; Zeilen nur mit passender Fähigkeit (`caps`), „Standard“/„geändert“ + ↺, Alarm aus mit Warnung, schließt nach 60 s ohne Bedienung (`DS_IDLE_MS`). Öffnen: 5×Tippen (≥5, je <500 ms; alle Geräte außer Handy und außer TbViewer, dort nativ), Zahnrad im Panelkopf (`ui.devBtn`, je Panel in Config → Aussehen → „Am Gerät“, Standard aus; `theme.devBtn`), TbViewer: Knopf „Einstellungen“ auf der Infoseite → `lpHost._ev('settings')`. Panelwechsel wird erst beim Schließen gespeichert (Server lädt das Panel neu). Texte DE/EN im Panel: Tabelle `DS_EN` (Panel lädt kein `i18n.js`; Sprache = `LANG` aus dem Profil).
**Server-Zugang ohne Admin-Anmeldung** (`security_mw`, `DEV_SELF_PATHS`): Jede WebSocket-Verbindung bekommt ein Zufalls-Token (`conn_info[ws]["tok"]`, im `theme` als `devTok`, nur auf der eigenen Verbindung). Mit Kopf `X-Device-Token` sind nur `/api/device/prefs` und `/api/device/unlock` ohne Admin nutzbar, ausschließlich für das Gerät dieser Verbindung (anderes `device` → 403, ungültiges Token → 401, Gerät ohne Namen → 400); alles andere bleibt Admin (401). Ist ein Config-Passwort gesetzt, muss das Panel zuerst `POST /api/device/unlock {password}` aufrufen (gleiche Prüfung `_pw_ok` wie die Admin-Anmeldung, im Thread): falsch → 401 nach 1 s, ab dem 5. Fehlversuch je IP+Gerät Sperre 60 s (verdoppelt bis 16 min, 429); Freigabe gilt je Token (`_DEV_UNLOCK`, 5 min gleitend, endet mit der Verbindung oder `{lock:true}`). Die Antwort von `GET/POST /api/device/prefs` enthält im Gerätemodus zusätzlich `panels[{id,title}]` und `current`. Die Seite entsteht aus `caps/std/effective` und ist für den späteren Einrichtungs-Assistenten am Gerät und die Quellenwahl (`prefs.sources`, bereits im Datenmodell und in der API) um weitere Abschnitte in `dsMain()` erweiterbar. Tests: `audit/scripts/geraet-overlay.mjs` (Browser, gemockt), Sicherheitsprüfung per aiohttp-Skript gegen lpdev (Token, 403/401/429).

### Töne: Quelle (Baustein) → Ziel (Gerät)
Eine zentrale Funktion `App.event_targets(kind, uuid)` (`ring|wake|alarm|notify`) liefert die Panels (ws), die ein Ereignis bekommen; Regel je Art in `App._wants(kind, dev, prof, uuid)`. Reihenfolge: Geräte-Override `devices[name].prefs.sources{ring,alarm,wake}` (Liste von Baustein-UUIDs, `null`/fehlt = zentrale Regel, `[]` = keine; nur Datenmodell/API, keine UI; `_clean_prefs`/`_merge_prefs`, `POST /api/device/prefs`) → zentrale Regel. Browser ohne `?device=`: Alarm und Klingel immer, Wecker an alle (wie bisher).
- **Klingel:** `intercom[uuid].ringTargets` in `loxpanel.cfg` = `"walls"` (Standard, Schlüssel fehlt) | `[Gerätename]`. „Wandgerät“ = Typ nicht in `_PERSONAL_MODELS` (phone, other). Speichern: `POST /api/settings/intercom` (Namen gegen bekannte Geräte geprüft), Lesen: `intercoms[].ringTargets`. Bei Umbenennen/Löschen eines Geräts zieht `_ring_targets_rename` die Namen nach. „Aus“-Flanke geht an alle Verbundenen. Test-Klingel (`/api/testring`) und Wiederverbinden nutzen dieselbe Regel.
- **Wecker:** nur Geräte, deren Panel eine Kachel des Weckers zeigt (`_panel_has_tile`, Quelle wie das Rendering: `_tab_layout` aller Tabs inkl. Raum-/Kategorie-Kacheln, `hide`); `ui.alarmsEnabled` bleibt Hauptschalter. Gilt für Ton, Aufwecken und Sprung. „Aus“ geht an alle. Ohne Ziel: Log-Zeile.
- **Alarm/Rauchmelder:** `theme.ui.alarmOff` = Liste abgeschalteter Bausteine (nur Abgeschaltete gespeichert, neue automatisch aktiv; `THEME_UI_KEYS`, `_sanitize_theme_ui`); Ziel = alle Geräte, außer Panel-Ausnahme `alarmPop[uuid]===false`. Vollbild unabhängig vom Ton (Panel: `sndOn('alarm')` nur für den Ton). Reconnect: `sec_alarm_wanted(prof, uuid, dev)`.
- **Anzeige:** `GET /api/devices` liefert je Gerät `reach {ring:[Namen], wake:[Namen], alarm:n}` (`device_reach`, Trockenlauf). config.html: Türstation „Klingelt an“ (`icRingHTML`), Karte „Alarmbausteine“ (`alRender`, System → Loxone, speichert über die globale Speicherleiste), `apCardHTML` = Ausnahmen, Geräte-Detail `gdReach`. Tests: `audit/scripts/targets-test.py`, `quellen-ui.mjs`.
- **Shelly nach APK-Update:** `api_panel_launcher` ist der einzige Weg, der die TbViewer-APK installiert. Ist es ein Shelly (Typ oder Launcher war schon Startbildschirm), folgt nach jeder Installation `pm enable …/.Home`, `cmd package set-home-activity`, `am force-stop` und Neustart der App.

### Nachtmodus
Quelle (`_night_now`, `_night_source`): `night.source` = `loxone` (`night.control` = `opmode:<Id>` oder Baustein-`active`) | `sun` (Sonnenzeiten: Miniserver-globalStates vor Wetterdienst, sonst `NIGHT_FROM/TO`) | `clock` (`night.from`/`night.to` als HH:MM, auch über Mitternacht, `_clock_night`; from==to = nie). Ohne `source` (Altbestand): `control` gesetzt -> loxone, sonst sun. Konfig: System → Alle Panels → Nachtmodus; Panel-Optionen im Panel-Reiter „Display & Nacht“ (`data-sub=display`). Wechsel → `{t:'night'}` im `_broadcast_tick` (W:8299). Stärke je Panel im `theme` (`night{dim,wake}`), Panel dunkelt per Overlay/Fensterhelligkeit (P:5858-5900). Zusätzlich Panel-lokal: `darkNight` (Lichtstufe), `nightCam` (Kamera nur bei Präsenz). **Präsenzerkennung** (`ui.prox`, Panel `presence()`): TbViewer fasst Annäherung „nah“ und Lichtstufen-Änderung (≥ 1 Stufe, max. 1/2 s, nur nachts) zu einem Präsenz-Ereignis zusammen, das wie Berührung aufhellt (`nightWake`) und die Nacht-Kamera live schaltet; **das Dashboard ist immer Startpunkt, Präsenz schließt es nie (`open` entfällt, Altwert = `wake`)**; Tag/Nacht nie aus dem Lichtsensor. Handys (Gerätetyp `phone` im `theme`-Feld `devModel`, sonst Handy-UA außer TbViewer; `phoneDev()`) dunkeln nachts nie ab und kennen kein Leerlauf-Aus, die Nacht-Kamera läuft dort normal (greift nur mit TbViewer-Annäherungssensor).

### Wetter / Kalender
`front_task` (W:8575) holt alle `FRONT_INTERVAL`=900 s Kalender+Open-Meteo (`front_info.load_front`), Wetter bevorzugt vom Miniserver (`_loxone_weather` W:8028, Push via `_on_weather`); Ausgabe `{t:'front'}`; Cache `_front`, Delta-Push nur Wetter (W:8287). Lat/Lon notfalls vom Miniserver (`ms_lat/ms_lon`, W:8591).

### Auslieferung der Oberfläche (ab 0.20.27)
`_web_file` (W:9706): Dateien je Stand (mtime/Größe) einmal gelesen und mit gzip vorkomprimiert (`_WEB_CACHE`, Komprimieren im Thread). Panel: `Cache-Control: no-cache, must-revalidate` + ETag (je Kodierung eigener Validator) → bei unverändertem Stand nur `304`; Admin-Seiten (`/config`, `/settings`) bleiben `no-store`, nur komprimiert. Live-Nachrichten werden einmal serialisiert und an alle Panels verteilt (`_memo_json`, `_send_or_drop(raw=)`).

### Kameras / MJPEG
Config: `loxpanel.cfg intercom`. `mjpeg_handler` (W:10539) → `CamHub` (W:10393), `?fps=` begrenzt je Betrachter (Widget `WIDGET_CAM_FPS`=5; Türstations-Widget bekommt `&fps` ebenfalls, Klingel-Vollansicht ungebremst). Einzelbild-Modus `?single=1` (LITE-Panels, `camFetch`): Antwort trägt `X-Seq`; mit `&after=<Seq>` wartet der Server bis `SINGLE_WAIT_S`=1,5 s auf ein neues Bild, sonst `204` (Panel behält das Bild, kein doppeltes Dekodieren). `camera_list` (W:2943), `cam_crops` (W:2890), `_cam_reconnect_h` (W:3133). Panel: `camStream` (P:5290) mit Reconnect-Intervall, `camNightGate/camNightOpen` (P:5366/5373) Nachtsperre.

### adb / Kiosk
`_adb` (W:10158) mit `HOME=config/adb`. `api_panel_launcher` (W:10203): connect → get-state → dumpsys-Version → `install -r` APK → appops (`GET_USAGE_STATS`, `WRITE_SETTINGS`) → Fully ermitteln/Home setzen → URL eintragen. Weitere: `kiosk_restart`, `device_brightness`, `device_touch_sound`, `device_adblog`, `fully_install`, `_nightly_restarts` (3:05, Android+Fully, `nrestart`). Display-Treiber ohne adb: `DISPLAY_DRIVERS` {fully:2323, wallpanel:2971} (W:191).

### Update-Mechanismus
LoxBerry-Auto-Update liest `release.cfg` (GitHub `main`); bei neuerer VERSION lädt es das Release-ZIP (`ARCHIVEURL`; Prerelease-Kanal: `prerelease.cfg`), preroot/postroot sichern/restaurieren Config, `loxpanel-ctl.sh start` baut das Image neu. Rückfall (ab 0.21.8): vor dem Bau wird das laufende Image als `loxpanelfav:previous` markiert; antwortet die neue Version 120 s lang nicht auf `/api/version`, startet wieder die vorige, Zeitpunkt in `loxpanelfav_rueckfall.cfg`. `/api/update` (W:8711) vergleicht `APP_VERSION` mit `release.cfg` (5 min Cache) nur für den Hinweis in C. `/api/version` zeigt Version + Commit (`bin/version.json`). Panels laden bei geändertem `clock.build` (W:428, `_code_build` W:415) selbst neu.

## 3. Panel `panel.html` (6 031 Z., eine Datei, kein Build)

**Stand Umbau 2.2:** `panel.html` ist nur noch Kopf und Markup (78 Zeilen). CSS in `panel/01-grund.css` …
`06-bedienelemente.css`, `07-listen.css` (Reihenfolge = Kaskade), JavaScript in `panel/10-kern.js` (Symbole, Töne,
Befehlsmonitor), `11-oberflaeche.js` (Popups, Zoom, Pfad, Alarm, Einstellungen am Gerät), `12-detail.js`
(Detailseiten, Raumregler, Bedienelemente, Diagramme), `13-kacheln.js` (Rendern, Kacheln, Raster,
Anlagenschema), `14-verbindung.js` (Skalierung, Geräte-ID, Serverzeit, WebSocket), `15-dashboard.js`
(Schoner, Kalender/Wetter, Schnellstart, Widgets), `16-geraet.js` (Kamera, Wetter-Seite, Energiefluss,
Nachtmodus, Start `connect()`). Alle JS-Teile stehen im selben `<script>` (ein globaler Scope, Reihenfolge
zählt). Die Zeilennummern unten sind die alten (vor dem Aufteilen).

Aufbau: Zeile 1-21 Kopf/Manifest-Link · `<style>` 22-1976 · `<body>` 1978-2013 · `<script>` 2014-5983.
CSS-Abschnitte (Auswahl): Variablen/Bewegung 35-84, Screensaver-Raster 718, Wetter&Kalender-Ansicht 1045, Layout-Redesign/Tabs 1164, Status-Widget 1427, Alarm-Vollbild 1522, animierte Symbole 1586, Handy 1627, Detail-Listenzeilen 1708, Raumregler 1745, Handy quer `html.pls` 1878, Werte gross 1945.
Body: `#conn`, `#grid` (Hauptinhalt), `#scrollInd`, `#tabs`, `#saver` (Dashboard/Schoner: `#svGrid`,`#svBar`,`#svWx`,`#svTime`…), `#frontPage`.

### Zustände
- `ws`, `stack=[{view,tab…}]` (Navigationspfad, P:2072), `view` (zuletzt empfangene Server-Ansicht), `tabsCfg/tabMeta`, `booted`, `frontData`, `saverData/saverCfg`, `NIGHT`, `SENS`, `DISP`, `lpHost`, `DEVICE_ID/DEVICE_UID/PANEL_ID`.
- Navigation: `nav(route)` (2344: push + `send({t:'nav'})` + Zoom-Animation), `back()` (2473), `goTab` (2404), `crumb*` (2413-2432). Server rendert JEDE Ansicht; Panel malt nur: `onWsMessage` (P:4335) → `view.layout`: `scheme`→`renderScheme` (3921), `blocks`→`renderPanel`/`updatePanel` (3155/3329, Detailansicht), `cells`→`render`+`renderCells` (3814/3867, Tab-Raster), sonst `render` + `updateGrid` (3577, Patchen ohne Neuaufbau).

### Wichtigste Funktionen (Zeile)
| Bereich | Funktionen |
|---|---|
| Kommunikation | `send` 2274, `sendWatched`/`cmdAck` 2284/2293 (Befehls-Monitoring), `sendCmd` 2529, `connect` 4306, `wsCheck/wsRestart/linkBanner` 4272/4266/4297 |
| Tabs/Räume/Kategorien | `renderTabs` 3380, `applyPane` (Füllen + Skalierung), `scrollToCat` 3454; Kategorie-Filter/Reihenfolge serverseitig (`_view_tab`) |
| Kacheln | `tileHtml` 3675, `bindTile` 3735, `tileTone` 3521, `blindIcon/windowIcon` 3531/3564, `bigValHtml/fitBigVals` 3660/3665 |
| Detailansichten (Blöcke `b.k`) | `renderPanel` 3155 (Arten: head, hero, value, big, state, slider, dim, shade, scenes, row, status, chips/ist/setp/tline, cover/audiomid/favs, alarmlist/alarmedit, chart, eflow, kpis, log, video, web, more, dhead, title), Helfer `bindLive` 2573, `patchLive` 2678, `bindDhead` 2820, `bindRegler` 2853, `bindAlarmEdit` 2647, `paintChart` 2944, `sparkSvg` 3060 |
| Dashboard/Schoner | `showSaver/hideSaver` 5749/5767, `renderSaverGrid` 4825, `renderLayout` 4883, `svWidgetHTML` 4669 (Widgets clock, weather, calendar, intercom, tile, wxdetail, energy, chart, player, camera, status), `svLive/svPaintLive` 4745/4753, `tickClock` 4457, `ambientApply` 4515 (Farbverlauf) |
| Front (Wetter/Kalender) | `renderFront` 4607, `wxSheet` 5074, `renderFrontRich` 5505 |
| Popups/Sheets | `sheetFit/sheetSwipe/lpToast/closeSheets` 2303-2334, `openMenu` 2880, `askPin/doSecure` 2497/2526, `stSheet` 5151, `showNotify` 5779, `secAlarm` 2438 |
| Nachtmodus | `NIGHT` 5864, `applyNight` 5875, `setNight/nightEval` 5884/5885, `nightWake` 5895 |
| Display/dpms | `DISP` 5908, `kiosk()` 5910, `applySensors` 5913, `screenOff/On` 5927/5928, `armDpms` 5941, `applyDisplayCfg` 5950, `neuladenFaellig` 5965, `wake` 5977 |
| Host-Brücke | `lpHost` 4141 (Typ tbview→fully→browser; `on(ev,fn)`, `_ev`), `deviceInfo` 4177 |
| Kamera | `camStream` 5290, `camStop` 5317, `camsRefresh/Apply/Dark` 5326-5340, `camStills` 5352, `camNightGate/Update/Open` 5366-5373, `renderScreensaverCam` 5385 |
| Diagnose | `clog` 4247 (Puffer + `clogFlush` 4262, nur wenn `DIAG`), Server loggt `clog` bei Diagnose an |
| Zeit | `setServerClock/nowDate` 4199/4212 (Serverzeit statt Geräteuhr) |
| Skalierung | `scaleCfg/applyScale` 3997/4000 (`--ui-scale`, Rastergröße 480) |
| Icons/Audio | `ICONS` 2015, `LOX_ICONS/loadLoxIcons` 2747/2768, Weckton `toneOn/Off` 2214/2215, `playRingAudio` 2224 |

i18n: das Panel lädt `i18n.js` NICHT (nur Admin-UI `config.html`/`settings.html`, Sprachen de/en). Panel-Texte sind deutsch im Quelltext; `LANG` (aus `theme.lang`, W: `SUPPORTED_LANGS` de/en/fr/it/es/nl) steuert nur Datum/Uhr (`fmtCached` 4224). `data-i18n`-Attribute im Panel (P:5351, 5442, 5501) sind wirkungslos.

## 4. Config `config.html` (5 708 Z.)

**Stand Umbau 3:** `config.html` ist nur noch Kopf und Markup (404 Zeilen). CSS in `config/01-grund.css`
(Leiste, Hauptbereich, Karten, Dashboard-Editor, Übersicht, Gerätekatalog), `02-editor.css` (Raster-Editor),
`03-bedienung.css` (moderne Bedienung, Handy), `04-design.css` (Designsystem, Feinschliff P1), `05-harmonie.css`
(Harmonie E1/E2, Abnahme, Bedienmuster). JavaScript in `config/10-kern.js` (Helfer, Navigation, ?-Hilfe,
Startseite, Zugriffsschutz, Befehlspalette), `11-rubriken.js` (Rubriken/Reiter, Einstellungen, Design),
`12-raster.js` (Dashboard-Editor, Raster, Tabs, Sortieren, Dialog-Verlauf, Such- und Filterliste),
`13-editor.js` (Raster-Editor, Schnellstart, Kachel-Editor), `14-assistent.js` (Panel-Assistent u. a.),
`15-geraete.js` (Kalender, Panels, Betriebsmodus-Assistent, Geräte, Test-Ton, Gerät hinzufügen, Start).
Zeilennummern unten sind die alten.

Lädt `/i18n.js` (`T('…')`, `I18N.autoChrome`). Start: `load()` (C:2069) → `/api/meta` → `PANELS` (inkl. Pseudo-Profil `__global__` = theme.json) → `setRubric('overview')`.
Navigation: zentrale Tabelle `NAV` (C:2003) Rubrik → Reiter → Karten (Hash-Schlüssel `k`, interner Ort `at`, Karten mit `sel`/`kw` = alte Namen/`open`/`need`); sie speist Reiterleisten (`navBar` 2060, `PCONF_TABS`/`DEV_TABS`/`SYS_TABS()` 2557), Hash, Weiterleitung und Suche. Alte Sprungziele (`#settings`, `devices:newpanel`, `pconf:profile` …) über `NAV_OLD`/`NAV_PTAB_OLD` → `navNorm(r,sub,x,y)` (2432) → `navGo` (2453, Karte per `navCard` 2470: aufklappen, scrollen, markieren). `goTo(r,sub,…)` (2488) und `data-goto` gehen denselben Weg; jeder Reiterwechsel schreibt den Hash per `replaceState` (`navHashWrite` 2486, Deep Links).
Rubriken (Hash · intern, `setRubric` 2381):
- **Start** `#start` · `overview` (`renderOverview` 2196): Warnzeile nur bei Störung (Miniserver getrennt rot; Geräte > 1 h offline, Update grau), Einrichtung bis die Pflicht erledigt ist (Miniserver verbinden · Panel gestalten · Gerät verbinden · Gerätetyp festlegen; darunter Optional: Kalender, Passwort; bei 4/4 nur noch eine ausblendbare Zeile, `localStorage lp_cfg_setup_opt_hidden`), Karten Miniserver und Geräte. Panels stehen nur in der Seitenleiste (Tab-Zahl/Dashboard als Tooltip).
- **System** `#system:<reiter>` · `settings` + `global`: `loxone` (Miniserver, Wetter, Audioserver; Befehlskontrolle ausgeblendet, immer an), `calendar` (Kalender, Feiertage, Kalender-Anzeige), `cameras` (Türstationen, Weitere Kameras; alter Reiter `content` leitet weiter), `panels` = Alle Panels (intern Rubrik `global`, `renderGlobalEditor` 2693 in `#pconfHost`: Standard-Aussehen, Nachtmodus, Bedienung, Kategorie-Farben `renderCatColors` 2746 eingeklappt), `password` (Passwortschutz), `diagnose` (Server-Protokoll, Geräteprotokolle, Test-Ton, Bausteintypen).
- **Geräte** `#devices:<reiter>` · `devices`: `list` = Alle Geräte (Betriebsmodus eingeklappt, Agenten, Geräteliste), `add` = Gerät hinzufügen (Welches Gerät?, Formular, „Welche Geräte gehen?“ eingeklappt).
- **Panel** `#panel:<id>:<reiter>` · `pconf` (`renderEditor` 2797, Kopfzeile `#phead`: nur Name; Start-Adresse mit Kopieren und Öffnen im Reiter Einstellungen): `tabs` = Tabs & Dashboard (Standard beim Öffnen), `appearance` = Aussehen, `display` = Display & Nacht (Alarm-Vollbild eingeklappt), `settings` = Einstellungen (früher `profile`). Solange ein Panel offen ist, ist kein Rubrik-Knopf aktiv, sondern der Eintrag in der Seitenleiste.
Kopf: eine Zeile (Rubriken links, Suche rechts). Seitenleiste: Panel-Liste (scrollt), Panel hinzufügen, Fußzeile mit Sprache (eingeklappt als Kürzel DE/EN), Farbschema (Bunt/Hell/Dunkel, eingeklappt nur aktives Symbol), Spendenlink, Version/Update.
Suche/Palette: `Strg+K` (`openPalette` 2355, Einträge `palItems` 2331 aus `NAV`: je Reiter und je Karte, auch Panel-Karten, alte Namen als Stichworte), `Strg+S` speichert.

### Speichermodell
- Profile/Darstellung: Arbeitskopie `PANELS`; jede Änderung → `markDirty()` (3891) → Speicherleiste; `save()` (3965) POSTet `{panels}` an `/api/panels` und (falls `__global__`) `{ui,categories}` an `/api/theme`; Server schickt `reload` an alle Panels. Snapshot `snapSaved/changeList/panelChanges` (3895-3902, Texte in `CHG_UI`), Undo `snack/undoable` (3944/3954).
- System-/Geräte-Bereiche: eigene (versteckte) Speicherknöpfe, registriert in `SECTS` (C:2516: ms, wx, cw, ic, dev, am, cal, nt, dg). `root` nennt die Karten per id, ein Bereich kann mehrere Karten umfassen (ic = `#icCard,#camCard`, cal = `#calCard,#holCard,#calViewCard`, dev = `#dev_list`). `sectBind` (2528) markiert den Bereich per input/change (und Zeilen hinzufügen/entfernen) als `SECT_DIRTY`; `sectSaveAll` (2543) ruft nacheinander deren `onclick`. Fehler oder Rückgabe `false` (abgebrochen) lassen den Bereich ungespeichert. Gemeinsames „Speichern“ erledigt beides (`save` zuerst `sectSaveAll`).
- Neuladen: `loadSettings()` (4392) füllt alle Bereiche aus `/api/settings`, lässt aber Bereiche in `SECT_DIRTY` unangetastet (Sofort-Aktionen wie Klingelton hochladen, zeitversetztes Neuladen nach dem Speichern). Während `sectSaveAll` läuft (`SECT_SAVING`), merken sich die Aufrufe der Einzel-Speicherroutinen nur `SECT_RELOAD`; geladen wird einmal am Ende. Sonst würde der Neuaufbau nach dem ersten Bereich die noch ungespeicherten Felder der folgenden überschreiben.
- Generische Bindung: `bindAppearance` (2204) – `input[data-ui]` (Zahl), `[data-uitext]`, `[data-uichk]` (+`data-def="1"` = Standard an), `select[data-uisel]`; leer/Standard ⇒ Schlüssel wird gelöscht.

### Tab-/Dashboard-Editor
`renderTabEditor` (3022), Bibliothek `tbLibHTML/tbBindLib` (3090/3145), Seitenleiste `tbSideHTML/tbBindSide` (3158/3255), Drag `tbBindDrag` (3330), Raster-Logik `gridSizes/gridDef/gridMin/gridReflow` (2616-2641), `tbPlace/tbFree/tbRows` (2700-2720), `tbCommit` (2748), Laden/Vorbelegen `tbLoad` (2740, `/api/tablayout`), Tab-Eigenschaften `renderTabProps` (2944), Dashboard-Eigenschaften `renderDashProps` (2843; Statusleiste, Hintergrund, Ausstiege), Dashboard-Raster `SV_W` (2586) / `svGrid` (2642). Typen-Liste `TB_TYPES` (2652: free, room, cat, zentral…). Kachel-Editor: `renderTileEditor` (3600), Symbolwahl `renderIconPick/paintLoxone/paintLoxlib` (3678-3742).

### Geräteseite
`renderDeviceList/deviceRow/devRow` (4571/4474/4836), `pollDevices` (4815, alle paar s `/api/devices`), `deviceAction` (4649: `/api/device/*`, `/api/kiosk/*`, `/api/panel/launcher`), `devExtraHTML` (4508), `renderDevices` (4990), Zuordnung Modus→Profil (`readDevFromDom` 4972, `/api/devices` POST), Anzeige/Treiber `displayRow` (4959).

### Assistenten
- Panel-Assistent `pw*` (`pwOpen` 3774 … `pwNext` 3895; Flow `PW_FLOW` start/groesse/tabs/dashboard/design/name/geraet).
- Modus-Zuordnung `mz*` (4696-4799; `MZ_FLOW` geraete/modi/zuordnung/fertig).
- „Gerät hinzufügen“ `np*` (5125ff), `genKioskUrl/genPanelCmd` (5101/5111).
- Weitere System-Karten: Kameras `renderCams` (4219), Kalender `renderCals` (4296), Diagnose `dgLoad` (4384), Admin-Passwort `renderAdminCard` (1971).

## 5. Querschnitt

### Beispiel nightDim (Profil-Einstellung → Panel)
1. C: Eingabe `data-ui="nightDim"` (C:2468) → `bindAppearance` (C:2206) setzt `PANELS[cur].ui.nightDim` → `markDirty`.
2. `save()` → `POST /api/panels` → `_sanitize_panels` klemmt 0-90 (W:4210) → `_write_panels` (W:4401) → `panels.json`; `{t:'reload'}` an alle Panels.
3. Panel lädt, `ws_handler` (W:10625): `resolve_profile` → `panel_night(pid)` (W:3380) merged `theme.ui` + `profil.ui` → in `theme`-Nachricht `night:{dim,wake,on}` (W:10673).
4. P: `onWsMessage` `theme` (P:4372) setzt `NIGHT.dim/wake`, `setNight(on)` → `nightEval` → `applyNight` (P:5875): TbView `setDisplayBrightness(100-dim)` oder schwarzes Overlay `#nightdim`.
5. Tag/Nacht-Wechsel später nur als `{t:'night',on}` aus `_broadcast_tick`; Auslöser stammt aus `loxpanel.cfg night.control` (C: Sektion `nt` → `/api/settings/night`).

### Beispiel sensors (prox, autoBright, brightMin/Max, nightCam, darkNight)
C: Karte „Display & Nacht → Sensoren“ (C:2476-2488, `data-ui`/`data-uisel`/`data-uichk`) → `ui.*` in `panels.json` (Sanitizing W:4212-4221) → `panel_sensors` (W:3393) → `theme.sensors` (W:10674) → P `applySensors` (P:5913): `SENS`-Zustand, `nightEval()`, bei TbView `setProximityWake(…)`, `setAutoBrightness(auto,min,max)`. Rückrichtung: App → `lpHost._ev('prox'|'light'|'screen')` → Handler P:5910-5912 (`nightWake`, `wake`, `camNightOpen`, `camsDark`).

### Wo man bei einer NEUEN Profil-Einstellung überall anfassen muss
1. C: Feld in `renderEditor` + Bindung (`bindAppearance` oder eigener Handler) + ggf. `CHG_UI` (Änderungsliste).
2. W: `_sanitize_panels` (und `_sanitize_theme_ui` + `THEME_UI_KEYS`, falls global möglich), `resolve_profile`/`panel_*`, `theme`-Nachricht in `ws_handler`, ggf. `_panel_export` (:4045, Key-Liste ~4056!).
3. P: `onWsMessage` `theme`-Zweig auswerten.

### Fallstricke
- **P: const/let-Reihenfolge (TDZ):** `NIGHT` (5864), `SENS` (5912), `DISP` (5908), `lpHost` (4141) stehen weit unten/mittig; Top-Level-Code, der sie nutzt, muss danach laufen. Deshalb stehen `setInterval`, `showSaver()`, `resetIdle()`, `connect()` ganz am Ende (P:5966-5970). `lpHost` ist `const` → für die App `window.lpHost=lpHost` (P:4149).
- **Widget-Größenlisten in drei Stellen:** `SAVER_SIZES`/`GRID_SIZES`/`SAVER_WIDE_SIZES` (W:660-695) ↔ `SV_W` (C:2586), `SIZES2` (C:2610), `DASH_WIDE` (C:2615). Neue Widgettypen/Größen immer in beiden Dateien ergänzen (Server verwirft unbekannte Größen in `_widget_entry` W:724). `BIG_TYPES` ebenfalls doppelt (W:607 ↔ C:3580).
- **Neuer Widgettyp** zusätzlich: `SAVER_UUID_TYPES` (W:674), `_widgets_data/saver_data` (W:2959/2753), `svWidgetHTML` (P:4669), ggf. `renderLayout`.
- **Server rendert Blöcke:** Neuer Bausteintyp = Kachel in `bausteine/<familie>.py` + Detail in `_view_control_body` (W:6609ff; wandert in Phase 1.1 nach `bausteine/`) + ggf. Block-Art in `renderPanel` (P:3155); neue Block-Art braucht auch `updatePanel`/`patchLive`-Pfad (sonst kein Live-Update).
- **Sanitizing:** Alles, was nicht im Sanitizer steht, wird still verworfen (`_panels_verworfen` W:4314 meldet nur einen Teil). Standardwerte werden nicht gespeichert.
- **Reload-Kaskade:** Speichern in C → `reload` an ALLE Panels. `clock.build` (Code-Stempel) lässt Panels nach Server-Update ebenfalls neu laden.
- **Versionsstellen beim Release (CLAUDE.md):** `plugin.cfg` VERSION, `release.cfg`/`prerelease.cfg` VERSION, `APP_VERSION` (W:79), Changelog-Eintrag oben in `README.md`; `python3 -m py_compile config/app/bin/webvisu.py`; Launcher-Änderung: `AndroidManifest.xml` versionCode/Name + neu bauen (`.version`-Datei). Nicht ändern: `NAME/FOLDER` in `plugin.cfg`.
- **Umlaute:** Kommentare ohne Umlaute, UI-Texte mit Umlauten über `T('…')`; Schlüssel der Übersetzung = deutscher Text (`i18n.js`), ändert man den Text, geht die en-Übersetzung verloren.
- **Zeilenverweise in `docs/TBVIEW.md`** (~4127, ~4146, ~4271, ~5803) sind veraltet; richtig: siehe Tabellen oben.
- **Lokal testen:** nie auf 8097 (echte Anlage) schalten/speichern; Testserver `lpdev` auf 8099.
