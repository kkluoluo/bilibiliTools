#!/usr/bin/env python3
"""
B站视频评论获取工具
用法: python bilibili_comments.py <视频链接> [--pages N] [--output file.json]

功能说明：
1. 自动识别视频 BV 号并获取评论
2. 自动获取 UP 主 UID 并高亮显示 UP 主评论（淡黄色）
3. 支持 WBI 签名，绕过未登录限制，可获取大量评论
4. 默认按【热度】排序（即 B 站默认的"按热度"）

参数说明：
- mode: 评论排序模式（代码内部配置，默认 mode=3）
    - mode=3: 按热度排序（默认，热门评论在前）
    - mode=2: 按时间排序（最新评论在前）
"""

import re
import sys
import json
import time
import argparse
import requests
import hashlib
import urllib.parse
from functools import reduce

# WBI 签名相关常量
mixinKeyEncTab = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
}


def getMixinKey(orig):
    '对 imgKey 和 subKey 进行字符顺序打乱编码'
    return reduce(lambda s, i: s + orig[i], mixinKeyEncTab, '')[:32]


def encWbi(params: dict, img_key: str, sub_key: str):
    '为请求参数进行 wbi 签名'
    mixin_key = getMixinKey(img_key + sub_key)
    curr_time = round(time.time())
    params['wts'] = curr_time
    params = dict(sorted(params.items()))
    # 过滤 value 中的 "!'()*" 字符
    filtered_params = {
        k : ''.join(filter(lambda chr: chr not in "!'()*", str(v)))
        for k, v in params.items()
    }
    query = urllib.parse.urlencode(filtered_params)
    wbi_sign = hashlib.md5((query + mixin_key).encode()).hexdigest()
    params['w_rid'] = wbi_sign
    return params


def getWbiKeys():
    '获取最新的 img_key 和 sub_key'
    try:
        resp = requests.get('https://api.bilibili.com/x/web-interface/nav', headers=HEADERS, timeout=10)
        resp.raise_for_status()
        json_content = resp.json()
        img_url = json_content['data']['wbi_img']['img_url']
        sub_url = json_content['data']['wbi_img']['sub_url']
        img_key = img_url.rsplit('/', 1)[1].split('.')[0]
        sub_key = sub_url.rsplit('/', 1)[1].split('.')[0]
        return img_key, sub_key
    except Exception as e:
        print(f"⚠️ 获取 WBI keys 失败: {e}", file=sys.stderr)
        # 返回硬编码的 keys 作为 fallback (可能会过期)
        return "7cd084941338484aae1ad9425b84077c", "4932caff0ff746eab6f01bf08b70ac45"



def extract_bvid(url: str) -> str:
    """从 URL 中提取 BV 号"""
    match = re.search(r"BV[a-zA-Z0-9]+", url)
    if match:
        return match.group(0)
    raise ValueError(f"无法从链接中提取 BV 号: {url}")


def bvid_to_aid(bvid: str) -> int:
    """BV 号转 AV 号（oid），用于评论 API"""
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    resp = requests.get(url, headers=HEADERS, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    if data["code"] != 0:
        raise RuntimeError(f"获取视频信息失败: {data['message']}")
    return data["data"]["aid"]


def get_comments_page_wbi(oid: int, pagination_str: str, img_key: str, sub_key: str, page_size: int = 20) -> dict:
    """获取单页评论 (WBI 接口)"""
    url = "https://api.bilibili.com/x/v2/reply/wbi/main"
    params = {
        "type": 1,
        "oid": oid,
        "pagination_str": pagination_str,
        "ps": page_size,
        "mode": 3, # 3=按热度, 2=按时间
    }
    signed_params = encWbi(params, img_key, sub_key)
    resp = requests.get(url, headers=HEADERS, params=signed_params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def parse_comment(reply: dict, upper_mid: int = None) -> dict:
    """解析单条评论"""
    return {
        "rpid": reply["rpid"],
        "user": reply["member"]["uname"],
        "uid": reply["mid"],
        "content": reply["content"]["message"],
        "like": reply["like"],
        "reply_count": reply["rcount"],
        "time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(reply["ctime"])),
        "is_upper": str(reply["mid"]) == str(upper_mid) if upper_mid else False,
        "is_top": False, # 默认为非置顶
    }


def fetch_comments(url: str, max_pages: int = 5) -> list[dict]:
    """获取评论列表，最多 max_pages 页"""
    print(f"🔗 解析链接: {url}")
    bvid = extract_bvid(url)
    print(f"📺 BV号: {bvid}")

    oid = bvid_to_aid(bvid)
    print(f"🆔 AID(oid): {oid}")
    
    # 尝试获取 UP 主 UID (从 bvid_to_aid 扩展或者这里简单请求一次)
    # 为了准确标记 UP 主，我们需要知道 UP 主的 mid
    # 在 bvid_to_aid 中其实已经获取了视频详情，可以顺便返回 mid
    upper_mid = None
    try:
        # 重新请求一次 view 接口获取 mid (或者修改 bvid_to_aid 返回更多信息)
        # 为了不破坏现有结构，这里简单单独获取一下，虽然多一次请求但逻辑清晰
        view_url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
        resp = requests.get(view_url, headers=HEADERS, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data["code"] == 0:
                upper_mid = data["data"]["owner"]["mid"]
                print(f"👤 UP主 UID: {upper_mid}")
    except Exception:
        pass

    print("🔑 获取 WBI 签名密钥...")
    img_key, sub_key = getWbiKeys()

    all_comments = []
    pagination_str = '{"offset":""}'
    top_reply_data = None # 记录置顶评论数据，用于去重

    for page in range(1, max_pages + 1):
        print(f"📄 获取第 {page}/{max_pages} 页评论...", end=" ")
        
        # 为了避免签名参数污染，每次重新生成 params 在 get_comments_page_wbi 内部
        data = get_comments_page_wbi(oid, pagination_str, img_key, sub_key)

        if data["code"] != 0:
            print(f"❌ 失败: {data['message']}")
            break
            
        # 处理置顶评论 (仅第一页有)
        if page == 1:
            # 获取置顶评论数据
            _top = data.get("data", {}).get("upper", {}).get("top")
            # 只有当 _top 不为 None 且是字典时才处理
            if _top and isinstance(_top, dict) and "content" in _top:
                print("\n📌 发现置顶评论！")
                top_reply_data = _top
                top_comment = parse_comment(top_reply_data, upper_mid)
                top_comment["is_top"] = True
                all_comments.append(top_comment)

        replies = data.get("data", {}).get("replies") or []
        if not replies:
            print("没有更多评论了")
            break

        # 逐条解析
        comments = []
        for r in replies:
            c = parse_comment(r, upper_mid)
            # 去重：如果当前评论 rpid 与置顶评论相同，则跳过
            if top_reply_data and str(c['rpid']) == str(top_reply_data.get('rpid')):
                continue
            comments.append(c)

        all_comments.extend(comments)
        print(f"获取 {len(comments)} 条（累计 {len(all_comments)} 条）")

        # 获取下一页信息
        cursor = data.get("data", {}).get("cursor", {})
        is_end = cursor.get("is_end", False)
        if is_end:
            print("已到达评论末尾")
            break
            
        # 检查是否还有下一页的 offset
        pagination_reply = cursor.get("pagination_reply", {})
        if not pagination_reply:
             # 有些情况可能没有 pagination_reply，比如只有一页或者已经是最后一页但 is_end 没更新
             print("无法获取下一页 offset (pagination_reply missing)")
             break

        next_offset = pagination_reply.get("next_offset")
        if not next_offset:
            print("无法获取下一页 offset")
            break
            
        # 注意: pagination_str 必须是 JSON 字符串
        # 并且为了避免 urlencode 问题，我们直接构造
        pagination_str = f'{{"offset":"{next_offset}"}}'

        # 避免请求过快
        if page < max_pages:
            time.sleep(0.5)

    return all_comments


def main():
    parser = argparse.ArgumentParser(description="获取 B 站视频评论")
    # 默认使用用户提供的测试链接
    default_url = "https://www.bilibili.com/video/BV1scPKzDEnH/"
    parser.add_argument("url", nargs="?", default=default_url, help=f"B站视频链接 (默认: {default_url})")
    parser.add_argument("--pages", type=int, default=1, help="最多获取页数（默认1页，每页20条）")
    parser.add_argument("--output", type=str, default=None, help="保存到 JSON 文件（可选）")
    args = parser.parse_args()

    try:
        comments = fetch_comments(args.url, max_pages=args.pages)

        # 简洁手机友好格式
        print(f"\n✅ 共获取 {len(comments)} 条评论，显示前10条\n")
        display_comments = comments[:10]
        output_lines = []
        for i, c in enumerate(display_comments, 1):
            user = c['user']
            like = c['like']
            # 时间只显示小时:分钟
            time_str = c['time'][11:16] if len(c['time']) > 16 else c['time']
            content = c["content"].replace("\n", " ")
            
            if c.get("is_upper"):
                line = f"**{i}. {user}** ({like}赞, {time_str}) {content}"
            else:
                line = f"**{i}. {user}** ({like}赞, {time_str}) {content}"
            output_lines.append(line)
        
        result = "\n".join(output_lines)
        print(result)
        print()

        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                json.dump(comments, f, ensure_ascii=False, indent=2)
            print(f"\n💾 已保存到: {args.output}")

        return comments

    except Exception as e:
        print(f"❌ 错误: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
