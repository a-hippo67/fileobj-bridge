"""jsonbridge.exe 入口（PyInstaller / cx_Freeze 共用）。

职责：
1. 冻结环境下把 exe 旁的 extend/ 注册为扩展目录（fileobj.formats 会优先从这里
   加载格式处理器，改 .py 即改行为，不用重新打包）。
2. 无参数 → 直接启动图形界面（左树右页 + 内嵌 CLI + Web 服务控制台）。
3. 带参数 → 透传给 jsontool.cli.main（CLI 共用同一入口）。
"""
import os
import sys

if getattr(sys, "frozen", False):
    base = os.path.dirname(os.path.abspath(sys.executable))
    ext = os.path.join(base, "extend")
    if os.path.isdir(ext):
        os.environ.setdefault("JSONBRIDGE_EXTEND", ext)
    # ffmpeg.exe 随包解压在 _MEIPASS（exe 旁也找一份，便于手动换版本）
    meipass = getattr(sys, "_MEIPASS", None)
    cands = ([os.path.join(meipass, "ffmpeg.exe")] if meipass else []) + \
            [os.path.join(base, "ffmpeg.exe")]
    for cand in cands:
        if os.path.isfile(cand):
            os.environ.setdefault("IMAGEIO_FFMPEG_EXE", cand)
            break

if __name__ == "__main__":
    if len(sys.argv) == 1:
        from qtgui.app import main as gui_main  # noqa: E402
        sys.exit(gui_main())
    from jsontool.cli import main  # noqa: E402
    sys.exit(main())
