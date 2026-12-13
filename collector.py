"""Read public XJTU notice lists and article pages."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, datetime
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lxml import html


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    category: str
    url: str


SOURCES = (
    Source("portal", "交大综合信息", "综合", "https://info.xjtu.edu.cn/"),
    Source("oa", "OA 公开公告", "校务", "https://oa.xjtu.edu.cn/zxgg_index.jsp"),
    Source("contests", "教务处 · 竞赛安排", "竞赛", "https://jwc.xjtu.edu.cn/jxxx/jxtz2/jsap.htm"),
    Source("practice", "实践教学中心", "竞赛", "https://pec.xjtu.edu.cn/xxgg/tzgg.htm"),
    Source("league", "交大青年之声", "活动", "https://tuanwei.xjtu.edu.cn/catalog?id=9"),
    Source("study", "思源学堂", "教务", "https://syxt.xjtu.edu.cn/tzgg.htm"),
    Source("grad", "研究生院", "研究生", "https://gs.xjtu.edu.cn/tzgg.htm"),
    Source("student", "知心网 · 学工部", "学生事务", "https://xsc.xjtu.edu.cn/xgdt/tzgg.htm"),
    Source("meeting", "学术资源平台", "讲座", "https://meeting.xjtu.edu.cn/index.html"),
    Source("jobs", "就业信息网", "就业", "https://job.xjtu.edu.cn/"),
    Source("exchange", "国际合作交流处", "交流", "https://international.xjtu.edu.cn/hwxx1/jhsxm1.htm"),
    Source("living", "创新港后勤", "校园生活", "https://cxghq.xjtu.edu.cn/tzgg/hqtz.htm"),
)

ARTICLE_PATH = re.compile(r"/(?:info/\d+/\d+\.htm|lecturenotice/\d+\.htm|passage|content\.jsp)$", re.I)
DATE_PATTERN = re.compile(r"(?<!\d)(20\d{2})\s*[-./年]\s*(\d{1,2})\s*[-./月]\s*(\d{1,2})(?!\d)")
DETAIL_SELECTORS = (
    "//*[@id='vsb_content']",
    "//*[starts-with(@id,'vsb_content_')]",
    "//*[@id='tzggzw']",
    "//*[contains(concat(' ',normalize-space(@class),' '),' v_news_content ')]",
    "//div[contains(concat(' ',normalize-space(@class),' '),' article ')]/div[@class='content']",
    "//*[@id='main']//div[@class='content']",
    "//article",
    "//*[@id='js_content']",
)
BLOCKS = {"article", "blockquote", "br", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "p", "section", "tr"}
SKIP = {"script", "style", "noscript", "svg", "iframe", "input", "button"}


def clean(text):
    return " ".join(text.replace("\u200b", "").split())


def pick_date(text):
    for match in DATE_PATTERN.finditer(text):
        try:
            return date(*(int(value) for value in match.groups())).isoformat()
        except ValueError:
            continue
    return ""


def official_url(url):
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if (
        parts.scheme not in ("http", "https")
        or not (host == "xjtu.edu.cn" or host.endswith(".xjtu.edu.cn"))
        or parts.netloc.lower() != host
    ):
        raise ValueError("仅抓取西安交通大学的公开网页链接")
    return urlunsplit(("https", host, parts.path or "/", parts.query, ""))


class OfficialRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, official_url(newurl))


def download(url, accept="text/html", form=None):
    request = Request(
        official_url(url),
        data=urlencode(form).encode() if form else None,
        headers={"Accept": accept, "User-Agent": "Mozilla/5.0 (compatible; XJTU Campus Notices)"},
    )
    with build_opener(OfficialRedirects()).open(request, timeout=7) as response:
        data = response.read(3_000_001)
        if len(data) > 3_000_000:
            raise ValueError("网页超过读取上限")
        content_type = response.headers.get_content_type()
        if accept == "text/html" and content_type not in ("text/html", "application/xhtml+xml"):
            raise ValueError("链接不是公开 HTML 网页")
        return data, official_url(response.url)


def fetch_html(url):
    data, final_url = download(url)
    try:
        decoded = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        decoded = data.decode("gb18030", errors="replace")
    return html.fromstring(decoded), final_url


def candidate(source, title, url, day="", excerpt=""):
    return {
        "title": title, "url": url, "date": day, "summary": excerpt,
        "details": [], "attachments": [], "status": "list",
        "sources": [source.key], "categories": [source.category],
    }


def list_day(anchor):
    href = anchor.get("href", "")
    if "/lecturenotice/" in href or href.startswith("lecturenotice/"):
        return ""  # The date in the row is the event date.
    current = anchor
    for _ in range(4):
        if current is None or current.tag in ("body", "html"):
            break
        if current != anchor and len(current.xpath(".//a[@href]")) > 2:
            break
        text = clean(current.text_content())
        compact = re.search(r"(?<!\d)(\d{2})(20\d{2})/(\d{2})(?!\d)", text)
        day = pick_date("-".join((compact[2], compact[3], compact[1]))) if compact else pick_date(text)
        if day:
            return day
        current = current.getparent()
    return ""


def list_articles(source, limit):
    if source.key == "jobs":
        return list_jobs(source, limit)
    page, base = fetch_html(source.url)
    articles = {}
    for anchor in page.xpath("//a[@href]"):
        href = anchor.get("href")
        if source.key == "oa":
            match = re.search(r"gotodetail\('([^']+)'\)", anchor.get("onclick", ""))
            if not match:
                continue
            href = "/zxgg_infonew.jsp?" + urlencode({"processInsId": match[1]})
        elif not ARTICLE_PATH.search(urlsplit(urljoin(base, href)).path):
            continue
        title = clean(anchor.get("title") or anchor.text_content())
        title = re.sub(r"^\[[^\]]+\]\s*|\s+20\d{2}[-/]\d{2}[-/]\d{2}$", "", title)
        if len(title) < 7 or title.lower().startswith(("http:", "https:")):
            continue
        if source.key in ("portal", "oa", "league") and re.search(r"采购|中标|招标|遴选供应商|同志任职", title):
            continue
        if source.key == "portal" and "std.xjtu.edu.cn" in href:
            continue
        try:
            url = official_url(urljoin(base, href))
        except ValueError:
            continue
        articles.setdefault(url, candidate(source, title, url, list_day(anchor)))
    if not articles:
        raise ValueError("网页没有返回可识别的通知条目")
    return sorted(articles.values(), key=lambda item: item["date"], reverse=True)[:limit]


def list_jobs(source, limit):
    query = urlencode({"num": limit, "fairType": 1})
    data, _ = download(urljoin(source.url, "f/ajaxHome/ajax_findRecruitmentFairLimitList?" + query), "application/json")
    response = json.loads(data)
    records = response.get("object")
    if not isinstance(records, list):
        raise ValueError("招聘日历暂未返回公开的宣讲会列表")
    return [job_article(source, row) for row in records[:limit] if row.get("url") and row.get("title")]


def job_article(source, row):
    url = official_url(urljoin(source.url, row["url"]))
    details = [
        f"{label}：{row[field]}" for label, field in (
            ("时间", "holdTimeExport"), ("校区", "campusLabel"),
            ("地点", "fieldExport"), ("单位", "corporationNameExport"),
        ) if row.get(field)
    ]
    article = candidate(source, clean(row["title"]), url, excerpt=summary(details))
    article["details"] = details
    article["eventDate"] = pick_date(row.get("startTimeDayStr", ""))
    return article


def read_job(article):
    query = parse_qs(urlsplit(article["url"]).query)
    identifier = query.get("recruitmentFairId", [""])[0]
    if not identifier:
        article["error"] = "招聘日历没有提供详情编号"
        return article
    data, _ = download(
        "https://job.xjtu.edu.cn/f/recruitmentFair/ajax_show", "application/json",
        {"recruitmentFairId": identifier},
    )
    detail = (json.loads(data).get("object") or {}).get("recruitmentFair", {})
    if detail.get("content"):
        body = html.fragment_fromstring(detail["content"], create_parent="article")
        article["details"].extend(body_lines(body))
        article["attachments"] = attachments(body, article["url"])
    if article["details"]:
        article["summary"] = summary(article["details"])
        article["status"] = "complete"
    return article


def body_lines(body):
    chunks = []

    def visit(node):
        if not isinstance(node.tag, str) or node.tag in SKIP:
            return
        if node.tag in BLOCKS:
            chunks.append("\n")
        chunks.append(node.text or "")
        for child in node:
            visit(child)
            chunks.append(child.tail or "")
        if node.tag in ("td", "th"):
            chunks.append("  |  ")
        if node.tag in BLOCKS:
            chunks.append("\n")

    visit(body)
    return [line for raw in "".join(chunks).splitlines() if (line := clean(raw).strip(" |"))]


def summary(lines):
    text = " ".join(line for line in lines if len(line) >= 16 and not line.endswith(("：", ":")))
    if not text:
        text = " ".join(lines)
    if len(text) <= 155:
        return text
    ending = max(text.rfind(mark, 65, 155) for mark in "。！？；")
    return text[:ending + 1] if ending >= 65 else text[:154].rstrip() + "…"


def attachments(body, url):
    links = {}
    scope = body.xpath("ancestor::form[1]")
    for node in (scope[0] if scope else body).xpath(".//a[@href]"):
        target = urljoin(url, node.get("href"))
        path = urlsplit(target).path.lower()
        if not (re.search(r"\.(?:pdf|docx?|xlsx?|pptx?|zip|rar)$", path)
                or any(part in path for part in ("/_local/", "/download/", "/system/_content/download.jsp"))):
            continue
        if urlsplit(target).scheme in ("https", "http") and len(links) < 20:
            links[target] = clean(node.text_content()) or "打开附件"
    return [{"url": link, "title": title} for link, title in links.items()]


def read_article(article):
    if urlsplit(article["url"]).hostname == "job.xjtu.edu.cn":
        return read_job(article)
    page, url = fetch_html(article["url"])
    article["url"] = url
    for selector in DETAIL_SELECTORS:
        nodes = page.xpath(selector)
        if nodes:
            body = nodes[0]
            break
    else:
        article["error"] = "暂未识别详情页正文"
        return article

    titles = page.xpath(
        "//span[@class='noa_title'] | //h2[@class='headline'] | "
        "//*[contains(@class,'cont-tit')]/h3 | //form[@name='_newscontent_fromname']//h1 | "
        "//meta[@property='og:title']/@content"
    )
    if titles:
        title = titles[0]
        article["title"] = clean(title if isinstance(title, str) else title.text_content()) or article["title"]
    if "/lecturenotice/" in url:
        heading = page.xpath("//*[@id='main']//h3[@class='title']/text()")
        if heading:
            article["title"] = clean(heading[0])
    if not article["title"]:
        names = page.xpath("//title/text()")
        if names:
            article["title"] = clean(re.sub(r"[-－]\s*(?:西安交通大学|交大青年之声).*$", "", names[0]))
    if not article["date"]:
        for text in page.xpath("//meta[@property='article:published_time']/@content | //*[contains(text(),'发布日期') or contains(text(),'发布于') or contains(text(),'发布时间')]/text()"):
            if day := pick_date(text):
                article["date"] = day
                break
    lines = body_lines(body)
    if "/lecturenotice/" in url:
        for index, line in enumerate(lines):
            if line.startswith(("讲座时间", "报告时间", "时间")):
                article["eventDate"] = pick_date(" ".join(lines[index:index + 2]))
                break
    article["details"] = lines
    article["attachments"] = attachments(body, url)
    if lines:
        article["summary"] = summary(lines)
        article["status"] = "complete"
    else:
        article["error"] = "原页可能以图片呈现正文，请打开原文"
    return article


def error_text(error):
    if isinstance(error, HTTPError):
        return f"来源返回 HTTP {error.code}"
    if isinstance(error, (URLError, TimeoutError)):
        return "来源连接失败或超时"
    if isinstance(error, ValueError) and not isinstance(error, json.JSONDecodeError):
        return str(error)
    return "来源内容暂时无法读取"


def deduplicate(articles):
    result = []
    by_url = {}
    by_title = {}
    for item in articles:
        url = item["url"]
        title = re.sub(r"[^\w\u4e00-\u9fff]", "", item["title"]).casefold()
        key = (title, item["date"])
        existing = by_url.get(url) or (by_title.get(key) if item["date"] else None)
        if existing is None:
            result.append(item)
            existing = item
            existing["references"] = []
        existing["sources"] = list(dict.fromkeys(existing["sources"] + item["sources"]))
        existing["categories"] = list(dict.fromkeys(existing["categories"] + item["categories"]))
        if url != existing["url"]:
            existing["references"].append(url)
        by_url[url] = existing
        if item["date"]:
            by_title[key] = existing
    return result


def collect(limit=4):
    status = {}
    candidates = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        lists = {pool.submit(list_articles, source, limit): source.key for source in SOURCES}
        for task in as_completed(lists):
            key = lists[task]
            try:
                items = task.result()
                status[key] = {"count": len(items), "details": 0}
                candidates.extend(items)
            except (OSError, ValueError, TypeError, html.etree.LxmlError) as error:
                status[key] = {"count": 0, "details": 0, "error": error_text(error)}

        by_url = {}
        for item in candidates:
            if item["url"] in by_url:
                original = by_url[item["url"]]
                original["sources"].extend(item["sources"])
                original["categories"].extend(item["categories"])
                original["date"] = original["date"] or item["date"]
            else:
                by_url[item["url"]] = item
        details = {pool.submit(read_article, item): item for item in by_url.values()}
        for task in as_completed(details):
            item = details[task]
            try:
                task.result()
            except (OSError, ValueError, TypeError, html.etree.LxmlError) as error:
                item["error"] = error_text(error)
            if item["status"] == "complete":
                for key in item["sources"]:
                    status[key]["details"] += 1

    articles = sorted(by_url.values(), key=lambda item: (item["status"] != "complete", item["url"]))
    articles = deduplicate(articles)
    articles.sort(key=lambda item: item["date"] or item.get("eventDate", ""), reverse=True)
    return {"articles": articles, "status": status, "collectedAt": datetime.now().astimezone().isoformat()}
