"""Shared by both A2 functions: read an uploaded file, analyse it, save the result.

Settings come from environment variables:

    UPLOAD_BUCKET    bucket that holds the uploaded text files
    RESULTS_BUCKET   separate bucket for the JSON results
    MAX_FILE_BYTES   optional size limit, 5 MB by default
"""

import json
import os
import time

from google.api_core.exceptions import NotFound, PreconditionFailed

from analysis import ANALYSES, analyse_text, decode_text

DEFAULT_MAX_FILE_BYTES = 5 * 1024 * 1024


class RequestError(Exception):
    """A problem the user must fix. Trying again unchanged will not help."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status  # HTTP status code
        self.message = message


def choose_analyses(requested) -> list[str]:
    """Check the requested names. None means all three.

    The names are returned in a fixed order without repeats, so the same
    choice always gives the same result name.
    """
    if requested is None:
        return list(ANALYSES)
    choices = ", ".join(ANALYSES)
    if not isinstance(requested, list) or not requested:
        raise RequestError(400, f"'analyses' must be a list with at least one of: {choices}.")
    unknown = [name for name in requested if not isinstance(name, str) or name not in ANALYSES]
    if unknown:
        raise RequestError(400, f"Unknown analysis: {unknown}. Choose from: {choices}.")
    return [name for name in ANALYSES if name in requested]


def analyses_from_metadata(metadata) -> list[str] | None:
    """Read "word_frequency+sentence_start_words" from the file's metadata."""
    value = (metadata or {}).get("analyses", "").strip()
    return [name.strip() for name in value.split("+")] if value else None


def process_file(client, object_name, requested=None, generation=None, use_metadata=False) -> dict:
    """Analyse one uploaded file, save the result and write one log line.

    generation is Cloud Storage's version number for the file. With
    use_metadata, the analyses are read from the file's own metadata.
    """
    started = time.perf_counter()
    log = {"severity": "INFO", "message": "Analysis finished", "file": object_name}
    try:
        blob = _find_file(client, object_name, generation)
        if use_metadata:
            requested = analyses_from_metadata(blob.metadata)
        log["analyses"] = requested
        selected = choose_analyses(requested)
        log["analyses"] = selected
        version = str(blob.generation)  # noted now, because downloading resets it
        results = analyse_text(_read_text(blob), selected)
        output = {
            "file": object_name,
            "generation": version,
            "analyses": selected,
            "results": results,
        }
        result_object, newly_saved = _save(client, output)
        log.update(result_object=result_object, newly_saved=newly_saved)
        return {**output, "result_object": result_object}
    except RequestError as error:
        log.update(severity="WARNING", message="Analysis rejected",
                   status=error.status, error=error.message)
        raise
    except Exception as error:
        log.update(severity="ERROR", message="Analysis failed", error=type(error).__name__)
        raise
    finally:
        log["seconds"] = round(time.perf_counter() - started, 3)
        # Cloud Run turns a line of JSON into a searchable log entry.
        print(json.dumps(log), flush=True)


def _find_file(client, object_name, generation):
    blob = client.bucket(os.environ["UPLOAD_BUCKET"]).get_blob(object_name, generation=generation)
    if blob is None:
        raise RequestError(404, f"File not found: {object_name}")
    return blob


def _read_text(blob) -> str:
    """Check the type and size before downloading, then decode with the A1 code."""
    if not blob.name.lower().endswith(".txt"):
        raise RequestError(415, "Only plain-text .txt files can be analysed.")
    limit = int(os.environ.get("MAX_FILE_BYTES", DEFAULT_MAX_FILE_BYTES))
    if blob.size > limit:
        raise RequestError(413, f"The file is {blob.size} bytes. The limit is {limit} bytes.")
    try:
        return decode_text(blob.download_as_bytes())
    except NotFound:  # deleted or replaced since we looked it up
        raise RequestError(404, f"File not found: {blob.name}") from None
    except ValueError as error:
        raise RequestError(415, str(error)) from None


def _save(client, output) -> tuple[str, bool]:
    """Save the result once. Returns its name and whether it was new."""
    name = f"{output['file']}/{output['generation']}/{'+'.join(output['analyses'])}.json"
    blob = client.bucket(os.environ["RESULTS_BUCKET"]).blob(name)
    try:
        # 0 means "only if no such object exists", so a repeated event
        # cannot create a second result or change the first one.
        blob.upload_from_string(
            json.dumps(output, ensure_ascii=False, indent=2),
            content_type="application/json",
            if_generation_match=0,
        )
    except PreconditionFailed:
        return name, False
    return name, True
