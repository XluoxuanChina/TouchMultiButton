from PyQt5.QtWidgets import QPushButton
from PyQt5.QtCore import Qt, pyqtSignal, QPoint, QTimer
import sys
import ctypes
from ctypes import wintypes
from PyQt5.QtGui import QColor

class DraggableButton(QPushButton):
    # 自定义信号：当位置改变时触发，携带配置字典
    positionChanged = pyqtSignal(dict)
    # 自定义信号：当按钮被点击时触发，传递按钮ID
    clicked = pyqtSignal(str)
    # 自定义信号：当按钮被长按时触发（按下），传递快捷键
    longPressStart = pyqtSignal(str)
    # 自定义信号：当按钮被长按释放时触发，传递快捷键
    longPressEnd = pyqtSignal(str)

    def __init__(self, config, parent=None):
        super().__init__(config['label'], parent)  # 初始化父类并设置按钮文字
        self.config = config  # 保存配置信息
        self.m_drag = False  # 拖拽状态标志
        self.drag_start_pos = QPoint()  # 记录拖拽起始位置
        self.m_pressing = False  # 按下状态
        self.long_press_triggered = False  # 长按是否已触发
        self.setup_style()  # 初始化样式

        # 禁用右键菜单
        self.setContextMenuPolicy(Qt.NoContextMenu)

        # 长按检测定时器 (长按300ms后触发)
        self.long_press_timer = QTimer(self)
        self.long_press_timer.setSingleShot(True)
        self.long_press_timer.timeout.connect(self._on_long_press)

        # 长按配置
        self.long_press_delay = config.get('longPressDelay', 100)  # 长按延迟(毫秒)
        self._shortcut = config.get('shortcut', '')

        if sys.platform == "win32":
            self.setup_win32_properties()
        else:
            print("Not Windows Platform")

    def setup_win32_properties(self):
        """Windows系统窗口特性设置"""
        # 获取窗口句柄并转换为ctypes兼容格式
        hwnd = int(self.winId())

        # 设置API参数类型声明
        ctypes.windll.user32.GetWindowLongW.argtypes = [
            wintypes.HWND,
            ctypes.c_int
        ]
        ctypes.windll.user32.GetWindowLongW.restype = wintypes.LONG

        # 获取当前扩展样式
        ex_style = ctypes.windll.user32.GetWindowLongW(
            hwnd,
            -20  # GWL_EXSTYLE
        )

        # 设置新样式: WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW
        # WS_EX_NOACTIVATE (0x08000000): 窗口不接受激活
        # WS_EX_TOPMOST (0x00000008): 窗口置于最顶层
        # WS_EX_TOOLWINDOW (0x00000080): 工具窗口，不显示在任务栏
        # WS_EX_LAYERED (0x00080000): 分层窗口，支持透明度
        new_ex_style = ex_style | 0x08000000 | 0x00000008 | 0x00000080 | 0x00080000

        ctypes.windll.user32.SetWindowLongW(
            hwnd,
            -20,  # GWL_EXSTYLE
            new_ex_style
        )

        # 强制设置窗口为最顶层
        self._force_topmost()

        # 定时器周期性重新设置窗口层级，确保在全屏游戏切换时保持最顶层
        self._topmost_timer = QTimer(self)
        self._topmost_timer.timeout.connect(self._force_topmost)
        self._topmost_timer.start(500)  # 每500ms重新设置一次

    def _force_topmost(self):
        """强制将窗口置于最顶层"""
        try:
            hwnd = int(self.winId())
            # 使用 SetWindowPos 强制将窗口置于最顶层
            # HWND_TOPMOST (-1): 将窗口置于所有非顶层窗口之上
            # SWP_NOACTIVATE (0x0010): 不激活窗口
            # SWP_NOMOVE (0x0002): 保持当前位置
            # SWP_NOSIZE (0x0001): 保持当前大小
            # SWP_SHOWWINDOW (0x0040): 显示窗口
            ctypes.windll.user32.SetWindowPos(
                hwnd,
                -1,  # HWND_TOPMOST
                0, 0, 0, 0,
                0x0001 | 0x0002 | 0x0010 | 0x0040
            )
        except Exception:
            pass


    def mousePressEvent(self, event):
        """鼠标按下事件处理"""
        self.setFocusPolicy(Qt.NoFocus)  # 禁止按钮获取焦点
        self.drag_start_global = event.globalPos()  # 全局坐标记录
        self.drag_start_pos = event.pos()  # 记录点击位置（相对于组件）
        if event.button() == Qt.LeftButton:
            self.m_drag = True  # 标记开始拖拽
            self.m_pressing = True  # 标记按下状态
            self.long_press_triggered = False  # 重置长按触发状态
            # 计算鼠标全局位置与组件位置的偏移量
            self.drag_offset = event.globalPos() - self.pos()
            # 启动长按检测定时器
            self.long_press_timer.start(self.long_press_delay)
        super().mousePressEvent(event)  # 调用父类处理

    def mouseMoveEvent(self, event):
        """鼠标移动事件处理"""
        self.setFocusPolicy(Qt.NoFocus)  # 禁止按钮获取焦点
        if self.m_drag and (self.config['position_lock'] == False):  # 锁定状态检查（当锁定时拒绝更新位置）
            # 计算新的位置（全局坐标减去偏移量）
            new_pos = event.globalPos() - self.drag_offset
            # 应用位置限制（防止移出屏幕）
            new_pos = self._clamp_position(new_pos)
            self.move(new_pos)  # 移动组件到新位置
            # 更新配置中的位置信息（使用列表格式存储x,y）
            self.config['position'] = [new_pos.x(), new_pos.y()]
            self.positionChanged.emit(self.config)  # 发射位置改变信号
        super().mouseMoveEvent(event)  # 调用父类处理

    def _clamp_position(self, pos):
        """限制按钮位置在屏幕范围内"""
        screen_rect = self.screen().availableGeometry()  # 获取屏幕可用区域
        return QPoint(
            # 限制X坐标在0到（屏幕宽度 - 按钮宽度）之间
            max(0, min(pos.x(), screen_rect.width() - self.width())),
            # 限制Y坐标在0到（屏幕高度 - 按钮高度）之间
            max(0, min(pos.y(), screen_rect.height() - self.height()))
        )

    def mouseReleaseEvent(self, event):
        """鼠标释放事件处理"""
        self.setFocusPolicy(Qt.NoFocus)  # 禁止按钮获取焦点

        # 停止长按检测定时器
        self.long_press_timer.stop()

        # 如果触发了长按，发送长按结束信号
        if self.long_press_triggered:
            self.longPressEnd.emit(self._shortcut)
        # 如果未触发长按且移动距离小，视为点击事件
        elif (event.globalPos() - self.drag_start_global).manhattanLength() < 2:
            self.clicked.emit(self.config['id'])  # 发射点击信号并传递ID

        self.m_drag = False  # 重置拖拽状态
        self.m_pressing = False  # 重置按下状态
        self.long_press_triggered = False  # 重置长按触发状态
        super().mouseReleaseEvent(event)

    def _on_long_press(self):
        """长按触发 - 按下按键"""
        if self.m_pressing:
            self.long_press_triggered = True
            self.longPressStart.emit(self._shortcut)  # 发射长按开始信号

    def contextMenuEvent(self, event):
        """禁用右键菜单"""
        event.accept()

    def update_style(self):
        """更新按钮样式（根据配置中的透明度）"""
        # 从配置获取颜色
        qcolor = QColor(self.config['color'])
        r = qcolor.red()
        g = qcolor.green()
        b = qcolor.blue()
        qcolor = QColor(self.config['textColor'])
        tr = qcolor.red()
        tg = qcolor.green()
        tb = qcolor.blue()
        qcolor = QColor(self.config['borderColor'])
        br = qcolor.red()
        bg = qcolor.green()
        bb = qcolor.blue()
        
        # 获取字体，确保向后兼容性
        font_family = self.config.get('fontFamily', '微软雅黑')
        # 如果字体为空，使用默认字体
        if not font_family or not font_family.strip():
            font_family = '微软雅黑'

        self.setFocusPolicy(Qt.NoFocus)  # 禁止按钮获取焦点
        self.setStyleSheet(f"""
            background-color: rgba({r}, {g}, {b}, {int(self.config['opacity'] * 255)});
            color: rgb({tr}, {tg}, {tb});
            border-radius: 10px;        /* 圆角半径 */
            font-family: "{font_family}";
            font-size: {self.config['fontSize']}px;            /* 字体大小 */
            border: 2px solid rgba({br}, {bg}, {bb}, {int(self.config['opacity'] * 255)}); /* 边框 */
        """)

    def setup_style(self):
        # 关键窗口标志组合
        self.setWindowFlags(
            Qt.FramelessWindowHint |  # 无边框
            Qt.WindowStaysOnTopHint |  # 置顶
            #Qt.Tool |  # 隐藏任务栏入口
            Qt.WindowDoesNotAcceptFocus  # 不接受焦点
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)  # 显示不激活
        self.setFocusPolicy(Qt.NoFocus)
        self.setGeometry(*self.config['position'], *self.config['size'])
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.update_style()
        self.show()

