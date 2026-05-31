"""
ui/dashboard.py
================
Re-exports the WorkspaceStack for use as the main application dashboard.
Kept as a thin module so external tooling can import from a stable path.
"""
from ui.workspace import WorkspaceStack as AppDashboard

__all__ = ["AppDashboard"]
