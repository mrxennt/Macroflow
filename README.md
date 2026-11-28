# MACROFLOW

Desktop-Tool zum Zusammenstellen und Ausführen von Workflows aus Aktionsblöcken
(warten, Programm starten, benachrichtigen, URL öffnen).

## Struktur

| Verzeichnis | Inhalt |
| --- | --- |
| `frontend/` | PySide6-Desktop-Oberfläche (Qt Widgets, QSS-Theme) |
| `engine/` | Ausführung der Aktionen (Backend) |
| `storage/` | Persistenz der Workflows |
| `tests/` | projektweite Tests |

## Frontend

```bash
python -m venv .venv
.venv/bin/python -m pip install -r frontend/requirements-dev.txt
python -m frontend
```

Details zu Oberfläche, Architektur und Dokumentformat: [`frontend/README.md`](frontend/README.md).
Die Backend-Schnittstelle ist in [`frontend/docs/BACKEND_INTERFACE.md`](frontend/docs/BACKEND_INTERFACE.md)
beschrieben.
