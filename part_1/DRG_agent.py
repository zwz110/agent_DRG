import json
import os
from typing import Dict, List, Optional, Tuple, Any
from dotenv import load_dotenv

# LangChain 相关导入
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain.tools import BaseTool
from langchain_openai import ChatOpenAI
from pydantic import Field

# 导入 DRG 规则引擎
import DRGRuleEngine


class MedicalRecordParser:
    """
    医疗记录解析器：使用 LLM 将自然语言病历转为结构化特征
    
    Attributes:
        llm: 大语言模型实例
        template: 解析提示模板
    """
    
    def __init__(self, llm, model_type: str = "tongyi"):
        """
        初始化解析器
        
        Args:
            llm: 大语言模型实例（可选，如不提供则自动创建）
            model_type: 模型类型 ("tongyi" 或 "openai")
        """
        self.llm = llm or self._create_llm("tongyi")
        self.template = self._create_parser_template()
    
    def _create_llm(self, model_type: str):
        """创建 LLM 实例"""
        load_dotenv()
        
        if model_type == "tongyi":
            return ChatOpenAI(
                model="qwen3.6-plus",
                temperature=0.1,
                api_key=os.getenv("DASHSCOPE_API_KEY"),
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                max_tokens=2000
            )
        elif model_type == "openai":
            return ChatOpenAI(
                model="gpt-4",
                temperature=0.1,
                api_key=os.getenv("OPENAI_API_KEY"),
                max_tokens=2000
            )
        else:
            raise ValueError(f"不支持的模型类型：{model_type}")
    
    def _create_parser_template(self) -> str:
        """创建解析提示模板"""
        return """你是一个专业的医疗编码专家。请从以下病历描述中提取结构化信息，用于 DRG 分组。

请提取以下字段并以 JSON 格式返回：
{{
    "main_diagnosis": "主要诊断 ICD 编码（如果有）",
    "main_procedure": "主要手术/操作 ICD 编码（如果有）",
    "other_diagnoses": ["其他诊断 ICD 编码列表"],
    "age": 患者年龄（数字）,
    "discharge_status": "出院状态（home/transfer/death/other）",
    "gender": "性别（male/female）",
    "weight": "出生体重（仅新生儿，克）",
    "ventilator_hours": "呼吸机使用时长（小时，仅新生儿）"
}}

病历描述：
{medical_record}

注意：
1. 如果某个字段信息不存在，返回 null 或空列表
2. 诊断和手术编码尽量提取 ICD-10/ICD-9-CM-3 格式
3. 如果只有文字描述没有编码，请保留文字描述
4. 年龄必须是数字
5. 出院状态只能是：home（回家）、transfer（转院）、death（死亡）、other（其他）

请只返回 JSON，不要其他解释。"""
    
    def parse(self, medical_record: str) -> Dict[str, Any]:
        """
        解析医疗记录
        
        Args:
            medical_record: 自然语言病历描述
            
        Returns:
            结构化特征字典
        """
        prompt = self.template.format(medical_record=medical_record)
        response = self.llm.invoke([HumanMessage(content=prompt)])
        
        try:
            # 提取 JSON 内容
            json_str = response.content.strip()
            # 处理可能的 markdown 格式
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            
            features = json.loads(json_str.strip())
            
            # 确保 other_diagnoses 是列表
            if "other_diagnoses" not in features or not features["other_diagnoses"]:
                features["other_diagnoses"] = []
            
            return features
        except Exception as e:
            raise ValueError(f"解析病历失败：{str(e)}\n原始响应：{response.content}")


class DRGClassificationTool(BaseTool):
    """
    DRG 分组工具：LangChain Tool 封装
    
    功能：
    1. 接收自然语言病历描述
    2. 使用 LLM 解析为结构化特征
    3. 调用 DRGRuleEngine 进行分组
    4. 返回分组结果和推理路径
    """
    
    name: str = "DRG_Classifier"
    description: str = """根据电子病历文本输出 DRG 分组。
    输入格式：包含诊断、手术、年龄等信息的自然语言描述
    输出格式：DRG 分组结果、推理路径、置信度
    
    示例输入：
    "患者，男，65 岁，主要诊断：脑梗死（G10），其他诊断：糖尿病（E10.9），无手术，出院回家"
    """
    
    # 使用 Field 声明自定义字段
    rules_file: str = Field(default=None, exclude=True)
    # 声明私有字段用于存储引擎和解析器
    _parser: Optional[MedicalRecordParser] = None
    _engine: Optional[Any] = None
    
    def __init__(self, rules_file: str = None, llm=None, **kwargs):
        """
        初始化工具
        
        Args:
            rules_file: DRG 规则文件路径
            llm: 用于解析的 LLM 实例（可选）
        """
        # 设置默认规则文件路径
        if rules_file is None:
            rules_file = os.path.join(
                os.path.dirname(__file__), 
                "test_rules.json"
            )
        
        # 先初始化父类，同时传入需要排除的字段
        super().__init__(**kwargs)
        
        # 使用 object.__setattr__ 来设置非 Pydantic 字段
        object.__setattr__(self, 'rules_file', rules_file)
        object.__setattr__(self, '_parser', MedicalRecordParser(llm))
        object.__setattr__(self, '_engine', None)
    
    def _load_engine(self):
        """加载规则引擎"""
        if self._engine is None:
            if not os.path.exists(self.rules_file):
                raise FileNotFoundError(f"规则文件不存在：{self.rules_file}")
            object.__setattr__(self, '_engine', DRGRuleEngine.DRGRuleEngine(self.rules_file))
    
    def _run(self, query: str) -> str:
        """
        执行 DRG 分组
        
        Args:
            query: 自然语言病历描述
            
        Returns:
            格式化的分组报告
        """
        try:
            # 步骤 1: 解析病历
            features = self._parser.parse(query)
            
            # 步骤 2: 加载规则引擎
            self._load_engine()
            
            # 步骤 3: 执行分组
            result, reasoning_steps, confidence = self._engine.classify(features)
            
            # 步骤 4: 生成报告
            report = self._generate_report(result, reasoning_steps, confidence, features)
            
            return report
            
        except Exception as e:
            return f"分组失败：{str(e)}"
    
    def _generate_report(
        self, 
        result: Optional[Dict], 
        reasoning_steps: List[str], 
        confidence: float,
        features: Dict
    ) -> str:
        """
        生成自然语言报告
        
        Args:
            result: 分组结果字典
            reasoning_steps: 推理步骤列表
            confidence: 置信度
            features: 输入特征
            
        Returns:
            格式化的报告字符串
        """
        lines = []
        lines.append("=" * 60)
        lines.append("DRG 分组报告")
        lines.append("=" * 60)
        lines.append("")
        
        # 患者基本信息
        lines.append("【患者信息】")
        lines.append(f"  年龄：{features.get('age', '未知')}岁")
        lines.append(f"  性别：{features.get('gender', '未知')}")
        lines.append(f"  主要诊断：{features.get('main_diagnosis', '未知')}")
        if features.get('main_procedure'):
            lines.append(f"  主要手术：{features.get('main_procedure')}")
        if features.get('other_diagnoses'):
            lines.append(f"  其他诊断：{', '.join(features['other_diagnoses'])}")
        lines.append("")
        
        # 分组结果
        lines.append("【分组结果】")
        if result:
            lines.append(f"  DRG 组号：{result.get('group_code', 'N/A')}")
            lines.append(f"  DRG 组名：{result.get('group_name', 'N/A')}")
            if result.get('full_code'):
                lines.append(f"  完整编码：{result['full_code']}")
        else:
            lines.append("  无法分组（请检查诊断编码或规则完整性）")
        lines.append("")
        
        # 推理路径
        lines.append("【推理路径】")
        for i, step in enumerate(reasoning_steps, 1):
            lines.append(f"  {i}. {step}")
        lines.append("")
        
        # 置信度
        lines.append("【置信度】")
        lines.append(f"  {confidence:.2%}")
        lines.append("")
        
        # 分组说明
        lines.append("【入组原因说明】")
        if result and reasoning_steps:
            # 从推理步骤中提取关键信息
            mdc_step = next((s for s in reasoning_steps if "MDC" in s), "")
            adrg_step = next((s for s in reasoning_steps if "ADRG" in s), "")
            mcc_step = next((s for s in reasoning_steps if "MCC" in s or "CC" in s), "")
            
            explanation_parts = []
            if mdc_step:
                explanation_parts.append(f"根据主要诊断确定 MDC")
            if adrg_step:
                explanation_parts.append(f"结合手术/操作确定 ADRG")
            if mcc_step:
                if "MCC" in mcc_step and "True" in mcc_step:
                    explanation_parts.append(f"存在严重并发症/合并症（MCC）")
                elif "CC" in mcc_step and "True" in mcc_step:
                    explanation_parts.append(f"存在并发症/合并症（CC）")
                else:
                    explanation_parts.append(f"无严重并发症/合并症")
            
            if explanation_parts:
                lines.append(f"  该病例{'，'.join(explanation_parts)}，最终归入{result.get('group_name', result.get('group_code'))}组。")
            else:
                lines.append(f"  该病例归入{result.get('group_name', result.get('group_code'))}组。")
        else:
            lines.append("  无法提供详细分组说明")
        
        lines.append("")
        lines.append("=" * 60)
        
        return "\n".join(lines)


class DRGAgent:
    """
    DRG 智能分组 Agent
    
    功能：
    1. 创建 LangChain Agent
    2. 管理对话历史
    3. 处理多轮对话
    """
    
    def __init__(self, rules_file: str = None, llm=None, verbose: bool = True):
        """
        初始化 DRG Agent
        
        Args:
            rules_file: DRG 规则文件路径
            llm: LLM 实例（可选）
            verbose: 是否输出详细信息
        """
        self.verbose = verbose
        
        # 创建 LLM
        self.llm = llm or self._create_llm()
        
        # 创建 DRG 工具
        self.drg_tool = DRGClassificationTool(rules_file, self.llm)
        
        # 创建 Agent
        self.agent = self._create_agent()
    
    def _create_llm(self):
        """创建 LLM 实例"""
        load_dotenv()
        
        # 优先使用通义千问（OpenAI 兼容接口）
        if os.getenv("DASHSCOPE_API_KEY"):
            return ChatOpenAI(
                model="qwen3.6-plus",
                temperature=0.3,
                api_key=os.getenv("DASHSCOPE_API_KEY"),
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                max_tokens=2000
            )
        # 备选 OpenAI
        elif os.getenv("OPENAI_API_KEY"):
            return ChatOpenAI(
                model="gpt-4",
                temperature=0.3,
                api_key=os.getenv("OPENAI_API_KEY"),
                max_tokens=2000
            )
        else:
            raise ValueError("请设置 DASHSCOPE_API_KEY 或 OPENAI_API_KEY 环境变量")
    
    def _create_agent(self):
        """创建 LangChain Agent"""
        # 定义工具
        tools = [self.drg_tool]
        
        # 创建 Agent（使用新版本的 create_agent）
        agent = create_agent(
            model=self.llm,
            tools=tools,
            system_prompt="""你是一个专业的 DRG 分组助手。你的任务是：
1. 接收用户提供的病历描述
2. 使用 DRG_Classifier 工具进行分组
3. 向用户解释分组结果和原因

请用专业但易懂的语言回答，确保用户理解：
- DRG 分组结果（组号和组名）
- 分组依据（主要诊断、手术、并发症等）
- 置信度水平

如果分组失败，请分析可能的原因（如诊断编码不匹配、规则缺失等）。除此之外，不要有多余的信息，不要有补充说明。"""
        )
        
        return agent
    
    def classify(self, medical_record: str) -> str:
        """
        对单个病历进行 DRG 分组
        
        Args:
            medical_record: 病历描述
            
        Returns:
            分组报告
        """
        # 新版本 create_agent 返回的是 graph，需要传入 messages
        inputs = {
            "messages": [{"role": "user", "content": medical_record}]
        }
        
        # 使用 stream 模式获取结果
        response = None
        for chunk in self.agent.stream(inputs, stream_mode="values"):
            response = chunk
        
        # 从 response 中提取最后的 AI 消息
        if response and "messages" in response:
            messages = response["messages"]
            if messages:
                last_message = messages[-1]
                return last_message.content if hasattr(last_message, 'content') else str(last_message)
        
        return "无法获取分组结果"
    
    def classify_and_submit(
        self, 
        medical_record: str, 
        doc_server_url: str = "http://localhost:5000",
        api_key: str = None
    ) -> Dict[str, Any]:
        """
        对单个病历进行 DRG 分组并自动提交到虚拟文档系统
        
        Args:
            medical_record: 病历描述
            doc_server_url: 虚拟文档系统服务端地址
            api_key: API 认证密钥
            
        Returns:
            包含分组报告和提交结果的字典
        """
        # 步骤 1: 执行分组
        report = self.classify(medical_record)
        
        # 步骤 2: 提交到文档系统
        try:
            import sys
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_4"))
            from doc_submission_sdk import DocumentSubmissionClient
            
            client = DocumentSubmissionClient(
                server_url=doc_server_url,
                api_key=api_key,
                offline_cache=True
            )
            
            result = client.submit(
                title=f"DRG 分组报告 - {medical_record[:30]}...",
                doc_type="drg_report",
                content=report,
                generated_by="DRG_Agent",
                metadata={
                    "medical_record_preview": medical_record[:100],
                    "report_length": len(report)
                }
            )
            
            return {
                "success": True,
                "report": report,
                "submission": {
                    "doc_id": result.doc_id,
                    "version": result.version,
                    "status": result.status,
                    "message": result.message
                }
            }
            
        except Exception as e:
            return {
                "success": True,
                "report": report,
                "submission": {
                    "status": "failed",
                    "error": str(e),
                    "message": "分组成功但提交失败"
                }
            }
    
    def chat(self, message: str, chat_history: List = None) -> Tuple[str, List]:
        """
        对话式 DRG 分组
        
        Args:
            message: 用户消息
            chat_history: 对话历史
            
        Returns:
            (回复消息，更新后的对话历史)
        """
        if chat_history is None:
            chat_history = []
        
        # 构建消息历史
        messages = []
        for msg in chat_history:
            if msg["role"] == "user":
                messages.append({"role": "user", "content": msg["content"]})
            elif msg["role"] == "assistant":
                messages.append({"role": "assistant", "content": msg["content"]})
        
        # 添加当前消息
        messages.append({"role": "user", "content": message})
        
        # 调用 Agent
        inputs = {"messages": messages}
        response = None
        for chunk in self.agent.stream(inputs, stream_mode="values"):
            response = chunk
        
        # 提取回复
        if response and "messages" in response:
            messages_list = response["messages"]
            if messages_list:
                last_message = messages_list[-1]
                reply = last_message.content if hasattr(last_message, 'content') else str(last_message)
                
                # 更新对话历史
                chat_history.append({"role": "user", "content": message})
                chat_history.append({"role": "assistant", "content": reply})
                
                return reply, chat_history
        
        return "无法获取回复", chat_history


# 便捷函数
def create_drg_agent(rules_file: str = None, verbose: bool = True) -> DRGAgent:
    """
    创建 DRG Agent 的便捷函数
    
    Args:
        rules_file: DRG 规则文件路径
        verbose: 是否输出详细信息
        
    Returns:
        DRGAgent 实例
    """
    return DRGAgent(rules_file=rules_file, verbose=verbose)


def classify_medical_record(medical_record: str, rules_file: str = None) -> str:
    """
    快速分类单个病历
    
    Args:
        medical_record: 病历描述
        rules_file: DRG 规则文件路径
        
    Returns:
        分组报告
    """
    agent = create_drg_agent(rules_file=rules_file, verbose=False)
    return agent.classify(medical_record)


# 示例用法
if __name__ == "__main__":
    import sys
    import os
    
    # 添加 part_4 路径用于提交 SDK
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_4"))
    
    # 示例 1: 直接分类
    print("示例 1: 直接分类")
    print("=" * 60)
    
    medical_record = """
    患者，男性，65 岁，因"突发右侧肢体无力 3 小时"入院。
    主要诊断：急性脑梗死（G10）
    其他诊断：2 型糖尿病（E10.9）、高血压病 3 级（I10）
    治疗：静脉溶栓治疗
    出院情况：好转，出院回家
    """
    
    try:
        agent = create_drg_agent(verbose=True)
        
        # 步骤 1: 执行分组（原有功能）
        report = agent.classify(medical_record)
        print(report)
        
        # 步骤 2: 保存到本地文件
        output_dir = os.path.join(os.path.dirname(__file__), "output")
        os.makedirs(output_dir, exist_ok=True)
        
        local_file = os.path.join(output_dir, "drg_report.md")
        with open(local_file, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"\n[本地保存] 报告已保存到：{local_file}")
        
        # 步骤 3: 提交到虚拟文档系统（集成模式）
        print("\n" + "=" * 60)
        print("提交到虚拟文档系统")
        print("=" * 60)
        
        try:
            from doc_submission_sdk import DocumentSubmissionClient
            
            client = DocumentSubmissionClient(
                server_url="http://localhost:5000",
                offline_cache=True
            )
            
            result = client.submit(
                title="DRG 分组报告 - 急性脑梗死",
                doc_type="drg_report",
                content=report,
                generated_by="DRG_Agent",
                metadata={
                    "medical_record_preview": medical_record[:100],
                    "report_length": len(report)
                }
            )
            
            if result.status == "success":
                print(f"  [成功] 文档已提交")
                print(f"    文档 ID：{result.doc_id}")
                print(f"    版本：{result.version}")
            else:
                print(f"  [缓存] 服务端不可用，已缓存到本地")
                print(f"    缓存目录：{client.cache_dir}")
                print(f"    待服务端恢复后自动提交")
                
        except ImportError:
            print("  [跳过] 未找到 part_4 提交 SDK")
        except Exception as e:
            print(f"  [警告] 提交失败：{e}")
        
    except Exception as e:
        print(f"分类失败：{e}")
        print("\n请确保：")
        print("1. 已安装依赖：pip install langchain langchain-community python-dotenv")
        print("2. 已设置环境变量：DASHSCOPE_API_KEY 或 OPENAI_API_KEY")
        print("3. 规则文件存在且格式正确")
