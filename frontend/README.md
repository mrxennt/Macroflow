# MACROFLOW – Frontend

Desktop-Oberfläche für MACROFLOW: Workflows aus Aktionsblöcken zusammenstellen, prüfen,
starten und als JSON speichern.

- Python 3.12+
- PySide6 / Qt Widgets
- QSS-Theme (Graphite, Dark Mode, dezenter Stahlblau-Akzent)

## Installation

```bash
python -m venv .venv
# Windows
.venv\Scripts\python -m pip install -r frontend/requirements-dev.txt
# Linux / macOS
.venv/bin/python -m pip install -r frontend/requirements-dev.txt
```

## Start

Aus dem Repository-Wurzelverzeichnis:

```bash
python -m frontend
```

Unter Windows alternativ ohne Konsolenfenster:

```bash
.venv\Scripts\pythonw -m frontend
```

## Oberfläche

| Bereich | Inhalt |
| --- | --- |
| Kopfzeile | Workflow-Name, Speicherstatus, Statusanzeige, `Start` / `Stopp` / `Speichern` / `Laden` / `Neu` |
| Linke Sidebar | Aktionsblöcke `Wait`, `Launch App`, `Notify`, `Open URL` – Klick fügt die Aktion dem Workflow hinzu |
| Editor (Mitte) | vertikale Kette der Aktionen mit Verbindungslinien, Verschieben (↑/↓), Entfernen (✕), Auswahl per Klick |
| Rechte Sidebar | Parameter der ausgewählten Aktion inkl. Inline-Validierung; ohne Auswahl: Workflow-Name, Übersicht (Anzahl, Wartezeit, Workflow-ID, Backend) |
| Fußzeile | Statusanzeige, aktueller Schritt, Laufzeit, Backend-Status |
| Toasts | Erfolgs-, Warnungs- und Fehlermeldungen, automatisch ausblendend |

Tastenkürzel: `Strg+N` neu, `Strg+O` laden, `Strg+S` speichern, `Strg+Shift+S` speichern unter,
`Strg+R` starten, `Strg+.` stoppen.

Nicht gespeicherte Änderungen werden beim Schließen, beim Laden und beim Anlegen eines neuen
Workflows abgefragt (Speichern / Verwerfen / Abbrechen). Fenstergröße und Splitter-Position
liegen in `QSettings` (`MACROFLOW/MACROFLOW`).

## Aktionen

| Block | `config`-Felder | Validierung |
| --- | --- | --- |
| `wait` | `seconds` (Float, 0,05–3600) | Bereich |
| `launch_app` | `command` (Pfad, Pflicht), `args` (Text) | Pfad nicht leer |
| `notify` | `title` (Text, Standard `MACROFLOW`), `message` (Pflicht) | Nachricht nicht leer |
| `open_url` | `url` (Pflicht) | `http://` oder `https://`, Host vorhanden |

Die Oberfläche führt nichts selbst aus: Kommandos, Benachrichtigungen und URLs werden
ausschließlich als Daten an das Backend übergeben.

## Architektur

```
frontend/
├── app.py                     Bootstrap: QApplication, Theme, Adapter, Fenster
├── __main__.py                `python -m frontend`
├── core/
│   ├── models.py              ActionType/Action/Workflow, Parameterspezifikation, Validierung (Qt-frei)
│   ├── serialization.py       Dokumentformat, atomares Laden/Speichern (Qt-frei)
│   └── execution.py           WorkflowRunner: Reihenfolge, Abbruch, Ereignisse (Qt-frei)
├── adapters/
│   ├── protocol.py            ActionBackend-/WorkflowRepository-Protokolle + Fehlertypen
│   ├── resolver.py            findet optionale Backend-Fabrik `engine.api.create_backend()`
│   └── workflow_adapter.py    WorkflowAdapter: load/save/validate/run/stop (AGENTS.md-Vertrag)
├── ui/
│   ├── main_window.py         Layout, Zustandsmaschine, Persistenz, Laufsteuerung
│   ├── theme.py               Fusion-Palette + QSS
│   ├── palette.py             Farbtokens
│   ├── icons.py               zur Laufzeit gezeichnete Vektorglyphen (keine Bilddateien)
│   ├── util.py                Formatierung (Dauer, Dateinamen)
│   ├── worker.py              QThread-Brücke zu `WorkflowAdapter.run_workflow`
│   ├── panels/                library.py, canvas.py, properties.py
│   └── widgets/               header.py, action_card.py, toast.py, common.py
├── resources/styles/macroflow.qss
└── tests/                     pytest (Logik, Adapter, Headless-Qt-Smoke)
```

Abhängigkeitsrichtung: `ui → adapters → core`. `core` kennt weder Qt noch Backend;
`adapters` bindet das Backend ausschließlich über die dokumentierte Fabrik ein.

### Nebenläufigkeit

`WorkflowAdapter.run_workflow` blockiert und läuft deshalb in einem `QThread`
(`ui/worker.py`). Der Runner meldet unveränderliche `ExecutionEvent`-Objekte per Qt-Signal an
den GUI-Thread, der frei bleibt; Status, Fortschritt und Toasts werden live aktualisiert.
`Stopp` ruft `WorkflowAdapter.stop_workflow()` auf, das ein `threading.Event` setzt. Das
Backend muss dieses Flag während langer Aktionen beobachten.

## Backend-Schnittstelle

`engine/` und `storage/` liegen außerhalb dieses Verzeichnisses. Solange sie fehlen, lädt das
Frontend ohne Fehler, zeigt aber „Backend: nicht verbunden“ und verweigert den Start mit einer
klaren Meldung – es gibt bewusst keine Ersatz- oder Fake-Ausführung.

Der `WorkflowAdapter` bildet die in `AGENTS.md` geforderten Operationen ab:
`load_workflow`, `save_workflow`, `validate_workflow`, `run_workflow`, `stop_workflow`.
Details und der Vertrag für `engine/`: [`docs/BACKEND_INTERFACE.md`](docs/BACKEND_INTERFACE.md).

## Dokumentformat

Ein Workflow entspricht dem Backend-Vertrag aus `AGENTS.md`:

```json
{
  "id": "wf-1a2b3c4d5e",
  "name": "Deploy",
  "steps": [
    {
      "id": "step-3f8c1d0a",
      "type": "wait",
      "config": { "seconds": 1.5 }
    },
    {
      "id": "step-a1b2c3d4",
      "type": "open_url",
      "config": { "url": "https://example.com" }
    }
  ]
}
```

Regeln beim Laden: `steps` muss eine Liste sein, jeder Schritt braucht einen bekannten `type`
und optional ein `config`-Objekt; unbekannte Typen und fehlerhaftes JSON werden mit einer
verständlichen Meldung abgelehnt. Fehlende `id`-Felder werden erzeugt, unbekannte
`config`-Schlüssel verworfen, fehlende Parameter mit dem Standardwert ergänzt, unbekannte
Top-Level-Schlüssel ignoriert. Geschrieben wird atomar (temporäre Datei + `os.replace`),
gelesen UTF-8 (BOM toleriert). Intern heißen die `steps` `Action`, das JSON bleibt unverändert.

## Tests

```bash
python -m pytest frontend/tests
```

- `test_models.py`, `test_serialization.py`, `test_execution.py`, `test_adapter.py` – reine
  Logik ohne GUI (Modell, Dokumentformat, Ablaufsteuerung, Adapter inkl. Abbruch)
- `test_qt_smoke.py` – baut das Fenster headless (`QT_QPA_PLATFORM=offscreen`), fügt Aktionen
  hinzu/entfernt sie, prüft Validierungs- und Laufpfade mit Stub-Backend. Ohne installiertes
  PySide6 wird die Datei übersprungen.

## Plattformen

Entwickelt und geprüft unter Windows (Qt 6.12 / Python 3.12). Es werden ausschließlich
plattformneutrale Qt-APIs verwendet; Datei-Dialoge, Pfade (`pathlib`) und Tastenkürzel
(`Strg`) funktionieren unter Linux ebenso. Unterschiedliche Fensterdekorationen und
Schriftarten werden über die QSS-Fallbacks (`Segoe UI`, `Inter`, `Noto Sans`, `DejaVu Sans`)
abgefangen.
