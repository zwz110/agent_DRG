import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from doc_submission_sdk import DocumentSubmissionClient


class TestAgentWithSubmission:
    """
    集成虚拟文档系统的测试用例生成智能体示例
    
    在生成测试用例和报告后，自动提交到文档系统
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
    
    def submit_test_report(
        self,
        report_content: str,
        test_code_content: str = None,
        related_docs: list = None,
        metadata: dict = None
    ) -> dict:
        """
        提交测试报告到文档系统
        
        Args:
            report_content: 测试报告内容
            test_code_content: 测试代码内容（可选）
            related_docs: 关联文档 ID 列表
            metadata: 额外元数据
            
        Returns:
            提交结果
        """
        submission = self.doc_client.submit(
            title="DRG 系统测试报告",
            doc_type="test",
            content=report_content,
            generated_by="test_agent",
            metadata=metadata or {},
            related_docs=related_docs or []
        )
        
        result = {
            "report": {
                "doc_id": submission.doc_id,
                "version": submission.version,
                "status": submission.status
            }
        }
        
        if test_code_content:
            code_submission = self.doc_client.submit(
                title="DRG 系统测试代码",
                doc_type="test",
                content=test_code_content,
                generated_by="test_agent",
                metadata={"file_type": "pytest_code"},
                related_docs=[submission.doc_id] if submission.doc_id else []
            )
            
            result["code"] = {
                "doc_id": code_submission.doc_id,
                "version": code_submission.version,
                "status": code_submission.status
            }
        
        return result
    
    def submit_directory(
        self,
        directory: str,
        related_docs: list = None
    ) -> list:
        """
        批量提交测试输出目录中的所有文档
        
        Args:
            directory: 测试输出目录
            related_docs: 关联文档 ID 列表
            
        Returns:
            提交结果列表
        """
        results = []
        
        if not os.path.isdir(directory):
            return [{"error": f"目录不存在：{directory}"}]
        
        for filename in sorted(os.listdir(directory)):
            if not filename.endswith(".md") and not filename.endswith(".py"):
                continue
            
            file_path = os.path.join(directory, filename)
            title = filename
            
            if filename.endswith(".md"):
                doc_type = "test"
            else:
                doc_type = "test"
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            submission = self.doc_client.submit(
                title=title,
                doc_type=doc_type,
                content=content,
                generated_by="test_agent",
                metadata={"file_type": "test_output"},
                related_docs=related_docs or []
            )
            
            results.append({
                "file": filename,
                "doc_id": submission.doc_id,
                "status": submission.status
            })
        
        return results


if __name__ == "__main__":
    agent = TestAgentWithSubmission()
    
    part3_output = os.path.join(os.path.dirname(__file__), "..", "part_3", "output")
    
    if os.path.isdir(part3_output):
        print(f"批量提交 part_3 生成的测试文档...")
        results = agent.submit_directory(
            directory=part3_output
        )
        
        for r in results:
            print(f"  {r['file']}: {r['status']} (doc_id: {r['doc_id']})")
    else:
        print(f"part_3 输出目录不存在：{part3_output}")
        print("请先运行 part_3/main.py 生成测试用例")
