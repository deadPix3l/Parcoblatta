import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import HttpNode
from parcoblatta.flow.record import Record


@pytest.fixture
def server():
    """ (base url, requests received as (method, body, content type)); replies with the body in
    upper case, and status 500 for `/error` """
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def _reply(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            hits.append((self.command, body, self.headers.get("Content-Type")))
            self.send_response(500 if self.path == "/error" else 200)
            self.end_headers()
            self.wfile.write(body.upper() or b"hello")

        do_GET = do_POST = do_PUT = _reply

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", hits
    httpd.shutdown()
    httpd.server_close()


def test_source(server):
    url, hits = server
    assert [r.content for r in HttpNode(url=url).read()] == ["hello"]
    assert hits == [("GET", b"", None)]


def test_transform(server):
    url, hits = server
    [out] = HttpNode(url=url).transform_record(Record("abc", {"file": "a.py"}))
    assert out.content == "ABC"
    assert out.meta["file"] == "a.py"
    assert out.meta["status_code"] == 200
    assert hits == [("POST", b"abc", None)]


def test_transform_gives_one_record_per_url(server):
    url, _ = server
    out = HttpNode(url=[url, url]).transform_record(Record("abc"))
    assert [r.content for r in out] == ["ABC", "ABC"]


def test_error_response(server):
    url, _ = server
    with pytest.raises(httpx.HTTPStatusError, match="500"):
        list(HttpNode(url=f"{url}/error").transform_record(Record("abc")))
    [record] = HttpNode(url=f"{url}/error", skip_error=False).transform_record(Record("abc"))
    assert (record.content, record.meta["status_code"]) == ("ABC", 500)


@pytest.mark.parametrize("config, content, expected", [
    ({}, "é", ("POST", "é".encode(), None)),
    ({}, b"\xff", ("POST", b"\xff", None)),
    ({}, {"a": 1}, ("POST", b'{"a": 1}', "application/json")),
    ({"method": "PUT"}, "a", ("PUT", b"a", None)),
    ({"headers": {"content-type": "text/x"}}, {"a": 1}, ("POST", b'{"a": 1}', "text/x")),
])
def test_write(server, config, content, expected):
    url, hits = server
    HttpNode(url=url, **config).write(content)
    assert hits == [expected]


def test_other_urls_are_still_sent_to(server):
    url, hits = server
    dead = "http://127.0.0.1:1"
    with pytest.raises(httpx.ConnectError):
        HttpNode(url=[dead, url]).write("a")
    assert len(hits) == 1
    with pytest.raises(ExceptionGroup):
        HttpNode(url=[dead, dead]).write("a")


def test_failed_source_url_is_skipped_in_a_flow(server, capsys, caplog):
    url, _ = server
    flow = Flow.model_validate({"source": {"http": {"url": ["http://127.0.0.1:1", url]}}, "sink": {"stdout": None}})
    assert flow.run() == 1
    assert capsys.readouterr().out == "hello\n"
    assert "http failed" in caplog.text


def test_flow(server):
    url, hits = server
    Flow.model_validate_yaml(
        f"source: {{text: a}}\ntransform: [{{http: '{url}'}}]\nsink: {{http: {{url: '{url}', meta: true}}}}\n"
    ).run()
    assert hits[0] == ("POST", b"a", None)
    assert b'"content": "A"' in hits[1][1]
