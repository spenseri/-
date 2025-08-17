import sys
import os
import json
import ctypes
from ctypes import wintypes
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout,
                             QWidget, QLabel, QPushButton, QScrollArea, QFrame,
                             QMessageBox, QSizePolicy, QDialog, QLineEdit, QListWidget,
                             QListWidgetItem, QMenu, QAction, QToolButton, QFormLayout,
                             QShortcut, QSystemTrayIcon, QColorDialog)
from PyQt5.QtCore import Qt, QMimeData, QUrl, QFileInfo, pyqtSignal, QTimer, QAbstractNativeEventFilter
from PyQt5.QtGui import QDragEnterEvent, QDropEvent, QPixmap, QIcon, QKeySequence, QPainter, QBrush, QPen, QFont, QDrag, QColor

# 尝试导入QFileIconProvider，如果失败则使用替代方案
try:
    from PyQt5.QtWidgets import QFileIconProvider
    ICON_PROVIDER_AVAILABLE = True
except ImportError:
    try:
        from PyQt5.QtGui import QFileIconProvider
        ICON_PROVIDER_AVAILABLE = True
    except ImportError:
        ICON_PROVIDER_AVAILABLE = False
        print("警告: QFileIconProvider 不可用，将使用替代图标方案")

from PyQt5.QtWidgets import QGridLayout

class HotkeyEventFilter(QAbstractNativeEventFilter):
    """原生事件过滤器，用于处理全局热键消息"""
    def __init__(self, callback, hotkey_id):
        super().__init__()
        self.callback = callback
        self.hotkey_id = hotkey_id

    def nativeEventFilter(self, eventType, message):
        """过滤原生事件"""
        try:
            if eventType == "windows_generic_MSG":
                msg = ctypes.wintypes.MSG.from_address(message.__int__())
                if msg.message == 0x0312:  # WM_HOTKEY
                    if msg.wParam == self.hotkey_id:
                        print(f"通过事件过滤器收到热键消息: ID={msg.wParam}")
                        self.callback()
                        return True, 0
        except Exception as e:
            print(f"事件过滤器异常: {e}")
        return False, 0

class GlobalHotkey:
    """全局热键管理类"""
    def __init__(self):
        self.user32 = None
        self.hotkey_id = 1
        self.registered = False

        try:
            # 尝试加载user32.dll
            self.user32 = ctypes.windll.user32

            # 定义函数原型，提高兼容性
            try:
                self.user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
                self.user32.RegisterHotKey.restype = wintypes.BOOL
                self.user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
                self.user32.UnregisterHotKey.restype = wintypes.BOOL

                # 定义PeekMessage函数原型
                self.user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
                self.user32.PeekMessageW.restype = wintypes.BOOL

                print("全局热键API初始化成功")
            except Exception as e:
                print(f"设置API原型失败: {e}")

        except Exception as e:
            print(f"初始化全局热键失败: {e}")
            self.user32 = None

    def register_hotkey(self, hwnd, modifiers, vk_code):
        """注册全局热键"""
        if not self.user32:
            print("user32.dll 不可用")
            return False

        try:
            # 先尝试注销可能存在的热键
            self.user32.UnregisterHotKey(hwnd, self.hotkey_id)

            # 注册新热键
            result = self.user32.RegisterHotKey(hwnd, self.hotkey_id, modifiers, vk_code)
            self.registered = bool(result)

            if self.registered:
                print(f"热键注册成功: ID={self.hotkey_id}, 修饰符={modifiers}, 虚拟键码={vk_code}")
            else:
                error_code = ctypes.windll.kernel32.GetLastError()
                if error_code == 1409:  # ERROR_HOTKEY_ALREADY_REGISTERED
                    print(f"热键已被其他程序占用 (错误代码: {error_code})")
                    print("尝试使用不同的热键...")
                    # 尝试其他热键组合
                    alternatives = [
                        (1, 0x51),  # Alt+Q
                        (1, 0x57),  # Alt+W
                        (1, 0x45),  # Alt+E
                        (2, 0x53),  # Ctrl+S
                    ]
                    for alt_mod, alt_vk in alternatives:
                        print(f"尝试注册备选热键: 修饰符={alt_mod}, 虚拟键码={alt_vk}")
                        if self.user32.RegisterHotKey(hwnd, self.hotkey_id, alt_mod, alt_vk):
                            self.registered = True
                            print(f"备选热键注册成功: 修饰符={alt_mod}, 虚拟键码={alt_vk}")
                            return True
                else:
                    print(f"热键注册失败，错误代码: {error_code}")

            return self.registered
        except Exception as e:
            print(f"注册热键异常: {e}")
            return False

    def unregister_hotkey(self, hwnd):
        """注销全局热键"""
        if self.user32:
            try:
                result = self.user32.UnregisterHotKey(hwnd, self.hotkey_id)
                if result:
                    print("热键注销成功")
                else:
                    print("热键注销失败")
                self.registered = False
                return bool(result)
            except Exception as e:
                print(f"注销热键异常: {e}")
                return False
        return False

class SectionManagerDialog(QDialog):
    """分区管理对话框"""
    def __init__(self, sections, parent=None):
        super().__init__(parent)
        self.original_sections = sections.copy()  # 保存原始分区列表
        self.sections = sections.copy()  # 复制一份，避免直接修改原数据
        self.section_name_mapping = {}  # 跟踪名称变更：{新名称: 旧名称}
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("分区管理")
        self.setFixedSize(400, 300)

        # 设置对话框样式为白色背景
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                color: black;
            }
            QLabel {
                color: black;
            }
            QListWidget {
                background-color: white;
                border: 1px solid #ccc;
                color: black;
            }
            QListWidget::item {
                padding: 5px;
                border-bottom: 1px solid #eee;
            }
            QListWidget::item:selected {
                background-color: #e6f3ff;
                color: black;
            }
            QPushButton {
                background-color: white;
                border: 1px solid #ccc;
                padding: 5px 15px;
                color: black;
            }
            QPushButton:hover {
                background-color: #e6f3ff;
            }
        """)

        layout = QVBoxLayout(self)

        # 分区列表
        self.section_list = QListWidget()
        self.update_section_list()
        layout.addWidget(QLabel("分区列表:"))
        layout.addWidget(self.section_list)

        # 按钮区域
        button_layout = QHBoxLayout()

        add_btn = QPushButton("添加分区")
        add_btn.clicked.connect(self.add_section)
        button_layout.addWidget(add_btn)

        edit_btn = QPushButton("编辑分区")
        edit_btn.clicked.connect(self.edit_section)
        button_layout.addWidget(edit_btn)

        delete_btn = QPushButton("删除分区")
        delete_btn.clicked.connect(self.delete_section)
        button_layout.addWidget(delete_btn)

        layout.addLayout(button_layout)

        # 确定取消按钮
        confirm_layout = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)

        confirm_layout.addWidget(ok_btn)
        confirm_layout.addWidget(cancel_btn)
        layout.addLayout(confirm_layout)

    def update_section_list(self):
        """更新分区列表显示"""
        self.section_list.clear()
        for section_name in self.sections:
            self.section_list.addItem(section_name)

    def add_section(self):
        """添加新分区"""
        name, ok = self.get_section_name("添加分区", "请输入分区名称:")
        if ok and name and name not in self.sections:
            self.sections.append(name)
            self.update_section_list()
        elif name in self.sections:
            QMessageBox.warning(self, "警告", "分区名称已存在!")

    def edit_section(self):
        """编辑选中的分区"""
        try:
            current_item = self.section_list.currentItem()
            if not current_item:
                QMessageBox.information(self, "提示", "请选择要编辑的分区")
                return

            old_name = current_item.text()
            if old_name == "默认":
                QMessageBox.information(self, "提示", "默认分区不能编辑")
                return

            name, ok = self.get_section_name("编辑分区", "请输入新的分区名称:", old_name)
            if ok and name and name != old_name:
                if name not in self.sections:
                    try:
                        index = self.sections.index(old_name)
                        self.sections[index] = name

                        # 记录名称变更映射
                        # 如果旧名称已经在映射中，说明它之前也被改过名
                        if old_name in self.section_name_mapping:
                            # 保持最原始的名称
                            original_name = self.section_name_mapping[old_name]
                            del self.section_name_mapping[old_name]
                            self.section_name_mapping[name] = original_name
                        else:
                            # 第一次改名，记录原始名称
                            self.section_name_mapping[name] = old_name

                        self.update_section_list()
                        print(f"分区名称变更: {old_name} -> {name}")
                        print(f"当前名称映射: {self.section_name_mapping}")
                    except ValueError as e:
                        print(f"查找分区索引失败: {e}")
                        QMessageBox.warning(self, "错误", f"编辑分区失败: {str(e)}")
                    except Exception as e:
                        print(f"编辑分区时出错: {e}")
                        QMessageBox.warning(self, "错误", f"编辑分区失败: {str(e)}")
                else:
                    QMessageBox.warning(self, "警告", "分区名称已存在!")
        except Exception as e:
            print(f"编辑分区过程中发生错误: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "错误", f"编辑分区失败: {str(e)}")

    def delete_section(self):
        """删除选中的分区"""
        current_item = self.section_list.currentItem()
        if not current_item:
            QMessageBox.information(self, "提示", "请选择要删除的分区")
            return

        section_name = current_item.text()
        if section_name == "默认":
            QMessageBox.information(self, "提示", "默认分区不能删除")
            return

        reply = QMessageBox.question(self, "确认删除",
                                   f"确定要删除分区 '{section_name}' 吗？\n删除后该分区中的所有快捷方式也会被删除。",
                                   QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.sections.remove(section_name)
            self.update_section_list()

    def get_section_name(self, title, prompt, default_text=""):
        """获取分区名称的输入对话框"""
        from PyQt5.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(self, title, prompt, text=default_text)
        return text.strip(), ok

class SectionFrame(QFrame):
    """支持拖拽的分区框架"""
    files_dropped = pyqtSignal(list, str)  # 文件列表, 分区名称
    icon_dropped = pyqtSignal(str, str)  # 图标ID(字符串), 分区名称

    def __init__(self, section_name, parent=None):
        super().__init__(parent)
        self.section_name = section_name
        self.border_color = "#ddd"  # 默认边框颜色
        self.setAcceptDrops(True)

    def set_border_color(self, color):
        """设置边框颜色"""
        self.border_color = color

    def dragEnterEvent(self, event):
        """拖拽进入事件"""
        # 接受文件拖拽或图标拖拽
        if (event.mimeData().hasUrls() or
            (event.mimeData().hasText() and event.mimeData().text().startswith("icon_widget:"))):
            event.acceptProposedAction()
            # 高亮显示分区
            self.setStyleSheet("""
                QFrame {
                    border: 2px solid #0078d4;
                    border-radius: 10px;
                    background-color: rgba(0, 120, 212, 20);
                    margin: 2px;
                }
            """)

    def dragLeaveEvent(self, event):
        """拖拽离开事件"""
        # 恢复正常样式
        self.setStyleSheet(f"""
            QFrame {{
                border: 1px solid {self.border_color};
                border-radius: 10px;
                background-color: transparent;
                margin: 2px;
            }}
        """)

    def dropEvent(self, event):
        """拖拽放下事件"""
        print(f"SectionFrame dropEvent 被触发，分区: {self.section_name}")
        print(f"拖拽数据类型: hasUrls={event.mimeData().hasUrls()}, hasText={event.mimeData().hasText()}")
        if event.mimeData().hasText():
            print(f"拖拽文本内容: {event.mimeData().text()}")

        # 处理文件拖拽
        if event.mimeData().hasUrls():
            print("处理文件拖拽")
            files = []
            for url in event.mimeData().urls():
                file_path = url.toLocalFile()
                if os.path.exists(file_path):
                    files.append(file_path)

            if files:
                self.files_dropped.emit(files, self.section_name)

        # 处理图标拖拽
        elif (event.mimeData().hasText() and
              event.mimeData().text().startswith("icon_widget:")):
            print("处理图标拖拽")
            # 获取拖拽的IconWidget ID（保持为字符串）
            dragged_id_str = event.mimeData().text().split(":")[1]
            print(f"发射信号: icon_dropped, ID={dragged_id_str}, 目标分区={self.section_name}")
            self.icon_dropped.emit(dragged_id_str, self.section_name)

        # 恢复正常样式
        self.setStyleSheet(f"""
            QFrame {{
                border: 1px solid {self.border_color};
                border-radius: 10px;
                background-color: transparent;
                margin: 2px;
            }}
        """)

        event.acceptProposedAction()

class FilePropertiesDialog(QDialog):
    """文件属性对话框"""
    def __init__(self, icon_widget, parent=None):
        super().__init__(parent)
        self.icon_widget = icon_widget
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("文件属性")
        self.setFixedSize(400, 200)

        # 设置对话框样式为白色背景
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                color: black;
            }
            QLabel {
                color: black;
            }
            QLineEdit {
                background-color: white;
                border: 1px solid #ccc;
                padding: 5px;
                color: black;
            }
            QPushButton {
                background-color: white;
                border: 1px solid #ccc;
                padding: 5px 15px;
                color: black;
            }
            QPushButton:hover {
                background-color: #e6f3ff;
            }
        """)

        layout = QVBoxLayout(self)

        # 使用表单布局
        form_layout = QFormLayout()

        # 原文件名（不可修改）
        self.original_name_label = QLabel(self.icon_widget.original_file_name)
        self.original_name_label.setStyleSheet("color: #666; background-color: #f5f5f5; padding: 5px; border: 1px solid #ddd;")
        form_layout.addRow("原文件名:", self.original_name_label)

        # 显示的文件名（可修改）
        self.display_name_edit = QLineEdit(self.icon_widget.display_name)
        form_layout.addRow("显示名称:", self.display_name_edit)

        # 文件路径（不可修改）
        self.path_label = QLabel(self.icon_widget.file_path)
        self.path_label.setStyleSheet("color: #666; background-color: #f5f5f5; padding: 5px; border: 1px solid #ddd;")
        self.path_label.setWordWrap(True)
        form_layout.addRow("文件路径:", self.path_label)

        layout.addLayout(form_layout)

        # 按钮区域
        button_layout = QHBoxLayout()

        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept_changes)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)

        button_layout.addWidget(ok_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

    def accept_changes(self):
        """确认修改"""
        new_display_name = self.display_name_edit.text().strip()
        if new_display_name:
            self.icon_widget.display_name = new_display_name
            self.icon_widget.update_display()
            self.accept()
        else:
            QMessageBox.warning(self, "警告", "显示名称不能为空!")

class BackgroundColorDialog(QDialog):
    """背景颜色设置对话框"""
    def __init__(self, current_bg_color="#ffffff", current_title_color="#f8f9fa", current_border_color="#ddd", parent=None):
        super().__init__(parent)
        self.current_bg_color = current_bg_color
        self.current_title_color = current_title_color
        self.current_border_color = current_border_color
        self.selected_bg_color = current_bg_color
        self.selected_title_color = current_title_color
        self.selected_border_color = current_border_color
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("背景颜色设置")
        self.setFixedSize(400, 560)

        # 设置对话框样式为白色背景
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                color: black;
            }
            QLabel {
                color: black;
            }
            QPushButton {
                background-color: white;
                border: 1px solid #ccc;
                padding: 8px 15px;
                color: black;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #e6f3ff;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # 窗口背景颜色设置
        bg_group = QLabel("窗口背景颜色")
        bg_group.setStyleSheet("font-weight: bold; font-size: 14px; color: #333;")
        layout.addWidget(bg_group)

        bg_color_layout = QHBoxLayout()
        bg_color_label = QLabel("当前颜色:")
        self.bg_color_preview = QLabel()
        self.bg_color_preview.setFixedSize(50, 30)
        self.bg_color_preview.setStyleSheet(f"background-color: {self.current_bg_color}; border: 1px solid #ccc;")

        bg_color_layout.addWidget(bg_color_label)
        bg_color_layout.addWidget(self.bg_color_preview)
        bg_color_layout.addStretch()
        layout.addLayout(bg_color_layout)

        # 选择窗口背景颜色按钮
        select_bg_color_btn = QPushButton("选择窗口背景颜色")
        select_bg_color_btn.clicked.connect(self.select_bg_color)
        layout.addWidget(select_bg_color_btn)

        # 分隔线
        separator1 = QLabel()
        separator1.setFixedHeight(1)
        separator1.setStyleSheet("background-color: #ddd;")
        layout.addWidget(separator1)

        # 分区标题背景颜色设置
        title_group = QLabel("分区标题背景颜色")
        title_group.setStyleSheet("font-weight: bold; font-size: 14px; color: #333;")
        layout.addWidget(title_group)

        title_color_layout = QHBoxLayout()
        title_color_label = QLabel("当前颜色:")
        self.title_color_preview = QLabel()
        self.title_color_preview.setFixedSize(50, 30)
        self.title_color_preview.setStyleSheet(f"background-color: {self.current_title_color}; border: 1px solid #ccc;")

        title_color_layout.addWidget(title_color_label)
        title_color_layout.addWidget(self.title_color_preview)
        title_color_layout.addStretch()
        layout.addLayout(title_color_layout)

        # 选择分区标题背景颜色按钮
        select_title_color_btn = QPushButton("选择分区标题背景颜色")
        select_title_color_btn.clicked.connect(self.select_title_color)
        layout.addWidget(select_title_color_btn)

        # 分隔线
        separator2 = QLabel()
        separator2.setFixedHeight(1)
        separator2.setStyleSheet("background-color: #ddd;")
        layout.addWidget(separator2)

        # 分区边框颜色设置
        border_group = QLabel("分区边框颜色")
        border_group.setStyleSheet("font-weight: bold; font-size: 14px; color: #333;")
        layout.addWidget(border_group)

        border_color_layout = QHBoxLayout()
        border_color_label = QLabel("当前颜色:")
        self.border_color_preview = QLabel()
        self.border_color_preview.setFixedSize(50, 30)
        self.border_color_preview.setStyleSheet(f"background-color: {self.current_border_color}; border: 1px solid #ccc;")

        border_color_layout.addWidget(border_color_label)
        border_color_layout.addWidget(self.border_color_preview)
        border_color_layout.addStretch()
        layout.addLayout(border_color_layout)

        # 选择分区边框颜色按钮
        select_border_color_btn = QPushButton("选择分区边框颜色")
        select_border_color_btn.clicked.connect(self.select_border_color)
        layout.addWidget(select_border_color_btn)

        # 分隔线
        separator3 = QLabel()
        separator3.setFixedHeight(1)
        separator3.setStyleSheet("background-color: #ddd;")
        layout.addWidget(separator3)

        # 预设颜色方案
        preset_group = QLabel("预设颜色方案")
        preset_group.setStyleSheet("font-weight: bold; font-size: 14px; color: #333;")
        layout.addWidget(preset_group)

        preset_schemes = [
            ("默认", "#ffffff", "#f8f9fa", "#ddd"),
            ("浅蓝", "#e6f3ff", "#cce7ff", "#99ccff"),
            ("浅绿", "#f0fff0", "#e0ffe0", "#99ff99"),
            ("米色", "#fff8dc", "#f5f5dc", "#ddd"),
            ("浅灰", "#f5f5f5", "#e8e8e8", "#ccc")
        ]

        preset_layout = QHBoxLayout()
        for name, bg_color, title_color, border_color in preset_schemes:
            btn = QPushButton(name)
            btn.setFixedSize(60, 35)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: linear-gradient(to bottom, {title_color} 50%, {bg_color} 50%);
                    border: 1px solid #ccc;
                    color: black;
                    border-radius: 4px;
                }}
                QPushButton:hover {{
                    border: 2px solid #0078d4;
                }}
            """)
            btn.clicked.connect(lambda checked, bg=bg_color, title=title_color, border=border_color: self.set_preset_scheme(bg, title, border))
            preset_layout.addWidget(btn)

        layout.addLayout(preset_layout)

        # 按钮区域
        button_layout = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)

        button_layout.addWidget(ok_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

    def select_bg_color(self):
        """选择窗口背景颜色"""
        color = QColorDialog.getColor(QColor(self.current_bg_color), self, "选择窗口背景颜色")
        if color.isValid():
            self.selected_bg_color = color.name()
            self.bg_color_preview.setStyleSheet(f"background-color: {self.selected_bg_color}; border: 1px solid #ccc;")

    def select_title_color(self):
        """选择分区标题背景颜色"""
        color = QColorDialog.getColor(QColor(self.current_title_color), self, "选择分区标题背景颜色")
        if color.isValid():
            self.selected_title_color = color.name()
            self.title_color_preview.setStyleSheet(f"background-color: {self.selected_title_color}; border: 1px solid #ccc;")

    def select_border_color(self):
        """选择分区边框颜色"""
        color = QColorDialog.getColor(QColor(self.current_border_color), self, "选择分区边框颜色")
        if color.isValid():
            self.selected_border_color = color.name()
            self.border_color_preview.setStyleSheet(f"background-color: {self.selected_border_color}; border: 1px solid #ccc;")

    def set_preset_scheme(self, bg_color, title_color, border_color):
        """设置预设颜色方案"""
        self.selected_bg_color = bg_color
        self.selected_title_color = title_color
        self.selected_border_color = border_color
        self.bg_color_preview.setStyleSheet(f"background-color: {self.selected_bg_color}; border: 1px solid #ccc;")
        self.title_color_preview.setStyleSheet(f"background-color: {self.selected_title_color}; border: 1px solid #ccc;")
        self.border_color_preview.setStyleSheet(f"background-color: {self.selected_border_color}; border: 1px solid #ccc;")

class HotkeySettingsDialog(QDialog):
    """快捷键设置对话框"""
    def __init__(self, current_hotkey="Alt+S", parent=None):
        super().__init__(parent)
        self.current_hotkey = current_hotkey
        self.selected_hotkey = current_hotkey
        self.recording = False
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("快捷键设置")
        self.setFixedSize(350, 400)

        # 设置对话框样式为白色背景
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                color: black;
            }
            QLabel {
                color: black;
            }
            QPushButton {
                background-color: white;
                border: 1px solid #ccc;
                padding: 8px 15px;
                color: black;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #e6f3ff;
            }
            QPushButton:pressed {
                background-color: #cce7ff;
            }
            QLineEdit {
                background-color: white;
                border: 1px solid #ccc;
                padding: 8px;
                color: black;
                border-radius: 4px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # 说明文字
        info_label = QLabel("设置显示/隐藏窗口的快捷键")
        info_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #333;")
        layout.addWidget(info_label)

        # 当前快捷键显示
        current_layout = QHBoxLayout()
        current_label = QLabel("当前快捷键:")
        self.current_hotkey_label = QLabel(self.current_hotkey)
        self.current_hotkey_label.setStyleSheet("""
            QLabel {
                background-color: #f5f5f5;
                border: 1px solid #ccc;
                padding: 8px;
                border-radius: 4px;
                font-weight: bold;
            }
        """)

        current_layout.addWidget(current_label)
        current_layout.addWidget(self.current_hotkey_label)
        current_layout.addStretch()
        layout.addLayout(current_layout)

        # 新快捷键输入
        new_layout = QHBoxLayout()
        new_label = QLabel("新快捷键:")
        self.hotkey_input = QLineEdit()
        self.hotkey_input.setPlaceholderText("点击录制按钮后按下新的快捷键组合")
        self.hotkey_input.setReadOnly(True)
        self.hotkey_input.setText(self.current_hotkey)

        new_layout.addWidget(new_label)
        new_layout.addWidget(self.hotkey_input)
        layout.addLayout(new_layout)

        # 录制按钮
        self.record_btn = QPushButton("录制快捷键")
        self.record_btn.clicked.connect(self.start_recording)
        layout.addWidget(self.record_btn)

        # 重置按钮
        reset_btn = QPushButton("重置为默认 (Alt+S)")
        reset_btn.clicked.connect(self.reset_to_default)
        layout.addWidget(reset_btn)

        # 按钮区域
        button_layout = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept_changes)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)

        button_layout.addWidget(ok_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

    def start_recording(self):
        """开始录制快捷键"""
        if not self.recording:
            self.recording = True
            self.record_btn.setText("按下快捷键组合...")
            self.record_btn.setStyleSheet("""
                QPushButton {
                    background-color: #ffeeee;
                    border: 1px solid #ff6666;
                    padding: 8px 15px;
                    color: #cc0000;
                    border-radius: 4px;
                    font-weight: bold;
                }
            """)
            self.hotkey_input.setText("等待输入...")
            self.hotkey_input.setFocus()

    def keyPressEvent(self, event):
        """捕获按键事件"""
        if self.recording:
            # 获取按键组合
            modifiers = []
            if event.modifiers() & Qt.ControlModifier:
                modifiers.append("Ctrl")
            if event.modifiers() & Qt.AltModifier:
                modifiers.append("Alt")
            if event.modifiers() & Qt.ShiftModifier:
                modifiers.append("Shift")
            if event.modifiers() & Qt.MetaModifier:
                modifiers.append("Win")

            # 获取主键
            key = event.key()
            key_text = ""

            if key == Qt.Key_Escape:
                # ESC键取消录制
                self.stop_recording()
                return
            elif key >= Qt.Key_A and key <= Qt.Key_Z:
                key_text = chr(key)
            elif key >= Qt.Key_0 and key <= Qt.Key_9:
                key_text = chr(key)
            elif key >= Qt.Key_F1 and key <= Qt.Key_F12:
                key_text = f"F{key - Qt.Key_F1 + 1}"
            elif key == Qt.Key_Space:
                key_text = "Space"
            elif key == Qt.Key_Return or key == Qt.Key_Enter:
                key_text = "Enter"
            elif key == Qt.Key_Tab:
                key_text = "Tab"
            elif key == Qt.Key_Backspace:
                key_text = "Backspace"
            elif key == Qt.Key_Delete:
                key_text = "Delete"
            elif key == Qt.Key_Insert:
                key_text = "Insert"
            elif key == Qt.Key_Home:
                key_text = "Home"
            elif key == Qt.Key_End:
                key_text = "End"
            elif key == Qt.Key_PageUp:
                key_text = "PageUp"
            elif key == Qt.Key_PageDown:
                key_text = "PageDown"
            elif key == Qt.Key_Up:
                key_text = "Up"
            elif key == Qt.Key_Down:
                key_text = "Down"
            elif key == Qt.Key_Left:
                key_text = "Left"
            elif key == Qt.Key_Right:
                key_text = "Right"

            # 如果有有效的按键组合
            if modifiers and key_text:
                hotkey_str = "+".join(modifiers + [key_text])
                self.selected_hotkey = hotkey_str
                self.hotkey_input.setText(hotkey_str)
                self.stop_recording()
            elif key_text and not modifiers:
                # 如果只有主键没有修饰键，提示需要修饰键
                self.hotkey_input.setText("请使用修饰键组合 (如 Ctrl, Alt, Shift)")
        else:
            super().keyPressEvent(event)

    def stop_recording(self):
        """停止录制"""
        self.recording = False
        self.record_btn.setText("录制快捷键")
        self.record_btn.setStyleSheet("""
            QPushButton {
                background-color: white;
                border: 1px solid #ccc;
                padding: 8px 15px;
                color: black;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #e6f3ff;
            }
        """)

    def reset_to_default(self):
        """重置为默认快捷键"""
        self.selected_hotkey = "Alt+S"
        self.hotkey_input.setText("Alt+S")
        self.stop_recording()

    def accept_changes(self):
        """确认修改"""
        if self.recording:
            self.stop_recording()

        # 验证快捷键是否有效
        if self.selected_hotkey and "+" in self.selected_hotkey:
            self.accept()
        else:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, "警告", "请设置一个有效的快捷键组合！")

class IconWidget(QWidget):
    """单个图标组件 - 图标在上，文件名在下"""
    delete_requested = pyqtSignal(object)

    def __init__(self, file_path, icon_provider=None, display_name=None):
        super().__init__()
        self.file_path = file_path

        # 保存原始文件名（带扩展名）
        self.original_file_name = os.path.basename(file_path)

        # 获取不带扩展名的文件名作为默认显示名称
        if os.path.isfile(file_path):
            # 如果是文件，去掉扩展名
            default_name = os.path.splitext(self.original_file_name)[0]
        else:
            # 如果是文件夹，保持原名
            default_name = self.original_file_name

        # 设置显示名称（如果没有指定则使用默认名称）
        self.display_name = display_name if display_name else default_name
        self.file_name = self.display_name  # 保持兼容性

        # 设置固定大小
        self.setFixedSize(60, 80)

        # 启用拖拽功能
        self.setAcceptDrops(True)
        self.drag_start_position = None
        self.is_dragging = False

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border: none;
                margin: 2px;
            }
            QWidget:hover {
                background-color: rgba(0, 120, 212, 30);
            }
            QWidget[dragging="true"] {
                background-color: rgba(0, 120, 212, 50);
                border: 2px dashed #0078d4;
            }
        """)

        # 创建垂直布局
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, -5, 2, 2)  # 左, 上, 右, 下边距
        layout.setSpacing(2)

        # 图标标签
        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setFixedSize(45, 45)
        self.icon_label.setStyleSheet("""
            QLabel {
                background-color: transparent;
                border: none;
                margin: 0px;
                padding: 0px;
            }
        """)

        # 获取图标
        if ICON_PROVIDER_AVAILABLE and icon_provider:
            try:
                file_info = QFileInfo(file_path)
                icon = icon_provider.icon(file_info)
                pixmap = icon.pixmap(40, 40)
                self.icon_label.setPixmap(pixmap)
            except Exception as e:
                print(f"获取图标失败: {e}")
                self.icon_label.setPixmap(self.create_default_icon())
        else:
            self.icon_label.setPixmap(self.create_default_icon())

        layout.addWidget(self.icon_label)

        # 文件名标签
        self.name_label = QLabel()
        self.name_label.setAlignment(Qt.AlignHCenter | Qt.AlignTop)  # 水平居中对齐，垂直顶部对齐
        self.name_label.setWordWrap(True)
        self.name_label.setMaximumHeight(30)  # 限制文件名标签的最大高度
        self.name_label.setStyleSheet("""
            QLabel {
                font-size: 12px;
                color: #333;
                background-color: transparent;
                padding: 0px;
                margin: 0px;
            }
        """)

        # 更新显示
        self.update_display()

        layout.addWidget(self.name_label)

        # 设置鼠标样式
        self.setCursor(Qt.PointingHandCursor)

        # 右键菜单
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)

    def create_default_icon(self):
        """创建默认图标"""
        pixmap = QPixmap(45, 45)
        pixmap.fill(Qt.transparent)

        from PyQt5.QtGui import QPainter, QBrush, QPen
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        if os.path.isdir(self.file_path):
            # 文件夹图标 - 黄色
            painter.setBrush(QBrush(Qt.yellow))
            painter.setPen(QPen(Qt.darkYellow, 2))
            painter.drawRect(5, 12, 30, 20)
            painter.drawRect(5, 8, 15, 5)
        else:
            # 文件图标 - 根据扩展名选择颜色
            ext = os.path.splitext(self.file_path)[1].lower()
            colors = {
                '.txt': Qt.blue,
                '.doc': Qt.darkBlue, '.docx': Qt.darkBlue,
                '.pdf': Qt.red,
                '.jpg': Qt.green, '.jpeg': Qt.green, '.png': Qt.green, '.gif': Qt.green,
                '.mp4': Qt.magenta, '.avi': Qt.magenta,
                '.mp3': Qt.darkYellow, '.wav': Qt.darkYellow,
                '.exe': Qt.gray, '.msi': Qt.gray,
            }
            color = colors.get(ext, Qt.darkGray)

            painter.setBrush(QBrush(color))
            painter.setPen(QPen(Qt.black, 2))
            painter.drawRect(7, 5, 25, 30)
            # 文件折角
            painter.drawLine(25, 5, 25, 12)
            painter.drawLine(25, 12, 32, 12)
            painter.drawLine(25, 5, 32, 12)

        painter.end()
        return pixmap

    def update_display(self):
        """更新显示的文件名"""
        self.file_name = self.display_name  # 保持兼容性

        # 限制文件名显示长度
        if len(self.display_name) > 12:
            display_text = self.display_name[:10] + "..."
            self.name_label.setText(display_text)
            self.name_label.setToolTip(self.display_name)  # 完整文件名作为提示
        else:
            self.name_label.setText(self.display_name)
            self.name_label.setToolTip(self.display_name)

    def show_context_menu(self, position):
        """显示右键菜单"""
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)

        # 设置菜单样式为白色背景
        menu.setStyleSheet("""
            QMenu {
                background-color: white;
                border: 1px solid #ccc;
                border-radius: 4px;
                padding: 2px;
            }
            QMenu::item {
                background-color: transparent;
                padding: 5px 20px;
                color: black;
            }
            QMenu::item:selected {
                background-color: #e6f3ff;
                color: black;
            }
            QMenu::separator {
                height: 1px;
                background-color: #ddd;
                margin: 2px 0px;
            }
        """)

        properties_action = menu.addAction("属性")
        properties_action.triggered.connect(self.show_properties)

        open_location_action = menu.addAction("打开文件所在位置")
        open_location_action.triggered.connect(self.open_file_location)

        menu.addSeparator()  # 分隔线

        delete_action = menu.addAction("删除")
        delete_action.triggered.connect(self.delete_clicked)

        menu.exec_(self.mapToGlobal(position))

    def show_properties(self):
        """显示属性对话框"""
        dialog = FilePropertiesDialog(self, self.parent())
        if dialog.exec_() == QDialog.Accepted:
            # 属性已在对话框中更新，这里可以通知主窗口保存配置
            main_window = self.get_main_window()
            if main_window:
                main_window.save_shortcuts()

    def get_main_window(self):
        """获取主窗口引用"""
        parent = self.parent()
        while parent:
            if isinstance(parent, QMainWindow):
                return parent
            parent = parent.parent()
        return None

    def open_file_location(self):
        """打开文件所在位置"""
        try:
            if os.path.exists(self.file_path):
                # 获取文件所在的目录
                file_dir = os.path.dirname(self.file_path)

                # 在Windows中使用explorer打开文件夹并选中文件
                if os.name == 'nt':  # Windows系统
                    import subprocess
                    # 使用explorer /select命令打开文件夹并选中文件
                    subprocess.run(['explorer', '/select,', self.file_path])
                else:
                    # 其他系统只打开文件夹
                    os.startfile(file_dir)
            else:
                QMessageBox.warning(self, "错误", f"文件不存在: {self.file_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法打开文件位置: {str(e)}")

    def delete_clicked(self):
        """删除按钮点击事件"""
        # 创建自定义的消息框，设置白色背景
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle('确认删除')
        msg_box.setText(f'确定要删除快捷方式 "{self.file_name}" 吗？')
        msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        msg_box.setDefaultButton(QMessageBox.No)

        # 设置白色背景样式
        msg_box.setStyleSheet("""
            QMessageBox {
                background-color: white;
                color: black;
            }
            QMessageBox QPushButton {
                background-color: white;
                border: 1px solid #ccc;
                padding: 5px 15px;
                color: black;
                min-width: 60px;
            }
            QMessageBox QPushButton:hover {
                background-color: #e6f3ff;
            }
            QMessageBox QPushButton:pressed {
                background-color: #cce7ff;
            }
        """)

        reply = msg_box.exec_()
        if reply == QMessageBox.Yes:
            self.delete_requested.emit(self)

    def open_file(self):
        try:
            if os.path.exists(self.file_path):
                os.startfile(self.file_path)
            else:
                QMessageBox.warning(self, "错误", f"文件不存在: {self.file_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法打开文件: {str(e)}")

    def mousePressEvent(self, event):
        """鼠标按下事件"""
        if event.button() == Qt.LeftButton:
            self.drag_start_position = event.pos()
            self.is_dragging = False
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """鼠标释放事件 - 如果没有拖拽则打开文件"""
        if event.button() == Qt.LeftButton and not self.is_dragging:
            # 检查是否是在原位置附近释放（单击）
            if (self.drag_start_position and
                (event.pos() - self.drag_start_position).manhattanLength() < 3):
                self.open_file()

        self.drag_start_position = None
        self.is_dragging = False
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        """鼠标移动事件，开始拖拽"""
        if not (event.buttons() & Qt.LeftButton):
            return
        if not self.drag_start_position:
            return
        if ((event.pos() - self.drag_start_position).manhattanLength() <
            QApplication.startDragDistance()):
            return

        # 标记为正在拖拽
        self.is_dragging = True

        # 开始拖拽
        drag = QDrag(self)
        mimeData = QMimeData()

        # 设置拖拽数据
        mimeData.setText(f"icon_widget:{id(self)}")
        drag.setMimeData(mimeData)

        # 设置拖拽时的图标
        pixmap = self.grab()
        drag.setPixmap(pixmap)
        drag.setHotSpot(event.pos())

        # 设置拖拽状态样式
        self.setProperty("dragging", "true")
        self.style().unpolish(self)
        self.style().polish(self)

        # 执行拖拽
        dropAction = drag.exec_(Qt.MoveAction)

        # 恢复正常样式
        self.setProperty("dragging", "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event):
        """拖拽进入事件"""
        if event.mimeData().hasText() and event.mimeData().text().startswith("icon_widget:"):
            # 只有当拖拽的不是自己时才接受
            dragged_id = int(event.mimeData().text().split(":")[1])
            if dragged_id != id(self):
                event.acceptProposedAction()
                print(f"IconWidget {id(self)} 接受拖拽 {dragged_id}")

    def dropEvent(self, event):
        """拖拽放下事件 - 只处理图标间的重排序"""
        if event.mimeData().hasText() and event.mimeData().text().startswith("icon_widget:"):
            # 获取拖拽的IconWidget ID
            dragged_id = int(event.mimeData().text().split(":")[1])

            # 只有当拖拽的不是自己时才处理
            if dragged_id != id(self):
                print(f"IconWidget {id(self)} 处理拖拽 {dragged_id} 的重排序")
                # 通知主窗口进行重排
                main_window = self.get_main_window()
                if main_window:
                    main_window.reorder_icons(dragged_id, id(self))

                event.acceptProposedAction()


class DesktopShortcutsApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.shortcuts = {}  # 改为字典，键为分区名，值为图标列表
        self.sections = ["默认"]  # 分区列表，默认有一个"默认"分区
        self.config_file = "shortcuts_config.json"
        self.global_hotkey = GlobalHotkey()  # 全局热键管理器
        self.event_filter = None  # 事件过滤器
        self.background_color = "#ffffff"  # 默认背景颜色为白色
        self.section_title_color = "#f8f9fa"  # 默认分区标题背景颜色
        self.section_border_color = "#ddd"  # 默认分区边框颜色
        self.hotkey_combination = "Alt+S"  # 默认快捷键

        # 初始化图标提供器
        if ICON_PROVIDER_AVAILABLE:
            try:
                self.icon_provider = QFileIconProvider()
                print("图标提供器初始化成功")
            except Exception as e:
                print(f"图标提供器初始化失败: {e}")
                self.icon_provider = None
        else:
            self.icon_provider = None

        self.init_ui()
        self.load_shortcuts()
        self.load_window_settings()
    
    def init_ui(self):
        self.setWindowTitle("桌面快捷方式管理器")
        self.setGeometry(100, 100, 900, 700)

        # 设置无边框窗口
        self.setWindowFlags(Qt.FramelessWindowHint)

        # 初始化拖拽相关变量
        self.drag_position = None

        # 设置应用图标
        self.setWindowIcon(self.style().standardIcon(self.style().SP_ComputerIcon))

        # 设置整个窗口支持拖拽
        self.setAcceptDrops(True)

        # 设置窗口样式：圆角，但不使用透明背景和阴影效果
        self.setStyleSheet("""
            QMainWindow {
                background-color: white;
                border-radius: 5px;
                border: 2px solid #ccc;
            }
        """)

        # 创建中央部件
        central_widget = QWidget()
        central_widget.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 5px;
            }
        """)
        self.setCentralWidget(central_widget)

        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 15)  # 顶部边距设为0

        # 顶部工具栏（可拖拽区域）
        self.toolbar_widget = QWidget()
        self.toolbar_widget.setFixedHeight(30)
        self.toolbar_widget.setStyleSheet("""
            QWidget {
                background-color: #f0f0f0;
                border-bottom: 1px solid #ddd;
            }
        """)

        toolbar_layout = QHBoxLayout(self.toolbar_widget)
        toolbar_layout.setContentsMargins(5, 0, 5, 0)  # 左右留一点边距
        toolbar_layout.addStretch()  # 左侧弹性空间

        # 设置按钮
        settings_btn = QToolButton()
        settings_btn.setText("⚙")
        settings_btn.setStyleSheet("""
            QToolButton {
                font-size: 13px;
                padding: 3px;
                border: none;
                background-color: transparent;
                margin: 0px;
            }
            QToolButton:hover {
                background-color: #e6f3ff;
                border-radius: 3px;
            }
        """)
        settings_btn.setToolTip("设置")
        settings_btn.clicked.connect(self.show_settings_menu)
        toolbar_layout.addWidget(settings_btn)

        # 添加关闭按钮
        close_btn = QToolButton()
        close_btn.setText("✕")
        close_btn.setStyleSheet("""
            QToolButton {
                font-size: 13px;
                padding: 3px;
                border: none;
                background-color: transparent;
                margin: 0px;
                color: #666;
            }
            QToolButton:hover {
                background-color: #ff4444;
                color: white;
                border-radius: 3px;
            }
        """)
        close_btn.setToolTip("最小化到托盘")
        close_btn.clicked.connect(self.hide_to_tray)
        toolbar_layout.addWidget(close_btn)

        # 将工具栏widget添加到主布局
        main_layout.addWidget(self.toolbar_widget)

        # 分区容器
        self.sections_widget = QWidget()
        self.sections_widget.setStyleSheet("""
            QWidget {
                background-color: transparent;
            }
        """)
        self.sections_layout = QVBoxLayout(self.sections_widget)
        self.sections_layout.setContentsMargins(15, 0, 15, 0)  # 顶部边距设为0
        self.sections_layout.setSpacing(10)
        # 设置布局对齐到顶部，让分区根据内容自适应高度
        self.sections_layout.setAlignment(Qt.AlignTop)

        # 图标显示区域
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
                border-radius: 8px;
            }
        """)

        # 设置分区容器到滚动区域
        self.scroll_area.setWidget(self.sections_widget)
        main_layout.addWidget(self.scroll_area, 1)

        # 初始化分区显示
        self.update_sections_display()

        # 设置快捷键
        self.setup_shortcuts()

        # 设置系统托盘
        self.setup_system_tray()

        # 状态栏
        status_bar = self.statusBar()
        status_bar.setStyleSheet("""
            QStatusBar {
                background-color: white;
                border: none;
                border-top: 1px solid #eee;
                color: #666;
            }
            QStatusBar::item {
                border: none;
            }
        """)
        status_bar.showMessage("就绪 - 拖拽文件到窗口添加快捷方式")

        # 应用初始背景颜色（不更新分区显示）
        self.apply_background_color(update_sections=False)

    def create_tray_icon(self):
        """创建托盘图标"""
        # 创建一个32x32的图标
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.white)  # 白色背景

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        # 设置红色画笔和字体
        painter.setPen(QPen(Qt.red, 2))
        font = QFont("Arial", 20, QFont.Bold)
        painter.setFont(font)

        # 在中心绘制红色加粗的"O"
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "O")

        painter.end()

        return QIcon(pixmap)

    def setup_system_tray(self):
        """设置系统托盘"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            QMessageBox.critical(self, "系统托盘", "系统托盘不可用")
            return

        # 创建托盘图标
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.create_tray_icon())
        self.tray_icon.setToolTip("桌面快捷方式管理器")

        # 创建托盘菜单
        tray_menu = QMenu()

        show_action = QAction("显示窗口", self)
        show_action.triggered.connect(self.show_window)
        tray_menu.addAction(show_action)

        hide_action = QAction("隐藏窗口", self)
        hide_action.triggered.connect(self.hide)
        tray_menu.addAction(hide_action)

        tray_menu.addSeparator()

        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.quit_application)
        tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(tray_menu)

        # 双击托盘图标显示/隐藏窗口
        self.tray_icon.activated.connect(self.tray_icon_activated)

        # 显示托盘图标
        self.tray_icon.show()

    def parse_hotkey(self, hotkey_str):
        """解析快捷键字符串，返回修饰键和虚拟键码"""
        parts = hotkey_str.split("+")
        modifiers = 0
        vk_code = 0

        for part in parts:
            part = part.strip()
            if part == "Ctrl":
                modifiers |= 2  # MOD_CONTROL
            elif part == "Alt":
                modifiers |= 1  # MOD_ALT
            elif part == "Shift":
                modifiers |= 4  # MOD_SHIFT
            elif part == "Win":
                modifiers |= 8  # MOD_WIN
            elif len(part) == 1 and part.isalpha():
                # 字母键
                vk_code = ord(part.upper())
            elif part.startswith("F") and part[1:].isdigit():
                # 功能键 F1-F12
                f_num = int(part[1:])
                if 1 <= f_num <= 12:
                    vk_code = 0x70 + f_num - 1  # VK_F1 = 0x70
            elif part.isdigit():
                # 数字键
                vk_code = ord(part)
            elif part == "Space":
                vk_code = 0x20  # VK_SPACE
            elif part == "Enter":
                vk_code = 0x0D  # VK_RETURN
            elif part == "Tab":
                vk_code = 0x09  # VK_TAB
            elif part == "Backspace":
                vk_code = 0x08  # VK_BACK
            elif part == "Delete":
                vk_code = 0x2E  # VK_DELETE
            elif part == "Insert":
                vk_code = 0x2D  # VK_INSERT
            elif part == "Home":
                vk_code = 0x24  # VK_HOME
            elif part == "End":
                vk_code = 0x23  # VK_END
            elif part == "PageUp":
                vk_code = 0x21  # VK_PRIOR
            elif part == "PageDown":
                vk_code = 0x22  # VK_NEXT
            elif part == "Up":
                vk_code = 0x26  # VK_UP
            elif part == "Down":
                vk_code = 0x28  # VK_DOWN
            elif part == "Left":
                vk_code = 0x25  # VK_LEFT
            elif part == "Right":
                vk_code = 0x27  # VK_RIGHT

        return modifiers, vk_code

    def setup_shortcuts(self):
        """设置快捷键"""
        # 先注销之前的热键
        if hasattr(self, 'global_hotkey') and self.global_hotkey:
            try:
                hwnd = int(self.winId())
                self.global_hotkey.unregister_hotkey(hwnd)
            except:
                pass

        # 解析当前快捷键
        modifiers, vk_code = self.parse_hotkey(self.hotkey_combination)

        if modifiers == 0 or vk_code == 0:
            print(f"无效的快捷键组合: {self.hotkey_combination}")
            return

        # 尝试注册全局热键
        global_hotkey_success = False
        try:
            if self.global_hotkey and self.global_hotkey.user32:
                hwnd = int(self.winId())
                if self.global_hotkey.register_hotkey(hwnd, modifiers, vk_code):
                    print("全局热键注册成功")
                    print(f"窗口句柄: {hwnd}")
                    print(f"热键ID: {self.global_hotkey.hotkey_id}")
                    global_hotkey_success = True

                    # 使用事件过滤器处理热键消息
                    self.event_filter = HotkeyEventFilter(self.toggle_window_visibility, self.global_hotkey.hotkey_id)
                    QApplication.instance().installNativeEventFilter(self.event_filter)
                    print("已安装原生事件过滤器")

                    # 同时保留定时器检查作为备选方案
                    self.hotkey_timer = QTimer()
                    self.hotkey_timer.timeout.connect(self.check_hotkey_message)
                    self.hotkey_timer.start(100)  # 每100ms检查一次，频率降低
                    print("热键消息检查定时器已启动，每100ms检查一次")
                else:
                    print("全局热键注册失败")
        except Exception as e:
            print(f"全局热键注册异常: {e}")

        if not global_hotkey_success:
            print("使用本地快捷键作为备选")
            # 如果全局热键注册失败，使用本地快捷键作为备选
            # 移除之前的快捷键
            if hasattr(self, 'toggle_shortcut'):
                self.toggle_shortcut.setParent(None)

            self.toggle_shortcut = QShortcut(QKeySequence(self.hotkey_combination), self)
            self.toggle_shortcut.activated.connect(self.toggle_window_visibility)
            print(f"本地快捷键设置为: {self.hotkey_combination}")
            print("注意：窗口隐藏后，请通过系统托盘图标来显示窗口")

    def check_hotkey_message(self):
        """检查热键消息"""
        if not hasattr(self, 'global_hotkey') or not self.global_hotkey.user32:
            return

        try:
            msg = wintypes.MSG()
            hwnd = int(self.winId())

            # 检查特定窗口的热键消息
            bRet = self.global_hotkey.user32.PeekMessageW(
                ctypes.byref(msg),
                hwnd,  # 指定窗口句柄
                0x0312,  # WM_HOTKEY
                0x0312,  # WM_HOTKEY
                1  # PM_REMOVE
            )

            if bRet:
                print(f"收到热键消息: message=0x{msg.message:04X}, wParam={msg.wParam}, lParam={msg.lParam}")

                if msg.message == 0x0312:  # WM_HOTKEY
                    print(f"热键消息详情: wParam={msg.wParam}, 期望的hotkey_id={self.global_hotkey.hotkey_id}")
                    if msg.wParam == self.global_hotkey.hotkey_id:
                        print("热键ID匹配，触发窗口切换")
                        self.toggle_window_visibility()
                    else:
                        print(f"热键ID不匹配: 收到{msg.wParam}, 期望{self.global_hotkey.hotkey_id}")

            # 也检查所有消息中的热键消息（备选方案）
            bRet2 = self.global_hotkey.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # PM_NOREMOVE，只查看不移除
            if bRet2 and msg.message == 0x0312:
                print(f"在所有消息中发现热键消息: wParam={msg.wParam}")
                if msg.wParam == self.global_hotkey.hotkey_id:
                    # 移除这个消息
                    self.global_hotkey.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1)  # PM_REMOVE
                    print("从所有消息中处理热键")
                    self.toggle_window_visibility()

        except Exception as e:
            print(f"检查热键消息失败: {e}")

    def tray_icon_activated(self, reason):
        """托盘图标激活事件"""
        if reason == QSystemTrayIcon.DoubleClick:
            self.toggle_window_visibility()

    def show_window(self):
        """显示窗口"""
        self.show()
        self.raise_()
        self.activateWindow()

    def toggle_window_visibility(self):
        """切换窗口显示/隐藏状态"""
        print("Alt+S 快捷键被触发")  # 调试信息
        if self.isVisible():
            print("隐藏窗口")
            self.hide()
        else:
            print("显示窗口")
            self.show_window()

    def quit_application(self):
        """退出应用程序"""
        # 清理快捷键
        if hasattr(self, 'toggle_shortcut'):
            self.toggle_shortcut.setEnabled(False)

        # 移除事件过滤器
        if hasattr(self, 'event_filter') and self.event_filter:
            QApplication.instance().removeNativeEventFilter(self.event_filter)
            print("已移除原生事件过滤器")

        # 停止热键检查定时器
        if hasattr(self, 'hotkey_timer'):
            self.hotkey_timer.stop()

        # 注销全局热键
        if hasattr(self, 'global_hotkey') and self.global_hotkey:
            try:
                hwnd = int(self.winId())
                self.global_hotkey.unregister_hotkey(hwnd)
                print("全局热键已注销")
            except Exception as e:
                print(f"注销全局热键失败: {e}")

        self.tray_icon.hide()
        QApplication.quit()

    def hide_to_tray(self):
        """隐藏到托盘"""
        self.save_window_settings()  # 保存窗口设置
        self.hide()
        # 首次隐藏时显示提示
        if not hasattr(self, '_first_hide_shown'):
            self.tray_icon.showMessage(
                "桌面快捷方式管理器",
                "程序已最小化到系统托盘。双击托盘图标或按Alt+S可重新显示。",
                QSystemTrayIcon.Information,
                3000
            )
            self._first_hide_shown = True

    def mousePressEvent(self, event):
        """鼠标按下事件 - 开始拖拽"""
        if event.button() == Qt.LeftButton:
            # 检查是否点击在工具栏区域
            if self.toolbar_widget.geometry().contains(event.pos()):
                self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
                event.accept()
            else:
                super().mousePressEvent(event)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """鼠标移动事件 - 执行拖拽"""
        if event.buttons() == Qt.LeftButton and self.drag_position is not None:
            self.move(event.globalPos() - self.drag_position)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """鼠标释放事件 - 结束拖拽"""
        if event.button() == Qt.LeftButton:
            self.drag_position = None
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def closeEvent(self, event):
        """窗口关闭事件 - 隐藏到托盘而不是退出"""
        if self.tray_icon.isVisible():
            # 保存窗口设置
            self.save_window_settings()
            self.hide()
            event.ignore()  # 忽略关闭事件
            # 首次隐藏时显示提示
            if not hasattr(self, '_first_hide_shown'):
                self.tray_icon.showMessage(
                    "桌面快捷方式管理器",
                    "程序已最小化到系统托盘。双击托盘图标或按Alt+S可重新显示。",
                    QSystemTrayIcon.Information,
                    3000
                )
                self._first_hide_shown = True
        else:
            # 真正退出时清理资源
            self.save_window_settings()  # 保存窗口设置
            if hasattr(self, 'hotkey_timer'):
                self.hotkey_timer.stop()
            if hasattr(self, 'global_hotkey') and self.global_hotkey:
                try:
                    hwnd = int(self.winId())
                    self.global_hotkey.unregister_hotkey(hwnd)
                except Exception as e:
                    print(f"关闭时注销全局热键失败: {e}")
            event.accept()

    def show_settings_menu(self):
        """显示设置菜单"""
        menu = QMenu(self)

        # 设置菜单样式为白色背景
        menu.setStyleSheet("""
            QMenu {
                background-color: white;
                border: 1px solid #ccc;
                border-radius: 4px;
                padding: 2px;
            }
            QMenu::item {
                background-color: transparent;
                padding: 5px 20px;
                color: black;
            }
            QMenu::item:selected {
                background-color: #e6f3ff;
                color: black;
            }
        """)

        section_action = QAction("分区", self)
        section_action.triggered.connect(self.manage_sections)
        menu.addAction(section_action)

        background_action = QAction("背景颜色", self)
        background_action.triggered.connect(self.change_background_color)
        menu.addAction(background_action)

        hotkey_action = QAction("快捷键设置", self)
        hotkey_action.triggered.connect(self.change_hotkey_settings)
        menu.addAction(hotkey_action)

        # 在按钮下方显示菜单
        settings_btn = self.sender()
        menu.exec_(settings_btn.mapToGlobal(settings_btn.rect().bottomLeft()))

    def manage_sections(self):
        """管理分区"""
        try:
            dialog = SectionManagerDialog(self.sections, self)
            if dialog.exec_() == QDialog.Accepted:
                print("分区管理对话框确认，开始处理分区变更...")

                # 保存旧的快捷方式数据
                old_shortcuts = self.shortcuts.copy()
                print(f"当前分区数量: {len(self.sections)}")
                print(f"新分区数量: {len(dialog.sections)}")
                print(f"名称映射: {dialog.section_name_mapping}")

                # 更新分区列表
                old_sections = self.sections.copy()
                self.sections = dialog.sections

                # 重新初始化快捷方式字典，处理名称变更
                # 首先收集所有的文件路径和显示名称信息
                all_file_data = {}  # {file_path: {display_name: str, section: str}}

                for section_name, icon_widgets in old_shortcuts.items():
                    for icon_widget in icon_widgets:
                        try:
                            all_file_data[icon_widget.file_path] = {
                                'display_name': icon_widget.display_name,
                                'section': section_name
                            }
                        except Exception as e:
                            print(f"收集文件数据时出错: {e}")

                new_shortcuts = {}

                for new_section in self.sections:
                    try:
                        new_shortcuts[new_section] = []

                        # 检查是否是重命名的分区
                        if new_section in dialog.section_name_mapping:
                            # 这是一个重命名的分区，获取原始名称
                            original_name = dialog.section_name_mapping[new_section]
                            # 从文件数据中重新创建IconWidget
                            for file_path, file_data in all_file_data.items():
                                if file_data['section'] == original_name:
                                    try:
                                        new_icon_widget = IconWidget(file_path, self.icon_provider, file_data['display_name'])
                                        new_icon_widget.delete_requested.connect(self.remove_shortcut)
                                        new_shortcuts[new_section].append(new_icon_widget)
                                    except Exception as e:
                                        print(f"重新创建IconWidget失败: {e}")
                            print(f"迁移分区数据: '{original_name}' -> '{new_section}', 数据量: {len(new_shortcuts[new_section])}")
                        elif new_section in old_sections:
                            # 分区名称没有变更，重新创建IconWidget
                            for file_path, file_data in all_file_data.items():
                                if file_data['section'] == new_section:
                                    try:
                                        new_icon_widget = IconWidget(file_path, self.icon_provider, file_data['display_name'])
                                        new_icon_widget.delete_requested.connect(self.remove_shortcut)
                                        new_shortcuts[new_section].append(new_icon_widget)
                                    except Exception as e:
                                        print(f"重新创建IconWidget失败: {e}")
                            print(f"保持分区: '{new_section}', 数据量: {len(new_shortcuts[new_section])}")
                        else:
                            # 新增的分区
                            print(f"新增分区: '{new_section}'")
                    except Exception as e:
                        print(f"处理分区 '{new_section}' 时出错: {e}")
                        new_shortcuts[new_section] = []

                # 检查是否有分区被删除
                for old_section in old_sections:
                    if old_section not in self.sections:
                        # 检查是否是被重命名的分区
                        is_renamed = False
                        for new_name, old_name in dialog.section_name_mapping.items():
                            if old_name == old_section:
                                is_renamed = True
                                break

                        if not is_renamed:
                            print(f"删除分区: '{old_section}', 数据量: {len(old_shortcuts.get(old_section, []))}")

                # 应用新的快捷方式字典
                self.shortcuts = new_shortcuts
                print("分区数据迁移完成")

                # 更新界面显示
                print("开始更新界面显示...")
                self.update_sections_display()
                print("界面显示更新完成")

                # 保存配置
                print("开始保存配置...")
                self.save_shortcuts()
                print("配置保存完成")

        except Exception as e:
            print(f"分区管理过程中发生错误: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "错误", f"分区管理失败: {str(e)}")

    def change_background_color(self):
        """更改背景颜色"""
        try:
            dialog = BackgroundColorDialog(self.background_color, self.section_title_color, self.section_border_color, self)
            if dialog.exec_() == QDialog.Accepted:
                self.background_color = dialog.selected_bg_color
                self.section_title_color = dialog.selected_title_color
                self.section_border_color = dialog.selected_border_color
                self.apply_background_color()
                self.save_window_settings()  # 保存背景颜色设置
                print(f"背景颜色已更改为: {self.background_color}")
                print(f"分区标题颜色已更改为: {self.section_title_color}")
                print(f"分区边框颜色已更改为: {self.section_border_color}")
        except Exception as e:
            print(f"更改背景颜色时发生错误: {e}")
            QMessageBox.warning(self, "错误", f"更改背景颜色失败: {str(e)}")

    def change_hotkey_settings(self):
        """更改快捷键设置"""
        try:
            dialog = HotkeySettingsDialog(self.hotkey_combination, self)
            if dialog.exec_() == QDialog.Accepted:
                old_hotkey = self.hotkey_combination
                self.hotkey_combination = dialog.selected_hotkey

                # 重新设置快捷键
                self.setup_shortcuts()
                self.save_window_settings()  # 保存快捷键设置

                print(f"快捷键已从 {old_hotkey} 更改为: {self.hotkey_combination}")
                QMessageBox.information(self, "成功", f"快捷键已更改为: {self.hotkey_combination}")
        except Exception as e:
            print(f"更改快捷键时发生错误: {e}")
            QMessageBox.warning(self, "错误", f"更改快捷键失败: {str(e)}")

    def apply_background_color(self, update_sections=True):
        """应用背景颜色"""
        # 更新主窗口样式
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {self.background_color};
                border-radius: 5px;
                border: 2px solid #ccc;
            }}
        """)

        # 更新中央部件样式
        central_widget = self.centralWidget()
        if central_widget:
            central_widget.setStyleSheet(f"""
                QWidget {{
                    background-color: {self.background_color};
                    border-radius: 5px;
                }}
            """)

        # 只有在需要时才更新分区标题颜色（避免在初始化时清空分区）
        if update_sections and hasattr(self, 'sections') and self.sections:
            self.update_section_title_colors()

    def update_section_title_colors(self):
        """更新所有分区标题的颜色和边框颜色，不重新创建分区"""
        try:
            # 遍历所有分区框架，找到标题标签并更新颜色
            for i in range(self.sections_layout.count()):
                item = self.sections_layout.itemAt(i)
                if item and item.widget():
                    section_frame = item.widget()
                    if hasattr(section_frame, 'section_name'):
                        # 更新分区框架的边框颜色
                        if hasattr(section_frame, 'set_border_color'):
                            section_frame.set_border_color(self.section_border_color)
                        section_frame.setStyleSheet(f"""
                            QFrame {{
                                border: 1px solid {self.section_border_color};
                                border-radius: 10px;
                                background-color: transparent;
                                margin: 2px;
                            }}
                        """)

                        # 查找分区框架中的标题标签和分隔线
                        layout = section_frame.layout()
                        if layout and layout.count() > 0:
                            # 更新标题标签
                            title_widget = layout.itemAt(0).widget()
                            if isinstance(title_widget, QLabel):
                                title_widget.setStyleSheet(f"""
                                    QLabel {{
                                        font-size: 12px;
                                        font-weight: bold;
                                        color: #333;
                                        background-color: {self.section_title_color};
                                        border: none;
                                        padding: 4px 10px;
                                        margin: 0px;
                                        border-top-left-radius: 10px;
                                        border-top-right-radius: 10px;
                                        border-bottom-left-radius: 0px;
                                        border-bottom-right-radius: 0px;
                                    }}
                                """)

                            # 更新分隔线（通常是第二个元素）
                            if layout.count() > 1:
                                separator_widget = layout.itemAt(1).widget()
                                if isinstance(separator_widget, QFrame):
                                    separator_widget.setStyleSheet(f"""
                                        QFrame {{
                                            color: {self.section_border_color};
                                            background-color: {self.section_border_color};
                                            border: none;
                                            max-height: 1px;
                                            margin: 0px;
                                        }}
                                    """)
        except Exception as e:
            print(f"更新分区标题颜色时出错: {e}")

    def update_sections_display(self):
        """更新分区显示"""
        # 清除现有的分区显示
        for i in reversed(range(self.sections_layout.count())):
            child = self.sections_layout.itemAt(i).widget()
            if child:
                child.setParent(None)

        # 为每个分区创建显示区域
        for section_name in self.sections:
            if section_name not in self.shortcuts:
                self.shortcuts[section_name] = []

            section_frame = self.create_section_frame(section_name)
            self.sections_layout.addWidget(section_frame)

    def create_section_frame(self, section_name):
        """创建分区框架"""
        frame = SectionFrame(section_name)
        frame.set_border_color(self.section_border_color)  # 设置边框颜色
        frame.setStyleSheet(f"""
            QFrame {{
                border: 1px solid {self.section_border_color};
                border-radius: 10px;
                background-color: transparent;
                margin: 2px;
            }}
        """)

        # 连接拖拽信号
        frame.files_dropped.connect(self.on_files_dropped_to_section)
        frame.icon_dropped.connect(self.on_icon_dropped_to_section)

        # 设置大小策略，让分区根据内容自适应高度
        frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 5)  # 上边距设为0，去掉空白间距
        layout.setSpacing(0)

        # 分区标题标签（带浅色背景和圆角）
        title_label = QLabel(section_name)
        title_label.setStyleSheet(f"""
            QLabel {{
                font-size: 12px;
                font-weight: bold;
                color: #333;
                background-color: {self.section_title_color};
                border: none;
                padding: 4px 10px;
                margin: 0px;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
            }}
        """)
        title_label.setAlignment(Qt.AlignLeft)

        # 分隔线（无左右边距）
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFrameShadow(QFrame.Sunken)
        separator.setStyleSheet(f"""
            QFrame {{
                color: {self.section_border_color};
                background-color: {self.section_border_color};
                border: none;
                max-height: 1px;
                margin: 0px;
            }}
        """)

        layout.addWidget(title_label)
        layout.addWidget(separator)

        # 图标容器（透明背景）
        icons_widget = QWidget()
        icons_widget.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border: none;
            }
        """)
        icons_layout = QGridLayout(icons_widget)
        icons_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        icons_layout.setSpacing(5)
        icons_layout.setContentsMargins(10, 5, 10, 5)  # 恢复左右边距

        # 设置大小策略，让图标容器根据内容自适应
        icons_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        # 设置最小高度，确保即使没有图标也有一行的空间
        icons_widget.setMinimumHeight(80)

        # 添加现有的图标
        self.arrange_section_icons(section_name, icons_layout)

        layout.addWidget(icons_widget)

        # 保存引用以便后续更新
        frame.section_name = section_name
        frame.icons_layout = icons_layout
        frame.icons_widget = icons_widget

        return frame

    def arrange_section_icons(self, section_name, icons_layout):
        """排列指定分区的图标"""
        if section_name not in self.shortcuts:
            return

        # 清除现有布局
        for i in reversed(range(icons_layout.count())):
            child = icons_layout.itemAt(i).widget()
            if child:
                child.setParent(None)

        # 计算每行图标数量
        icons_per_row = self.calculate_icons_per_row()

        # 重新排列图标
        for index, icon_widget in enumerate(self.shortcuts[section_name]):
            row = index // icons_per_row
            col = index % icons_per_row
            icons_layout.addWidget(icon_widget, row, col)

    def reorder_icons(self, dragged_id, target_id):
        """重新排序图标"""
        try:
            # 找到拖拽的图标和目标图标
            dragged_widget = None
            target_widget = None
            dragged_section = None
            target_section = None

            # 在所有分区中查找图标
            for section_name, icon_widgets in self.shortcuts.items():
                for widget in icon_widgets:
                    if id(widget) == dragged_id:
                        dragged_widget = widget
                        dragged_section = section_name
                    if id(widget) == target_id:
                        target_widget = widget
                        target_section = section_name

            if not dragged_widget or not target_widget:
                print("未找到拖拽或目标图标")
                return

            # 如果是同一个图标，不处理
            if dragged_widget == target_widget:
                return

            # 如果是不同分区，移动到目标分区
            if dragged_section != target_section:
                # 从原分区移除
                self.shortcuts[dragged_section].remove(dragged_widget)
                # 添加到目标分区
                target_index = self.shortcuts[target_section].index(target_widget)
                self.shortcuts[target_section].insert(target_index, dragged_widget)
                print(f"图标从 '{dragged_section}' 移动到 '{target_section}'")
            else:
                # 同一分区内重排序
                icon_list = self.shortcuts[dragged_section]
                dragged_index = icon_list.index(dragged_widget)
                target_index = icon_list.index(target_widget)

                # 移除拖拽的图标
                icon_list.pop(dragged_index)

                # 调整目标索引（如果拖拽图标在目标图标前面）
                if dragged_index < target_index:
                    target_index -= 1

                # 插入到目标位置
                icon_list.insert(target_index, dragged_widget)
                print(f"在 '{dragged_section}' 分区内重排序")

            # 更新界面显示
            if dragged_section == target_section:
                self.update_section_icons(dragged_section)
            else:
                self.update_section_icons(dragged_section)
                self.update_section_icons(target_section)

            # 保存配置
            self.save_shortcuts()

        except Exception as e:
            print(f"重排序图标时出错: {e}")
            import traceback
            traceback.print_exc()

    def on_files_dropped_to_section(self, files, section_name):
        """处理文件拖拽到指定分区"""
        added_count = 0
        for file_path in files:
            if self.add_shortcut(file_path, section_name):
                added_count += 1

        if added_count > 0:
            self.save_shortcuts()
            self.statusBar().showMessage(f"已添加 {added_count} 个快捷方式到 '{section_name}' 分区")
        else:
            self.statusBar().showMessage("没有添加新的快捷方式")

    def on_icon_dropped_to_section(self, dragged_id_str, target_section_name):
        """处理图标拖拽到指定分区"""
        print(f"on_icon_dropped_to_section 被调用: ID={dragged_id_str}, 目标分区={target_section_name}")
        try:
            # 转换ID为整数
            dragged_id = int(dragged_id_str)

            # 找到拖拽的图标
            dragged_widget = None
            source_section = None

            # 在所有分区中查找图标
            for section_name, icon_widgets in self.shortcuts.items():
                for widget in icon_widgets:
                    if id(widget) == dragged_id:
                        dragged_widget = widget
                        source_section = section_name
                        break
                if dragged_widget:
                    break

            if not dragged_widget:
                print("未找到拖拽的图标")
                return

            # 如果是同一个分区，不处理
            if source_section == target_section_name:
                print("拖拽到同一分区，不处理")
                return

            # 从原分区移除
            self.shortcuts[source_section].remove(dragged_widget)
            # 添加到目标分区的末尾
            self.shortcuts[target_section_name].append(dragged_widget)

            print(f"图标从 '{source_section}' 移动到 '{target_section_name}'")

            # 更新界面显示
            self.update_section_icons(source_section)
            self.update_section_icons(target_section_name)

            # 保存配置
            self.save_shortcuts()

            self.statusBar().showMessage(f"图标已移动到 '{target_section_name}' 分区")

        except Exception as e:
            print(f"处理图标拖拽到分区时出错: {e}")
            import traceback
            traceback.print_exc()

    def dragEnterEvent(self, event: QDragEnterEvent):
        """拖拽进入事件"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.statusBar().showMessage("松开鼠标添加快捷方式...")

    def dragLeaveEvent(self, event):
        """拖拽离开事件"""
        self.statusBar().showMessage("就绪 - 拖拽文件到窗口添加快捷方式")

    def dropEvent(self, event: QDropEvent):
        """拖拽放下事件 - 只处理拖拽到空白区域的情况"""
        # 检查是否拖拽到了分区框架上
        widget_at_pos = self.childAt(event.pos())
        if widget_at_pos and isinstance(widget_at_pos.parent(), SectionFrame):
            # 如果拖拽到了分区框架，让分区框架处理
            return

        files = []
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if os.path.exists(file_path):
                files.append(file_path)

        if files:
            # 拖拽到空白区域，添加到默认分区
            self.on_files_dropped_to_section(files, "默认")

        event.acceptProposedAction()

    def resizeEvent(self, event):
        """窗口大小改变时重新排列图标"""
        super().resizeEvent(event)
        if hasattr(self, 'shortcuts') and any(self.shortcuts.values()):
            # 延迟执行重新排列，避免频繁调用
            from PyQt5.QtCore import QTimer
            if not hasattr(self, '_resize_timer'):
                self._resize_timer = QTimer()
                self._resize_timer.setSingleShot(True)
                self._resize_timer.timeout.connect(self.rearrange_icons)
            self._resize_timer.start(100)  # 100ms延迟

    def add_shortcuts(self, file_paths):
        """添加多个快捷方式"""
        added_count = 0
        for file_path in file_paths:
            if self.add_shortcut(file_path):
                added_count += 1

        if added_count > 0:
            self.save_shortcuts()
            self.statusBar().showMessage(f"已添加 {added_count} 个快捷方式")
        else:
            self.statusBar().showMessage("没有添加新的快捷方式")

    def add_shortcut(self, file_path, section_name="默认", display_name=None):
        """添加单个快捷方式到指定分区"""
        # 检查是否已存在
        for section_shortcuts in self.shortcuts.values():
            for icon_widget in section_shortcuts:
                if icon_widget.file_path == file_path:
                    QMessageBox.information(self, "提示", "该快捷方式已存在")
                    return False

        # 确保分区存在
        if section_name not in self.shortcuts:
            self.shortcuts[section_name] = []

        # 创建图标组件
        icon_widget = IconWidget(file_path, self.icon_provider, display_name)
        icon_widget.delete_requested.connect(self.remove_shortcut)

        self.shortcuts[section_name].append(icon_widget)

        # 更新对应分区的显示
        self.update_section_icons(section_name)

        return True

    def update_section_icons(self, section_name):
        """更新指定分区的图标显示"""
        # 找到对应的分区框架
        for i in range(self.sections_layout.count()):
            frame = self.sections_layout.itemAt(i).widget()
            if hasattr(frame, 'section_name') and frame.section_name == section_name:
                self.arrange_section_icons(section_name, frame.icons_layout)
                break

    def remove_shortcut(self, icon_widget):
        """删除快捷方式"""
        # 找到图标所在的分区
        section_name = None
        for section, shortcuts in self.shortcuts.items():
            if icon_widget in shortcuts:
                shortcuts.remove(icon_widget)
                section_name = section
                break

        if section_name:
            icon_widget.setParent(None)
            icon_widget.deleteLater()

            # 更新对应分区的显示
            self.update_section_icons(section_name)

            self.save_shortcuts()
            self.statusBar().showMessage("快捷方式已删除")

    def calculate_icons_per_row(self):
        """根据窗口宽度计算每行可显示的图标数量"""
        # 获取滚动区域的宽度
        scroll_width = self.scroll_area.width()
        # 减去边距和滚动条宽度
        available_width = scroll_width - 40  # 左右边距各10px，滚动条预留20px
        # 每个图标的宽度（包括间距）
        icon_width_with_spacing = 60 + 5  # 图标宽度60px + 间距5px
        # 计算每行可显示的图标数量，最少1个
        icons_per_row = max(1, available_width // icon_width_with_spacing)
        return icons_per_row

    def rearrange_icons(self):
        """重新排列所有分区的图标"""
        for section_name in self.sections:
            self.update_section_icons(section_name)
    
    def save_shortcuts(self):
        """保存快捷方式配置"""
        try:
            config_data = {
                'sections': self.sections,
                'shortcuts': {}
            }

            for section_name, shortcuts in self.shortcuts.items():
                config_data['shortcuts'][section_name] = []
                for icon_widget in shortcuts:
                    config_data['shortcuts'][section_name].append({
                        'original_name': icon_widget.original_file_name,
                        'display_name': icon_widget.display_name,
                        'path': icon_widget.file_path
                    })

            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            QMessageBox.warning(self, "保存失败", f"保存配置失败: {str(e)}")
    
    def load_shortcuts(self):
        """加载保存的快捷方式"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)

                # 兼容旧格式
                if isinstance(config_data, list):
                    # 旧格式：直接是快捷方式列表
                    loaded_count = 0
                    for item in config_data:
                        if os.path.exists(item['path']):
                            if self.add_shortcut(item['path'], "默认"):
                                loaded_count += 1

                    if loaded_count > 0:
                        self.statusBar().showMessage(f"已加载 {loaded_count} 个快捷方式")
                else:
                    # 新格式：包含分区信息
                    if 'sections' in config_data:
                        self.sections = config_data['sections']
                        # 先创建分区框架，使用默认的分区标题颜色
                        self.update_sections_display()

                    if 'shortcuts' in config_data:
                        loaded_count = 0
                        for section_name, shortcuts in config_data['shortcuts'].items():
                            for item in shortcuts:
                                if os.path.exists(item['path']):
                                    # 获取显示名称，兼容旧格式
                                    display_name = item.get('display_name')
                                    if not display_name:
                                        # 兼容旧格式，使用name字段
                                        display_name = item.get('name')

                                    if self.add_shortcut(item['path'], section_name, display_name):
                                        loaded_count += 1

                        if loaded_count > 0:
                            self.statusBar().showMessage(f"已加载 {loaded_count} 个快捷方式")

                    # 界面显示将在load_window_settings()中更新，以确保分区标题颜色正确加载

        except Exception as e:
            QMessageBox.warning(self, "加载失败", f"加载配置失败: {str(e)}")

    def save_window_settings(self):
        """保存窗口设置"""
        try:
            window_config = {
                'geometry': {
                    'x': self.x(),
                    'y': self.y(),
                    'width': self.width(),
                    'height': self.height()
                },
                'background_color': self.background_color,
                'section_title_color': self.section_title_color,
                'section_border_color': self.section_border_color,
                'hotkey_combination': self.hotkey_combination
            }

            window_config_file = "window_config.json"
            with open(window_config_file, 'w', encoding='utf-8') as f:
                json.dump(window_config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存窗口设置失败: {e}")

    def load_window_settings(self):
        """加载窗口设置"""
        try:
            window_config_file = "window_config.json"
            if os.path.exists(window_config_file):
                with open(window_config_file, 'r', encoding='utf-8') as f:
                    window_config = json.load(f)

                if 'geometry' in window_config:
                    geo = window_config['geometry']
                    self.setGeometry(geo['x'], geo['y'], geo['width'], geo['height'])
                    print(f"已恢复窗口位置和大小: {geo['x']}, {geo['y']}, {geo['width']}x{geo['height']}")

                # 加载背景颜色设置
                if 'background_color' in window_config:
                    self.background_color = window_config['background_color']
                    print(f"已恢复背景颜色: {self.background_color}")

                # 加载分区标题颜色设置
                if 'section_title_color' in window_config:
                    self.section_title_color = window_config['section_title_color']
                    print(f"已恢复分区标题颜色: {self.section_title_color}")

                # 加载分区边框颜色设置
                if 'section_border_color' in window_config:
                    self.section_border_color = window_config['section_border_color']
                    print(f"已恢复分区边框颜色: {self.section_border_color}")

                # 加载快捷键设置
                if 'hotkey_combination' in window_config:
                    self.hotkey_combination = window_config['hotkey_combination']
                    print(f"已恢复快捷键设置: {self.hotkey_combination}")

                # 应用颜色设置并更新分区标题颜色
                self.apply_background_color(update_sections=True)
            else:
                # 如果没有配置文件，应用默认颜色设置
                self.apply_background_color(update_sections=False)
        except Exception as e:
            print(f"加载窗口设置失败: {e}")

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # 使用现代风格
    
    window = DesktopShortcutsApp()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
