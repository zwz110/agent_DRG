import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from doc_submission_sdk import DocumentSubmissionClient


class DocAgentWithSubmission:
    """
    集成虚拟文档系统的文档生成智能体示例
    
    在生成文档后，自动提交到文档系统
    """
    
    def __init__(
        self,
        doc_server_url: str = "http://localhost:5000",
        api_key: str = None
    ):
        self.doc_client = DocumentSubmissionClient(
            server_url=doc_server_url,
            api_key=api_key,
            offline_cache=True
        )
    
    def submit_generated_document(
        self,
        doc_type: str,
        title: str,
        content: str,
        related_docs: list = None,
        metadata: dict = None
    ) -> dict:
        """
        提交生成的文档到文档系统
        
        Args:
            doc_type: 文档类型 (requirement/design/test/user_manual)
            title: 文档标题
            content: 文档内容
            related_docs: 关联文档 ID 列表
            metadata: 额外元数据
            
        Returns:
            提交结果
        """
        submission = self.doc_client.submit(
            title=title,
            doc_type=doc_type,
            content=content,
            generated_by="doc_agent",
            metadata=metadata or {},
            related_docs=related_docs or []
        )
        
        return {
            "doc_id": submission.doc_id,
            "version": submission.version,
            "status": submission.status,
            "message": submission.message,
            "error": submission.error
        }
    
    def submit_directory(
        self,
        directory: str,
        doc_type: str,
        related_docs: list = None
    ) -> list:
        """
        批量提交目录中的所有 Markdown 文档
        
        Args:
            directory: 文档目录
            doc_type: 文档类型
            related_docs: 关联文档 ID 列表
            
        Returns:
            提交结果列表
        """
        results = []
        
        if not os.path.isdir(directory):
            return [{"error": f"目录不存在：{directory}"}]
        
        for filename in sorted(os.listdir(directory)):
            if not filename.endswith(".md"):
                continue
            
            file_path = os.path.join(directory, filename)
            title = filename.replace(".md", "")
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            result = self.submit_generated_document(
                doc_type=doc_type,
                title=title,
                content=content,
                related_docs=related_docs
            )
            
            results.append({
                "file": filename,
                "doc_id": result.get("doc_id", ""),
                "status": result.get("status", "failed")
            })
        
        return results


if __name__ == "__main__":
    agent = DocAgentWithSubmission()
    
    part2_output = os.path.join(os.path.dirname(__file__), "..", "part_2", "output")
    
    if os.path.isdir(part2_output):
        print(f"批量提交 part_2 生成的文档...")
        results = agent.submit_directory(
            directory=part2_output,
            doc_type="design"
        )
        
        for r in results:
            print(f"  {r['file']}: {r['status']} (doc_id: {r['doc_id']})")
    else:
        print(f"part_2 输出目录不存在：{part2_output}")
        print("请先运行 part_2/main.py 生成文档")
