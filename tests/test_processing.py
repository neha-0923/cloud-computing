import json
from itertools import combinations

import pytest

from analysis import ANALYSES, analyse_text
from service.processing import RequestError, process_file
from tests.fakes import FakeClient

TEXT = "The cat sat. The cat ran away! Did a dog run?"
ALL = list(ANALYSES)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("UPLOAD_BUCKET", "uploads")
    monkeypatch.setenv("RESULTS_BUCKET", "results")
    monkeypatch.delenv("MAX_FILE_BYTES", raising=False)
    client = FakeClient()
    client.bucket("uploads").add("cat.txt", TEXT.encode())
    return client


def saved(client):
    return client.bucket("results").blobs


@pytest.mark.parametrize("selected", [
    list(c) for size in (1, 2, 3) for c in combinations(ALL, size)])
def test_every_combination_matches_a1_and_is_saved(client, selected):
    response = process_file(client, "cat.txt", selected)
    assert response["results"] == analyse_text(TEXT, selected)
    stored = saved(client)[response["result_object"]]
    assert json.loads(stored.data)["results"] == response["results"]
    assert stored.content_type == "application/json"


def test_default_is_all_three(client):
    assert process_file(client, "cat.txt")["analyses"] == ALL


def test_order_and_repeats_do_not_change_the_result_name(client):
    first = process_file(client, "cat.txt", [ALL[0], ALL[1]])
    second = process_file(client, "cat.txt", [ALL[1], ALL[0], ALL[1]])
    assert first["result_object"] == second["result_object"]


def test_repeating_is_harmless(client):
    name = process_file(client, "cat.txt")["result_object"]
    before = saved(client)[name].data
    process_file(client, "cat.txt")
    assert list(saved(client)) == [name]
    assert saved(client)[name].data == before


def test_a_new_version_of_a_file_gets_its_own_result(client):
    process_file(client, "cat.txt")
    client.bucket("uploads").add("cat.txt", b"New text.", generation=2)
    process_file(client, "cat.txt")
    assert len(saved(client)) == 2


@pytest.mark.parametrize("metadata, expected", [
    (None, ALL),
    ({"analyses": ""}, ALL),
    ({"analyses": "word_frequency"}, ["word_frequency"]),
    ({"analyses": "sentence_start_words + word_frequency"}, ALL[:2]),
])
def test_analyses_can_come_from_metadata(client, metadata, expected):
    client.bucket("uploads").add("m.txt", TEXT.encode(), metadata)
    assert process_file(client, "m.txt", use_metadata=True)["analyses"] == expected


@pytest.mark.parametrize("name, requested, status", [
    ("missing.txt", None, 404),
    ("cat.txt", ["nonsense"], 400),
    ("cat.txt", [], 400),
    ("cat.txt", "word_frequency", 400),
    ("cat.txt", [{}], 400),
    ("photo.png", None, 415),
    ("renamed.txt", None, 415),
])
def test_clear_errors_and_nothing_saved(client, name, requested, status):
    client.bucket("uploads").add("photo.png", b"\x89PNG")
    client.bucket("uploads").add("renamed.txt", b"PK\x00\x01")
    with pytest.raises(RequestError) as error:
        process_file(client, name, requested)
    assert error.value.status == status and error.value.message
    assert not saved(client)


def test_size_limit_is_checked_before_downloading(client, monkeypatch):
    blob = client.bucket("uploads").blobs["cat.txt"]
    monkeypatch.setenv("MAX_FILE_BYTES", str(blob.size))
    process_file(client, "cat.txt")  # exactly at the limit is allowed
    monkeypatch.setenv("MAX_FILE_BYTES", str(blob.size - 1))
    with pytest.raises(RequestError) as error:
        process_file(client, "cat.txt")
    assert error.value.status == 413 and blob.downloads == 1


def test_log_has_name_analyses_and_time_but_no_contents(client, capsys):
    process_file(client, "cat.txt", ["word_frequency"])
    line = capsys.readouterr().out
    log = json.loads(line)
    assert log["file"] == "cat.txt" and log["analyses"] == ["word_frequency"]
    assert log["seconds"] >= 0
    assert "dog" not in line


def test_rejected_files_are_logged_too(client, capsys):
    with pytest.raises(RequestError):
        process_file(client, "missing.txt")
    log = json.loads(capsys.readouterr().out)
    assert (log["severity"], log["status"], log["file"]) == ("WARNING", 404, "missing.txt")
