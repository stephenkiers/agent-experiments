"""Shared test helpers: temporary data folders, an in-process app, and a way to
send HTTP requests through the real handler without opening a port."""

import json
import os
import shutil
import socket
import tempfile
import threading
import unittest

from club.app import App
from club.config import load_settings
from club.http import make_handler_class

ORGANISER = "boss@example.org"


class TempDataDir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="club-test-")
        self.data_dir = os.path.join(self.tmp, "data")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def env(self, **extra):
        env = {"PORT": "0", "DATA_DIR": self.data_dir, "ORGANISER_EMAIL": ORGANISER}
        env.update(extra)
        return env

    def write_config(self, values):
        os.makedirs(self.data_dir, exist_ok=True)
        with open(os.path.join(self.data_dir, "config.json"), "w") as f:
            json.dump(values, f)

    def set_now(self, text):
        os.makedirs(self.data_dir, exist_ok=True)
        with open(os.path.join(self.data_dir, "now.txt"), "w") as f:
            f.write(text)

    def make_app(self, template_dir=None, **env):
        settings = load_settings(self.env(**env), template_dir=template_dir)
        app = App(settings)
        app.prepare_data()
        return app

    def outbox(self):
        folder = os.path.join(self.data_dir, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as f:
                messages.append(json.load(f))
        return messages


def call(app, method, path, body=None, headers=None, raw=None):
    """Send one request through the app's HTTP handler; return (status, json)."""
    if raw is None:
        raw = b"" if body is None else json.dumps(body).encode()
    lines = [f"{method} {path} HTTP/1.1", "Host: test", "Connection: close", f"Content-Length: {len(raw)}"]
    for k, v in (headers or {}).items():
        lines.append(f"{k}: {v}")
    request = ("\r\n".join(lines) + "\r\n\r\n").encode() + raw

    client, server_side = socket.socketpair()
    handler_class = make_handler_class(app)
    worker = threading.Thread(target=handler_class, args=(server_side, ("test", 0), None))
    client.sendall(request)
    worker.start()
    worker.join(timeout=10)
    server_side.close()  # the real server closes the connection after replying
    chunks = []
    while True:
        data = client.recv(65536)
        if not data:
            break
        chunks.append(data)
    client.close()
    response = b"".join(chunks)
    head, _, payload = response.partition(b"\r\n\r\n")
    status = int(head.split(b" ")[1])
    return status, json.loads(payload.decode())
