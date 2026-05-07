"""pytest 配置文件"""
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
