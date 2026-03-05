import requests
import json

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
}

# 视频: BV1cuPKzjEC1 -> AID: 116169990342271 (from previous run)
oid = 116169990342271

url = "https://api.bilibili.com/x/v2/reply"
params = {
    "type": 1,
    "oid": oid,
    "pn": 1,
    "ps": 20,
    "sort": 1, # 按点赞/热度
}

resp = requests.get(url, headers=HEADERS, params=params, timeout=10)
data = resp.json()

if data['code'] != 0:
    print(data)
    exit()

replies_data = data['data']
print("Data keys:", replies_data.keys())

if 'replies' in replies_data:
    replies = replies_data['replies']
    if replies:
        print(f"replies count: {len(replies)}")
        # print first reply structure keys
        # print(replies[0].keys())
    else:
        print("replies is empty list or None")
else:
    print("No 'replies' key in data")

if 'hots' in replies_data:
    hots = replies_data['hots']
    if hots:
        print(f"hots count: {len(hots)}")
    else:
        print("hots is empty list or None")

if 'top' in replies_data:
    print("Top exists")

# Print pagination info if available
if 'page' in replies_data:
    print("Page info:", replies_data['page'])
