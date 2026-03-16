"""命令行入口模块"""

import asyncio
import logging
import sys
from pathlib import Path

import click

from . import __version__
from .crawler import crawl_xueqiu
from .reporter import generate_text_report, generate_grouped_report, generate_pdf_report

# 配置日志
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}

DEFAULT_LOG_LEVEL = logging.INFO

logging.basicConfig(
    level=DEFAULT_LOG_LEVEL,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def set_log_level(level: str):
    """设置日志级别"""
    level = level.upper()
    if level in LOG_LEVELS:
        logging.getLogger().setLevel(LOG_LEVELS[level])
        logger.info(f"日志级别已设置为: {level}")


class ErrorHandler:
    """错误处理器 - 提供交互式错误处理"""

    @staticmethod
    def handle_error(error_message: str, context: str = "") -> str:
        """
        处理错误，返回用户选择的操作
        返回值: 'retry', 'skip', 'exit'
        """
        logger.error(f"{context}: {error_message}" if context else error_message)

        if not sys.stdin.isatty():
            # 非交互模式，默认跳过
            logger.warning("非交互模式，自动跳过")
            return "skip"

        click.echo("")
        click.echo("请选择操作:")
        click.echo("  1. 重试 (retry)")
        click.echo("  2. 跳过 (skip)")
        click.echo("  3. 退出 (exit)")
        click.echo("")

        while True:
            choice = click.prompt("请输入选项 (1-3)", type=str, default="2").strip()

            if choice == "1":
                return "retry"
            elif choice == "2":
                return "skip"
            elif choice == "3":
                return "exit"
            else:
                click.echo("无效选项，请重新输入")

    @staticmethod
    def handle_network_error(error: Exception, url: str = "") -> str:
        """处理网络错误"""
        # 友好的错误消息
        error_str = str(error).lower()

        if "timeout" in error_str:
            msg = "请求超时，请检查网络连接"
        elif "connection" in error_str:
            msg = "无法连接服务器，请检查网络"
        elif "certificate" in error_str or "ssl" in error_str:
            msg = "SSL证书错误，可能是网络代理问题"
        elif "dns" in error_str:
            msg = "DNS解析失败，请检查网络设置"
        else:
            msg = f"网络错误: {error}"

        if url:
            msg += f"\n请求URL: {url}"

        # 添加解决建议
        msg += "\n\n可能的原因和解决方法:"
        msg += "\n  1. 网络不稳定 - 请检查网络连接"
        msg += "\n  2. 服务器繁忙 - 可以选择重试"
        msg += "\n  3. 被限流 - 建议稍后再试"

        return ErrorHandler.handle_error(msg, "网络异常")


@click.group()
@click.version_option(version=__version__)
def cli():
    """雪球爬虫 - 自动获取关注用户的发帖内容"""
    pass


@cli.command()
@click.option(
    "--headless/--headed",
    default=True,
    help="是否使用无头模式运行浏览器 (默认: headless)",
)
@click.option(
    "--cookies",
    default="cookies.json",
    help="Cookies文件路径 (默认: cookies.json)",
)
@click.option(
    "--output",
    "-o",
    default="output/report.txt",
    help="报告输出路径 (默认: output/report.txt)",
)
@click.option(
    "--title",
    "-t",
    default=None,
    help="报告标题 (默认: 自动生成)",
)
@click.option(
    "--log-level",
    "-l",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    default="INFO",
    help="日志级别 (默认: INFO)",
)
@click.option(
    "--grouped/--no-grouped",
    default=True,
    help="生成分组报告 (默认: True)",
)
@click.option(
    "--pdf/--no-pdf",
    default=True,
    help="生成PDF报告 (默认: True)",
)
def crawl(headless, cookies, output, title, log_level, grouped, pdf):
    """爬取雪球关注用户的当天帖子并生成报告"""
    # 设置日志级别
    set_log_level(log_level)

    logger.info("=" * 40)
    logger.info("雪球爬虫开始运行")
    logger.info("=" * 40)

    # 检查cookies文件
    cookies_path = Path(cookies)
    if not cookies_path.exists():
        logger.error(f"Cookies文件不存在: {cookies}")
        logger.error("请先登录雪球并导出cookies到指定文件")
        logger.info("提示: 可以使用浏览器开发者工具获取cookies并保存为JSON格式")
        sys.exit(1)

    try:
        # 运行爬虫
        posts = asyncio.run(crawl_xueqiu(headless=headless, cookies_path=cookies))

        if not posts:
            logger.warning("未获取到任何帖子")
            # 仍然生成空报告
            posts = []

        # 生成报告
        # 1. 生成纯文本报告
        report_path = generate_text_report(posts, output_path=output, title=title)
        logger.info(f"文本报告已保存到: {report_path}")

        # 2. 生成分组报告
        if grouped:
            grouped_output = output.replace(".txt", "_grouped.txt")
            grouped_path = generate_grouped_report(posts, output_path=grouped_output, title=title)
            logger.info(f"分组报告已保存到: {grouped_path}")

        # 3. 生成PDF报告
        if pdf:
            pdf_output = output.replace(".txt", ".pdf")
            pdf_path = generate_pdf_report(posts, output_path=pdf_output, title=title)
            if pdf_path:
                logger.info(f"PDF报告已保存到: {pdf_path}")
            else:
                logger.warning("PDF报告生成失败")

        logger.info("=" * 40)
        logger.info(f"爬取完成，共获取 {len(posts)} 条帖子")
        logger.info("=" * 40)

    except KeyboardInterrupt:
        logger.info("\n用户中断操作")
        sys.exit(0)
    except Exception as e:
        logger.error(f"运行出错: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


@cli.command()
@click.option(
    "--cookies",
    default="cookies.json",
    help="Cookies文件路径 (默认: cookies.json)",
)
def login(cookies):
    """登录检查 - 检查cookies是否有效"""
    logger.info("检查登录状态...")

    from .utils.cookies import CookiesManager

    # 使用用户指定的cookies路径
    cookies_dir = str(Path(cookies).parent) or "."
    manager = CookiesManager(cookies_dir=cookies_dir)

    # 检查指定文件是否存在
    cookies_path = Path(cookies)
    if not cookies_path.exists():
        logger.warning(f"Cookies文件不存在: {cookies}")
        logger.info("请先登录雪球并导出cookies文件")
        return

    if manager.is_valid():
        expiry = manager.get_expiry_info()
        if expiry:
            logger.info(f"Cookies有效，过期时间: {expiry['expires']}")
        else:
            logger.info("Cookies有效")
    else:
        logger.warning("Cookies无效或已过期")
        logger.info("请重新登录雪球并更新cookies文件")


def show_interactive_menu():
    """显示交互式菜单"""
    click.echo("\n" + "=" * 40)
    click.echo("      雪球爬虫 - 交互式菜单")
    click.echo("=" * 40)
    click.echo("")
    click.echo("请选择操作:")
    click.echo("  1. 开始爬取 (crawl)")
    click.echo("  2. 检查登录状态 (login)")
    click.echo("  3. 查看帮助 (help)")
    click.echo("  4. 退出 (quit)")
    click.echo("")

    while True:
        choice = click.prompt("请输入选项 (1-4)", type=str, default="1").strip()

        if choice == "1":
            click.echo("\n开始爬取...\n")
            # 调用crawl命令
            from .crawler import crawl_xueqiu
            # 这里需要处理异步调用
            break
        elif choice == "2":
            click.echo("\n检查登录状态...\n")
            break
        elif choice == "3":
            click.echo("\n使用 xueqiu-scraper --help 查看帮助\n")
        elif choice == "4":
            click.echo("\n再见！\n")
            sys.exit(0)
        else:
            click.echo("无效选项，请重新输入")


@cli.command()
def menu():
    """启动交互式菜单"""
    show_interactive_menu()


def main():
    """主入口"""
    cli()


if __name__ == "__main__":
    main()
