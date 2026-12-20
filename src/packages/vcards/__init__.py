""" vcards package, https://www.rfc-editor.org/info/rfc6350/

(c)2026  Henrique Moreira	www.declaratived.com/
"""

from .health import get_basename, get_base_suffix
from .validators import VCard3Validator, VCard4Validator
from .vcard import VCardParser

__all__ = [
    'VCardParser',
    'get_basename',
    'get_base_suffix',
    'VCard3Validator',
    'VCard4Validator',
]
