from app.ui_dialogs import UserSelectionDialog


class FakeListbox:
    def __init__(self, size):
        self._size = size
        self.selected = []
        self.active = None

    def size(self):
        return self._size

    def curselection(self):
        return tuple(self.selected)

    def selection_set(self, index):
        self.selected = [index]

    def activate(self, index):
        self.active = index


def test_user_selection_dialog_selects_first_user_if_available():
    dialog = object.__new__(UserSelectionDialog)
    dialog.listbox = FakeListbox(size=2)

    UserSelectionDialog._select_first_user_if_available(dialog)

    assert dialog.listbox.curselection() == (0,)
    assert dialog.listbox.active == 0


def test_user_selection_dialog_keeps_empty_list_without_selection():
    dialog = object.__new__(UserSelectionDialog)
    dialog.listbox = FakeListbox(size=0)

    UserSelectionDialog._select_first_user_if_available(dialog)

    assert dialog.listbox.curselection() == ()
