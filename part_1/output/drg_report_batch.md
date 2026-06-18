# DRG 批量分组报告

共 3 个病人，匹配成功 3 个

| 序号 | 主要诊断 | DRG 组号 | 组名 | 置信度 | 入组原因 |
|------|----------|----------|------|--------|----------|
| 1 | 胃窦恶性肿瘤 | GB29 | 胃、十二指肠大手术伴 CC | 90% | 1. 主要诊断胃窦恶性肿瘤 → MDCMDCG
2. MDCMDCG + 手术腹腔镜胃大部切除伴胃空肠吻合术 → ADRGGB2
4. MCC: False, CC: True
5. ADRGGB2 + MCC/CC → DRGGB29 |
| 2 | 支气管胆管瘘 | EC29 | 纵隔、气管、胸壁其他手术伴 CC | 90% | 1. 主要诊断支气管胆管瘘 → MDCMDCE
2. MDCMDCE + 手术膈肌缝合术 → ADRGEC2
4. MCC: False, CC: True
5. ADRGEC2 + MCC/CC → DRGEC29 |
| 3 | K83.105 | HC15 | 胆总管手术，不伴严重合并症或并发症 | 90% | 1. 主要诊断K83.105 → MDCMDCH
2. MDCMDCH + 手术胆总管切除术 → ADRGHC1
4. MCC: False, CC: False
5. ADRGHC1 + MCC/CC → DRGHC15 |
