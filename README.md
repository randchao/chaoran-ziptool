# 超然求索解压缩工具

一个极简、无广告、无联网、无登录、无会员弹窗的 Windows 本地 ZIP 解压缩工具。

界面风格已参照“超然求索媒体播放器”：白色主面板、蓝色强调边、浅灰标题栏、深色预览区和大按钮操作区。

## 第一版功能

- 选择 ZIP 文件并解压
- 拖拽 ZIP 文件到窗口
- 默认解压到压缩包所在目录下的同名文件夹
- 一键解压到当前位置
- 手动选择解压目录
- 解压时显示进度条
- 解压完成后可一键打开文件夹
- 选择文件夹并压缩为 ZIP
- 支持取消正在进行的压缩或解压
- 支持中文文件名和中文路径

## 界面布局

- 第一行：选择解压文件、解压到当前目录、选择解压目录、开始解压
- 第二行：选择压缩文件夹、开始压缩、取消压缩、打开文件夹
- 第三行：细长进度条

## 运行方法

请先安装 Python 3.10 或更高版本。

```powershell
cd /d E:\家里开发软件\轻松解压
.\.venv\Scripts\python.exe -m app.main
```

也可以直接双击 `run.bat` 启动。`run.bat` 会优先使用项目里的 `.venv`，如果环境不存在会自动创建并安装依赖。

如果使用 VS Code，请打开整个项目文件夹，然后在“运行和调试”里选择“运行 超然求索解压缩工具”。

## 项目结构

```text
轻松解压
├─ .vscode
├─ app
│  ├─ __init__.py
│  ├─ main.py
│  └─ zip_worker.py
├─ assets
├─ install.bat
├─ requirements.txt
├─ run.bat
└─ README.md
```

## 后续打包 exe

之后可以使用 PyInstaller 打包：

```powershell
pip install pyinstaller
pyinstaller --noconsole --name 超然求索解压缩工具 app\main.py
```
