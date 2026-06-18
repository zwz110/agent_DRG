"""
DRG 智能系统 - 统一 Streamlit 前端

功能模块：
1. DRG 分组 - 病历解析与分组
2. 文档生成 - 需求/架构/测试文档
3. 测试用例 - 自动生成与验证
4. 文档管理 - 虚拟文档系统状态
"""

import os
import sys
import json
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# 添加各 part 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "part_1"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "part_2"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "part_3"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "part_4"))

# 规则文件路径：优先使用环境变量，否则使用默认路径
RULES_FILE_PATH = os.getenv(
    "DRG_RULES_PATH",
    os.path.join(os.path.dirname(__file__), "part_1", "example_rules.json")
)

from DRG_agent import create_drg_agent


# 页面配置
st.set_page_config(
    page_title="DRG 智能系统",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 侧边栏
with st.sidebar:
    st.header("🏥 DRG 智能系统")
    st.markdown("---")
    st.markdown("**系统模块**")
    st.markdown("- 📋 DRG 分组")
    st.markdown("- 📄 文档生成")
    st.markdown("- 🧪 测试用例")
    st.markdown("- 🗄️ 文档管理")
    st.markdown("---")
    st.caption("v1.0 | 基于规则引擎 + LLM + 虚拟文档系统")


# 创建标签页
tab1, tab2, tab3, tab4 = st.tabs(["📋 DRG 分组", "📄 文档生成", "🧪 测试用例", "🗄️ 文档管理"])


# ==================== Tab 1: DRG 分组 ====================
with tab1:
    st.title("📋 DRG 智能分组")
    st.markdown("输入病历描述，系统将自动进行 DRG 分组并输出详细报告")

    @st.cache_resource
    def load_drg_agent():
        if os.path.exists(RULES_FILE_PATH):
            return create_drg_agent(rules_file=RULES_FILE_PATH, verbose=False)
        return None

    def submit_drg_report(report: str, medical_record: str) -> dict:
        try:
            from doc_submission_sdk import DocumentSubmissionClient
            client = DocumentSubmissionClient(server_url="http://localhost:5000", offline_cache=True)
            result = client.submit(
                title="DRG 分组报告",
                doc_type="drg_report",
                content=report,
                generated_by="DRG_Agent_Web",
                metadata={"medical_record_preview": medical_record[:100], "report_length": len(report)}
            )
            return {"success": result.status == "success", "doc_id": result.doc_id, "version": result.version, "message": result.message, "cached": client.get_cache_count()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    st.subheader("📝 病历输入")
    
    input_mode = st.radio("输入模式", ["自然语言", "JSON 结构化数据"], horizontal=True)
    
    if input_mode == "自然语言":
        medical_record = st.text_area(
            "请输入病历描述",
            height=200,
            placeholder="患者，男性，65 岁，因\"突发右侧肢体无力 3 小时\"入院。\n主要诊断：急性脑梗死（G10）\n其他诊断：2 型糖尿病（E10.9）、高血压病 3 级（I10）\n治疗：静脉溶栓治疗\n出院情况：好转，出院回家",
            help="支持自然语言描述，系统会自动提取诊断、手术、年龄等关键信息"
        )
        json_features = None
    else:
        default_json = json.dumps({
            "main_diagnosis": "K25",
            "other_diagnoses": ["K66.002", "Z98.800x108"],
            "main_procedure": "43.7x03",
            "age": 58,
            "discharge_status": "home"
        }, ensure_ascii=False, indent=2)
        
        uploaded_file = st.file_uploader("上传 JSON 文件", type=["json"])
        
        if uploaded_file:
            try:
                json_data = json.load(uploaded_file)
                st.success(f"✅ 已加载文件：{uploaded_file.name}")
                
                from DRGRuleEngine import DRGRuleEngine
                
                if isinstance(json_data, list):
                    converted = [DRGRuleEngine.convert_case_to_features(c) for c in json_data]
                    st.info(f"📋 检测到 {len(converted)} 个病人记录，已自动转换格式")
                    json_features = converted
                    st.session_state["batch_mode"] = True
                elif isinstance(json_data, dict):
                    if "patients" in json_data or "records" in json_data:
                        patients = json_data.get("patients", json_data.get("records", []))
                        if isinstance(patients, list):
                            converted = [DRGRuleEngine.convert_case_to_features(c) for c in patients]
                            st.info(f"📋 检测到 {len(converted)} 个病人记录，已自动转换格式")
                            json_features = converted
                            st.session_state["batch_mode"] = True
                        else:
                            json_features = DRGRuleEngine.convert_case_to_features(json_data)
                            st.session_state["batch_mode"] = False
                            st.json(json_features)
                    else:
                        json_features = DRGRuleEngine.convert_case_to_features(json_data)
                        st.session_state["batch_mode"] = False
                        st.json(json_features)
                else:
                    st.error("❌ 不支持的数据格式")
                    json_features = None
                    st.session_state["batch_mode"] = False
            except json.JSONDecodeError:
                st.error("❌ JSON 文件格式错误")
                json_features = None
                st.session_state["batch_mode"] = False
        else:
            json_input = st.text_area(
                "或手动输入 JSON 格式的结构化特征",
                height=150,
                value=st.session_state.get("json_example", default_json),
                help="直接输入结构化特征，跳过 LLM 解析，直接使用规则引擎分组"
            )
            json_features = None
            if json_input:
                try:
                    json_features = json.loads(json_input)
                    st.session_state["batch_mode"] = False
                except json.JSONDecodeError:
                    st.error("❌ JSON 格式错误，请检查语法")
                    st.session_state["batch_mode"] = False
        
        medical_record = None

    with st.expander("📋 快捷示例"):
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("示例 1：胃溃疡手术"):
                if input_mode == "自然语言":
                    medical_record = "患者，男性，58 岁，因\"上腹部疼痛 3 个月，加重 1 周\"入院。\n主要诊断：胃溃疡（K25）\n其他诊断：肠粘连（K66.002）、胃术后状态（Z98.800x108）\n手术：腹腔镜胃大部切除伴胃空肠吻合术（43.7x03）\n出院情况：好转，出院回家"
                else:
                    st.session_state["json_example"] = json.dumps({
                        "main_diagnosis": "K25",
                        "other_diagnoses": ["K66.002", "Z98.800x108"],
                        "main_procedure": "43.7x03",
                        "age": 58,
                        "discharge_status": "home"
                    }, ensure_ascii=False, indent=2)
                    st.rerun()
        with col2:
            if st.button("示例 2：胆总管手术"):
                if input_mode == "自然语言":
                    medical_record = "患者，女性，62 岁，因\"右上腹疼痛伴黄疸 2 周\"入院。\n主要诊断：胆管狭窄（K83.105）、梗阻性黄疸\n其他诊断：无\n手术：胆总管切除术（51.6）、胆管空肠吻合术（51.3901）\n出院情况：好转，出院"
                else:
                    st.session_state["json_example"] = json.dumps({
                        "main_diagnosis": "K83.105",
                        "other_diagnoses": [],
                        "main_procedure": "51.6",
                        "age": 62,
                        "discharge_status": "home"
                    }, ensure_ascii=False, indent=2)
                    st.rerun()
        with col3:
            if st.button("示例 3：胸腔手术"):
                if input_mode == "自然语言":
                    medical_record = "患者，男性，70 岁，因\"呼吸困难 1 周，加重伴发热 3 天\"入院。\n主要诊断：脓胸（J86.000x013）\n其他诊断：呼吸衰竭（J96.0）、高血压病 3 级（I10）\n手术：胸腔引流术、胸壁手术（34.5）\n出院情况：好转，转院继续治疗"
                else:
                    st.session_state["json_example"] = json.dumps({
                        "main_diagnosis": "J86.000x013",
                        "other_diagnoses": ["J96.0", "I10"],
                        "main_procedure": "34.5",
                        "age": 70,
                        "discharge_status": "transfer"
                    }, ensure_ascii=False, indent=2)
                    st.rerun()

    if st.button(" 开始分组", type="primary", use_container_width=True):
        if input_mode == "自然语言" and medical_record:
            with st.spinner("正在分析病历并进行 DRG 分组..."):
                agent = load_drg_agent()
                if agent is None:
                    st.error("❌ 规则文件未找到")
                else:
                    try:
                        report = agent.classify(medical_record)
                        st.markdown("---")
                        st.subheader("📊 分组结果")
                        st.markdown(report)

                        output_dir = os.path.join(os.path.dirname(__file__), "part_1", "output")
                        os.makedirs(output_dir, exist_ok=True)
                        local_file = os.path.join(output_dir, "drg_report_web.md")
                        with open(local_file, 'w', encoding='utf-8') as f:
                            f.write(report)
                        st.success(f"✅ 报告已保存到本地：`{local_file}`")

                        st.subheader("📤 提交到虚拟文档系统")
                        with st.spinner("正在提交..."):
                            submit_result = submit_drg_report(report, medical_record)
                        if submit_result.get("success"):
                            st.success(f"✅ 文档已提交 | ID: `{submit_result['doc_id']}` | 版本: `{submit_result['version']}`")
                        else:
                            st.warning(f"️ 服务端不可用，已缓存到本地（{submit_result.get('cached', 0)} 个文档待提交）")
                    except Exception as e:
                        st.error(f"❌ 分组失败：{e}")
        elif input_mode == "JSON 结构化数据" and json_features:
            batch_mode = st.session_state.get("batch_mode", False)
            
            if batch_mode and isinstance(json_features, list):
                with st.spinner(f"正在批量分组 {len(json_features)} 个病人..."):
                    try:
                        from DRGRuleEngine import DRGRuleEngine
                        engine = DRGRuleEngine(RULES_FILE_PATH)
                        
                        results = []
                        for i, features in enumerate(json_features):
                            result, reasoning, confidence = engine.classify(features)
                            results.append({
                                "序号": i + 1,
                                "主要诊断": features.get("main_diagnosis", "未知"),
                                "DRG 组号": result["group_code"] if result else "未匹配",
                                "组名": result["group_name"] if result else "-",
                                "置信度": f"{confidence:.0%}",
                                "入组原因": "\n".join(reasoning) if reasoning else "-"
                            })
                        
                        st.markdown("---")
                        st.subheader("📊 批量分组结果")
                        
                        # 表格只展示关键信息
                        table_data = [
                            {"序号": r["序号"], "主要诊断": r["主要诊断"], 
                             "DRG 组号": r["DRG 组号"], "组名": r["组名"], 
                             "置信度": r["置信度"]}
                            for r in results
                        ]
                        st.dataframe(table_data, use_container_width=True, hide_index=True)
                        
                        # 逐条展示推理路径
                        st.markdown("---")
                        st.subheader(" 入组原因详情")
                        for r in results:
                            with st.expander(f"病例 {r['序号']}: {r['主要诊断']} → {r['DRG 组号']} ({r['组名']})"):
                                if r["入组原因"] != "-":
                                    for line in r["入组原因"].split("\n"):
                                        st.write(f"- {line}")
                                else:
                                    st.warning("未匹配到 DRG 组")
                        
                        matched = sum(1 for r in results if r["DRG 组号"] != "未匹配")
                        st.metric("匹配成功", f"{matched}/{len(results)}")
                        
                        output_dir = os.path.join(os.path.dirname(__file__), "part_1", "output")
                        os.makedirs(output_dir, exist_ok=True)
                        local_file = os.path.join(output_dir, "drg_report_batch.md")
                        
                        report_content = f"# DRG 批量分组报告\n\n共 {len(results)} 个病人，匹配成功 {matched} 个\n\n"
                        report_content += "| 序号 | 主要诊断 | DRG 组号 | 组名 | 置信度 | 入组原因 |\n"
                        report_content += "|------|----------|----------|------|--------|----------|\n"
                        for r in results:
                            report_content += f"| {r['序号']} | {r['主要诊断']} | {r['DRG 组号']} | {r['组名']} | {r['置信度']} | {r['入组原因']} |\n"
                        
                        with open(local_file, 'w', encoding='utf-8') as f:
                            f.write(report_content)
                        st.success(f"✅ 报告已保存到本地：`{local_file}`")
                        
                        st.subheader(" 提交到虚拟文档系统")
                        with st.spinner("正在提交..."):
                            submit_result = submit_drg_report(report_content, f"批量分组 {len(results)} 个病人")
                        if submit_result.get("success"):
                            st.success(f"✅ 文档已提交 | ID: `{submit_result['doc_id']}` | 版本: `{submit_result['version']}`")
                        else:
                            st.warning(f"️ 服务端不可用，已缓存到本地（{submit_result.get('cached', 0)} 个文档待提交）")
                            
                    except Exception as e:
                        st.error(f"❌ 批量分组失败：{e}")
            else:
                with st.spinner("正在执行规则引擎分组..."):
                    try:
                        from DRGRuleEngine import DRGRuleEngine
                        engine = DRGRuleEngine(RULES_FILE_PATH)
                        
                        result, reasoning, confidence = engine.classify(json_features)
                        
                        st.markdown("---")
                        st.subheader("📊 分组结果")
                        
                        if result:
                            st.success(f"✅ **DRG 组号**：`{result['group_code']}`")
                            st.info(f"📋 **组名**：{result['group_name']}")
                            st.metric("置信度", f"{confidence:.0%}")
                        else:
                            st.warning("⚠️ 未匹配到任何 DRG 组")
                        
                        st.markdown("---")
                        st.subheader(" 推理路径")
                        for step in reasoning:
                            st.write(f"- {step}")
                        
                        output_dir = os.path.join(os.path.dirname(__file__), "part_1", "output")
                        os.makedirs(output_dir, exist_ok=True)
                        local_file = os.path.join(output_dir, "drg_report_json.md")
                        report_content = f"# DRG 分组报告（JSON 模式）\n\n"
                        if result:
                            report_content += f"- **DRG 组号**：{result['group_code']}\n"
                            report_content += f"- **组名**：{result['group_name']}\n"
                            report_content += f"- **置信度**：{confidence:.0%}\n\n"
                        report_content += "## 推理路径\n\n"
                        for step in reasoning:
                            report_content += f"- {step}\n"
                        with open(local_file, 'w', encoding='utf-8') as f:
                            f.write(report_content)
                        st.success(f"✅ 报告已保存到本地：`{local_file}`")
                        
                        st.subheader("📤 提交到虚拟文档系统")
                        with st.spinner("正在提交..."):
                            submit_result = submit_drg_report(report_content, str(json_features))
                        if submit_result.get("success"):
                            st.success(f"✅ 文档已提交 | ID: `{submit_result['doc_id']}` | 版本: `{submit_result['version']}`")
                        else:
                            st.warning(f"️ 服务端不可用，已缓存到本地（{submit_result.get('cached', 0)} 个文档待提交）")
                            
                    except Exception as e:
                        st.error(f"❌ 分组失败：{e}")
        else:
            st.warning("⚠️ 请先输入病历描述或 JSON 数据")


# ==================== Tab 2: 文档生成 ====================
with tab2:
    st.title("📄 文档生成智能体")
    st.markdown("基于源代码和系统描述，自动生成需求分析、架构设计、测试文档等")

    @st.cache_resource(show_spinner=False)
    def load_doc_agent():
        from document_generator import DocumentGeneratorAgent
        return DocumentGeneratorAgent(verbose=False)

    st.subheader("️ 配置")
    
    part_descriptions = {
        "part_1": "DRG 智能分组核心模块，包含规则引擎（DRGRuleEngine）和智能体（DRG_agent）。基于三层决策树（MDC → ADRG → DRG）实现精确的 DRG 分组，支持自然语言病历解析和结构化特征输入。",
        "part_2": "文档生成智能体，基于源代码和系统描述自动生成需求分析、架构设计、测试文档和用户手册。采用单智能体 + 分步生成 + 自检机制，集成代码分析器和文档校验器。",
        "part_3": "测试用例生成智能体，采用双引擎架构（规则引擎 + LLM）。自动生成核心正向用例、边界用例、异常用例和排除用例，输出可执行的 pytest 测试代码并自动验证。",
        "part_4": "虚拟文档系统，提供统一的文档存储与管理服务。采用 FastAPI 服务端 + SQLite/文件系统混合存储，支持文档提交、查询、版本管理、关联关系和离线缓存。"
    }
    
    selected_part = st.radio(
        "选择分析部分",
        ["part_1", "part_2", "part_3", "part_4"],
        horizontal=True,
        help="选择要分析的项目部分"
    )
    
    col1, col2 = st.columns(2)
    with col1:
        system_description = st.text_area(
            "系统描述",
            height=150,
            value=part_descriptions.get(selected_part, ""),
            help="简要描述系统的功能和架构"
        )
    with col2:
        source_path = st.text_input(
            "源代码路径",
            value=os.path.join(os.path.dirname(__file__), selected_part),
            help="要分析的源代码目录"
        )

    output_dir = os.path.join(os.path.dirname(__file__), "part_2", "output")

    doc_type_options = {
        "requirements": "需求分析文档",
        "architecture": "架构设计文档",
        "test": "测试文档",
        "user_manual": "用户手册"
    }

    selected_docs = st.multiselect(
        "选择生成的文档类型",
        options=list(doc_type_options.keys()),
        format_func=lambda x: doc_type_options[x],
        default=["requirements"],
        help="可多选，默认选中需求分析文档"
    )

    generate_overall = st.checkbox(
        "同时生成整体项目需求文档",
        help="分析全部四个模块，生成整个 DRG 智能体系统的项目级需求分析文档"
    )

    if st.button("📝 生成文档", type="primary", use_container_width=True):
        if not selected_docs and not generate_overall:
            st.error("请至少选择一种文档类型")
        else:
            with st.spinner("正在生成文档..."):
                try:
                    agent = load_doc_agent()
                    documents = agent.generate_all_documents(
                        source_path,
                        system_description,
                        doc_types=selected_docs if selected_docs else []
                    )
                    file_paths = agent.save_documents(documents, output_dir)

                    if generate_overall:
                        st.info("正在生成整体项目需求文档...")
                        overall_desc = "DRG 智能体系统是一个包含四大模块的医疗信息化平台：part_1（DRG 分组核心）、part_2（文档生成）、part_3（测试用例生成）、part_4（虚拟文档系统）。各模块通过统一文档提交 SDK 与虚拟文档系统集成。"
                        all_parts_path = os.path.dirname(__file__)
                        overall_content = agent.generate_document(
                            "overall_requirements",
                            agent.analyze_code(all_parts_path),
                            overall_desc
                        )
                        overall_file = os.path.join(output_dir, "整体项目需求分析文档.md")
                        with open(overall_file, 'w', encoding='utf-8') as f:
                            f.write(overall_content)
                        documents["overall_requirements"] = overall_content
                        file_paths.append(overall_file)
                        st.success(f"✅ overall_requirements: `{overall_file}`")

                    st.markdown("---")
                    st.subheader(" 生成结果")
                    for doc_type, path in zip(documents.keys(), file_paths):
                        st.success(f"✅ {doc_type}: `{path}`")

                    st.subheader("📤 提交到虚拟文档系统")
                    try:
                        import requests
                        health_resp = requests.get("http://localhost:5000/", timeout=3)
                        server_available = health_resp.status_code == 200
                    except Exception:
                        server_available = False

                    if server_available:
                        with st.spinner("正在提交..."):
                            try:
                                from doc_submission_sdk import DocumentSubmissionClient
                                client = DocumentSubmissionClient(
                                    server_url="http://localhost:5000",
                                    offline_cache=True,
                                    retry_count=2
                                )
                                doc_type_map = {
                                    "requirements": "requirement",
                                    "architecture": "design",
                                    "test": "test",
                                    "user_manual": "other",
                                    "overall_requirements": "requirement"
                                }
                                for doc_type, content in documents.items():
                                    if not content or not content.strip():
                                        st.warning(f"  ⚠️ {doc_type}: 文档内容为空，跳过提交")
                                        continue
                                    server_doc_type = doc_type_map.get(doc_type, "other")
                                    title = "整体项目需求分析文档" if doc_type == "overall_requirements" else f"{doc_type}文档"
                                    result = client.submit(
                                        title=title,
                                        doc_type=server_doc_type,
                                        content=content,
                                        generated_by="Document_Agent_Web",
                                        metadata={"doc_type_original": doc_type, "content_length": len(content)}
                                    )
                                    if result.status == "success":
                                        st.success(f"  ✅ {doc_type}: {result.doc_id} (v{result.version})")
                                    else:
                                        st.warning(f"  ️ {doc_type}: 已缓存到本地")
                                if client.get_cache_count() > 0:
                                    st.info(f"  缓存目录：{client.cache_dir}，待服务端恢复后自动提交")
                            except ImportError:
                                st.info("  [跳过] 未找到 part_4 提交 SDK")
                            except Exception as e:
                                st.warning(f"  ⚠️ 提交失败：{e}")
                    else:
                        st.info("  ⚠️ 虚拟文档系统服务端未运行，文档已保存到本地输出目录")
                except Exception as e:
                    st.error(f"❌ 文档生成失败：{e}")


# ==================== Tab 3: 测试用例 ====================
with tab3:
    st.title("🧪 测试用例生成智能体")
    st.markdown("基于 DRG 规则自动生成测试用例，包括核心用例、边界用例和负向用例")

    @st.cache_resource
    def load_test_agent():
        from test_case_generator import TestCaseGeneratorAgent
        if os.path.exists(RULES_FILE_PATH):
            return TestCaseGeneratorAgent(RULES_FILE_PATH, verbose=False)
        return None

    output_dir = os.path.join(os.path.dirname(__file__), "part_3", "output")

    if st.button("🧪 生成测试用例", type="primary", use_container_width=True):
        with st.spinner("正在生成测试用例..."):
            agent = load_test_agent()
            if agent is None:
                st.error("❌ 规则文件未找到")
            else:
                try:
                    test_cases = agent.generate_all()
                    test_files = agent.generate_pytest_code(output_dir)
                    coverage = agent.analyze_coverage()
                    validation = agent.validate_tests(output_dir)
                    report_path = agent.generate_test_report(validation, coverage, output_dir)

                    st.session_state["test_files"] = test_files
                    st.session_state["test_cases"] = test_cases
                    st.session_state["coverage"] = coverage
                    st.session_state["validation"] = validation
                    st.session_state["report_path"] = report_path

                    st.markdown("---")
                    st.subheader("📊 生成结果")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("测试用例总数", len(test_cases))
                    col2.metric("生成文件数", len(test_files))
                    col3.metric("DRG 覆盖率", f"{len(coverage.drg_covered)}/{len(coverage.drg_total)}")

                    st.subheader("📁 生成文件")
                    for f in test_files:
                        st.success(f"✅ `{os.path.basename(f)}`")

                    st.subheader("📈 覆盖率分析")
                    st.markdown(agent.generate_coverage_report(coverage))

                    st.subheader("📤 提交到虚拟文档系统")
                    with st.spinner("正在提交..."):
                        try:
                            from doc_submission_sdk import DocumentSubmissionClient
                            client = DocumentSubmissionClient(server_url="http://localhost:5000", offline_cache=True)
                            for test_file in test_files:
                                filename = os.path.basename(test_file)
                                result = client.submit_file(
                                    title=f"测试用例 - {filename}",
                                    doc_type="test",
                                    file_path=test_file,
                                    generated_by="Test_Agent_Web",
                                    metadata={"file_type": "pytest", "file_size": os.path.getsize(test_file)}
                                )
                                if result.status == "success":
                                    st.success(f"  ✅ {filename}: {result.doc_id} (v{result.version})")
                                else:
                                    st.warning(f"  ⚠️ {filename}: 已缓存到本地")

                            with open(report_path, 'r', encoding='utf-8') as f:
                                report_content = f.read()
                            result = client.submit(
                                title="DRG 测试报告",
                                doc_type="coverage",
                                content=report_content,
                                generated_by="Test_Agent_Web",
                                metadata={"total_cases": len(test_cases), "validation_passed": validation.get("success", False)}
                            )
                            if result.status == "success":
                                st.success(f"  ✅ test_report.md: {result.doc_id} (v{result.version})")
                            else:
                                st.warning(f"  ⚠️ test_report.md: 已缓存到本地")

                            if client.get_cache_count() > 0:
                                st.info(f"  缓存目录：{client.cache_dir}，待服务端恢复后自动提交")
                        except ImportError:
                            st.info("  [跳过] 未找到 part_4 提交 SDK")
                        except Exception as e:
                            st.warning(f"  ⚠️ 提交失败：{e}")
                except Exception as e:
                    st.error(f"❌ 测试用例生成失败：{e}")

    # 文件操作区域
    if "test_files" in st.session_state and st.session_state["test_files"]:
        st.markdown("---")
        st.subheader("🔧 文件操作")

        test_files = st.session_state["test_files"]
        file_names = [os.path.basename(f) for f in test_files]

        selected_file = st.selectbox("选择文件", file_names)
        selected_path = test_files[file_names.index(selected_file)]

        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("📖 查看代码", use_container_width=True):
                with open(selected_path, 'r', encoding='utf-8') as f:
                    code = f.read()
                st.code(code, language="python")

        with col2:
            if st.button("📥 下载文件", use_container_width=True):
                with open(selected_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                st.download_button(
                    label=f"下载 {selected_file}",
                    data=content,
                    file_name=selected_file,
                    mime="text/x-python",
                    use_container_width=True
                )

        with col3:
            if st.button("▶️ 运行测试", use_container_width=True):
                import subprocess
                venv_python = os.path.join(os.path.dirname(__file__), ".venv", "Scripts", "python.exe")
                with st.spinner(f"正在运行 {selected_file}..."):
                    result = subprocess.run(
                        [venv_python, "-m", "pytest", selected_path, "-v", "--tb=short"],
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    st.markdown("**输出：**")
                    if result.stdout:
                        st.code(result.stdout)
                    if result.stderr:
                        st.code(result.stderr, language="bash")
                    st.markdown(f"**返回码：`{result.returncode}`** (0=全部通过)")

        # 批量操作
        st.markdown("---")
        col1, col2 = st.columns(2)

        with col1:
            if st.button("▶️ 运行所有测试", type="primary", use_container_width=True):
                import subprocess
                venv_python = os.path.join(os.path.dirname(__file__), ".venv", "Scripts", "python.exe")
                with st.spinner("正在运行所有测试..."):
                    result = subprocess.run(
                        [venv_python, "-m", "pytest", output_dir, "-v", "--tb=short"],
                        capture_output=True,
                        text=True,
                        timeout=120
                    )
                    st.markdown("**输出：**")
                    if result.stdout:
                        st.code(result.stdout)
                    if result.stderr:
                        st.code(result.stderr, language="bash")
                    st.markdown(f"**返回码：`{result.returncode}`** (0=全部通过)")

        with col2:
            if st.button("📊 生成覆盖率报告", use_container_width=True):
                import subprocess
                import re
                venv_python = os.path.join(os.path.dirname(__file__), ".venv", "Scripts", "python.exe")
                with st.spinner("正在生成覆盖率报告..."):
                    result = subprocess.run(
                        [venv_python, "-m", "pytest", output_dir, "--cov=part_1", "--cov-report=term-missing", "-q"],
                        capture_output=True,
                        text=True,
                        timeout=120
                    )
                    
                    output = result.stdout
                    st.markdown("**覆盖率报告：**")
                    
                    file_name_map = {
                        "part_1\\DRGRuleEngine.py": "DRG 规则引擎",
                        "part_1/DRGRuleEngine.py": "DRG 规则引擎",
                        "part_1\\DRG_agent.py": "DRG 智能体",
                        "part_1/DRG_agent.py": "DRG 智能体",
                        "part_1\\app.py": "前端界面",
                        "part_1/app.py": "前端界面",
                        "TOTAL": "总计",
                    }
                    
                    rows = []
                    for line in output.split('\n'):
                        line = line.strip()
                        if not line or line.startswith('---') or line.startswith('Name'):
                            continue
                        parts = line.split()
                        if len(parts) < 4:
                            continue
                        name = parts[0]
                        display_name = file_name_map.get(name, name)
                        stmts = parts[1]
                        miss = parts[2]
                        cover = parts[3]
                        if '%' in cover:
                            rows.append({"文件": display_name, "语句数": stmts, "未覆盖": miss, "覆盖率": cover})
                    
                    if rows:
                        st.dataframe(rows, use_container_width=True, hide_index=True)
                        
                        total_row = [r for r in rows if r["文件"] == "TOTAL"]
                        if total_row:
                            total_cover = total_row[0]["覆盖率"]
                            cover_num = float(total_cover.replace('%', ''))
                            if cover_num >= 80:
                                st.success(f"🎯 整体覆盖率：{total_cover}（优秀）")
                            elif cover_num >= 50:
                                st.warning(f"⚠️ 整体覆盖率：{total_cover}（一般）")
                            else:
                                st.error(f"❌ 整体覆盖率：{total_cover}（较低）")
                        
                        st.markdown("---")
                        st.markdown("**📖 指标说明：**")
                        st.markdown("""
                        | 指标 | 含义 |
                        |------|------|
                        | **语句数** | 文件中可执行的代码行数 |
                        | **未覆盖** | 测试时没有执行到的行数 |
                        | **覆盖率** | 已执行行数 / 总行数 |
                        
                        - 🟢 **≥80%**：优秀，测试充分
                        - 🟡 **50%-79%**：一般，建议补充更多用例
                        - 🔴 **<50%**：较低，大量代码未被测试
                        """)
                    
                    if result.returncode == 0:
                        st.success("✅ 所有测试通过")
                    else:
                        st.error(f"❌ 有测试失败（返回码：{result.returncode}）")


# ==================== Tab 4: 文档管理 ====================
with tab4:
    st.title("🗄️ 虚拟文档系统管理")
    st.markdown("查看文档系统状态、缓存信息和文档列表")

    st.subheader("📊 系统状态")
    col1, col2, col3 = st.columns(3)

    try:
        import requests
        from doc_submission_sdk import DocumentSubmissionClient
        client = DocumentSubmissionClient(server_url="http://localhost:5000", offline_cache=True)

        with col1:
            try:
                resp = requests.get(f"{client.server_url}/api/stats", timeout=5)
                st.metric("服务端状态", "✅ 在线" if resp.status_code == 200 else "❌ 离线")
            except:
                st.metric("服务端状态", "❌ 离线")

        with col2:
            cache_count = client.get_cache_count()
            st.metric("缓存文档数", cache_count)

        with col3:
            st.metric("缓存目录", client.cache_dir.split(os.sep)[-1])

        st.markdown("---")

        if cache_count > 0:
            st.subheader("📦 缓存文档")
            import glob
            cache_files = glob.glob(os.path.join(client.cache_dir, "*.json"))
            for cf in cache_files:
                try:
                    with open(cf, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    st.info(f"📄 {data.get('title', '未知')} | 类型：{data.get('doc_type', '未知')} | 状态：待提交")
                except:
                    st.info(f"📄 {os.path.basename(cf)}")

            if st.button("🔄 刷新缓存（提交到服务端）", type="primary"):
                with st.spinner("正在刷新..."):
                    results = client.flush_cache()
                    success_count = sum(1 for r in results if r.status == "success")
                    fail_count = len(results) - success_count
                    st.success(f"✅ 已提交 {success_count} 个文档，失败 {fail_count} 个")
                    st.rerun()
        else:
            st.success("✅ 无待提交缓存")

        st.markdown("---")
        st.subheader("📋 服务端文档列表")
        try:
            docs = client.query_documents(limit=20)
            if docs:
                for doc in docs:
                    with st.expander(f"📄 {doc.get('title', '未知')} (v{doc.get('version', '?')})"):
                        st.write(f"**类型**：{doc.get('doc_type', '未知')}")
                        st.write(f"**生成者**：{doc.get('generated_by', '未知')}")
                        st.write(f"**创建时间**：{doc.get('created_at', '未知')}")
                        st.write(f"**文档 ID**：{doc.get('doc_id', '未知')}")
            else:
                st.info("服务端暂无文档")
        except Exception as e:
            st.warning(f"无法获取文档列表：{e}")

    except ImportError:
        st.error("❌ 未找到 part_4 提交 SDK")
    except Exception as e:
        st.error(f"❌ 初始化失败：{e}")
