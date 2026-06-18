import os
import sys
import json
import copy
import subprocess
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict
from itertools import product

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_1"))
import DRGRuleEngine


@dataclass
class TestCase:
    case_id: str
    case_type: str
    description: str
    input_data: Dict[str, Any]
    expected_drg: Optional[str]
    expected_reasoning: Optional[str] = None
    priority: str = "P1"
    tags: List[str] = field(default_factory=list)


@dataclass
class CoverageInfo:
    mdc_covered: List[str] = field(default_factory=list)
    mdc_total: List[str] = field(default_factory=list)
    adrg_covered: List[str] = field(default_factory=list)
    adrg_total: List[str] = field(default_factory=list)
    drg_covered: List[str] = field(default_factory=list)
    drg_total: List[str] = field(default_factory=list)
    mcc_covered: List[str] = field(default_factory=list)
    cc_covered: List[str] = field(default_factory=list)


class TestCaseGeneratorAgent:
    """
    测试用例生成智能体 - 双引擎架构
    
    架构：规则引擎（Logic Core） + LLM（Creativity）
    
    功能：
    1. 核心用例生成（规则驱动）：基于 DRG 规则生成正向测试用例
    2. 边界用例生成（规则驱动）：基于 MCC/CC 组合生成边界测试用例
    3. 异常用例生成（LLM 辅助）：基于 LLM 生成异常和排除场景用例
    4. 可执行测试代码生成：输出 pytest 格式的测试文件
    5. 自动化验证：运行生成的测试用例并验证
    6. 覆盖率分析：分析规则覆盖情况
    """
    
    def __init__(self, rules_file: str, llm=None, model_type: str = "tongyi", verbose: bool = True):
        """
        初始化测试用例生成智能体
        
        Args:
            rules_file: DRG 规则文件路径
            llm: 大语言模型实例（可选）
            model_type: 模型类型
            verbose: 是否输出详细信息
        """
        self.verbose = verbose
        self.rule_engine = DRGRuleEngine.DRGRuleEngine(rules_file)
        self.llm = llm
        self.test_cases = []
        self.model_type = model_type
        
        if llm is None:
            self.llm = self._create_llm(model_type)
    
    def _log(self, message: str):
        if self.verbose:
            print(message)
    
    def _create_llm(self, model_type: str):
        """创建 LLM 实例"""
        try:
            from dotenv import load_dotenv
            load_dotenv()
            
            if model_type == "tongyi":
                from langchain_openai import ChatOpenAI
                return ChatOpenAI(
                    model="qwen3.6-plus",
                    temperature=0.3,
                    api_key=os.getenv("DASHSCOPE_API_KEY"),
                    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
                )
            elif model_type == "openai":
                from langchain_openai import ChatOpenAI
                import os
                return ChatOpenAI(model="gpt-4", temperature=0.3, api_key=os.getenv("OPENAI_API_KEY"))
        except Exception as e:
            self._log(f"警告：LLM 初始化失败：{e}，异常用例生成将跳过")
            return None
    
    def generate_all(self, target_adrg: str = None, target_drg: str = None) -> List[TestCase]:
        """
        生成所有测试用例
        
        Args:
            target_adrg: 目标 ADRG（可选，指定则只生成该 ADRG 的用例）
            target_drg: 目标 DRG（可选，指定则只生成该 DRG 的用例）
            
        Returns:
            测试用例列表
        """
        self.test_cases = []
        
        self._log("=" * 60)
        self._log("开始生成测试用例")
        self._log("=" * 60)
        
        # 步骤 1: 生成核心用例（规则驱动）
        self._log("\n[步骤 1/4] 生成核心正向用例（规则驱动）")
        core_cases = self._generate_core_cases(target_adrg, target_drg)
        self._log(f"  生成 {len(core_cases)} 个核心用例")
        
        # 步骤 2: 生成边界用例（规则驱动）
        self._log("\n[步骤 2/4] 生成边界用例（MCC/CC 组合）")
        edge_cases = self._generate_edge_cases(target_adrg, target_drg)
        self._log(f"  生成 {len(edge_cases)} 个边界用例")
        
        # 步骤 3: 生成异常用例（LLM 辅助）
        self._log("\n[步骤 3/4] 生成异常用例（LLM 辅助）")
        negative_cases = self._generate_negative_cases(target_adrg, target_drg)
        self._log(f"  生成 {len(negative_cases)} 个异常用例")
        
        # 步骤 4: 生成排除用例（规则驱动）
        self._log("\n[步骤 4/4] 生成排除用例（排除表规则）")
        exclusion_cases = self._generate_exclusion_cases(target_adrg, target_drg)
        self._log(f"  生成 {len(exclusion_cases)} 个排除用例")
        
        self._log(f"\n总计生成 {len(self.test_cases)} 个测试用例")
        self._log("=" * 60)
        
        return self.test_cases
    
    def _generate_core_cases(self, target_adrg: str = None, target_drg: str = None) -> List[TestCase]:
        """
        生成核心正向用例
        
        逻辑：对于每个 ADRG，找到核心诊断和核心手术，生成满足入组条件的用例
        """
        cases = []
        case_counter = 1
        
        adrg_rules = self.rule_engine.rule_base["adrg_rules"]
        drg_rules = self.rule_engine.rule_base["drg_rules"]
        
        for adrg_code, adrg_rule in adrg_rules.items():
            if target_adrg and adrg_code != target_adrg:
                continue
            
            # 获取该 ADRG 下的所有 DRG
            related_drgs = {
                code: rule for code, rule in drg_rules.items()
                if rule.get("adrg") == adrg_code
            }
            
            if target_drg and target_drg not in related_drgs:
                continue
            
            # 获取核心诊断（取第一个）
            core_diagnoses = adrg_rule.get("diagnoses", [])
            if not core_diagnoses:
                continue
            
            core_diag = core_diagnoses[0]
            
            # 获取核心手术（如果需要手术）
            core_procedure = None
            if adrg_rule.get("requires_procedure", False):
                procedures = adrg_rule.get("procedures", [])
                if procedures:
                    core_procedure = procedures[0]
            
            # 为每个相关 DRG 生成用例
            for drg_code, drg_rule in related_drgs.items():
                if target_drg and drg_code != target_drg:
                    continue
                
                conditions = drg_rule.get("conditions", {})
                
                # 根据 DRG 条件构造输入数据
                input_data = {
                    "main_diagnosis": core_diag,
                    "other_diagnoses": [],
                    "age": 50
                }
                
                if core_procedure:
                    input_data["main_procedure"] = core_procedure
                
                # 根据条件添加 MCC/CC
                if conditions.get("requires_mcc", False):
                    mcc_list = self.rule_engine.rule_base.get("mcc_list", [])
                    if mcc_list:
                        input_data["other_diagnoses"] = [mcc_list[0]]
                
                elif conditions.get("requires_cc", False):
                    cc_list = self.rule_engine.rule_base.get("cc_list", [])
                    if cc_list:
                        input_data["other_diagnoses"] = [cc_list[0]]
                
                # 确定预期 DRG
                expected_drg = drg_code
                
                # 获取 DRG 名称
                drg_name = drg_rule.get("name", "")
                
                case = TestCase(
                    case_id=f"CORE_{case_counter:03d}",
                    case_type="core",
                    description=f"核心正向用例：{adrg_rule.get('name', '')} - {drg_name}",
                    input_data=input_data,
                    expected_drg=expected_drg,
                    expected_reasoning=f"主要诊断{core_diag}匹配{adrg_code}，" +
                                      (f"手术{core_procedure}匹配，" if core_procedure else "") +
                                      f"满足{drg_name}条件",
                    priority="P0",
                    tags=["core", adrg_code, drg_code]
                )
                
                cases.append(case)
                self.test_cases.append(case)
                case_counter += 1
        
        return cases
    
    def _generate_edge_cases(self, target_adrg: str = None, target_drg: str = None) -> List[TestCase]:
        """
        生成边界用例
        
        逻辑：针对同一 ADRG，遍历 MCC 和 CC 列表，生成三组对比用例：
        - Case 1: 无 CC/MCC（权重最低）
        - Case 2: 有 CC（权重中等）
        - Case 3: 有 MCC（权重最高）
        """
        cases = []
        case_counter = len(self.test_cases) + 1
        
        adrg_rules = self.rule_engine.rule_base["adrg_rules"]
        drg_rules = self.rule_engine.rule_base["drg_rules"]
        mcc_list = self.rule_engine.rule_base.get("mcc_list", [])
        cc_list = self.rule_engine.rule_base.get("cc_list", [])
        
        for adrg_code, adrg_rule in adrg_rules.items():
            if target_adrg and adrg_code != target_adrg:
                continue
            
            core_diagnoses = adrg_rule.get("diagnoses", [])
            if not core_diagnoses:
                continue
            
            core_diag = core_diagnoses[0]
            
            core_procedure = None
            if adrg_rule.get("requires_procedure", False):
                procedures = adrg_rule.get("procedures", [])
                if procedures:
                    core_procedure = procedures[0]
            
            # 获取该 ADRG 下的所有 DRG
            related_drgs = {
                code: rule for code, rule in drg_rules.items()
                if rule.get("adrg") == adrg_code
            }
            
            if not related_drgs:
                continue
            
            # 生成三组对比用例
            # Case 1: 无 CC/MCC
            input_no_cc = {
                "main_diagnosis": core_diag,
                "other_diagnoses": [],
                "age": 50
            }
            if core_procedure:
                input_no_cc["main_procedure"] = core_procedure
            
            # 找到无 CC 的 DRG
            no_cc_drg = None
            for drg_code, drg_rule in related_drgs.items():
                if drg_rule.get("conditions", {}).get("no_cc", False):
                    no_cc_drg = drg_code
                    break
            
            if no_cc_drg:
                case = TestCase(
                    case_id=f"EDGE_{case_counter:03d}",
                    case_type="edge_no_cc",
                    description=f"边界用例：{adrg_rule.get('name', '')} - 无 CC/MCC",
                    input_data=input_no_cc,
                    expected_drg=no_cc_drg,
                    expected_reasoning=f"无并发症/合并症，归入不伴 CC/MCC 组",
                    priority="P1",
                    tags=["edge", "no_cc", adrg_code]
                )
                cases.append(case)
                self.test_cases.append(case)
                case_counter += 1
            
            # Case 2: 有 CC
            if cc_list:
                input_with_cc = copy.deepcopy(input_no_cc)
                input_with_cc["other_diagnoses"] = [cc_list[0]]
                
                # 找到有 CC 的 DRG
                cc_drg = None
                for drg_code, drg_rule in related_drgs.items():
                    if drg_rule.get("conditions", {}).get("requires_cc", False):
                        cc_drg = drg_code
                        break
                
                if cc_drg:
                    case = TestCase(
                        case_id=f"EDGE_{case_counter:03d}",
                        case_type="edge_cc",
                        description=f"边界用例：{adrg_rule.get('name', '')} - 伴 CC",
                        input_data=input_with_cc,
                        expected_drg=cc_drg,
                        expected_reasoning=f"存在 CC（{cc_list[0]}），归入伴 CC 组",
                        priority="P1",
                        tags=["edge", "cc", adrg_code]
                    )
                    cases.append(case)
                    self.test_cases.append(case)
                    case_counter += 1
            
            # Case 3: 有 MCC
            if mcc_list:
                input_with_mcc = copy.deepcopy(input_no_cc)
                input_with_mcc["other_diagnoses"] = [mcc_list[0]]
                
                # 找到有 MCC 的 DRG
                mcc_drg = None
                for drg_code, drg_rule in related_drgs.items():
                    if drg_rule.get("conditions", {}).get("requires_mcc", False):
                        mcc_drg = drg_code
                        break
                
                if mcc_drg:
                    case = TestCase(
                        case_id=f"EDGE_{case_counter:03d}",
                        case_type="edge_mcc",
                        description=f"边界用例：{adrg_rule.get('name', '')} - 伴 MCC",
                        input_data=input_with_mcc,
                        expected_drg=mcc_drg,
                        expected_reasoning=f"存在 MCC（{mcc_list[0]}），归入伴 MCC 组",
                        priority="P1",
                        tags=["edge", "mcc", adrg_code]
                    )
                    cases.append(case)
                    self.test_cases.append(case)
                    case_counter += 1
            
            # 额外：MCC 优先级高于 CC 的验证用例
            if mcc_list and cc_list:
                input_mcc_cc = copy.deepcopy(input_no_cc)
                input_mcc_cc["other_diagnoses"] = [mcc_list[0], cc_list[0]]
                
                if mcc_drg:
                    case = TestCase(
                        case_id=f"EDGE_{case_counter:03d}",
                        case_type="edge_mcc_priority",
                        description=f"边界用例：{adrg_rule.get('name', '')} - MCC 优先级验证（同时有 MCC 和 CC）",
                        input_data=input_mcc_cc,
                        expected_drg=mcc_drg,
                        expected_reasoning=f"同时存在 MCC 和 CC，MCC 优先级更高，归入伴 MCC 组",
                        priority="P1",
                        tags=["edge", "mcc_priority", adrg_code]
                    )
                    cases.append(case)
                    self.test_cases.append(case)
                    case_counter += 1
        
        return cases
    
    def _generate_negative_cases(self, target_adrg: str = None, target_drg: str = None) -> List[TestCase]:
        """
        生成异常用例（LLM 辅助）
        
        逻辑：使用 LLM 构造不符合入组条件的异常病历数据
        """
        cases = []
        
        if self.llm is None:
            self._log("  LLM 不可用，跳过异常用例生成")
            return cases
        
        case_counter = len(self.test_cases) + 1
        
        adrg_rules = self.rule_engine.rule_base["adrg_rules"]
        
        for adrg_code, adrg_rule in adrg_rules.items():
            if target_adrg and adrg_code != target_adrg:
                continue
            
            # 构造 Prompt
            prompt = f"""你是一个测试专家。请基于以下 DRG 规则，构造 3 个不符合入组条件的异常病历数据。

规则信息：
- ADRG 编码：{adrg_code}
- ADRG 名称：{adrg_rule.get('name', '')}
- 核心诊断：{adrg_rule.get('diagnoses', [])}
- 核心手术：{adrg_rule.get('procedures', [])}
- 是否需要手术：{adrg_rule.get('requires_procedure', False)}

要求：
1. 第一个用例：主要诊断不匹配（使用完全不同的诊断编码）
2. 第二个用例：需要手术但无手术
3. 第三个用例：诊断和手术都不匹配

输出格式为 JSON 数组，每个元素包含：
{{
    "main_diagnosis": "主要诊断编码",
    "main_procedure": "主要手术编码或 null",
    "other_diagnoses": ["其他诊断列表"],
    "age": 年龄数字,
    "reason": "为什么这个用例无法入组"
}}

请只返回 JSON 数组，不要其他解释。"""
            
            try:
                from langchain_core.messages import HumanMessage
                
                response = self.llm.invoke([HumanMessage(content=prompt)])
                content = response.content.strip()
                
                # 清理 markdown
                if content.startswith("```json"):
                    content = content[7:]
                if content.endswith("```"):
                    content = content[:-3]
                
                negative_data = json.loads(content.strip())
                
                if isinstance(negative_data, list):
                    for i, data in enumerate(negative_data):
                        case = TestCase(
                            case_id=f"NEG_{case_counter:03d}",
                            case_type="negative",
                            description=f"异常用例：{adrg_rule.get('name', '')} - {data.get('reason', '无法入组')}",
                            input_data=data,
                            expected_drg=None,
                            expected_reasoning=data.get("reason", "不满足入组条件"),
                            priority="P2",
                            tags=["negative", adrg_code]
                        )
                        cases.append(case)
                        self.test_cases.append(case)
                        case_counter += 1
                
            except Exception as e:
                self._log(f"  生成 {adrg_code} 异常用例失败：{e}")
        
        return cases
    
    def _generate_exclusion_cases(self, target_adrg: str = None, target_drg: str = None) -> List[TestCase]:
        """
        生成排除用例
        
        逻辑：解析排除表规则，构造触发排除条件的用例
        """
        cases = []
        case_counter = len(self.test_cases) + 1
        
        exclusion_table = self.rule_engine.rule_base.get("exclusion_table", {})
        adrg_rules = self.rule_engine.rule_base["adrg_rules"]
        
        for adrg_code, exclusion_rules in exclusion_table.items():
            if target_adrg and adrg_code != target_adrg:
                continue
            
            if not exclusion_rules:
                continue
            
            adrg_rule = adrg_rules.get(adrg_code, {})
            core_diagnoses = adrg_rule.get("diagnoses", [])
            if not core_diagnoses:
                continue
            
            core_diag = core_diagnoses[0]
            
            for excl_rule in exclusion_rules:
                input_data = {
                    "main_diagnosis": core_diag,
                    "other_diagnoses": [],
                    "age": 50
                }
                
                if adrg_rule.get("requires_procedure", False):
                    procedures = adrg_rule.get("procedures", [])
                    if procedures:
                        input_data["main_procedure"] = procedures[0]
                
                reason = ""
                
                if excl_rule.startswith("diagnosis:"):
                    diag_code = excl_rule.split(":", 1)[1]
                    input_data["other_diagnoses"] = [diag_code]
                    reason = f"存在排除诊断：{diag_code}"
                
                elif excl_rule.startswith("procedure:"):
                    proc_code = excl_rule.split(":", 1)[1]
                    input_data["main_procedure"] = proc_code
                    reason = f"存在排除手术：{proc_code}"
                
                elif excl_rule.startswith("age<"):
                    try:
                        max_age = int(excl_rule.split("<")[1])
                        input_data["age"] = max_age - 1
                        reason = f"年龄 {input_data['age']} 小于排除年龄上限 {max_age}"
                    except (ValueError, IndexError):
                        continue
                
                elif excl_rule.startswith("age>"):
                    try:
                        min_age = int(excl_rule.split(">")[1])
                        input_data["age"] = min_age + 1
                        reason = f"年龄 {input_data['age']} 大于排除年龄下限 {min_age}"
                    except (ValueError, IndexError):
                        continue
                
                if reason:
                    case = TestCase(
                        case_id=f"EXCL_{case_counter:03d}",
                        case_type="exclusion",
                        description=f"排除用例：{adrg_rule.get('name', '')} - {reason}",
                        input_data=input_data,
                        expected_drg=None,
                        expected_reasoning=reason,
                        priority="P2",
                        tags=["exclusion", adrg_code]
                    )
                    cases.append(case)
                    self.test_cases.append(case)
                    case_counter += 1
        
        return cases
    
    def generate_pytest_code(self, output_dir: str) -> str:
        """
        生成可执行的 pytest 测试代码
        
        Args:
            output_dir: 输出目录
            
        Returns:
            生成的测试文件路径
        """
        os.makedirs(output_dir, exist_ok=True)
        
        # 按类型分组
        core_cases = [c for c in self.test_cases if c.case_type.startswith("core")]
        edge_cases = [c for c in self.test_cases if c.case_type.startswith("edge")]
        negative_cases = [c for c in self.test_cases if c.case_type == "negative"]
        exclusion_cases = [c for c in self.test_cases if c.case_type == "exclusion"]
        
        # 生成测试文件
        test_files = []
        
        if core_cases:
            path = self._write_test_file(output_dir, "test_core_cases.py", core_cases, "核心正向用例")
            test_files.append(path)
        
        if edge_cases:
            path = self._write_test_file(output_dir, "test_edge_cases.py", edge_cases, "边界用例")
            test_files.append(path)
        
        if negative_cases:
            path = self._write_test_file(output_dir, "test_negative_cases.py", negative_cases, "异常用例")
            test_files.append(path)
        
        if exclusion_cases:
            path = self._write_test_file(output_dir, "test_exclusion_cases.py", exclusion_cases, "排除用例")
            test_files.append(path)
        
        # 生成 conftest.py
        self._write_conftest(output_dir)
        
        return test_files
    
    def _write_test_file(self, output_dir: str, filename: str, cases: List[TestCase], description: str) -> str:
        """写入单个测试文件"""
        path = os.path.join(output_dir, filename)
        
        lines = []
        lines.append('"""')
        lines.append(f"{description}")
        lines.append(f"自动生成，请勿手动修改")
        lines.append('"""')
        lines.append("")
        lines.append("import pytest")
        lines.append("import sys")
        lines.append("import os")
        lines.append("")
        lines.append("sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'part_1'))")
        lines.append("import DRGRuleEngine")
        lines.append("")
        lines.append("")
        lines.append("# 规则引擎实例（模块级共享）")
        lines.append("rule_engine = None")
        lines.append("")
        lines.append("")
        lines.append("@pytest.fixture(scope='module')")
        lines.append("def engine():")
        lines.append("    global rule_engine")
        lines.append("    if rule_engine is None:")
        lines.append("        rules_file = os.path.join(os.path.dirname(__file__), '..', '..', 'part_1', 'example_rules.json')")
        lines.append("        rule_engine = DRGRuleEngine.DRGRuleEngine(rules_file)")
        lines.append("    return rule_engine")
        lines.append("")
        lines.append("")
        
        for case in cases:
            lines.append(f"def test_{case.case_id.lower()}(engine):")
            lines.append(f'    """{case.description}"""')
            input_data_str = json.dumps(case.input_data, ensure_ascii=False, indent=8)
            input_data_str = input_data_str.replace("null", "None")
            lines.append(f"    input_data = {input_data_str}")
            expected_drg_str = json.dumps(case.expected_drg, ensure_ascii=False)
            expected_drg_str = expected_drg_str.replace("null", "None")
            lines.append(f"    expected_drg = {expected_drg_str}")
            lines.append("")
            lines.append("    result, reasoning_steps, confidence = engine.classify(input_data)")
            lines.append("")
            
            if case.expected_drg:
                lines.append(f"    # 验证 DRG 分组结果")
                lines.append(f"    assert result is not None, '分组失败'")
                lines.append(f"    assert result.get('group_code') == expected_drg, f\"预期 {{expected_drg}}，实际 {{result.get('group_code')}}\"")
            else:
                lines.append(f"    # 验证无法分组")
                lines.append(f"    assert result is None, f'预期无法分组，实际归入 {{result}}'")
            
            lines.append("")
            lines.append(f"    # 验证置信度")
            lines.append(f"    assert confidence >= 0, '置信度应为非负数'")
            lines.append("")
        
        lines.append("")
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        
        self._log(f"  生成测试文件：{path}（{len(cases)} 个用例）")
        
        return path
    
    def _write_conftest(self, output_dir: str):
        """生成 conftest.py"""
        path = os.path.join(output_dir, "conftest.py")
        
        content = '''"""pytest 配置文件"""
import pytest


def pytest_configure(config):
    """注册自定义标记"""
    config.addinivalue_line("markers", "core: 核心正向用例")
    config.addinivalue_line("markers", "edge: 边界用例")
    config.addinivalue_line("markers", "negative: 异常用例")
    config.addinivalue_line("markers", "exclusion: 排除用例")


def pytest_collection_modifyitems(config, items):
    """自动添加标记"""
    for item in items:
        if "test_core" in item.nodeid:
            item.add_marker(pytest.mark.core)
        elif "test_edge" in item.nodeid:
            item.add_marker(pytest.mark.edge)
        elif "test_negative" in item.nodeid:
            item.add_marker(pytest.mark.negative)
        elif "test_exclusion" in item.nodeid:
            item.add_marker(pytest.mark.exclusion)
'''
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    def validate_tests(self, test_dir: str) -> Dict[str, Any]:
        """
        自动化验证：运行生成的测试用例
        
        Args:
            test_dir: 测试文件目录
            
        Returns:
            验证结果
        """
        self._log("\n" + "=" * 60)
        self._log("开始自动化验证")
        self._log("=" * 60)
        
        try:
            result = subprocess.run(
                ["pytest", test_dir, "-v", "--tb=short", "--json-report", "--json-report-file", os.path.join(test_dir, "test_results.json")],
                capture_output=True,
                text=True,
                timeout=120
            )
            
            passed = result.stdout.count("PASSED")
            failed = result.stdout.count("FAILED")
            errors = result.stdout.count("ERROR")
            skipped = result.stdout.count("SKIPPED")
            
            validation_result = {
                "success": result.returncode == 0,
                "passed": passed,
                "failed": failed,
                "errors": errors,
                "skipped": skipped,
                "total": passed + failed + errors + skipped,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode
            }
            
            self._log(f"\n验证结果：")
            self._log(f"  通过：{passed}")
            self._log(f"  失败：{failed}")
            self._log(f"  错误：{errors}")
            self._log(f"  跳过：{skipped}")
            
            if failed > 0 or errors > 0:
                self._log(f"\n失败详情：")
                for line in result.stdout.split('\n'):
                    if "FAILED" in line or "ERROR" in line:
                        self._log(f"  {line}")
            
            return validation_result
            
        except subprocess.TimeoutExpired:
            self._log("验证超时（120 秒）")
            return {"success": False, "error": "timeout"}
        except FileNotFoundError:
            self._log("pytest 未安装，请运行：pip install pytest pytest-json-report")
            return {"success": False, "error": "pytest not found"}
        except Exception as e:
            self._log(f"验证失败：{e}")
            return {"success": False, "error": str(e)}
    
    def analyze_coverage(self) -> CoverageInfo:
        """
        分析规则覆盖率
        
        Returns:
            覆盖率信息
        """
        coverage = CoverageInfo()
        
        # 获取所有规则
        mdc_rules = self.rule_engine.rule_base["mdc_rules"]
        adrg_rules = self.rule_engine.rule_base["adrg_rules"]
        drg_rules = self.rule_engine.rule_base["drg_rules"]
        
        coverage.mdc_total = list(mdc_rules.keys())
        coverage.adrg_total = list(adrg_rules.keys())
        coverage.drg_total = list(drg_rules.keys())
        
        # 分析测试用例覆盖的规则
        covered_mdc = set()
        covered_adrg = set()
        covered_drg = set()
        covered_mcc = set()
        covered_cc = set()
        
        for case in self.test_cases:
            input_data = case.input_data
            main_diag = input_data.get("main_diagnosis", "")
            
            # 检查 MDC 覆盖
            for mdc_code, mdc_rule in mdc_rules.items():
                diag_codes = mdc_rule.get("diagnosis_codes", [])
                if main_diag in diag_codes or any(main_diag.startswith(c) for c in diag_codes):
                    covered_mdc.add(mdc_code)
            
            # 检查 ADRG 覆盖
            for tag in case.tags:
                if tag in adrg_rules:
                    covered_adrg.add(tag)
            
            # 检查 DRG 覆盖
            if case.expected_drg and case.expected_drg in drg_rules:
                covered_drg.add(case.expected_drg)
            
            # 检查 MCC/CC 覆盖
            for diag in input_data.get("other_diagnoses", []):
                if diag in self.rule_engine.rule_base.get("mcc_list", []):
                    covered_mcc.add(diag)
                if diag in self.rule_engine.rule_base.get("cc_list", []):
                    covered_cc.add(diag)
        
        coverage.mdc_covered = list(covered_mdc)
        coverage.adrg_covered = list(covered_adrg)
        coverage.drg_covered = list(covered_drg)
        coverage.mcc_covered = list(covered_mcc)
        coverage.cc_covered = list(covered_cc)
        
        return coverage
    
    def generate_coverage_report(self, coverage: CoverageInfo) -> str:
        """
        生成覆盖率报告
        
        Args:
            coverage: 覆盖率信息
            
        Returns:
            格式化的覆盖率报告
        """
        lines = []
        lines.append("=" * 60)
        lines.append("规则覆盖率报告")
        lines.append("=" * 60)
        lines.append("")
        
        # MDC 覆盖率
        mdc_total = len(coverage.mdc_total)
        mdc_covered = len(coverage.mdc_covered)
        mdc_rate = (mdc_covered / mdc_total * 100) if mdc_total > 0 else 0
        lines.append(f"MDC 覆盖率：{mdc_covered}/{mdc_total} ({mdc_rate:.1f}%)")
        lines.append(f"  已覆盖：{', '.join(coverage.mdc_covered) if coverage.mdc_covered else '无'}")
        lines.append(f"  未覆盖：{', '.join(set(coverage.mdc_total) - set(coverage.mdc_covered)) if set(coverage.mdc_total) - set(coverage.mdc_covered) else '无'}")
        lines.append("")
        
        # ADRG 覆盖率
        adrg_total = len(coverage.adrg_total)
        adrg_covered = len(coverage.adrg_covered)
        adrg_rate = (adrg_covered / adrg_total * 100) if adrg_total > 0 else 0
        lines.append(f"ADRG 覆盖率：{adrg_covered}/{adrg_total} ({adrg_rate:.1f}%)")
        lines.append(f"  已覆盖：{', '.join(coverage.adrg_covered) if coverage.adrg_covered else '无'}")
        lines.append(f"  未覆盖：{', '.join(set(coverage.adrg_total) - set(coverage.adrg_covered)) if set(coverage.adrg_total) - set(coverage.adrg_covered) else '无'}")
        lines.append("")
        
        # DRG 覆盖率
        drg_total = len(coverage.drg_total)
        drg_covered = len(coverage.drg_covered)
        drg_rate = (drg_covered / drg_total * 100) if drg_total > 0 else 0
        lines.append(f"DRG 覆盖率：{drg_covered}/{drg_total} ({drg_rate:.1f}%)")
        lines.append(f"  已覆盖：{', '.join(coverage.drg_covered) if coverage.drg_covered else '无'}")
        lines.append(f"  未覆盖：{', '.join(set(coverage.drg_total) - set(coverage.drg_covered)) if set(coverage.drg_total) - set(coverage.drg_covered) else '无'}")
        lines.append("")
        
        # MCC/CC 覆盖
        lines.append(f"MCC 覆盖：{len(coverage.mcc_covered)}/{len(self.rule_engine.rule_base.get('mcc_list', []))}")
        lines.append(f"  已覆盖：{', '.join(coverage.mcc_covered) if coverage.mcc_covered else '无'}")
        lines.append("")
        
        lines.append(f"CC 覆盖：{len(coverage.cc_covered)}/{len(self.rule_engine.rule_base.get('cc_list', []))}")
        lines.append(f"  已覆盖：{', '.join(coverage.cc_covered) if coverage.cc_covered else '无'}")
        lines.append("")
        
        # 总体评价
        overall_rate = (mdc_rate + adrg_rate + drg_rate) / 3
        lines.append("-" * 60)
        lines.append(f"总体覆盖率：{overall_rate:.1f}%")
        
        if overall_rate >= 90:
            lines.append("评价：优秀")
        elif overall_rate >= 70:
            lines.append("评价：良好")
        elif overall_rate >= 50:
            lines.append("评价：一般")
        else:
            lines.append("评价：需要补充更多测试用例")
        
        lines.append("=" * 60)
        
        return '\n'.join(lines)
    
    def generate_test_report(self, validation_result: Dict, coverage: CoverageInfo, output_dir: str) -> str:
        """
        生成测试报告
        
        Args:
            validation_result: 验证结果
            coverage: 覆盖率信息
            output_dir: 输出目录
            
        Returns:
            报告文件路径
        """
        path = os.path.join(output_dir, "test_report.md")
        
        lines = []
        lines.append("# DRG 系统测试报告")
        lines.append("")
        lines.append("## 1. 测试概述")
        lines.append("")
        lines.append(f"- 测试用例总数：{len(self.test_cases)}")
        lines.append(f"- 核心用例：{len([c for c in self.test_cases if c.case_type.startswith('core')])}")
        lines.append(f"- 边界用例：{len([c for c in self.test_cases if c.case_type.startswith('edge')])}")
        lines.append(f"- 异常用例：{len([c for c in self.test_cases if c.case_type == 'negative'])}")
        lines.append(f"- 排除用例：{len([c for c in self.test_cases if c.case_type == 'exclusion'])}")
        lines.append("")
        
        lines.append("## 2. 验证结果")
        lines.append("")
        if validation_result.get("success"):
            lines.append("✅ 所有测试通过")
        else:
            lines.append(f"❌ 测试失败")
        
        lines.append(f"- 通过：{validation_result.get('passed', 0)}")
        lines.append(f"- 失败：{validation_result.get('failed', 0)}")
        lines.append(f"- 错误：{validation_result.get('errors', 0)}")
        lines.append("")
        
        lines.append("## 3. 规则覆盖率")
        lines.append("")
        lines.append(self.generate_coverage_report(coverage))
        lines.append("")
        
        lines.append("## 4. 测试用例列表")
        lines.append("")
        lines.append("| 用例编号 | 类型 | 描述 | 预期 DRG | 优先级 |")
        lines.append("|---------|------|------|---------|-------|")
        
        for case in self.test_cases:
            lines.append(f"| {case.case_id} | {case.case_type} | {case.description} | {case.expected_drg or '无'} | {case.priority} |")
        
        lines.append("")
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        
        return path
    
    def write_and_submit(
        self,
        output_dir: str,
        doc_server_url: str = "http://localhost:5000",
        api_key: str = None,
        related_docs: List[str] = None
    ) -> Dict[str, Any]:
        """
        生成测试文件并提交到虚拟文档系统
        
        Args:
            output_dir: 测试文件输出目录
            doc_server_url: 虚拟文档系统服务端地址
            api_key: API 认证密钥
            related_docs: 关联文档 ID 列表
            
        Returns:
            包含本地路径和提交结果的字典
        """
        # 步骤 1: 生成本地测试文件
        test_files = self.generate_pytest_code(output_dir)
        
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
            
            for test_file in test_files:
                filename = os.path.basename(test_file)
                
                result = client.submit_file(
                    title=f"测试用例 - {filename}",
                    doc_type="test",
                    file_path=test_file,
                    generated_by="Test_Agent",
                    metadata={
                        "file_type": "pytest",
                        "file_size": os.path.getsize(test_file)
                    },
                    related_docs=related_docs
                )
                
                submission_results[filename] = {
                    "doc_id": result.doc_id,
                    "version": result.version,
                    "status": result.status,
                    "message": result.message
                }
                
        except Exception as e:
            self._log(f"  [警告] 提交到文档系统失败：{e}")
            for test_file in test_files:
                filename = os.path.basename(test_file)
                submission_results[filename] = {
                    "status": "failed",
                    "error": str(e)
                }
        
        return {
            "local_paths": test_files,
            "submissions": submission_results
        }


if __name__ == "__main__":
    import sys
    
    # 添加 part_4 路径用于提交 SDK
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_4"))
    
    print("测试用例生成智能体 - 示例")
    print("=" * 60)
    
    rules_file = os.path.join(os.path.dirname(__file__), "..", "part_1", "example_rules.json")
    output_dir = os.path.join(os.path.dirname(__file__), "output")
    
    if not os.path.exists(rules_file):
        print(f"规则文件不存在：{rules_file}")
        sys.exit(1)
    
    agent = TestCaseGeneratorAgent(rules_file, verbose=True)
    
    # 步骤 1: 生成所有测试用例
    test_cases = agent.generate_all()
    
    # 步骤 2: 生成可执行测试代码（原有功能）
    test_files = agent.generate_pytest_code(output_dir)
    
    # 步骤 3: 分析覆盖率
    coverage = agent.analyze_coverage()
    print("\n" + agent.generate_coverage_report(coverage))
    
    # 步骤 4: 自动化验证
    validation = agent.validate_tests(output_dir)
    
    # 步骤 5: 生成测试报告
    report_path = agent.generate_test_report(validation, coverage, output_dir)
    print(f"\n测试报告已生成：{report_path}")
    
    # 步骤 6: 提交到虚拟文档系统（集成模式）
    print("\n" + "=" * 60)
    print("提交到虚拟文档系统")
    print("=" * 60)
    
    try:
        from doc_submission_sdk import DocumentSubmissionClient
        
        client = DocumentSubmissionClient(
            server_url="http://localhost:5000",
            offline_cache=True
        )
        
        # 提交测试文件
        for test_file in test_files:
            filename = os.path.basename(test_file)
            
            result = client.submit_file(
                title=f"测试用例 - {filename}",
                doc_type="test",
                file_path=test_file,
                generated_by="Test_Agent",
                metadata={
                    "file_type": "pytest",
                    "file_size": os.path.getsize(test_file)
                }
            )
            
            if result.status == "success":
                print(f"  [成功] {filename}: {result.doc_id} (v{result.version})")
            else:
                print(f"  [缓存] {filename}: 已缓存到本地")
        
        # 提交测试报告
        with open(report_path, 'r', encoding='utf-8') as f:
            report_content = f.read()
        
        result = client.submit(
            title="DRG 测试报告",
            doc_type="coverage",
            content=report_content,
            generated_by="Test_Agent",
            metadata={
                "total_cases": len(test_cases),
                "validation_passed": validation.get("success", False)
            }
        )
        
        if result.status == "success":
            print(f"  [成功] test_report.md: {result.doc_id} (v{result.version})")
        else:
            print(f"  [缓存] test_report.md: 已缓存到本地")
        
        if client.get_cache_count() > 0:
            print(f"\n  缓存目录：{client.cache_dir}")
            print(f"  待服务端恢复后自动提交")
            
    except ImportError:
        print("  [跳过] 未找到 part_4 提交 SDK")
    except Exception as e:
        print(f"  [警告] 提交失败：{e}")
