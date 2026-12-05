"""ZIP 打包、下載標頭與結果快取。"""
import io
import re
import threading
import zipfile
from collections import OrderedDict
from typing import Callable, Dict, Optional
from urllib.parse import quote

from fastapi import Response

import config


def _check_entry_name(path: str) -> None:
    """拒絕可能在解壓時逃出目標目錄的路徑（Zip Slip）。"""
    if path.startswith("/") or "\\" in path or ":" in path or ".." in path.split("/"):
        raise ValueError(f"不安全的檔案路徑: {path!r}")


def build_zip(files: Dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as zf:
        for path, content in files.items():
            _check_entry_name(path)
            zf.writestr(path, content)
    return buffer.getvalue()


def zip_response(data: bytes, filename: str) -> Response:
    # 直接回傳 bytes：StreamingResponse(BytesIO) 會依換行切成大量小區塊逐一送出，非常慢
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)
    disposition = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename, safe='')}"
    return Response(data, media_type="application/zip", headers={"Content-Disposition": disposition})


class ByteLRUCache:
    """以總位元組數為上限的 thread-safe LRU；get / put 皆為 O(1)。"""

    def __init__(self, max_bytes: int):
        self.max_bytes = max_bytes
        self._items: "OrderedDict[str, bytes]" = OrderedDict()
        self._size = 0
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[bytes]:
        with self._lock:
            value = self._items.get(key)
            if value is not None:
                self._items.move_to_end(key)
            return value

    def get_or_create(self, key: str, factory: Callable[[], bytes]) -> bytes:
        value = self.get(key)
        if value is not None:
            return value
        value = factory()
        with self._lock:
            if key not in self._items and len(value) <= self.max_bytes:
                self._items[key] = value
                self._size += len(value)
                while self._size > self.max_bytes:
                    _, evicted = self._items.popitem(last=False)
                    self._size -= len(evicted)
        return value


zip_cache = ByteLRUCache(config.ZIP_CACHE_BYTES)
