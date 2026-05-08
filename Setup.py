import os
import sys
import shutil
import winreg
import ctypes
import zipfile
import tkinter as tk
from tkinter import messagebox

# --- 配置区 ---
# 必须与 SkpConverterPro.py 中的定义一致
VERSIONS = {
    "SketchUp 8.0": 5,
    "SketchUp 2016": 9,
    "SketchUp 2017": 10,
    "SketchUp 2018": 11,
    "SketchUp 2019": 12,
    "SketchUp 2020": 13
}

COLORS = {
    'bg': '#FFFFFF',
    'btn_primary': '#E1F5FE',       # 浅蓝
    'btn_primary_hover': '#B3E5FC',
    'btn_danger': '#FFEBEE',        # 浅红
    'btn_danger_hover': '#FFCDD2',
    'btn_success': '#E8F5E9',       # 浅绿
    'btn_success_hover': '#C8E6C9',
    'btn_disabled': '#F5F5F5',
    'text_primary': '#2C3E50',
    'text_secondary': '#95A5A6',
    'status_ok': '#2ECC71',
    'status_warn': '#E67E22',
    'status_err': '#E74C3C'
}

INSTALL_DIR = os.path.join(os.environ.get('ProgramData', r'C:\ProgramData'), 'SkpConverterPro')
TARGET_EXE_NAME = "SkpConverterPro.exe"
TARGET_EXE_PATH = os.path.join(INSTALL_DIR, TARGET_EXE_NAME)

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    if is_admin():
        return True
    script = os.path.abspath(__file__)
    params = " ".join([f'"{arg}"' for arg in sys.argv[1:]])
    try:
        if getattr(sys, 'frozen', False):
            res = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
        else:
            res = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{script}" {params}', None, 1)
        return res > 32
    except:
        return False

def delete_key_recursive(key, sub_key):
    try:
        open_key = winreg.OpenKey(key, sub_key, 0, winreg.KEY_ALL_ACCESS)
        while True:
            try:
                sub = winreg.EnumKey(open_key, 0)
                delete_key_recursive(open_key, sub)
            except OSError:
                break
        winreg.CloseKey(open_key)
        winreg.DeleteKey(key, sub_key)
    except:
        pass

def manage_registry(action="install"):
    """
    注册表操作：
    将右键菜单指向 C:\ProgramData\SkpConverterPro\SkpConverterPro.exe
    """
    base_key_path = r"SystemFileAssociations\.skp\shell\SkpConvert"
    
    # 图标使用安装目录下的图标
    icon_path = os.path.join(INSTALL_DIR, "sketchup.ico")
    if not os.path.exists(icon_path):
        icon_path = f'"{TARGET_EXE_PATH}",0'

    app_cmd = f'"{TARGET_EXE_PATH}"'

    try:
        if action == "install":
            # 1. 创建主菜单
            with winreg.CreateKey(winreg.HKEY_CLASSES_ROOT, base_key_path) as key:
                winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, "SketchUp 版本转换")
                winreg.SetValueEx(key, "SubCommands", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
                winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, icon_path)

            sub_list_names = []

            # 2. 信息查看子菜单
            info_cmd_name = "Skp.Convert.Info"
            sub_list_names.append(info_cmd_name)
            info_key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{info_cmd_name}"
            
            with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, info_key_path) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "当前版本")
                winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
                winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, icon_path)
            
            with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, info_key_path + r"\command") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'{app_cmd} "%1" --info')

            # 3. 各个版本子菜单
            for v_name, v_val in VERSIONS.items():
                cmd_name = f"Skp.Convert.{v_val}"
                sub_list_names.append(cmd_name)
                key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{cmd_name}"
                
                with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, v_name)
                    winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
                    winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, icon_path)
                
                with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, key_path + r"\command") as key:
                    # 注意：这里只传文件路径和版本号，不传 install-menu 等
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'{app_cmd} "%1" {v_val}')

            # 4. 关联子菜单
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, base_key_path, 0, winreg.KEY_WRITE) as key:
                winreg.SetValueEx(key, "SubCommands", 0, winreg.REG_SZ, ";".join(sub_list_names))
            
            return True

        else:
            # 卸载
            delete_key_recursive(winreg.HKEY_CLASSES_ROOT, base_key_path)
            
            # 清理 CommandStore
            possible_values = set(VERSIONS.values()) | {1, 6, 9, 13}
            try:
                delete_key_recursive(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\Skp.Convert.Info")
            except: pass

            for v_val in possible_values:
                cmd_name = f"Skp.Convert.{v_val}"
                old_name = f"Skp.{v_val}"
                delete_key_recursive(winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{cmd_name}")
                delete_key_recursive(winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{old_name}")
            
            return True

    except Exception as e:
        messagebox.showerror("注册表错误", str(e))
        return False

def install_files():
    """复制文件到 C:\ProgramData\SkpConverterPro"""
    if not os.path.exists(INSTALL_DIR):
        try:
            os.makedirs(INSTALL_DIR)
        except Exception as e:
            messagebox.showerror("安装失败", f"无法创建安装目录: {e}")
            return False

    # 确定源文件位置
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 优先检查内置的 Core.zip (压缩包模式 - 推荐)
    bundled_zip = os.path.join(base_dir, "Core.zip")
    
    # 其次检查内置的 CoreFiles 目录 (目录模式 - 备用)
    bundled_core = os.path.join(base_dir, "CoreFiles")
    
    if os.path.exists(bundled_zip):
        try:
            with zipfile.ZipFile(bundled_zip, 'r') as zip_ref:
                zip_ref.extractall(INSTALL_DIR)
                
            # 验证解压结果
            if not os.path.exists(os.path.join(INSTALL_DIR, "SkpConverterPro.exe")):
                 messagebox.showerror("安装错误", "安装包损坏：核心程序解压后丢失。")
                 return False
            return True
        except Exception as e:
            messagebox.showerror("安装失败", f"解压核心文件失败: {e}")
            return False

    elif os.path.exists(bundled_core):
        source_dir = bundled_core
    elif getattr(sys, 'frozen', False):
        # 如果是打包运行但没有内置 CoreFiles，则假设在 EXE 同级目录
        source_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    else:
        # 源码运行
        source_dir = base_dir

    # 如果源目录不存在（异常情况）
    if not os.path.exists(source_dir):
        messagebox.showerror("安装错误", f"找不到源文件目录: {source_dir}")
        return False

    # 检查核心程序是否存在于源目录
    src_exe = os.path.join(source_dir, "SkpConverterPro.exe")
    if not os.path.exists(src_exe):
         try:
             files_in_dir = os.listdir(source_dir)
             files_str = "\n".join(files_in_dir[:10])
             if len(files_in_dir) > 10: files_str += "\n..."
         except:
             files_str = "无法读取目录"
             
         messagebox.showerror("安装错误", f"源目录中缺少核心程序 (SkpConverterPro.exe)。\n源路径: {source_dir}\n\n当前目录文件:\n{files_str}\n\n这可能是构建过程出错。")
         return False

    files_copied = 0
    try:
        # 复制 source_dir 下的所有内容到 INSTALL_DIR
        for item in os.listdir(source_dir):
            src_path = os.path.join(source_dir, item)
            dst_path = os.path.join(INSTALL_DIR, item)
            
            # 排除 Setup 自身相关文件 (如果在同级目录时需要排除，bundled模式下不需要)
            if "Setup" in item and source_dir == os.path.dirname(os.path.abspath(sys.argv[0])): 
                continue
            
            # 排除 .spec, .py 等源码文件 (如果在源码目录下运行)
            if not getattr(sys, 'frozen', False):
                if item.endswith(".spec") or (item.endswith(".py") and item != "SkpConverterPro.py"):
                    continue
                if item == "__pycache__":
                    continue

            if os.path.isdir(src_path):
                if os.path.exists(dst_path):
                    shutil.rmtree(dst_path)
                shutil.copytree(src_path, dst_path)
            else:
                shutil.copy2(src_path, dst_path)
            files_copied += 1
            
        return True
    except Exception as e:
        messagebox.showerror("文件复制失败", str(e))
        return False

class RoundedButton(tk.Canvas):
    def __init__(self, master, width=200, height=40, corner_radius=5, 
                 text="", command=None, bg_color="#FFFFFF", fg_color="#B8C5D0", 
                 hover_color="#A3B3C0", text_color="#4A5568", state="normal"):
        super().__init__(master, width=width, height=height, bg=bg_color, highlightthickness=0, borderwidth=0)
        self.command = command
        self.fg_color = fg_color
        self.hover_color = hover_color
        self.text_color = text_color
        self.corner_radius = corner_radius
        self.text = text
        self.state = state
        self._width = width
        self._height = height
        
        if state == "disabled":
            self.fg_color = COLORS['btn_disabled']
            self.hover_color = COLORS['btn_disabled']
            self.text_color = COLORS['text_secondary']
            
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_click)
        self.draw()
        
    def draw(self):
        self.delete("all")
        # 减去1像素以防止边缘被裁剪
        self._draw_rounded_rect(0, 0, self._width-1, self._height-1, self.corner_radius, fill=self.fg_color)
        self.create_text(self._width/2, self._height/2, text=self.text, fill=self.text_color, font=("微软雅黑", 9))

    def _draw_rounded_rect(self, x1, y1, x2, y2, radius, fill):
        r = min(radius, (x2 - x1) // 2, (y2 - y1) // 2)
        d = 2 * r
        self.create_oval(x1, y1, x1 + d, y1 + d, fill=fill, outline=fill)
        self.create_oval(x2 - d, y1, x2, y1 + d, fill=fill, outline=fill)
        self.create_oval(x1, y2 - d, x1 + d, y2, fill=fill, outline=fill)
        self.create_oval(x2 - d, y2 - d, x2, y2, fill=fill, outline=fill)
        self.create_rectangle(x1 + r, y1, x2 - r, y2, fill=fill, outline=fill)
        self.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline=fill)

    def on_enter(self, event):
        if self.state != "disabled":
            self.delete("all")
            self._draw_rounded_rect(0, 0, self._width, self._height, self.corner_radius, fill=self.hover_color)
            self.create_text(self._width/2, self._height/2, text=self.text, fill=self.text_color, font=("微软雅黑", 9))

    def on_leave(self, event):
        self.draw()

    def on_click(self, event):
        if self.state != "disabled" and self.command:
            self.command()

class SetupApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SketchUp 转换器安装程序")

        # 紧凑布局尺寸
        self.width = 260
        self.height = 160

        self.bg_color = COLORS['bg']
        self.configure(bg=self.bg_color)

        # 固定窗口大小
        self.resizable(False, False)

        # Center window
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x = (screen_width - self.width) // 2
        y = (screen_height - self.height) // 2
        self.geometry(f"{self.width}x{self.height}+{x}+{y}")

        # Apply Win11 style
        self.update_idletasks()
        self.after(10, self.apply_win11_style)

        # 设置窗口图标
        try:
            icon_path = None
            possible_paths = []
            
            # Base directory (temp dir in Onefile, script dir in dev)
            base_dir = os.path.dirname(os.path.abspath(__file__))
            
            # Priority 1: Root of the app (included via --include-data-file)
            possible_paths.append(os.path.join(base_dir, "sketchup.ico"))
            
            # Priority 2: CoreFiles directory
            possible_paths.append(os.path.join(base_dir, "CoreFiles", "sketchup.ico"))
            
            # Priority 3: Dev/Standalone mode fallback
            if not getattr(sys, 'frozen', False):
                 possible_paths.append(os.path.join(os.path.dirname(sys.argv[0]), "sketchup.ico"))

            for p in possible_paths:
                if os.path.exists(p):
                    icon_path = p
                    break
            
            if icon_path:
                self.iconbitmap(icon_path)
        except Exception as e:
            # 如果图标设置失败，不影响程序运行
            print(f"Icon load error: {e}")

        self.create_widgets()

    def apply_win11_style(self):
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            # Win11 圆角
            DWMWA_WINDOW_CORNER_PREFERENCE = 33
            DWMWCP_ROUND = 2
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE,
                                                       ctypes.byref(ctypes.c_int(DWMWCP_ROUND)),
                                                       ctypes.sizeof(ctypes.c_int))
            # 移除最大化和最小化按钮
            GWL_STYLE = -16
            WS_MAXIMIZEBOX = 0x00010000
            WS_MINIMIZEBOX = 0x00020000
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
            style = style & ~WS_MAXIMIZEBOX & ~WS_MINIMIZEBOX
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style)
            ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)
        except:
            pass

    def create_widgets(self):
        # 状态指示
        if is_admin():
            status_text = "管理员模式就绪"
            status_fg = COLORS['status_ok']
        else:
            status_text = "需要管理员权限"
            status_fg = COLORS['status_warn']
            
        tk.Label(self, text=status_text, font=("微软雅黑", 8), bg=self.bg_color, fg=status_fg).place(relx=0.5, y=10, anchor='n')
        
        # 说明文字
        tk.Label(self, text="将安装到: C:\\ProgramData\\SkpConverterPro", font=("微软雅黑", 7), bg=self.bg_color, fg=COLORS['text_secondary']).place(relx=0.5, y=30, anchor='n')

        btn_width = 240
        btn_x = (self.width - btn_width) // 2
        start_y = 55
        gap = 42
        
        btn_state = "normal" if is_admin() else "disabled"
        
        self.btn_install = RoundedButton(self, width=btn_width, height=36, corner_radius=8,
                                       text="安装 / 修复 (Install)",
                                       fg_color=COLORS['btn_primary'], hover_color=COLORS['btn_primary_hover'],
                                       command=self.do_install, state=btn_state)
        self.btn_install.place(x=btn_x, y=start_y)

        self.btn_uninstall = RoundedButton(self, width=btn_width, height=36, corner_radius=8,
                                         text="卸载清理 (Uninstall)",
                                         fg_color=COLORS['btn_danger'], hover_color=COLORS['btn_danger_hover'],
                                         command=self.do_uninstall, state=btn_state)
        self.btn_uninstall.place(x=btn_x, y=start_y + gap)

        if not is_admin():
            tk.Label(self, text="正在请求权限...", font=("微软雅黑", 8), bg=self.bg_color, fg="red").place(x=0, y=self.height-25, width=self.width)
            self.after(1000, self.request_admin)

    def request_admin(self):
        if not run_as_admin():
            messagebox.showerror("权限错误", "必须以管理员身份运行才能进行安装。")
        else:
            self.destroy() # 关闭当前非admin窗口，新窗口已启动

    def do_install(self):
        if not is_admin(): return
        
        # 1. 复制文件
        if not install_files():
            return
            
        # 安全检查：确保核心程序已正确安装
        if not os.path.exists(TARGET_EXE_PATH):
            messagebox.showerror("严重错误", f"核心程序未能安装到目标路径:\n{TARGET_EXE_PATH}\n\n请检查杀毒软件是否拦截。")
            return
            
        # 2. 注册菜单
        if manage_registry("install"):
            messagebox.showinfo("成功", "安装完成！\n\n右键菜单已添加。\n核心文件已部署到 ProgramData。\n\n您可以随时删除此安装程序。")

    def do_uninstall(self):
        if not is_admin(): return
        
        # 1. 清理注册表
        manage_registry("uninstall")
        
        # 2. 删除文件
        try:
            if os.path.exists(INSTALL_DIR):
                # 尝试重命名删除，或者直接删除
                # 如果核心程序正在运行可能会失败
                shutil.rmtree(INSTALL_DIR)
            messagebox.showinfo("成功", "卸载完成！\n所有文件和注册表项已清理。")
        except Exception as e:
            messagebox.showwarning("部分卸载", f"注册表已清理，但文件删除失败(可能被占用):\n{e}\n请手动删除: {INSTALL_DIR}")

if __name__ == "__main__":
    app = SetupApp()
    app.mainloop()
