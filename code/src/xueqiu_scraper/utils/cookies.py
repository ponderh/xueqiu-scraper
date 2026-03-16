"""Cookies管理模块"""

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


class CookiesManager:
    """Cookies管理器"""

    def __init__(self, cookies_dir: str = "."):
        self.cookies_dir = Path(cookies_dir)
        self.cookies_file = self.cookies_dir / "cookies.json"
        self.cookies_backup = self.cookies_dir / "cookies.json.backup"

    def load(self) -> Optional[List[dict]]:
        """加载cookies"""
        if not self.cookies_file.exists():
            logger.warning(f"Cookies文件不存在: {self.cookies_file}")
            return None

        try:
            with open(self.cookies_file, "r", encoding="utf-8") as f:
                cookies = json.load(f)
            logger.info(f"成功加载 {len(cookies)} 个cookies")
            return cookies
        except json.JSONDecodeError as e:
            logger.error(f"Cookies文件格式错误: {e}")
            return None
        except Exception as e:
            logger.error(f"加载cookies失败: {e}")
            return None

    def save(self, cookies: List[dict]) -> bool:
        """保存cookies"""
        try:
            # 先备份现有cookies
            if self.cookies_file.exists():
                shutil.copy2(self.cookies_file, self.cookies_backup)
                logger.info("已备份现有cookies")

            with open(self.cookies_file, "w", encoding="utf-8") as f:
                json.dump(cookies, f, ensure_ascii=False, indent=2)
            logger.info(f"成功保存 {len(cookies)} 个cookies")
            return True
        except Exception as e:
            logger.error(f"保存cookies失败: {e}")
            return False

    def backup(self) -> bool:
        """备份当前cookies"""
        if not self.cookies_file.exists():
            logger.warning("没有可备份的cookies")
            return False

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = self.cookies_dir / f"cookies_{timestamp}.json"
            shutil.copy2(self.cookies_file, backup_file)
            logger.info(f"已创建备份: {backup_file}")
            return True
        except Exception as e:
            logger.error(f"备份cookies失败: {e}")
            return False

    def is_valid(self) -> bool:
        """检查cookies是否有效"""
        cookies = self.load()
        if not cookies:
            return False

        # 检查是否包含必要的cookie（如xq_a_token）
        cookie_names = {c.get("name") for c in cookies}
        required_cookies = {"xq_a_token", "xq_id"}

        return bool(required_cookies & cookie_names)

    def get_expiry_info(self) -> Optional[dict]:
        """获取cookie过期信息"""
        cookies = self.load()
        if not cookies:
            return None

        # 查找xq_a_token的过期时间
        for cookie in cookies:
            if cookie.get("name") == "xq_a_token":
                expiry = cookie.get("expires")
                # session cookie (expires = -1) doesn't expire
                if expiry and expiry > 0:
                    # expires是Unix时间戳
                    return {
                        "name": "xq_a_token",
                        "expires": datetime.fromtimestamp(expiry),
                        "expires_timestamp": expiry,
                    }
                else:
                    return {
                        "name": "xq_a_token",
                        "expires": "Session (浏览器关闭后失效)",
                        "expires_timestamp": None,
                    }
        return None
