# Anki-Cali Draw Plus

**简体中文** · [English](README.en.md) · [下载最新版](https://github.com/Saner123321/anki-cali-draw-plus/releases/latest) · [更新日志](https://github.com/Saner123321/anki-cali-draw-plus/blob/main/CHANGELOG.md)

Anki-Cali Draw Plus 是基于 Anki-Cali Draw 的桌面 Anki 手写插件。用触控笔在无限画布上写下笔记，把笔迹存入卡片后，随时可以重新打开编辑，也可以复制到其他画板或笔记继续修改。

感谢 enceladcs 开发并分享 Anki-Cali Draw。 [AnkiWeb 上的原版（1205964508）](https://ankiweb.net/shared/info/1205964508) · [原作者的 GitHub 仓库](https://github.com/enceladcs/anki-cali-draw)

## Plus 功能

- **手笔分离**。用触控笔在无限画布上书写，用手指平移画布，无需切换工具。
- **双指缩放**。在画板上用双指捏合缩放，也可以用双指平移。
- **可重新编辑的 SVG 笔迹**。插入卡片后仍可重新打开，逐笔选择、移动、擦除或继续绘制。
- **复制可编辑笔迹**。可复制选中的几笔或整张画板，粘贴到另一张画板或 Anki 笔记后继续编辑。
- **笔尖光标与粗细记忆**。可调整光标形状和大小，也可隐藏光标。画板会记住上次选择的笔尖粗细。
- **文字、荧光笔和实心矩形**。在画板和复习批注中使用这些工具，已保存的图形可单独编辑。

## 使用

1. 从 [GitHub 最新发行版](https://github.com/Saner123321/anki-cali-draw-plus/releases/latest) 下载 `.ankiaddon`。用 Anki 的 **工具 → 插件 → 从文件安装** 安装，然后重启 Anki。本地插件 ID 为 `anki_cali_draw_plus`。同一安装包可用于 x64 和 ARM64 Anki。Windows ARM 平板可安装官方 [Anki Windows 11 (ARM)](https://apps.ankiweb.net/) 版。
2. 在添加、编辑或浏览窗口中，点鼠标悬停提示带 **Anki-Cali Draw Plus** 的画板图标，新建绘图。点击 **Insert into note** 保存到字段。添加窗口中的笔记仍需按 **Add** 入库。
3. 在编辑器或复习卡片上右键绘图，选择 **用 Plus 编辑绘图**。编辑器里的重开按钮也可列出笔记中的绘图。同一张图有多处引用时，可以选择要更新的那一处。修改后点 **更新绘图**。
4. 在 **工具 → Anki-Cali Draw Plus → Settings… → Drawing** 里可选十字、圆点、空心圆或隐藏笔尖光标，也可调整尺寸和压感强度。只有触屏的设备可以切换为手指写字。

画板标题栏右侧可以打开设置、最小化、最大化／还原和关闭画板。从原入口可以恢复最小化的画板，继续原来的绘图。画板的齿轮打开的设置窗口显示在画板前方。画板默认在打开它的窗口所在屏幕右半边展开，可在 **设置 → 画板 → 打开位置** 更改。

在 Windows 上，把画板标题栏拖到屏幕左侧或右侧，松开后画板会占半屏。拖离边缘可恢复原来的大小。在 **设置 → 画板 → 背景样式** 可切换 **纯色** 和 **横线**。横线跟随画布平移和缩放，保存和复制的图片仍使用导出背景设置。

**设置 → 画板 → 启用画板硬件加速** 默认开启。支持 WebGL 的设备会使用 GPU 纹理。WebGL 不可用或关闭开关时，画板使用 Canvas2D 缓存笔迹。手指或滚轮平移时，两种模式都会复用已绘制的内容。

画板里随时可用 **Ctrl + 滚轮**（Mac 上为 **Cmd + 滚轮**）或双指捏合缩放。普通滚轮用于平移。用选择工具拖出选框时，停在画板边缘也会自动平移，方便选中屏幕外的笔迹。

遇到卡顿时，打开出现问题的画板，从右上角齿轮进入 **设置 → 画板 → 记录画板性能…**。开始后先用手指拖动画布，再用鼠标滚轮滚动。16 秒后可保存 JSON 报告，报告仅保存在你选择的位置。

在 **设置 → 常规 → 界面语言** 可选 **跟随 Anki**、**English** 或 **简体中文**。默认跟随 Anki，Anki 的中文界面使用简体中文，其余语言使用英文。点击保存后切换语言，已打开的画板和笔迹会保留。

点 **T** 添加文字，Enter 换行，Ctrl + Enter、Esc 或点击画布空白处结束输入。用选择工具双击文字可重编。画板上也可按 T 或 9 切换到文字工具。

### 复制和粘贴笔迹

- 在画板中，按 `Ctrl+C` 或点 **复制**，复制选中的笔迹。没有选区时复制整张画板。在另一张 Plus 画板按 `Ctrl+V` 或点 **粘贴可编辑笔迹**。粘贴的笔迹会出现在视图中央并自动选中，可以一起移动，也可以取消选区后逐笔编辑。
- 粘贴到 Anki 笔记字段时，绘图以可重新打开的 SVG 插入光标所在位置。要从已有笔记取出笔迹，在其 Plus 绘图上右键选 **复制可编辑绘图**，然后粘贴到目标画板或字段。
- 其他支持图片粘贴的应用可以读取剪贴板中的图片版本。复习时，批注工具栏也支持复制和粘贴可编辑笔迹，并提供单独的 **将卡片和批注复制到剪贴板** 按钮。

## 两个插件一起用和更新

Plus 默认会在顶部工具栏和卡片编辑器隐藏重复的原版按钮。原版 `1205964508` 可以保持启用，仍在 **工具 → 插件 → 检查更新** 里接收 AnkiWeb 更新。要同时显示两套按钮，在 Plus 的 **Settings… → Toolbar** 取消勾选 **Hide duplicate buttons from the original Anki-Cali Draw**。

Plus 有自己的 **工具 → Anki-Cali Draw Plus → Check for updates (GitHub)…** 入口。发现新版后确认安装，再重启 Anki。更新优先读取最新 Release 附带的版本和校验文件，校验安装包的 SHA-256，并沿用 Anki 安装器保留插件设置。平板和电脑都可以独立检查和更新。已经安装 0.1.0 的设备需要先从 GitHub 安装一次最新版。

复习时可用 `Ctrl+Alt+Shift+E` 打开 Plus 黑板，或用 `Ctrl+Alt+Shift+D` 打开贴在卡片上的批注层。批注层里手指负责滚动卡片，笔迹随卡片滚动。捏合缩放适用于黑板。`Alt+Shift+Z` 切换工具显隐。

## 文件格式和兼容性

编辑器会在后台缓存大型 SVG 的本机位图预览，方便滚动和打字。字段仍保存原 SVG，右键可继续编辑原笔迹，位图预览不进入 Anki 媒体同步。

在 **设置 → 保存到卡片 → 图片 → 新绘图格式** 可选可编辑 SVG 或 PNG。SVG 适合频繁放大，PNG 使用位图预览并把可编辑模型嵌在同一个文件中。已有绘图更新时沿用原格式。Plus 可重开原版 Blackboard 1.8.0 和 Grimoire 1.0.0 的纯笔迹 PNG，并保留实心矩形、文字、颜色和已保存的压感数据。包含照片等图片图层的绘图请用原版 Grimoire 编辑。

字段通过普通 `<img>` 引用 Anki 媒体里的一个 SVG。SVG 路径由原 Canvas 绘制例程生成，内嵌的版本化 JSON 保存世界坐标、设备报告的原始压力、渲染使用的平滑压力、颜色、宽度和笔迹类型。桌面编辑器只读取 JSON 模型。卡片的 HTML 和 SVG 路径足以显示图片，手机无需安装绘图插件。

从 0.1.12 起，保存时会无损压缩笔迹数据，并精简 SVG 路径的写法。旧版 SVG 可直接打开，在下一次保存时使用新格式。各台用于编辑的电脑都应更新到 0.1.12 或更高版本，手机仍可直接显示。

每个版本通过 Anki 的媒体接口写入以内容散列命名的文件。更新只替换选中的引用，其他卡片可继续使用旧版本。牌库和媒体同步成功后，Plus 自动检查所有 Plus SVG 和 PNG，包括以前遗留的文件。没有引用且不会被撤销或重做用到的文件会移入 Anki 媒体回收站，删除记录随后同步。未登录同步账号时，Plus 在打开牌库后检查。也可以在 **工具 → Anki-Cali Draw Plus → 清理未使用的 Plus 绘图…** 手动检查。

当前编辑器支持 24 MiB 以内的 Plus SVG。保存选区可生成单独的绘图。重新打开的绘图始终保存整张画布，选中一笔时也一样。

默认触控模式把手指事件送到画布导航，笔接触时将其余触点移出当前手势，笔离开后有 120 毫秒的防误触间隔。手掌先接触、驱动把笔报告为鼠标、以及特定设备的多点触控上报都有待硬件验证。

## 构建和更新上游

运行 `python build.py` 生成安装包。`upstream/ankiweb` 保留 AnkiWeb 的原始发行包，初始基线为 1.3.2，原版 1.8.0 标签为 `upstream-1205964508-1796382720`。`upstream/github` 从原作者仓库保留 Grimoire 1.0.0 的源码基线。Plus 在 `main` 适配经过验证的上游改动，再运行桌面和同步测试。

发布 Plus 时更新 `manifest.json` 的 `human_version`，在 `CHANGELOG.md` 中添加同版本的更新说明，再提交并推送对应的 `vX.Y.Z` 标签。GitHub Actions 会构建安装包并把该版本的说明发布到 GitHub Releases。原版的 AnkiWeb 更新可以独立安装，合并进 Plus 需要走上游导入流程。

## 许可证

仓库和 `.ankiaddon` 安装包原样保留上游的 MIT 许可证与版权声明。上游版权行中的 `<YOUR NAME>` 占位符也按原样保留。 [LICENSE](LICENSE)

## 源码参考

实现前阅读了 AnkiDraw 的压感采样、平滑和 `touch-action` 处理，以及 Image Editor Enhanced 的 SVG 重开桥接、`write_data()` 和图片引用更新。Plus 使用自己的输入路由和格式，第三方项目仅作为源码参考。 [AnkiDraw 源码](https://github.com/Rytisgit/Anki-StylusDraw/tree/858f5f4be1a5a9945ae87450460dfc1c75cfb83f/AnkiDraw) · [Image Editor Enhanced 源码](https://github.com/Ficello/Anki-Image-Editor-Enhanced-Edition-/tree/4675b50cc07e1defb3e8672870a572186aa8d68e)
