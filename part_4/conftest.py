import os
import sys
import tempfile
import shutil
import pytest

sys.path.insert(0, os.path.dirname(__file__))


@pytest.fixture(autouse=True)
def reset_storage():
    import server
    tmpdir = tempfile.mkdtemp()
    db_path = os.path.join(tmpdir, "test.db")
    storage_dir = os.path.join(tmpdir, "files")

    from document_storage import DocumentStorage
    server.storage = DocumentStorage(db_path=db_path, storage_dir=storage_dir)

    yield

    shutil.rmtree(tmpdir, ignore_errors=True)
