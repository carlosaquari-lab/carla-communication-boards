from app.services import dialog_service as dialog_service_module
from app.services.dialog_service import DialogService


class FakeParent:
    def __init__(self):
        self.calls = []
        self.topmost = False

    def attributes(self, name, value=None):
        assert name == "-topmost"
        if value is None:
            return self.topmost
        self.topmost = bool(value)
        self.calls.append(("topmost", self.topmost))

    def lift(self):
        self.calls.append(("lift",))

    def focus_force(self):
        self.calls.append(("focus",))

    def update_idletasks(self):
        self.calls.append(("update",))


def test_front_warning_is_parented_raised_and_restores_focus(monkeypatch):
    parent = FakeParent()
    shown = []
    monkeypatch.setattr(
        dialog_service_module.messagebox,
        "showwarning",
        lambda title, message, parent=None: shown.append((title, message, parent)),
    )

    DialogService().front_warning("Hotspots", "Cannot overlap", parent=parent)

    assert shown == [("Hotspots", "Cannot overlap", parent)]
    assert ("topmost", True) in parent.calls
    assert parent.calls[-2:] == [("lift",), ("focus",)]
    assert parent.topmost is False


def test_front_warning_does_not_open_duplicate(monkeypatch):
    service = DialogService()
    service._front_warning_open = True
    shown = []
    monkeypatch.setattr(
        dialog_service_module.messagebox,
        "showwarning",
        lambda *args, **kwargs: shown.append((args, kwargs)),
    )

    service.front_warning("Hotspots", "Cannot overlap", parent=FakeParent())

    assert shown == []
