import pytest

from app.i18n import get_language, set_language


@pytest.fixture(autouse=True)
def stable_test_ui_language():
    previous = get_language()
    set_language("es")
    try:
        yield
    finally:
        set_language(previous)
