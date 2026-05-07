import json
import xml.etree.ElementTree as ET
import time
from typing import Dict, List, Optional, Tuple, Any
from functools import lru_cache
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 常量定义
NODE_TYPES = {
    'MDC': 'MDC',
    'ADRG': 'ADRG', 
    'DRG': 'DRG'
}

class DecisionNode():
    """
    决策树节点
    
    Attributes:
        node_type (str): 节点类型 (MDC/ADRG/DRG)
        code (str): 节点编码
        name (str): 节点名称
        conditions (dict): 条件字典
        parent (str): 父节点编码
        children (list): 子节点列表
    """
    def __init__(self, node_type: str, code: str, name: str = None, conditions: dict = None, parent: str = None):
        self.node_type = node_type  # MDC, ADRG, DRG
        self.code = code
        self.name = name or ""
        self.conditions = conditions or {}
        self.parent = parent
        self.children = []
    
    def add_child(self, child_node):
        """添加子节点"""
        self.children.append(child_node)
    
    def __repr__(self):
        return f"DecisionNode({self.node_type}={self.code})"


class DecisionTree():
    """
    三层决策树结构
    """
    def __init__(self):
        self.root_nodes = {}  # MDC nodes
        self.all_nodes = {}   # All nodes by code
    
    def add_node(self, node_or_code, parent=None, **kwargs):
        """添加节点到决策树"""
        if isinstance(node_or_code, DecisionNode):
            node = node_or_code
        else:
            node = DecisionNode(
                node_type=kwargs.get('node_type', 'DRG'),
                code=node_or_code,
                name=kwargs.get('name'),
                conditions=kwargs.get('conditions'),
                parent=parent
            )
        
        self.all_nodes[node.code] = node
        
        if parent is None:
            self.root_nodes[node.code] = node
        else:
            parent_node = self.all_nodes.get(parent)
            if parent_node:
                parent_node.add_child(node)
        
        return node
    
    def get_node(self, code):
        """获取节点"""
        return self.all_nodes.get(code)
    
    def get_children(self, parent_code):
        """获取子节点"""
        parent_node = self.all_nodes.get(parent_code)
        return parent_node.children if parent_node else []
    
    def traverse(self, start_code=None):
        """遍历决策树"""
        if start_code:
            node = self.all_nodes.get(start_code)
            if not node:
                return []
            result = [node]
            for child in node.children:
                result.extend(self.traverse(child.code))
            return result
        else:
            result = []
            for root_node in self.root_nodes.values():
                result.extend(self.traverse(root_node.code))
            return result


class DRGRuleEngine():
    """
    DRG 分组规则引擎
    核心：基于三层决策树的精确匹配
    """
    
    def __init__(self, rule_base_path):
        self.rule_base = self._load_rules(rule_base_path)
        self.decision_tree = self._build_decision_tree()

    def _parse_rule_structure(self, data, rules):
        """
        解析规则数据结构
        将原始数据转换为内部规则格式
        """
        if not data:
            return
        
        # 解析 MDC 规则
        if "mdc" in data or "mdc_rules" in data:
            mdc_data = data.get("mdc_rules") or data.get("mdc")
            if mdc_data:
                for mdc_code, mdc_info in mdc_data.items():
                    rules["mdc_rules"][mdc_code] = {
                        "name": mdc_info.get("name", ""),
                        "diagnosis_codes": mdc_info.get("diagnosis_codes", []),
                        "diagnosis_names": mdc_info.get("diagnosis_names", []),
                        "conditions": mdc_info.get("conditions", {})
                    }
        
        # 解析 ADRG 规则
        if "adrg" in data or "adrg_rules" in data:
            adrg_data = data.get("adrg_rules") or data.get("adrg")
            if adrg_data:
                for adrg_code, adrg_info in adrg_data.items():
                    rules["adrg_rules"][adrg_code] = {
                        "name": adrg_info.get("name", ""),
                        "mdc": adrg_info.get("mdc", ""),
                        "diagnoses": adrg_info.get("diagnoses", []),
                        "diagnosis_names": adrg_info.get("diagnosis_names", []),
                        "procedures": adrg_info.get("procedures", []),
                        "procedure_names": adrg_info.get("procedure_names", []),
                        "requires_procedure": adrg_info.get("requires_procedure", False),
                        "conditions": adrg_info.get("conditions", {})
                    }
        
        # 解析 DRG 规则
        if "drg" in data or "drg_rules" in data:
            drg_data = data.get("drg_rules") or data.get("drg")
            if drg_data:
                for drg_code, drg_info in drg_data.items():
                    rules["drg_rules"][drg_code] = {
                        "name": drg_info.get("name", ""),
                        "adrg": drg_info.get("adrg", ""),
                        "conditions": drg_info.get("conditions", {})
                    }
        
        # 解析 MCC/CC 列表
        rules["mcc_list"] = data.get("mcc_list", [])
        rules["mcc_names"] = data.get("mcc_names", [])
        rules["cc_list"] = data.get("cc_list", [])
        rules["cc_names"] = data.get("cc_names", [])
        
        # 解析排除表
        rules["exclusion_table"] = data.get("exclusion_table", {})
        
        # 解析特殊规则
        rules["special_rules"] = data.get("special_rules", [])

    def _load_rules(self, path):
        """
        加载 DRG 分组规则
        支持多种格式：JSON、XML、Excel
        """
        rules = {
            "mdc_rules": {},      # MDC 规则：{mdc_code: {diagnosis_codes: [], ...}}
            "adrg_rules": {},     # ADRG 规则：{adrg_code: {mdc: "", diagnoses: [], procedures: []}}
            "drg_rules": {},      # DRG 细分规则：{drg_code: {adrg: "", conditions: {...}}}
            "mcc_list": [],       # MCC 列表
            "cc_list": [],        # CC 列表
            "exclusion_table": {}, # 排除表
            "special_rules": [],  # 特殊规则
        }
        
        # 从文件中加载规则
        try:
            with open(path, 'r', encoding='utf-8') as f:
                if path.endswith('.json'):
                    data = json.load(f)
                elif path.endswith('.xml'):
                    tree = ET.parse(path)
                    data = self._parse_xml_rules(tree)
                elif path.endswith('.xlsx') or path.endswith('.xls'):
                    data = self._load_excel_rules(path)
                else:
                    raise ValueError(f"Unsupported file format: {path}")
                
                # 解析规则结构
                self._parse_rule_structure(data, rules)
        except FileNotFoundError:
            print(f"Error: Rule file not found: {path}")
            raise
        except Exception as e:
            print(f"Error loading rules: {e}")
            raise
        
        return rules
    
    def _parse_xml_rules(self, tree):
        """
        解析 XML 格式的规则
        """
        root = tree.getroot()
        data = {
            "mdc_rules": {},
            "adrg_rules": {},
            "drg_rules": {},
            "mcc_list": [],
            "cc_list": [],
            "exclusion_table": {},
            "special_rules": []
        }
        
        # 解析 MDC
        mdc_elem = root.find("mdc_rules") or root.find("mdc")
        if mdc_elem is not None:
            for mdc_node in mdc_elem.findall("mdc"):
                mdc_code = mdc_node.get("code")
                if mdc_code:
                    data["mdc_rules"][mdc_code] = {
                        "name": mdc_node.get("name", ""),
                        "diagnosis_codes": [
                            code.text for code in mdc_node.findall("diagnosis_codes/code")
                        ],
                        "conditions": self._parse_xml_conditions(mdc_node)
                    }
        
        # 解析 ADRG
        adrg_elem = root.find("adrg_rules") or root.find("adrg")
        if adrg_elem is not None:
            for adrg_node in adrg_elem.findall("adrg"):
                adrg_code = adrg_node.get("code")
                if adrg_code:
                    data["adrg_rules"][adrg_code] = {
                        "name": adrg_node.get("name", ""),
                        "mdc": adrg_node.get("mdc", ""),
                        "diagnoses": [
                            diag.text for diag in adrg_node.findall("diagnoses/diagnosis")
                        ],
                        "procedures": [
                            proc.text for proc in adrg_node.findall("procedures/procedure")
                        ],
                        "requires_procedure": adrg_node.get("requires_procedure", "false").lower() == "true",
                        "conditions": self._parse_xml_conditions(adrg_node)
                    }
        
        # 解析 DRG
        drg_elem = root.find("drg_rules") or root.find("drg")
        if drg_elem is not None:
            for drg_node in drg_elem.findall("drg"):
                drg_code = drg_node.get("code")
                if drg_code:
                    data["drg_rules"][drg_code] = {
                        "name": drg_node.get("name", ""),
                        "adrg": drg_node.get("adrg", ""),
                        "conditions": self._parse_xml_conditions(drg_node)
                    }
        
        # 解析 MCC/CC 列表
        mcc_elem = root.find("mcc_list")
        if mcc_elem is not None:
            data["mcc_list"] = [code.text for code in mcc_elem.findall("code")]
        
        cc_elem = root.find("cc_list")
        if cc_elem is not None:
            data["cc_list"] = [code.text for code in cc_elem.findall("code")]
        
        # 解析排除表
        excl_elem = root.find("exclusion_table")
        if excl_elem is not None:
            for excl_node in excl_elem.findall("rule"):
                adrg_code = excl_node.get("adrg")
                if adrg_code:
                    data["exclusion_table"][adrg_code] = [
                        cond.text for cond in excl_node.findall("condition")
                    ]
        
        return data
    
    def _parse_xml_conditions(self, node):
        """解析 XML 中的条件节点"""
        conditions = {}
        cond_elem = node.find("conditions")
        if cond_elem is not None:
            for child in cond_elem:
                if child.tag == "min_age":
                    conditions["min_age"] = int(child.text)
                elif child.tag == "max_age":
                    conditions["max_age"] = int(child.text)
                elif child.tag == "requires_mcc":
                    conditions["requires_mcc"] = child.text.lower() == "true"
                elif child.tag == "requires_cc":
                    conditions["requires_cc"] = child.text.lower() == "true"
                elif child.tag == "no_cc":
                    conditions["no_cc"] = child.text.lower() == "true"
                elif child.tag == "discharge_status":
                    conditions["discharge_status"] = [
                        status.text for status in child.findall("status")
                    ]
        return conditions
    
    def _load_excel_rules(self, path):
        """
        加载 Excel 格式的规则
        """
        try:
            import pandas as pd
        except ImportError:
            raise ImportError("pandas is required to load Excel rules")
        
        data = {
            "mdc_rules": {},
            "adrg_rules": {},
            "drg_rules": {},
            "mcc_list": [],
            "cc_list": [],
            "exclusion_table": {},
            "special_rules": []
        }
        
        # 读取 Excel 文件的不同 sheet
        try:
            xls = pd.ExcelFile(path)
            
            if "MDC" in xls.sheet_names:
                mdc_df = pd.read_excel(path, sheet_name="MDC")
                for _, row in mdc_df.iterrows():
                    mdc_code = str(row.get("code", ""))
                    if mdc_code:
                        data["mdc_rules"][mdc_code] = {
                            "name": row.get("name", ""),
                            "diagnosis_codes": self._parse_excel_list(row.get("diagnosis_codes", "")),
                            "conditions": {}
                        }
            
            if "ADRG" in xls.sheet_names:
                adrg_df = pd.read_excel(path, sheet_name="ADRG")
                for _, row in adrg_df.iterrows():
                    adrg_code = str(row.get("code", ""))
                    if adrg_code:
                        data["adrg_rules"][adrg_code] = {
                            "name": row.get("name", ""),
                            "mdc": str(row.get("mdc", "")),
                            "diagnoses": self._parse_excel_list(row.get("diagnoses", "")),
                            "procedures": self._parse_excel_list(row.get("procedures", "")),
                            "requires_procedure": row.get("requires_procedure", False),
                            "conditions": {}
                        }
            
            if "DRG" in xls.sheet_names:
                drg_df = pd.read_excel(path, sheet_name="DRG")
                for _, row in drg_df.iterrows():
                    drg_code = str(row.get("code", ""))
                    if drg_code:
                        data["drg_rules"][drg_code] = {
                            "name": row.get("name", ""),
                            "adrg": str(row.get("adrg", "")),
                            "conditions": {}
                        }
            
            if "MCC" in xls.sheet_names:
                mcc_df = pd.read_excel(path, sheet_name="MCC")
                data["mcc_list"] = [str(code) for code in mcc_df.iloc[:, 0].tolist()]
            
            if "CC" in xls.sheet_names:
                cc_df = pd.read_excel(path, sheet_name="CC")
                data["cc_list"] = [str(code) for code in cc_df.iloc[:, 0].tolist()]
            
        except Exception as e:
            raise Exception(f"Error loading Excel rules: {e}")
        
        return data
    
    def _parse_excel_list(self, value):
        """解析 Excel 单元格中的列表（可能是逗号分隔的字符串）"""
        if isinstance(value, list):
            return [str(v).strip() for v in value if v]
        elif isinstance(value, str):
            return [v.strip() for v in value.split(",") if v.strip()]
        return []
    
    def _build_decision_tree(self):
        """
        构建 DRG 决策树
        三层结构：MDC → ADRG → DRG
        """
        decision_tree = DecisionTree()
        
        # 第一层：MDC 节点
        for mdc_code, mdc_rule in self.rule_base["mdc_rules"].items():
            mdc_node = DecisionNode(
                node_type="MDC",
                code=mdc_code,
                name=mdc_rule.get("name"),
                conditions=mdc_rule.get("conditions")
            )
            decision_tree.add_node(mdc_node)
            
            # 第二层：ADRG 节点
            for adrg_code, adrg_rule in self.rule_base["adrg_rules"].items():
                if adrg_rule.get("mdc") == mdc_code:
                    adrg_node = DecisionNode(
                        node_type="ADRG",
                        code=adrg_code,
                        name=adrg_rule.get("name"),
                        conditions=adrg_rule.get("conditions"),
                        parent=mdc_code
                    )
                    decision_tree.add_node(adrg_node, parent=mdc_code)
                    
                    # 第三层：DRG 节点
                    for drg_code, drg_rule in self.rule_base["drg_rules"].items():
                        if drg_rule.get("adrg") == adrg_code:
                            drg_node = DecisionNode(
                                node_type="DRG",
                                code=drg_code,
                                name=drg_rule.get("name"),
                                conditions=drg_rule.get("conditions"),
                                parent=adrg_code
                            )
                            decision_tree.add_node(drg_node, parent=adrg_code)
        
        return decision_tree
    
    def _is_excluded(self, adrg_code, features):
        """
        检查是否被排除表排除
        """
        exclusion_rules = self.rule_base["exclusion_table"].get(adrg_code, [])
        
        if not exclusion_rules:
            return False
        
        # 检查每个排除条件
        for condition in exclusion_rules:
            # 解析排除条件（格式可能为 "diagnosis:XXX" 或 "procedure:YYY"）
            if condition.startswith("diagnosis:"):
                diag_code = condition.split(":", 1)[1]
                if diag_code in features.get("other_diagnoses", []):
                    return True
            elif condition.startswith("procedure:"):
                proc_code = condition.split(":", 1)[1]
                if proc_code == features.get("main_procedure"):
                    return True
            elif condition.startswith("age<"):
                try:
                    max_age = int(condition.split("<")[1])
                    if features.get("age", 0) < max_age:
                        return True
                except (ValueError, IndexError):
                    pass
            elif condition.startswith("age>"):
                try:
                    min_age = int(condition.split(">")[1])
                    if features.get("age", 0) > min_age:
                        return True
                except (ValueError, IndexError):
                    pass
        
        return False

    def _calculate_confidence(self, reasoning_steps, features):
        """
        计算分组结果的置信度
        基于推理步骤的完整性和特征匹配度
        """
        if not reasoning_steps:
            return 0.0
        
        # 基础置信度
        confidence = 0.5
        
        # 每完成一个推理步骤增加置信度
        step_bonus = 0.1
        confidence += min(len(reasoning_steps) * step_bonus, 0.4)
        
        # 检查特征完整性
        required_features = ["main_diagnosis"]
        optional_features = ["main_procedure", "other_diagnoses", "age", "discharge_status"]
        
        feature_score = 0
        for feature in required_features:
            if feature in features and features[feature]:
                feature_score += 0.3
        
        for feature in optional_features:
            if feature in features and features[feature]:
                feature_score += 0.1
        
        confidence *= (0.6 + min(feature_score, 0.4))
        
        # 确保置信度在合理范围内
        return max(0.0, min(1.0, confidence))

    def classify(self, features):
        """
        执行 DRG 分组
        返回：(result_dict, reasoning_path, confidence)
        result_dict 包含：
            - group_code: DRG 组号
            - group_name: DRG 组名
            - full_code: 完整编码（可选）
        """
        reasoning_steps = []
        
        try:
            # 步骤 1: 确定 MDC
            mdc = self._determine_mdc(features)
            reasoning_steps.append(f"1. 主要诊断{features.get('main_diagnosis', '未知')} → MDC{mdc if mdc else '未找到'}")
            
            if not mdc:
                return (None, reasoning_steps, 0.0)
            
            # 步骤 2: 确定 ADRG
            adrg = self._determine_adrg(mdc, features)
            reasoning_steps.append(f"2. MDC{mdc} + 手术{features.get('main_procedure', '无')} → ADRG{adrg if adrg else '未找到'}")
            
            if not adrg:
                return (None, reasoning_steps, 0.0)
            
            # 步骤 3: 检查排除表
            if self._is_excluded(adrg, features):
                reasoning_steps.append(f"3. ADRG{adrg} 被排除表排除")
                return (None, reasoning_steps, 0.0)
            
            # 步骤 4: 判断 MCC/CC
            mcc_present, cc_present = self._check_mcc_cc(features)
            reasoning_steps.append(f"4. MCC: {mcc_present}, CC: {cc_present}")
            
            # 步骤 5: 确定最终 DRG
            drg_code = self._determine_drg(adrg, features, mcc_present, cc_present)
            reasoning_steps.append(f"5. ADRG{adrg} + MCC/CC → DRG{drg_code if drg_code else '未找到'}")
            
            # 构建结果字典（包含组号和组名）
            result = None
            if drg_code:
                drg_rule = self.rule_base["drg_rules"].get(drg_code, {})
                result = {
                    "group_code": drg_code,      # DRG 组号
                    "group_name": drg_rule.get("name", ""),  # DRG 组名
                    "full_code": drg_code        # 完整编码（与 group_code 相同，为兼容性保留）
                }
            
            # 计算置信度
            confidence = self._calculate_confidence(reasoning_steps, features)
            
            return (result, reasoning_steps, confidence)
        
        except Exception as e:
            reasoning_steps.append(f"错误：{str(e)}")
            return (None, reasoning_steps, 0.0)
    
    def _diagnosis_matches(self, main_diagnosis: str, diagnosis_codes: List[str], diagnosis_names: List[str] = None) -> bool:
        """检查诊断是否匹配（支持编码和名称匹配）"""
        if not main_diagnosis:
            return False
        
        # 尝试编码匹配
        if diagnosis_codes:
            if self._cached_diagnosis_matches(main_diagnosis, tuple(diagnosis_codes)):
                return True
        
        # 尝试名称匹配
        if diagnosis_names and main_diagnosis in diagnosis_names:
            return True
        
        return False

    def _procedure_matches(self, main_procedure: str, procedure_codes: List[str], procedure_names: List[str] = None) -> bool:
        """检查手术是否匹配（支持编码和名称匹配）"""
        if not main_procedure:
            return False
        
        # 尝试编码匹配
        if procedure_codes:
            if self._cached_procedure_matches(main_procedure, tuple(procedure_codes)):
                return True
        
        # 尝试名称匹配
        if procedure_names and main_procedure in procedure_names:
            return True
        
        return False

    def _determine_mdc(self, features):
        """确定主要诊断类别 (MDC)"""
        main_diagnosis = features.get("main_diagnosis")
        
        if not main_diagnosis:
            return None
        
        for mdc_code, rule in self.rule_base["mdc_rules"].items():
            # 检查主要诊断是否在该 MDC 的诊断列表中（支持编码和名称）
            diagnosis_codes = rule.get("diagnosis_codes", [])
            diagnosis_names = rule.get("diagnosis_names", [])
            if self._diagnosis_matches(main_diagnosis, diagnosis_codes, diagnosis_names):
                # 检查特殊条件（如年龄限制）
                conditions = rule.get("conditions", {})
                if self._check_conditions(features, conditions):
                    return mdc_code
        
        return None
    
    def _determine_adrg(self, mdc, features):
        """确定 ADRG"""
        main_diagnosis = features.get("main_diagnosis")
        main_procedure = features.get("main_procedure")
        
        for adrg_code, rule in self.rule_base["adrg_rules"].items():
            if rule.get("mdc") != mdc:
                continue
            
            # 检查诊断匹配（支持编码和名称）
            diagnosis_codes = rule.get("diagnoses", [])
            diagnosis_names = rule.get("diagnosis_names", [])
            diagnosis_match = self._diagnosis_matches(
                main_diagnosis, 
                diagnosis_codes,
                diagnosis_names
            )
            
            # 检查手术匹配（支持编码和名称）
            procedure_match = True
            if rule.get("requires_procedure", False):
                if not main_procedure:
                    procedure_match = False
                else:
                    procedure_codes = rule.get("procedures", [])
                    procedure_names = rule.get("procedure_names", [])
                    procedure_match = self._procedure_matches(
                        main_procedure,
                        procedure_codes,
                        procedure_names
                    )
            
            if diagnosis_match and procedure_match:
                return adrg_code
        
        return None
    
    def _check_mcc_cc(self, features):
        """判断是否存在 MCC/CC（支持编码和名称匹配）"""
        mcc_present = False
        cc_present = False
        
        mcc_codes = self.rule_base.get("mcc_list", [])
        mcc_names = self.rule_base.get("mcc_names", [])
        cc_codes = self.rule_base.get("cc_list", [])
        cc_names = self.rule_base.get("cc_names", [])
        
        # 检查次要诊断列表
        for diagnosis in features.get("other_diagnoses", []):
            # 检查 MCC（编码或名称匹配）
            if diagnosis in mcc_codes or diagnosis in mcc_names:
                mcc_present = True
                break  # 只要有一个 MCC 就返回 True
            
            # 检查 CC（编码或名称匹配）
            if diagnosis in cc_codes or diagnosis in cc_names:
                cc_present = True
                # 继续检查，可能还有 MCC
        
        return mcc_present, cc_present
    
    def _check_conditions(self, features, conditions):
        """检查是否满足条件"""
        if not conditions:
            return True
        
        # 检查年龄条件
        age = features.get("age")
        if "min_age" in conditions:
            if age is None or age < conditions["min_age"]:
                return False
        if "max_age" in conditions:
            if age is None or age > conditions["max_age"]:
                return False
        
        # 检查转归条件
        discharge = features.get("discharge_status")
        if "discharge_status" in conditions:
            if discharge is None or discharge not in conditions["discharge_status"]:
                return False
        
        return True
    
    def _determine_drg(self, adrg, features, mcc_present, cc_present):
        """确定最终 DRG"""
        candidate_drgs = []
        
        for drg_code, rule in self.rule_base["drg_rules"].items():
            if rule.get("adrg") != adrg:
                continue
            
            # 检查条件
            conditions = rule.get("conditions", {})
            matches_all = True
            
            # 检查 MCC/CC 条件
            if conditions.get("requires_mcc", False) and not mcc_present:
                matches_all = False
            elif conditions.get("requires_cc", False) and not (mcc_present or cc_present):
                matches_all = False
            elif conditions.get("no_cc", False) and (mcc_present or cc_present):
                matches_all = False
            
            # 检查年龄条件
            age = features.get("age")
            if "min_age" in conditions and (age is None or age < conditions["min_age"]):
                matches_all = False
            if "max_age" in conditions and (age is None or age > conditions["max_age"]):
                matches_all = False
            
            # 检查转归条件
            discharge = features.get("discharge_status")
            if "discharge_status" in conditions:
                if discharge is None or discharge not in conditions["discharge_status"]:
                    matches_all = False
            
            if matches_all:
                candidate_drgs.append(drg_code)
        
        # 如果有多个匹配，按优先级选择
        if candidate_drgs:
            # 优先选择 MCC 组，然后 CC 组，最后无 CC 组
            sorted_drgs = self._prioritize_drgs(candidate_drgs, mcc_present, cc_present)
            return sorted_drgs[0] if sorted_drgs else None
        
        return None
    
    def _prioritize_drgs(self, candidate_drgs, mcc_present, cc_present):
        """
        对候选 DRG 进行优先级排序
        优先级：MCC 组 > CC 组 > 无 CC 组
        """
        # 根据 MCC/CC 状态对 DRG 进行排序
        def drg_priority(drg_code):
            rule = self.rule_base["drg_rules"].get(drg_code, {})
            conditions = rule.get("conditions", {})
            
            # MCC 组优先级最高
            if conditions.get("requires_mcc", False):
                return 0 if mcc_present else 3
            # CC 组次之
            elif conditions.get("requires_cc", False):
                return 1 if (mcc_present or cc_present) else 3
            # 无 CC 组
            elif conditions.get("no_cc", False):
                return 2 if not (mcc_present or cc_present) else 3
            else:
                return 1
        
        return sorted(candidate_drgs, key=drg_priority)
    
    def get_drg_info(self, drg_code):
        """获取 DRG 的详细信息"""
        node = self.decision_tree.get_node(drg_code)
        if not node:
            return None
        
        # 获取父节点（ADRG）
        adrg_node = None
        if node.parent:
            adrg_node = self.decision_tree.get_node(node.parent)
        
        # 获取祖父节点（MDC）
        mdc_node = None
        if adrg_node and adrg_node.parent:
            mdc_node = self.decision_tree.get_node(adrg_node.parent)
        
        return {
            "drg_code": drg_code,
            "drg_name": node.name,
            "adrg_code": adrg_node.code if adrg_node else None,
            "adrg_name": adrg_node.name if adrg_node else None,
            "mdc_code": mdc_node.code if mdc_node else None,
            "mdc_name": mdc_node.name if mdc_node else None,
            "conditions": node.conditions
        }
    
    @staticmethod
    def convert_case_to_features(case: Dict[str, Any]) -> Dict[str, Any]:
        """
        将用例 JSON 格式转换为引擎期望的 features 格式
        
        支持两种输入格式：
        1. 完整编码格式（drg_example.json）：包含疾病编码、手术编码
        2. 无编码格式（drg_example_nocode.json）：只有疾病名称、手术名称
        
        Args:
            case: 用例字典，包含以下字段：
                - 性别 (str): "男" 或 "女"
                - 年龄 (int): 患者年龄
                - 主要诊断 (dict/str): 疾病信息
                - 次要诊断列表 (list): 其他诊断列表
                - 主要手术 (dict/str): 主要手术信息
                - 其他手术列表 (list): 其他手术列表
        
        Returns:
            features 字典，包含：
                - main_diagnosis (str): 主要诊断编码或名称
                - main_procedure (str): 主要手术编码或名称
                - other_diagnoses (list): 其他诊断编码或名称列表
                - age (int): 患者年龄
                - gender (str): 性别 ("male"/"female")
                - discharge_status (str): 出院状态（如果提供）
        
        Examples:
            >>> case = {
            ...     "年龄": 72,
            ...     "性别": "男",
            ...     "主要诊断": {"疾病名称": "胃窦恶性肿瘤", "疾病编码": "C16.301"},
            ...     "次要诊断列表": [{"疾病名称": "肠粘连", "疾病编码": "K66.002"}],
            ...     "主要手术": {"手术名称": "腹腔镜胃大部切除", "手术编码": "43.7x03"}
            ... }
            >>> features = DRGRuleEngine.convert_case_to_features(case)
            >>> print(features["main_diagnosis"])
            'C16.301'
        """
        features = {}
        
        # 提取年龄
        age = case.get("年龄")
        if age is not None:
            try:
                features["age"] = int(age)
            except (ValueError, TypeError):
                logger.warning(f"无效的年龄值：{age}，已忽略")
        
        # 提取性别
        gender = case.get("性别")
        if gender:
            gender_map = {"男": "male", "女": "female", "male": "male", "female": "female"}
            features["gender"] = gender_map.get(gender, gender)
        
        # 提取主要诊断（优先使用编码，其次使用名称）
        main_diagnosis = case.get("主要诊断")
        if main_diagnosis:
            if isinstance(main_diagnosis, dict):
                # 优先使用疾病编码，如果没有则使用疾病名称
                features["main_diagnosis"] = (
                    main_diagnosis.get("疾病编码") or 
                    main_diagnosis.get("疾病名称") or
                    ""
                )
            elif isinstance(main_diagnosis, str):
                # 直接是字符串（无编码格式）
                features["main_diagnosis"] = main_diagnosis.strip()
            else:
                logger.warning(f"主要诊断格式不支持：{type(main_diagnosis)}")
                features["main_diagnosis"] = ""
        
        # 提取次要诊断列表
        other_diagnoses = []
        secondary_diagnoses = case.get("次要诊断列表", [])
        if secondary_diagnoses:
            for diag in secondary_diagnoses:
                if isinstance(diag, dict):
                    # 优先使用疾病编码，其次使用疾病名称
                    code_or_name = (
                        diag.get("疾病编码") or 
                        diag.get("疾病名称") or
                        ""
                    )
                    if code_or_name:
                        other_diagnoses.append(code_or_name)
                elif isinstance(diag, str):
                    # 直接是字符串
                    diag_stripped = diag.strip()
                    if diag_stripped:
                        other_diagnoses.append(diag_stripped)
                else:
                    logger.warning(f"次要诊断格式不支持：{type(diag)}，已跳过")
        if other_diagnoses:  # 只在有内容时添加
            features["other_diagnoses"] = other_diagnoses
        
        # 提取主要手术（优先使用编码，其次使用名称）
        main_procedure = case.get("主要手术")
        if main_procedure:
            if isinstance(main_procedure, dict):
                # 优先使用手术编码，如果没有则使用手术名称
                features["main_procedure"] = (
                    main_procedure.get("手术编码") or 
                    main_procedure.get("手术名称") or
                    ""
                )
            elif isinstance(main_procedure, str):
                # 直接是字符串（无编码格式）
                features["main_procedure"] = main_procedure.strip()
            else:
                logger.warning(f"主要手术格式不支持：{type(main_procedure)}")
                features["main_procedure"] = ""
        
        # 提取其他手术列表（可选，用于扩展功能）
        other_procedures = []
        other_procedures_list = case.get("其他手术列表", [])
        if other_procedures_list:
            for proc in other_procedures_list:
                if isinstance(proc, dict):
                    # 优先使用手术编码，其次使用手术名称
                    code_or_name = (
                        proc.get("手术编码") or 
                        proc.get("手术名称") or
                        ""
                    )
                    if code_or_name:
                        other_procedures.append(code_or_name)
                elif isinstance(proc, str):
                    # 直接是字符串
                    proc_stripped = proc.strip()
                    if proc_stripped:
                        other_procedures.append(proc_stripped)
                else:
                    logger.warning(f"其他手术格式不支持：{type(proc)}，已跳过")
        if other_procedures:  # 只在有内容时添加
            features["other_procedures"] = other_procedures
        
        # 提取出院状态（如果提供）
        discharge_status = case.get("出院状态") or case.get("discharge_status")
        if discharge_status:
            # 标准化出院状态
            discharge_map = {
                "home": "home", "回家": "home", "出院回家": "home",
                "transfer": "transfer", "转院": "transfer",
                "death": "death", "死亡": "death",
                "other": "other", "其他": "other"
            }
            features["discharge_status"] = discharge_map.get(discharge_status, discharge_status)
        
        # 提取呼吸机使用时长（新生儿相关）
        ventilator_hours = case.get("呼吸机使用时长") or case.get("ventilator_hours")
        if ventilator_hours is not None:
            try:
                features["ventilator_hours"] = float(ventilator_hours)
            except (ValueError, TypeError):
                logger.warning(f"无效的呼吸机时长：{ventilator_hours}，已忽略")
        
        # 提取出生体重（新生儿相关）
        weight = case.get("出生体重") or case.get("weight")
        if weight is not None:
            try:
                features["weight"] = float(weight)
            except (ValueError, TypeError):
                logger.warning(f"无效的出生体重：{weight}，已忽略")
        
        return features
    
    @staticmethod
    def convert_cases_to_features_list(cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        批量转换用例列表为 features 列表
        
        Args:
            cases: 用例字典列表
        
        Returns:
            features 字典列表
        
        Examples:
            >>> import json
            >>> with open('drg_example.json', 'r', encoding='utf-8') as f:
            ...     cases = json.load(f)
            >>> features_list = DRGRuleEngine.convert_cases_to_features_list(cases)
            >>> print(len(features_list))
            3
        """
        if not cases:
            return []
        
        features_list = []
        for i, case in enumerate(cases):
            try:
                features = DRGRuleEngine.convert_case_to_features(case)
                features_list.append(features)
            except Exception as e:
                logger.error(f"转换第 {i+1} 个用例时出错：{e}")
                # 添加空 features 以保持索引一致
                features_list.append({})
        
        return features_list
    
    def validate_features(self, features):
        """验证输入特征的完整性"""
        required = ["main_diagnosis"]
        optional = ["main_procedure", "other_diagnoses", "age", "discharge_status"]
        
        missing_required = []
        for field in required:
            if field not in features or not features[field]:
                missing_required.append(field)
        
        if missing_required:
            return False, f"缺少必填字段：{', '.join(missing_required)}"
        
        return True, "验证通过"
    
    def batch_classify(self, features_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        批量 DRG 分组
        
        Args:
            features_list: 病例特征列表
            
        Returns:
            分组结果列表，包含原始特征、分组结果、推理过程等
        """
        results = []
        start_time = time.time()
        
        for i, features in enumerate(features_list):
            case_start = time.time()
            
            try:
                drg_code, reasoning_steps, confidence = self.classify(features)
                
                result = {
                    "case_id": i + 1,
                    "features": features,
                    "drg_code": drg_code,
                    "reasoning_steps": reasoning_steps,
                    "confidence": confidence,
                    "processing_time": time.time() - case_start,
                    "success": True
                }
                
            except Exception as e:
                result = {
                    "case_id": i + 1,
                    "features": features,
                    "drg_code": None,
                    "reasoning_steps": [f"处理错误: {str(e)}"],
                    "confidence": 0.0,
                    "processing_time": time.time() - case_start,
                    "success": False,
                    "error": str(e)
                }
            
            results.append(result)
        
        total_time = time.time() - start_time
        logger.info(f"批量处理完成: {len(features_list)} 个病例, 总耗时: {total_time:.2f}秒, 平均: {total_time/len(features_list):.3f}秒/病例")
        
        return results
    
    def analyze_statistics(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        分析分组统计信息
        
        Args:
            results: 批量分组结果
            
        Returns:
            统计分析结果
        """
        if not results:
            return {}
        
        total_cases = len(results)
        successful_cases = sum(1 for r in results if r.get("success", False))
        success_rate = successful_cases / total_cases if total_cases > 0 else 0
        
        # DRG 分布统计
        drg_distribution = {}
        mdc_distribution = {}
        adrg_distribution = {}
        
        confidence_stats = {
            "high": 0,    # > 0.8
            "medium": 0,  # 0.5-0.8
            "low": 0      # < 0.5
        }
        
        processing_times = []
        
        for result in results:
            if not result.get("success", False):
                continue
                
            drg_code = result.get("drg_code")
            confidence = result.get("confidence", 0)
            processing_time = result.get("processing_time", 0)
            
            # DRG 分布
            if drg_code:
                drg_distribution[drg_code] = drg_distribution.get(drg_code, 0) + 1
                
                # 获取 MDC 和 ADRG 信息
                drg_info = self.get_drg_info(drg_code)
                if drg_info:
                    mdc_code = drg_info.get("mdc_code")
                    adrg_code = drg_info.get("adrg_code")
                    
                    if mdc_code:
                        mdc_distribution[mdc_code] = mdc_distribution.get(mdc_code, 0) + 1
                    if adrg_code:
                        adrg_distribution[adrg_code] = adrg_distribution.get(adrg_code, 0) + 1
            
            # 置信度统计
            if confidence > 0.8:
                confidence_stats["high"] += 1
            elif confidence >= 0.5:
                confidence_stats["medium"] += 1
            else:
                confidence_stats["low"] += 1
            
            processing_times.append(processing_time)
        
        # 计算性能指标
        avg_processing_time = sum(processing_times) / len(processing_times) if processing_times else 0
        max_processing_time = max(processing_times) if processing_times else 0
        min_processing_time = min(processing_times) if processing_times else 0
        
        return {
            "total_cases": total_cases,
            "successful_cases": successful_cases,
            "success_rate": success_rate,
            "drg_distribution": drg_distribution,
            "mdc_distribution": mdc_distribution,
            "adrg_distribution": adrg_distribution,
            "confidence_stats": confidence_stats,
            "performance": {
                "avg_processing_time": avg_processing_time,
                "max_processing_time": max_processing_time,
                "min_processing_time": min_processing_time,
                "total_processing_time": sum(processing_times)
            }
        }
    
    @lru_cache(maxsize=1000)
    def _cached_diagnosis_matches(self, main_diagnosis: str, diagnosis_codes_tuple: Tuple[str, ...]) -> bool:
        """
        缓存诊断匹配结果
        """
        diagnosis_codes = list(diagnosis_codes_tuple)
        
        # 精确匹配
        if main_diagnosis in diagnosis_codes:
            return True
        
        # 前缀匹配（支持 ICD 编码的层级匹配）
        for code in diagnosis_codes:
            if main_diagnosis.startswith(code):
                return True
        
        return False
    
    @lru_cache(maxsize=1000) 
    def _cached_procedure_matches(self, main_procedure: str, procedure_codes_tuple: Tuple[str, ...]) -> bool:
        """
        缓存手术匹配结果
        """
        procedure_codes = list(procedure_codes_tuple)
        
        # 精确匹配
        if main_procedure in procedure_codes:
            return True
        
        # 前缀匹配
        for code in procedure_codes:
            if main_procedure.startswith(code):
                return True
        
        return False
    
    def clear_cache(self):
        """
        清除缓存
        """
        self._cached_diagnosis_matches.cache_clear()
        self._cached_procedure_matches.cache_clear()
        logger.info("缓存已清除")
    
    def export_results(self, results: List[Dict[str, Any]], output_path: str, format: str = "json"):
        """
        导出分组结果
        
        Args:
            results: 分组结果列表
            output_path: 输出文件路径
            format: 导出格式 ("json", "csv", "excel")
        """
        try:
            if format.lower() == "json":
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
                    
            elif format.lower() == "csv":
                import csv
                if results:
                    fieldnames = results[0].keys()
                    with open(output_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        for result in results:
                            # 处理嵌套数据
                            row = {}
                            for key, value in result.items():
                                if isinstance(value, (list, dict)):
                                    row[key] = json.dumps(value, ensure_ascii=False)
                                else:
                                    row[key] = value
                            writer.writerow(row)
                            
            elif format.lower() == "excel":
                try:
                    import pandas as pd
                    df = pd.DataFrame(results)
                    df.to_excel(output_path, index=False)
                except ImportError:
                    raise ImportError("导出 Excel 格式需要安装 pandas")
            
            logger.info(f"结果已导出到: {output_path} (格式: {format})")
            
        except Exception as e:
            logger.error(f"导出失败: {e}")
            raise
    
    def validate_rules(self) -> Dict[str, Any]:
        """
        验证规则库的完整性和一致性
        
        Returns:
            验证结果报告
        """
        issues = []
        warnings = []
        
        # 检查 MDC 规则
        for mdc_code, mdc_rule in self.rule_base["mdc_rules"].items():
            if not mdc_rule.get("name"):
                warnings.append(f"MDC {mdc_code} 缺少名称")
            
            if not mdc_rule.get("diagnosis_codes"):
                issues.append(f"MDC {mdc_code} 没有诊断编码列表")
        
        # 检查 ADRG 规则
        for adrg_code, adrg_rule in self.rule_base["adrg_rules"].items():
            if not adrg_rule.get("name"):
                warnings.append(f"ADRG {adrg_code} 缺少名称")
            
            mdc_code = adrg_rule.get("mdc")
            if not mdc_code:
                issues.append(f"ADRG {adrg_code} 没有关联的 MDC")
            elif mdc_code not in self.rule_base["mdc_rules"]:
                issues.append(f"ADRG {adrg_code} 关联的 MDC {mdc_code} 不存在")
            
            if not adrg_rule.get("diagnoses"):
                warnings.append(f"ADRG {adrg_code} 没有诊断列表")
        
        # 检查 DRG 规则
        for drg_code, drg_rule in self.rule_base["drg_rules"].items():
            if not drg_rule.get("name"):
                warnings.append(f"DRG {drg_code} 缺少名称")
            
            adrg_code = drg_rule.get("adrg")
            if not adrg_code:
                issues.append(f"DRG {drg_code} 没有关联的 ADRG")
            elif adrg_code not in self.rule_base["adrg_rules"]:
                issues.append(f"DRG {drg_code} 关联的 ADRG {adrg_code} 不存在")
        
        # 检查决策树完整性
        tree_issues = self._validate_decision_tree()
        issues.extend(tree_issues)
        
        # 检查 MCC/CC 列表
        if not self.rule_base["mcc_list"]:
            warnings.append("MCC 列表为空")
        if not self.rule_base["cc_list"]:
            warnings.append("CC 列表为空")
        
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "summary": {
                "mdc_count": len(self.rule_base["mdc_rules"]),
                "adrg_count": len(self.rule_base["adrg_rules"]),
                "drg_count": len(self.rule_base["drg_rules"]),
                "mcc_count": len(self.rule_base["mcc_list"]),
                "cc_count": len(self.rule_base["cc_list"])
            }
        }
    
    def _validate_decision_tree(self) -> List[str]:
        """
        验证决策树结构
        """
        issues = []
        
        # 检查所有节点是否在决策树中
        for mdc_code in self.rule_base["mdc_rules"]:
            if mdc_code not in self.decision_tree.all_nodes:
                issues.append(f"MDC {mdc_code} 不在决策树中")
        
        for adrg_code in self.rule_base["adrg_rules"]:
            if adrg_code not in self.decision_tree.all_nodes:
                issues.append(f"ADRG {adrg_code} 不在决策树中")
        
        for drg_code in self.rule_base["drg_rules"]:
            if drg_code not in self.decision_tree.all_nodes:
                issues.append(f"DRG {drg_code} 不在决策树中")
        
        # 检查父子关系
        for node_code, node in self.decision_tree.all_nodes.items():
            if node.parent and node.parent not in self.decision_tree.all_nodes:
                issues.append(f"节点 {node_code} 的父节点 {node.parent} 不存在")
        
        return issues
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """
        获取性能统计信息
        """
        cache_info_diag = self._cached_diagnosis_matches.cache_info()
        cache_info_proc = self._cached_procedure_matches.cache_info()
        
        return {
            "cache_stats": {
                "diagnosis_matches": {
                    "hits": cache_info_diag.hits,
                    "misses": cache_info_diag.misses,
                    "hit_rate": cache_info_diag.hits / (cache_info_diag.hits + cache_info_diag.misses) if (cache_info_diag.hits + cache_info_diag.misses) > 0 else 0
                },
                "procedure_matches": {
                    "hits": cache_info_proc.hits,
                    "misses": cache_info_proc.misses,
                    "hit_rate": cache_info_proc.hits / (cache_info_proc.hits + cache_info_proc.misses) if (cache_info_proc.hits + cache_info_proc.misses) > 0 else 0
                }
            },
            "rule_counts": {
                "mdc_rules": len(self.rule_base["mdc_rules"]),
                "adrg_rules": len(self.rule_base["adrg_rules"]),
                "drg_rules": len(self.rule_base["drg_rules"]),
                "mcc_list": len(self.rule_base["mcc_list"]),
                "cc_list": len(self.rule_base["cc_list"])
            }
        }
