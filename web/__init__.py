"""web —— 本地 Web 工作台与三模式（CLI / GUI / Web）嵌合层。

核心是 :mod:`web.service`：一整组纯 Python 门面函数，CLI、GUI、Web 都调它，
所以三种模式共用完全相同的转换 / 预览 / 导出逻辑，不会各写一套走偏。

运行：python -m jsontool web --port 8050
"""
from . import service

__all__ = ["service"]
