"""Shared set-up for the tests: a throwaway data folder and an App on it."""

import json
import os
import shutil
import tempfile
import unittest

from club.app import App
from club.settings import load_settings
from club.web import dispatch


class AppTestCase(unittest.TestCase):
    """Gives each test ``self.data_dir`` and ``self.make_app(**env)``."""

    def setUp(self):
        self.data_dir = tempfile.mkdtemp(prefix="club-test-")
        self.addCleanup(shutil.rmtree, self.data_dir, ignore_errors=True)

    def env(self, **extra):
        values = {"PORT": "8999", "DATA_DIR": self.data_dir, "ORGANISER_EMAIL": "boss@example.com"}
        values.update(extra)
        return values

    def make_app(self, config=None, templates_dir=None, **env):
        if config is not None:
            self.write_json("config.json", config)
        settings = load_settings(self.env(**env))
        if templates_dir is None:
            return App(settings)
        return App(settings, templates_dir=templates_dir)

    def write_json(self, name, value):
        with open(os.path.join(self.data_dir, name), "w") as handle:
            json.dump(value, handle)

    def set_now(self, text):
        with open(os.path.join(self.data_dir, "now.txt"), "w") as handle:
            handle.write(text + "\n")

    def outbox(self):
        folder = os.path.join(self.data_dir, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as handle:
                messages.append(json.load(handle))
        return messages

    def call(self, app, method, path, body=None, headers=None):
        raw = "" if body is None else (body if isinstance(body, str) else json.dumps(body))
        return dispatch(app, method, path, headers or {}, raw)
