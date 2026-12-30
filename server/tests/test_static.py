"""Static web build serving (guards against import shadowing of pathlib.Path)."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.fake_backend import FakeTimekpr
from app.main import create_app


def test_static_web_build_is_served(settings: Settings, backend: FakeTimekpr, tmp_path):
    """App startup + static serving must work when static_dir is configured.

    Regression guard: importing fastapi.Path unaliased shadowed pathlib.Path
    and crashed create_app() at startup whenever static_dir was set — the
    existing tests never set static_dir, so they did not catch it.
    """
    (tmp_path / "index.html").write_text("<html><body>timekpr</body></html>")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log(1)")
    configured = settings.model_copy(update={"static_dir": str(tmp_path)})
    client = TestClient(create_app(configured, backend))

    response = client.get("/")
    assert response.status_code == 200
    assert "timekpr" in response.text

    response = client.get("/assets/app.js")
    assert response.status_code == 200
    assert "console.log" in response.text

    # SPA fallback: unknown paths serve the index
    response = client.get("/some/spa/route")
    assert response.status_code == 200
    assert "timekpr" in response.text
