"""fileobj-bridge：把任意文件摊成 JSON 对象，再压回去。

保真分级（诚实声明，不吹"全能"）：

* ``lossless: true``     —— 字节级往返，重建的文件与原文件逐字节一致
* ``lossless: "content"``—— 内容级往返（如 zip：每条目数据一致，压缩参数可能变）
* ``lossless: false``    —— 有损（如 JPEG 从像素重编码）
"""
__version__ = "1.0.0"

from .core import load, load_bytes, build, build_bytes, save, roundtrip
from .errors import FileObjError, UnknownFormat, BuildError, ProbeError
from .registry import get_handler, handlers_for_ext, ALL_EXTENSIONS

__all__ = [
    "load", "load_bytes", "build", "build_bytes", "save", "roundtrip",
    "FileObjError", "UnknownFormat", "BuildError", "ProbeError",
    "get_handler", "handlers_for_ext", "ALL_EXTENSIONS",
    "__version__",
]
