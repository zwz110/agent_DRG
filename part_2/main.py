import os
import argparse
from dotenv import load_dotenv

from document_generator import DocumentGeneratorAgent


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(description="DRG 系统文档自动生成工具")
    
    parser.add_argument(
        "--source",
        type=str,
        default=None,
        help="源代码文件或目录路径（默认：../part_1）"
    )
    
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="输出目录（默认：./output）"
    )
    
    parser.add_argument(
        "--model",
        type=str,
        choices=["tongyi", "openai"],
        default="tongyi",
        help="LLM 模型类型（默认：tongyi）"
    )
    
    parser.add_argument(
        "--docs",
        type=str,
        nargs="+",
        choices=["requirements", "architecture", "test", "user_manual"],
        default=None,
        help="要生成的文档类型（默认：全部）"
    )
    
    parser.add_argument(
        "--description",
        type=str,
        default=None,
        help="系统描述文本（默认：使用内置描述）"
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
    if args.source is None:
        args.source = os.path.join(os.path.dirname(__file__), "..", "part_1")
    
    if args.output is None:
        args.output = os.path.join(os.path.dirname(__file__), "output")
    
    # 默认系统描述
    if args.description is None:
        args.description = """
DRG 智能分组系统是一个基于规则引擎和大语言模型的医疗信息化系统。
系统能够将自然语言描述的病历自动解析为结构化特征，并基于三层决策树（MDC → ADRG → DRG）进行精确的 DRG 分组。

核心功能：
1. 病历解析：使用 LLM 将自然语言病历转为结构化特征
2. DRG 分组：基于决策树的精确匹配算法
3. 规则管理：支持 JSON/XML/Excel 多种规则格式
4. 批量处理：支持批量病例分组和统计分析
5. 智能交互：支持对话式分组和自然语言报告生成

技术架构：
- 规则引擎：基于三层决策树（MDC → ADRG → DRG）的确定性分组逻辑
- 智能 Agent：基于 LangChain 和 LLM 的自然语言解析与交互
- 数据格式：支持 JSON、XML、Excel 多种规则文件格式
- 性能优化：使用 LRU 缓存加速诊断和手术匹配
"""
    
    # 创建并运行智能体
    agent = DocumentGeneratorAgent(
        model_type=args.model,
        verbose=not args.quiet
    )
    
    result = agent.generate_and_save(
        source_path=args.source,
        system_description=args.description,
        output_dir=args.output,
        doc_types=args.docs
    )
    
    # 输出结果
    print("\n" + "=" * 60)
    print("文档生成结果")
    print("=" * 60)
    
    for doc_name, file_path in result.items():
        file_size = os.path.getsize(file_path)
        print(f"  {doc_name}: {file_path} ({file_size} 字节)")
    
    print("=" * 60)


if __name__ == "__main__":
    main()
