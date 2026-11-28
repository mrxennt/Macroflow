"""Application bootstrap for the MACROFLOW desktop frontend."""

from __future__ import annotations

import sys

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from frontend import __version__
from frontend.adapters.protocol import FilesystemWorkflowRepository
from frontend.adapters.workflow_adapter import WorkflowAdapter
from frontend.ui.icons import make_app_icon
from frontend.ui.main_window import MainWindow
from frontend.ui.theme import apply_theme

__all__ = ["build_application", "main"]


def build_application(argv: list[str] | None = None) -> QApplication:
    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(argv or sys.argv[:1])
    app.setApplicationName("MACROFLOW")
    app.setApplicationDisplayName("MACROFLOW")
    app.setOrganizationName("MACROFLOW")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(make_app_icon())
    apply_theme(app)
    return app


def main(argv: list[str] | None = None) -> int:
    app = build_application(argv)
    adapter = WorkflowAdapter.autodetect(FilesystemWorkflowRepository())
    settings = QSettings("MACROFLOW", "MACROFLOW")
    window = MainWindow(adapter=adapter, settings=settings)
    window.show()
    return app.exec()
