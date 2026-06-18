import os
import json
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from code_analyzer import CodeAnalyzer
from prompt_templates import (
    REQUIREMENTS_DOC_PROMPT,
    ARCHITECTURE_DOC_PROMPT,
    TEST_DOC_PROMPT,
    USER_MANUAL_PROMPT,
    OVERALL_REQUIREMENTS_ANALYSIS_PROMPT,
    OVERALL_REQUIREMENTS_GENERATION_PROMPT
)
from document_validator import DocumentValidator


class DocumentGeneratorAgent:
    """
    文档生成智能体
    
    功能：
    1. 接收代码结构和系统描述
    2. 分步生成各类文档（需求、架构、测试、用户手册）
    3. 自动校验生成的文档质量
    4. 输出符合规范的 Markdown 文档
    
    架构：单智能体 + 分步生成 + 自检机制
    """
    
    def __init__(self, llm=None, model_type: str = "tongyi", verbose: bool = True):
        """
        初始化文档生成智能体
        
        Args:
            llm: 大语言模型实例（可选，如不提供则自动创建）
            model_type: 模型类型 ("tongyi" 或 "openai")
            verbose: 是否输出详细信息
        """
        self.verbose = verbose
        self.llm = llm or self._create_llm(model_type)
        self.validator = DocumentValidator()
        self.code_analyzer = CodeAnalyzer()
        
        # 文档模板映射
        self.doc_templates = {
            "requirements": REQUIREMENTS_DOC_PROMPT,
            "architecture": ARCHITECTURE_DOC_PROMPT,
            "test": TEST_DOC_PROMPT,
            "user_manual": USER_MANUAL_PROMPT,
            "overall_requirements": OVERALL_REQUIREMENTS_GENERATION_PROMPT
        }
    
    def _create_llm(self, model_type: str):
        """创建 LLM 实例"""
        load_dotenv()
        
        if model_type == "tongyi":
            return ChatOpenAI(
                model="qwen3.6-plus",
                temperature=0.3,
                api_key=os.getenv("DASHSCOPE_API_KEY"),
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                max_tokens=16000
            )
        elif model_type == "openai":
            return ChatOpenAI(
                model="gpt-4",
                temperature=0.3,
                api_key=os.getenv("OPENAI_API_KEY"),
                max_tokens=4000
            )
        else:
            raise ValueError(f"不支持的模型类型：{model_type}")
    
    def _log(self, message: str):
        """日志输出"""
        if self.verbose:
            print(message)
    
    def analyze_code(self, source_path: str) -> str:
        """
        分析源代码并返回结构化表示
        
        Args:
            source_path: 源代码文件或目录路径
            
        Returns:
            代码结构的 JSON 字符串
        """
        self._log(f"\n[步骤 1/5] 分析源代码：{source_path}")
        
        if os.path.isfile(source_path):
            self.code_analyzer.analyze_file(source_path)
        elif os.path.isdir(source_path):
            self.code_analyzer.analyze_directory(source_path)
        else:
            raise FileNotFoundError(f"路径不存在：{source_path}")
        
        code_structure = self.code_analyzer.to_json()
        
        self._log(f"  - 分析了 {len(self.code_analyzer.modules)} 个文件")
        self._log(f"  - 代码结构长度：{len(code_structure)} 字符")
        
        return code_structure
    
    def generate_document(
        self, 
        doc_type: str, 
        code_structure: str, 
        system_description: str
    ) -> str:
        """
        生成指定类型的文档
        
        Args:
            doc_type: 文档类型 ("requirements", "architecture", "test", "user_manual", "overall_requirements")
            code_structure: 代码结构的 JSON 字符串
            system_description: 系统描述文本
            
        Returns:
            生成的文档内容（Markdown 格式）
        """
        if doc_type not in self.doc_templates:
            raise ValueError(f"不支持的文档类型：{doc_type}。支持的类型：{list(self.doc_templates.keys())}")
        
        if doc_type == "overall_requirements":
            return self._generate_overall_requirements(code_structure, system_description)
        
        template = self.doc_templates[doc_type]
        
        prompt = template.format(
            code_structure=code_structure,
            system_description=system_description
        )
        
        self._log(f"\n[生成 {doc_type} 文档]")
        self._log(f"  - Prompt 长度：{len(prompt)} 字符")
        
        # 尝试生成，最多重试 1 次
        for attempt in range(2):
            response = self.llm.invoke([
                SystemMessage(content="你是一个专业的技术文档生成助手。"),
                HumanMessage(content=prompt)
            ])
            
            content = response.content.strip() if response.content else ""
            
            if content.startswith("```markdown"):
                content = content[11:]
            if content.endswith("```"):
                content = content[:-3]
            
            if content:
                break
            self._log(f"  - 第 {attempt + 1} 次生成内容为空，重试中...")
        
        self._log(f"  - 生成文档长度：{len(content)} 字符")
        
        return content
    
    def _generate_overall_requirements(self, code_structure: str, system_description: str) -> str:
        """
        双层 Prompt 流水线生成整体需求文档
        
        Stage 1: 代码分析 -> JSON 结构化数据
        Stage 2: JSON 数据 -> Markdown 文档
        """
        self._log(f"\n[生成 overall_requirements 文档 - 双层流水线]")
        
        # Stage 1: 分析
        self._log(f"  [Stage 1/2] 代码分析...")
        analysis_prompt = OVERALL_REQUIREMENTS_ANALYSIS_PROMPT.replace(
            "{code_structure}", code_structure
        ).replace(
            "{system_description}", system_description
        )
        
        analysis_response = self.llm.invoke([
            SystemMessage(content="你是一个资深的系统架构师与代码分析专家。"),
            HumanMessage(content=analysis_prompt)
        ])
        
        analysis_result = analysis_response.content.strip()
        
        if analysis_result.startswith("```json"):
            analysis_result = analysis_result[7:]
        if analysis_result.startswith("```"):
            analysis_result = analysis_result[3:]
        if analysis_result.endswith("```"):
            analysis_result = analysis_result[:-3]
        
        self._log(f"  - 分析结果长度：{len(analysis_result)} 字符")
        
        # Stage 2: 生成
        self._log(f"  [Stage 2/2] 文档生成...")
        generation_prompt = OVERALL_REQUIREMENTS_GENERATION_PROMPT.replace(
            "{analysis_result}", analysis_result
        ).replace(
            "{system_description}", system_description
        )
        
        self._log(f"  - 生成 Prompt 长度：{len(generation_prompt)} 字符")
        
        generation_response = self.llm.invoke([
            SystemMessage(content="你是一个资深的系统架构师、产品经理与医疗信息化分析师。"),
            HumanMessage(content=generation_prompt)
        ])
        
        content = generation_response.content.strip()
        
        if content.startswith("```markdown"):
            content = content[11:]
        if content.endswith("```"):
            content = content[:-3]
        
        self._log(f"  - 生成文档长度：{len(content)} 字符")
        
        return content
    
    def generate_all_documents(
        self, 
        source_path: str, 
        system_description: str,
        doc_types: List[str] = None
    ) -> Dict[str, str]:
        """
        生成所有类型的文档
        
        Args:
            source_path: 源代码文件或目录路径
            system_description: 系统描述文本
            doc_types: 要生成的文档类型列表（默认生成全部）
            
        Returns:
            文档类型到文档内容的映射
        """
        if doc_types is None:
            doc_types = [k for k in self.doc_templates.keys() if k != "overall_requirements"]
        
        # 步骤 1: 分析代码
        code_structure = self.analyze_code(source_path)
        
        # 步骤 2-4: 分步生成文档
        documents = {}
        
        for doc_type in doc_types:
            if doc_type not in self.doc_templates:
                self._log(f"  [跳过] 不支持的文档类型：{doc_type}")
                continue
            
            try:
                content = self.generate_document(doc_type, code_structure, system_description)
                documents[doc_type] = content
                
                # 步骤 5: 校验文档
                validation_result = self.validator.validate(content, doc_type)
                
                if validation_result["valid"]:
                    self._log(f"  [通过] 文档校验通过")
                else:
                    self._log(f"  [警告] 文档校验发现问题：")
                    for issue in validation_result["issues"]:
                        self._log(f"    - {issue}")
                
            except Exception as e:
                self._log(f"  [错误] 生成 {doc_type} 文档失败：{e}")
                documents[doc_type] = f"# 生成失败\n\n错误信息：{str(e)}"
        
        return documents
    
    def save_documents(
        self, 
        documents: Dict[str, str], 
        output_dir: str
    ) -> List[str]:
        """
        保存生成的文档到文件
        
        Args:
            documents: 文档类型到内容的映射
            output_dir: 输出目录
            
        Returns:
            保存的文件路径列表
        """
        os.makedirs(output_dir, exist_ok=True)
        
        file_paths = []
        
        doc_name_map = {
            "requirements": "需求分析文档",
            "architecture": "架构设计文档",
            "test": "测试文档",
            "user_manual": "用户手册"
        }
        
        for doc_type, content in documents.items():
            file_name = f"{doc_name_map.get(doc_type, doc_type)}.md"
            file_path = os.path.join(output_dir, file_name)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            file_paths.append(file_path)
            self._log(f"  [保存] {file_path}")
        
        return file_paths
    
    def generate_and_save(
        self,
        source_path: str,
        system_description: str,
        output_dir: str,
        doc_types: List[str] = None
    ) -> Dict[str, str]:
        """
        一键生成并保存所有文档
        
        Args:
            source_path: 源代码文件或目录路径
            system_description: 系统描述文本
            output_dir: 输出目录
            doc_types: 要生成的文档类型列表（默认生成全部）
            
        Returns:
            文档类型到文件路径的映射
        """
        self._log("=" * 60)
        self._log("开始生成文档")
        self._log("=" * 60)
        
        # 生成文档
        documents = self.generate_all_documents(source_path, system_description, doc_types)
        
        # 保存文档
        file_paths = self.save_documents(documents, output_dir)
        
        self._log("\n" + "=" * 60)
        self._log("文档生成完成")
        self._log("=" * 60)
        
        # 返回类型到路径的映射
        doc_name_map = {
            "requirements": "需求分析文档",
            "architecture": "架构设计文档",
            "test": "测试文档",
            "user_manual": "用户手册"
        }
        
        result = {}
        for doc_type, file_path in zip(documents.keys(), file_paths):
            result[doc_name_map.get(doc_type, doc_type)] = file_path
        
        return result
    
    def save_and_submit(
        self,
        documents: Dict[str, str],
        output_dir: str,
        doc_server_url: str = "http://localhost:5000",
        api_key: str = None,
        related_docs: List[str] = None
    ) -> Dict[str, Any]:
        """
        保存文档到本地并提交到虚拟文档系统
        
        Args:
            documents: 文档类型到内容的映射
            output_dir: 本地输出目录
            doc_server_url: 虚拟文档系统服务端地址
            api_key: API 认证密钥
            related_docs: 关联文档 ID 列表
            
        Returns:
            包含本地路径和提交结果的字典
        """
        # 步骤 1: 保存到本地
        file_paths = self.save_documents(documents, output_dir)
        
        # 步骤 2: 提交到文档系统
        submission_results = {}
        
        try:
            import sys
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_4"))
            from doc_submission_sdk import DocumentSubmissionClient
            
            client = DocumentSubmissionClient(
                server_url=doc_server_url,
                api_key=api_key,
                offline_cache=True
            )
            
            doc_type_map = {
                "requirements": "requirement",
                "architecture": "design",
                "test": "test",
                "user_manual": "other"
            }
            
            for doc_type, content in documents.items():
                server_doc_type = doc_type_map.get(doc_type, "other")
                
                result = client.submit(
                    title=f"{doc_type}文档",
                    doc_type=server_doc_type,
                    content=content,
                    generated_by="Document_Agent",
                    metadata={
                        "doc_type_original": doc_type,
                        "content_length": len(content)
                    },
                    related_docs=related_docs
                )
                
                submission_results[doc_type] = {
                    "doc_id": result.doc_id,
                    "version": result.version,
                    "status": result.status,
                    "message": result.message
                }
                
        except Exception as e:
            self._log(f"  [警告] 提交到文档系统失败：{e}")
            for doc_type in documents.keys():
                submission_results[doc_type] = {
                    "status": "failed",
                    "error": str(e)
                }
        
        return {
            "local_paths": dict(zip(documents.keys(), file_paths)),
            "submissions": submission_results
        }


def create_document_agent(
    source_path: str = None,
    system_description: str = None,
    output_dir: str = None,
    model_type: str = "tongyi",
    verbose: bool = True
) -> DocumentGeneratorAgent:
    """
    创建并运行文档生成智能体的便捷函数
    
    Args:
        source_path: 源代码文件或目录路径
        system_description: 系统描述文本
        output_dir: 输出目录
        model_type: 模型类型
        verbose: 是否输出详细信息
        
    Returns:
        DocumentGeneratorAgent 实例
    """
    agent = DocumentGeneratorAgent(model_type=model_type, verbose=verbose)
    
    if source_path and system_description and output_dir:
        agent.generate_and_save(source_path, system_description, output_dir)
    
    return agent


if __name__ == "__main__":
    import sys
    
    # 添加 part_4 路径用于提交 SDK
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_4"))
    
    # 示例用法
    print("文档生成智能体 - 示例")
    print("=" * 60)
    
    # 配置
    part1_dir = os.path.join(os.path.dirname(__file__), "..", "part_1")
    output_dir = os.path.join(os.path.dirname(__file__), "output")
    
    system_description = """
DRG 智能分组系统是一个基于规则引擎和大语言模型的医疗信息化系统。
系统能够将自然语言描述的病历自动解析为结构化特征，并基于三层决策树（MDC → ADRG → DRG）进行精确的 DRG 分组。

核心功能：
1. 病历解析：使用 LLM 将自然语言病历转为结构化特征
2. DRG 分组：基于决策树的精确匹配算法
3. 规则管理：支持 JSON/XML/Excel 多种规则格式
4. 批量处理：支持批量病例分组和统计分析
5. 智能交互：支持对话式分组和自然语言报告生成
"""
    
    try:
        agent = DocumentGeneratorAgent(verbose=True)
        
        # 步骤 1: 生成文档
        documents = agent.generate_all_documents(part1_dir, system_description)
        
        # 步骤 2: 保存到本地文件（原有功能）
        file_paths = agent.save_documents(documents, output_dir)
        
        print("\n" + "=" * 60)
        print("提交到虚拟文档系统")
        print("=" * 60)
        
        # 步骤 3: 提交到虚拟文档系统（集成模式）
        try:
            from doc_submission_sdk import DocumentSubmissionClient
            
            client = DocumentSubmissionClient(
                server_url="http://localhost:5000",
                offline_cache=True
            )
            
            doc_type_map = {
                "requirements": "requirement",
                "architecture": "design",
                "test": "test",
                "user_manual": "other"
            }
            
            for doc_type, content in documents.items():
                server_doc_type = doc_type_map.get(doc_type, "other")
                
                result = client.submit(
                    title=f"{doc_type}文档",
                    doc_type=server_doc_type,
                    content=content,
                    generated_by="Document_Agent",
                    metadata={
                        "doc_type_original": doc_type,
                        "content_length": len(content)
                    }
                )
                
                if result.status == "success":
                    print(f"  [成功] {doc_type}: {result.doc_id} (v{result.version})")
                else:
                    print(f"  [缓存] {doc_type}: 已缓存到本地")
            
            if client.get_cache_count() > 0:
                print(f"\n  缓存目录：{client.cache_dir}")
                print(f"  待服务端恢复后自动提交")
                
        except ImportError:
            print("  [跳过] 未找到 part_4 提交 SDK")
        except Exception as e:
            print(f"  [警告] 提交失败：{e}")
        
    except Exception as e:
        print(f"\n执行失败：{e}")
        print("\n请确保：")
        print("1. 已安装依赖：pip install langchain langchain-community python-dotenv")
        print("2. 已设置环境变量：DASHSCOPE_API_KEY 或 OPENAI_API_KEY")
        print("3. part_1 目录存在且包含源代码文件")
