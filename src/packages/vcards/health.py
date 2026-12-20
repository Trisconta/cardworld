# -*- coding: utf-8 -*-

""" Classes to handle healthy character using.
"""

import re
from pathlib import Path


def get_basename(filepath: str | Path) -> str:
    return Path(filepath).stem


def get_base_suffix(filepath: str | Path) -> str:
    return Path(filepath).stem, Path(filepath).suffix


class Healthy:
    """ Healthy characters, abstract class! """
    UNNAMED = "U"

    def __init__(self, name):
        self.name = self.sanitized(name)

    def printable(self) -> bool:
        """ Should be re-defined by inherited classes. """
        return False

    def sanitized(self, name: str) -> str:
        """ Removes characters that are invalid in filenames across operating systems. """
        assert isinstance(name, str), "sanitized()"
        clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', name)
        clean = re.sub(r'\s+', ' ', clean).strip(' .')
        return clean or self.UNNAMED
