# -*- coding: utf-8 -*-
"""API error type mapped to issue codes."""
from __future__ import annotations

from .issues import ISSUE_CODES


class ApiError(Exception):
    def __init__(self, code: str, message: str, **extra):
        meta = ISSUE_CODES[code]
        self.code = code
        self.http = meta["http"]
        self.message = message
        self.extra = extra
        super().__init__(message)
