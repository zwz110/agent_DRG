import re
from typing import Dict, List, Any


class DocumentValidator:
    """
    文档质量校验器
    
    功能：
    1. 检查文档是否包含必需的章节
    2. 检查文档格式规范性
    3. 检查文档内容完整性
    4. 检查模糊词汇使用
    5. 检查表格格式
    """
    
    def __init__(self):
        # 各文档类型的必需章节
        self.required_sections = {
            "requirements": [
                "系统概述",
                "功能需求",
                "非功能需求",
                "输入输出规范",
                "用例说明"
            ],
            "architecture": [
                "系统架构概述",
                "模块设计",
                "类设计",
                "接口设计",
                "数据流设计",
                "技术栈"
            ],
            "test": [
                "测试策略",
                "测试环境",
                "单元测试",
                "集成测试",
                "系统测试",
                "测试用例表"
            ],
            "user_manual": [
                "系统简介",
                "快速开始",
                "功能说明",
                "配置说明",
                "常见问题"
            ]
        }
        
        # 模糊词汇列表
        self.vague_words = [
            "大概", "可能", "也许", "或许", "差不多",
            "基本上", "一般", "通常", "往往", "常常",
            "等等", "之类", "诸如此类"
        ]
    
    def validate(self, content: str, doc_type: str) -> Dict[str, Any]:
        """
        校验文档质量
        
        Args:
            content: 文档内容
            doc_type: 文档类型
            
        Returns:
            校验结果字典
        """
        issues = []
        warnings = []
        
        # 1. 检查必需章节
        section_issues = self._check_required_sections(content, doc_type)
        issues.extend(section_issues)
        
        # 2. 检查模糊词汇
        vague_issues = self._check_vague_words(content)
        warnings.extend(vague_issues)
        
        # 3. 检查表格格式
        table_issues = self._check_table_format(content, doc_type)
        warnings.extend(table_issues)
        
        # 4. 检查代码块格式
        code_issues = self._check_code_blocks(content)
        warnings.extend(code_issues)
        
        # 5. 检查文档长度
        length_issues = self._check_document_length(content, doc_type)
        warnings.extend(length_issues)
        
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "score": self._calculate_score(content, doc_type, issues, warnings)
        }
    
    def _check_required_sections(self, content: str, doc_type: str) -> List[str]:
        """检查是否包含所有必需章节"""
        issues = []
        
        if doc_type not in self.required_sections:
            return issues
        
        required = self.required_sections[doc_type]
        
        for section in required:
            # 检查是否包含该章节标题（支持多种 Markdown 标题格式）
            patterns = [
                rf"#+\s*{re.escape(section)}",
                rf"#+\s*\d+[\.\、]\s*{re.escape(section)}",
                rf"#+\s*{re.escape(section)}\s*\d*"
            ]
            
            found = False
            for pattern in patterns:
                if re.search(pattern, content):
                    found = True
                    break
            
            if not found:
                issues.append(f"缺少必需章节：{section}")
        
        return issues
    
    def _check_vague_words(self, content: str) -> List[str]:
        """检查模糊词汇使用"""
        warnings = []
        
        for word in self.vague_words:
            if word in content:
                # 找到所有出现位置
                positions = []
                start = 0
                while True:
                    pos = content.find(word, start)
                    if pos == -1:
                        break
                    positions.append(pos)
                    start = pos + len(word)
                
                if positions:
                    warnings.append(f'发现模糊词汇"{word}"（出现 {len(positions)} 次），建议使用更精确的表述')
        
        return warnings
    
    def _check_table_format(self, content: str, doc_type: str) -> List[str]:
        """检查表格格式"""
        warnings = []
        
        # 查找所有表格
        table_pattern = r'\|[^|]+\|[^|]+\|'
        tables = re.findall(table_pattern, content)
        
        if tables:
            # 检查表格是否有分隔行
            separator_pattern = r'\|[\s\-:]+\|'
            separators = re.findall(separator_pattern, content)
            
            if len(tables) > 0 and len(separators) == 0:
                warnings.append("发现表格但缺少分隔行，表格格式可能不正确")
        
        return warnings
    
    def _check_code_blocks(self, content: str) -> List[str]:
        """检查代码块格式"""
        warnings = []
        
        # 检查代码块是否有语言标识
        code_block_pattern = r'```(\w*)'
        code_blocks = re.findall(code_block_pattern, content)
        
        for lang in code_blocks:
            if not lang:
                warnings.append("发现未指定语言的代码块，建议添加语言标识（如 ```python）")
        
        return warnings
    
    def _check_document_length(self, content: str, doc_type: str) -> List[str]:
        """检查文档长度"""
        warnings = []
        
        min_lengths = {
            "requirements": 1000,
            "architecture": 1500,
            "test": 1500,
            "user_manual": 1000
        }
        
        min_length = min_lengths.get(doc_type, 500)
        
        if len(content) < min_length:
            warnings.append(f"文档长度过短（{len(content)} 字符），建议至少 {min_length} 字符")
        
        return warnings
    
    def _calculate_score(
        self, 
        content: str, 
        doc_type: str, 
        issues: List[str], 
        warnings: List[str]
    ) -> float:
        """
        计算文档质量分数（0-100）
        
        Args:
            content: 文档内容
            doc_type: 文档类型
            issues: 问题列表
            warnings: 警告列表
            
        Returns:
            质量分数（0-100）
        """
        score = 100.0
        
        # 每个问题扣 10 分
        score -= len(issues) * 10
        
        # 每个警告扣 2 分
        score -= len(warnings) * 2
        
        # 文档长度奖励
        if len(content) > 2000:
            score += 5
        
        # 确保分数在 0-100 范围内
        return max(0.0, min(100.0, score))
    
    def get_validation_report(self, validation_result: Dict[str, Any]) -> str:
        """
        生成校验报告
        
        Args:
            validation_result: 校验结果字典
            
        Returns:
            格式化的校验报告
        """
        lines = []
        lines.append("=" * 60)
        lines.append("文档校验报告")
        lines.append("=" * 60)
        lines.append("")
        
        # 总体评分
        score = validation_result.get("score", 0)
        lines.append(f"质量评分：{score:.1f}/100")
        
        if validation_result.get("valid", False):
            lines.append("校验状态：通过")
        else:
            lines.append("校验状态：未通过")
        
        lines.append("")
        
        # 问题列表
        issues = validation_result.get("issues", [])
        if issues:
            lines.append("【问题】（必须修复）")
            for issue in issues:
                lines.append(f"  - {issue}")
            lines.append("")
        
        # 警告列表
        warnings = validation_result.get("warnings", [])
        if warnings:
            lines.append("【警告】（建议优化）")
            for warning in warnings:
                lines.append(f"  - {warning}")
            lines.append("")
        
        if not issues and not warnings:
            lines.append("文档质量良好，未发现明显问题。")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)


if __name__ == "__main__":
    # 示例用法
    validator = DocumentValidator()
    
    # 测试文档
    test_doc = """
# 需求分析文档

## 1. 系统概述

本系统是一个 DRG 智能分组系统。

## 2. 功能需求

| 功能编号 | 功能名称 | 功能描述 | 优先级 | 验收标准 |
|---------|---------|---------|-------|---------|
| F001 | 病历解析 | 解析自然语言病历 | 高 | 能够正确解析 |

## 3. 非功能需求

性能要求：响应时间小于 2 秒。

## 4. 输入输出规范

输入：JSON 格式病历数据。
输出：DRG 分组结果。

## 5. 用例说明

用例 1：病历解析
前置条件：系统已启动。
主流程：
1. 输入病历
2. 系统解析
3. 输出结果
后置条件：无。
"""
    
    result = validator.validate(test_doc, "requirements")
    print(validator.get_validation_report(result))
