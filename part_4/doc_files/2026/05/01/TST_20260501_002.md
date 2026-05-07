"""
边界用例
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


def test_edge_010(engine):
    """边界用例：胃、十二指肠大手术 - 无 CC/MCC"""
    input_data = {
        "main_diagnosis": "C16",
        "other_diagnoses": [],
        "age": 50,
        "main_procedure": "43.7"
}
    expected_drg = "GB25"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_011(engine):
    """边界用例：胃、十二指肠大手术 - 伴 CC"""
    input_data = {
        "main_diagnosis": "C16",
        "other_diagnoses": [
                "K66.002"
        ],
        "age": 50,
        "main_procedure": "43.7"
}
    expected_drg = "GB29"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_012(engine):
    """边界用例：胃、十二指肠大手术 - 伴 MCC"""
    input_data = {
        "main_diagnosis": "C16",
        "other_diagnoses": [
                "J96.0"
        ],
        "age": 50,
        "main_procedure": "43.7"
}
    expected_drg = "GB21"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_013(engine):
    """边界用例：胃、十二指肠大手术 - MCC 优先级验证（同时有 MCC 和 CC）"""
    input_data = {
        "main_diagnosis": "C16",
        "other_diagnoses": [
                "J96.0",
                "K66.002"
        ],
        "age": 50,
        "main_procedure": "43.7"
}
    expected_drg = "GB21"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_014(engine):
    """边界用例：纵隔、气管、胸壁其他手术 - 无 CC/MCC"""
    input_data = {
        "main_diagnosis": "J86",
        "other_diagnoses": [],
        "age": 50,
        "main_procedure": "34.8"
}
    expected_drg = "EC25"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_015(engine):
    """边界用例：纵隔、气管、胸壁其他手术 - 伴 CC"""
    input_data = {
        "main_diagnosis": "J86",
        "other_diagnoses": [
                "K66.002"
        ],
        "age": 50,
        "main_procedure": "34.8"
}
    expected_drg = "EC29"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_016(engine):
    """边界用例：纵隔、气管、胸壁其他手术 - 伴 MCC"""
    input_data = {
        "main_diagnosis": "J86",
        "other_diagnoses": [
                "J96.0"
        ],
        "age": 50,
        "main_procedure": "34.8"
}
    expected_drg = "EC21"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_017(engine):
    """边界用例：纵隔、气管、胸壁其他手术 - MCC 优先级验证（同时有 MCC 和 CC）"""
    input_data = {
        "main_diagnosis": "J86",
        "other_diagnoses": [
                "J96.0",
                "K66.002"
        ],
        "age": 50,
        "main_procedure": "34.8"
}
    expected_drg = "EC21"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_018(engine):
    """边界用例：胆总管手术 - 无 CC/MCC"""
    input_data = {
        "main_diagnosis": "K83",
        "other_diagnoses": [],
        "age": 50,
        "main_procedure": "51.6"
}
    expected_drg = "HC15"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_019(engine):
    """边界用例：胆总管手术 - 伴 CC"""
    input_data = {
        "main_diagnosis": "K83",
        "other_diagnoses": [
                "K66.002"
        ],
        "age": 50,
        "main_procedure": "51.6"
}
    expected_drg = "HC13"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_020(engine):
    """边界用例：胆总管手术 - 伴 MCC"""
    input_data = {
        "main_diagnosis": "K83",
        "other_diagnoses": [
                "J96.0"
        ],
        "age": 50,
        "main_procedure": "51.6"
}
    expected_drg = "HC11"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

def test_edge_021(engine):
    """边界用例：胆总管手术 - MCC 优先级验证（同时有 MCC 和 CC）"""
    input_data = {
        "main_diagnosis": "K83",
        "other_diagnoses": [
                "J96.0",
                "K66.002"
        ],
        "age": 50,
        "main_procedure": "51.6"
}
    expected_drg = "HC11"

    result, reasoning_steps, confidence = engine.classify(input_data)

    # 验证 DRG 分组结果
    assert result is not None, '分组失败'
    assert result.get('group_code') == expected_drg, f"预期 {expected_drg}，实际 {result.get('group_code')}"

    # 验证置信度
    assert confidence >= 0, '置信度应为非负数'

