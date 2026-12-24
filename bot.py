"""Kora Live synchronizer for Fabor TV.

Only records previously created by this bot (league_name == SOURCE_MARKER)
are updated. Existing manually-created matches are left untouched.
"""

from __future__ import annotations

import logging
import os
import re
import sys
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = os.getenv("KORA_API_BASE_URL", "https://kora-live-rwzz.arcada.app").rstrip("/")
SOURCE_URL = os.getenv("FAVOR_SOURCE_URL", "https://fabor-tv.vip").rstrip("/")
SOURCE_MARKER = "فابور تيفي"
TIMEOUT = (8, 20)  # connect timeout, read timeout
MOROCCO_TZ = ZoneInfo("Africa/Casablanca")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("kora-live-bot")

