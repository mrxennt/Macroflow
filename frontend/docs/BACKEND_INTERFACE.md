# Backend-Schnittstelle (engine / storage)

Das Frontend besitzt keine Ausführungslogik. Es orchestriert die Reihenfolge der Aktionen,
zeigt Fortschritt an und speichert Dokumente. Alles, was tatsächlich auf dem System passiert
(Prozesse starten, Benachrichtigungen senden, URLs öffnen, warten), gehört in `engine/`.

> Es existiert zum Zeitpunkt dieses Commits **keine** Implementierung in `engine/` oder
> `storage/`. Das Frontend erfindet bewusst keine Ersatz-Ausführung: ohne Backend bleibt der
> Start gesperrt und die Fußzeile zeigt „Backend: nicht verbunden“.

## 1. Zwei Ebenen

```
MainWindow ──► WorkflowAdapter (frontend/adapters/workflow_adapter.py)
                    │  load_workflow / save_workflow / validate_workflow
                    │  run_workflow / stop_workflow
                    ├──► WorkflowRepository   (Datei/Storage)
                    └──► ActionBackend        (engine, eine Aktion)
```

- **`WorkflowAdapter`** ist der einzige Ansprechpartner der Oberfläche. Die Methodennamen
  entsprechen dem Vertrag aus `AGENTS.md`.
- **`ActionBackend`** ist die feine Schnittstelle zu `engine/`: eine Methode pro Aktion.
  Die Reihenfolge, Abbruchprüfung und Ereignisse liegen im Frontend-Runner; das Backend führt
  nur den Seiteneffekt aus. Damit gibt es genau eine Ausführungslogik im Projekt.

## 2. Backend registrieren

`frontend/adapters/resolver.py` importiert beim Start optional `engine.api` und ruft
`create_backend()` auf:

```python
# engine/api.py  (vom Engine-Team bereitzustellen)
from engine.runner import EngineBackend


def create_backend() -> EngineBackend:
    """Einmal pro Prozess; das Ergebnis muss ActionBackend erfüllen."""
    return EngineBackend()
```

Fehlt das Modul, startet die Oberfläche trotzdem – nur ohne Ausführungsmöglichkeit. Der
Grund steht im Tooltip des Backend-Status, nicht in einem stillen `except`.

`ActionBackend` ist ein strukturelles Protokoll (keine Vererbung nötig):

```python
class ActionBackend(Protocol):
    @property
    def backend_name(self) -> str: ...

    def execute(
        self,
        action: Action,
        cancel: threading.Event,
        log: Callable[[str], None],
    ) -> None: ...
```

`Action` ist `frontend.core.models.Action` mit `id`, `type` (`ActionType`) und `params`.
`params` enthält genau die `config`-Schlüssel aus dem Dokument:

| `type` | `params` |
| --- | --- |
| `wait` | `{"seconds": float}` |
| `launch_app` | `{"command": str, "args": str}` |
| `notify` | `{"title": str, "message": str}` |
| `open_url` | `{"url": str}` |

## 3. Vertrag von `execute`

1. **Ein Aufruf pro Aktion.** Das Frontend ruft `execute` sequenziell auf und wartet, bis der
   Aufruf zurückkehrt. Eigene Threads sind nicht nötig.
2. **Keine Mutation des Snapshots.** `action` ist eine Kopie; Änderungen daran erreichen die
   Oberfläche nicht.
3. **Abbruch beobachten.** `cancel` ist ein `threading.Event`, das der GUI-Thread über
   `WorkflowAdapter.stop_workflow()` setzt. Lange Arbeit muss es pollen und zügig
   zurückkehren – normal oder mit `ExecutionCancelled`. Das Frontend prüft zusätzlich
   zwischen zwei Aktionen.
4. **Fortschritt melden.** `log("…")` erzeugt eine Statuszeile in der Fußzeile (kurz,
   einzeilig).
5. **Fehler typisiert werfen.**
   - `ActionExecutionError("…")` – fachlicher Fehler, wird als Toast gezeigt, Lauf bricht ab.
   - `BackendUnavailableError("…")` – Backend nicht einsatzbereit.
   - Jede andere Exception wird als „Unerwarteter Fehler“ gemeldet und bricht ebenfalls ab.
6. **Threading.** `execute` läuft nicht im GUI-Thread. Qt-Widgets dürfen nicht berührt werden
   (Signale sind erlaubt).
7. **Keine Shell-Interpretation durch das Frontend.** `launch_app.command` wird als Pfad
   übergeben; das Backend entscheidet, wie es ihn startet. Das Frontend ruft weder
   `subprocess` noch `os.system` auf.

## 4. Ablauf

```
GUI-Thread                          Worker-Thread (QThread)
──────────                          ───────────────────────
Start ──► Snapshot + validate_workflow()
          WorkflowWorker.start() ─► adapter.run_workflow()
                                    ├─ ACTION_STARTED  ──┐
                                    ├─ backend.execute() │  Qt-Signal (queued)
                                    ├─ ACTION_FINISHED ──┤
                                    └─ …                 │
◄── Status, Karten-Markierung, Toasts ───────────────────┘
Stopp ──► adapter.stop_workflow() ─► cancel.set()
                                     Backend kehrt zurück
                                     RUN_CANCELLED / RunSummary
```

Ereignisse (`frontend/core/execution.py`): `RUN_STARTED`, `ACTION_STARTED`,
`ACTION_FINISHED`, `ACTION_FAILED`, `RUN_CANCELLED`, `RUN_FINISHED`, `LOG`.

`validate_workflow` prüft lokal (Pflichtfelder, Wertebereiche, URL-Schema), damit die
Oberfläche auch ohne Backend sinnvolle Rückmeldung gibt. Sobald `engine/` eine eigene
Validierung anbietet, kann sie im Adapter ergänzt werden.

## 5. Speicherung

Das Frontend speichert über `FilesystemWorkflowRepository` im dokumentierten JSON-Format
(`{"id", "name", "steps": [{"id", "type", "config"}]}`). Wenn `storage/` die Persistenz
übernehmen soll, genügt:

```python
class WorkflowRepository(Protocol):
    def load(self, path: str | Path) -> Workflow: ...
    def save(self, path: str | Path, workflow: Workflow) -> None: ...
```

Die Oberfläche arbeitet mit Dateipfaden (Speichern/Laden-Dialoge). Ein Storage-Backend, das
Workflows über eine `workflow_id` adressiert, kann diese ID intern auf Pfade abbilden; die
öffentliche `WorkflowAdapter`-API bleibt dabei unverändert. `frontend.core.serialization`
liefert dafür `workflow_to_dict` / `workflow_from_dict`. Fehler müssen als
`WorkflowFormatError` mit deutscher, nutzerlesbarer Meldung geworfen werden.

## 6. Testen ohne Backend

`WorkflowRunner` und `WorkflowAdapter` nehmen beliebige Stub-Backends entgegen; siehe
`frontend/tests/test_execution.py` und `frontend/tests/test_adapter.py`:

```python
from frontend.adapters.protocol import BackendInfo
from frontend.adapters.workflow_adapter import WorkflowAdapter
from frontend.core.models import ActionType, Workflow

adapter = WorkflowAdapter(backend=my_backend, backend_info=BackendInfo(True, "engine", ""), repository=repo)
summary = adapter.run_workflow(workflow, on_event=print)
assert summary.ok
```
