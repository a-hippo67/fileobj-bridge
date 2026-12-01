"""异常。扁平，好抓。"""


class FileObjError(Exception):
    pass


class UnknownFormat(FileObjError):
    pass


class ProbeError(FileObjError):
    pass


class BuildError(FileObjError):
    pass
