import os
import json
import hashlib
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict


@dataclass
class DocumentRecord:
    id: int
    doc_id: str
    title: str
    doc_type: str
    generated_by: str
    version: str
    parent_doc_id: Optional[str]
    content_path: str
    content_hash: str
    upload_time: str
    metadata: str
    status: str


VALID_DOC_TYPES = {"requirement", "design", "test", "drg_report", "coverage", "other"}
VALID_STATUSES = {"active", "archived", "deleted"}


class DocumentStorage:
    """
    文档存储引擎
    
    使用 SQLite 管理文档元数据，文件系统存储文档内容
    """
    
    def __init__(self, db_path: str = None, storage_dir: str = None):
        """
        初始化存储引擎
        
        Args:
            db_path: SQLite 数据库路径
            storage_dir: 文档内容存储目录
        """
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.db_path = db_path or os.path.join(base_dir, "doc_repository.db")
        self.storage_dir = storage_dir or os.path.join(base_dir, "doc_files")
        
        os.makedirs(self.storage_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        self._init_database()
    
    def _init_database(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id VARCHAR(50) UNIQUE NOT NULL,
                title VARCHAR(200) NOT NULL,
                doc_type VARCHAR(20) NOT NULL,
                generated_by VARCHAR(50) NOT NULL,
                version VARCHAR(10) DEFAULT '1.0',
                parent_doc_id VARCHAR(50),
                content_path TEXT NOT NULL,
                content_hash VARCHAR(64),
                upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT,
                status VARCHAR(20) DEFAULT 'active',
                CHECK (doc_type IN ('requirement', 'design', 'test', 'drg_report', 'coverage', 'other')),
                CHECK (status IN ('active', 'archived', 'deleted'))
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS document_relations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_doc_id VARCHAR(50) NOT NULL,
                target_doc_id VARCHAR(50) NOT NULL,
                relation_type VARCHAR(20) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (source_doc_id) REFERENCES documents(doc_id),
                FOREIGN KEY (target_doc_id) REFERENCES documents(doc_id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS submission_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id VARCHAR(50),
                generated_by VARCHAR(50),
                action VARCHAR(20),
                status VARCHAR(20),
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        conn.commit()
        conn.close()
    
    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _generate_doc_id(self, doc_type: str) -> str:
        """生成唯一文档 ID"""
        type_prefix = {
            "requirement": "REQ",
            "design": "DES",
            "test": "TST",
            "drg_report": "DRG",
            "coverage": "COV",
            "other": "DOC"
        }.get(doc_type, "DOC")
        
        date_str = datetime.now().strftime("%Y%m%d")
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM documents WHERE doc_id LIKE ?",
            (f"{type_prefix}_{date_str}_%",)
        )
        count = cursor.fetchone()[0]
        conn.close()
        
        seq = str(count + 1).zfill(3)
        return f"{type_prefix}_{date_str}_{seq}"
    
    def _compute_hash(self, content: str) -> str:
        """计算内容哈希"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    def _save_content(self, doc_id: str, content: str) -> str:
        """保存文档内容到文件系统"""
        date_str = datetime.now().strftime("%Y/%m/%d")
        dir_path = os.path.join(self.storage_dir, date_str)
        os.makedirs(dir_path, exist_ok=True)
        
        file_name = f"{doc_id}.md"
        file_path = os.path.join(dir_path, file_name)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return file_path
    
    def submit_document(
        self,
        title: str,
        doc_type: str,
        content: str,
        generated_by: str,
        metadata: dict = None,
        related_docs: list = None
    ) -> Dict[str, Any]:
        """
        提交文档
        
        Args:
            title: 文档标题
            doc_type: 文档类型
            content: 文档内容
            generated_by: 生成智能体
            metadata: 元数据
            related_docs: 关联文档列表
            
        Returns:
            提交结果
        """
        if doc_type not in VALID_DOC_TYPES:
            return {"success": False, "error": f"无效的文档类型：{doc_type}"}
        
        content_hash = self._compute_hash(content)
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                "SELECT doc_id, version FROM documents WHERE content_hash = ? AND status = 'active'",
                (content_hash,)
            )
            existing = cursor.fetchone()
            
            if existing:
                conn.close()
                return {
                    "success": True,
                    "doc_id": existing["doc_id"],
                    "version": existing["version"],
                    "message": "文档已存在（内容相同），返回已有文档 ID"
                }
            
            doc_id = self._generate_doc_id(doc_type)
            content_path = self._save_content(doc_id, content)
            
            parent_doc_id = None
            version = "1.0"
            
            cursor.execute(
                "SELECT doc_id, version FROM documents WHERE title = ? AND generated_by = ? AND status = 'active' ORDER BY upload_time DESC LIMIT 1",
                (title, generated_by)
            )
            prev_doc = cursor.fetchone()
            
            if prev_doc:
                parent_doc_id = prev_doc["doc_id"]
                prev_version = prev_doc["version"]
                try:
                    major, minor = prev_version.split(".")
                    version = f"{major}.{int(minor) + 1}"
                except (ValueError, AttributeError):
                    version = "1.0"
            
            metadata_json = json.dumps(metadata, ensure_ascii=False) if metadata else "{}"
            
            cursor.execute("""
                INSERT INTO documents 
                (doc_id, title, doc_type, generated_by, version, parent_doc_id, content_path, content_hash, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (doc_id, title, doc_type, generated_by, version, parent_doc_id, content_path, content_hash, metadata_json))
            
            if related_docs:
                for related_id in related_docs:
                    cursor.execute("""
                        INSERT INTO document_relations (source_doc_id, target_doc_id, relation_type)
                        VALUES (?, ?, 'references')
                    """, (doc_id, related_id))
            
            cursor.execute("""
                INSERT INTO submission_logs (doc_id, generated_by, action, status)
                VALUES (?, ?, 'submit', 'success')
            """, (doc_id, generated_by))
            
            conn.commit()
            
            return {
                "success": True,
                "doc_id": doc_id,
                "version": version,
                "message": "文档提交成功"
            }
            
        except Exception as e:
            conn.rollback()
            cursor.execute("""
                INSERT INTO submission_logs (doc_id, generated_by, action, status, error_message)
                VALUES (?, ?, 'submit', 'failed', ?)
            """, (None, generated_by, str(e)))
            conn.commit()
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    def get_document(self, doc_id: str) -> Optional[Dict]:
        """获取单个文档"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return None
        
        doc = dict(row)
        
        content_path = doc.get("content_path", "")
        if os.path.exists(content_path):
            with open(content_path, 'r', encoding='utf-8') as f:
                doc["content"] = f.read()
        
        return doc
    
    def list_documents(
        self,
        doc_type: str = None,
        generated_by: str = None,
        status: str = "active",
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict]:
        """查询文档列表"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        query = "SELECT * FROM documents WHERE 1=1"
        params = []
        
        if doc_type:
            query += " AND doc_type = ?"
            params.append(doc_type)
        
        if generated_by:
            query += " AND generated_by = ?"
            params.append(generated_by)
        
        if status:
            query += " AND status = ?"
            params.append(status)
        
        query += " ORDER BY upload_time DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_relations(self, doc_id: str) -> List[Dict]:
        """获取文档关联关系"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT dr.*, d.title as target_title, d.doc_type as target_type
            FROM document_relations dr
            LEFT JOIN documents d ON dr.target_doc_id = d.doc_id
            WHERE dr.source_doc_id = ?
        """, (doc_id,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_document_tree(self, doc_id: str) -> Dict:
        """获取文档版本树"""
        doc = self.get_document(doc_id)
        if not doc:
            return {}
        
        tree = {
            "doc_id": doc_id,
            "title": doc["title"],
            "version": doc["version"],
            "children": []
        }
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT doc_id, version, title FROM documents WHERE parent_doc_id = ? ORDER BY upload_time",
            (doc_id,)
        )
        children = cursor.fetchall()
        conn.close()
        
        for child in children:
            child_dict = dict(child)
            child_tree = self.get_document_tree(child_dict["doc_id"])
            tree["children"].append(child_tree)
        
        return tree
    
    def archive_document(self, doc_id: str) -> Dict:
        """归档文档"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("UPDATE documents SET status = 'archived' WHERE doc_id = ?", (doc_id,))
        affected = cursor.rowcount
        conn.commit()
        conn.close()
        
        if affected == 0:
            return {"success": False, "error": "文档不存在"}
        
        return {"success": True, "message": "文档已归档"}
    
    def delete_document(self, doc_id: str) -> Dict:
        """软删除文档"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("UPDATE documents SET status = 'deleted' WHERE doc_id = ?", (doc_id,))
        affected = cursor.rowcount
        conn.commit()
        conn.close()
        
        if affected == 0:
            return {"success": False, "error": "文档不存在"}
        
        return {"success": True, "message": "文档已删除"}
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) as total FROM documents WHERE status = 'active'")
        total = cursor.fetchone()["total"]
        
        cursor.execute("SELECT doc_type, COUNT(*) as count FROM documents WHERE status = 'active' GROUP BY doc_type")
        by_type = {row["doc_type"]: row["count"] for row in cursor.fetchall()}
        
        cursor.execute("SELECT generated_by, COUNT(*) as count FROM documents WHERE status = 'active' GROUP BY generated_by")
        by_agent = {row["generated_by"]: row["count"] for row in cursor.fetchall()}
        
        cursor.execute("SELECT COUNT(*) as total FROM document_relations")
        relations = cursor.fetchone()["total"]
        
        conn.close()
        
        return {
            "total_documents": total,
            "by_type": by_type,
            "by_agent": by_agent,
            "total_relations": relations
        }
