import os
import sys
import ctypes
import winreg
# import tkinter as tk  <-- REMOVED lazy load
# from tkinter import messagebox <-- REMOVED lazy load
import glob
import datetime
import shutil
import json
import time
import uuid
import multiprocessing
import concurrent.futures
import threading
try:
    import tkinter as tk
    from tkinter import font
except ImportError:
    tk = None

# 辅助函数：安全地显示 messagebox，避免出现"tk"空白窗口
# 辅助函数：使用原生 Windows API 显示消息框，避免加载 Tkinter
def _safe_messagebox(msg_type, title, message):
    """使用 Windows 原生 MessageBox，零依赖
    msg_type: 'info', 'warning', 'error'
    """
    try:
        # MB_OK = 0x0
        # MB_ICONASTERISK (Info) = 0x40
        # MB_ICONEXCLAMATION (Warning) = 0x30
        # MB_ICONHAND (Error) = 0x10
        # MB_TOPMOST = 0x40000 (0x40000, 确保在最前)
        # MB_SETFOREGROUND = 0x10000
        
        icon = 0x40
        if msg_type == 'warning': icon = 0x30
        elif msg_type == 'error': icon = 0x10
        
        flags = icon | 0x40000 | 0x10000
        
        ctypes.windll.user32.MessageBoxW(0, str(message), str(title), flags)
    except:
        pass

def show_result_window(success, message, auto_close=True):
    """自定义结果弹窗"""
    if not tk:
        _safe_messagebox('info' if success else 'error', "提示", message)
        return

    try:
        root = tk.Tk()
        root.withdraw() # 隐藏主窗口

        # 预先创建窗口以测量大小 (或者直接设定固定大小/最小大小)
        win = tk.Toplevel(root)
        win.overrideredirect(True) # 无系统边框
        win.configure(bg='white')
        win.withdraw() # 先隐藏，计算好位置再显示

        # 内容容器
        container = tk.Frame(win, bg='white')
        container.pack(fill='both', expand=True, padx=10, pady=10)

        if success:
            # --- 成功样式 ---
            # 大对勾
            f_check = font.Font(family="微软雅黑", size=48, weight="bold")
            lbl_check = tk.Label(container, text="✓", fg='#4CAF50', bg='white', font=f_check)
            lbl_check.pack(side='top', pady=(0, 0))
            
            # 成功文字
            f_text = font.Font(family="微软雅黑", size=12, weight="bold")
            lbl_text = tk.Label(container, text="转换成功", fg='#4CAF50', bg='white', font=f_text)
            lbl_text.pack(side='top', pady=(0, 5))
            
            # 设定固定大小 (用户要求的小窗口)
            target_w, target_h = 180, 140
            
            if auto_close:
                root.after(500, root.destroy)
        else:
            # --- 失败样式 ---
            # 红色叉号
            f_check = font.Font(family="微软雅黑", size=48, weight="bold")
            lbl_check = tk.Label(container, text="×", fg='#F44336', bg='white', font=f_check)
            lbl_check.pack(side='top', pady=(0, 0))
            
            # 失败文字
            f_text = font.Font(family="微软雅黑", size=12, weight="bold")
            lbl_text = tk.Label(container, text="转换失败", fg='#F44336', bg='white', font=f_text)
            lbl_text.pack(side='top', pady=(0, 5))
            
            # 底部黑色小字 (文件名/错误信息)
            f_small = font.Font(family="微软雅黑", size=9)
            lbl_msg = tk.Label(container, text=message, fg='black', bg='white', font=f_small, wraplength=280, justify='center')
            lbl_msg.pack(side='top', pady=(5, 5))
            
            # 动态计算高度，但限制最小/最大宽度
            win.update_idletasks()
            req_w = win.winfo_reqwidth()
            req_h = win.winfo_reqheight()
            target_w = max(180, min(req_w + 20, 320))
            target_h = max(140, req_h + 20)
            
            # 失败不自动关闭，点击关闭
            win.bind("<Button-1>", lambda e: root.destroy())
            container.bind("<Button-1>", lambda e: root.destroy())
            lbl_check.bind("<Button-1>", lambda e: root.destroy())
            lbl_text.bind("<Button-1>", lambda e: root.destroy())
            lbl_msg.bind("<Button-1>", lambda e: root.destroy())

        # 计算屏幕中心位置
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        x = (screen_width - target_w) // 2
        y = (screen_height - target_h) // 2
        
        win.geometry(f"{target_w}x{target_h}+{x}+{y}")
        win.deiconify()

        # --- 圆角和阴影效果 (Win10) ---
        def apply_rounded_style():
            try:
                hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
                if hwnd == 0: hwnd = win.winfo_id()
                
                # CreateRoundRectRgn(x1, y1, x2, y2, w, h)
                # 30px 圆角
                rgn = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, target_w, target_h, 30, 30)
                ctypes.windll.user32.SetWindowRgn(hwnd, rgn, True)
                
                # Shadow (CS_DROPSHADOW)
                if hasattr(ctypes.windll.user32, 'SetClassLongPtrW'):
                    setter = ctypes.windll.user32.SetClassLongPtrW
                    getter = ctypes.windll.user32.GetClassLongPtrW
                else:
                    setter = ctypes.windll.user32.SetClassLongW
                    getter = ctypes.windll.user32.GetClassLongW
                
                class_style = getter(hwnd, -26)
                setter(hwnd, -26, class_style | 0x00020000)
                
                # Force Redraw
                ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0020 | 0x0002 | 0x0001 | 0x0004 | 0x0010)
            except:
                pass

        win.after(10, apply_rounded_style)
        
        # --- 拖拽支持 ---
        def start_move(event):
            win.x_root = event.x_root
            win.y_root = event.y_root
            win.start_win_x = win.winfo_x()
            win.start_win_y = win.winfo_y()

        def stop_move(event):
            win.x_root = None
            win.y_root = None

        def do_move(event):
            if not getattr(win, 'x_root', None): return
            deltax = event.x_root - win.x_root
            deltay = event.y_root - win.y_root
            x = win.start_win_x + deltax
            y = win.start_win_y + deltay
            win.geometry(f"+{x}+{y}")

        win.bind("<ButtonPress-1>", start_move)
        win.bind("<ButtonRelease-1>", stop_move)
        win.bind("<B1-Motion>", do_move)
        
        # 确保窗口最前
        try:
            win.attributes('-topmost', True)
            win.focus_force()
        except:
            pass
            
        root.mainloop()
    except Exception as e:
        # 兜底
        _safe_messagebox('info' if success else 'error', "提示", message)

# Redirect stdout/stderr to devnull for silent execution in background
if not sys.stdout:
    sys.stdout = open(os.devnull, 'w')
if not sys.stderr:
    sys.stderr = open(os.devnull, 'w')

# --- 配置区 ---
# 根据 SDK model_version.h 定义的版本枚举值
# 只保留 2021 以下的常用版本 (8.0, 2016-2020)
VERSIONS = {
    "SketchUp 8.0": 5,
    "SketchUp 2016": 9,
    "SketchUp 2017": 10,
    "SketchUp 2018": 11,
    "SketchUp 2019": 12,
    "SketchUp 2020": 13
}

# 性能优化：缓存常用路径
_TEMP_DIR = os.environ.get('TEMP') or os.environ.get('TMP') or os.getcwd()
_CACHED_DLL_PATH = None  # DLL 路径缓存

# 性能优化：错误码映射表（避免每次转换时创建）
ERROR_MAP = {
    0: "成功",
    1: "空指针输入",
    2: "无效输入对象",
    3: "空指针输出",
    4: "无效输出对象",
    5: "输入对象已被占用",
    6: "未知错误",
    7: "文件加载或保存错误",
    8: "值超出范围",
    9: "无数据可返回",
    10: "缓冲区大小不足",
    11: "未知异常",
    12: "模型无效",
    13: "模型版本不支持",
    14: "图层被锁定",
    15: "重复数据",
    16: "部分成功",
    17: "不支持的操作",
    18: "参数无效",
    19: "实体被锁定",
    20: "无效操作"
}

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def get_current_process_exe():
    try:
        buf = ctypes.create_unicode_buffer(1024)
        get = ctypes.windll.kernel32.GetModuleFileNameW
        n = get(None, buf, 1024)
        if n > 0:
            return buf.value
    except:
        pass
    return None
def get_icon_path():
    try:
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        target = os.path.join(base_dir, "sketchup.ico")
        if os.path.exists(target):
            return target
        source = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sketchup.ico")
        if os.path.exists(source):
            try:
                shutil.copy2(source, target)
                return target
            except:
                return source
        return None
    except:
        return None

def run_as_admin():
    if is_admin():
        return True
    
    # 重新运行程序，请求管理员权限
    script = os.path.abspath(__file__)
    # 保留参数，虽然在 GUI 模式下通常没有参数
    params = " ".join([f'"{arg}"' for arg in sys.argv[1:]])
    
    try:
        if getattr(sys, 'frozen', False):
            res = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
        else:
            res = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{script}" {params}', None, 1)
        if res <= 32:
            return False
        return True
    except Exception as e:
        _safe_messagebox('error', "错误", f"无法请求管理员权限: {e}")
        return False

class SkpEngine:
    def __init__(self):
        global _CACHED_DLL_PATH
        self.init_error = None  # 记录初始化错误
        
        # 使用缓存的 DLL 路径（如果有）
        if _CACHED_DLL_PATH and os.path.exists(_CACHED_DLL_PATH):
            self.dll_path = _CACHED_DLL_PATH
        else:
            self.dll_path = self._find_dll()
            if self.dll_path:
                _CACHED_DLL_PATH = self.dll_path
        
        if self.dll_path:
            # 将 DLL 所在目录添加到 DLL 搜索路径中
            # 解决依赖项（如 SketchUpCommonPreferences.dll 等）加载失败的问题
            dll_dir = os.path.dirname(self.dll_path)
            
            # 同时获取 EXE 运行目录（可能和 DLL 目录不同）
            if getattr(sys, 'frozen', False):
                exe_dir = os.path.dirname(sys.executable)
            else:
                exe_dir = os.path.dirname(os.path.abspath(__file__))
            
            # 添加两个目录到搜索路径
            dirs_to_add = [dll_dir]
            if exe_dir != dll_dir:
                dirs_to_add.append(exe_dir)
            
            for search_dir in dirs_to_add:
                if hasattr(os, 'add_dll_directory'):
                    try:
                        os.add_dll_directory(search_dir)
                    except Exception as e:
                        self._write_log(f"Warning: add_dll_directory({search_dir}) failed: {e}")
                
                # 始终添加到 PATH（某些系统配置下 add_dll_directory 不够）
                if search_dir not in os.environ.get('PATH', ''):
                    os.environ['PATH'] = search_dir + os.pathsep + os.environ.get('PATH', '')
            
            # 检查关键依赖 DLL 是否存在
            # 包括 SketchUp SDK 依赖和 VC++ Runtime
            dep_dlls = [
                'SketchUpCommonPreferences.dll',  # SketchUp SDK
                'msvcp140.dll',                    # VC++ Runtime (必需)
                'msvcp140_codecvt_ids.dll',        # VC++ Runtime (必需)
                'vcruntime140.dll',                # VC++ Runtime
                'vcruntime140_1.dll',              # VC++ Runtime
            ]
            missing_deps = []
            for dep in dep_dlls:
                # 在 DLL 目录和 EXE 目录中都查找
                found = False
                for search_dir in dirs_to_add:
                    if os.path.exists(os.path.join(search_dir, dep)):
                        found = True
                        break
                if not found:
                    missing_deps.append(dep)
            
            if missing_deps:
                self._write_log(f"Warning: Missing dependency DLLs in {dirs_to_add}: {missing_deps}")
                
            try:
                self.lib = ctypes.CDLL(self.dll_path)
            except OSError as e:
                self.lib = None
                self.init_error = f"DLL load error: {e}"
                self._write_log(f"FATAL: Failed to load {self.dll_path}: {e}")
            except Exception as e:
                self.lib = None
                self.init_error = f"Unknown DLL error: {e}"
                self._write_log(f"FATAL: Unknown error loading DLL: {e}")
        else:
            self.lib = None
            self.init_error = "DLL not found"
            self._write_log("FATAL: SketchUpAPI.dll not found in any search path")
        
        self.api_initialized = False
        if self.lib:
            try:
                self.lib.SUInitialize()
                self.api_initialized = True
            except OSError as e:
                self.init_error = f"API init OSError: {e}"
                self._write_log(f"FATAL: SUInitialize OSError: {e}")
            except Exception as e:
                self.init_error = f"API init error: {e}"
                self._write_log(f"FATAL: SUInitialize error: {e}")

    def __del__(self):
        if self.lib and self.api_initialized:
            try:
                self.lib.SUTerminate()
            except:
                pass

    def _find_dll(self):
        """查找 SketchUpAPI.dll 的路径"""
        # 1. 优先检查当前脚本同级目录 (最快)
        base_dir = os.path.dirname(os.path.abspath(__file__))
        if getattr(sys, 'frozen', False):
            # 如果是打包后的 EXE
            if hasattr(sys, '_MEIPASS'):
                 # OneFile 模式，DLL 可能在临时目录
                 base_dir = sys._MEIPASS
            else:
                 # OneDir 模式
                 base_dir = os.path.dirname(sys.executable)

        local_dll = os.path.join(base_dir, "SketchUpAPI.dll")
        if os.path.exists(local_dll):
            return local_dll
            
        # 1.1 检查常见的 SDK 结构 
        # 包括项目目录下的 SDK_ 文件夹 (例如 SDK_WIN_x64_2026-1-185)
        # 优化：只遍历第一层目录寻找可能的 SDK 文件夹，避免全局递归扫描
        
        possible_dirs = [base_dir]
        try:
             # 添加 base_dir 下所有以 SDK 开头的子目录
             for name in os.listdir(base_dir):
                 p = os.path.join(base_dir, name)
                 if os.path.isdir(p) and (name.upper().startswith("SDK") or "SKETCHUP" in name.upper()):
                     possible_dirs.append(p)
        except:
             pass

        # 在这些可能的目录中查找标准路径
        chk_paths = [
            os.path.join("binaries", "sketchup", "x64", "SketchUpAPI.dll"),
            os.path.join("headers", "SketchUpAPI", "binaries", "sketchup", "x64", "SketchUpAPI.dll"),
            "SketchUpAPI.dll" 
        ]
        
        for d in possible_dirs:
            for sub in chk_paths:
                full_path = os.path.join(d, sub)
                if os.path.exists(full_path):
                    return full_path
            
        return None
    
    def _enable_high_performance(self):
        try:
            kernel32 = ctypes.windll.kernel32
            hproc = kernel32.GetCurrentProcess()
            kernel32.SetPriorityClass(hproc, 0x00000080)
            try:
                process_mask = ctypes.c_size_t()
                system_mask = ctypes.c_size_t()
                if kernel32.GetProcessAffinityMask(hproc, ctypes.byref(process_mask), ctypes.byref(system_mask)):
                    if system_mask.value:
                        kernel32.SetProcessAffinityMask(hproc, system_mask.value)
            except Exception:
                pass
            try:
                hthread = kernel32.GetCurrentThread()
                kernel32.SetThreadPriority(hthread, 2)
            except Exception:
                pass
        except Exception:
            pass

    def get_skp_version(self, file_path):
        """仅获取 SketchUp 版本信息 (耗时操作)"""
        if not self.lib or not self.api_initialized:
            return None, "引擎未就绪"
            
        version_str = "未知"
        model = ctypes.c_void_p()
        
        # 尝试读取文件
        # 如果文件被占用，尝试复制到临时文件
        use_temp_input = False
        temp_input_path = ""
        
        try:
            try:
                with open(file_path, "rb"):
                    pass
            except PermissionError:
                try:
                    temp_input_path = os.path.join(_TEMP_DIR, f"temp_info_{os.getpid()}_{os.path.basename(file_path)}")
                    shutil.copy2(file_path, temp_input_path)
                    use_temp_input = True
                except:
                    pass
            
            input_path = temp_input_path if use_temp_input else file_path
            path_norm = self._normalize_path(input_path)
            
            res = self.lib.SUModelCreateFromFile(ctypes.byref(model), path_norm.encode('utf-8'))
            if res == 0:
                major = ctypes.c_int()
                minor = ctypes.c_int()
                build = ctypes.c_int()
                self.lib.SUModelGetVersion(model, ctypes.byref(major), ctypes.byref(minor), ctypes.byref(build))
                
                # 版本号映射
                ver_map = {
                    21: "2021", 20: "2020", 19: "2019", 18: "2018", 17: "2017",
                    16: "2016", 15: "2015", 14: "2014", 13: "2013", 8: "8.0"
                }
                
                m_val = major.value
                if m_val >= 22:
                    ver_str = f"SketchUp 20{m_val}"
                elif m_val in ver_map:
                    ver_str = f"SketchUp {ver_map[m_val]}"
                else:
                    ver_str = f"SketchUp {m_val}.{minor.value}"
                    
                version_str = f"{ver_str} ({major.value}.{minor.value}.{build.value})"
            else:
                version_str = "读取失败 (可能文件损坏)"
                
        except Exception as e:
            version_str = f"读取出错: {e}"
        finally:
            try:
                if model and model.value:
                    self.lib.SUModelRelease(ctypes.byref(model))
                if use_temp_input and temp_input_path and os.path.exists(temp_input_path):
                    os.remove(temp_input_path)
            except:
                pass
                
        return version_str, None

    def _normalize_path(self, path):
        p = os.path.abspath(path)
        # 优化：仅当路径长度接近 MAX_PATH 时才使用长路径前缀
        # 避免某些 API 版本对 \\?\ 前缀支持不佳导致性能问题
        if len(p) < 250 and not p.startswith("\\\\?\\"):
            return p
            
        if p.startswith("\\\\?\\"):
            return p
        if p.startswith("\\\\"):
            return "\\\\?\\UNC\\" + p[2:]
        return "\\\\?\\" + p
    
    def _write_log(self, msg):
        try:
            base = os.path.join(os.environ.get('ProgramData', r'C:\ProgramData'), 'SkpConverterPro')
            if not os.path.exists(base):
                os.makedirs(base)
            path = os.path.join(base, "skp_convert_crash.log")
            with open(path, 'a', encoding='utf-8', errors='ignore') as f:
                f.write(str(msg) + "\n")
            return path
        except:
            return None
    
    def _has_illegal_chars(self, path):
        bad = '<>:"|?*'
        check = path
        if check.startswith("\\\\?\\UNC\\"):
            check = check[8:]
        elif check.startswith("\\\\?\\"):
            check = check[4:]
        if len(check) >= 2 and check[1] == ":" and check[0].isalpha():
            check = check[2:]
        return any(c in check for c in bad)
    
    def _is_file_locked(self, path):
        try:
            GENERIC_READ = 0x80000000
            OPEN_EXISTING = 3
            FILE_ATTRIBUTE_NORMAL = 0x80
            h = ctypes.windll.kernel32.CreateFileW(path, GENERIC_READ, 0, None, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, None)
            if h == -1 or h == 0:
                return True
            ctypes.windll.kernel32.CloseHandle(h)
            return False
        except:
            return True
    
    def _next_available_output(self, base, suffix):
        out = f"{base}_{suffix}.skp"
        if not os.path.exists(out):
            return out
        i = 1
        while True:
            cand = f"{base}_{suffix}_{i}.skp"
            if not os.path.exists(cand):
                return cand
            i += 1

    def convert(self, file_path, version_val):
        if not self.lib: 
            return False, "未能加载 SketchUpAPI.dll。\n请确保 SDK 在项目文件夹内，或者 DLL 文件在同一目录下。"
        if not self.api_initialized:
            return False, "SketchUp API 初始化失败"

        # 获取友好的版本名称后缀 (例如: _2017)
        version_suffix = str(version_val)
        for name, val in VERSIONS.items():
            if val == version_val:
                # 提取 "SketchUp 2017" -> "2017"
                version_suffix = name.replace("SketchUp ", "")
                break

        base_name = os.path.splitext(file_path)[0]
        out_path = f"{base_name}_{version_suffix}.skp"
        

        
        # self._enable_high_performance() # 禁用：高优先级可能导致 I/O 饿死或系统响应变慢
        
        model = ctypes.c_void_p()
        try:
            if not file_path.lower().endswith(".skp"):
                return False, "非 .skp 文件，已跳过"
            if self._has_illegal_chars(file_path):
                return False, "路径包含非法字符"
            
            # 尝试读取文件检查
            # 如果文件被占用（如 SketchUp 打开中），尝试复制到临时文件处理
            use_temp_input = False
            temp_input_path = ""
            
            try:
                with open(file_path, "rb"):
                    pass
            except PermissionError:
                # 文件被占用，尝试复制到临时目录
                try:
                    temp_input_path = os.path.join(_TEMP_DIR, f"temp_convert_{os.getpid()}_{os.path.basename(file_path)}")
                    shutil.copy2(file_path, temp_input_path)
                    use_temp_input = True
                except Exception as e:
                    return False, f"文件被占用且无法复制: {e}"
            except Exception as e:
                return False, f"无法读取文件: {e}"

            if os.path.exists(out_path) and self._is_file_locked(out_path):
                out_path = self._next_available_output(base_name, version_suffix)
            
            t_start = time.time()
            # SUInitialize 已经在 __init__ 中调用
            t_init = t_start
            
            # 如果使用了临时文件，则读取临时文件
            input_path_to_use = temp_input_path if use_temp_input else file_path
            
            file_path_norm = self._normalize_path(input_path_to_use)
            out_path_norm = self._normalize_path(out_path)
            
            res_create = self.lib.SUModelCreateFromFile(ctypes.byref(model), file_path_norm.encode('utf-8'))
            t_create = time.time()
            
            if res_create == 0: # SU_ERROR_NONE = 0
                # 优化：直接保存到目标路径，减少文件复制开销
                # 之前的临时文件策略在某些系统配置下可能导致杀毒软件重复扫描或跨盘移动慢
                out_path_norm = self._normalize_path(out_path)
                
                # 如果目标文件已存在，先尝试删除（SketchUp API 可能会失败如果文件存在）
                if os.path.exists(out_path):
                    try:
                        os.remove(out_path)
                    except Exception as e:
                        # 如果删除失败（可能被占用），尝试生成新文件名，避免 API 陷入长时间等待或失败
                        self._write_log(f"Warning: Remove failed for {out_path}: {e}. Trying new filename.")
                        import uuid
                        base, ext = os.path.splitext(out_path)
                        out_path = f"{base}_{uuid.uuid4().hex[:4]}{ext}"
                        out_path_norm = self._normalize_path(out_path)
                
                res_save = self.lib.SUModelSaveToFileWithVersion(model, out_path_norm.encode('utf-8'), version_val)
                t_save = time.time()
                
                # 记录详细耗时日志
                duration_total = t_save - t_start
                if duration_total > 2.0: # 超过2秒就记录
                    self._write_log(f"SLOW_CONVERT: Total={duration_total:.2f}s Load={t_create-t_init:.2f}s Save={t_save-t_create:.2f}s File={file_path}")

                if res_save == 0:
                    return True, f"成功转换并保存至:\n{out_path}"
                else:
                    log_path = self._write_log(f"{datetime.datetime.now()} save_error code={res_save} in={file_path} out={out_path} version={version_val}")
                    detail = ERROR_MAP.get(res_save, f"未知错误({res_save})")
                    msg = f"保存失败: {detail}"
                    # 如果是序列化错误，可能是 SDK 版本bug
                    if res_save == 4 or res_save == 7 or res_save == 10: 
                         msg += "\n(可能是 SDK 版本兼容性问题)"
                    if log_path:
                        msg += f"\n诊断日志: {log_path}"
                    return False, msg
                    log_path = self._write_log(f"{datetime.datetime.now()} save_error code={res_save} in={file_path} out={out_path} version={version_val}")
                    detail = ERROR_MAP.get(res_save, f"未知错误({res_save})")
                    msg = f"保存失败: {detail}"
                    if log_path:
                        msg += f"\n诊断日志: {log_path}"
                    return False, msg
            else:
                log_path = self._write_log(f"{datetime.datetime.now()} open_error code={res_create} in={file_path} version={version_val}")
                detail = ERROR_MAP.get(res_create, f"未知错误({res_create})")
                msg = f"打开失败: {detail}"
                if log_path:
                    msg += f"\n诊断日志: {log_path}"
                return False, msg
        except OSError as e:
            # OSError 可以捕获部分 Windows SEH 异常（如 access violation）
            import traceback
            tb_str = traceback.format_exc()
            diag_info = f"{datetime.datetime.now()} ACCESS_VIOLATION_OR_OS_ERROR\n"
            diag_info += f"Error: {e}\n"
            diag_info += f"File: {file_path}\n"
            diag_info += f"Output: {out_path}\n"
            diag_info += f"Version: {version_val}\n"
            diag_info += f"DLL Path: {self.dll_path}\n"
            diag_info += f"Model pointer: {model.value if model else 'None'}\n"
            diag_info += f"Traceback:\n{tb_str}\n"
            diag_info += f"System: {os.name}, Python {sys.version}\n"
            log_path = self._write_log(diag_info)
            msg = f"发生系统级错误 (access violation)\n可能原因: SKP 文件损坏或版本过高\n{str(e)}"
            if log_path:
                msg += f"\n诊断日志: {log_path}"
            return False, msg
        except Exception as e:
            import traceback
            tb_str = traceback.format_exc()
            diag_info = f"{datetime.datetime.now()} EXCEPTION\n"
            diag_info += f"Error: {e}\n"
            diag_info += f"File: {file_path}\n"
            diag_info += f"Output: {out_path}\n"
            diag_info += f"Version: {version_val}\n"
            diag_info += f"Model pointer: {model.value if model else 'None'}\n"
            diag_info += f"Traceback:\n{tb_str}\n"
            log_path = self._write_log(diag_info)
            msg = f"发生异常: {str(e)}"
            if log_path:
                msg += f"\n诊断日志: {log_path}"
            return False, msg
        finally:
            try:
                if model and model.value:
                    self.lib.SUModelRelease(ctypes.byref(model))
                # SUTerminate 已经在 __del__ 中调用
                # 清理临时文件
                if use_temp_input and temp_input_path and os.path.exists(temp_input_path):
                    try:
                        os.remove(temp_input_path)
                    except:
                        pass
            except:
                pass

def delete_key_recursive(key, sub_key):
    try:
        open_key = winreg.OpenKey(key, sub_key, 0, winreg.KEY_ALL_ACCESS)
        # 枚举子键并递归删除
        while True:
            try:
                # 总是获取第一个子键，因为删除后索引会变
                sub = winreg.EnumKey(open_key, 0)
                delete_key_recursive(open_key, sub)
            except OSError:
                # 没有更多子键了
                break
        winreg.CloseKey(open_key)
        # 删除当前键（此时应该为空）
        winreg.DeleteKey(key, sub_key)
    except Exception:
        # 键可能不存在，忽略
        pass

# --- 注册表管理逻辑 (仅核心功能，无 UI 交互) ---
def manage_menu(action="install", silent=False):
    # 核心程序不需要检查 is_admin，因为通常由 Setup 或右键菜单(也是Admin)调用
    # 如果不是 Admin，写入注册表会抛出异常，捕获处理即可

    # 获取当前执行程序的路径 (必定是核心程序自己)
    target_exe_path = os.path.abspath(sys.argv[0])
    # 如果是 python 脚本运行
    if not target_exe_path.lower().endswith(".exe"):
         target_exe_path = sys.executable
         # 这里简化处理：假设如果是源码运行，也是为了测试，指向 python
         app_path = f'"{target_exe_path}" "{os.path.abspath(__file__)}"'
    else:
         app_path = f'"{target_exe_path}"'

    install_dir = os.path.dirname(target_exe_path)

    # 注册表基路径（针对 .skp 后缀）
    base_key_path = r"SystemFileAssociations\.skp\shell\SkpConvert"

    # 图标路径
    reg_icon_value = f'"{target_exe_path}",0'
    # 尝试查找独立图标
    ico_path = os.path.join(install_dir, "sketchup.ico")
    if os.path.exists(ico_path):
        reg_icon_value = ico_path

    try:
        if action == "install":
            # 1. 创建一级菜单
            with winreg.CreateKey(winreg.HKEY_CLASSES_ROOT, base_key_path) as key:
                winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, "SketchUp 版本转换")
                winreg.SetValueEx(key, "SubCommands", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
                winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, reg_icon_value)
            
            # 2. 创建二级菜单子项
            sub_list_names = []
            
            # "当前版本"
            info_cmd_name = "Skp.Convert.Info"
            sub_list_names.append(info_cmd_name)
            info_key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{info_cmd_name}"
            with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, info_key_path) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "当前版本") 
                winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
                winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, reg_icon_value)
            
            with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, info_key_path + r"\command") as key:
                if "python" in app_path.lower():
                     cmd_str = f'{app_path} "%1" --info'
                else:
                     cmd_str = f'{app_path} "%1" --info'
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, cmd_str)
            
            # 转换版本
            for v_name, v_val in VERSIONS.items():
                command_store_name = f"Skp.Convert.{v_val}"
                sub_list_names.append(command_store_name)
                
                sub_key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{command_store_name}"
                with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, sub_key_path) as key:
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, v_name)
                    winreg.SetValueEx(key, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
                    winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, reg_icon_value)
                
                with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, sub_key_path + r"\command") as key:
                    if "python" in app_path.lower():
                        cmd_str = f'{app_path} "%1" {v_val}'
                    else:
                        cmd_str = f'{app_path} "%1" {v_val}'
                    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, cmd_str)
            
            # 3. 关联
            sub_list_str = ";".join(sub_list_names)
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, base_key_path, 0, winreg.KEY_WRITE) as key:
                winreg.SetValueEx(key, "SubCommands", 0, winreg.REG_SZ, sub_list_str)
                
            return True
            
        else:
            # 卸载逻辑
            delete_key_recursive(winreg.HKEY_CLASSES_ROOT, base_key_path)
            
            # 清理 CommandStore
            possible_values = set(VERSIONS.values()) | {1, 6, 9, 13}
            try:
                delete_key_recursive(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\Skp.Convert.Info")
            except:
                pass

            for v_val in possible_values:
                command_store_name = f"Skp.Convert.{v_val}"
                sub_key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{command_store_name}"
                delete_key_recursive(winreg.HKEY_LOCAL_MACHINE, sub_key_path)
                
                old_store_name = f"Skp.{v_val}"
                old_key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\CommandStore\shell\{old_store_name}"
                delete_key_recursive(winreg.HKEY_LOCAL_MACHINE, old_key_path)

            return True
            
    except Exception as e:
        if not silent:
            # 仅在非静默模式下弹窗（通常是被调用时）
            pass
        return False

# --- Modern UI Components ---
# 简约配色方案 - 偏白的淡彩色（接近白色但有轻微色彩倾向）
COLORS = {
    'bg': '#F9FAFB',           # 主背景 - 纯净灰白
    'btn_primary': '#B8C5D0',   # 主按钮 - 淡蓝灰（偏白）
    'btn_primary_hover': '#A3B3C0',
    'btn_danger': '#D4C4C4',    # 卸载按钮 - 淡粉灰（偏白）
    'btn_danger_hover': '#C4B0B0',
    'btn_success': '#BFD0C6',   # 修复按钮 - 淡绿灰（偏白）
    'btn_success_hover': '#AAC0B2',
    'text_primary': '#4A5568',  # 主文字 - 深灰
    'text_secondary': '#A0AEC0', # 次要文字 - 浅灰
    'status_ok': '#7FB08A',     # 状态正常 - 柔和绿
    'status_warn': '#C49A9A',   # 状态警告 - 柔和粉
    'btn_disabled': '#E8EAED',  # 禁用状态
    'border': '#E2E8F0',        # 边框色
}

# Removed Top-level GUI definitions to simplify startup
# They are now inside run_gui_app


# --- 工作进程全局变量 ---
_global_engine = None

def _init_worker():
    """工作进程初始化函数"""
    global _global_engine
    try:
        # 在进程启动时初始化 Engine，避免每次任务都加载 DLL 和初始化 API
        _global_engine = SkpEngine()
    except:
        pass

def _worker_convert(file_path, version_val):
    """独立进程的工作函数"""
    global _global_engine
    try:
        # 如果初始化失败或未初始化，尝试重新初始化
        if _global_engine is None:
            _global_engine = SkpEngine()
            
        if not _global_engine.lib:
             return (file_path, False, "Failed to load DLL in worker")
        
        success, msg = _global_engine.convert(file_path, version_val)
        return (file_path, success, msg)
    except Exception as e:
        return (file_path, False, str(e))

# --- 任务聚合管理器 (解决多窗口问题) ---
class ConversionAggregator:
    def __init__(self):
        # 使用 ProgramData 下的 Queue 目录
        self.base_dir = os.path.join(os.environ.get('ProgramData', r'C:\ProgramData'), 'SkpConverterPro', 'Queue')
        if not os.path.exists(self.base_dir):
            try:
                os.makedirs(self.base_dir)
            except:
                pass
        self.lock_file = os.path.join(self.base_dir, 'master.lock')
        self.my_pid = os.getpid()

    def _is_pid_running(self, pid):
        """检查进程是否存在"""
        try:
            # PROCESS_QUERY_INFORMATION (0x0400) or PROCESS_QUERY_LIMITED_INFORMATION (0x1000)
            # 我们只需要 OpenProcess 成功即可
            PROCESS_QUERY_INFORMATION = 0x0400
            h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, False, pid)
            if h == 0:
                # 可能是权限不足，也可能是进程不存在
                # 如果是 Access Denied (5)，说明进程存在但我们没权限（但我们是 Admin，所以应该有权限）
                # 如果是 Invalid Parameter (87) 或 File Not Found (2)，说明不存在
                err = ctypes.windll.kernel32.GetLastError()
                if err == 5: 
                    return True
                return False
            ctypes.windll.kernel32.CloseHandle(h)
            return True
        except:
            return False

    def try_become_master(self):
        """尝试成为 Master 进程"""
        # 1. 检查是否有现存的 Lock
        if os.path.exists(self.lock_file):
            try:
                with open(self.lock_file, 'r') as f:
                    content = f.read().strip()
                    if content:
                        pid = int(content)
                        if self._is_pid_running(pid):
                            # Master 存活，我成为 Slave
                            return False
                        else:
                            # Master 已死，接管
                            pass
            except:
                pass # 读取失败或格式错误，尝试覆盖
        
        # 2. 尝试写入 Lock
        try:
            # 使用 'x' 模式 (exclusive creation) 避免竞争，但在 Windows 上 os.open 可能更原子
            # 这里简单处理：直接写入。因为上面的检查已经过滤了大部分情况。
            # 如果两个进程同时运行到这里，可能会有竞争，但在文件系统层面，后写入的会覆盖。
            # 只要它们不都认为自己是 Master 即可。
            # 为了更安全，我们再次检查
            if os.path.exists(self.lock_file):
                try:
                    os.remove(self.lock_file)
                except:
                    # 删除失败，说明被占用或无权限
                    return False
            
            with open(self.lock_file, 'w') as f:
                f.write(str(self.my_pid))
            return True
        except:
            return False

    def submit_job(self, file_list, target_v):
        """Slave 提交任务"""
        job_id = str(uuid.uuid4())
        job_file = os.path.join(self.base_dir, f'job_{job_id}.json')
        data = {
            'files': file_list,
            'version': target_v,
            'timestamp': time.time()
        }
        try:
            with open(job_file, 'w', encoding='utf-8') as f:
                json.dump(data, f)
            return True
        except:
            return False

    def run_master_loop(self, initial_files, initial_v):
        """Master 循环处理任务"""
        # 统计数据
        stats = {
            'total': 0,
            'ok': 0,
            'failed': [],
            'skipped': []
        }
        
        # 待处理队列
        queue = []
        for f in initial_files:
            queue.append((f, initial_v))
            
        # 循环
        # 退出条件：队列为空 且 过去 1.5 秒内没有新任务文件出现
        last_job_time = time.time()
        
        # 确定使用的 CPU 核心数
        # SketchUp API 是单线程的，但我们可以多进程并行处理不同文件
        # 用户要求无限制地占满 CPU 以获得最快速度
        max_workers = multiprocessing.cpu_count()
        
        # 使用 ProcessPoolExecutor 进行并行处理
        # initializer=_init_worker: 确保每个进程只加载一次 DLL 和初始化一次 API
        with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers, initializer=_init_worker) as executor:
            pending_futures = {} # {future: file_path}
            
            while True:
                # 1. 提交队列中的任务到进程池
                while queue:
                    f_path, v_val = queue.pop(0)
                    
                    if not f_path.lower().endswith(".skp"):
                        stats['skipped'].append(f_path)
                        continue
                    
                    stats['total'] += 1
                    future = executor.submit(_worker_convert, f_path, v_val)
                    pending_futures[future] = f_path
                    
                    # 每次提交更新一次时间
                    last_job_time = time.time()
                
                # 2. 检查已完成的任务
                # wait(timeout=0.05) 更快速响应
                done, not_done = concurrent.futures.wait(pending_futures.keys(), timeout=0.05)
                
                for future in done:
                    f_path = pending_futures.pop(future)
                    try:
                        _, success, msg = future.result()
                        if success:
                            stats['ok'] += 1
                        else:
                            stats['failed'].append(f"{os.path.basename(f_path)}: {msg}")
                    except Exception as e:
                        stats['failed'].append(f"{os.path.basename(f_path)}: Process Error {str(e)}")
                
                # 3. 扫描是否有新任务文件（使用 os.scandir 比 glob.glob 更快）
                new_jobs_found = False
                try:
                    with os.scandir(self.base_dir) as entries:
                        for entry in entries:
                            if entry.name.startswith('job_') and entry.name.endswith('.json') and entry.is_file():
                                try:
                                    # 读取并解析
                                    with open(entry.path, 'r', encoding='utf-8') as f:
                                        data = json.load(f)
                                        files = data.get('files', [])
                                        ver = data.get('version', 10)
                                        for f_item in files:
                                            queue.append((f_item, ver))
                                    # 删除任务文件
                                    os.remove(entry.path)
                                    new_jobs_found = True
                                except:
                                    pass
                except:
                    pass
                
                if new_jobs_found:
                    last_job_time = time.time()
                    continue 
                
                # 4. 退出条件
                # 必须所有任务都完成 (pending_futures 为空)
                # 且没有新任务进来 (queue 为空)
                # 且超时 (降低到 0.8 秒加快退出)
                if not pending_futures and not queue and (time.time() - last_job_time > 2.0): # 增加到 2.0 秒以等待后续进程
                    break
                
                # 如果只有 pending_futures，不需要 sleep 太多，ProcessPoolExecutor 内部有等待机制
                # 但这里是主循环，需要兼顾 scanning
                # 既然 wait 已经有 timeout=0.1，这里不需要额外 sleep
            
        # 循环结束，显示结果
        # 清理 Lock
        try:
            if os.path.exists(self.lock_file):
                with open(self.lock_file, 'r') as f:
                    if f.read().strip() == str(self.my_pid):
                        f.close()
                        os.remove(self.lock_file)
        except:
            pass
            
        return stats

# --- 延迟加载的 GUI 函数 (已移除) ---


# --- 主程序逻辑 ---
def main():
    multiprocessing.freeze_support()
    
    # 命令行参数解析
    # 如果有 --info，显示信息
    # 如果有 install-menu, uninstall-menu
    # 如果有 version_val, file_paths -> 转换
    # 如果无参数 -> 提示使用右键
    
    args = sys.argv[1:]
    
    if not args:
        # 无参数运行：弹出提示，不显示 UI
        _safe_messagebox('info', "提示", "这是 SketchUp 版本转换器的核心组件。\n请运行安装程序(Setup.exe)进行安装，\n或在 SketchUp 文件上点击右键使用转换功能。")
        return

    # 1. 安装/卸载命令 (由 Setup.exe 或 手动调用)
    if "install-menu" in args:
        manage_menu("install", silent=False)
        return
        
    if "uninstall-menu" in args:
        manage_menu("uninstall", silent=False)
        return
    
    if "repair-menu" in args:
        manage_menu("uninstall", silent=True)
        manage_menu("install", silent=False)
        return

    # 测试弹窗
    if "--test-ui" in args:
        show_result_window(True, "测试成功", auto_close=False)
        return
    
    if "--test-fail" in args:
        show_result_window(False, "test_file.skp\n错误代码: 7\n文件损坏或版本不支持", auto_close=False)
        return

    # 2. 信息查看模式
    if "--info" in args:
        # 提取文件路径
        files = [arg for arg in args if arg != "--info" and os.path.exists(arg)]
        if not files:
            return
            
        target_file = files[0]
        # 初始化引擎读取版本
        try:
            # 尝试提权以加快响应
            try:
                kernel32 = ctypes.windll.kernel32
                hproc = kernel32.GetCurrentProcess()
                kernel32.SetPriorityClass(hproc, 0x00000080) # HIGH_PRIORITY_CLASS
            except:
                pass
                
            # 读取基本信息
            basic_info = {}
            try:
                stat = os.stat(target_file)
                size_mb = stat.st_size / (1024 * 1024)
                basic_info['size'] = f"{size_mb:.2f} MB"
                basic_info['mtime'] = datetime.datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
            except:
                basic_info['size'] = "未知"
                basic_info['mtime'] = "未知"

            # 运行简易信息窗口 (改为同步读取版本并弹窗)
            skp_version_str = "读取中..."
            try:
                engine = SkpEngine()
                if engine.lib:
                     skp_version_str, _ = engine.get_skp_version(target_file)
                else:
                     skp_version_str = "DLL加载失败"
            except Exception as e:
                skp_version_str = f"读取错误: {e}"

            info_msg = f"文件: {os.path.basename(target_file)}\n" \
                       f"大小: {basic_info.get('size', '未知')}\n" \
                       f"修改时间: {basic_info.get('mtime', '未知')}\n" \
                       f"SketchUp 版本: {skp_version_str}"
            _safe_messagebox('info', "文件信息", info_msg)
            
        except Exception as e:
            _safe_messagebox('error', "错误", f"读取失败: {e}")
        return

    # 3. 转换模式
    # 期望参数格式: [文件列表...] [版本号]
    # 版本号通常在最后，但也可能在中间。版本号是整数 (8, 2013, etc.)
    
    files = []
    target_version = None
    
    # 解析参数
    possible_versions = list(VERSIONS.values())
    
    # 参数预处理：去除 "%*" 等干扰
    cleaned_args = []
    for arg in args:
        if arg == "%*": continue
        if arg.lower() == "--debug": continue
        if not arg.strip(): continue
        cleaned_args.append(arg)
        
    for arg in cleaned_args:
        # 尝试解析为版本号
        try:
            v = int(arg)
            if v in possible_versions:
                target_version = v
                continue
        except:
            pass
            
        # 尝试作为文件路径
        p = arg.strip('"')
        if os.path.exists(p):
            files.append(p)
            
    if not files or target_version is None:
        # 可能是误操作，或者参数传递错误
        return
        
    # 过滤 .skp
    skp_files = [f for f in files if f.lower().endswith('.skp')]
    if not skp_files:
        return

    # 执行转换
    try:
        if len(skp_files) == 1:
            # 单文件直接转换
            engine = SkpEngine()
            if not engine.lib:
                _safe_messagebox('error', "错误", "未能加载 SketchUpAPI.dll")
                return
            
            success, msg = engine.convert(skp_files[0], target_version)
            
            # 如果失败，附加文件名以便在弹窗底部显示
            if not success:
                fname = os.path.basename(skp_files[0])
                msg = f"{fname}\n{msg}"
                
            # 使用自定义弹窗显示结果
            show_result_window(success, msg, auto_close=True)
        else:
            # 多文件聚合
            aggregator = ConversionAggregator()
            if aggregator.try_become_master():
                stats = aggregator.run_master_loop(skp_files, target_version)
                
                total = stats['total']
                ok = stats['ok']
                failed = stats['failed']
                summary = f"批量转换完成\n总计: {total}\n成功: {ok}\n失败: {len(failed)}"
                
                if failed:
                    detail = "\n".join(failed[:5])
                    if len(failed) > 5:
                        detail += f"\n... (+{len(failed)-5})"
                    full_msg = summary + "\n\n" + detail
                    # 批量失败显示弹窗
                    show_result_window(False, full_msg, auto_close=False)
                else:
                    # 批量成功显示弹窗 (自动关闭)
                    show_result_window(True, summary, auto_close=True)
            else:
                aggregator.submit_job(skp_files, target_version)
                
    except Exception as e:
        _safe_messagebox('error', "系统错误", str(e))

if __name__ == "__main__":
    main()
