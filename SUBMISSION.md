# 生物机制图与通路图 — 作品提交说明

## 好任务

生物机制图与信号通路图不是装饰性插图，而是一份可被逐条质询的机制陈述。图上的每一个基因/蛋白实体、跨膜受体定位、磷酸化/泛素化修饰位点、激活箭头与抑制钝头（T-bar）、亚细胞区室边界以及颜色/线宽数据编码都承载严格科学语义，画错一处即构成错误论断。现有通用 Agent 在该任务中高频暴露以下问题：

1. **机制语义错乱**：把名词平铺成节点并用统一箭头随意连线，不区分激活与抑制（T-bar）、无向结合与有向调控、胞内转运与普通磷酸化，甚至将跨膜受体画在胞质内部或颠倒上下游方向。
2. **实体与数据失真**：混淆人类/小鼠基因斜体与蛋白正体规范、丢失复合物亚基组成与修饰位点，或凭视觉估计编造柱状图/曲线数值；图例缺失或与图面颜色/线宽编码自相矛盾。
3. **破坏性改图与不可编辑**：面对既有 SVG 改图任务时整图重画导致原图层、分组 ID 与版式丢失；或仅输出位图截图，他人无法打开矢量源文件修改单个标签并重导出。
4. **跨引擎渲染失真与文字截断**：使用 SVG `<filter>` / `<feDropShadow>` 滤镜在 Linux 常见矢量引擎（`rsvg-convert`、`CairoSVG`、`PyMuPDF`）中发糊变黑，或强行用 `...` 截断长生物实体名与修饰位点。

## 好作品

本作品交付一套完整、纯矢量、证据可追溯的生物机制图与通路图 Skill（`biological-mechanism-pathway-mapping`），包含 6 个核心脚本、3 份生物视觉语法与操作规范及离线端到端测试套件：

- **单命令证据摄取（`scripts/source_intake.py`）**：一次性计算 `/input` 全部文件的 SHA-256 哈希，提取带页码边界的 PDF 正文与图表标题，生成精简可读的 `intake_summary.md` 与 `intake_report.json`，并按需定点渲染目标 PDF 单页（`render-page`）或高 DPI 裁剪局部图 panel（`crop`），解析 CSV/TSV/XLSX 表结构并盘点已有 SVG 与本地矢量渲染引擎。
- **双轨纯矢量生物绘图（原生分层 SVG 模式库 + `scripts/diagram.py`）**：
  - 针对复杂多细胞器/膜曲率/反应循环机制图，提供纯矢量零滤镜 SVG 模式指南（`references/native_svg_patterns.md`：曲线双层磷脂膜、跨膜受体结构域、线粒体嵴、核孔与基因启动子箭头、激活箭头 vs 抑制钝头 T-bar），支持直接生成期刊级原生分层 SVG 并保留同一证据台账；
  - 针对标准区室化信号通路网络，提供 `scripts/diagram.py` 结构化渲染引擎：
  - **100% 纯矢量零滤镜**：严禁 `<filter>` / `<feDropShadow>`，在 Inkscape、`rsvg-convert`、CairoSVG、PyMuPDF 间渲染高度一致；输出带 Inkscape 命名图层（`layer-compartments` / `layer-interactions` / `layer-entities` / `layer-badges` / `layer-labels`）和 `data-evidence` / `data-kind` / `data-relation` 属性的可编辑 SVG 与 JSON 证据台账。
  - **专业生物视觉语法**：内置质膜双层磷脂纹样（`style: "membrane"`）、双虚线核膜（`style: "nucleus"`）、11 类生物实体（支持基因斜体 `italic`、亚基胶囊 `members`、磷酸化/泛素化/乙酰化等 PTM 角标 `ptms`）与 12 类冗余视觉编码相互作用（激活实心箭头、抑制垂直钝头 T-bar、无向/有向结合、修饰菱形、跨区室转运虚线开口箭头、未知关系虚线 + `?`）。
  - **零截断自适应尺寸与平行边避让**：节点尺寸按生物名称与亚基内容自动扩展（绝不用 `...` 截断实体名或位点），自动分离双向/平行互作边并绕行同区室障碍物，自动生成自洽多段图例（互作图例 + PTM 角标图例 + 纯矢量分段 `node_color` 色阶条 + `edge_width` 线宽刻度）并在底部空间不足时自动延展画布。
- **保真外科手术式 SVG 编辑、多子图拼装与多引擎导出（`scripts/artifact.py`）**：提供 `inspect`、单/批量文本与属性定点修改（`edit-text` / `edit-attr` / `edit-batch`，每次修改后自动回滚变更并校验规范化 XML `c14n` 字节一致，证实 `other_xml_changes: false`）、多子图矢量拼装（`compose`，自动为 Panel A/B 加注规范大号字母并做 ID/`url(#...)`/`xlink:href` 无冲突命名空间前缀）以及 `inkscape → rsvg-convert → cairosvg → pymupdf` 级联 1 页 PDF + 300 DPI RGB PNG 导出与文字抽取校验（`render`）。
- **源表驱动可编辑数据面板（`scripts/chart.py`）**：直接由 CSV/TSV 绘制柱状图、折线图、散点图与精确误差区间，强制 `svg.fonttype = 'none'` 保持文字可编辑、采用 Okabe-Ito 色盲友好配色，并为每根柱/每个数据点写入源行号 `svg_id = "row-<line>"`。
- **动态契约封装（`scripts/build_result.py`）**：读取 `/input/case.json` 的 `output_contract` 自动核验并封装所有 SVG/PDF/PNG 交付件、SHA-256 哈希、实体/边台账、编辑记录与诚实不确定性说明至 `/app/output/result.json`。

**适用条件与边界**：`diagram.py` 仅依赖 Python 3.9+ 标准库即可运行；完整摄取、绘图与渲染依赖 `lxml`、`PyMuPDF`、`Pillow`、`matplotlib`、`openpyxl`。不负责原始统计检验建模或编造缺失实验数据；遇到方向未定或假设性分支时显式标注 `?` 与虚线框并在 `uncertainty` 中披露。

## 好效果

我们在离线合成生物机制基准（`scripts/self_test.py`，基于 `examples/input_brief.md`、`examples/pathway_spec.json` 的 IL-6 / JAK-STAT3 / SOCS3 负反馈通路与 `examples/assay_data.csv`）上完成了全链路实测（正式测评分数由评测平台独立产生，此处不编造任何平台得分）：

1. **多区室复杂通路纯矢量生成与零滤镜审计**：生成含细胞外液、双层质膜（跨膜受体 `IL-6R / gp130` 居中骑跨）、胞质、双虚线核膜、`p-Tyr705` 与 `Ub` 修饰角标、`STAT3 Homodimer` 双亚基复合物、斜体人类靶基因 *SOCS3*、`SOCS3 → JAK1/2` 钝头 T-bar 负反馈抑制、未证实 `MAPK / ERK` 虚线不确定支路、以及 `Expression log2FC` 发散色阶条 + `Evidence confidence` 线宽图例的完整可编辑 SVG；`filter_elements = 0`，`layout_warnings = 0`，1 页矢量 PDF 与 300 DPI PNG 文字抽取检查全通过。
2. **源表数据图与 A+B 多子图矢量拼装**：`chart.py` 直接绘制 6 行 qPCR 数据与 95% CI 误差棒并绑定 `row-2`~`row-7` 精确 `svg_id`；`artifact.py compose` 将通路图（Panel A）与柱状图（Panel B）无损合并为单份分层可编辑多子图 SVG 并顺利导出高分辨率 PDF 与 PNG。
3. **保真改图可逆校验与契约合规**：对已生成 SVG 执行 `edit-batch` 同步修改节点文本与属性，规范化 XML 回滚校验确认 `other_xml_changes = false`；`build_result.py` 对齐全部 `output_contract` 必需字段且提交包严格满足纯 UTF-8 文本、文件数与体积上限要求。
