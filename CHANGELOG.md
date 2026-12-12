# 更新日志 · Changelog

## v0.2.9

### 简体中文

- 长笔记按位置查找笔迹，加快选择、框选、橡皮擦和画面分块重绘。连续书写时，撤销历史只记录每次新增的笔迹。
- 加快大图重开和保存。保存时在后台校验和压缩笔迹，减少添加卡片时的界面停顿。
- 编辑器复用本机预览。同步后先检查 Plus 文件的引用，发现可能闲置的绘图时才运行完整媒体检查。
- GitHub 更新遇到连接中断或部分临时服务错误时会自动重试一次。

### English

- Spatial indexing speeds up selection, erasing and tile rendering on long notes. Undo stores just the newly added stroke on pen-up.
- Faster reopening and saving of large drawings. Validation and compression run in the background when saving.
- Reuse local editor previews. After sync, run a full media check only if the initial reference scan finds a potentially unused Plus drawing.
- Retry interrupted GitHub downloads and temporary gateway failures once.

## v0.2.8

### 简体中文

- 自动清理覆盖所有已无引用的 Plus SVG 和 PNG，包括早期遗留、从字段中手动移除而未入队的绘图。文件移入 Anki 媒体回收站，保留仍有引用或可用于撤销、重做的文件。

### English

- Automatic cleanup now checks all unreferenced Plus SVG and PNG drawings, including older files and drawings removed directly from fields. Files go to Anki's media trash, with references, Undo and Redo protected.

## v0.2.7

### 简体中文

- 连续缩小时先准备覆盖更广的笔迹预览，减少视野扩大时重复补绘。停手后保留预览，清晰笔迹准备好后一次性切换。
- 借鉴 enceladcs 的 Grimoire 1.0.0，支持实心矩形及其 SVG、PNG 和可编辑复制；画板工具栏上可直接选择荧光笔。可重开原版 Grimoire 的纯笔迹 PNG。

### English

- Use a wider ink preview during zoom out to reduce repeated repainting as the view expands. Keep that preview visible until the full-detail backing is ready.
- Adapt filled rectangles from enceladcs's Grimoire 1.0.0, including editable SVG, PNG, and copy. The blackboard now exposes the highlighter in the tools bar and can reopen ink-only Grimoire PNGs.

## v0.2.6

### 简体中文

- 双指捏合和 Ctrl＋滚轮连续缩放时，优先缩放已绘好的笔迹和横线图层。缩小露出已有笔迹时补绘相应区域，手势结束后按最终倍率恢复清晰绘制。

### English

- Reuse the existing ink and ruled-paper layers during pinch and Ctrl+wheel zoom. Render newly visible ink when needed, and sharpen the drawing and ruling at the final scale when the gesture ends.

## v0.2.5

### 简体中文

- 画板用单独的横线图层显示背景。手指或滚轮平移时复用这个图层，减少高 DPI 下重复计算页面样式与栅格化横线的开销。缩放仍会更新线距，导出效果保持原样。

### English

- Render ruled paper on its own layer and reuse it during finger and wheel panning. This reduces repeated style work and rule rasterization on high-DPI displays. Line spacing still follows zoom, and the export appearance stays the same.

## v0.2.4

### 简体中文

- 新增 **工具 → Anki-Cali Draw Plus → 记录画板性能…**。用手指拖动并滚动鼠标滚轮，16 秒后可保存 JSON 报告。报告包含输入、帧间隔、重绘和图形环境的数据。卡片内容、笔迹和截图不会采集。

### English

- Add **Tools → Anki-Cali Draw Plus → Record blackboard performance…**. Pan with a finger and scroll with the mouse during the 16-second capture, then save a JSON report of input, frame timing, rendering work, and graphics settings. The report excludes card content, ink, and screenshots.

## v0.2.3

### 简体中文

- 手指和滚轮平移时优先移动已绘制的画面，减少短笔记也会产生的整画面重绘。
- WebGL 不可用或关闭硬件加速时，Canvas2D 也会缓存笔迹分块。滑过缓存范围时分帧补绘新区域，减轻长笔记连续滚动的卡顿。

### English

- Finger and wheel panning move the existing ink layer when possible, reducing full-viewport redraws even on short notes.
- Canvas2D also caches ink tiles when WebGL is unavailable or acceleration is disabled. New areas rasterize in batches during long pans.

## v0.2.2

### 简体中文

- 减少 Windows 画板拖动标题栏时的卡顿。高频指针输入合并为每帧一次窗口位置更新，松手时使用最终位置，左右半屏吸附照常工作。

### English

- Reduce stutter when dragging the Windows blackboard by its title bar. Merge rapid pointer samples into one move per frame, apply the final position on release, and retain left and right half-screen snapping.

## v0.2.1

### 简体中文

- 卡片编辑器在后台为大型 Plus SVG 生成本机位图预览，减少滚动和输入时重复绘制复杂矢量图的开销。卡片保存原 SVG 引用，预览缓存不进入媒体同步。
- 橡皮擦只重绘受影响的区域。启用 WebGL 时，画板会保留旧纹理直到补绘完成，避免其他笔迹闪烁。

### English

- Anki's note editor uses local bitmap previews of large Plus SVGs to reduce rendering work while scrolling or typing. The note retains the original SVG reference, and the preview cache stays out of media sync.
- The eraser repaints only affected regions. WebGL keeps the existing textures visible while rebuilding impacted tiles to prevent surviving ink from flashing.

## v0.2.0

### 简体中文

- 借鉴 Anki-Cali Draw 1.8.0，在画板和复习批注加入可重新编辑的多行文字。文字可随笔迹移动、缩放、旋转、复制和保存。
- 编辑和复习时可右键图片，用 Plus 打开自己的绘图或原版 1.8.0 的可编辑 PNG。同一图片有多个引用时可选择要更新的一处。
- 新绘图可在设置中选择可编辑 SVG 或 PNG。默认用 SVG，旧图更新时沿用原格式。Plus 生成的两种格式都支持同步后清理无引用的旧版本。
- 增加触摸板原生捏合缩放、随笔宽变化的圆形光标和系统箭头。手指书写模式也可双指导航，另可选用笔后自动将单指切换为平移。

### English

- Adapt Anki-Cali Draw 1.8.0's editable multiline text to Plus blackboards and review annotations. Move, resize, rotate, copy and save text alongside ink.
- Right-click a drawing in the editor or reviewer to reopen it in Plus. Original 1.8.0 editable PNGs are supported. If the same image appears more than once, choose the reference to update.
- Choose editable SVG or PNG for new drawings. Existing drawings keep their format on update. Both formats participate in cleanup for obsolete media created by Plus.
- Add native touchpad pinch zoom, a pen-width cursor ring and system arrow. Two fingers navigate in finger drawing mode, and a new mode switches one finger to panning after the first stylus use.

## v0.1.15

### 简体中文

- 同步成功后自动清理已无引用的旧绘图，并同步这些删除，无需重启 Anki。保留仍有引用或可能被撤销操作用到的版本。

### English

- After a successful sync, automatically move unreferenced drawing revisions to media trash and sync the removals without restarting Anki. Keep files still referenced or potentially needed by Undo or Redo.

## v0.1.14

### 简体中文

- 修复 Windows 上 Anki 拦截 Ctrl + 滚轮的问题。现在所有画板工具都可用 Ctrl + 滚轮缩放，工具栏上和拖动选框时也有效。它与双指捏合使用相同的画布缩放范围。

### English

- Fix Anki swallowing Ctrl+wheel on Windows. Zoom with Ctrl+wheel (Cmd+wheel on macOS) with any blackboard tool, over its toolbars, and while dragging a marquee. Wheel and pinch gestures share the same canvas zoom range.

## v0.1.13

### 简体中文

- 框选时把鼠标或触控笔拖至画板边缘，可自动平移并选中屏幕外的笔迹。
- 拖动选框时可同时滚动滚轮平移画布，按住 Ctrl 或 Cmd 滚动可缩放。选框起点保持在原来的画布位置。

### English

- Drag a selection marquee to any edge of the blackboard to pan automatically and include offscreen ink.
- The mouse wheel pans during a marquee drag, and Ctrl or Cmd with the wheel zooms. The selection stays anchored to its starting point on the canvas.

## v0.1.12

### 简体中文

- 画板默认在起始窗口所在屏幕的右半边打开，可在设置中改用原来的打开位置。
- 大画布的 WebGL 笔迹缓存分帧补绘。收到笔尖悬停等信号时结束异常滞留的书写状态，恢复工具栏和画布手势。
- SVG 无损压缩可编辑的笔迹数据并精简显示路径，保留笔迹采样、压感和显示效果。
- 重启后自动检查上次编辑替换的旧绘图。工具菜单里的 **清理未使用的 Plus 绘图…** 也可检查旧文件。只有确认未引用的绘图会进入 Anki 媒体回收站。

### English

- The blackboard defaults to the right half of the screen containing the window that opened it. Other placements are available in settings.
- Large WebGL canvases rebuild their ink tiles over several frames. Pen hover and other recovery signals release stuck handwriting input and restore the toolbar and gestures.
- SVG exports compress the editable data losslessly and use more compact paths while preserving the appearance, coordinates, and pressure samples.
- After restart, Plus checks the drawings replaced during the previous session. **Clean unused Plus drawings…** in the Tools menu also finds older files. Unreferenced drawings move to Anki's media trash.

## v0.1.11

### 简体中文

- 硬件加速开启且 WebGL 可用时，已画好的笔迹按区域缓存为 GPU 纹理。拖过一个屏幕再拖回来，可以直接复用仍在缓存里的笔迹。
- 长压感笔画只补画新增的线段，并按屏幕刷新节奏更新预览，减少连续书写时的 CPU 重绘。
- WebGL 不可用或中途丢失时，画板自动回到 Canvas 绘制。硬件加速仍默认开启，可以在画板设置中关闭。

### English

- With hardware acceleration enabled and WebGL available, the blackboard keeps completed ink in GPU texture tiles for reuse across long pans.
- Long pressure-sensitive strokes render newly sampled segments incrementally and refresh their preview once per display frame.
- The blackboard falls back to Canvas when WebGL is unavailable or its context is lost. Hardware acceleration can be turned off in Blackboard settings.

## v0.1.10

### 简体中文

- 画板平移和缩放时会复用已绘制的笔迹图层，减少大笔记反复重绘。缩放停下后按新倍率补绘细节。
- **设置 → 画板** 新增默认开启的 **启用画板硬件加速**。系统支持时由 Anki 的 WebEngine 使用 GPU。可随时关闭并恢复普通画布绘制。

### English

- Reuse the blackboard's ink layer while panning and zooming to reduce repeated rasterization on large drawings. Redraw at the final zoom level for sharp ink.
- **Settings → Blackboard** now has a hardware acceleration toggle, enabled by default. Anki's WebEngine uses the GPU when available. Uncheck the option to restore standard canvas rendering.

## v0.1.9

### 简体中文

- 修复 Anki 预览和复习时竖长手写图被压在一个屏幕高度内、字迹缩得太小的问题。手写图现在按可用宽度等比显示，较长的部分可以滚动查看。已有 Plus 绘图在桌面 Anki 中也会使用这一显示方式。

### English

- Fix tall handwriting being squeezed into one screen height in Anki Preview and Review. Drawings now fit the available width and can extend down the card at their original aspect ratio. This also applies to existing Plus drawings on desktop Anki.

## v0.1.8

### 简体中文

- 修复高 DPI 缩放下把画板拖到最右边时有时无法贴靠的问题。
- 左右半屏按 Windows 工作区的物理像素对齐。贴靠时收起画板的调宽边框，拖开后重新显示。

### English

- Fix missed right-edge snaps when display scaling rounds the pointer position outside the screen.
- Align both snapped halves to the Windows work area in physical pixels. The blackboard hides its resize frame while snapped and restores it when dragged away.

## v0.1.7

### 简体中文

- 画板设置新增纯色和横线背景。横线随画布平移和缩放，保存和复制的图片仍使用原有的导出背景设置。
- 在 Windows 上把画板标题栏拖到屏幕左侧或右侧，松开后画板会占据半屏。拖离边缘可恢复原来的大小。
- 调整窗口大小的光标只在鼠标经过画板边框时显示，笔尖在画布里书写时继续使用所选的光标设置。

### English

- Choose plain or ruled paper in Blackboard settings. The ruling pans and zooms with the canvas. Copied and saved drawings use the existing export background setting.
- On Windows, drag the blackboard by its title bar to the left or right screen edge and release to fill half the screen. Drag it away to restore its previous size.
- Keep window resize cursors on the mouse-sensitive frame so the canvas can use your selected pen cursor while writing.

## v0.1.6

### 简体中文

- 画板和复习批注现在可以复制选区或整张画布的可编辑笔迹。粘贴后保留压感数据、颜色和线宽，可以整体移动、逐笔编辑或撤销粘贴。
- 粘贴到 Anki 笔记字段会插入可重新打开的 SVG。也可以右键点击已有的 Plus 绘图，选择 **复制可编辑绘图**，再粘贴到其他笔记或画板。
- 剪贴板同时提供普通图片，方便粘贴到支持图片的应用。复习批注工具栏另有按钮，可将卡片和批注一起复制为图片。

### English

- Copy selected strokes or the whole drawing from a blackboard or review annotation. Pasted strokes retain pressure data, color, and width. Move them together, edit them individually, or undo the paste.
- Paste into an Anki note field to insert an SVG you can reopen and edit. Right-click an existing Plus drawing and choose **Copy editable drawing** to reuse it in another note or blackboard.
- The clipboard also includes an image for other apps. The review annotation toolbar has a separate button to copy the card and its annotations as an image.

## v0.1.5

### 简体中文

- 记住上次选择的笔尖粗细。编辑画板、复习黑板和批注层共用这个设置，重启 Anki 后仍会恢复。

### English

- Remember the last selected pen width across the editor blackboard, review blackboard, and annotation overlay, including after an Anki restart.

## v0.1.4

### 简体中文

- 从添加或编辑窗口打开画板时，原窗口保持可见。画板会优先在窗口旁展开，空间不足时覆盖一侧。

### English

- Keep the Add or Edit window visible when opening the blackboard. The blackboard opens beside it when space allows and overlaps one side on smaller screens.

## v0.1.3

### 简体中文

- 检查 GitHub 更新时，优先读取发行版附带的版本和 SHA-256 校验文件，降低 GitHub API 限流对更新检查的影响。

### English

- Check the version and SHA-256 checksum from the GitHub release asset first so update checks can continue when the GitHub API is rate-limited.

## v0.1.2

### 简体中文

- 修复设置窗口被画板挡住的问题，画板最大化时也能操作设置。
- 画板新增最小化、最大化和还原按钮。通过原入口即可恢复最小化的画板。
- 界面语言可选简体中文、英文或跟随 Anki。

### English

- Keep Settings above the blackboard, including when the blackboard is maximized.
- Add minimize, maximize, and restore controls. Reopen a minimized blackboard from its original toolbar button.
- Add Simplified Chinese and English interface options, with an option to follow Anki's language.

## v0.1.1

### 简体中文

- 原版和 Plus 同时启用时，默认隐藏重复的原版按钮。可在 Plus 的工具栏设置恢复显示，原版仍可通过 AnkiWeb 更新。
- 新增 **检查更新（GitHub）**，可从 Anki 菜单下载安装 Plus 的新版本。

### English

- Hide duplicate buttons by default when the original add-on and Plus are both enabled. The Plus toolbar settings can show the original buttons again, and the original add-on can still receive AnkiWeb updates.
- Add **Check for updates (GitHub)** to download and install new versions of Plus from Anki.
