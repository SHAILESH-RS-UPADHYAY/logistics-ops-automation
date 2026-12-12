from fastapi.testclient import TestClient

from app.main import create_app


def preflight(origin: str) -> dict[str, str]:
    response = TestClient(create_app()).options(
        "/bookings/read",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
            "Access-Control-Request-Private-Network": "true",
        },
    )
    return dict(response.headers)


def test_the_github_pages_screen_may_call_the_service() -> None:
    headers = preflight("https://shailesh-rs-upadhyay.github.io")

    assert headers["access-control-allow-origin"] == "https://shailesh-rs-upadhyay.github.io"
    assert headers["access-control-allow-private-network"] == "true"


def test_a_local_copy_of_the_screen_may_call_the_service() -> None:
    assert (
        preflight("http://127.0.0.1:8792")["access-control-allow-origin"] == "http://127.0.0.1:8792"
    )
    assert (
        preflight("http://localhost:5500")["access-control-allow-origin"] == "http://localhost:5500"
    )


def test_any_other_site_is_refused() -> None:
    for origin in ("https://example.com", "http://127.0.0.1.example.com", "https://localhost"):
        assert "access-control-allow-origin" not in preflight(origin)
