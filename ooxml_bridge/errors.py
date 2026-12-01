"""异常类型。保持扁平，调用方好抓。"""


class BridgeError(Exception):
    """本库所有异常的基类。"""


class PackageError(BridgeError):
    """OPC 包结构非法（不是 zip、缺 [Content_Types].xml、关系目标缺失等）。"""


class PartNotFound(PackageError):
    """请求的 part 不存在。"""


class UnsupportedFormat(BridgeError):
    """无法识别的文档格式。"""


class ModelError(BridgeError):
    """语义层操作失败（节点类型不匹配、必需元素缺失等）。"""


class JsonSchemaError(BridgeError):
    """JSON 对象表示不符合约定结构。"""
