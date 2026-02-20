import sys, os
import json
import ctypes
from ctypes import wintypes
import shutil
import copy
import time
from PyQt5.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QAction
from PyQt5.QtGui import QIcon, QColor
from PyQt5.QtCore import QTimer
from button import DraggableButton
from settings_window import SettingsDialog, THEMES

# ============ pynput 键盘模拟 ============
try:
    from pynput.keyboard import Key, Controller as KeyboardController
    _pynput_keyboard = KeyboardController()
    _pynput_available = True
except ImportError:
    print("[警告] pynput 库未安装")
    _pynput_available = False
except Exception as e:
    print(f"[警告] pynput 初始化失败: {e}")
    _pynput_available = False

# 按键名称到 pynput Key 的映射
KEY_TO_PYNPUT = {
    # 字母
    'a': 'a', 'b': 'b', 'c': 'c', 'd': 'd', 'e': 'e',
    'f': 'f', 'g': 'g', 'h': 'h', 'i': 'i', 'j': 'j',
    'k': 'k', 'l': 'l', 'm': 'm', 'n': 'n', 'o': 'o',
    'p': 'p', 'q': 'q', 'r': 'r', 's': 's', 't': 't',
    'u': 'u', 'v': 'v', 'w': 'w', 'x': 'x', 'y': 'y',
    'z': 'z',
    # 数字
    '0': '0', '1': '1', '2': '2', '3': '3', '4': '4',
    '5': '5', '6': '6', '7': '7', '8': '8', '9': '9',
    # 功能键
    'f1': Key.f1, 'f2': Key.f2, 'f3': Key.f3, 'f4': Key.f4,
    'f5': Key.f5, 'f6': Key.f6, 'f7': Key.f7, 'f8': Key.f8,
    'f9': Key.f9, 'f10': Key.f10, 'f11': Key.f11, 'f12': Key.f12,
    # 符号
    '-': '-', '=': '=', '[': '[', ']': ']', '\\': '\\',
    ';': ';', "'": "'", ',': ',', '.': '.', '/': '/',
    '`': '`',
    # 控制键
    'space': Key.space, 'enter': Key.enter, 'tab': Key.tab, 'esc': Key.esc, 'escape': Key.esc,
    'backspace': Key.backspace, 'delete': Key.delete,
    'up': Key.up, 'down': Key.down, 'left': Key.left, 'right': Key.right,
    'home': Key.home, 'end': Key.end, 'pageup': Key.page_up, 'pagedown': Key.page_down,
    'insert': Key.insert, 'caps_lock': Key.caps_lock,
    # 修饰键
    'shift': Key.shift, 'lshift': Key.shift, 'rshift': Key.shift_r,
    'ctrl': Key.ctrl, 'lctrl': Key.ctrl, 'rctrl': Key.ctrl_r,
    'alt': Key.alt, 'lalt': Key.alt, 'ralt': Key.alt_r,
    'meta': Key.cmd, 'win': Key.cmd, 'lwin': Key.cmd, 'rwin': Key.cmd_r,
}


def _get_pynput_key(key_name):
    """将按键名称转换为 pynput Key 对象"""
    key_lower = key_name.lower().strip()
    return KEY_TO_PYNPUT.get(key_lower)


def _parse_keys(keys):
    """解析按键列表，返回 pynput Key 对象列表"""
    pynput_keys = []
    for key in keys:
        pynput_key = _get_pynput_key(key)
        if pynput_key is None:
            print(f"[警告] 未知按键: {key}")
            continue
        pynput_keys.append(pynput_key)
    return pynput_keys


def press_key_combination(keys):
    """按下组合键（保持按下状态）"""
    if not _pynput_available:
        return
    pynput_keys = _parse_keys(keys)
    if not pynput_keys:
        return
    for key in pynput_keys:
        try:
            _pynput_keyboard.press(key)
            time.sleep(0.01)
        except Exception as e:
            print(f"[警告] 按键按下失败: {key}, {e}")


def release_key_combination(keys):
    """释放组合键"""
    if not _pynput_available:
        return
    pynput_keys = _parse_keys(keys)
    if not pynput_keys:
        return
    # 逆序释放所有键
    for key in reversed(pynput_keys):
        try:
            _pynput_keyboard.release(key)
            time.sleep(0.01)
        except Exception as e:
            print(f"[警告] 按键释放失败: {key}, {e}")


def send_key_combination(keys):
    """发送组合键（按下后立即释放）- 使用 pynput"""
    if not _pynput_available:
        print("[错误] pynput 库不可用，请确保已安装")
        return
    pynput_keys = _parse_keys(keys)
    if not pynput_keys:
        return

    # 按下所有键
    for key in pynput_keys:
        try:
            _pynput_keyboard.press(key)
            time.sleep(0.01)
        except Exception as e:
            print(f"[警告] 按键按下失败: {key}, {e}")

    time.sleep(0.05)

    # 逆序释放所有键
    for key in reversed(pynput_keys):
        try:
            _pynput_keyboard.release(key)
            time.sleep(0.01)
        except Exception as e:
            print(f"[警告] 按键释放失败: {key}, {e}")


def send_key(vk_code, is_unicode=False):
    """兼容旧接口，使用 pynput 发送按键"""
    # 将虚拟键码转换为按键名
    VK_TO_KEY = {v: k for k, v in {
        'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45, 'f': 0x46,
        'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A, 'k': 0x4B, 'l': 0x4C,
        'm': 0x4D, 'n': 0x4E, 'o': 0x4F, 'p': 0x50, 'q': 0x51, 'r': 0x52,
        's': 0x53, 't': 0x54, 'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58,
        'y': 0x59, 'z': 0x5A,
        '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
        '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
        'space': 0x20, 'enter': 0x0D, 'tab': 0x09, 'esc': 0x1B,
    }.items()}

    key = VK_TO_KEY.get(vk_code)
    if key:
        pynput_key = _get_pynput_key(key)
        if pynput_key:
            try:
                _pynput_keyboard.press(pynput_key)
                time.sleep(0.05)
                _pynput_keyboard.release(pynput_key)
            except Exception as e:
                print(f"[警告] 按键发送失败: {key}, {e}")

class TouchButtonApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        if getattr(sys, 'frozen', False):
            self.base_dir = os.path.dirname(sys.executable)
        else:
            self.base_dir = os.path.dirname(os.path.abspath(__file__))

        self.config_dir = os.path.join(self.base_dir, 'config')
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)

        old_config_path = os.path.join(self.base_dir, 'config.json')
        if os.path.exists(old_config_path):
            if not os.listdir(self.config_dir):
                shutil.move(old_config_path, os.path.join(self.config_dir, 'default.json'))
            else:
                shutil.move(old_config_path, os.path.join(self.config_dir, 'old_config_backup.json'))

        self.prefs_file = os.path.join(self.base_dir, 'preferences.json')

        # 应用全局样式表 (美化托盘菜单)
        self.apply_global_styles()

        self.current_config_file = self.get_last_config_file()
        self.buttons = []

        self.load_config()
        self.tray = self.create_tray_icon()

    def apply_global_styles(self):
        # 从配置文件读取主题设置
        thm_name = "深色 (Dark)"
        if os.path.exists(self.prefs_file):
            try:
                with open(self.prefs_file, 'r', encoding='utf-8') as f:
                    prefs = json.load(f)
                    saved_theme = prefs.get('ui_theme', '')
                    if saved_theme in THEMES:
                        thm_name = saved_theme
            except:
                pass
        thm = THEMES[thm_name]

        # 增加 font-size 到 16px，增加 padding-right 改善对齐
        css = f"""
            /* 全局菜单样式 (影响托盘菜单) */
            QMenu {{
                background-color: {thm.bg_main};
                border: 1px solid {thm.border};
                border-radius: 10px;
                padding: 8px;
                color: {thm.text_main};
                font-family: "Microsoft YaHei UI";
                font-size: 16px; /* 字体加大 */
            }}

            /* 菜单项 */
            QMenu::item {{
                background-color: transparent;
                padding: 10px 30px;             /* 增加水平内边距，解决对齐拥挤问题 */
                border-radius: 6px;
                margin: 2px 4px;
            }}

            /* 鼠标悬停/选中状态 */
            QMenu::item:selected {{
                background-color: {thm.primary};
                color: white;
            }}

            /* 分割线 */
            QMenu::separator {{
                height: 1px;
                background: {thm.border};
                margin: 6px 12px;
            }}

            /* 禁用的菜单项 */
            QMenu::item:disabled {{
                color: {thm.text_dim};
            }}

            QInputDialog {{ background-color: {thm.bg_main}; color: {thm.text_main}; }}
            QMessageBox {{ background-color: {thm.bg_main}; color: {thm.text_main}; }}
            QLabel {{ color: {thm.text_main}; }}
        """
        self.app.setStyleSheet(css)

    def get_last_config_file(self):
        # 尝试读取上次使用的配置文件
        if os.path.exists(self.prefs_file):
            try:
                with open(self.prefs_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    last = data.get('last_config')
                    if last and os.path.exists(os.path.join(self.config_dir, last)):
                        return last
            except: pass

        # 没有记录或文件不存在，查找存在的第一个配置文件
        try:
            files = [f for f in os.listdir(self.config_dir) if f.endswith('.json') and f != 'preferences.json']
            if files:
                return files[0]
        except: pass

        # 不存在任何配置文件，创建 default.json
        default_path = os.path.join(self.config_dir, 'default.json')
        try:
            with open(default_path, 'w', encoding='utf-8') as f:
                json.dump({"buttons": []}, f, indent=2, ensure_ascii=False)
        except: pass

        return 'default.json'

    def save_prefs(self):
        try:
            prefs = {}
            if os.path.exists(self.prefs_file):
                with open(self.prefs_file, 'r', encoding='utf-8') as f:
                    prefs = json.load(f)
            prefs['last_config'] = self.current_config_file
            with open(self.prefs_file, 'w', encoding='utf-8') as f:
                json.dump(prefs, f, indent=2, ensure_ascii=False)
        except Exception as e: print(f"Failed to save prefs: {e}")

    def create_tray_icon(self):
        tray = QSystemTrayIcon()
        
        if getattr(sys, 'frozen', False): res_path = sys._MEIPASS
        else: res_path = self.base_dir
            
        icon_path = os.path.join(res_path, "TouchMultiButton.ico")
        if os.path.exists(icon_path): tray.setIcon(QIcon(icon_path))
        else:
            from PyQt5.QtWidgets import QStyle
            tray.setIcon(self.app.style().standardIcon(QStyle.SP_ComputerIcon))

        menu = QMenu()
        self.config_menu = menu.addMenu("切换配置")
        self.update_config_menu()
        self.config_menu.aboutToShow.connect(self.update_config_menu)
        menu.addSeparator()
        
        menu.addAction("管理按钮").triggered.connect(self.show_settings)
        
        self.lock_action = menu.addAction("锁定所有位置")
        self.lock_action.setCheckable(True)
        if self.buttons and self.buttons[0].config.get('position_lock', False):
            self.lock_action.setChecked(True)
        self.lock_action.triggered.connect(self.toggle_all_locks)
        
        menu.addSeparator()
        menu.addAction("退出").triggered.connect(self.clean_exit)
        tray.setContextMenu(menu)
        tray.show()
        return tray

    def update_config_menu(self):
        self.config_menu.clear()
        files = [f for f in os.listdir(self.config_dir) if f.endswith('.json') and f != 'preferences.json']
        if not files: files = ['default.json']
        for f in files:
            action = self.config_menu.addAction(f)
            action.setCheckable(True)
            action.setChecked(f == self.current_config_file)
            action.triggered.connect(lambda checked, fname=f: self.switch_config(fname))
        self.config_menu.addSeparator()
        new_action = self.config_menu.addAction("新建配置...")
        new_action.triggered.connect(self.create_new_config)

    def switch_config(self, filename):
        if filename == self.current_config_file: return
        print(f"Switching to config: {filename}")
        self.current_config_file = filename
        self.save_prefs()
        self.load_config(filename)
        
    def create_new_config(self):
        import time
        new_name = f"config_{int(time.time())}.json"
        new_path = os.path.join(self.config_dir, new_name)
        with open(new_path, 'w') as f: json.dump({"buttons": []}, f, indent=2)
        self.switch_config(new_name)
        self.tray.showMessage("TouchButton", f"已创建并切换到新配置: {new_name}", QSystemTrayIcon.Information, 2000)
        self.show_settings() 

    def toggle_all_locks(self):
        is_locked = self.lock_action.isChecked()
        for btn in self.buttons: btn.config['position_lock'] = is_locked
        for btn_cfg in self.config['buttons']: btn_cfg['position_lock'] = is_locked
        self.save_config()
        msg = "所有按钮已锁定" if is_locked else "所有按钮已解锁"
        self.tray.showMessage("TouchButton", msg, QSystemTrayIcon.Information, 2000)

    def load_config(self, filename=None):
        if filename: self.current_config_file = filename
        config_path = os.path.join(self.config_dir, self.current_config_file)
        try:
            if not os.path.exists(config_path):
                self.config = {"buttons": []}
                self.save_config()
            else:
                with open(config_path, 'r', encoding='utf-8') as f: self.config = json.load(f)
            self.create_buttons()
            if hasattr(self, 'lock_action') and self.config['buttons']:
                locked = self.config['buttons'][0].get('position_lock', False)
                self.lock_action.setChecked(locked)
        except Exception as e:
            print(f"加载配置失败: {e}")
            self.config = {"buttons": []}; self.create_buttons()

    def create_buttons(self):
        for btn in self.buttons: btn.deleteLater() 
        self.buttons.clear()   
        for btn_cfg in self.config['buttons']: self.create_single_button(btn_cfg)

    def create_single_button(self, config):
        button = DraggableButton(config)
        button.clicked.connect(lambda _, c=config: self.trigger_shortcut(c['shortcut']))
        button.longPressStart.connect(self.on_long_press_start)
        button.longPressEnd.connect(self.on_long_press_end)
        button.positionChanged.connect(self.handle_position_change)
        button.show()
        self.buttons.append(button)

    def on_long_press_start(self, shortcut):
        """长按开始 - 按下按键"""
        if shortcut:
            press_key_combination(shortcut.split('+'))

    def on_long_press_end(self, shortcut):
        """长按结束 - 释放按键"""
        if shortcut:
            release_key_combination(shortcut.split('+'))

    def handle_position_change(self, new_config):
        try:
            index = next(i for i, btn in enumerate(self.buttons) if btn.config['id'] == new_config['id'])
            self.buttons[index].config = new_config
            QTimer.singleShot(100, self.save_config)
        except StopIteration: pass

    def trigger_shortcut(self, shortcut):
        if not shortcut: return
        try:
            # 解析快捷键，支持组合键如 "ctrl+c", "alt+tab" 等
            keys = shortcut.split('+')
            send_key_combination(keys)
        except Exception as e: print(f"快捷键执行错误: {e}")

    def apply_live_settings(self, new_config):
        self.config = copy.deepcopy(new_config)
        self.create_buttons()

    def save_from_dialog(self, filename, config):
        """从对话框保存配置"""
        self.current_config_file = filename
        self.config = config
        self.save_config()
        self.save_prefs()

    def show_settings(self):
        original_config = copy.deepcopy(self.config)
        original_filename = self.current_config_file
        dialog = SettingsDialog(
            self.config_dir,
            self.current_config_file,
            self.config,
            apply_callback=self.apply_live_settings,
            save_callback=self.save_from_dialog,
            base_dir=self.base_dir
        )
        if dialog.exec_():
            # 保存和应用的逻辑已在 on_save_and_apply 中完成
            self.create_buttons()
        else:
            self.current_config_file = original_filename
            self.config = original_config
            self.create_buttons()

    def save_config(self):
        config_path = os.path.join(self.config_dir, self.current_config_file)
        try:
            self.config['buttons'] = [btn.config for btn in self.buttons]
            with open(config_path, 'w', encoding='utf-8') as f: json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e: print(f"保存配置失败: {e}")

    def clean_exit(self):
        self.save_config()
        for btn in self.buttons: btn.deleteLater()
        self.app.quit()

    def run(self): sys.exit(self.app.exec_())

if __name__ == "__main__":
    app = TouchButtonApp()
    app.run()