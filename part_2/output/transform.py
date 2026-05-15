import pypandoc
import os

# 设置 pandoc 的路径（修改为你实际安装的路径）
# 例如：pypandoc.download_pandoc(targetfolder=r'D:\tools\pandoc')
# 或者手动指定：
# os.environ['PATH'] += r';D:\你的pandoc安装路径'

# 自动获取当前文件夹路径
current_dir = os.path.dirname(os.path.abspath(__file__))
md_file = os.path.join(current_dir, "整体项目需求分析文档.md")
docx_file = os.path.join(current_dir, "整体项目需求分析文档.docx")

# 开始转换
pypandoc.convert_file(
    md_file,
    "docx",
    outputfile=docx_file
)

print("转换成功！文件已生成在当前文件夹")