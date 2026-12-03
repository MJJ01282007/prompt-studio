# -*- coding: utf-8 -*-
"""prompt-studio · 提示词流水线工坊 服务端
局域网内电脑跑服务，手机连同一 WiFi 用浏览器打开即可，数据只有一份。
"""
import base64
import json
import os
import re
import socket
import sys
import traceback
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import db
import llm
import qa
import extract
import tpl_seed

STATIC = os.path.join(BASE, 'static')
MIME = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png',
    '.svg': 'image/svg+xml',
    '.ico': 'image/x-icon',
    '.webmanifest': 'application/manifest+json',
}


def render(body, vars_):
    def rep(m):
        k = m.group(1).strip()
        val = vars_.get(k)
        if val is None:
            return ''
        return str(val)
    out = re.sub(r'\{\{\s*([^{}]+?)\s*\}\}', rep, body)
    out = re.sub(r'\n{3,}', '\n\n', out)
    return out


def evaluate(data, template_key, inputs):
    """跑质检，返回 (fails, grade)"""
    if not isinstance(data, dict):
        return [('bad', 'JSON', '输出不是合法 JSON 对象')], 'bad'
    fails = []
    if isinstance(data.get('assets'), list):
        for a in data['assets']:
            fails += qa.check_asset(a)
    if isinstance(data.get('shots'), list):
        total = inputs.get('本场时长')
        fails += qa.check_shots(data['shots'], total)
    if isinstance(data.get('text'), str) and ('move' in data or 'duration' in data):
        fails += qa.check_video(data)
    return fails, qa.grade(fails)


def asset_brief(pid):
    rows = db.list_assets(pid)
    if not rows:
        return '（暂无）'
    out = []
    for r in rows[:120]:
        out.append(f"{r['type']}｜{r['name']}｜集{r['episodes']}")
    return '\n'.join(out)


# ---------------- API ----------------
def api_bootstrap():
    return {
        'projects': db.list_projects(),
        'templates': db.list_templates(),
        'cfg': {k: v for k, v in llm.load_cfg().items() if k != 'api_key'},
        'has_key': bool(llm.load_cfg().get('api_key')),
        'lan': lan_ips(),
    }


def lan_ips():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(('8.8.8.8', 80))
        ips.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith('127.'):
                ips.append(ip)
    except Exception:
        pass
    return [ip for ip in ips if not ip.startswith('169.254')]


def api_project_detail(pid):
    p = db.get_project(pid)
    if not p:
        raise ValueError('项目不存在')
    assets = db.list_assets(pid)
    for a in assets:
        try:
            a['payload_obj'] = json.loads(a['payload'] or '{}')
        except Exception:
            a['payload_obj'] = {}
        try:
            a['qa_report_arr'] = json.loads(a['qa_report'] or '[]')
        except Exception:
            a['qa_report_arr'] = []
    return {'project': p, 'scripts': db.list_script(pid), 'assets': assets,
            'runs': db.list_runs(pid, 30)}


def api_run(body):
    pid = int(body.get('project_id') or 0)
    key = body.get('template') or ''
    inputs = body.get('inputs') or {}
    force = body.get('force') or False
    proj = db.get_project(pid)
    if not proj:
        raise ValueError('项目不存在')
    tpl = db.get_template(key)
    if not tpl:
        raise ValueError('模板不存在: ' + key)

    scripts = db.list_script(pid)
    v = {}
    if scripts:
        v['剧本'] = '\n\n'.join(
            f"【第{s['episode']}集{'·' + s['title'] if s['title'] else ''}】\n{s['raw']}" for s in scripts)
        v['集数'] = ','.join(str(s['episode']) for s in scripts)
    else:
        v['剧本'] = ''
    v['风格'] = proj.get('style') or '2D国漫赛璐璐'
    v['比例'] = proj.get('ratio') or '9:16'
    v['已有资产'] = asset_brief(pid)
    v['剧情'] = v.get('剧本') or ''
    v['故事情节'] = v.get('剧本') or ''
    v['推文文案'] = v.get('剧本') or ''
    v['场景与剧本'] = v.get('剧本') or ''
    for k, val in inputs.items():
        if val not in (None, ''):
            v[k] = val

    if '{{剧本' in tpl['body'] and not v.get('剧本'):
        raise ValueError('这个模板需要剧本，先去项目里粘贴或上传剧本')

    prompt = render(tpl['body'], v)
    model_pref = 'flash' if tpl['output'] == 'text' and force else 'pro'
    txt, ms, usage, model = llm.chat([{'role': 'user', 'content': prompt}], model='pro')

    data, fails, grade = None, [], 'ok'
    if tpl['output'] == 'json':
        data = llm.parse_json_loose(txt)
        fails, grade = evaluate(data, key, inputs)
        # 回炉一次
        if grade == 'bad':
            try:
                rt, ms2, _, _ = llm.chat([
                    {'role': 'user', 'content': prompt},
                    {'role': 'assistant', 'content': txt},
                    {'role': 'user', 'content': qa.repair_prompt(fails, txt)}
                ], model='pro', temperature=0.4)
                d2 = llm.parse_json_loose(rt)
                if d2:
                    data, txt = d2, rt
                    fails, grade = evaluate(data, key, inputs)
                ms += ms2
            except Exception:
                pass

    # 入库
    asset_ids = []
    if isinstance(data, dict):
        if isinstance(data.get('assets'), list):
            for a in data['assets']:
                if not isinstance(a, dict):
                    continue
                a2 = dict(a)
                a2.setdefault('type', 'char')
                a2.setdefault('style_lock', v.get('风格', ''))
                a2.setdefault('ratio', v.get('比例', '9:16'))
                f2 = qa.check_asset(a2)
                a2['status'] = qa.grade(f2)
                a2['qa_report'] = [{'level': l, 'code': c, 'msg': m} for l, c, m in f2]
                asset_ids.append(db.add_asset(pid, a2))
        elif isinstance(data.get('shots'), list):
            for i, s in enumerate(data['shots'], 1):
                if not isinstance(s, dict):
                    continue
                a2 = {
                    'name': f"镜{i}·{s.get('shot_size', '')}",
                    'type': 'shot',
                    'aliases': '',
                    'episodes': [],
                    'recurring': False,
                    'desc_zh': (s.get('desc') or '')[:200],
                    'negative': '',
                    'style_lock': v.get('风格', ''),
                    'ratio': v.get('比例', '16:9'),
                    'status': grade,
                    'payload': s
                }
                asset_ids.append(db.add_asset(pid, a2))

    run_id = db.add_run(pid, asset_ids[0] if asset_ids else None, key, model, inputs, txt, ms)
    return {
        'ok': True, 'run_id': run_id, 'text': txt, 'data': data,
        'fails': [{'level': l, 'code': c, 'msg': m} for l, c, m in fails],
        'grade': grade, 'model': model, 'ms': ms,
        'usage': usage, 'asset_ids': asset_ids,
        'prompt': prompt
    }


class H(BaseHTTPRequestHandler):
    server_version = 'PromptStudio/1.0'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        if os.environ.get('PW_DEBUG'):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    # ---- helpers ----
    def _send(self, code, payload, ctype='application/json; charset=utf-8'):
        if isinstance(payload, (dict, list)):
            raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        elif isinstance(payload, str):
            raw = payload.encode('utf-8')
        else:
            raw = payload
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def _json_body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if not n:
            return {}
        raw = self.rfile.read(n)
        last = None
        for enc in ('utf-8', 'utf-8-sig', 'gbk', 'utf-16', 'latin-1'):
            try:
                return json.loads(raw.decode(enc))
            except Exception as e:
                last = e
        raise ValueError(f'请求体编码无法解析: {last}')

    def _ok(self, data):
        self._send(200, {'ok': True, 'data': data})

    def _err(self, msg, code=400):
        self._send(code, {'ok': False, 'error': str(msg)})

    # ---- routing ----
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            if path == '/api/bootstrap':
                return self._ok(api_bootstrap())
            m = re.match(r'^/api/project/(\d+)$', path)
            if m:
                return self._ok(api_project_detail(int(m.group(1))))
            if path.startswith('/api/template/'):
                k = path.rsplit('/', 1)[1]
                t = db.get_template(k)
                return self._ok(t) if t else self._err('模板不存在', 404)
            return self._static(path)
        except Exception as e:
            traceback.print_exc()
            return self._err(e, 500)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            body = self._json_body()
            if path == '/api/project':
                pid = db.add_project(body.get('name') or '未命名项目', body.get('client', ''),
                                     body.get('style', '2D国漫赛璐璐'), body.get('ratio', '9:16'),
                                     body.get('note', ''))
                return self._ok({'id': pid})
            m = re.match(r'^/api/project/(\d+)/script$', path)
            if m:
                pid = int(m.group(1))
                raw = body.get('text') or ''
                if not raw.strip():
                    raise ValueError('剧本为空')
                sid = db.add_script(pid, raw, int(body.get('episode') or 1), body.get('title') or '')
                return self._ok({'id': sid, 'chars': len(raw)})
            if path == '/api/upload':
                name = body.get('name') or body.get('filename') or 'a.txt'
                raw64 = body.get('data') or body.get('b64') or ''
                if ',' in raw64[:100]:          # dataURL
                    raw64 = raw64.split(',', 1)[1]
                b = base64.b64decode(raw64)
                text = extract.parse(name, b)
                if not text.strip():
                    raise ValueError('文档里没解析出文字，可能是空文件或扫描件')
                pid = int(body.get('project_id') or 0)
                if pid:
                    sid = db.add_script(pid, text, int(body.get('episode') or 1),
                                        body.get('title') or '')
                    return self._ok({'text': text, 'chars': len(text), 'name': name, 'id': sid})
                return self._ok({'text': text, 'chars': len(text), 'name': name})
            if path == '/api/run':
                return self._ok(api_run(body))
            if path == '/api/template':
                db.upsert_template({'key': body['key'], 'title': body.get('title', ''),
                                    'category': body.get('category', ''), 'output': body.get('output', 'json'),
                                    'vars': body.get('vars', ''), 'body': body.get('body', ''),
                                    'sort': body.get('sort', 99), 'is_custom': 1})
                return self._ok({'saved': True})
            if path == '/api/config':
                cfg = llm.save_cfg(body)
                return self._ok({k: v for k, v in cfg.items() if k != 'api_key'})
            if path == '/api/reset_templates':
                for t in tpl_seed.TEMPLATES:
                    db.upsert_template(t)
                return self._ok({'restored': len(tpl_seed.TEMPLATES)})
            return self._err('未知接口', 404)
        except Exception as e:
            traceback.print_exc()
            return self._err(e, 500)

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            m = re.match(r'^/api/asset/(\d+)$', path)
            if m:
                db.del_asset(int(m.group(1)))
                return self._ok({'deleted': True})
            m = re.match(r'^/api/script/(\d+)$', path)
            if m:
                db.del_script(int(m.group(1)))
                return self._ok({'deleted': True})
            m = re.match(r'^/api/project/(\d+)$', path)
            if m:
                db.del_project(int(m.group(1)))
                return self._ok({'deleted': True})
            return self._err('未知接口', 404)
        except Exception as e:
            return self._err(e, 500)

    def do_PATCH(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            body = self._json_body()
            m = re.match(r'^/api/asset/(\d+)$', path)
            if m:
                db.upd_asset(int(m.group(1)), **body)
                return self._ok({'updated': True})
            m = re.match(r'^/api/project/(\d+)$', path)
            if m:
                db.upd_project(int(m.group(1)), **body)
                return self._ok({'updated': True})
            return self._err('未知接口', 404)
        except Exception as e:
            return self._err(e, 500)

    def _static(self, path):
        if path in ('/', ''):
            path = '/index.html'
        fn = os.path.normpath(os.path.join(STATIC, path.lstrip('/')))
        if not fn.startswith(STATIC):
            return self._err('forbidden', 403)
        if not os.path.isfile(fn):
            return self._err('not found', 404)
        ext = os.path.splitext(fn)[1].lower()
        with open(fn, 'rb') as f:
            raw = f.read()
        self._send(200, raw, MIME.get(ext, 'application/octet-stream'))


def main():
    db.init()
    n = tpl_seed.seed(db)
    cfg = llm.load_cfg()
    port = int(cfg.get('port') or 8000)
    if not os.path.isdir(STATIC):
        os.makedirs(STATIC)
    srv = ThreadingHTTPServer(('0.0.0.0', port), H)
    srv.daemon_threads = True
    ips = lan_ips()
    print('=' * 52)
    print(f'  prompt-studio · 提示词流水线工坊 已启动   模板导入 {n} 条')
    print(f'  电脑： http://127.0.0.1:{port}')
    for ip in ips:
        print(f'  手机： http://{ip}:{port}   (同一 WiFi)')
    print('=' * 52)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
