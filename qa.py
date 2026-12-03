# -*- coding: utf-8 -*-
"""质检器：把文档里的硬规则变成机器判定"""
import re

HAN = r'[\u4e00-\u9fa5]'

BAD_3D = ['3d', '写实', '照片', '真人', 'cg', '渲染', '厚涂', '油画', '超写实', 'photoreal', 'render']
BAD_FACE = ['口鼻', '嘴唇', '鼻梁', '鼻孔', '牙齿']
HUMAN_IN_SCENE = ['他', '她', '它', '人们', '路人', '人群', '人影']
HAND_IN_PROP = ['手部', '手持', '手指', '握着', '穿戴', '戴着']
UPPER = ['上衣', '上装', '外套', '衬衫', '毛衣', '大衣', 'T恤', '衬衣', '卫衣', '西装', '风衣', '背心', '马甲', '长袍', '短袖']
LOWER = ['裤', '裙', '下装', '短裤', '牛仔裤', '西裤', '长裙']
SHOE = ['鞋', '靴', '拖', '履']
TIME_WORD = ['白天', '夜晚', '夜', '清晨', '晨', '黄昏', '傍晚', '午', '日光', '月光', '灯光', '光', '影', '霓虹', '烛']
SPACE_WORD = ['室', '厅', '房', '街', '道', '林', '山', '楼', '场', '仓', '店', '院', '车内', '电梯', '天台', '桥', '巷']
MATERIAL = ['金属', '木', '石', '瓷', '皮革', '布', '丝', '棉', '麻', '纸', '玻璃', '塑', '钢', '铁', '铜', '银', '金', '玉', '骨', '毛', '皮', '胶']
STATE = ['锈', '破', '裂', '碎', '湿', '干', '亮', '暗', '沾', '滴', '卷', '熔', '腐', '新', '旧', '凝', '发', '燃']
SHOT_SIZE = ['大远景', '远景', '全景', '中景', '近景', '特写', '大特写']
MOVE_WHITE = ['推镜', '推近', '拉镜', '拉开', '摇镜', '横摇', '竖摇', '移镜', '横移', '升降', '跟随', '环绕', '手持', '变焦', '拉焦', '推焦', '静止']


def _hit(text, words):
    t = (text or '').lower()
    return [w for w in words if w.lower() in t]


def han_count(s):
    return len(re.findall(HAN, s or ''))


def check_asset(a, atype=None):
    """返回 [(级别, 规则号, 说明)]"""
    t = atype or a.get('type', 'char')
    fails = []
    name = a.get('name', '') or ''
    desc = a.get('desc_zh', '') or ''
    aliases = a.get('aliases', '') or ''
    neg = a.get('negative', '') or ''
    allfields = [name, desc, aliases, neg, a.get('style_lock', '')]

    # 通用
    if any(v is None or v == '' for v in [name, desc]):
        fails.append(('bad', 'R5', 'name 或 desc_zh 为空'))
    if han_count(name) < 4:
        fails.append(('warn', 'R2', f'名称仅 {han_count(name)} 个汉字，规范要求 ≥4'))
    if '，' in aliases or '、' in aliases:
        fails.append(('warn', 'R3', 'aliases 用了中文逗号，应为英文 ,'))
    if not neg:
        fails.append(('warn', 'R12', 'negative 为空，缺负面词'))
    if not isinstance(a.get('episodes'), list):
        fails.append(('warn', 'R5', 'episodes 不是数组'))

    joined = ' '.join([str(v) for v in allfields])

    if t == 'char':
        if not (_hit(desc, UPPER) or _hit(desc, ['服装', '衣着', '身穿'])):
            fails.append(('bad', 'R7', '缺上装描写'))
        if not _hit(desc, LOWER):
            fails.append(('bad', 'R7', '缺下装描写'))
        if not _hit(desc, SHOE):
            fails.append(('bad', 'R7', '缺鞋履描写'))
        if _hit(desc, BAD_FACE):
            fails.append(('bad', 'R8', f"出现面部细节词 {_hit(desc, BAD_FACE)}，会变 3D 写实"))
        if _hit(joined, BAD_3D):
            fails.append(('bad', 'R9', f"出现写实类词 {_hit(joined, BAD_3D)}"))
        if '纯黑' in desc or ('黑发' in desc and '渐变' not in desc):
            fails.append(('warn', 'R11', '疑似纯黑发色，主角应有辨识度色'))

    elif t == 'scene':
        if _hit(desc, HUMAN_IN_SCENE):
            fails.append(('bad', 'R13', f"场景出现人物指代 {_hit(desc, HUMAN_IN_SCENE)}，空镜头模式不允许"))
        if not _hit(desc, TIME_WORD):
            fails.append(('bad', 'R14', '缺时间或光影描写'))
        if not _hit(desc, SPACE_WORD) and len(desc) < 30:
            fails.append(('warn', 'R15', '空间类型不明显'))
        if _hit(joined, BAD_3D):
            fails.append(('bad', 'R9', f"出现写实类词 {_hit(joined, BAD_3D)}"))

    elif t == 'prop':
        if _hit(desc, HAND_IN_PROP):
            fails.append(('bad', 'R16', f"道具出现人体/持有 {_hit(desc, HAND_IN_PROP)}"))
        if not _hit(desc, MATERIAL):
            fails.append(('warn', 'R17', '缺材质描写'))
        if not _hit(desc, STATE):
            fails.append(('warn', 'R17', '缺状态描写'))
        if _hit(joined, BAD_3D):
            fails.append(('bad', 'R9', f"出现写实类词 {_hit(joined, BAD_3D)}"))

    # 长度
    limit = {'char': 200, 'scene': 140, 'prop': 140, 'fx': 140}.get(t, 200)
    if len(desc) > limit:
        fails.append(('warn', 'R6', f'描述 {len(desc)} 字，超过 {limit} 字建议上限'))

    return fails


def check_shots(shots, total_sec=None):
    fails = []
    if not isinstance(shots, list) or not shots:
        return [('bad', 'R18', '没有镜头')]
    prev = None
    tot = 0
    for i, s in enumerate(shots, 1):
        ss = s.get('shot_size', '')
        if not any(k in ss for k in SHOT_SIZE):
            fails.append(('bad', 'R18', f'第{i}镜景别不合规：{ss}'))
        if prev and ss == prev:
            fails.append(('warn', 'R18', f'第{i}镜与上一镜景别重复：{ss}'))
        prev = ss
        try:
            tot += float(s.get('dur', 0))
        except Exception:
            pass
    if total_sec:
        try:
            if abs(tot - float(total_sec)) > max(2, float(total_sec) * 0.1):
                fails.append(('warn', 'R19', f'时长合计 {tot}s，与场次 {total_sec}s 偏差大'))
        except Exception:
            pass
    return fails


def _strip_negative(t):
    """去掉"禁止/不要/避免…"这类否定分句，避免负面词污染正向检查"""
    import re
    return re.sub(r'[^。；，,\n]*(?:禁止|不要|避免|切勿|严禁)[^。；，,\n]*[。；，,]?', '', t)


def check_video(v):
    fails = []
    txt = _strip_negative((v.get('text') or '') + ' ' + (v.get('move') or ''))
    if not _hit(txt, MOVE_WHITE):
        fails.append(('bad', 'R20', '运镜不在白名单内'))
    dur = v.get('duration')
    if dur not in (5, 10):
        fails.append(('bad', 'R20', f'时长 {dur} 不在 5/10 秒'))
    if _hit(txt, ['文字', '字幕', '水印', 'logo']):
        fails.append(('warn', 'X', '提示词里出现文字/水印词'))
    if _hit(txt, ['奔跑', '打斗', '大幅转身', '跳跃']):
        fails.append(('warn', 'R2', '含高幅度动作，5 秒内易崩'))
    return fails


def grade(fails):
    if any(f[0] == 'bad' for f in fails):
        return 'bad'
    if fails:
        return 'warn'
    return 'ok'


def repair_prompt(fails, raw):
    lines = "\n".join(f"- [{lvl}] {code}: {msg}" for lvl, code, msg in fails)
    return (
        "你上一次的输出未通过以下机器检查，请逐条修正后，重新输出**完整** JSON，"
        "不要只输出改动部分，不要解释：\n" + lines +
        "\n\n上一次的输出：\n" + raw[:6000]
    )
