import ast
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
import json


@dataclass
class FunctionInfo:
    name: str
    args: List[str]
    docstring: Optional[str] = None
    decorators: List[str] = field(default_factory=list)
    return_type: Optional[str] = None
    line_number: int = 0


@dataclass
class ClassInfo:
    name: str
    bases: List[str] = field(default_factory=list)
    methods: List[FunctionInfo] = field(default_factory=list)
    docstring: Optional[str] = None
    attributes: List[str] = field(default_factory=list)
    line_number: int = 0


@dataclass
class ModuleInfo:
    file_path: str
    imports: List[str] = field(default_factory=list)
    classes: List[ClassInfo] = field(default_factory=list)
    functions: List[FunctionInfo] = field(default_factory=list)
    constants: List[str] = field(default_factory=list)
    docstring: Optional[str] = None


class CodeAnalyzer:
    """
    代码静态分析器
    
    功能：
    1. 解析 Python 源代码文件
    2. 提取类、函数、导入、常量等结构信息
    3. 分析依赖关系和调用关系
    4. 输出结构化的代码表示（JSON 格式）
    """
    
    def __init__(self):
        self.modules = {}
    
    def analyze_file(self, file_path: str) -> ModuleInfo:
        """
        分析单个 Python 文件
        
        Args:
            file_path: Python 文件路径
            
        Returns:
            ModuleInfo 对象，包含文件的结构化信息
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在：{file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            source_code = f.read()
        
        tree = ast.parse(source_code)
        module_info = ModuleInfo(file_path=file_path)
        
        # 提取模块文档字符串
        module_info.docstring = ast.get_docstring(tree)
        
        # 遍历 AST 节点
        for node in ast.iter_child_nodes(tree):
            # 提取导入语句
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                imports = self._extract_imports(node)
                module_info.imports.extend(imports)
            
            # 提取类定义
            elif isinstance(node, ast.ClassDef):
                class_info = self._extract_class(node)
                module_info.classes.append(class_info)
            
            # 提取函数定义
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                func_info = self._extract_function(node)
                module_info.functions.append(func_info)
            
            # 提取常量（顶层赋值）
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id.isupper():
                        module_info.constants.append(target.id)
        
        self.modules[file_path] = module_info
        return module_info
    
    def analyze_directory(self, directory: str, pattern: str = "*.py") -> Dict[str, ModuleInfo]:
        """
        分析目录中的所有 Python 文件
        
        Args:
            directory: 目录路径
            pattern: 文件匹配模式
            
        Returns:
            文件路径到 ModuleInfo 的映射
        """
        import glob
        
        py_files = glob.glob(os.path.join(directory, pattern))
        
        for file_path in py_files:
            try:
                self.analyze_file(file_path)
            except Exception as e:
                print(f"警告：分析文件 {file_path} 时出错：{e}")
        
        return self.modules
    
    def _extract_imports(self, node) -> List[str]:
        """提取导入语句"""
        imports = []
        
        if isinstance(node, ast.Import):
            for alias in node.names:
                import_str = alias.name
                if alias.asname:
                    import_str += f" as {alias.asname}"
                imports.append(import_str)
        
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                import_str = f"from {module} import {alias.name}"
                if alias.asname:
                    import_str += f" as {alias.asname}"
                imports.append(import_str)
        
        return imports
    
    def _extract_class(self, node: ast.ClassDef) -> ClassInfo:
        """提取类定义信息"""
        class_info = ClassInfo(
            name=node.name,
            bases=[self._get_name(base) for base in node.bases],
            docstring=ast.get_docstring(node),
            line_number=node.lineno
        )
        
        for item in node.body:
            # 提取方法
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_info = self._extract_function(item)
                class_info.methods.append(method_info)
            
            # 提取类属性（简单赋值）
            elif isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name):
                        class_info.attributes.append(target.id)
                    elif isinstance(target, ast.Attribute):
                        class_info.attributes.append(target.attr)
        
        return class_info
    
    def _extract_function(self, node) -> FunctionInfo:
        """提取函数定义信息"""
        args = []
        for arg in node.args.args:
            args.append(arg.arg)
        
        # 提取返回类型注解
        return_type = None
        if node.returns:
            return_type = self._get_name(node.returns)
        
        # 提取装饰器
        decorators = []
        for decorator in node.decorator_list:
            decorators.append(self._get_name(decorator))
        
        func_info = FunctionInfo(
            name=node.name,
            args=args,
            docstring=ast.get_docstring(node),
            decorators=decorators,
            return_type=return_type,
            line_number=node.lineno
        )
        
        return func_info
    
    def _get_name(self, node) -> str:
        """获取节点的名称字符串"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_name(node.value)}.{node.attr}"
        elif isinstance(node, ast.Subscript):
            return f"{self._get_name(node.value)}[{self._get_name(node.slice)}]"
        elif isinstance(node, ast.Constant):
            return str(node.value)
        elif isinstance(node, ast.Str):  # Python 3.7 兼容
            return node.s
        else:
            return ast.dump(node)
    
    def get_dependency_graph(self) -> Dict[str, List[str]]:
        """
        获取模块依赖图
        
        Returns:
            模块到其依赖模块的映射
        """
        dependency_graph = {}
        
        for file_path, module_info in self.modules.items():
            dependencies = []
            for imp in module_info.imports:
                # 提取本地模块依赖
                if imp.startswith("from .") or imp.startswith("import ."):
                    dep_module = imp.split()[1].split(".")[0]
                    dependencies.append(dep_module)
                elif not imp.startswith("from ") and not imp.startswith("import "):
                    continue
                else:
                    # 检查是否是项目内的模块
                    parts = imp.replace("from ", "").replace("import ", "").split()
                    if parts:
                        module_name = parts[0].split(".")[0]
                        # 简单判断：如果模块名在项目文件中存在，则是本地依赖
                        for other_path in self.modules.keys():
                            if module_name in other_path:
                                dependencies.append(module_name)
                                break
            
            dependency_graph[file_path] = dependencies
        
        return dependency_graph
    
    def get_call_graph(self) -> Dict[str, List[str]]:
        """
        获取函数调用图（简化版）
        
        Returns:
            函数到其调用函数的映射
        """
        call_graph = {}
        
        for file_path, module_info in self.modules.items():
            # 这里可以实现更复杂的调用分析
            # 目前只返回函数列表作为占位
            all_functions = [f.name for f in module_info.functions]
            for class_info in module_info.classes:
                all_functions.extend([m.name for m in class_info.methods])
            
            for func_name in all_functions:
                call_graph[func_name] = []  # 简化版，实际需要解析函数体
        
        return call_graph
    
    def to_dict(self) -> Dict[str, Any]:
        """
        将分析结果转换为字典格式
        
        Returns:
            包含所有模块信息的字典
        """
        result = {}
        
        for file_path, module_info in self.modules.items():
            result[file_path] = {
                "file_path": module_info.file_path,
                "docstring": module_info.docstring,
                "imports": module_info.imports,
                "classes": [asdict(c) for c in module_info.classes],
                "functions": [asdict(f) for f in module_info.functions],
                "constants": module_info.constants
            }
        
        return result
    
    def to_json(self, indent: int = 2) -> str:
        """
        将分析结果转换为 JSON 字符串
        
        Args:
            indent: JSON 缩进空格数
            
        Returns:
            JSON 字符串
        """
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)
    
    def get_summary(self) -> str:
        """
        获取代码分析摘要
        
        Returns:
            摘要字符串
        """
        lines = []
        lines.append("=" * 60)
        lines.append("代码分析摘要")
        lines.append("=" * 60)
        lines.append("")
        
        total_classes = 0
        total_functions = 0
        total_methods = 0
        
        for file_path, module_info in self.modules.items():
            file_name = os.path.basename(file_path)
            class_count = len(module_info.classes)
            func_count = len(module_info.functions)
            method_count = sum(len(c.methods) for c in module_info.classes)
            
            total_classes += class_count
            total_functions += func_count
            total_methods += method_count
            
            lines.append(f"文件：{file_name}")
            lines.append(f"  类数量：{class_count}")
            lines.append(f"  函数数量：{func_count}")
            lines.append(f"  方法数量：{method_count}")
            lines.append(f"  导入数量：{len(module_info.imports)}")
            lines.append("")
        
        lines.append("-" * 60)
        lines.append(f"总计：")
        lines.append(f"  文件数：{len(self.modules)}")
        lines.append(f"  类总数：{total_classes}")
        lines.append(f"  函数总数：{total_functions}")
        lines.append(f"  方法总数：{total_methods}")
        lines.append("=" * 60)
        
        return "\n".join(lines)


if __name__ == "__main__":
    # 示例用法
    analyzer = CodeAnalyzer()
    
    # 分析 part_1 目录
    part1_dir = os.path.join(os.path.dirname(__file__), "..", "part_1")
    
    if os.path.exists(part1_dir):
        analyzer.analyze_directory(part1_dir)
        
        print(analyzer.get_summary())
        print("\n" + "=" * 60)
        print("JSON 输出（前 500 字符）：")
        print("=" * 60)
        print(analyzer.to_json()[:500])
    else:
        print(f"目录不存在：{part1_dir}")
