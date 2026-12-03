# -*- coding: utf-8 -*-
"""文档解析：docx / pdf / txt"""
import io, os, re, zipfile


def clean(t):
    t = t.replace('\r\n', '\n').replace('\r', '\n')
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


def from_docx(b):
    try:
        import docx
        d = docx.Document(io.BytesIO(b))
        out = [p.text for p in d.paragraphs]
        for tb in d.tables:
            for row in tb.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    out.append(' | '.join(cells))
        return clean('\n'.join(out))
    except ImportError:
        pass
    # 兜底：直接解 zip 拿 document.xml
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        xml = z.read('word/document.xml').decode('utf-8', 'replace')
    xml = re.sub(r'</w:p>', '\n', xml)
    xml = re.sub(r'<w:tab/>', '\t', xml)
    txt = re.sub(r'<[^>]+>', '', xml)
    return clean(txt)


def from_pdf(b):
    try:
        import PyPDF2
        r = PyPDF2.PdfReader(io.BytesIO(b))
        pages = []
        for p in r.pages:
            pages.append(p.extract_text() or '')
        t = clean('\n'.join(pages))
        if len(t) > 20:
            return t
    except Exception:
        pass
    return None


def parse(filename, b):
    ext = os.path.splitext(filename)[1].lower()
    if ext == '.docx':
        return from_docx(b)
    if ext == '.pdf':
        r = from_pdf(b)
        if r is None:
            raise ValueError('PDF 无可提取文字层（可能是扫描件/图片版），请转成 docx 或直接粘贴')
        return r
    if ext in ('.txt', '.md', '.srt'):
        for enc in ('utf-8-sig', 'utf-8', 'gbk', 'utf-16'):
            try:
                return clean(b.decode(enc))
            except Exception:
                continue
        return clean(b.decode('utf-8', 'replace'))
    if ext == '.doc':
        raise ValueError('旧版 .doc 无法解析，请另存为 .docx')
    return clean(b.decode('utf-8', 'replace'))
