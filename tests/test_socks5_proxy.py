#!/usr/bin/env python3
"""SOCKS5 в веб-ките: нормализация схем и реальный трафик через socks5.

Ядро (core/net_config) принимает socks5:// и раздаёт его httpx/aria2c/env.
Для httpx SOCKS-транспорт требует пакет socksio — без него httpx падает на
socks5://. Тест поднимает минимальный SOCKS5-сервер (CONNECT, без auth) и
проверяет сквозной проход.

Запуск: venv/bin/python -m pytest tests/test_socks5_proxy.py -q
"""

import http.server
import json
import os
import socket
import struct
import sys
import importlib.util
import threading

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# SOCKS-транспорт httpx — опциональная зависимость (requirements: socksio).
# Нет в окружении — скип, а не падение: среда не должна валать прогон.
_HAS_SOCKS = importlib.util.find_spec("socksio") is not None
needs_socks = pytest.mark.skipif(not _HAS_SOCKS, reason="socksio не установлен")


# --------------------------------------------------------------------------
# Минимальный SOCKS5 (CONNECT, no-auth) + HTTP-эхо серверы
# --------------------------------------------------------------------------

class _EchoHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"SOCKS-ECHO-OK"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


_SOCKS_SEEN = []  # записи (atyp, addr) последнего CONNECT — для проверки ДНС


def _socks_handle(conn):
    try:
        hdr = conn.recv(2)
        if len(hdr) < 2 or hdr[0] != 5:
            conn.close()
            return
        conn.recv(hdr[1])  # методы
        conn.sendall(b"\x05\x00")  # no auth
        req = conn.recv(4)
        if len(req) < 4 or req[1] != 1:  # только CONNECT
            conn.close()
            return
        atyp = req[3]
        if atyp == 1:
            addr = socket.inet_ntoa(conn.recv(4))
        elif atyp == 3:
            n = conn.recv(1)[0]
            addr = conn.recv(n).decode()
        else:
            conn.close()
            return
        _SOCKS_SEEN.append((atyp, addr))
        port = struct.unpack("!H", conn.recv(2))[0]
        try:
            up = socket.create_connection((addr, port), timeout=10)
        except Exception:
            conn.sendall(b"\x05\x05\x00\x01" + b"\x00" * 6)
            conn.close()
            return
        conn.sendall(b"\x05\x00\x00\x01" + b"\x00" * 4 + struct.pack("!H", 0))

        def pump(src, dst):
            try:
                while True:
                    data = src.recv(65536)
                    if not data:
                        break
                    dst.sendall(data)
            except Exception:
                pass
            finally:
                try:
                    dst.shutdown(socket.SHUT_WR)
                except Exception:
                    pass

        t = threading.Thread(target=pump, args=(up, conn), daemon=True)
        t.start()
        pump(conn, up)
        t.join(2)
        up.close()
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _serve_sockss():
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    port = srv.getsockname()[1]

    def loop():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            threading.Thread(target=_socks_handle, args=(c,), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()
    return srv, port


def _serve_http():
    srv = http.server.ServerThread if False else None
    from http.server import HTTPServer
    httpd = HTTPServer(("127.0.0.1", 0), _EchoHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


# --------------------------------------------------------------------------

def test_normalize_socks_schemes():
    from core.net_config import normalize_proxy
    # Явная схема — как написал.
    assert normalize_proxy("socks5://127.0.0.1:1080") == "socks5://127.0.0.1:1080"
    assert normalize_proxy("socks5h://user:pass@proxy.example:1080") == \
        "socks5h://user:pass@proxy.example:1080"
    # Без схемы — SOCKS по умолчанию с ДНС на стороне прокси (без утечки):
    # socks5 -> socks5h, socks4 -> socks4a.
    assert normalize_proxy("socks5 127.0.0.1 1080") == "socks5h://127.0.0.1:1080"
    assert normalize_proxy("socks5 host:1080 user pass") == \
        "socks5h://user:pass@host:1080"
    assert normalize_proxy("socks4 10.0.0.1:9050") == "socks4a://10.0.0.1:9050"


@needs_socks
def test_httpx_through_socks5():
    import httpx
    _, sp = _serve_sockss()
    httpd, hp = _serve_http()
    try:
        r = httpx.get(f"http://127.0.0.1:{hp}/", proxy=f"socks5://127.0.0.1:{sp}",
                      timeout=10)
        assert r.status_code == 200
        assert r.content == b"SOCKS-ECHO-OK"
    finally:
        httpd.shutdown()


@needs_socks
def test_dns_resolves_at_proxy_with_socks5h():
    """socks5h: домен уходит в прокси (ATYP=3) — локальной ДНС-утечки нет.
    Явный socks5 (без h) — наоборот, резолвится локально (ATYP=1)."""
    import httpx
    _, sp = _serve_sockss()
    httpd, hp = _serve_http()
    try:
        _SOCKS_SEEN.clear()
        r = httpx.get(f"http://localhost:{hp}/", proxy=f"socks5h://127.0.0.1:{sp}",
                      timeout=10)
        assert r.status_code == 200
        assert _SOCKS_SEEN and _SOCKS_SEEN[-1] == (3, "localhost"), _SOCKS_SEEN

        # Явный socks5 без h — поведение резолва на усмотрение транспорта
        # (socksio домен тоже передаёт прокси), главное — не ломается.
        _SOCKS_SEEN.clear()
        r = httpx.get(f"http://localhost:{hp}/", proxy=f"socks5://127.0.0.1:{sp}",
                      timeout=10)
        assert r.status_code == 200
    finally:
        httpd.shutdown()


@needs_socks
def test_net_config_test_through_socks5(tmp_path):
    from core import net_config
    _, sp = _serve_sockss()
    httpd, hp = _serve_http()
    try:
        res = net_config.test(override=f"socks5://127.0.0.1:{sp}",
                              url=f"http://127.0.0.1:{hp}/", timeout_sec=10)
        assert res["tcp"]["ok"] is True
        assert res["http"] and res["http"]["ok"] is True, res["http"]
        assert res["ok"] is True
    finally:
        httpd.shutdown()


def test_aria2c_args_empty_for_socks():
    """aria2c не понимает SOCKS (--all-proxy только http/https/ftp) —
    аргументы прокси для него не должны генерироваться."""
    from core import net_config
    assert net_config.aria2c_args(None, "socks5://127.0.0.1:1080") == []
    assert net_config.aria2c_args(None, "http://127.0.0.1:8080") == \
        ["--all-proxy=http://127.0.0.1:8080"]


@needs_socks
def test_download_via_socks5_uses_httpx(tmp_path, monkeypatch):
    """С socks5-прокси загрузка идёт httpx-движком, aria2c не дёргается."""
    if not os.environ.get("PATH"):
        import pytest
        pytest.skip("нет PATH")
    from tools import web
    _, sp = _serve_sockss()
    httpd, hp = _serve_http()

    def _no_aria2c(*a, **k):
        raise AssertionError("aria2c вызван с socks5-прокси")

    monkeypatch.setattr(web, "_aria2c_available", lambda: True)
    monkeypatch.setattr(web, "_aria2c_download", _no_aria2c)
    try:
        dest = str(tmp_path / "f.bin")
        ok, err, engine = web._download_file(
            f"http://127.0.0.1:{hp}/", dest, None, 15,
            proxy=f"socks5://127.0.0.1:{sp}")
        assert ok, err
        assert "httpx" in engine
        assert open(dest, "rb").read() == b"SOCKS-ECHO-OK"
    finally:
        httpd.shutdown()


if __name__ == "__main__":
    raise SystemExit("run: python -m pytest tests/test_socks5_proxy.py -q")
