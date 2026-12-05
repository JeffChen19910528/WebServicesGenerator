"""執行期設定，全部可用環境變數覆寫。"""
import os


def _csv(name: str, default: str) -> list:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# 只接受這些 Host 標頭，避免 DNS rebinding 讓惡意網站呼叫本機 API
ALLOWED_HOSTS = _csv("WSGEN_ALLOWED_HOSTS", "localhost,127.0.0.1")
CORS_ORIGINS = _csv("WSGEN_CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")

MAX_BODY_BYTES = int(os.environ.get("WSGEN_MAX_BODY_BYTES", 10 * 1024 * 1024))
ZIP_CACHE_BYTES = int(os.environ.get("WSGEN_ZIP_CACHE_BYTES", 32 * 1024 * 1024))

# 每個 worker 同時執行的 CPU 密集工作數；受 GIL 限制，調高通常只會變慢
CPU_CONCURRENCY = max(1, int(os.environ.get("WSGEN_CPU_CONCURRENCY", 1)))

# 若有設定，SQLite 匯入只能讀取此目錄底下的檔案
SQLITE_ROOT = os.environ.get("WSGEN_SQLITE_ROOT", "")
