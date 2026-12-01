from __future__ import annotations


def has_ooxml_bridge() -> bool:
    try:
        import ooxml_bridge  # noqa: F401
        return True
    except ImportError:
        return False


def has_pillow() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False
