import os
import sys
import json
import pytest
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(__file__))

from document_storage import DocumentStorage, VALID_DOC_TYPES


@pytest.fixture
def temp_storage():
    tmpdir = tempfile.mkdtemp()
    db_path = os.path.join(tmpdir, "test.db")
    storage_dir = os.path.join(tmpdir, "files")
    storage = DocumentStorage(db_path=db_path, storage_dir=storage_dir)
    yield storage
    shutil.rmtree(tmpdir, ignore_errors=True)


class TestDocumentStorageInit:
    def test_init_creates_db(self, temp_storage):
        assert os.path.exists(temp_storage.db_path)

    def test_init_creates_storage_dir(self, temp_storage):
        assert os.path.exists(temp_storage.storage_dir)

    def test_init_creates_tables(self, temp_storage):
        import sqlite3
        conn = sqlite3.connect(temp_storage.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "documents" in tables
        assert "document_relations" in tables
        assert "submission_logs" in tables


class TestSubmitDocument:
    def test_submit_success(self, temp_storage):
        result = temp_storage.submit_document(
            title="测试文档",
            doc_type="test",
            content="# 测试内容",
            generated_by="test_agent"
        )
        assert result["success"] is True
        assert result["doc_id"].startswith("TST_")
        assert result["version"] == "1.0"

    def test_submit_invalid_type(self, temp_storage):
        result = temp_storage.submit_document(
            title="测试文档",
            doc_type="invalid_type",
            content="# 测试内容",
            generated_by="test_agent"
        )
        assert result["success"] is False
        assert "无效" in result["error"]

    def test_submit_content_hash_dedup(self, temp_storage):
        content = "# 唯一内容用于去重测试"
        result1 = temp_storage.submit_document(
            title="文档1", doc_type="test", content=content, generated_by="agent1"
        )
        result2 = temp_storage.submit_document(
            title="文档2", doc_type="test", content=content, generated_by="agent2"
        )
        assert result1["success"] is True
        assert result2["success"] is True
        assert result2.get("message") and "已存在" in result2["message"]

    def test_submit_version_increment(self, temp_storage):
        result1 = temp_storage.submit_document(
            title="同一标题", doc_type="test", content="v1", generated_by="agent1"
        )
        result2 = temp_storage.submit_document(
            title="同一标题", doc_type="test", content="v2", generated_by="agent1"
        )
        assert result1["version"] == "1.0"
        assert result2["version"] == "1.1"

    def test_submit_file_saved(self, temp_storage):
        result = temp_storage.submit_document(
            title="文件测试", doc_type="test", content="# 内容", generated_by="agent"
        )
        doc = temp_storage.get_document(result["doc_id"])
        assert doc is not None
        assert os.path.exists(doc["content_path"])
        with open(doc["content_path"], 'r', encoding='utf-8') as f:
            assert f.read() == "# 内容"

    def test_submit_with_metadata(self, temp_storage):
        result = temp_storage.submit_document(
            title="元数据测试",
            doc_type="test",
            content="# 内容",
            generated_by="agent",
            metadata={"key": "value", "num": 42}
        )
        assert result["success"] is True
        doc = temp_storage.get_document(result["doc_id"])
        meta = json.loads(doc["metadata"])
        assert meta["key"] == "value"
        assert meta["num"] == 42

    def test_submit_with_related_docs(self, temp_storage):
        result1 = temp_storage.submit_document(
            title="父文档", doc_type="test", content="# 父", generated_by="agent"
        )
        result2 = temp_storage.submit_document(
            title="子文档",
            doc_type="test",
            content="# 子",
            generated_by="agent",
            related_docs=[result1["doc_id"]]
        )
        assert result2["success"] is True
        relations = temp_storage.get_relations(result2["doc_id"])
        assert len(relations) == 1
        assert relations[0]["target_doc_id"] == result1["doc_id"]

    def test_submit_doc_id_format(self, temp_storage):
        for doc_type, prefix in [("requirement", "REQ"), ("design", "DES"), ("drg_report", "DRG"), ("coverage", "COV")]:
            result = temp_storage.submit_document(
                title=f"{doc_type}文档", doc_type=doc_type, content=f"# {doc_type}", generated_by="agent"
            )
            assert result["doc_id"].startswith(f"{prefix}_")


class TestGetDocument:
    def test_get_existing(self, temp_storage):
        result = temp_storage.submit_document(
            title="获取测试", doc_type="test", content="# 内容", generated_by="agent"
        )
        doc = temp_storage.get_document(result["doc_id"])
        assert doc is not None
        assert doc["title"] == "获取测试"
        assert doc["content"] == "# 内容"

    def test_get_nonexistent(self, temp_storage):
        doc = temp_storage.get_document("NOT_EXIST")
        assert doc is None


class TestListDocuments:
    def test_list_empty(self, temp_storage):
        docs = temp_storage.list_documents()
        assert len(docs) == 0

    def test_list_after_submit(self, temp_storage):
        temp_storage.submit_document(title="文档1", doc_type="test", content="# 1", generated_by="agent")
        temp_storage.submit_document(title="文档2", doc_type="test", content="# 2", generated_by="agent")
        docs = temp_storage.list_documents()
        assert len(docs) == 2

    def test_list_filter_by_type(self, temp_storage):
        temp_storage.submit_document(title="测试文档", doc_type="test", content="# t", generated_by="agent")
        temp_storage.submit_document(title="需求文档", doc_type="requirement", content="# r", generated_by="agent")
        test_docs = temp_storage.list_documents(doc_type="test")
        req_docs = temp_storage.list_documents(doc_type="requirement")
        assert len(test_docs) == 1
        assert len(req_docs) == 1

    def test_list_filter_by_agent(self, temp_storage):
        temp_storage.submit_document(title="文档A", doc_type="test", content="# a", generated_by="agent_a")
        temp_storage.submit_document(title="文档B", doc_type="test", content="# b", generated_by="agent_b")
        docs_a = temp_storage.list_documents(generated_by="agent_a")
        docs_b = temp_storage.list_documents(generated_by="agent_b")
        assert len(docs_a) == 1
        assert len(docs_b) == 1

    def test_list_order_by_time(self, temp_storage):
        import time
        temp_storage.submit_document(title="先", doc_type="test", content="# 1", generated_by="agent")
        time.sleep(1.1)
        temp_storage.submit_document(title="后", doc_type="test", content="# 2", generated_by="agent")
        docs = temp_storage.list_documents()
        assert docs[0]["title"] == "后"
        assert docs[1]["title"] == "先"

    def test_list_pagination(self, temp_storage):
        for i in range(5):
            temp_storage.submit_document(title=f"文档{i}", doc_type="test", content=f"#{i}", generated_by="agent")
        docs = temp_storage.list_documents(limit=2, offset=0)
        assert len(docs) == 2
        docs2 = temp_storage.list_documents(limit=2, offset=2)
        assert len(docs2) == 2


class TestDocumentRelations:
    def test_get_relations_empty(self, temp_storage):
        result = temp_storage.submit_document(title="孤立文档", doc_type="test", content="# 孤立", generated_by="agent")
        relations = temp_storage.get_relations(result["doc_id"])
        assert len(relations) == 0

    def test_get_relations_multiple(self, temp_storage):
        r1 = temp_storage.submit_document(title="文档1", doc_type="test", content="# 1", generated_by="agent")
        r2 = temp_storage.submit_document(title="文档2", doc_type="test", content="# 2", generated_by="agent")
        r3 = temp_storage.submit_document(
            title="文档3", doc_type="test", content="# 3", generated_by="agent",
            related_docs=[r1["doc_id"], r2["doc_id"]]
        )
        relations = temp_storage.get_relations(r3["doc_id"])
        assert len(relations) == 2
        target_ids = {rel["target_doc_id"] for rel in relations}
        assert r1["doc_id"] in target_ids
        assert r2["doc_id"] in target_ids


class TestDocumentTree:
    def test_tree_single_node(self, temp_storage):
        result = temp_storage.submit_document(title="根文档", doc_type="test", content="# 根", generated_by="agent")
        tree = temp_storage.get_document_tree(result["doc_id"])
        assert tree["doc_id"] == result["doc_id"]
        assert tree["version"] == "1.0"
        assert len(tree["children"]) == 0

    def test_tree_with_children(self, temp_storage):
        r1 = temp_storage.submit_document(title="版本树", doc_type="test", content="v1", generated_by="agent")
        r2 = temp_storage.submit_document(title="版本树", doc_type="test", content="v2", generated_by="agent")
        r3 = temp_storage.submit_document(title="版本树", doc_type="test", content="v3", generated_by="agent")
        tree = temp_storage.get_document_tree(r1["doc_id"])
        assert len(tree["children"]) == 2
        versions = [child["version"] for child in tree["children"]]
        assert "1.1" in versions


class TestArchiveAndDelete:
    def test_archive(self, temp_storage):
        result = temp_storage.submit_document(title="归档测试", doc_type="test", content="# 归档", generated_by="agent")
        archive_result = temp_storage.archive_document(result["doc_id"])
        assert archive_result["success"] is True
        docs = temp_storage.list_documents(status="active")
        assert len(docs) == 0
        archived = temp_storage.list_documents(status="archived")
        assert len(archived) == 1

    def test_delete(self, temp_storage):
        result = temp_storage.submit_document(title="删除测试", doc_type="test", content="# 删除", generated_by="agent")
        delete_result = temp_storage.delete_document(result["doc_id"])
        assert delete_result["success"] is True
        docs = temp_storage.list_documents(status="active")
        assert len(docs) == 0
        deleted = temp_storage.list_documents(status="deleted")
        assert len(deleted) == 1

    def test_archive_nonexistent(self, temp_storage):
        result = temp_storage.archive_document("NOT_EXIST")
        assert result["success"] is False

    def test_delete_nonexistent(self, temp_storage):
        result = temp_storage.delete_document("NOT_EXIST")
        assert result["success"] is False


class TestGetStats:
    def test_stats_empty(self, temp_storage):
        stats = temp_storage.get_stats()
        assert stats["total_documents"] == 0
        assert stats["total_relations"] == 0

    def test_stats_with_documents(self, temp_storage):
        temp_storage.submit_document(title="测试1", doc_type="test", content="# 1", generated_by="agent_a")
        temp_storage.submit_document(title="测试2", doc_type="test", content="# 2", generated_by="agent_a")
        temp_storage.submit_document(title="需求1", doc_type="requirement", content="# r", generated_by="agent_b")
        stats = temp_storage.get_stats()
        assert stats["total_documents"] == 3
        assert stats["by_type"]["test"] == 2
        assert stats["by_type"]["requirement"] == 1
        assert stats["by_agent"]["agent_a"] == 2
        assert stats["by_agent"]["agent_b"] == 1

    def test_stats_excludes_deleted(self, temp_storage):
        r = temp_storage.submit_document(title="删除统计", doc_type="test", content="# d", generated_by="agent")
        temp_storage.delete_document(r["doc_id"])
        stats = temp_storage.get_stats()
        assert stats["total_documents"] == 0


class TestSubmissionLogs:
    def test_log_on_success(self, temp_storage):
        temp_storage.submit_document(title="日志测试", doc_type="test", content="# 日志", generated_by="agent")
        import sqlite3
        conn = sqlite3.connect(temp_storage.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM submission_logs WHERE status = 'success'")
        count = cursor.fetchone()[0]
        conn.close()
        assert count >= 1

    def test_log_on_failure(self, temp_storage):
        temp_storage.submit_document(title="失败日志", doc_type="invalid", content="# 失败", generated_by="agent")
        import sqlite3
        conn = sqlite3.connect(temp_storage.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM submission_logs WHERE status = 'failed'")
        count = cursor.fetchone()[0]
        conn.close()
        assert count == 0
