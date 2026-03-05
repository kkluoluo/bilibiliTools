import requests
import time
import hashlib
import urllib.parse
from functools import reduce
import sys

# WBI 签名相关常量
mixinKeyEncTab = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52
]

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
        resp = requests.get('https://api.bilibili.com/x/web-interface/nav', headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }, timeout=5)
        resp.raise_for_status()
        json_content = resp.json()
        img_url = json_content['data']['wbi_img']['img_url']
        sub_url = json_content['data']['wbi_img']['sub_url']
        img_key = img_url.rsplit('/', 1)[1].split('.')[0]
        sub_key = sub_url.rsplit('/', 1)[1].split('.')[0]
        return img_key, sub_key
    except Exception as e:
        sys.stderr.write(f"Error in getWbiKeys: {e}\n")
        raise

def main():
    try:
        sys.stderr.write("Getting WBI keys...\n")
        img_key, sub_key = getWbiKeys()
        sys.stderr.write(f"Got keys: {img_key}, {sub_key}\n")
        
        oid = 116169990342271 # from previous runs
        
        # 尝试使用 wbi 接口
        # https://api.bilibili.com/x/v2/reply/wbi/main
        url = "https://api.bilibili.com/x/v2/reply/wbi/main"
        
        # 模式：mode 2=时间, 3=热度
        params = {
            "type": 1,
            "oid": oid,
            "pagination_str": '{"offset":""}',
            "ps": 20,
            "mode": 3, 
        }
        
        signed_params = encWbi(params, img_key, sub_key)
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.bilibili.com",
        }
        
        sys.stderr.write(f"Requesting {url} with params {signed_params}\n")
        resp = requests.get(url, headers=headers, params=signed_params, timeout=10)
        
        try:
            data = resp.json()
        except ValueError:
            sys.stderr.write(f"Invalid JSON response: {resp.text[:100]}\n")
            return

        print("Code:", data.get('code'))
        if data.get('code') == 0:
            replies = data.get('data', {}).get('replies', [])
            cursor = data.get('data', {}).get('cursor', {})
            print(f"Cursor info: {cursor}")
            
            if replies:
                print(f"Replies count: {len(replies)}")
                print(f"First reply: {replies[0]['content']['message'][:50]}")
                
                # Try getting next page if cursor exists
                if 'pagination_reply' in cursor and 'next_offset' in cursor['pagination_reply']:
                    next_offset = cursor['pagination_reply']['next_offset']
                    print(f"\nTrying next page with offset: {next_offset}")
                    
                    params['pagination_str'] = f'{{"offset":"{next_offset}"}}'
                    # Remove previous w_rid and wts to re-sign
                    if 'w_rid' in params: del params['w_rid']
                    if 'wts' in params: del params['wts']
                    
                    signed_params = encWbi(params, img_key, sub_key)
                    sys.stderr.write(f"Requesting next page with params {signed_params}\n")
                    
                    resp = requests.get(url, headers=headers, params=signed_params, timeout=10)
                    data = resp.json()
                    
                    if data.get('code') == 0:
                        replies = data.get('data', {}).get('replies', [])
                        print(f"Page 2 replies count: {len(replies)}")
                        if replies:
                            print(f"Page 2 First reply: {replies[0]['content']['message'][:50]}")
                    else:
                        print(f"Page 2 failed: {data.get('message')}")

            else:
                print("Replies list is empty")
        else:
            print(f"Message: {data.get('message')}")
            
    except Exception as e:
        sys.stderr.write(f"Error in main: {e}\n")

if __name__ == "__main__":
    main()
