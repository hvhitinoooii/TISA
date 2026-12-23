"""僅驗證本機設定及安裝資訊。無登入、憑證讀取或網路功能。"""

import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "fubon.local.json"


def check(path=CONFIG):
    expected = {
        "login_method": "certificate",
        "personal_id": "hidden_prompt",
        "password": "hidden_prompt",
        "certificate_path": "hidden_prompt",
        "certificate_password": "optional_hidden_prompt",
        "persist_credentials": False,
        "allowed_data": ["historical_candles", "institutional_trades"],
        "network_enabled": False,
        "orders_enabled": False,
    }
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
        if json.dumps(config, sort_keys=True) != json.dumps(expected, sort_keys=True):
            return False
        return version("fubon-neo") == "2.5.0"
    except (OSError, ValueError, PackageNotFoundError, RecursionError):
        return False


if __name__ == "__main__":
    if not check():
        raise SystemExit("本機設定或 SDK 版本不符，已停止。")
    print("SDK 2.5.0 安裝資訊及離線設定檢查通過。未登入。")
