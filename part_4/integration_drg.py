import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_1"))
sys.path.insert(0, os.path.dirname(__file__))

import DRGRuleEngine
from doc_submission_sdk import DocumentSubmissionClient


class DRGAgentWithSubmission:
    """
    集成虚拟文档系统的 DRG 智能体示例
    
    在原有 DRG 分组功能基础上，自动将分组结果提交到文档系统
    """
    
    def __init__(
        self,
        rules_file: str,
        doc_server_url: str = "http://localhost:5000",
        api_key: str = None
    ):
        self.rule_engine = DRGRuleEngine.DRGRuleEngine(rules_file)
        self.doc_client = DocumentSubmissionClient(
            server_url=doc_server_url,
            api_key=api_key,
            offline_cache=True
        )
    
    def classify_and_submit(self, medical_record: dict) -> dict:
        """
        执行 DRG 分组并提交结果到文档系统
        
        Args:
            medical_record: 病历数据
            
        Returns:
            分组结果和提交结果
        """
        result, reasoning_steps, confidence = self.rule_engine.classify(medical_record)
        
        report = self._generate_report(result, reasoning_steps, confidence)
        
        submission = self.doc_client.submit(
            title=f"DRG 分组报告 - {result.get('group_code', 'unknown') if result else '未分组'}",
            doc_type="drg_report",
            content=report,
            generated_by="drg_agent",
            metadata={
                "group_code": result.get("group_code") if result else None,
                "confidence": confidence,
                "main_diagnosis": medical_record.get("main_diagnosis", "")
            },
            related_docs=[]
        )
        
        return {
            "result": result,
            "reasoning_steps": reasoning_steps,
            "confidence": confidence,
            "submission": {
                "doc_id": submission.doc_id,
                "version": submission.version,
                "status": submission.status
            }
        }
    
    def _generate_report(self, result, reasoning_steps, confidence) -> str:
        lines = []
        lines.append("# DRG 分组报告")
        lines.append("")
        
        if result:
            lines.append(f"- **分组结果**: {result.get('group_code', 'N/A')}")
            lines.append(f"- **分组名称**: {result.get('group_name', 'N/A')}")
            lines.append(f"- **置信度**: {confidence:.2f}")
        else:
            lines.append("- **分组结果**: 未找到匹配的 DRG 组")
            lines.append(f"- **置信度**: {confidence:.2f}")
        
        lines.append("")
        lines.append("## 推理过程")
        lines.append("")
        
        for i, step in enumerate(reasoning_steps, 1):
            lines.append(f"{i}. {step}")
        
        lines.append("")
        return "\n".join(lines)


if __name__ == "__main__":
    rules_file = os.path.join(os.path.dirname(__file__), "..", "part_1", "example_rules.json")
    
    if not os.path.exists(rules_file):
        print(f"规则文件不存在：{rules_file}")
        sys.exit(1)
    
    agent = DRGAgentWithSubmission(rules_file)
    
    test_record = {
        "main_diagnosis": "C16",
        "main_procedure": "43.7",
        "other_diagnoses": ["J96.0"],
        "age": 65
    }
    
    print("执行 DRG 分组并提交到文档系统...")
    output = agent.classify_and_submit(test_record)
    
    print(f"\n分组结果: {output['result']}")
    print(f"置信度: {output['confidence']:.2f}")
    print(f"提交状态: {output['submission']['status']}")
    if output['submission']['doc_id']:
        print(f"文档 ID: {output['submission']['doc_id']}")
        print(f"版本: {output['submission']['version']}")
