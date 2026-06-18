# DRG 智能系统 - 运行说明

## 环境要求

- Python 3.8+
- Windows / Linux / macOS

---

## 一、安装依赖

### 1. 创建虚拟环境

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # Linux/Mac
```

### 2. 安装项目依赖

```bash
pip install -r requirements.txt
```


## 二、配置 API 密钥

### 1. 项目根目录配置

在项目根目录创建 `.env` 文件（已自动生成模板）：

```env
# 规则文件路径（可自定义）
DRG_RULES_PATH=part_1/example_rules.json

# 虚拟文档系统服务端地址
DOC_SERVER_URL=http://localhost:5000
```

如需使用自定义 DRG 规则文件，修改 `DRG_RULES_PATH` 为你的文件路径（支持 JSON/XML/Excel 格式）。

### 2. 各模块 API 密钥配置

打开 `part_1\.env`，填入你的 API 密钥：

```env
# 通义千问 API（推荐）
DASHSCOPE_API_KEY="你的通义千问API密钥"

# OpenAI API（备选）
OPENAI_API_KEY=你的OpenAI_API密钥
```

**获取 API 密钥：**
- 通义千问：https://dashscope.console.aliyun.com/
- OpenAI：https://platform.openai.com/api-keys

---

## 三、启动虚拟文档系统服务端

### 1. 进入 part_4 目录

```bash
cd part_4
```

### 2. 启动服务端

```bash
python server.py
```

或使用 uvicorn：

```bash
uvicorn server:app --host 0.0.0.0 --port 5000 --reload
```

### 3. 验证服务端

打开浏览器访问：http://localhost:5000/

看到以下 JSON 表示启动成功：

```json
{
  "service": "虚拟文档系统",
  "version": "1.0.0",
  "status": "running"
}
```

**服务端说明：**
- 默认端口：`5000`
- API 文档：http://localhost:5000/docs
- 默认 API Key：`dev-key-12345`（开发模式）

---

## 四、启动 Streamlit 前端应用

### 1. 在项目根目录启动

```bash
# 确保已激活虚拟环境
streamlit run app.py
```

### 2. 访问前端

浏览器自动打开：http://localhost:8501

**前端功能模块：**

| Tab | 功能 | 说明 |
|-----|------|------|
| DRG 分组 | 病历解析与分组 | 输入病历文本，获取 DRG 分组结果 |
| 文档生成 | 自动生成文档 | 生成需求/架构/测试/用户手册文档 |
| 测试用例 | 测试用例生成 | 基于规则自动生成测试用例 |
| 文档管理 | 虚拟文档系统 | 查看文档系统状态、缓存和文档列表 |

---

## 五、完整启动流程

```bash
# 1. 激活虚拟环境
.venv\Scripts\activate

# 2. 启动虚拟文档系统服务端（终端 1）
cd part_4
python server.py

# 3. 启动 Streamlit 前端（终端 2）
cd ..
streamlit run app.py
```

---

## 六、常见问题

### Q1: 提示"No module named xxx"

```bash
pip install -r requirements.txt
```

### Q2: 文档生成失败：URL error

检查 `part_1\.env` 中的 `DASHSCOPE_API_KEY` 是否正确。

### Q3: 虚拟文档系统显示"离线"

确保 `part_4\server.py` 正在运行，端口 5000 未被占用。

### Q4: Streamlit 缓存问题

重启 Streamlit 服务或按 `Ctrl+Shift+R` 强制刷新浏览器。

### Q5: Markdown 转 Word 失败

```bash
# 方法 1：安装 pandoc
# 下载：https://github.com/jgm/pandoc/releases
# 安装后添加到 PATH

# 方法 2：使用 python-docx（已内置）
python part_2\output\transform.py
```

---
