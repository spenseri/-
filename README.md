# 桌面快捷方式管理器

一个 Windows 桌面快捷方式管理工具，支持拖拽文件和文件夹创建快捷方式。提供三个版本：
<img width="464" height="899" alt="image" src="https://github.com/user-attachments/assets/cad5f0e3-c6e4-4855-ba91-8ac871e870e7" />

## 版本对比

### 🏆 PyQt5版本（推荐）- `desktop_shortcuts_pyqt5.py`
**优势：**
- ✅ **完美图标支持**: 显示应用程序真实图标，与系统一致
- ✅ **现代界面**: 美观的现代化界面设计
- ✅ **原生拖拽**: 完美的拖拽支持
- ✅ **依赖简单**: 只需要 PyQt5

**劣势：**
- ❌ PyQt5 安装包较大（约100MB）

### 🥈 改进版tkinter - `desktop_shortcuts_improved.py`
**优势：**
- ✅ **部分真实图标**: 在有pywin32时显示真实图标
- ✅ **轻量级**: 依赖较少
- ✅ **回退机制**: 无法获取真实图标时显示美化的简单图标

**劣势：**
- ❌ 图标提取不够稳定
- ❌ 界面相对简单

### 🥉 基础版tkinter - `desktop_shortcuts.py`
**优势：**
- ✅ **最轻量**: 依赖最少
- ✅ **兼容性好**: 适用于各种环境

**劣势：**
- ❌ **无真实图标**: 只显示颜色块图标
- ❌ 功能相对简单

## 功能特点

- 🖱️ **拖拽支持**: 直接从 Windows 资源管理器拖拽文件/文件夹到界面
- 🎨 **图标显示**: 根据文件类型显示不同颜色的图标
- 💾 **自动保存**: 快捷方式配置自动保存，重启后恢复
- 🗂️ **文件夹支持**: 支持文件夹快捷方式
- ❌ **删除功能**: 可以删除不需要的快捷方式
- 🔍 **路径显示**: 显示完整文件路径

## 快速开始

### 🏆 推荐：使用PyQt5版本
```bash
# 1. 安装依赖
pip install PyQt5

# 2. 运行程序
python desktop_shortcuts_pyqt5.py
```

或者双击运行：
- `install_pyqt5.bat` - 安装依赖
- `run_pyqt5.bat` - 启动程序

### 🥈 使用改进版tkinter
```bash
# 1. 安装依赖
pip install tkinterdnd2 Pillow pywin32

# 2. 运行程序
python desktop_shortcuts_improved.py
```

### 🥉 使用基础版tkinter
```bash
# 1. 安装依赖
pip install tkinterdnd2 Pillow pywin32

# 2. 运行程序
python desktop_shortcuts.py
```

或者双击运行：
- `install_dependencies.bat` - 安装依赖
- `run_app.bat` - 启动程序

### 添加快捷方式
1. 从 Windows 资源管理器中选择文件或文件夹
2. 拖拽到程序界面的任意位置
3. 快捷方式会自动添加到列表中

### 使用快捷方式
- 点击任意快捷方式即可打开对应的文件或文件夹
- 鼠标悬停时会高亮显示

### 删除快捷方式
- 点击快捷方式右侧的"删除"按钮
- 确认删除即可

## 文件说明

- `desktop_shortcuts.py` - 主程序文件
- `requirements.txt` - Python 依赖列表
- `install_dependencies.bat` - 依赖安装脚本
- `run_app.bat` - 程序启动脚本
- `shortcuts_config.json` - 快捷方式配置文件（自动生成）

## 图标说明

程序会根据文件类型显示不同颜色的图标：
- 📁 文件夹: 黄色文件夹图标
- 📄 文本文件(.txt): 蓝色
- 📘 Word文档(.doc/.docx): 深蓝色
- 📕 PDF文件(.pdf): 红色
- 🖼️ 图片文件(.jpg/.png等): 绿色
- 🎬 视频文件(.mp4/.avi等): 紫色
- 🎵 音频文件(.mp3/.wav等): 橙色
- ⚙️ 可执行文件(.exe): 灰色
- 📋 其他文件: 默认灰色

## 注意事项

1. 需要 Python 3.6+ 环境
2. 仅支持 Windows 系统
3. 如果拖拽功能不可用，请确保已安装 `tkinterdnd2`
4. 快捷方式配置会保存在程序目录的 `shortcuts_config.json` 文件中

## 故障排除

### 拖拽功能不工作
- 确保已安装 `tkinterdnd2`: `pip install tkinterdnd2`
- 重启程序

### 程序无法启动
- 检查 Python 是否正确安装
- 运行 `install_dependencies.bat` 安装依赖
- 检查是否有权限问题

### 快捷方式无法打开文件
- 检查文件路径是否仍然存在
- 确保有权限访问该文件

## 开发信息

- 开发语言: Python
- GUI框架: tkinter
- 拖拽支持: tkinterdnd2
- 图像处理: Pillow
- Windows API: pywin32
