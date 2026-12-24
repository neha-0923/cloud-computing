"""In-memory stand-ins for the Cloud Storage client. No cloud access needed."""

from google.api_core.exceptions import PreconditionFailed


class FakeBlob:
    def __init__(self, name, data=None, metadata=None, generation=None):
        self.name = name
        self.data = data
        self.metadata = metadata
        self.stored_generation = self.generation = generation
        self.downloads = 0

    @property
    def size(self):
        return len(self.data)

    def download_as_bytes(self):
        self.downloads += 1
        self.generation = None  # the real library can lose this on download
        return self.data

    def upload_from_string(self, data, content_type, if_generation_match):
        if if_generation_match == 0 and self.data is not None:
            raise PreconditionFailed("The object already exists")
        self.data = data
        self.content_type = content_type


class FakeBucket:
    def __init__(self):
        self.blobs = {}

    def add(self, name, data, metadata=None, generation=1):
        self.blobs[name] = FakeBlob(name, data, metadata, generation)
        return self.blobs[name]

    def get_blob(self, name, generation=None):
        blob = self.blobs.get(name)
        if blob is None:
            return None
        blob.generation = blob.stored_generation
        if generation is not None and int(generation) != blob.generation:
            return None
        return blob

    def blob(self, name):
        return self.blobs.setdefault(name, FakeBlob(name))


class FakeClient:
    def __init__(self):
        self.buckets = {"uploads": FakeBucket(), "results": FakeBucket()}

    def bucket(self, name):
        return self.buckets[name]
