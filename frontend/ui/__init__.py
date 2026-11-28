"""UI package.

Intentionally free of eager imports: submodules import each other directly so
``frontend.ui.palette`` and friends never trigger a partially initialised
package cycle.
"""
