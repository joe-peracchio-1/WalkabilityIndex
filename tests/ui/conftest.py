"""Serve a copy of web/ with the fixture data, using the project's own Range-capable server."""

import importlib.util
import json
import shutil
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures"


def _range_handler():
    spec = importlib.util.spec_from_file_location("walk_serve", ROOT / "web" / "serve.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Quiet(module.RangeHandler):
        def log_message(self, *args):
            pass

    return Quiet


# A stand-in for the street map, with the two layers the page positions itself around.
BASEMAP = {
    "version": 8,
    "sources": {"none": {"type": "geojson", "data": {"type": "FeatureCollection", "features": []}}},
    "layers": [
        {"id": "water", "type": "fill", "source": "none"},
        {"id": "waterway", "type": "line", "source": "none"},
    ],
}


@pytest.fixture(scope="session")
def site(tmp_path_factory):
    folder = tmp_path_factory.mktemp("site") / "web"
    shutil.copytree(ROOT / "web", folder, ignore=shutil.ignore_patterns("data"))
    shutil.copytree(FIXTURES, folder / "data")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_range_handler(), directory=folder))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def errors(page):
    """Uncaught page errors. Fonts and the street map are stubbed so tests never touch the network."""
    found = []
    page.on("pageerror", lambda error: found.append(str(error)))
    page.route(
        "https://fonts.googleapis.com/**", lambda r: r.fulfill(content_type="text/css", body="")
    )
    page.route(
        "https://tiles.openfreemap.org/**",
        lambda r: r.fulfill(content_type="application/json", body=json.dumps(BASEMAP)),
    )
    return found
