# 雪球爬虫

自动获取雪球关注用户的发帖内容，生成纯文本报告。

## 功能特性

- 自动爬取关注用户的当天发帖
- 按用户分组归类输出
- 支持帖子详情页爬取（长文/有标题的帖子）
- 热门评论爬取
- 纯文本报告输出
- 每日统计汇总

## 环境要求

- Python 3.10+
- Playwright

## 安装

1. 克隆项目
2. 安装依赖：

```bash
pip install -r requirements.txt
playwright install chromium
```

3. 配置Cookies：

将雪球cookies保存到 `cookies.json` 文件，格式如下：

```json
[
  {
    "name": "xq_a_token",
    "value": "你的token",
    "domain": ".xueqiu.com",
    "path": "/",
    "expires": 1735689600,
    "httpOnly": false,
    "secure": true,
    "sameSite": "None"
  }
]
```

获取方法：
1. 使用浏览器登录雪球
2. 打开开发者工具 (F12)
3. Application -> Cookies -> xueqiu.com
4. 复制cookies到cookies.json

## 使用方法

```bash
# 基本用法
python -m xueqiu_scraper crawl

# 或使用安装后的命令
xueqiu-scraper crawl

# 可视化模式（调试用）
python -m xueqiu_scraper crawl --headed

# 指定cookies文件和输出路径
python -m xueqiu_scraper crawl --cookies my_cookies.json --output my_report.txt

# 自定义报告标题
python -m xueqiu_scraper crawl --title "我的雪球动态"
```

## 项目结构

```
xueqiu-scraper/
├── src/xueqiu_scraper/
│   ├── __init__.py
│   ├── cli.py           # 命令行入口
│   ├── crawler.py       # 爬虫核心
│   ├── parser.py        # 数据解析
│   ├── reporter.py      # 报告生成
│   └── utils/
│       ├── browser.py   # Playwright封装
│       ├── cookies.py   # Cookies管理
│       └── time_utils.py
├── config/
│   └── config.yaml      # 配置文件
├── output/              # 报告输出目录
├── tests/
├── requirements.txt
└── README.md
```

## 配置说明

编辑 `config/config.yaml` 或使用命令行参数：

| 参数 | 说明 | 默认值 |
|------|------|--------|
| --headless/--headed | 浏览器模式 | headless |
| --cookies | Cookies文件路径 | cookies.json |
| --output | 报告输出路径 | output/report.txt |
| --title | 报告标题 | 自动生成 |

## 注意事项

1. 仅供个人学习研究使用
2. 请遵守雪球网站服务协议
3. 仅爬取公开可见内容
4. 请合理设置请求频率，避免对网站造成压力

## 许可证

MIT License
