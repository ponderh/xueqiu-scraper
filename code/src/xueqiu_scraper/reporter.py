"""报告生成模块"""

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict

from .crawler import Post
from .parser import (
    format_post_for_report,
    group_posts_by_user,
    get_user_post_summary,
)

logger = logging.getLogger(__name__)

# 尝试导入reportlab用于生成PDF
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        PageBreak,
        Table,
        TableStyle,
    )
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    # 注册中文字体
    try:
        # 尝试注册系统中的中文字体
        pdfmetrics.registerFont(TTFont("SimSun", "C:/Windows/Fonts/simsun.ttc"))  # 宋体
        pdfmetrics.registerFont(TTFont("MicrosoftYaHei", "C:/Windows/Fonts/msyh.ttc"))  # 微软雅黑
        pdfmetrics.registerFont(TTFont("SimHei", "C:/Windows/Fonts/simhei.ttf"))  # 黑体
        CHINESE_FONTS = ["SimSun", "MicrosoftYaHei", "SimHei"]
    except Exception as e:
        logger.warning(f"注册中文字体失败: {e}")
        CHINESE_FONTS = []

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    logger.warning("reportlab未安装，PDF生成功能不可用")
    CHINESE_FONTS = []


def generate_text_report(
    posts: List[Post],
    output_path: str = "output/report.txt",
    title: str = None,
) -> str:
    """生成纯文本报告

    Args:
        posts: 帖子列表
        output_path: 输出文件路径
        title: 报告标题（可选）

    Returns:
        报告文件路径
    """
    if not title:
        # 使用默认标题
        now = datetime.now()
        title = f"雪球动态 - {now.strftime('%Y年%m月%d日')}"

    lines = []

    # 报告头部
    lines.append("=" * 60)
    lines.append(title.center(60))
    lines.append("=" * 60)
    lines.append("")

    # 按用户分组
    user_groups = group_posts_by_user(posts)

    if not user_groups:
        lines.append("今日暂无更新")
    else:
        # 遍历每个用户的帖子
        for user_name, user_posts in user_groups.items():
            # 用户分组标题
            lines.append("-" * 40)
            lines.append(f"【{user_name}】")
            lines.append("-" * 40)

            # 用户摘要
            summary = get_user_post_summary(user_name, user_posts)
            lines.append(summary)
            lines.append("")

            # 该用户的帖子列表
            for i, post in enumerate(user_posts, 1):
                lines.append(f"--- 帖子 {i} ---")
                post_text = format_post_for_report(post)
                lines.append(post_text)
                lines.append("")

    # 每日统计
    lines.append("=" * 60)
    lines.append("【每日统计】")
    lines.append("=" * 60)

    total_posts = len(posts)
    total_likes = sum(p.likes for p in posts)
    total_comments = sum(p.comments for p in posts)
    total_reposts = sum(p.reposts for p in posts)
    user_count = len(user_groups)

    lines.append(f"发布用户数: {user_count}")
    lines.append(f"帖子总数: {total_posts}")
    lines.append(f"总点赞数: {total_likes}")
    lines.append(f"总评论数: {total_comments}")
    lines.append(f"总转发数: {total_reposts}")

    # 热门帖子 TOP 5
    if posts:
        lines.append("")
        lines.append("【热门帖子 TOP 5】")
        sorted_by_likes = sorted(posts, key=lambda p: p.likes, reverse=True)
        for i, post in enumerate(sorted_by_likes[:5], 1):
            lines.append(
                f"{i}. {post.user_name}: 赞{post.likes} "
                f"{post.title or post.content[:30]}..."
            )

    # 报告底部
    lines.append("")
    lines.append("=" * 60)
    lines.append(f"报告生成时间: {datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}")
    lines.append("=" * 60)

    # 写入文件
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    logger.info(f"报告已生成: {output_file}")
    return str(output_file)


def generate_simple_report(posts: List[Post]) -> str:
    """生成简单报告（直接返回文本）"""
    if not posts:
        return "今日暂无更新"

    user_groups = group_posts_by_user(posts)
    lines = []

    for user_name, user_posts in user_groups:
        lines.append(f"\n【{user_name}】- {len(user_posts)}条")
        for post in user_posts:
            preview = post.title or post.content[:50]
            lines.append(f"  - {preview} (赞{post.likes})")

    return "\n".join(lines)


def generate_grouped_report(
    posts: List[Post],
    output_path: str = "output/report.txt",
    title: str = None,
) -> str:
    """生成分组报告 - 按分组名作为章节

    Args:
        posts: 帖子列表
        output_path: 输出文件路径
        title: 报告标题（可选）

    Returns:
        报告文件路径
    """
    if not title:
        now = datetime.now()
        title = f"雪球动态 - {now.strftime('%Y年%m月%d日')}"

    lines = []

    # 报告头部
    lines.append("=" * 60)
    lines.append(title.center(60))
    lines.append("=" * 60)
    lines.append("")

    # 按分组+用户分组
    grouped_posts = group_posts_by_group_and_user(posts)

    if not grouped_posts:
        lines.append("今日暂无更新")
    else:
        # 按分组遍历
        for group_name, user_groups in grouped_posts.items():
            # 分组标题作为章节
            lines.append("")
            lines.append("=" * 60)
            lines.append(f"【{group_name}】")
            lines.append("=" * 60)
            lines.append("")

            # 遍历该分组下的每个用户
            for user_name, user_posts in user_groups.items():
                # 用户分组标题
                lines.append("-" * 40)
                lines.append(f"【{user_name}】")
                lines.append("-" * 40)

                # 用户摘要
                summary = get_user_post_summary(user_name, user_posts)
                lines.append(summary)
                lines.append("")

                # 该用户的帖子列表
                for i, post in enumerate(user_posts, 1):
                    lines.append(f"--- 帖子 {i} ---")
                    post_text = format_post_for_report(post)
                    lines.append(post_text)
                    lines.append("")

    # 每日统计
    lines.append("")
    lines.append("=" * 60)
    lines.append("【每日统计】")
    lines.append("=" * 60)

    total_posts = len(posts)
    total_likes = sum(p.likes for p in posts)
    total_comments = sum(p.comments for p in posts)
    total_reposts = sum(p.reposts for p in posts)

    # 统计各分组帖子数
    group_counts = {}
    for post in posts:
        group = post.group_name or "未分组"
        group_counts[group] = group_counts.get(group, 0) + 1

    user_count = len(set(p.user_name for p in posts))

    lines.append(f"发布用户数: {user_count}")
    lines.append(f"帖子总数: {total_posts}")
    lines.append(f"总点赞数: {total_likes}")
    lines.append(f"总评论数: {total_comments}")
    lines.append(f"总转发数: {total_reposts}")

    # 各分组统计
    lines.append("")
    lines.append("【各分组帖子数】")
    for group, count in sorted(group_counts.items(), key=lambda x: x[1], reverse=True):
        lines.append(f"  {group}: {count}条")

    # 热门帖子 TOP 5
    if posts:
        lines.append("")
        lines.append("【热门帖子 TOP 5】")
        sorted_by_likes = sorted(posts, key=lambda p: p.likes, reverse=True)
        for i, post in enumerate(sorted_by_likes[:5], 1):
            content_preview = (post.title or post.content)[:40]
            lines.append(
                f"{i}. {post.user_name}: 赞{post.likes} {content_preview}..."
            )

    # 报告底部
    lines.append("")
    lines.append("=" * 60)
    lines.append(f"报告生成时间: {datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}")
    lines.append("=" * 60)

    # 写入文件
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    logger.info(f"分组报告已生成: {output_file}")
    return str(output_file)


def group_posts_by_group_and_user(posts: List[Post]) -> Dict[str, Dict[str, List[Post]]]:
    """按分组和用户分组帖子"""
    result: Dict[str, Dict[str, List[Post]]] = {}

    for post in posts:
        # 获取分组名，如果没有则使用"未分组"
        group = post.group_name if post.group_name else "其他"

        if group not in result:
            result[group] = {}

        user_groups = result[group]

        if post.user_name not in user_groups:
            user_groups[post.user_name] = []

        user_groups[post.user_name].append(post)

    return result


def strip_html_tags(text: str) -> str:
    """去除HTML标签，保留纯文本"""
    # 去除<a>标签但保留文本
    text = re.sub(r'<a[^>]*>([^<]*)</a>', r'\1', text)
    # 去除<img>标签
    text = re.sub(r'<img[^>]*>', '[图片]', text)
    # 去除其他HTML标签
    text = re.sub(r'<[^>]+>', '', text)
    # 清理多余空白
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def generate_pdf_report(
    posts: List[Post],
    output_path: str = "output/report.pdf",
    title: str = None,
) -> str:
    """生成PDF报告

    Args:
        posts: 帖子列表
        output_path: 输出文件路径
        title: 报告标题（可选）

    Returns:
        报告文件路径
    """
    if not PDF_AVAILABLE:
        logger.error("PDF生成功能不可用，请安装reportlab: pip install reportlab")
        return ""

    if not title:
        now = datetime.now()
        title = f"雪球动态 - {now.strftime('%Y年%m月%d日')}"

    # 创建PDF文档
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_file),
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    # 故事列表（PDF内容）
    story = []

    # 样式
    styles = getSampleStyleSheet()

    # 选择中文字体
    font_name = CHINESE_FONTS[0] if CHINESE_FONTS else "Helvetica"

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=24,
        fontName=font_name,
        alignment=1,  # 居中
        spaceAfter=20,
    )

    heading_style = ParagraphStyle(
        "Heading1",
        parent=styles["Heading1"],
        fontSize=16,
        fontName=font_name,
        spaceBefore=20,
        spaceAfter=10,
        textColor=colors.HexColor("#1a1a1a"),
    )

    user_style = ParagraphStyle(
        "UserHeading",
        parent=styles["Heading2"],
        fontSize=14,
        fontName=font_name,
        spaceBefore=15,
        spaceAfter=8,
        textColor=colors.HexColor("#333333"),
    )

    post_title_style = ParagraphStyle(
        "PostTitle",
        parent=styles["Normal"],
        fontSize=11,
        fontName=font_name,
        spaceBefore=10,
        spaceAfter=5,
        textColor=colors.HexColor("#0066cc"),
    )

    normal_style = ParagraphStyle(
        "NormalText",
        parent=styles["Normal"],
        fontSize=10,
        fontName=font_name,
        spaceAfter=5,
        leading=14,
        textColor=colors.HexColor("#333333"),
    )

    stats_style = ParagraphStyle(
        "Stats",
        parent=styles["Normal"],
        fontSize=11,
        fontName=font_name,
        spaceBefore=30,
        spaceAfter=5,
        textColor=colors.HexColor("#666666"),
    )

    # 标题
    story.append(Paragraph(title, title_style))

    # 按分组+用户分组
    grouped_posts = group_posts_by_group_and_user(posts)

    if not grouped_posts:
        story.append(Paragraph("今日暂无更新", normal_style))
    else:
        # 按分组遍历
        for group_name, user_groups in grouped_posts.items():
            # 分组标题
            story.append(Paragraph(f"【{group_name}】", heading_style))

            # 遍历该分组下的每个用户
            for user_name, user_posts in user_groups.items():
                # 用户名
                story.append(Paragraph(f"【{user_name}】", user_style))

                # 用户统计
                total_likes = sum(p.likes for p in user_posts)
                total_comments = sum(p.comments for p in user_posts)
                story.append(
                    Paragraph(
                        f"今日发布 {len(user_posts)} 条帖子，赞 {total_likes}，评论 {total_comments}",
                        stats_style,
                    )
                )

                # 帖子列表
                for i, post in enumerate(user_posts, 1):
                    # 帖子标题（如果有）
                    if post.title:
                        story.append(
                            Paragraph(f"<b>帖子 {i}:</b> {post.title}", post_title_style)
                        )

                    # 帖子内容 - 去除HTML标签
                    content = strip_html_tags(post.content)
                    # 限制长度
                    if len(content) > 500:
                        content = content[:500] + "..."
                    story.append(Paragraph(content, normal_style))

                    # 时间和互动数据
                    time_text = post.created_at
                    if post.likes or post.comments:
                        time_text += f"   赞: {post.likes}   评论: {post.comments}"
                    story.append(Paragraph(time_text, normal_style))
                    story.append(Spacer(1, 10))

    # 统计部分
    story.append(Spacer(1, 20))
    story.append(Paragraph("=" * 40, normal_style))
    story.append(Paragraph("<b>每日统计</b>", heading_style))

    total_posts = len(posts)
    total_likes = sum(p.likes for p in posts)
    total_comments = sum(p.comments for p in posts)
    user_count = len(set(p.user_name for p in posts))

    story.append(Paragraph(f"发布用户数: {user_count}", normal_style))
    story.append(Paragraph(f"帖子总数: {total_posts}", normal_style))
    story.append(Paragraph(f"总点赞数: {total_likes}", normal_style))
    story.append(Paragraph(f"总评论数: {total_comments}", normal_style))

    # 热门帖子
    if posts:
        story.append(Spacer(1, 15))
        story.append(Paragraph("<b>热门帖子 TOP 5</b>", heading_style))
        sorted_by_likes = sorted(posts, key=lambda p: p.likes, reverse=True)
        for i, post in enumerate(sorted_by_likes[:5], 1):
            content_preview = strip_html_tags(post.title or post.content)[:40]
            story.append(
                Paragraph(
                    f"{i}. {post.user_name}: 赞{post.likes} - {content_preview}...",
                    normal_style,
                )
            )

    # 生成PDF
    doc.build(story)

    logger.info(f"PDF报告已生成: {output_file}")
    return str(output_file)
