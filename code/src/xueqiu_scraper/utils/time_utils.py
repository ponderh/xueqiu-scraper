"""时间处理工具"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

logger = logging.getLogger(__name__)

# 北京时间时区
BJ_TIMEZONE = timezone(timedelta(hours=8))


def get_beijing_now() -> datetime:
    """获取当前北京时间"""
    return datetime.now(BJ_TIMEZONE)


def parse_xueqiu_time(time_str: str) -> Optional[datetime]:
    """
    解析雪球返回的时间字符串

    雪球可能返回的格式:
    - "今天 15:30"
    - "昨天 12:00"
    - "03-15 15:30"
    - "2024-03-15 15:30:30"
    - "2021-06-13 11:32" (从混合文本中提取)
    - 用户名+日期 如 "ponder2022-01-31 19:01" (需要提取日期部分)
    """
    if not time_str:
        return None

    now = get_beijing_now()
    today = now.date()

    try:
        # 首先尝试清理输入 - 提取可能的日期时间部分
        # 处理 "用户名2022-01-31 19:01" 格式
        import re as re_module

        # 提取类似 "2022-01-31 19:01" 或 "2022-01-31" 的模式
        date_match = re_module.search(r'(\d{4}-\d{2}-\d{2})\s*(\d{1,2}:\d{2})?', time_str)
        if date_match:
            date_str = date_match.group(1)
            time_str_part = date_match.group(2) or "00:00"
            try:
                dt = datetime.strptime(f"{date_str} {time_str_part}", "%Y-%m-%d %H:%M")
                dt = dt.replace(tzinfo=BJ_TIMEZONE)
                return dt
            except:
                pass

        # 完整日期格式: 2024-03-15 15:30:30
        if len(time_str) >= 19:
            return datetime.strptime(time_str[:19], "%Y-%m-%d %H:%M:%S")

        # 只有日期格式: 2024-03-15 或 2021-06-13
        if re_module.match(r"^\d{4}-\d{2}-\d{2}$", time_str.strip()):
            return datetime.strptime(time_str.strip(), "%Y-%m-%d").replace(tzinfo=BJ_TIMEZONE)

        # 短日期格式: 03-15 15:30
        if " " in time_str:
            parts = time_str.split(" ")
            date_part = parts[0]
            time_part = parts[1] if len(parts) > 1 else "00:00"

            # 检查日期部分是否是纯数字格式
            if re_module.match(r"^\d{1,2}-\d{1,2}$", date_part):
                month, day = map(int, date_part.split("-"))

                # 尝试确定年份
                if now.month < month or (now.month == month and now.day < day):
                    # 可能是去年
                    year = now.year - 1
                else:
                    year = now.year

                # 处理时间部分
                if ":" in time_part:
                    time_parts = time_part.split(":")
                    hour = int(time_parts[0]) if time_parts[0] else 0
                    minute = int(time_parts[1]) if len(time_parts) > 1 and time_parts[1] else 0
                    return datetime(year, month, day, hour, minute, tzinfo=BJ_TIMEZONE)
                else:
                    return datetime(year, month, day, 0, 0, tzinfo=BJ_TIMEZONE)

        # 今天/昨天格式: 今天 15:30 或 昨天 12:00
        if time_str.startswith("今天"):
            time_part = time_str[3:]
            hour, minute = map(int, time_part.split(":"))
            return datetime(
                today.year, today.month, today.day, hour, minute, tzinfo=BJ_TIMEZONE
            )

        if time_str.startswith("昨天"):
            time_part = time_str[2:]
            hour, minute = map(int, time_part.split(":"))
            yesterday = today - timedelta(days=1)
            return datetime(
                yesterday.year,
                yesterday.month,
                yesterday.day,
                hour,
                minute,
                tzinfo=BJ_TIMEZONE,
            )

    except Exception as e:
        logger.warning(f"解析时间失败: {time_str}, error: {e}")

    return None


def format_beijing_time(dt: datetime) -> str:
    """格式化时间为北京时间字符串

    格式: yyyy年mm月dd日 hh:mm:ss
    """
    if dt.tzinfo is None:
        # 假设是本地时间，转换为北京时间
        dt = dt.replace(tzinfo=BJ_TIMEZONE)
    else:
        # 转换为北京时间
        dt = dt.astimezone(BJ_TIMEZONE)

    return dt.strftime("%Y年%m月%d日 %H:%M:%S")


def is_today(dt: datetime) -> bool:
    """判断是否是今天"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BJ_TIMEZONE)
    dt_bj = dt.astimezone(BJ_TIMEZONE)
    return dt_bj.date() == get_beijing_now().date()


def is_yesterday(dt: datetime) -> bool:
    """判断是否是昨天"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BJ_TIMEZONE)
    dt_bj = dt.astimezone(BJ_TIMEZONE)
    yesterday = get_beijing_now().date() - timedelta(days=1)
    return dt_bj.date() == yesterday
