import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from pydantic import ValidationError

from parcoblatta.flow.nodes import Node

extism = pytest.importorskip("extism")
PLUGIN = Path(__file__).parent / "plugin.wat"


def load(function, **config):
    return Node.members["wasm"].model_validate(
        {"wasm": {"path": PLUGIN, "function": function, **config}}
    )


@pytest.fixture
def server():
    """ (plugin input that requests the server, paths the server was asked for) """
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"hello")

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield json.dumps({"url": f"http://127.0.0.1:{httpd.server_port}/", "method": "GET"}), hits
    httpd.shutdown()
    httpd.server_close()


@pytest.mark.parametrize("content, output, expected", [
    ("héllo", "text", "héllo"),
    (b"abc", "text", "abc"),
    ("", "text", ""),
    ({"a": [1]}, "text", '{"a": [1]}'),
    ({"a": [1]}, "json", {"a": [1]}),
])
def test_content_round_trip(content, output, expected):
    assert list(load("echo", output=output)(content)) == [expected]


def test_config():
    assert list(load("config", config={"key": "value"})("key")) == ["value"]


def test_network_is_denied_by_default(server):
    request, hits = server
    with pytest.raises(extism.Error):
        list(load("http")(request))
    assert hits == []


def test_allowed_host(server):
    request, hits = server
    assert list(load("http", allowed_hosts=["127.0.0.1"])(request)) == ["hello"]
    assert hits == ["/"]


def test_sink(server):
    request, hits = server
    load("http", allowed_hosts=["127.0.0.1"]).write(request)
    assert hits == ["/"]


def test_timeout():
    with pytest.raises(extism.Error, match="timeout"):
        list(load("spin", timeout_ms=100)(""))


def test_max_pages():
    list(load("grow")(""))
    with pytest.raises(extism.Error):
        list(load("grow", max_pages=50)(""))


def test_missing_function_fails_at_load():
    with pytest.raises(ValidationError, match="no function 'nope'"):
        load("nope")


def test_invalid_plugin_fails_at_load(tmp_path):
    bad = tmp_path / "bad.wasm"
    bad.write_bytes(b"not wasm")
    with pytest.raises(ValidationError, match="could not load"):
        load("echo", path=bad)
