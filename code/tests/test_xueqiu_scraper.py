import pytest
import sys
from pathlib import Path

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from xueqiu_scraper.crawler import Post, User
from xueqiu_scraper.parser import group_posts_by_user, get_user_post_summary, format_post_for_report
from xueqiu_scraper.utils.time_utils import parse_xueqiu_time, is_today, format_beijing_time
from datetime import datetime, timezone


class TestPost:
    """测试Post数据模型"""

    def test_post_creation(self):
        """测试创建Post对象"""
        post = Post(
            post_id="12345",
            user_id="user001",
            user_name="测试用户",
            title="测试标题",
            content="这是测试内容",
            created_at="2026-03-16 10:00:00",
            likes=10,
            comments=5,
            reposts=2,
            url="https://xueqiu.com/status/12345"
        )
        assert post.post_id == "12345"
        assert post.user_name == "测试用户"
        assert post.likes == 10

    def test_post_with_group(self):
        """测试带分组的Post"""
        post = Post(
            post_id="12345",
            user_id="user001",
            user_name="测试用户",
            content="内容",
            group_name="AI"
        )
        assert post.group_name == "AI"


class TestUser:
    """测试User数据模型"""

    def test_user_creation(self):
        """测试创建User对象"""
        user = User(
            user_id="user001",
            screen_name="测试用户",
            followers_count=100
        )
        assert user.screen_name == "测试用户"
        assert user.followers_count == 100


class TestTimeUtils:
    """测试时间处理工具"""

    def test_parse_today(self):
        """测试解析"今天"时间"""
        result = parse_xueqiu_time("今天 15:30")
        assert result is not None
        assert result.hour == 15
        assert result.minute == 30

    def test_parse_yesterday(self):
        """测试解析"昨天"时间"""
        result = parse_xueqiu_time("昨天 12:00")
        assert result is not None
        assert result.hour == 12

    def test_parse_full_format(self):
        """测试解析完整日期格式"""
        result = parse_xueqiu_time("2026-03-16 10:30:45")
        assert result is not None
        assert result.year == 2026
        assert result.month == 3
        assert result.day == 16

    def test_parse_short_format(self):
        """测试解析短日期格式"""
        result = parse_xueqiu_time("03-16 10:30")
        assert result is not None
        assert result.month == 3
        assert result.day == 16

    def test_parse_none_input(self):
        """测试空输入"""
        result = parse_xueqiu_time("")
        assert result is None

    def test_format_beijing_time(self):
        """测试格式化北京时间"""
        # 北京时间 10:30:45 测试
        from datetime import timedelta
        bj_tz = timezone(timedelta(hours=8))
        dt = datetime(2026, 3, 16, 10, 30, 45, tzinfo=bj_tz)
        result = format_beijing_time(dt)
        assert "2026年03月16日" in result
        assert "10:30:45" in result


class TestParser:
    """测试解析器"""

    def test_group_posts_by_user(self):
        """测试按用户分组"""
        posts = [
            Post(post_id="1", user_id="u1", user_name="用户A", content="内容1"),
            Post(post_id="2", user_id="u1", user_name="用户A", content="内容2"),
            Post(post_id="3", user_id="u2", user_name="用户B", content="内容3"),
        ]
        groups = group_posts_by_user(posts)

        assert "用户A" in groups
        assert "用户B" in groups
        assert len(groups["用户A"]) == 2
        assert len(groups["用户B"]) == 1

    def test_get_user_post_summary(self):
        """测试用户摘要生成"""
        posts = [
            Post(post_id="1", user_id="u1", user_name="测试", content="内容1", likes=10, comments=5),
            Post(post_id="2", user_id="u1", user_name="测试", content="内容2", likes=20, comments=3),
        ]
        summary = get_user_post_summary("测试", posts)
        assert "2" in summary  # 2条帖子
        assert "30" in summary  # 30赞
        assert "8" in summary  # 8评论

    def test_format_post_for_report(self):
        """测试帖子格式化"""
        post = Post(
            post_id="123",
            user_id="u1",
            user_name="测试用户",
            title="测试标题",
            content="这是测试内容",
            created_at="2026年03月16日 10:30:00",
            likes=15,
            comments=8
        )
        result = format_post_for_report(post)
        assert "测试标题" in result or "这是测试内容" in result
        assert "15" in result
        assert "8" in result


class TestReporter:
    """测试报告生成器"""

    def test_strip_html_tags(self):
        """测试去除HTML标签"""
        from xueqiu_scraper.reporter import strip_html_tags

        # 测试链接标签
        text = '<a href="https://xueqiu.com">雪球</a>链接'
        result = strip_html_tags(text)
        assert "<a" not in result
        assert "雪球" in result

        # 测试图片标签
        text = '内容<img src="image.png">图片'
        result = strip_html_tags(text)
        assert "<img" not in result
        assert "[图片]" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
