from __future__ import annotations

from tkinter import messagebox, simpledialog


class DialogService:
    """Thin wrapper around tkinter dialogs to keep UI code consistent."""

    def __init__(self):
        self._front_warning_open = False

    def info(self, title: str, message: str, *, parent=None) -> None:
        messagebox.showinfo(title, message, parent=parent)

    def warning(self, title: str, message: str, *, parent=None) -> None:
        messagebox.showwarning(title, message, parent=parent)

    def front_warning(self, title: str, message: str, *, parent=None) -> None:
        """Show one modal warning above its parent and restore focus afterwards."""
        if self._front_warning_open:
            return
        self._front_warning_open = True
        was_topmost = False
        try:
            if parent is not None:
                try:
                    was_topmost = bool(parent.attributes("-topmost"))
                except Exception:
                    was_topmost = False
                try:
                    parent.lift()
                    parent.attributes("-topmost", True)
                    parent.focus_force()
                    parent.update_idletasks()
                except Exception:
                    pass
            messagebox.showwarning(title, message, parent=parent)
        finally:
            if parent is not None:
                try:
                    parent.attributes("-topmost", was_topmost)
                    parent.lift()
                    parent.focus_force()
                except Exception:
                    pass
            self._front_warning_open = False

    def error(self, title: str, message: str, *, parent=None) -> None:
        messagebox.showerror(title, message, parent=parent)

    def confirm_yes_no(self, title: str, message: str, *, parent=None) -> bool:
        return bool(messagebox.askyesno(title, message, parent=parent))

    def confirm_yes_no_cancel(self, title: str, message: str, *, parent=None):
        return messagebox.askyesnocancel(title, message, parent=parent)

    def ask_string(self, title: str, prompt: str, *, parent=None, initialvalue: str | None = None):
        return simpledialog.askstring(title, prompt, parent=parent, initialvalue=initialvalue)
