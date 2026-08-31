from email.message import Message
from io import BytesIO
import threading
from types import SimpleNamespace
import sys
import urllib.request
from urllib.response import addinfourl

import pytest
from PIL import Image

from app.audio import AudioManager
from app.services import arasaac_service


@pytest.fixture
def sapi(monkeypatch):
    calls = []
    voice = SimpleNamespace(
        GetVoices=lambda: SimpleNamespace(Count=0),
        Speak=lambda text, flags: calls.append((text, flags)),
        WaitUntilDone=lambda timeout: True,
    )
    monkeypatch.setitem(sys.modules, "comtypes", SimpleNamespace(
        CoInitialize=lambda: calls.append("init"),
        CoUninitialize=lambda: calls.append("uninit"),
    ))
    monkeypatch.setitem(sys.modules, "comtypes.client", SimpleNamespace(
        CreateObject=lambda *args, **kwargs: voice,
    ))
    monkeypatch.setattr("app.audio.platform.system", lambda: "Windows")
    monkeypatch.setattr("app.audio.subprocess.Popen", lambda *a, **k: pytest.fail("TTS must not spawn a process"))
    manager = AudioManager.__new__(AudioManager)
    manager._lock = threading.RLock()
    manager._tts_generation = 0
    return manager, voice, calls


@pytest.mark.parametrize("text", [
    "Hola, mamá", "English speech", "' ; Write-Output marker; #",
    "’); Write-Output marker; #", "‘ $(Get-Process) ` \" \n segunda línea",
    '<speak><voice required="Name=other">texto</voice></speak>',
])
def test_sapi_user_text_is_literal_data(sapi, text):
    manager, voice, calls = sapi
    assert manager._run_sapi_tts(text, 0)
    assert calls == ["init", (text, 17), "uninit"]


def test_sapi_stop_purges_pending_speech(sapi):
    manager, voice, calls = sapi
    def waiting(timeout):
        manager._tts_generation += 1
        return False
    voice.WaitUntilDone = waiting
    assert not manager._run_sapi_tts("texto", 0)
    assert ("", 3) in calls
    assert calls[-1] == "uninit"


def test_sapi_timeout_purges_pending_speech(sapi, monkeypatch):
    manager, voice, calls = sapi
    times = iter([0, 61])
    monkeypatch.setattr("app.audio.time.monotonic", lambda: next(times))
    voice.WaitUntilDone = lambda timeout: False
    assert not manager._run_sapi_tts("texto", 0)
    assert ("", 3) in calls


def test_sapi_rejects_stale_request(sapi):
    manager, voice, calls = sapi
    assert not manager._run_sapi_tts("texto", 1)
    assert calls == []


def test_sapi_failure_releases_com(sapi):
    manager, voice, calls = sapi
    def fail(*args):
        raise RuntimeError("device unavailable")
    voice.Speak = fail
    assert not manager._run_sapi_tts("texto", 0)
    assert calls[-1] == "uninit"


def test_tts_keeps_primary_backend_and_fallback(sapi, monkeypatch):
    manager, voice, calls = sapi
    monkeypatch.setattr(manager, "_run_pyttsx3_tts", lambda *a: True)
    assert manager._speak_blocking("texto", 0)
    assert calls == []
    monkeypatch.setattr(manager, "_run_pyttsx3_tts", lambda *a: False)
    assert manager._speak_blocking("texto", 0)
    assert ("texto", 17) in calls


@pytest.fixture
def redirect_transport(tmp_path, monkeypatch):
    connected = []
    routes = {}
    original = urllib.request.build_opener
    class Transport(urllib.request.HTTPSHandler):
        def https_open(self, request):
            connected.append((request.full_url, request.timeout))
            code, location, body = routes[request.full_url]
            headers = Message()
            if location:
                headers["Location"] = location
            response = addinfourl(BytesIO(body), headers, request.full_url, code)
            response.msg = "Found" if location else "OK"
            return response
        http_open = https_open
        ftp_open = https_open
    monkeypatch.setattr(arasaac_service.config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: original(
        *(h for h in handlers if not isinstance(h, urllib.request.HTTPSHandler)), Transport()
    ))
    # Any unexpected transport reaching sockets fails without using the network.
    monkeypatch.setattr("socket.create_connection", lambda *a, **k: pytest.fail("Unexpected real network connection"))
    return arasaac_service.ArasaacService(timeout=7), routes, connected


def invoke(service, operation):
    if operation == "search":
        return service.search_pictograms("hola")
    return service._download_image("https://static.arasaac.org/pictograms/1/1_300.png")


def initial_url(operation):
    if operation == "search":
        return "https://api.arasaac.org/api/pictograms/es/search/hola"
    return "https://static.arasaac.org/pictograms/1/1_300.png"


@pytest.mark.parametrize("operation", ["search", "image"])
@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize("destination", [
    "https://example.org/image", "http://static.arasaac.org/image",
    "https://api.arasaac.org:444/image", "ftp://api.arasaac.org/image",
    "https://user:password@api.arasaac.org/image",
    "//example.org/image", "https://api.arasaac.org.evil.test/image",
])
def test_redirect_rejected_before_connection(redirect_transport, operation, status, destination):
    service, routes, connected = redirect_transport
    url = initial_url(operation)
    routes[url] = (status, destination, b"")
    with pytest.raises(arasaac_service.ArasaacServiceError) as exc:
        invoke(service, operation)
    assert exc.value.kind == "url"
    assert connected == [(url, 7)]


@pytest.mark.parametrize("operation", ["search", "image"])
def test_each_redirect_checked_in_chain(redirect_transport, operation):
    service, routes, connected = redirect_transport
    url = initial_url(operation)
    allowed = "https://static.arasaac.org/allowed"
    routes[url] = (302, allowed, b"")
    routes[allowed] = (307, "https://example.org/bad", b"")
    with pytest.raises(arasaac_service.ArasaacServiceError):
        invoke(service, operation)
    assert connected == [(url, 7), (allowed, 7)]


@pytest.mark.parametrize("operation", ["search", "image"])
def test_allowed_relative_and_cross_host_redirects(redirect_transport, operation):
    service, routes, connected = redirect_transport
    url = initial_url(operation)
    relative = urllib.request.urljoin(url, "/relative")
    final = "https://static.arasaac.org/final"
    buffer = BytesIO()
    Image.new("RGB", (2, 2)).save(buffer, "PNG")
    body = b'[{"_id":1,"keywords":[{"keyword":"hola"}]}]' if operation == "search" else buffer.getvalue()
    routes[url] = (302, "/relative", b"")
    routes[relative] = (307, final, b"")
    routes[final] = (200, None, body)
    result = invoke(service, operation)
    assert connected == [(url, 7), (relative, 7), (final, 7)]
    assert result[0].pictogram_id == 1 if operation == "search" else result.size == (2, 2)
