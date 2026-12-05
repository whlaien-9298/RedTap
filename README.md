# RedTap

一款基于 Python 开发的轻量级 Windows 鼠标连点与自动化工具，支持通过热键快捷启停，并提供独立打包的可执行程序（RedTap.exe）。

## 软件界面
<img width="582" height="592" alt="屏幕截图 2026-12-05 202248" src="https://github.com/user-attachments/assets/f1cdf203-e36b-47da-bd41-2d9ba7c489ef" />
<img width="582" height="592" alt="屏幕截图 2026-12-05 202305" src="https://github.com/user-attachments/assets/515d7429-c03b-4ea2-82a6-cf3ee38eea9b" />

## 功能特点
- 独立 .exe 开箱即用，无需本地配置 Python 环境
- 支持热键快捷启停（默认常用触发热键如 F10，具体以界面设置为准）
- 附带图标生成脚本 make_icon.py 与标准图标 app.ico，方便自定义重新打包

## 下载与使用
1. 直接运行（推荐）：前往本仓库右侧的 Releases 下载最新版本的 RedTap.exe 压缩包，解压后双击运行即可。
2. 源码运行：执行 python clicker.py
3. 自行打包：先安装 pyinstaller 和 pillow，运行 python make_icon.py 生成 app.ico，再执行 python -m PyInstaller -F -w -i app.ico -n RedTap clicker.py

## 注意事项
- 部分安全软件可能会对自动点击类 .exe 产生误报，可将其加入信任列表或按需运行。
- 请合理使用自动化工具，遵守相关软件与平台的使用规范。
