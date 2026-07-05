from io import BytesIO

import pytest
from PIL import Image

from app.services import arasaac_service
from app.services.arasaac_service import (
    MAX_IMAGE_RESPONSE_BYTES,
    ArasaacService,
    ArasaacServiceError,
)


class FakeResponse:
    def __init__(self, content: bytes, url: str = "https://static.arasaac.org/pictograms/1/1_300.png"):
        self.content = content
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url

    def read(self, size=-1):
        return self.content if size < 0 else self.content[:size]


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setattr(arasaac_service.config, "DATA_DIR", str(tmp_path))
    return ArasaacService()


@pytest.mark.parametrize(
    "url",
    [
        "http://static.arasaac.org/pictograms/1/1_300.png",
        "https://example.org/pictogram.png",
        "https://api.arasaac.org:444/pictogram.png",
    ],
)
def test_download_rejects_unapproved_urls(service, monkeypatch, url):
    def unexpected_urlopen(*args, **kwargs):
        raise AssertionError("urlopen must not be called for an unapproved URL")

    monkeypatch.setattr(arasaac_service.urllib.request, "urlopen", unexpected_urlopen)

    with pytest.raises(ArasaacServiceError, match="approved host") as exc_info:
        service._download_image(url)

    assert exc_info.value.kind == "url"


def test_download_rejects_redirect_to_unapproved_host(service, monkeypatch):
    response = FakeResponse(b"data", url="https://example.org/pictogram.png")
    monkeypatch.setattr(arasaac_service.urllib.request, "urlopen", lambda *args, **kwargs: response)

    with pytest.raises(ArasaacServiceError, match="approved host") as exc_info:
        service._download_image("https://static.arasaac.org/pictograms/1/1_300.png")

    assert exc_info.value.kind == "url"


def test_download_rejects_oversized_response(service, monkeypatch):
    response = FakeResponse(b"x" * (MAX_IMAGE_RESPONSE_BYTES + 1))
    monkeypatch.setattr(arasaac_service.urllib.request, "urlopen", lambda *args, **kwargs: response)

    with pytest.raises(ArasaacServiceError, match="exceeds") as exc_info:
        service._download_image("https://static.arasaac.org/pictograms/1/1_300.png")

    assert exc_info.value.kind == "payload"


def test_download_accepts_valid_png(service, monkeypatch):
    buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(buffer, format="PNG")
    response = FakeResponse(buffer.getvalue())
    monkeypatch.setattr(arasaac_service.urllib.request, "urlopen", lambda *args, **kwargs: response)

    image = service._download_image("https://static.arasaac.org/pictograms/1/1_300.png")

    assert image.mode == "RGBA"
    assert image.size == (2, 2)
