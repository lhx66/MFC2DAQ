"""
MFC-DAQ 模块化控制系统打包脚本
使用 PyInstaller 打包成可执行文件
"""

import os
import subprocess
import sys

def check_pyinstaller():
    """检查是否安装了 PyInstaller"""
    try:
        import PyInstaller
        print(f"✓ PyInstaller 已安装 (版本 {PyInstaller.__version__})")
        return True
    except ImportError:
        print("✗ PyInstaller 未安装")
        print("正在安装 PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        return True

def create_spec_file():
    """创建 PyInstaller spec 文件"""
    spec_content = """# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['modular_control_combined.py'],
    pathex=[],
    binaries=[('libdaq-2.0.0.dll', '.')],  # 包含 DLL 文件
    datas=[],
    hiddenimports=[
        'numpy',
        'pandas',
        'serial',
        'serial.tools.list_ports',
        'PyQt5.QtCore',
        'PyQt5.QtGui',
        'PyQt5.QtWidgets',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'scipy',
        'IPython',
        'jupyter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='MFC-DAQ控制系统',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 不显示控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # 可以添加图标文件
)
"""

    with open('mfc_daq_control.spec', 'w', encoding='utf-8') as f:
        f.write(spec_content)

    print("✓ Spec 文件已创建: mfc_daq_control.spec")

def build_exe():
    """执行打包"""
    print("\n开始打包程序...")
    print("=" * 60)

    # 使用 spec 文件打包
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "mfc_daq_control.spec"
    ]

    try:
        subprocess.check_call(cmd)
        print("=" * 60)
        print("✓ 打包完成！")
        print(f"\n可执行文件位置: {os.path.abspath('dist/MFC-DAQ控制系统.exe')}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ 打包失败: {e}")
        return False

def build_folder_version():
    """打包成文件夹版本（更快，便于调试）"""
    print("\n创建文件夹版本...")

    cmd = [
        "pyinstaller",
        "--onedir",  # 打包成文件夹
        "--windowed",  # 无控制台窗口
        "--name=MFC-DAQ控制系统",
        "--add-binary=libdaq-2.0.0.dll;.",
        "--hidden-import=numpy",
        "--hidden-import=pandas",
        "--hidden-import=serial",
        "--hidden-import=serial.tools.list_ports",
        "--exclude-module=matplotlib",
        "--exclude-module=scipy",
        "--noconfirm",
        "modular_control_combined.py"
    ]

    try:
        subprocess.check_call(cmd)
        print("✓ 文件夹版本创建完成！")
        print(f"\n程序位置: {os.path.abspath('dist/MFC-DAQ控制系统/')}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ 创建失败: {e}")
        return False

def main():
    print("=" * 60)
    print("MFC-DAQ 模块化控制系统 - 打包工具")
    print("=" * 60)

    # 检查 PyInstaller
    if not check_pyinstaller():
        print("无法安装 PyInstaller，请手动安装：pip install pyinstaller")
        return

    print("\n请选择打包方式：")
    print("1. 单文件版本 (.exe) - 文件小，启动慢")
    print("2. 文件夹版本 - 文件多，启动快，便于调试")
    print("3. 两者都打包")

    choice = input("\n请输入选择 (1/2/3) [默认: 1]: ").strip() or "1"

    if choice == "1":
        create_spec_file()
        build_exe()
    elif choice == "2":
        build_folder_version()
    elif choice == "3":
        create_spec_file()
        build_exe()
        print("\n" + "=" * 60)
        build_folder_version()
    else:
        print("无效选择！")
        return

    print("\n" + "=" * 60)
    print("打包完成！")
    print("=" * 60)
    print("\n注意事项：")
    print("1. 首次运行可能需要几秒钟初始化")
    print("2. 确保目标电脑安装了 Visual C++ Redistributable")
    print("3. 如果缺少 DLL，程序会进入模拟模式")
    print("4. record 文件夹会自动创建在 exe 同级目录")

if __name__ == "__main__":
    main()
