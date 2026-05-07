import os
import sys
import argparse
from dotenv import load_dotenv

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "part_1"))

from test_case_generator import TestCaseGeneratorAgent


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(description="DRG 系统测试用例自动生成工具")
    
    parser.add_argument(
        "--rules",
        type=str,
        default=None,
        help="DRG 规则文件路径（默认：../part_1/example_rules.json）"
    )
    
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="输出目录（默认：./output）"
    )
    
    parser.add_argument(
        "--adrg",
        type=str,
        default=None,
        help="目标 ADRG 编码（可选，指定则只生成该 ADRG 的用例）"
    )
    
    parser.add_argument(
        "--drg",
        type=str,
        default=None,
        help="目标 DRG 编码（可选，指定则只生成该 DRG 的用例）"
    )
    
    parser.add_argument(
        "--model",
        type=str,
        choices=["tongyi", "openai"],
        default="tongyi",
        help="LLM 模型类型（默认：tongyi）"
    )
    
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="跳过 LLM 异常用例生成"
    )
    
    parser.add_argument(
        "--skip-validate",
        action="store_true",
        help="跳过自动化验证"
    )
    
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="静默模式，不输出详细信息"
    )
    
    args = parser.parse_args()
    
    # 加载环境变量
    load_dotenv()
    
    # 设置默认路径
    if args.rules is None:
        args.rules = os.path.join(os.path.dirname(__file__), "..", "part_1", "example_rules.json")
    
    if args.output is None:
        args.output = os.path.join(os.path.dirname(__file__), "output")
    
    # 检查规则文件
    if not os.path.exists(args.rules):
        print(f"错误：规则文件不存在：{args.rules}")
        sys.exit(1)
    
    # 创建智能体
    llm = None if args.skip_llm else None  # 将在智能体内部创建
    agent = TestCaseGeneratorAgent(
        rules_file=args.rules,
        llm=llm,
        model_type=args.model,
        verbose=not args.quiet
    )
    
    # 生成测试用例
    test_cases = agent.generate_all(target_adrg=args.adrg, target_drg=args.drg)
    
    # 生成可执行测试代码
    test_files = agent.generate_pytest_code(args.output)
    
    # 分析覆盖率
    coverage = agent.analyze_coverage()
    print("\n" + agent.generate_coverage_report(coverage))
    
    # 自动化验证
    if not args.skip_validate:
        validation = agent.validate_tests(args.output)
    else:
        validation = {"success": None, "skipped": True}
        print("\n跳过自动化验证")
    
    # 生成测试报告
    report_path = agent.generate_test_report(validation, coverage, args.output)
    print(f"\n测试报告已生成：{report_path}")
    
    # 输出摘要
    print("\n" + "=" * 60)
    print("生成结果摘要")
    print("=" * 60)
    print(f"  测试用例总数：{len(test_cases)}")
    print(f"  测试文件数：{len(test_files)}")
    for f in test_files:
        print(f"    - {f}")
    print(f"  测试报告：{report_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
