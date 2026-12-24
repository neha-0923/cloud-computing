"""The two Cloud Run functions for COMM034 Task A2.

analyse_http     called over the web, for a file already in the uploads bucket
analyse_upload   run by Eventarc each time a file is uploaded
"""

import os
from functools import cache

import functions_framework
from google.cloud import storage

from service.processing import RequestError, process_file


@cache
def get_client():
    """Create the storage client once and reuse it for later requests."""
    return storage.Client(project=os.environ["PROJECT_ID"])


@functions_framework.http
def analyse_http(request):
    """POST {"object": "book.txt", "analyses": ["word_frequency"]}

    Leave "analyses" out to run all three.
    """
    if request.method != "POST":
        return {"error": "Use POST with a JSON body."}, 405, {"Allow": "POST"}
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return {"error": "The body must be a JSON object."}, 400
    object_name = body.get("object")
    if not isinstance(object_name, str) or not object_name:
        return {"error": "'object' must be the name of an uploaded file."}, 400
    try:
        return process_file(get_client(), object_name, body.get("analyses"))
    except RequestError as error:
        return {"error": error.message}, error.status


@functions_framework.cloud_event
def analyse_upload(event):
    """Analyse a newly uploaded file, using the choice in its metadata."""
    file = event.data
    try:
        process_file(get_client(), file["name"], generation=file["generation"], use_metadata=True)
    except RequestError:
        # Already logged. Returning normally tells Eventarc not to retry,
        # because the same file would be rejected again. Any other error is
        # passed on, so that Eventarc does retry.
        pass
