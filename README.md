# Nikon Z50II 交互式结构探索器

[**打开 3D 模拟器**](https://youngwang6656-max.github.io/nikon-z50ii-interactive-explorer/)　·　[下载精修版](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Complete.zip)　·　[查看全部文件与校验值](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/tag/v1.1.0)

8 个总成，100 个可操作部件，40 步引导拆解。可在浏览器中旋转机身、逐步拆装、沿轴拖动零件，或用 Blender 修改场景。机身保留 Z 卡口，暂不包含镜头。内部布局为教学重建。

[![Nikon Z50II 机身各总成的爆炸图，点击进入交互版](https://raw.githubusercontent.com/youngwang6656-max/nikon-z50ii-interactive-explorer/main/artifacts/renders/exploded-studio.png)](https://youngwang6656-max.github.io/nikon-z50ii-interactive-explorer/)

## 下载 v1.1.0

| 文件 | 用途 |
| --- | --- |
| [完整精修版 ZIP](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Complete.zip) | 离线模拟器、Blender 源文件、图册、零件清单、129 张渲染图和使用说明 |
| [独立 HTML](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Offline.html) | 下载后双击打开，首次运行也能断网 |
| [Blender 场景](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Nikon-Z50II.blend) | 2,975 帧动画、原生部件层级、嵌入贴图和摄影棚灯光 |
| [结构图册 PDF](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Illustrated-Guide.pdf) | 25 页，包含六面视图、整机与分总成爆炸图、按编号跳转的零件索引 |
| [零件清单 CSV](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Parts.csv) | 中英文名称、依赖、行程、Blender 帧号和图册页码 |
| [整机正面](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Body-3200.png) · [爆炸大图](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Exploded-3200.png) | 3200 × 2400 PNG |
| [工程源码 ZIP](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/releases/download/v1.1.0/Z50II-Source.zip) | Blender 建模脚本、前端、GLB、材质、测试和构建脚本 |

**第一次体验**　打开在线版，点击“一键爆炸”和“部件标注”。选择“快门与传感器”，收拢整机后点击“看狭缝”，观察两组帘幕之间露出的感光面。

## 打开模型

| 版本 | 用法 |
| --- | --- |
| 精修版或单文件 | 完整解压后双击 `Z50II-Offline.html`。资源已嵌入，可用支持 WebGL 2 的 Chrome 或 Edge 直接离线打开。 |
| 标准发行包 | 解压 [Z50II-Explorer.zip](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/raw/main/release/Z50II-Explorer.zip)，在解压目录运行下方启动命令。启动器需要 Python 3.8 或更高版本。 |
| Blender | 用 Blender 4.5 LTS 打开 `Nikon-Z50II.blend`。标准发行包中名为 `z50ii_master.blend`，项目内位于 `artifacts/z50ii_master.blend`。两者为同一场景。 |
| 工程源码 | 已提供高、低两套 GLB 和所需的模型清单，可独立运行前端。参阅[完整操作说明](https://github.com/youngwang6656-max/nikon-z50ii-interactive-explorer/blob/main/docs/使用说明.md)。 |

```powershell
powershell -ExecutionPolicy Bypass -File .\start-viewer.ps1
```

启动器在 `127.0.0.1:4173` 提供静态页面并打开浏览器。请保留终端窗口，按 Ctrl+C 停止。端口已占用时，先关闭占用该端口的程序。直接双击仅适用于独立 HTML，模块版的 `dist/index.html` 必须通过 HTTP 提供。

1. **看全貌**　拖动空白处旋转相机，滚轮或双指缩放。点“一键爆炸”，再点“部件标注”。标注优先显示当前看得见的零件，点名称可以选中。点“收拢整机”精确回位。
2. **看光路**　在右上角“查看结构”中选“03 卡口与快门”，对照图册第 19 页。用“整体爆炸”滑块慢慢拉开，沿光轴找出卡口、帘幕、盖玻璃和传感器。展开和收拢操作会改变整机状态，即使只显示一个总成。
3. **看曝光**　收拢后选择“快门与传感器”。点“看狭缝”暂停在两帘之间，拖动进度观察前帘打开和后帘跟随，或直接播放。动画放慢并简化了运动，无法用来测量真实曝光时间。
4. **拆一个零件**　搜索 `03-009`，点“查看第 37 步”可看到传感器沿轴移出的时刻。点“单件练习”会自动移开前置零件，清空之前的自由拆解记录。拖动选中件、轴向手柄或位移滑块，再用“撤销移动”退回起点。
5. **看活动机构**　回到“整机与局部”，将进度归零。展开屏幕后再调俯仰角，观察朝前、朝上和朝后的位置。弹起闪光灯，打开接口盖和机底电池仓。开始拆解时机构自动收回。

## 操作细节

- **引导拆解** 使用“播放”“上一步”“下一步”和“逆序复装”。点击本步零件可暂停并聚焦。序列进度按步骤执行，零件先沿轴移出，再分散到展示位。整体爆炸滑块让所有零件同步展开，适合比较相对位置。
- **自由拆解** 允许沿限定方向移动。遇到锁定时查看所列前置零件，或点“单件练习”。按 Esc 取消当前拖动，输入框之外可用 Ctrl+Z 撤销。用“重置总成”恢复装配。螺钉做出了螺纹，操作采用轴向移出。
- **观察内部** 可隐藏、隔离或将选中件设为幽灵状态。使用 X、Y、Z 剖切和偏移滑块检查层次。用“重置可见性”恢复显示。可在浅灰摄影棚、深色摄影棚和内部检查灯光间切换。
- **切换范围** 右上角有 7 个局部特写和 8 个完整总成。切换仅改变观察范围和取景，保留当前拆解进度。若某个零件不在当前视野，先返回“整机与局部”。窄屏时部件树和详情位于画布下方。
- **画质** “自动”会根据帧率切换高低模型。查看小字、滚花、排线和接点时可手动选高画质，停止旋转后等待细节稳定。

## Blender 对照表

用 Blender 4.5 LTS 打开 `Nikon-Z50II.blend`。主场景已打包贴图和环境光。大纲视图中可搜索完整编号，如 `Z50II-03-009`。实体视图便于编辑，按小键盘 0 查看摄影机，按空格播放，按 F12 渲染当前帧。精细材质和反射以 Cycles 渲染为准。

| 帧号 | 观察内容 |
| --- | --- |
| 1 | 完整机身 |
| 1–1201 | 40 步拆解，每步 30 帧。先用 12 帧沿轴移出，再用 18 帧移至展示位 |
| 1201 | 完整爆炸图 |
| 1277–1901 | 逆序复装及整机停留 |
| 1981、2110、2250 | 侧开屏幕与闪光灯、接口盖、电池舱门 |
| 2401–2557 | 快门特写，2467 帧可见曝光狭缝 |
| 2641、2681、2741、2821 | 屏幕依次朝前、朝上、朝下、朝后 |
| 2951–2975 | 屏幕合拢，整机复位 |

## 交互数据

- `public/assembly-manifest.json` 记录零件 ID、前置依赖、方向、行程、展示偏移、关节和快门时序。发行包在 `dist/` 下保留同名文件。
- 场景工作单位为米，Blender 采用 Z 向上，glTF 采用 Y 向上。从浏览器转换回 Blender 时使用 (x, −z, y)。右上角坐标读数和零件表以毫米为单位。
- “整体爆炸”是同步展示布局。引导动画则先按轴向拆出，随后沿分段路径移到同一展示位置。自由操作对当前选中件按轴约束，未经操作的部件保持原位。
- 精修版图册第 2 页为爆炸总图，第 6 页为时间轴，第 7–16 页为带编号的单件，第 17–24 页为分总成爆炸图。图册、高清渲染和零件表可按下方流程另行生成。

## 单独构建浏览器版

使用带 pnpm 的 Node.js 环境。进入工程目录后运行以下命令。项目已完整提供静态资源，无须先运行 Blender。

```powershell
pnpm install --frozen-lockfile
pnpm check
pnpm portable
node scripts/check-portable.mjs release/Z50II-Offline.html chrome msedge
```

`check` 包含单元测试、类型检查和生产构建。单独预览可使用 `pnpm dev`。浏览器验收需要本机安装对应的 Chrome 和 Edge。Three.js 与 Draco 的许可说明位于 `public/third-party-notices.txt`，单文件中也已嵌入。

## 重建模型与发行包

在 Windows 上将 Blender 4.5.12 放到 `tools/blender-4.5.12-windows-x64/`。项目的 `scripts/install-blender.ps1` 可从 Blender 官网下载后校验。构建脚本 `scripts/pnpm.ps1` 和 `scripts/build-all.ps1` 另需本机 Codex 捆绑 Node 和 pnpm 环境，以及已经安装的项目依赖。另有全局 pnpm 的环境可直接逐条执行相应步骤。

```powershell
.\scripts\build-all.ps1
.\scripts\package-release.ps1
```

第一条命令生成场景、HDR 和参考图，打包资源，检查几何、机构与路径，导出 16 个 GLB，构建并测试交互版。第二条命令验证输入后生成标准发行目录 `release/Z50II-Explorer/` 和对应 ZIP。标准发行包装有模块版查看器、Blender 场景、纹理、19 张参考图和验收说明。

运行 `pnpm test:e2e` 会与视觉基线比对，常规的截图和性能记录保存在 `runtime-results/`。仅在确需替换测试基线和验收记录时，使用 `pnpm evidence:refresh` 对两个浏览器执行全量检查。性能回归门限为轨道旋转中位数 20 FPS、完整爆炸最低值 15 FPS。1080p 下 45 FPS 为优化目标，实际结果随设备和场景而异。

## 另行生成高清图、图册和精修版

完成上面的模型和发行包构建后，使用 Python 3.10+、reportlab、pypdf 和 Windows 系统字体微软雅黑、Arial、Consolas。渲染需要较长时间。下列命令在项目根目录执行。

```powershell
$scene = 'artifacts/z50ii_master.blend'
$env:Z50II_RENDER_MODE = 'both'
$env:Z50II_RENDER_SUFFIX = 'hires'
$env:Z50II_RENDER_PERCENT = '200'
.\scripts\run-blender.ps1 -b $scene -P blender/render_reference.py
Remove-Item Env:Z50II_RENDER_MODE, Env:Z50II_RENDER_SUFFIX, Env:Z50II_RENDER_PERCENT
.\scripts\run-blender.ps1 -b $scene -P blender/render_catalog.py
.\scripts\run-blender.ps1 -b $scene -P blender/catalog_anchors.py
$env:Z50II_MODULE_SAMPLES = '86'
.\scripts\run-blender.ps1 -b $scene -P blender/render_modules.py
Remove-Item Env:Z50II_MODULE_SAMPLES
python scripts/illustrated-index.py
python scripts/tests/check-illustrated-index.py
python scripts/deliver.py output/Z50II-精修版
```

## 范围与依据

外形、接口与翻转屏姿态参考 Nikon 的[机身部件说明](https://onlinemanual.nikonimglib.com/z50II/en/02-01.html)、[显示屏说明](https://onlinemanual.nikonimglib.com/z50II/en/02-02.html)和[技术规格](https://onlinemanual.nikonimglib.com/z50II/en/15-08.html)。光学基准参考 [Nikon Z 卡口介绍](https://www.nikon.com/content/nikoncom/company/global/en/news/2018/0823_nikkor-z_01.html)，存储卡接点参考 [SD Association](https://www.sdcard.org/developers/sd-standard-overview/)。

100 个编号对应可独立操作的部件，其中有包含多枚小件的组合件。未获得能逐件核对内部布局的实机测绘或原厂 CAD。承力结构、线路、紧固件、帘片传动、材料、装配间隙和拆解顺序包含工程推定。模型供展示与教学使用，请勿用于实机维修、生产或安全判断。

更详细的来源见 `references/z50ii/reference-map.md`。验收方法、采样边界和设备信息见 `artifacts/validation/acceptance.md`。
