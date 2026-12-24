"""Call the functions through the real Functions Framework with fake storage."""

import functions_framework
import pytest

from analysis import ANALYSES
from tests.fakes import FakeClient

TEXT = b"The cat sat. The cat ran away! Did a dog run?"
ALL = list(ANALYSES)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("PROJECT_ID", "test-project")
    monkeypatch.setenv("UPLOAD_BUCKET", "uploads")
    monkeypatch.setenv("RESULTS_BUCKET", "results")
    client = FakeClient()
    client.bucket("uploads").add("cat.txt", TEXT)
    monkeypatch.setattr("google.cloud.storage.Client", lambda project: client)
    return client


@pytest.fixture
def http(client):
    return functions_framework.create_app("analyse_http", "main.py").test_client()


@pytest.mark.parametrize("analyses", [ALL[:1], ALL[1:], ALL])
def test_http_runs_the_chosen_analyses(http, analyses):
    response = http.post("/", json={"object": "cat.txt", "analyses": analyses})
    assert response.status_code == 200
    assert set(response.json["results"]) == set(analyses)


def test_http_defaults_to_all_three(http):
    assert http.post("/", json={"object": "cat.txt"}).json["analyses"] == ALL


@pytest.mark.parametrize("body, status", [
    ({"object": "missing.txt"}, 404),
    ({"object": "cat.txt", "analyses": ["nonsense"]}, 400),
    ({"object": 5}, 400),
    ({}, 400),
    (["cat.txt"], 400),
])
def test_http_errors_are_json(http, body, status):
    response = http.post("/", json=body)
    assert response.status_code == status and response.json["error"]


def test_http_rejects_bad_json_and_get(http):
    assert http.post("/", data="{", content_type="application/json").status_code == 400
    assert http.get("/").status_code == 405


@pytest.fixture
def upload(client):
    """Send the message Eventarc sends when a file is uploaded."""
    app = functions_framework.create_app("analyse_upload", "main.py").test_client()

    def send(name, generation="1"):
        return app.post("/", json={"bucket": "uploads", "name": name, "generation": generation},
                        headers={
                            "ce-id": "1", "ce-specversion": "1.0",
                            "ce-type": "google.cloud.storage.object.v1.finalized",
                            "ce-source": "//storage.googleapis.com/projects/_/buckets/uploads",
                        })
    return send


def test_upload_uses_metadata_and_repeating_is_harmless(client, upload):
    client.bucket("uploads").add("two.txt", TEXT, {"analyses": "+".join(ALL[:2])})
    assert upload("two.txt").status_code == 200
    assert upload("two.txt").status_code == 200
    assert list(client.bucket("results").blobs) == [f"two.txt/1/{ALL[0]}+{ALL[1]}.json"]


def test_upload_defaults_to_all_three(client, upload):
    upload("cat.txt")
    assert list(client.bucket("results").blobs) == [f"cat.txt/1/{'+'.join(ALL)}.json"]


def test_rejected_upload_is_not_retried(client, upload):
    client.bucket("uploads").add("photo.png", b"\x89PNG")
    client.bucket("uploads").add("typo.txt", TEXT, {"analyses": "word_freq"})
    for name in ("photo.png", "typo.txt", "missing.txt"):
        assert upload(name).status_code == 200
    assert not client.bucket("results").blobs


def test_temporary_failure_is_retried(client, upload, monkeypatch):
    def fail(name):
        raise ConnectionError("network down")
    monkeypatch.setattr(client, "bucket", fail)
    assert upload("cat.txt").status_code == 500
