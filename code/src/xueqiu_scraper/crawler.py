"""爬虫核心模块"""

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
from urllib.parse import urljoin

from .utils.browser import BrowserManager, get_browser
from .utils.time_utils import parse_xueqiu_time, is_today, format_beijing_time

logger = logging.getLogger(__name__)


@dataclass
class Post:
    """帖子数据模型"""

    post_id: str
    user_id: str
    user_name: str
    title: Optional[str] = None
    content: str = ""
    created_at: str = ""
    created_at_dt: Optional[datetime] = None  # 用于排序
    likes: int = 0
    comments: int = 0
    reposts: int = 0
    comments_list: List[dict] = field(default_factory=list)
    url: str = ""
    group_name: str = ""  # 所属分组


@dataclass
class User:
    """用户数据模型"""

    user_id: str
    screen_name: str
    followers_count: int = 0


class XueqiuCrawler:
    """雪球爬虫"""

    BASE_URL = "https://xueqiu.com"

    def __init__(
        self,
        headless: bool = True,
        cookies_path: str = "cookies.json",
    ):
        self.headless = headless
        self.cookies_path = cookies_path
        self.browser: Optional[BrowserManager] = None

    async def init(self):
        """初始化爬虫"""
        self.browser = await get_browser(
            headless=self.headless, cookies_path=self.cookies_path
        )

    async def close(self):
        """关闭爬虫"""
        if self.browser:
            await self.browser.save_cookies()
            await self.browser.close()

    async def check_login_status(self) -> bool:
        """检查登录状态"""
        logger.info("检查登录状态...")

        await self.browser.navigate(self.BASE_URL)
        await asyncio.sleep(2)

        # 检查是否显示登录按钮（未登录）
        login_btn = await self.browser.page.query_selector(
            'a[href*="login"], a.login-btn'
        )

        if login_btn:
            logger.warning("未检测到登录状态，请先登录雪球")
            return False

        logger.info("登录状态正常")
        return True

    async def get_following_users(self) -> List[User]:
        """获取关注用户列表 - 从首页关注标签获取"""
        logger.info("获取关注用户列表...")

        # 访问雪球首页
        await self.browser.navigate(f"{self.BASE_URL}/")
        await asyncio.sleep(3)

        # 点击"关注"标签
        logger.info("点击关注标签...")
        try:
            await self.browser.page.click('a:has-text("关注"), .nav-item:has-text("关注")')
            await asyncio.sleep(2)
        except Exception as e:
            logger.debug(f"点击关注标签失败: {e}")

        # 等待页面加载
        await asyncio.sleep(2)

        # 获取组名列表
        group_names = await self._extract_group_names()
        logger.info(f"获取到 {len(group_names)} 个分组: {group_names}")

        # 从每个组获取用户和帖子
        users = []
        for group_name in group_names:
            group_users = await self._extract_users_from_group(group_name)
            users.extend(group_users)
            logger.info(f"分组 '{group_name}' 获取到 {len(group_users)} 个用户")

        if not users:
            # 备用：从页面提取任何可能的用户
            logger.warning("从分组未获取到用户，尝试从页面提取...")
            users = await self._extract_users_from_page()

        # 去重
        seen_ids = set()
        unique_users = []
        for u in users:
            if u.user_id not in seen_ids:
                seen_ids.add(u.user_id)
                unique_users.append(u)

        logger.info(f"共获取到 {len(unique_users)} 个关注用户")
        return unique_users

    async def _extract_group_names(self) -> List[str]:
        """提取分组名称"""
        try:
            group_names = await self.browser.page.evaluate("""
                () => {
                    const groups = [];
                    // 查找关注页面中的分组元素
                    const selectors = [
                        '.group-item',
                        '.friend-group',
                        '[class*="group"]',
                        '.tab-item',
                        'a[href*="circle"]'
                    ];

                    for (const sel of selectors) {
                        document.querySelectorAll(sel).forEach(el => {
                            const text = el.textContent.trim();
                            if (text && text.length < 20 && !groups.includes(text)) {
                                groups.push(text);
                            }
                        });
                    }
                    return groups;
                }
            """)
            return group_names or []
        except Exception as e:
            logger.debug(f"提取分组失败: {e}")
            return []

    async def _extract_users_from_group(self, group_name: str) -> List[User]:
        """从特定分组提取发帖用户"""
        try:
            # 点击分组名称
            clicked = await self.browser.page.evaluate(f"""
                () => {{
                    const items = document.querySelectorAll('.group-item, .friend-group, [class*="group"], .tab-item, .nav-item');
                    for (const item of items) {{
                        if (item.textContent.includes('{group_name}')) {{
                            item.click();
                            return true;
                        }}
                    }}
                    return false;
                }}
            """)

            if clicked:
                await asyncio.sleep(3)

            # 等待帖子加载
            await asyncio.sleep(2)

            # 从分组帖子中提取发帖用户
            user_data = await self.browser.page.evaluate("""
                () => {
                    const users = [];
                    const seen = new Set();

                    // 从帖子元素中提取作者信息
                    const selectors = [
                        '.timeline-item',
                        '.status-item',
                        '.article-item',
                        '[class*="item"]',
                        '.post',
                        '.tweet'
                    ];

                    selectors.forEach(sel => {
                        document.querySelectorAll(sel).forEach(el => {
                            // 查找作者名
                            const authorSelectors = [
                                '.author-name',
                                '.user-name',
                                '.name',
                                'a[href*="/u/"]',
                                '[class*="author"]',
                                '[class*="user"]'
                            ];

                            for (const authSel of authorSelectors) {
                                const authorEl = el.querySelector(authSel);
                                if (authorEl) {
                                    const href = authorEl.href || authorEl.getAttribute('href') || '';
                                    const match = href.match(/\\/u\\/(\\d+)/);
                                    const userId = match ? match[1] : null;
                                    const name = (authorEl.textContent || '').trim();

                                    if (userId && name && !seen.has(userId)) {
                                        seen.add(userId);
                                        users.push({user_id: userId, screen_name: name});
                                        break;
                                    }
                                }
                            }
                        });
                    });

                    return users;
                }
            """)

            return [
                User(user_id=u.get("user_id", ""), screen_name=u.get("screen_name", ""))
                for u in user_data
            ]
        except Exception as e:
            logger.debug(f"从分组提取用户失败: {e}")
            return []

    async def _extract_users_from_page(self) -> List[User]:
        """从当前页面提取用户信息"""
        try:
            # 使用更通用的选择器
            user_data = await self.browser.page.evaluate("""
                () => {
                    const users = [];
                    // 从多种可能的元素中提取用户
                    const selectors = [
                        'a[href*="/u/"]',
                        '.user-name',
                        '.author-name',
                        '.stock_name a',
                        '.quote_link'
                    ];

                    const seen = new Set();

                    selectors.forEach(sel => {
                        document.querySelectorAll(sel).forEach(el => {
                            const href = el.href || el.getAttribute('href') || '';
                            const match = href.match(/\\/u\\/(\\d+)/);
                            if (match) {
                                const userId = match[1];
                                const name = (el.textContent || '').trim();
                                if (userId && name && !seen.has(userId) && name.length < 20) {
                                    seen.add(userId);
                                    users.push({user_id: userId, screen_name: name});
                                }
                            }
                        });
                    });

                    return users;
                }
            """)
            if user_data:
                return [User(user_id=u.get("user_id", ""), screen_name=u.get("screen_name", "")) for u in user_data]
            return []
        except Exception as e:
            logger.debug(f"提取用户失败: {e}")
            return []

    async def _get_following_from_api(self) -> List[dict]:
        """从API获取关注列表"""
        try:
            # 使用page.evaluate中的fetch调用API
            result = await self.browser.page.evaluate("""
                async () => {
                    try {
                        const response = await fetch('/service/friendships/followings');
                        const data = await response.json();
                        return data;
                    } catch (e) {
                        return null;
                    }
                }
            """)

            if result and result.get("data"):
                return [
                    {"user_id": str(u["id"]), "screen_name": u["screen_name"]}
                    for u in result["data"]
                ]
        except Exception as e:
            logger.warning(f"API获取关注列表失败: {e}")

        return []

    async def _get_following_groups(self) -> List[dict]:
        """从API获取关注分组列表"""
        try:
            # 调用分组API获取分组名称
            result = await self.browser.page.evaluate("""
                async () => {
                    try {
                        const response = await fetch('/friendships/groups.json', {
                            credentials: 'include',
                            headers: {
                                'Accept': 'application/json',
                                'Referer': 'https://xueqiu.com/'
                            }
                        });
                        const data = await response.json();
                        console.log('Groups API response:', JSON.stringify(data));
                        return { success: true, data: data };
                    } catch (e) {
                        console.error('Groups API error:', e.message);
                        return { success: false, error: e.message };
                    }
                }
            """)

            if result and result.get("success"):
                groups_data = result.get("data", {})
                logger.info(f"分组API返回数据: {json.dumps(groups_data, ensure_ascii=False)[:500]}")
                # 解析分组数据
                groups = []
                if isinstance(groups_data, list):
                    # API直接返回数组格式
                    for g in groups_data:
                        groups.append({
                            "id": g.get("id", ""),
                            "name": g.get("name", ""),
                            "user_count": g.get("member_count", 0)
                        })
                elif isinstance(groups_data, dict):
                    if groups_data.get("groups"):
                        for g in groups_data["groups"]:
                            groups.append({
                                "id": g.get("id", ""),
                                "name": g.get("name", ""),
                                "user_count": g.get("user_count", 0)
                            })
                    elif groups_data.get("list"):
                        # 另一种可能的数据格式
                        for g in groups_data["list"]:
                            groups.append({
                                "id": g.get("id", ""),
                                "name": g.get("name", ""),
                                "user_count": g.get("user_count", 0)
                            })
                logger.info(f"从API获取到 {len(groups)} 个分组")
                # 过滤掉"全部"分组
                groups = [g for g in groups if g.get("name") != "全部"]
                logger.info(f"过滤'全部'后剩余 {len(groups)} 个分组")
                return groups
            else:
                logger.warning(f"获取分组失败: {result.get('error')}")

        except Exception as e:
            logger.warning(f"API获取分组列表失败: {e}")

        return []

    async def _get_timeline_from_api(self, max_pages: int = 10) -> List[Post]:
        """从API获取关注动态 - 支持分页获取更多帖子"""
        try:
            # 首先确保在雪球首页
            await self.browser.navigate(self.BASE_URL)
            await asyncio.sleep(2)

            logger.info(f"正在调用时间线API (最多获取 {max_pages} 页)...")

            all_posts = []
            max_posts_per_page = 50  # 每页最多50条

            for page in range(1, max_pages + 1):
                logger.info(f"正在获取第 {page} 页...")

                # 使用fetch API调用分页接口
                result = await self.browser.page.evaluate(f"""
                    async () => {{
                        try {{
                            const response = await fetch('/statuses/home_timeline.json?page={page}&size={max_posts_per_page}', {{
                                credentials: 'include',
                                headers: {{
                                    'Accept': 'application/json',
                                }}
                            }});

                            if (response.ok) {{
                                const data = await response.json();
                                return {{ success: true, data: data }};
                            }} else {{
                                return {{ success: false, error: 'HTTP ' + response.status }};
                            }}
                        }} catch(e) {{
                            return {{ success: false, error: e.message }};
                        }}
                    }}
                """)

                if not result.get("success"):
                    logger.warning(f"第 {page} 页获取失败: {result.get('error')}")
                    break

                data = result.get("data", [])

                # 检查返回格式
                items = []
                if isinstance(data, list):
                    items = data
                    logger.info(f"第 {page} 页返回 {len(items)} 条数据")
                elif isinstance(data, dict):
                    if data.get("list"):
                        items = data["list"]
                    elif data.get("data") and isinstance(data["data"], list):
                        items = data["data"]

                if not items:
                    logger.info(f"第 {page} 页无数据，停止获取")
                    break

                # 处理当前页的帖子
                page_posts = []
                for item in items:
                    # 解析时间
                    created_at = ""
                    created_at_dt = None
                    time_str = item.get("created_at", 0)

                    if time_str:
                        try:
                            ts = int(time_str)
                            if ts > 1000000000000:  # 毫秒时间戳
                                ts = ts // 1000
                            dt = datetime.fromtimestamp(ts)
                            created_at = format_beijing_time(dt)
                            created_at_dt = dt
                        except Exception as te:
                            logger.debug(f"时间解析失败: {te}")

                    # 筛选当天帖子
                    if created_at_dt and not is_today(created_at_dt):
                        continue

                    # 获取用户信息
                    user_info = item.get("user", {})
                    user_id = str(user_info.get("id", "")) if isinstance(user_info, dict) else ""
                    user_name = user_info.get("screen_name", "") if isinstance(user_info, dict) else ""

                    post = Post(
                        post_id=str(item.get("id", "")),
                        user_id=user_id,
                        user_name=user_name,
                        title=item.get("title"),
                        content=item.get("text", ""),
                        created_at=created_at,
                        created_at_dt=created_at_dt,
                        likes=item.get("like_count", 0) or 0,
                        comments=item.get("reply_count", 0) or 0,
                        reposts=item.get("repost_count", 0) or 0,
                        url=f"{self.BASE_URL}/status/{item.get('id', '')}",
                    )
                    page_posts.append(post)

                if not page_posts:
                    logger.info("后面页面没有当天帖子，停止获取")
                    break

                all_posts.extend(page_posts)
                logger.info(f"第 {page} 页获取到 {len(page_posts)} 条当天帖子，累计 {len(all_posts)} 条")

                # 避免请求过快
                await asyncio.sleep(0.5)

            logger.info(f"从API共获取 {len(all_posts)} 条当天帖子")
            return all_posts

        except Exception as e:
            logger.warning(f"API获取动态失败: {e}")

        return []

    async def crawl_user_posts(self, user_id: str) -> List[Post]:
        """爬取单个用户的帖子"""
        logger.info(f"爬取用户 {user_id} 的帖子...")

        # 访问用户主页
        await self.browser.navigate(f"{self.BASE_URL}/u/{user_id}")
        await asyncio.sleep(3)

        # 滚动加载更多帖子
        for _ in range(3):
            await self.browser.scroll_down(1000)
            await asyncio.sleep(1)

        # 提取帖子数据
        posts = await self._extract_posts(user_id)

        # 保存列表页URL用于返回
        list_page_url = self.browser.page.url

        # 处理帖子内容
        for post in posts:
            need_detail_page = False

            # 情况1: 有标题的帖子 - 访问详情页获取完整内容
            if post.title:
                logger.info(f"帖子 {post.post_id} 包含标题，访问详情页获取完整内容...")
                need_detail_page = True

            # 情况2: 内容被截断 - 访问详情页展开内容
            elif self._is_content_truncated(post.content):
                logger.info(f"帖子 {post.post_id} 内容可能被截断，尝试获取完整内容...")
                need_detail_page = True

            # 根据需要访问详情页
            if need_detail_page and post.url:
                full_content = await self._expand_post_content(post.url)
                if full_content:
                    post.content = full_content

                # 返回列表页继续处理其他帖子
                await self.browser.navigate(list_page_url)
                await asyncio.sleep(1)
                # 更新列表页URL
                list_page_url = self.browser.page.url

            # 爬取热门评论
            if post.comments > 0:
                logger.info(f"爬取帖子 {post.post_id} 的热门评论...")
                comments = await self._crawl_post_comments(post.post_id)
                if comments:
                    post.comments_list = comments

        logger.info(f"用户 {user_id} 获取到 {len(posts)} 条帖子")
        return posts

    def _is_content_truncated(self, content: str) -> bool:
        """检测内容是否被截断"""
        if not content:
            return False

        # 雪球截断内容通常以"展开全文"或类似提示结尾
        truncated_patterns = [
            "...展开全文",
            "...全文",
            "查看详情",
            "展开更多",
            "展开阅读全文",
            "显示全部",
        ]

        content_lower = content.lower()
        for pattern in truncated_patterns:
            if pattern in content or pattern.lower() in content_lower:
                return True

        # 检查是否有省略号结尾（可能表示截断）
        if content.rstrip().endswith("..."):
            return True

        # 内容长度过短也可能表示截断（但需要是长帖子才检查）
        if len(content) < 50:
            return False  # 太短的内容不一定是截断

        return False

    async def _expand_post_content(self, post_url: str) -> Optional[str]:
        """展开帖子内容获取完整版本"""
        if not post_url:
            return None

        try:
            # 访问帖子详情页
            full_url = post_url if post_url.startswith("http") else urljoin(self.BASE_URL, post_url)
            await self.browser.navigate(full_url)
            await asyncio.sleep(2)

            # 尝试点击展开按钮
            await self._click_expand_button()

            # 获取完整内容
            content = await self.browser.page.evaluate("""
                () => {
                    // 尝试多种选择器获取正文内容
                    const selectors = [
                        '.article__content',
                        '.detail-content',
                        '.post-content',
                        '.content',
                        'article',
                        '[class*="content"]'
                    ];

                    for (const sel of selectors) {
                        const el = document.querySelector(sel);
                        if (el && el.textContent.trim().length > 0) {
                            return el.textContent.trim();
                        }
                    }
                    return '';
                }
            """)

            return content if content else None

        except Exception as e:
            logger.warning(f"展开帖子内容失败: {e}")
            return None

    async def _click_expand_button(self):
        """点击展开按钮"""
        # 使用JavaScript查找并点击包含"展开"文本的按钮
        try:
            clicked = await self.browser.page.evaluate("""
                () => {
                    // 查找所有可能包含展开文本的元素
                    const selectors = [
                        '.expand',
                        '[class*="expand"]',
                        '[class*="展开"]',
                        'a[class*="btn"]',
                        'button'
                    ];

                    const expandTexts = ['展开全文', '展开', '查看详情', '展开更多'];

                    for (const sel of selectors) {
                        const elements = document.querySelectorAll(sel);
                        for (const el of elements) {
                            const text = el.textContent || '';
                            if (expandTexts.some(t => text.includes(t))) {
                                el.click();
                                return true;
                            }
                        }
                    }
                    return false;
                }
            """)
            if clicked:
                await asyncio.sleep(1)
        except Exception as e:
            logger.debug(f"点击展开按钮失败: {e}")

    async def _crawl_post_comments(self, post_id: str) -> List[dict]:
        """爬取帖子的热门评论"""
        try:
            # 使用Playwright API请求评论
            async with self.browser.page.request.get(
                f"{self.BASE_URL}/statuses/comments.json?id={post_id}&page=1&size=5"
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    if data and data.get("data"):
                        comments = []
                        for c in data["data"]:
                            comments.append({
                                "user_name": c.get("user", {}).get("screen_name", ""),
                                "text": c.get("text", ""),
                                "created_at": c.get("created_at", ""),
                                "likes": c.get("likes", 0),
                            })
                        return comments
        except Exception as e:
            logger.debug(f"爬取评论失败: {e}")
        return []

    async def _extract_posts(self, user_id: str) -> List[Post]:
        """从页面提取帖子数据"""
        posts = []

        # 使用JavaScript提取帖子 - 针对雪球优化
        post_data = await self.browser.page.evaluate("""
            () => {
                const posts = [];
                // 雪球的帖子容器选择器
                const containers = document.querySelectorAll('.timeline-item, .status-item, .article-item, [class*="item"], [class*="tweet"], .post');

                containers.forEach(el => {
                    // 查找内容区域
                    const contentEl = el.querySelector('.content, article, .article-content, .text, [class*="content"]');
                    // 查找标题
                    const titleEl = el.querySelector('.title, h3, [class*="title"], a[href*="/p/"]');
                    // 查找时间
                    const timeEl = el.querySelector('.time, .created_at, [class*="time"], .date, [class*="date"]');
                    // 查找链接
                    const linkEl = el.querySelector('a[href*="/status/"], a[href*="/p/"], a[href*="/sq/"]');

                    // 提取内容
                    let content = '';
                    let title = '';

                    if (contentEl) {
                        content = contentEl.textContent.trim();
                    }

                    if (titleEl) {
                        title = titleEl.textContent.trim();
                        // 如果标题也是链接，获取链接
                        if (titleEl.tagName === 'A') {
                            const href = titleEl.getAttribute('href');
                            if (href) {
                                const match = href.match(/\\/(?:status|p)\\/(\\d+)/);
                                if (match) {
                                    // 已经有帖子ID了
                                }
                            }
                        }
                    }

                    // 从链接提取帖子ID
                    let postId = '';
                    if (linkEl) {
                        const href = linkEl.getAttribute('href') || '';
                        const match = href.match(/\\/(?:status|p)\\/(\\d+)/);
                        if (match) {
                            postId = match[1];
                        }
                    }

                    // 提取时间 - 只提取真正的时间元素
                    let time = '';
                    if (timeEl) {
                        const timeText = timeEl.textContent.trim();
                        // 检查是否像时间格式
                        if (timeText.match(/\\d{1,2}:\\d{2}/) ||
                            timeText.match(/\\d{1,2}月\\d{1,2}/) ||
                            timeText.match(/\\d{4}-\\d{2}-\\d{2}/) ||
                            timeText.includes('今天') ||
                            timeText.includes('昨天')) {
                            time = timeText;
                        }
                    }

                    // 提取互动数据
                    const getCount = (cls) => {
                        const el2 = el.querySelector(cls);
                        if (!el2) return '0';
                        const txt = el2.textContent || '';
                        const m = txt.match(/\\d+/);
                        return m ? m[0] : '0';
                    };

                    const likes = getCount('[class*="like"], [class*="up"], .like-count');
                    const comments = getCount('[class*="comment"], [class*="reply"], .reply-count');
                    const reposts = getCount('[class*="repost"], [class*="share"], .share-count');

                    if (postId || content) {
                        posts.push({
                            post_id: postId || 'unknown_' + posts.length,
                            title: title,
                            content: content.substring(0, 500), // 限制长度
                            time: time,
                            url: linkEl ? linkEl.getAttribute('href') : '',
                            likes: parseInt(likes) || 0,
                            comments: parseInt(comments) || 0,
                            reposts: parseInt(reposts) || 0
                        });
                    }
                });

                return posts;
            }
        """)

        logger.debug(f"提取到 {len(post_data)} 条原始帖子数据")

        for p in post_data:
            # 解析时间
            created_at = ""
            created_at_dt = None
            time_str = p.get("time", "")

            if time_str:
                dt = parse_xueqiu_time(time_str)
                if dt:
                    created_at = format_beijing_time(dt)
                    created_at_dt = dt
                    logger.debug(f"帖子时间解析成功: {time_str} -> {created_at}")

                    # 筛选当天帖子
                    if not is_today(dt):
                        logger.debug(f"跳过非当天帖子: {time_str}")
                        continue
            else:
                # 没有时间信息的帖子也保留
                logger.debug("帖子无时间信息，保留")
                pass

            post = Post(
                post_id=p["post_id"],
                user_id=user_id,
                user_name=p.get("user_name", ""),
                title=p.get("title"),
                content=p.get("content", ""),
                created_at=created_at,
                created_at_dt=created_at_dt,
                likes=int(p.get("likes", 0)),
                comments=int(p.get("comments", 0)),
                reposts=int(p.get("reposts", 0)),
                url=urljoin(self.BASE_URL, p.get("url", "")),
            )
            posts.append(post)

        return posts

    async def crawl_today_posts(self) -> List[Post]:
        """爬取所有关注用户的当天帖子"""
        logger.info("开始爬取当天帖子...")

        # 方法1: 优先从API获取关注动态 (最可靠)
        logger.info("尝试从API获取关注动态 (最多10页)...")
        posts = await self._get_timeline_from_api(max_pages=10)

        if posts:
            logger.info(f"从API获取到 {len(posts)} 条当天帖子")
            posts.sort(key=lambda p: p.created_at_dt or datetime.min, reverse=True)
            return posts

        # 方法2: 尝试从关注分页标签获取不同分组的帖子
        logger.info("API获取失败，尝试从关注分页标签获取帖子...")
        posts = await self._crawl_following_tabs()

        if posts and len(posts) >= 10:
            logger.info(f"从关注分页标签获取到 {len(posts)} 条当天帖子")
            posts.sort(key=lambda p: p.created_at_dt or datetime.min, reverse=True)
            return posts

        # 方法3: 直接从关注信息流页面爬取
        logger.info("尝试从关注信息流页面直接爬取...")
        posts = await self._crawl_following_feed()

        if posts:
            logger.info(f"从关注信息流获取到 {len(posts)} 条帖子")
            posts.sort(key=lambda p: p.created_at_dt or datetime.min, reverse=True)
            return posts

        # 方法4: 如果信息流为空，尝试获取关注用户列表
        logger.warning("关注信息流未获取到帖子，尝试获取关注用户列表...")
        users = await self.get_following_users()

        if not users:
            logger.warning("未获取到关注用户列表")
            return []

        # 爬取每个用户的帖子
        all_posts = []
        for i, user in enumerate(users):
            logger.info(f"进度: {i+1}/{len(users)} - 爬取用户: {user.screen_name}")

            try:
                posts = await self.crawl_user_posts(user.user_id)
                for post in posts:
                    post.user_name = user.screen_name
                all_posts.extend(posts)
            except Exception as e:
                logger.error(f"爬取用户 {user.screen_name} 失败: {e}")
                continue

        # 按时间倒序排列
        all_posts.sort(key=lambda p: p.created_at_dt or datetime.min, reverse=True)

        logger.info(f"共获取 {len(all_posts)} 条当天帖子")
        return all_posts

    async def _crawl_following_tabs(self) -> List[Post]:
        """通过点击各分组标签获取不同分组的帖子"""
        all_posts = []
        seen_post_ids = set()

        try:
            # 访问关注页面
            await self.browser.navigate(f"{self.BASE_URL}/")
            await asyncio.sleep(3)

            # 点击"关注"标签
            logger.info("点击关注标签...")
            try:
                await self.browser.page.click('a:has-text("关注"), .nav-item:has-text("关注")')
                await asyncio.sleep(3)
            except Exception as e:
                logger.debug(f"点击关注标签失败: {e}")

            # 获取关注分组
            logger.info("获取关注分组列表...")
            groups = await self._get_following_groups()

            if not groups:
                logger.warning("未获取到分组列表")
                return []

            logger.info(f"获取到 {len(groups)} 个分组: {[g.get('name', '') for g in groups]}")

            # 遍历每个分组，点击并提取帖子
            for group in groups:
                group_name = group.get("name", "")

                logger.info(f"正在获取分组 '{group_name}' 的帖子...")

                try:
                    # 点击分组标签
                    # 使用JavaScript点击，因为CSS选择器可能不精确
                    clicked = await self.browser.page.evaluate(f"""
                        () => {{
                            // 查找包含文本的元素
                            const allElements = document.querySelectorAll('*');
                            for (const el of allElements) {{
                                if (el.textContent === '{group_name}' && (el.tagName === 'A' || el.tagName === 'SPAN' || el.classList.contains('item'))) {{
                                    el.click();
                                    return true;
                                }}
                            }}
                            return false;
                        }}
                    """)

                    if clicked:
                        await asyncio.sleep(2)  # 等待内容加载
                        # 滚动加载更多内容
                        for _ in range(3):
                            await self.browser.scroll_down(500)
                            await asyncio.sleep(0.5)

                    # 提取帖子数据
                    posts_data = await self.browser.page.evaluate("""
                        () => {
                            const posts = [];
                            // 尝试多种选择器来获取雪球的帖子
                            const containers = document.querySelectorAll('.status-item, .article-item, .timeline_item, .stock_home_item, [class*="item_"]');

                            containers.forEach(item => {{
                                try {{
                                    // 提取用户信息
                                    let userEl = item.querySelector('.user, .name, [class*="user"], a[href*="/u/"]');
                                    let userName = userEl ? userEl.textContent.trim() : '';

                                    // 提取内容
                                    let contentEl = item.querySelector('.content, .text, .article_content, [class*="content"]');
                                    let content = contentEl ? contentEl.textContent.trim() : item.innerText.trim();

                                    // 提取时间
                                    let timeEl = item.querySelector('.time, .date, [class*="time"]');
                                    let time = timeEl ? timeEl.textContent.trim() : '';

                                    if (content && content.length > 10) {{
                                        posts.push({{
                                            user: userName,
                                            content: content.substring(0, 500),
                                            time: time
                                        }});
                                    }}
                                }} catch(e) {{}}
                            }});
                            return posts;
                        }
                    """)

                    if posts_data and len(posts_data) > 0:
                        logger.info(f"从分组 '{group_name}' 获取到 {len(posts_data)} 条内容")
                        # 解析并添加帖子
                        for pd in posts_data:
                            post = Post(
                                post_id="",
                                user_id="",
                                user_name=pd.get("user", ""),
                                title="",
                                content=pd.get("content", ""),
                                created_at=pd.get("time", ""),
                                created_at_dt=None,
                                likes=0,
                                comments=0,
                                reposts=0,
                                url="",
                            )
                            all_posts.append(post)

                    await asyncio.sleep(1)

                except Exception as e:
                    logger.debug(f"分组 '{group_name}' 处理失败: {e}")
                    continue

            logger.info(f"从关注分组共获取 {len(all_posts)} 条帖子")

        except Exception as e:
            logger.warning(f"从关注分页标签获取帖子失败: {e}")

        return all_posts

    async def _crawl_following_feed(self) -> List[Post]:
        """直接从关注信息流爬取帖子"""
        try:
            # 访问关注信息流页面
            await self.browser.navigate(f"{self.BASE_URL}/")
            await asyncio.sleep(3)

            # 点击"关注"标签
            logger.info("点击关注标签...")
            try:
                await self.browser.page.click('a:has-text("关注"), .nav-item:has-text("关注")')
                await asyncio.sleep(3)
            except Exception as e:
                logger.debug(f"点击关注标签失败: {e}")

            # 滚动加载更多帖子
            for i in range(5):
                logger.info(f"滚动第 {i+1} 次...")
                await self.browser.scroll_down(1000)
                await asyncio.sleep(1)

            # 从页面提取帖子和作者信息
            post_data = await self.browser.page.evaluate("""
                () => {
                    const posts = [];
                    // 查找所有帖子容器 - 使用更通用的选择器
                    const containers = document.querySelectorAll('.timeline-item, .status-item, .article-item, [class*="item"], [class*="tweet"], .post, .stock_item, .quote-item');

                    containers.forEach(el => {
                        try {
                            // 查找作者信息
                            let authorName = '';
                            let authorId = '';
                            const authorSelectors = [
                                '.author-name',
                                '.user-name',
                                '.name',
                                '[class*="author"]',
                                'a[href*="/u/"]'
                            ];

                            for (const sel of authorSelectors) {
                                const authorEl = el.querySelector(sel);
                                if (authorEl) {
                                    const href = authorEl.href || authorEl.getAttribute('href') || '';
                                    const match = href.match(/\\/u\\/(\\d+)/);
                                    if (match) {
                                        authorId = match[1];
                                        authorName = (authorEl.textContent || '').trim().split('\\n')[0].trim();
                                        break;
                                    }
                                }
                            }

                            // 如果没找到，尝试从其他链接获取
                            if (!authorId) {
                                const allLinks = el.querySelectorAll('a[href*="/u/"]');
                                for (const link of allLinks) {
                                    const href = link.getAttribute('href') || '';
                                    const match = href.match(/\\/u\\/(\\d+)/);
                                    if (match) {
                                        authorId = match[1];
                                        authorName = (link.textContent || '').trim();
                                        break;
                                    }
                                }
                            }

                            // 查找内容
                            let content = '';
                            const contentSelectors = [
                                '.content',
                                'article',
                                '.article-content',
                                '.text',
                                '[class*="content"]',
                                '.stock_text'
                            ];
                            for (const sel of contentSelectors) {
                                const contentEl = el.querySelector(sel);
                                if (contentEl) {
                                    content = contentEl.textContent.trim();
                                    break;
                                }
                            }

                            // 查找时间 - 更精确的选择器
                            let time = '';
                            const timeEl = el.querySelector('.time, .created_at, [class*="time"], .date, [class*="date"], .timestamp, [class*="timestamp"]');
                            if (timeEl) {
                                const timeText = timeEl.textContent.trim();
                                // 检查是否像时间格式
                                if (timeText.match(/\\d{1,2}:\\d{2}/) ||
                                    timeText.match(/\\d{1,2}月\\d{1,2}/) ||
                                    timeText.match(/\\d{4}-\\d{2}-\\d{2}/) ||
                                    timeText.includes('今天') ||
                                    timeText.includes('昨天')) {
                                    time = timeText;
                                }
                            }

                            // 查找帖子链接
                            let postId = '';
                            let postUrl = '';
                            const linkSelectors = [
                                'a[href*="/status/"]',
                                'a[href*="/p/"]',
                                'a[href*="/sq/"]',
                                'a[href*="/stock/"]'
                            ];
                            for (const sel of linkSelectors) {
                                const linkEl = el.querySelector(sel);
                                if (linkEl) {
                                    const href = linkEl.getAttribute('href') || '';
                                    postUrl = href;
                                    const match = href.match(/\\/(?:status|p|sq|stock)\\/(\\d+)/);
                                    if (match) {
                                        postId = match[1];
                                        break;
                                    }
                                }
                            }

                            // 提取互动数据
                            const getCount = (cls) => {
                                const el2 = el.querySelector(cls);
                                if (!el2) return '0';
                                const txt = el2.textContent || '';
                                const m = txt.match(/\\d+/);
                                return m ? m[0] : '0';
                            };

                            const likes = getCount('[class*="like"], [class*="up"], .like-count, .up');
                            const comments = getCount('[class*="comment"], [class*="reply"], .reply-count, .reply');
                            const reposts = getCount('[class*="repost"], [class*="share"], .share-count, .repost');

                            if (content && content.length > 5) {
                                posts.push({
                                    post_id: postId || 'unknown_' + posts.length,
                                    author_id: authorId,
                                    author_name: authorName,
                                    content: content.substring(0, 500),
                                    time: time,
                                    url: postUrl,
                                    likes: parseInt(likes) || 0,
                                    comments: parseInt(comments) || 0,
                                    reposts: parseInt(reposts) || 0
                                });
                            }
                        } catch (e) {
                            // 跳过有错误的元素
                        }
                    });

                    return posts;
                }
            """)

            logger.debug(f"从关注信息流提取到 {len(post_data)} 条原始帖子数据")

            # 处理帖子数据
            posts = []
            for p in post_data:
                # 解析时间
                created_at = ""
                created_at_dt = None
                time_str = p.get("time", "")

                if time_str:
                    dt = parse_xueqiu_time(time_str)
                    if dt:
                        created_at = format_beijing_time(dt)
                        created_at_dt = dt
                        logger.debug(f"帖子时间解析成功: {time_str} -> {created_at}")

                        # 筛选当天帖子
                        if not is_today(dt):
                            logger.debug(f"跳过非当天帖子: {time_str}")
                            continue

                post = Post(
                    post_id=p.get("post_id", ""),
                    user_id=p.get("author_id", ""),
                    user_name=p.get("author_name", ""),
                    content=p.get("content", ""),
                    created_at=created_at,
                    created_at_dt=created_at_dt,
                    likes=int(p.get("likes", 0)),
                    comments=int(p.get("comments", 0)),
                    reposts=int(p.get("reposts", 0)),
                    url=urljoin(self.BASE_URL, p.get("url", "")),
                )
                posts.append(post)

            return posts

        except Exception as e:
            logger.error(f"从关注信息流爬取失败: {e}")
            return []


async def crawl_xueqiu(
    headless: bool = True,
    cookies_path: str = "cookies.json",
) -> List[Post]:
    """爬取雪球帖子（便捷函数）"""
    crawler = XueqiuCrawler(headless=headless, cookies_path=cookies_path)

    try:
        await crawler.init()

        # 检查登录
        if not await crawler.check_login_status():
            logger.error("登录检查失败，请先配置cookies")
            return []

        # 爬取帖子
        posts = await crawler.crawl_today_posts()
        return posts

    finally:
        await crawler.close()
