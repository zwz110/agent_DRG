import os
import sys
import json
import pytest
import tempfile
import shutil
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(__file__))

from doc_submission_sdk import DocumentSubmissionClient, SubmissionResult


@pytest.fixture
def client():
    tmpdir = tempfile.mkdtemp()
    cache_dir = os.path.join(tmpdir, "cache")
    client = DocumentSubmissionClient(
        server_url="http://localhost:5000",
        api_key="test-key",
        offline_cache=True,
        retry_count=2,
        cache_dir=cache_dir
    )
    yield client
    shutil.rmtree(tmpdir, ignore_errors=True)


@pytest.fixture
def client_no_cache():
    return DocumentSubmissionClient(
        server_url="http://localhost:5000",
        offline_cache=False,
        retry_count=1
    )


class TestSubmissionResult:
    def test_default_values(self):
        result = SubmissionResult(doc_id="D001", version="1.0", status="success")
        assert result.doc_id == "D001"
        assert result.version == "1.0"
        assert result.status == "success"
        assert result.message == ""
        assert result.error == ""


class TestClientInit:
    def test_init_defaults(self):
        client = DocumentSubmissionClient()
        assert client.server_url == "http://localhost:5000"
        assert client.api_key is None
        assert client.offline_cache is True
        assert client.retry_count == 3

    def test_init_custom(self):
        client = DocumentSubmissionClient(
            server_url="http://example.com:8080",
            api_key="my-key",
            offline_cache=False,
            retry_count=5
        )
        assert client.server_url == "http://example.com:8080"
        assert client.api_key == "my-key"
        assert client.offline_cache is False
        assert client.retry_count == 5

    def test_init_creates_cache_dir(self, client):
        assert os.path.exists(client.cache_dir)

    def test_url_trailing_slash(self):
        client = DocumentSubmissionClient(server_url="http://localhost:5000/")
        assert client.server_url == "http://localhost:5000"


class TestSubmit:
    @patch("doc_submission_sdk.requests.post")
    def test_submit_success(self, mock_post, client):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"doc_id": "TST_001", "version": "1.0", "message": "OK"}
        )
        result = client.submit(
            title="测试", doc_type="test", content="# 内容", generated_by="agent"
        )
        assert result.status == "success"
        assert result.doc_id == "TST_001"
        assert result.version == "1.0"

    @patch("doc_submission_sdk.requests.post")
    def test_submit_with_api_key(self, mock_post, client):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"doc_id": "D001", "version": "1.0"}
        )
        client.submit(title="测试", doc_type="test", content="# 内容", generated_by="agent")
        call_kwargs = mock_post.call_args[1]
        assert call_kwargs["headers"]["Authorization"] == "Bearer test-key"

    @patch("doc_submission_sdk.requests.post")
    def test_submit_without_api_key(self, mock_post, client_no_cache):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"doc_id": "D001", "version": "1.0"}
        )
        client_no_cache.submit(title="测试", doc_type="test", content="# 内容", generated_by="agent")
        call_kwargs = mock_post.call_args[1]
        assert "Authorization" not in call_kwargs.get("headers", {})

    @patch("doc_submission_sdk.requests.post")
    def test_submit_server_error(self, mock_post, client):
        mock_post.return_value = MagicMock(
            status_code=500,
            text="Internal Server Error"
        )
        result = client.submit(title="测试", doc_type="test", content="# 内容", generated_by="agent")
        assert result.status == "failed"
        assert "500" in result.error

    @patch("doc_submission_sdk.requests.post")
    def test_submit_connection_error_with_cache(self, mock_post, client):
        mock_post.side_effect = Exception("ConnectionError")
        result = client.submit(title="测试", doc_type="test", content="# 内容", generated_by="agent")
        assert result.status == "failed"
        cache_files = [f for f in os.listdir(client.cache_dir) if f.endswith(".json")]
        assert len(cache_files) == 1

    @patch("doc_submission_sdk.requests.post")
    def test_submit_connection_error_no_cache(self, mock_post, client_no_cache):
        mock_post.side_effect = Exception("ConnectionError")
        result = client_no_cache.submit(title="测试", doc_type="test", content="# 内容", generated_by="agent")
        assert result.status == "failed"
        assert "已缓存" not in result.message

    @patch("doc_submission_sdk.requests.post")
    def test_submit_retry_on_timeout(self, mock_post, client):
        mock_post.side_effect = [
            Exception("Timeout"),
            MagicMock(status_code=200, json=lambda: {"doc_id": "D001", "version": "1.0"})
        ]
        result = client.submit(title="测试", doc_type="test", content="# 内容", generated_by="agent")
        assert result.status == "success"
        assert mock_post.call_count == 2

    @patch("doc_submission_sdk.requests.post")
    def test_submit_with_metadata(self, mock_post, client):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"doc_id": "D001", "version": "1.0"}
        )
        client.submit(
            title="测试", doc_type="test", content="# 内容", generated_by="agent",
            metadata={"key": "value"}, related_docs=["D000"]
        )
        call_kwargs = mock_post.call_args[1]
        payload = call_kwargs["json"]
        assert payload["metadata"]["key"] == "value"
        assert payload["related_docs"] == ["D000"]


class TestSubmitFile:
    def test_submit_file_success(self, client):
        tmpdir = tempfile.mkdtemp()
        file_path = os.path.join(tmpdir, "test.md")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write("# 文件内容")

        with patch("doc_submission_sdk.requests.post") as mock_post:
            mock_post.return_value = MagicMock(
                status_code=200,
                json=lambda: {"doc_id": "D001", "version": "1.0"}
            )
            result = client.submit_file(
                title="文件测试", doc_type="test", file_path=file_path, generated_by="agent"
            )
            assert result.status == "success"
            call_kwargs = mock_post.call_args[1]
            assert call_kwargs["json"]["content"] == "# 文件内容"

        shutil.rmtree(tmpdir, ignore_errors=True)

    def test_submit_file_not_found(self, client):
        result = client.submit_file(
            title="文件测试", doc_type="test", file_path="/nonexistent.md", generated_by="agent"
        )
        assert result.status == "failed"
        assert "不存在" in result.error


class TestBatchSubmit:
    @patch("doc_submission_sdk.requests.post")
    def test_batch_submit(self, mock_post, client):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"doc_id": "D001", "version": "1.0"}
        )
        docs = [
            {"title": "文档1", "doc_type": "test", "content": "# 1", "generated_by": "agent"},
            {"title": "文档2", "doc_type": "test", "content": "# 2", "generated_by": "agent"},
        ]
        results = client.batch_submit(docs)
        assert len(results) == 2
        assert all(r.status == "success" for r in results)


class TestFlushCache:
    @patch("doc_submission_sdk.requests.post")
    def test_flush_cache_success(self, mock_post, client):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"doc_id": "D001", "version": "1.0"}
        )
        payload = {"title": "缓存文档", "doc_type": "test", "content": "# 缓存", "generated_by": "agent", "metadata": {}, "related_docs": []}
        cache_file = os.path.join(client.cache_dir, "test_cache.json")
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(payload, f)

        results = client.flush_cache()
        assert len(results) == 1
        assert results[0].status == "success"
        assert not os.path.exists(cache_file)

    def test_flush_cache_empty(self, client):
        results = client.flush_cache()
        assert len(results) == 0


class TestGetCacheCount:
    def test_cache_count(self, client):
        assert client.get_cache_count() == 0
        cache_file = os.path.join(client.cache_dir, "test.json")
        with open(cache_file, 'w') as f:
            f.write("{}")
        assert client.get_cache_count() == 1
        os.remove(cache_file)


class TestQueryDocuments:
    @patch("doc_submission_sdk.requests.get")
    def test_query_all(self, mock_get, client):
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {"documents": [{"doc_id": "D001"}, {"doc_id": "D002"}]}
        )
        docs = client.query_documents()
        assert len(docs) == 2

    @patch("doc_submission_sdk.requests.get")
    def test_query_with_filters(self, mock_get, client):
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {"documents": []}
        )
        client.query_documents(doc_type="test", generated_by="agent", limit=10)
        call_kwargs = mock_get.call_args[1]
        assert call_kwargs["params"]["doc_type"] == "test"
        assert call_kwargs["params"]["generated_by"] == "agent"
        assert call_kwargs["params"]["limit"] == 10

    @patch("doc_submission_sdk.requests.get")
    def test_query_connection_error(self, mock_get, client):
        mock_get.side_effect = Exception("ConnectionError")
        docs = client.query_documents()
        assert docs == []


class TestGetDocument:
    @patch("doc_submission_sdk.requests.get")
    def test_get_document_success(self, mock_get, client):
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {"doc_id": "D001", "title": "测试"}
        )
        doc = client.get_document("D001")
        assert doc["doc_id"] == "D001"

    @patch("doc_submission_sdk.requests.get")
    def test_get_document_not_found(self, mock_get, client):
        mock_get.return_value = MagicMock(status_code=404)
        doc = client.get_document("NOT_EXIST")
        assert doc is None


class TestGetRelations:
    @patch("doc_submission_sdk.requests.get")
    def test_get_relations_success(self, mock_get, client):
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {"relations": [{"target_doc_id": "D002"}]}
        )
        relations = client.get_relations("D001")
        assert len(relations) == 1

    @patch("doc_submission_sdk.requests.get")
    def test_get_relations_error(self, mock_get, client):
        mock_get.side_effect = Exception("Error")
        relations = client.get_relations("D001")
        assert relations == []


class TestGetStats:
    @patch("doc_submission_sdk.requests.get")
    def test_get_stats_success(self, mock_get, client):
        mock_get.return_value = MagicMock(
            status_code=200,
            json=lambda: {"total_documents": 10, "by_type": {"test": 5}}
        )
        stats = client.get_stats()
        assert stats["total_documents"] == 10

    @patch("doc_submission_sdk.requests.get")
    def test_get_stats_error(self, mock_get, client):
        mock_get.side_effect = Exception("Error")
        stats = client.get_stats()
        assert stats == {}
