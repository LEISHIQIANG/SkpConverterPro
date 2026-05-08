# SkpConverterPro

SketchUp (.skp) 文件版本转换工具，通过 Windows 右键菜单一键将 SKP 文件降级到旧版本。

## 功能

- 右键 `.skp` 文件，选择目标版本即可转换
- 支持目标版本：SketchUp 8.0 / 2016 / 2017 / 2018 / 2019 / 2020（2021 及以上版本文件格式相同，无需转换）
- 查看文件当前版本信息
- 多文件批量转换（多进程并行）
- 转换结果弹窗提示（成功自动关闭，失败显示详情）

## 安装

1. 运行 `release/SkpConverterPro_Setup.exe`（需要管理员权限）
2. 安装完成后，右键任意 `.skp` 文件即可看到「SketchUp 版本转换」菜单

## 卸载

右键菜单 → SketchUp 版本转换 → 卸载，或重新运行安装程序选择卸载。

## 依赖

- Windows 10/11 x64
- SketchUp C API SDK（`SketchUpAPI.dll`，需放在程序同目录）
- VC++ Runtime 2015-2022

## 构建

```bash
# 安装依赖
pip install nuitka

# 编译核心程序
build.bat
```

构建产物在 `build_core/SkpConverterPro.dist/`，安装包在 `release/`。

## 技术栈

- Python 3.12 + Nuitka（编译为原生 EXE）
- SketchUp C API（`SUModelCreateFromFile` / `SUModelSaveToFileWithVersion`）
- Windows 注册表（`SystemFileAssociations\.skp\shell`）
- Tkinter（结果弹窗）/ Win32 MessageBox（兜底）
