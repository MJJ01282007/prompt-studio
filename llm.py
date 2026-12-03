# -*- coding: utf-8 -*-
"""DeepSeek 调用（OpenAI 兼容）"""
import json, os, time, urllib.request, urllib.error

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CFG_FILE = os.path.join(BASE_DIR, 'config.json')

DEFAULT_CFG = {
    "api_key": "",
    "base_url": "https://api.deepseek.com/v1",
    "model_pro": "deepseek-v4-pro",
    "model_flash": "deepseek-flash",
    "port": 8000,
    "temperature": 0.75,
    "max_tokens": 8000,
    "timeout": 300
}


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    if os.path.exists(CFG_FILE):
        try:
            with open(CFG_FILE, 'r', encoding='utf-8') as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_cfg(patch):
    cfg = load_cfg()
    for k in list(patch.keys()):
        if k in DEFAULT_CFG:
            cfg[k] = patch[k]
    with open(CFG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg


class LLMError(Exception):
    pass


def chat(messages, model='pro', temperature=None, max_tokens=None, timeout=None, retries=3):
    cfg = load_cfg()
    mdl = cfg['model_pro'] if model in ('pro', 'deepseek-v4-pro') else cfg['model_flash']
    body = {
        "model": mdl,
        "messages": messages,
        "temperature": cfg['temperature'] if temperature is None else temperature,
        "max_tokens": max_tokens or cfg['max_tokens'],
        "stream": False
    }
    data = json.dumps(body, ensure_ascii=False).encode('utf-8')
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + cfg['api_key'],
        "Accept": "application/json",
        "Connection": "close",
    }
    url = cfg['base_url'].rstrip('/') + '/chat/completions'
    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=headers, method='POST')
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout or cfg['timeout']) as r:
                raw = r.read().decode('utf-8', 'replace')
            ms = int((time.time() - t0) * 1000)
            j = json.loads(raw)
            txt = j['choices'][0]['message']['content']
            return txt, ms, j.get('usage', {}), mdl
        except urllib.error.HTTPError as e:
            detail = e.read().decode('utf-8', 'replace')[:600]
            last_err = LLMError(f"HTTP {e.code}: {detail}")
            if e.code < 500 and e.code != 429:
                raise last_err            # 4xx 不重试
        except Exception as e:
            last_err = LLMError(f"网络错误: {e}")
        if attempt < retries - 1:
            time.sleep(2 + attempt * 3)
    raise last_err


def strip_fence(txt):
    """去掉 ```json 围栏"""
    t = txt.strip()
    if t.startswith('```'):
        lines = t.split('\n')
        if lines and lines[0].startswith('```'):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        t = '\n'.join(lines).strip()
    return t


def parse_json_loose(txt):
    """尽量从模型输出里抠出 JSON"""
    t = strip_fence(txt)
    try:
        return json.loads(t)
    except Exception:
        pass
    # 找第一个 { 到最后一个 }
    i, j = t.find('{'), t.rfind('}')
    if i >= 0 and j > i:
        try:
            return json.loads(t[i:j + 1])
        except Exception:
            pass
    i, j = t.find('['), t.rfind(']')
    if i >= 0 and j > i:
        try:
            return json.loads(t[i:j + 1])
        except Exception:
            pass
    return None
