"""
异常用例
自动生成，请勿手动修改
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'part_1'))
import DRGRuleEngine


# 规则引擎实例（模块级共享）
rule_engine = None


@pytest.fixture(scope='module')
def engine():
    global rule_engine
    if rule_engine is None:
        rules_file = os.path.join(os.path.dirname(__file__), '..', '..', 'part_1', 'example_rules.json')
        rule_engine = DRGRuleEngine.DRGRuleEngine(rules_file)
    return rule_engine


def test_neg_022(engine):
    """异常用例：胃、十二指肠大手术 - 主要诊断编码 J18.900（肺炎）不属于核心诊断列表，即使存在核心手术也不符合入组条件"""
    input_data = {
        "main_diagnosis": "J18.900",
        "main_procedure": "43.7",
        "other_diagnoses": [
                "C16",
                "K25"
        ],
        "age": 65,
        "reason": "主要诊断编码 J18.900（肺炎）不属于核心诊断列表，即使存在核心手术也不符合入组条件"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_023(engine):
    """异常用例：胃、十二指肠大手术 - 主要诊断属于核心诊断，但未执行任何手术，而该ADRG要求必须有手术"""
    input_data = {
        "main_diagnosis": "C16",
        "main_procedure": None,
        "other_diagnoses": [
                "K26"
        ],
        "age": 58,
        "reason": "主要诊断属于核心诊断，但未执行任何手术，而该ADRG要求必须有手术"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_024(engine):
    """异常用例：胃、十二指肠大手术 - 主要诊断 I10.x00（高血压）不在核心诊断列表中，且手术编码 00.1 不属于核心手术列表"""
    input_data = {
        "main_diagnosis": "I10.x00",
        "main_procedure": "00.1",
        "other_diagnoses": [
                "E11.900"
        ],
        "age": 72,
        "reason": "主要诊断 I10.x00（高血压）不在核心诊断列表中，且手术编码 00.1 不属于核心手术列表"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_025(engine):
    """异常用例：纵隔、气管、胸壁其他手术 - 主要诊断编码 I10（原发性高血压）不在核心诊断列表中，不匹配 ADRG EC2 的诊断要求"""
    input_data = {
        "main_diagnosis": "I10",
        "main_procedure": "34.8",
        "other_diagnoses": [
                "E11.9",
                "N18.3"
        ],
        "age": 58,
        "reason": "主要诊断编码 I10（原发性高血压）不在核心诊断列表中，不匹配 ADRG EC2 的诊断要求"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_026(engine):
    """异常用例：纵隔、气管、胸壁其他手术 - ADRG EC2 要求必须有手术，但病历中无任何手术记录"""
    input_data = {
        "main_diagnosis": "J86",
        "main_procedure": None,
        "other_diagnoses": [
                "J44.9",
                "A41.9"
        ],
        "age": 72,
        "reason": "ADRG EC2 要求必须有手术，但病历中无任何手术记录"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_027(engine):
    """异常用例：纵隔、气管、胸壁其他手术 - 主要诊断 K21.9（胃食管反流病）不在核心诊断列表，且手术编码 43.3（胃部分切除术）不在核心手术列表，两者均不匹配 ADRG EC2 要求"""
    input_data = {
        "main_diagnosis": "K21.9",
        "main_procedure": "43.3",
        "other_diagnoses": [
                "K30",
                "R12"
        ],
        "age": 45,
        "reason": "主要诊断 K21.9（胃食管反流病）不在核心诊断列表，且手术编码 43.3（胃部分切除术）不在核心手术列表，两者均不匹配 ADRG EC2 要求"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_028(engine):
    """异常用例：胆总管手术 - 主要诊断为肺炎（J18.900），不属于胆总管手术相关的核心诊断范围"""
    input_data = {
        "main_diagnosis": "J18.900",
        "main_procedure": "51.6303",
        "other_diagnoses": [
                "K80.000",
                "E11.900"
        ],
        "age": 65,
        "reason": "主要诊断为肺炎（J18.900），不属于胆总管手术相关的核心诊断范围"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_029(engine):
    """异常用例：胆总管手术 - 虽有核心诊断（K80.500），但未执行任何手术，而该DRG要求必须进行手术"""
    input_data = {
        "main_diagnosis": "K80.500",
        "main_procedure": None,
        "other_diagnoses": [
                "K83.105",
                "I10.x00"
        ],
        "age": 58,
        "reason": "虽有核心诊断（K80.500），但未执行任何手术，而该DRG要求必须进行手术"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_neg_030(engine):
    """异常用例：胆总管手术 - 主要诊断为腰痛（M54.500）且手术为神经系统操作（03.0900），均不匹配胆总管手术的核心诊断和核心手术要求"""
    input_data = {
        "main_diagnosis": "M54.500",
        "main_procedure": "03.0900",
        "other_diagnoses": [
                "M51.200",
                "R51.x00"
        ],
        "age": 45,
        "reason": "主要诊断为腰痛（M54.500）且手术为神经系统操作（03.0900），均不匹配胆总管手术的核心诊断和核心手术要求"
}
    expected_drg = None

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证无法分组
    assert result is None, f'预期无法分组，实际归入 {result}'

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

