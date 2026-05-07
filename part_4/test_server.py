import os
import sys
import json
import pytest
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient
from server import app, storage


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_doc():
    return {
        "title": "API 测试文档",
        "doc_type": "test",
        "content": "# API 测试内容",
        "generated_by": "test_agent",
        "metadata": {"test": True},
        "related_docs": []
    }


class TestRoot:
    def test_root(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "虚拟文档系统"
        assert data["status"] == "running"


class TestSubmitDocument:
    def test_submit_success(self, client, sample_doc):
        response = client.post("/api/documents", json=sample_doc)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["doc_id"].startswith("TST_")
        assert data["version"] == "1.0"

    def test_submit_invalid_type(self, client):
        response = client.post("/api/documents", json={
            "title": "测试",
            "doc_type": "invalid",
            "content": "# 内容",
            "generated_by": "agent"
        })
        assert response.status_code == 400

    def test_submit_missing_field(self, client):
        response = client.post("/api/documents", json={
            "title": "测试",
            "doc_type": "test"
        })
        assert response.status_code == 422

    def test_submit_empty_content(self, client):
        response = client.post("/api/documents", json={
            "title": "测试",
            "doc_type": "test",
            "content": "",
            "generated_by": "agent"
        })
        assert response.status_code == 422

    def test_submit_with_metadata(self, client):
        response = client.post("/api/documents", json={
            "title": "元数据测试",
            "doc_type": "test",
            "content": "# 内容",
            "generated_by": "agent",
            "metadata": {"key": "value", "num": 42}
        })
        assert response.status_code == 200

    def test_submit_with_related_docs(self, client):
        r1 = client.post("/api/documents", json={
            "title": "父文档", "doc_type": "test", "content": "# 父", "generated_by": "agent"
        })
        parent_id = r1.json()["doc_id"]
        r2 = client.post("/api/documents", json={
            "title": "子文档",
            "doc_type": "test",
            "content": "# 子",
            "generated_by": "agent",
            "related_docs": [parent_id]
        })
        assert r2.status_code == 200

    def test_submit_dedup(self, client):
        content = "# 唯一内容用于去重"
        r1 = client.post("/api/documents", json={
            "title": "文档1", "doc_type": "test", "content": content, "generated_by": "agent"
        })
        r2 = client.post("/api/documents", json={
            "title": "文档2", "doc_type": "test", "content": content, "generated_by": "agent"
        })
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r2.json().get("message") and "已存在" in r2.json()["message"]


class TestListDocuments:
    def test_list_empty(self, client):
        response = client.get("/api/documents")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert len(data["documents"]) == 0

    def test_list_after_submit(self, client, sample_doc):
        client.post("/api/documents", json=sample_doc)
        response = client.get("/api/documents")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1

    def test_list_filter_by_type(self, client):
        client.post("/api/documents", json={
            "title": "测试文档", "doc_type": "test", "content": "# t", "generated_by": "agent"
        })
        client.post("/api/documents", json={
            "title": "需求文档", "doc_type": "requirement", "content": "# r", "generated_by": "agent"
        })
        response = client.get("/api/documents", params={"doc_type": "test"})
        data = response.json()
        assert data["total"] == 1
        assert data["documents"][0]["doc_type"] == "test"

    def test_list_filter_by_agent(self, client):
        client.post("/api/documents", json={
            "title": "文档A", "doc_type": "test", "content": "# a", "generated_by": "agent_a"
        })
        client.post("/api/documents", json={
            "title": "文档B", "doc_type": "test", "content": "# b", "generated_by": "agent_b"
        })
        response = client.get("/api/documents", params={"generated_by": "agent_a"})
        data = response.json()
        assert data["total"] == 1

    def test_list_pagination(self, client):
        for i in range(5):
            client.post("/api/documents", json={
                "title": f"文档{i}", "doc_type": "test", "content": f"#{i}", "generated_by": "agent"
            })
        response = client.get("/api/documents", params={"limit": 2, "offset": 0})
        data = response.json()
        assert data["total"] == 2


class TestGetDocument:
    def test_get_existing(self, client, sample_doc):
        submit = client.post("/api/documents", json=sample_doc)
        doc_id = submit.json()["doc_id"]
        response = client.get(f"/api/documents/{doc_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "API 测试文档"
        assert data["content"] == "# API 测试内容"

    def test_get_nonexistent(self, client):
        response = client.get("/api/documents/NOT_EXIST")
        assert response.status_code == 404


class TestGetRelations:
    def test_get_relations_empty(self, client):
        submit = client.post("/api/documents", json={
            "title": "孤立文档", "doc_type": "test", "content": "# 孤立", "generated_by": "agent"
        })
        doc_id = submit.json()["doc_id"]
        response = client.get(f"/api/documents/{doc_id}/relations")
        assert response.status_code == 200
        data = response.json()
        assert len(data["relations"]) == 0

    def test_get_relations_with_links(self, client):
        r1 = client.post("/api/documents", json={
            "title": "文档1", "doc_type": "test", "content": "# 1", "generated_by": "agent"
        })
        parent_id = r1.json()["doc_id"]
        r2 = client.post("/api/documents", json={
            "title": "文档2", "doc_type": "test", "content": "# 2", "generated_by": "agent",
            "related_docs": [parent_id]
        })
        child_id = r2.json()["doc_id"]
        response = client.get(f"/api/documents/{child_id}/relations")
        data = response.json()
        assert len(data["relations"]) == 1
        assert data["relations"][0]["target_doc_id"] == parent_id

    def test_get_relations_nonexistent(self, client):
        response = client.get("/api/documents/NOT_EXIST/relations")
        assert response.status_code == 404


class TestGetDocumentTree:
    def test_tree_single(self, client):
        submit = client.post("/api/documents", json={
            "title": "根文档", "doc_type": "test", "content": "# 根", "generated_by": "agent"
        })
        doc_id = submit.json()["doc_id"]
        response = client.get(f"/api/documents/{doc_id}/tree")
        assert response.status_code == 200
        data = response.json()
        assert data["doc_id"] == doc_id
        assert len(data["children"]) == 0

    def test_tree_with_versions(self, client):
        r1 = client.post("/api/documents", json={
            "title": "版本树", "doc_type": "test", "content": "v1", "generated_by": "agent"
        })
        r2 = client.post("/api/documents", json={
            "title": "版本树", "doc_type": "test", "content": "v2", "generated_by": "agent"
        })
        root_id = r1.json()["doc_id"]
        response = client.get(f"/api/documents/{root_id}/tree")
        data = response.json()
        assert len(data["children"]) == 1

    def test_tree_nonexistent(self, client):
        response = client.get("/api/documents/NOT_EXIST/tree")
        assert response.status_code == 404


class TestArchiveDocument:
    def test_archive_success(self, client, sample_doc):
        submit = client.post("/api/documents", json=sample_doc)
        doc_id = submit.json()["doc_id"]
        response = client.post(f"/api/documents/{doc_id}/archive")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    def test_archive_nonexistent(self, client):
        response = client.post("/api/documents/NOT_EXIST/archive")
        assert response.status_code == 404


class TestDeleteDocument:
    def test_delete_success(self, client, sample_doc):
        submit = client.post("/api/documents", json=sample_doc)
        doc_id = submit.json()["doc_id"]
        response = client.delete(f"/api/documents/{doc_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    def test_delete_nonexistent(self, client):
        response = client.delete("/api/documents/NOT_EXIST")
        assert response.status_code == 404


class TestGetStats:
    def test_stats_empty(self, client):
        response = client.get("/api/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["total_documents"] == 0

    def test_stats_with_documents(self, client):
        client.post("/api/documents", json={
            "title": "测试1", "doc_type": "test", "content": "# 1", "generated_by": "agent_a"
        })
        client.post("/api/documents", json={
            "title": "测试2", "doc_type": "test", "content": "# 2", "generated_by": "agent_a"
        })
        client.post("/api/documents", json={
            "title": "需求1", "doc_type": "requirement", "content": "# r", "generated_by": "agent_b"
        })
        response = client.get("/api/stats")
        data = response.json()
        assert data["total_documents"] == 3
        assert data["by_type"]["test"] == 2
        assert data["by_type"]["requirement"] == 1
        assert data["by_agent"]["agent_a"] == 2
        assert data["by_agent"]["agent_b"] == 1


class TestAllDocTypes:
    def test_submit_all_valid_types(self, client):
        valid_types = ["requirement", "design", "test", "drg_report", "coverage", "other"]
        for doc_type in valid_types:
            response = client.post("/api/documents", json={
                "title": f"{doc_type}文档",
                "doc_type": doc_type,
                "content": f"# {doc_type}",
                "generated_by": "agent"
            })
            assert response.status_code == 200, f"Failed for doc_type: {doc_type}"
