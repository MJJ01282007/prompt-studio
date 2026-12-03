# -*- coding: utf-8 -*-
"""端到端自测：上传 docx / 道具提取 / 分镜拆分 / 视频提示词 / 静态资源"""
import json
import sys
import time
import urllib.request
from io import BytesIO

BASE = 'http://127.0.0.1:8000'


def post(path, obj, timeout=600):
    data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={'Content-Type': 'application/json; charset=utf-8'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return r.read()


def make_docx(text):
    from docx import Document
    d = Document()
    for line in text.split('\n'):
        d.add_paragraph(line)
    buf = BytesIO()
    d.save(buf)
    return buf.getvalue()


SCRIPT = """第2集 病房
消毒水味道很重。苏念躺在病床上，左手腕缠着纱布，床头柜上放着一个老式录音笔。
她按下播放键，里面传出母亲的声音：「念念，别信你爸。」
门被推开，穿白大褂的周医生走进来，手里拿着一份检查报告，报告角落盖着红色的章。
苏念迅速把录音笔塞进枕头下面。"""


def main():
    ok = True
    # 静态资源
    for p in ('/', '/app.js', '/style.css', '/manifest.webmanifest', '/icon-192.png'):
        try:
            b = get(p)
            print(f'[static] {p:24s} {len(b)} bytes')
        except Exception as e:
            ok = False
            print(f'[static] {p} FAIL {e}')

    # 建项目
    r = post('/api/project', {'name': '自测·病房'})
    pid = r['data']['id']
    print(f'[project] id={pid}')

    # 上传 docx
    blob = make_docx(SCRIPT)
    import base64
    r = post('/api/upload', {'project_id': pid, 'name': '第2集.docx',
                             'episode': 2, 'title': '病房',
                             'data': base64.b64encode(blob).decode()})
    print(f'[upload] ok={r["ok"]} chars={r["data"].get("chars")}')

    # 各模板
    for key, inputs in [
        ('prop_extract', {}),
        ('shot_split', {'本场时长': '40'}),
        ('video_prompt', {'首帧描述': '苏念躺在病床上侧头看向镜头，冷白病房光',
                          '尾帧描述': '她眼神转为警觉，手伸向枕头下',
                          '时长': '5', '情绪': '由虚弱转为警觉'}),
        ('copywriting', {}),
    ]:
        t0 = time.time()
        try:
            r = post('/api/run', {'project_id': pid, 'template': key, 'inputs': inputs})
        except Exception as e:
            ok = False
            print(f'[run] {key} FAIL {e}')
            continue
        d = r['data']
        print(f'[run] {key:14s} {int(time.time()-t0):3d}s grade={d["grade"]:4s} n={len(d["asset_ids"])}')
        for f in d.get('fails') or []:
            print(f'        [{f["level"]}] {f["code"]}: {f["msg"]}')
        dd = d.get('data')
        if key == 'shot_split' and isinstance(dd, dict):
            shots = dd.get('shots') or []
            print(f'        镜头数={len(shots)} 总时长={sum(s.get("dur", 0) for s in shots)}s')
            for s in shots[:3]:
                print(f'        #{s.get("no")} {s.get("shot_size")}/{s.get("angle")}/{s.get("move")} '
                      f'{s.get("dur")}s {str(s.get("desc"))[:40]}')
        elif key == 'video_prompt' and isinstance(dd, dict):
            print(f'        text={str(dd.get("text"))[:120]}')
            print(f'        move={dd.get("move")} dur={dd.get("duration")}')
        elif key == 'copywriting':
            print(f'        文本={str(d.get("text"))[:200]}')
        elif isinstance(dd, dict) and dd.get('assets'):
            for a in dd['assets']:
                print(f'        > {a.get("name")} :: {str(a.get("desc_zh"))[:56]}')

    print('RESULT', 'ALL-OK' if ok else 'HAS-FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
