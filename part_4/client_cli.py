import os
import sys
import json
import argparse

sys.path.insert(0, os.path.dirname(__file__))

from doc_submission_sdk import DocumentSubmissionClient


def print_stats(client: DocumentSubmissionClient):
    """打印文档系统统计信息"""
    stats = client.get_stats()
    
    if not stats:
        print("无法连接到文档系统，请确保服务端已启动")
        return
    
    print("\n" + "=" * 60)
    print("虚拟文档系统 - 统计信息")
    print("=" * 60)
    print(f"  文档总数：{stats.get('total_documents', 0)}")
    print(f"  关联关系：{stats.get('total_relations', 0)}")
    
    by_type = stats.get("by_type", {})
    if by_type:
        print(f"\n  按类型分布：")
        for doc_type, count in by_type.items():
            print(f"    {doc_type}: {count}")
    
    by_agent = stats.get("by_agent", {})
    if by_agent:
        print(f"\n  按智能体分布：")
        for agent, count in by_agent.items():
            print(f"    {agent}: {count}")
    
    print("=" * 60)


def print_documents(client: DocumentSubmissionClient, doc_type: str = None):
    """打印文档列表"""
    documents = client.query_documents(doc_type=doc_type)
    
    if not documents:
        print("暂无文档")
        return
    
    print("\n" + "=" * 60)
    print("文档列表")
    print("=" * 60)
    print(f"{'ID':<25} {'标题':<30} {'类型':<15} {'版本':<8} {'智能体':<15}")
    print("-" * 93)
    
    for doc in documents:
        print(f"{doc.get('doc_id', ''):<25} {doc.get('title', ''):<30} {doc.get('doc_type', ''):<15} {doc.get('version', ''):<8} {doc.get('generated_by', ''):<15}")
    
    print("=" * 60)


def flush_cache(client: DocumentSubmissionClient):
    """刷新离线缓存"""
    cache_count = client.get_cache_count()
    
    if cache_count == 0:
        print("离线缓存为空")
        return
    
    print(f"发现 {cache_count} 个缓存文档，开始提交...")
    results = client.flush_cache()
    
    success = sum(1 for r in results if r.status == "success")
    failed = sum(1 for r in results if r.status == "failed")
    
    print(f"  成功：{success}")
    print(f"  失败：{failed}")


def demo_submit(client: DocumentSubmissionClient):
    """演示文档提交"""
    print("\n演示：提交示例文档")
    print("-" * 40)
    
    demo_content = """# 示例文档

这是一个由虚拟文档系统演示提交的示例文档。

## 功能说明

虚拟文档系统提供以下功能：

1. 文档提交与存储
2. 文档查询与检索
3. 版本管理
4. 文档关联
5. 离线缓存
"""
    
    result = client.submit(
        title="示例文档 - 功能说明",
        doc_type="other",
        content=demo_content,
        generated_by="demo_agent",
        metadata={"demo": True}
    )
    
    print(f"  状态：{result.status}")
    if result.doc_id:
        print(f"  文档 ID：{result.doc_id}")
        print(f"  版本：{result.version}")
    if result.error:
        print(f"  错误：{result.error}")
    if result.message:
        print(f"  消息：{result.message}")


def main():
    parser = argparse.ArgumentParser(description="虚拟文档系统 - 客户端工具")
    
    parser.add_argument(
        "--server",
        type=str,
        default="http://localhost:5000",
        help="服务端地址（默认：http://localhost:5000）"
    )
    
    parser.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="API 密钥"
    )
    
    parser.add_argument(
        "--action",
        type=str,
        choices=["stats", "list", "flush", "demo"],
        default="stats",
        help="操作类型（默认：stats）"
    )
    
    parser.add_argument(
        "--doc-type",
        type=str,
        default=None,
        help="文档类型过滤（用于 list 操作）"
    )
    
    args = parser.parse_args()
    
    client = DocumentSubmissionClient(
        server_url=args.server,
        api_key=args.api_key,
        offline_cache=True
    )
    
    if args.action == "stats":
        print_stats(client)
    elif args.action == "list":
        print_documents(client, doc_type=args.doc_type)
    elif args.action == "flush":
        flush_cache(client)
    elif args.action == "demo":
        demo_submit(client)
        print_stats(client)


if __name__ == "__main__":
    main()
