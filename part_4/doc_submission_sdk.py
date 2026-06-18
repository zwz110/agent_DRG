import os
import json
import time
import uuid
import glob
import requests
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict


@dataclass
class SubmissionResult:
    doc_id: str
    version: str
    status: str
    message: str = ""
    error: str = ""


class DocumentSubmissionClient:
    """
    统一文档提交客户端
    
    供各智能体（DRG/文档/测试）使用，提供：
    - 自动重试（指数退避）
    - 离线缓存（服务端不可用时缓存到本地）
    - 批量提交
    - 文档关联管理
    """
    
    def __init__(
        self,
        server_url: str = "http://localhost:5000",
        api_key: str = None,
        offline_cache: bool = True,
        retry_count: int = 3,
        cache_dir: str = None
    ):
        """
        初始化提交客户端
        
        Args:
            server_url: 虚拟文档系统服务端地址
            api_key: API 认证密钥
            offline_cache: 是否启用离线缓存
            retry_count: 重试次数
            cache_dir: 离线缓存目录（默认：./.doc_cache）
        """
        self.server_url = server_url.rstrip("/")
        self.api_key = api_key
        self.offline_cache = offline_cache
        self.retry_count = retry_count
        self.cache_dir = cache_dir or os.path.join(os.getcwd(), ".doc_cache")
        
        if self.offline_cache:
            os.makedirs(self.cache_dir, exist_ok=True)
    
    def submit(
        self,
        title: str,
        doc_type: str,
        content: str,
        generated_by: str,
        metadata: dict = None,
        related_docs: list = None
    ) -> SubmissionResult:
        """
        提交文档到虚拟文档系统
        
        Args:
            title: 文档标题
            doc_type: 文档类型 (requirement/design/test/drg_report/coverage)
            content: 文档内容（Markdown 文本）
            generated_by: 生成智能体标识
            metadata: 额外元数据
            related_docs: 关联文档 ID 列表
            
        Returns:
            SubmissionResult 提交结果
        """
        payload = {
            "title": title,
            "doc_type": doc_type,
            "content": content,
            "generated_by": generated_by,
            "metadata": metadata or {},
            "related_docs": related_docs or []
        }
        
        last_error = None
        
        for attempt in range(self.retry_count):
            try:
                headers = {}
                if self.api_key:
                    headers["Authorization"] = f"Bearer {self.api_key}"
                
                response = requests.post(
                    f"{self.server_url}/api/documents",
                    json=payload,
                    headers=headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return SubmissionResult(
                        doc_id=data.get("doc_id", ""),
                        version=data.get("version", "1.0"),
                        status="success",
                        message=data.get("message", "")
                    )
                else:
                    last_error = f"HTTP {response.status_code}: {response.text}"
                    
            except requests.exceptions.ConnectionError:
                last_error = "ConnectionError: 无法连接到服务端"
            except requests.exceptions.Timeout:
                last_error = "Timeout: 请求超时"
            except Exception as e:
                last_error = str(e)
            
            if attempt < self.retry_count - 1:
                wait_time = 2 ** attempt
                time.sleep(wait_time)
        
        # 所有重试失败
        if self.offline_cache:
            self._cache_offline(payload)
            message = "已缓存到本地，待服务端恢复后自动提交"
        else:
            message = ""
        
        return SubmissionResult(
            doc_id="",
            version="",
            status="failed",
            error=last_error,
            message=message
        )
    
    def submit_file(
        self,
        title: str,
        doc_type: str,
        file_path: str,
        generated_by: str,
        metadata: dict = None,
        related_docs: list = None
    ) -> SubmissionResult:
        """
        提交文件到虚拟文档系统
        
        Args:
            title: 文档标题
            doc_type: 文档类型
            file_path: 文件路径
            generated_by: 生成智能体标识
            metadata: 额外元数据
            related_docs: 关联文档 ID 列表
            
        Returns:
            SubmissionResult 提交结果
        """
        if not os.path.exists(file_path):
            return SubmissionResult(
                doc_id="", version="", status="failed",
                error=f"文件不存在：{file_path}"
            )
        
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        return self.submit(
            title=title,
            doc_type=doc_type,
            content=content,
            generated_by=generated_by,
            metadata=metadata,
            related_docs=related_docs
        )
    
    def batch_submit(self, documents: List[Dict]) -> List[SubmissionResult]:
        """
        批量提交文档
        
        Args:
            documents: 文档列表，每个元素包含 title/doc_type/content/generated_by 等字段
            
        Returns:
            提交结果列表
        """
        results = []
        for doc in documents:
            result = self.submit(**doc)
            results.append(result)
        return results
    
    def flush_cache(self) -> List[SubmissionResult]:
        """
        将离线缓存的文档批量提交到服务端
        
        Returns:
            提交结果列表
        """
        results = []
        cache_files = glob.glob(os.path.join(self.cache_dir, "*.json"))
        skipped = 0
        
        for cache_file in cache_files:
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    payload = json.load(f)
                
                # 过滤空内容缓存（直接删除不提交）
                content = payload.get("content", "")
                if not content or not content.strip():
                    os.remove(cache_file)
                    skipped += 1
                    continue
                
                # 先删除原始缓存文件，避免提交失败时 _cache_offline 重复缓存导致翻倍
                os.remove(cache_file)
                
                result = self.submit(**payload)
                
                results.append(result)
                
            except Exception as e:
                results.append(SubmissionResult(
                    doc_id="", version="", status="failed",
                    error=str(e)
                ))
        
        if skipped > 0:
            results.insert(0, SubmissionResult(
                doc_id="", version="", status="info",
                message=f"已清理 {skipped} 个空内容缓存文件"
            ))
        
        return results
    
    def get_cache_count(self) -> int:
        """获取离线缓存中的文档数量"""
        return len(glob.glob(os.path.join(self.cache_dir, "*.json")))
    
    def _cache_offline(self, payload: dict):
        """离线缓存提交失败的文档（过滤空内容）"""
        content = payload.get("content", "")
        if not content or not content.strip():
            return  # 不缓存空内容
        cache_file = os.path.join(self.cache_dir, f"{uuid.uuid4().hex[:12]}.json")
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    
    def query_documents(
        self,
        doc_type: str = None,
        generated_by: str = None,
        limit: int = 50
    ) -> List[Dict]:
        """
        查询文档列表
        
        Args:
            doc_type: 文档类型过滤
            generated_by: 生成智能体过滤
            limit: 返回数量限制
            
        Returns:
            文档列表
        """
        try:
            params = {}
            if doc_type:
                params["doc_type"] = doc_type
            if generated_by:
                params["generated_by"] = generated_by
            params["limit"] = limit
            
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            response = requests.get(
                f"{self.server_url}/api/documents",
                params=params,
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json().get("documents", [])
            else:
                return []
                
        except Exception:
            return []
    
    def get_document(self, doc_id: str) -> Optional[Dict]:
        """
        获取单个文档
        
        Args:
            doc_id: 文档 ID
            
        Returns:
            文档信息
        """
        try:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            response = requests.get(
                f"{self.server_url}/api/documents/{doc_id}",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return None
                
        except Exception:
            return None
    
    def get_relations(self, doc_id: str) -> List[Dict]:
        """
        获取文档关联关系
        
        Args:
            doc_id: 文档 ID
            
        Returns:
            关联关系列表
        """
        try:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            response = requests.get(
                f"{self.server_url}/api/documents/{doc_id}/relations",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json().get("relations", [])
            else:
                return []
                
        except Exception:
            return []
    
    def get_stats(self) -> Dict:
        """
        获取文档系统统计信息
        
        Returns:
            统计信息
        """
        try:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            response = requests.get(
                f"{self.server_url}/api/stats",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {}
                
        except Exception:
            return {}
