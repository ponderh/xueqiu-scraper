"""数据解析模块"""

import logging
import re
from typing import List, Optional

from .crawler import Post

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """清理文本，去除多余空白"""
    if not text:
        return ""

    # 去除多余空白
    text = re.sub(r"\s+", " ", text)
    # 去除首尾空白
    text = text.strip()
    return text


def parse_content(content: str) -> str:
    """解析帖子内容，处理HTML实体等"""
    if not content:
        return ""

    # 清理内容
    content = clean_text(content)

    # 处理雪球的股票符号，如 $万科A$
    content = re.sub(r"\$([^$]+)\$", r"【\1】", content)

    # 处理@提及
    content = re.sub(r"@(\w+)", r"@\1", content)

    # 处理话题
    content = re.sub(r"#([^#]+)#", r"【话题：\1】", content)

    return content


def parse_title(title: str) -> Optional[str]:
    """解析帖子标题"""
    if not title:
        return None

    title = clean_text(title)

    # 去除可能的特殊标记
    title = re.sub(r"^\[.*?\]\s*", "", title)

    return title if title else None


def parse_engagement(count_str: str) -> int:
    """解析互动数据（点赞、评论、转发数）"""
    if not count_str:
        return 0

    # 去除逗号
    count_str = count_str.replace(",", "")

    # 处理"万"单位
    if "万" in count_str:
        match = re.search(r"([\d.]+)万", count_str)
        if match:
            return int(float(match.group(1)) * 10000)

    # 提取数字
    match = re.search(r"(\d+)", count_str)
    if match:
        return int(match.group(1))

    return 0


def group_posts_by_user(posts: List[Post]) -> dict:
    """按用户分组帖子"""
    groups = {}

    for post in posts:
        user_name = post.user_name or f"用户{post.user_id}"
        if user_name not in groups:
            groups[user_name] = []
        groups[user_name].append(post)

    return groups


def get_user_post_summary(user_name: str, posts: List[Post]) -> str:
    """生成用户发帖摘要"""
    post_count = len(posts)
    total_likes = sum(p.likes for p in posts)
    total_comments = sum(p.comments for p in posts)

    summary = f"{user_name} 今日共发布 {post_count} 条帖子"
    if post_count > 0:
        summary += f"，获得 {total_likes} 点赞，{total_comments} 评论"

    return summary


def format_post_for_report(post: Post) -> str:
    """格式化帖子用于报告输出"""
    lines = []

    # 标题（如果有）
    if post.title:
        lines.append(f"【{post.title}】")

    # 内容
    content = parse_content(post.content)
    if content:
        lines.append(content)

    # 元信息
    meta_parts = []
    if post.created_at:
        meta_parts.append(post.created_at)
    if post.likes > 0:
        meta_parts.append(f"赞 {post.likes}")
    if post.comments > 0:
        meta_parts.append(f"评论 {post.comments}")
    if post.reposts > 0:
        meta_parts.append(f"转发 {post.reposts}")

    if meta_parts:
        lines.append(f"-- {', '.join(meta_parts)}")

    # 热门评论（如果有）
    if post.comments_list:
        lines.append("\n热门评论:")
        for i, comment in enumerate(post.comments_list[:3], 1):
            comment_text = clean_text(comment.get("text", ""))
            if comment_text:
                commenter = comment.get("user_name", "网友")
                lines.append(f"  {i}. {commenter}: {comment_text}")

    return "\n".join(lines)
