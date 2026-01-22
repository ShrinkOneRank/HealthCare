import streamlit as st
import os
import io
import json
import time
import hashlib
import html
from datetime import datetime
from uuid import uuid4
from streamlit_lottie import st_lottie
from PyPDF2 import PdfReader
import shutil
import base64
import re
import ast
import threading
import socket
import urllib.parse
# optional OCR / image conversion
try:
    from pdf2image import convert_from_bytes
    PDF2IMAGE_AVAILABLE = True
except Exception:
    PDF2IMAGE_AVAILABLE = False

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except Exception:
    PYTESSERACT_AVAILABLE = False
try:
    import cv2
    OPENCV_AVAILABLE = True
except Exception:
    OPENCV_AVAILABLE = False
try:
    from docx import Document
    DOCX_AVAILABLE = True
except Exception:
    DOCX_AVAILABLE = False

from initialization import get_llm, DASHSCOPE_API_KEY, DASHSCOPE_API_BASE
try:
    from openai import OpenAI
    _OPENAI_SDK_AVAILABLE = True
except Exception:
    _OPENAI_SDK_AVAILABLE = False
import subprocess
import tempfile
import shutil
try:
    import mammoth
    MAMMOTH_AVAILABLE = True
except Exception:
    MAMMOTH_AVAILABLE = False

# Page: Profile Screen
language = st.session_state.get('language', 'English')

# Paths
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SELF_INTRO_DIR = os.path.join(BASE_DIR, 'self-introduce')
HISTORY_FILE = os.path.join(SELF_INTRO_DIR, 'history.json')

os.makedirs(SELF_INTRO_DIR, exist_ok=True)
if not os.path.exists(HISTORY_FILE):
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump([], f, ensure_ascii=False, indent=2)


# Removed local HTTP server helpers. Application now uses direct OS default viewer
# via `open_pdf_locally()`; if opening fails the function will report errors.


def load_history():
    with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_history(records):
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def ensure_filename_safe(name: str) -> str:
    return name.replace(' ', '_')


def escape_latex(text: str) -> str:
    # Minimal LaTeX escaping
    replace_map = {
        '\\': r'\\textbackslash{}',
        '&': r'\\&',
        '%': r'\\%',
        '$': r'\\$',
        '#': r'\\#',
        '_': r'\\_',
        '{': r'\\{',
        '}': r'\\}',
        '~': r'\\textasciitilde{}',
        '^': r'\\^{}',
        '  ': ' ',
    }
    for k, v in replace_map.items():
        text = text.replace(k, v)
    return text


def contains_chinese(s: str) -> bool:
    if not s:
        return False
    for ch in s:
        if '\u4e00' <= ch <= '\u9fff':
            return True
    return False


def pdf_to_text(file, force_ocr: bool = False) -> str:
    # file: UploadedFile or file-like
    # Try direct text extraction first
    text = ''
    try:
        reader = PdfReader(file)
        pages = []
        for p in reader.pages:
            try:
                pages.append(p.extract_text() or '')
            except Exception:
                pages.append('')
        text = '\n\n'.join(pages)
    except Exception:
        text = ''

    # Heuristic: if extracted text is too short or contains replacement characters, fall back to OCR
    def needs_ocr(t: str) -> bool:
        if not t or len(t) < 40:
            return True
        if t.count('\ufffd') > 0:
            return True
        # Heuristic: detect likely mojibake/encoding issues
        total_chars = len(t)
        if total_chars > 0:
            non_ascii = sum(1 for c in t if ord(c) > 127)
            chinese = sum(1 for c in t if '\u4e00' <= c <= '\u9fff')
            # If there are almost no Chinese characters but many non-ascii chars,
            # it's likely extraction produced garbled unicode (fonts/embedding issues).
            if chinese / total_chars < 0.02 and non_ascii / total_chars > 0.3:
                return True
            # If the text contains a lot of characters in uncommon ranges (indicative of wrong script),
            # trigger OCR as well.
            uncommon = 0
            for c in t:
                o = ord(c)
                # Indicative ranges for scripts like Malayalam, Sinhala, Thaana, etc.
                if (0x0900 <= o <= 0x0DFF) or (0x0E00 <= o <= 0x0EFF) or (0x0780 <= o <= 0x07BF):
                    uncommon += 1
            if uncommon / total_chars > 0.1:
                return True
        return False

    if (force_ocr or needs_ocr(text)) and PDF2IMAGE_AVAILABLE and PYTESSERACT_AVAILABLE:
        try:
            file.seek(0)
            data = file.read()
            # Use higher DPI for better OCR on Chinese text
            images = convert_from_bytes(data, dpi=400)
            ocr_pages = []
            for img in images:
                # Preprocess image for better OCR: prefer OpenCV pipeline, fallback to Pillow ops
                def preprocess_pil_image(pil_image):
                    try:
                        from PIL import Image
                        import numpy as np
                        arr = np.array(pil_image.convert('RGB'))
                        gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
                        denoised = cv2.bilateralFilter(gray, 9, 75, 75)
                        # Otsu threshold
                        _, th = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                        # Deskew
                        coords = cv2.findNonZero(255 - th)
                        if coords is not None:
                            rect = cv2.minAreaRect(coords)
                            angle = rect[-1]
                            if angle < -45:
                                angle = -(90 + angle)
                            else:
                                angle = -angle
                            (h, w) = th.shape[:2]
                            M = cv2.getRotationMatrix2D((w//2, h//2), angle, 1.0)
                            th = cv2.warpAffine(th, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
                        return Image.fromarray(th)
                    except Exception:
                        from PIL import ImageOps, ImageFilter
                        im = pil_image.convert('L')
                        im = ImageOps.autocontrast(im)
                        im = im.filter(ImageFilter.MedianFilter(size=3))
                        return im

                proc_img = preprocess_pil_image(img)
                try:
                    # Use LSTM engine and an automatic page segmentation mode suitable for full pages
                    txt = pytesseract.image_to_string(proc_img, lang='chi_sim+eng', config='--oem 1 --psm 3')
                except Exception:
                    try:
                        txt = pytesseract.image_to_string(proc_img, lang='chi_sim+eng')
                    except Exception:
                        txt = pytesseract.image_to_string(proc_img)
                ocr_pages.append(txt)
            ocr_text = '\n\n'.join(ocr_pages)
            if ocr_text and len(ocr_text) > len(text):
                text = ocr_text
        except Exception:
            pass

    return text


def perform_rerun():
    """Compatible rerun helper: try st.rerun(), then experimental, else toggle a session flag."""
    try:
        st.rerun()
        st.session_state['_last_rerun_method'] = 'st.rerun'
        return
    except Exception:
        pass
    try:
        st.experimental_rerun()
        st.session_state['_last_rerun_method'] = 'experimental_rerun'
        return
    except Exception:
        # Avoid importing or raising internal Streamlit exceptions which vary by version.
        # Fallback: toggle a dummy session_state key to prompt UI update.
        st.session_state['_refresh_needed'] = not st.session_state.get('_refresh_needed', False)
        st.session_state['_last_rerun_method'] = 'session_toggle'


def check_pdflatex_available() -> bool:
    try:
        subprocess.run(['pdflatex', '--version'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def check_xelatex_available() -> bool:
    try:
        subprocess.run(['xelatex', '--version'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def compile_latex(latex_source: str, workdir: str = None, timeout: int = 20, force_xelatex: bool = False):
    """Compile LaTeX source to PDF. Uses xelatex when forced, Chinese detected, or ctex package used; fallback to pdflatex.
    Returns (success: bool, log: str, pdf_path or None)"""
    use_xelatex = force_xelatex or contains_chinese(latex_source) or '\\usepackage{ctex}' in latex_source

    if use_xelatex and not check_xelatex_available():
        return False, 'xelatex not available in server environment (required for Chinese).', None
    if not use_xelatex and not check_pdflatex_available():
        return False, 'pdflatex not available in server environment.', None

    tmpdir = workdir or tempfile.mkdtemp()
    texfile = os.path.join(tmpdir, 'document.tex')
    with open(texfile, 'w', encoding='utf-8') as f:
        f.write(latex_source)

    if use_xelatex:
        cmd = ['xelatex', '-interaction=nonstopmode', '-halt-on-error', 'document.tex']
    else:
        cmd = ['pdflatex', '-interaction=nonstopmode', '-halt-on-error', 'document.tex']

    try:
        result1 = subprocess.run(cmd, cwd=tmpdir, capture_output=True, text=True, timeout=timeout)
        result2 = subprocess.run(cmd, cwd=tmpdir, capture_output=True, text=True, timeout=timeout)
        log = result1.stdout + '\n' + result1.stderr + '\n' + result2.stdout + '\n' + result2.stderr
        pdf_path = os.path.join(tmpdir, 'document.pdf')
        if os.path.exists(pdf_path):
            return True, log, pdf_path
        else:
            return False, log, None
    except subprocess.TimeoutExpired:
        return False, 'LaTeX compiler timed out', None
    except Exception as e:
        return False, str(e), None


def docx_to_text(file) -> str:
    if not DOCX_AVAILABLE:
        return ''
    # file is uploaded BytesIO
    doc = Document(file)
    paragraphs = [p.text for p in doc.paragraphs]
    return '\n\n'.join(paragraphs)


def docx_to_html(file) -> str:
    """Try to convert docx to HTML using mammoth if available."""
    if not MAMMOTH_AVAILABLE:
        return ''
    file.seek(0)
    try:
        result = mammoth.convert_to_html(file)
        return result.value
    except Exception:
        return ''


def load_lottiefile(filepath: str):
    """Load a lottie animation JSON from disk."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def generate_copy_name(original_name: str, ext: str, directory: str = SELF_INTRO_DIR):
    """Return a unique copy-style filename and full path in the given directory.

    Pattern: <safe_base>_copy.ext, then _copy1, _copy2 ... if collisions exist.
    """
    safe_base = ensure_filename_safe(os.path.splitext(original_name or 'file')[0]) or 'file'
    ext_clean = (ext or '').lstrip('.')
    base = f"{safe_base}_copy"
    candidate = f"{base}.{ext_clean}" if ext_clean else base
    idx = 1
    while os.path.exists(os.path.join(directory, candidate)):
        candidate = f"{base}{idx}.{ext_clean}" if ext_clean else f"{base}{idx}"
        idx += 1
    return candidate, os.path.join(directory, candidate)


def save_text_to_docx(text: str, original_name: str):
    """Save plain text back to a .docx using python-docx (basic conversion)."""
    if not DOCX_AVAILABLE:
        raise RuntimeError('python-docx not available')
    doc = Document()
    paras = [p for p in text.split('\n\n') if p.strip()]
    for p in paras:
        doc.add_paragraph(p)
    fname, outpath = generate_copy_name(original_name, 'docx')
    doc.save(outpath)
    records = load_history()
    ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    uid = uuid4().hex[:8]
    record = {'id': uid, 'filename': fname, 'original_name': original_name, 'ext': 'docx', 'timestamp': ts, 'note': '', 'path': outpath}
    records.insert(0, record)
    save_history(records)
    return record


def build_deepseek_prompt(user_instruction: str, current_latex: str, last_error: str = None, commands: str = None) -> str:
    """Construct a prompt to send to DeepSeek (DeepSeek-chat) to modify LaTeX.

    This wraps user instruction and current LaTeX, and optionally includes last compilation errors.
    """
    # 简洁中文提示：只给必要约束，保留语言与联系人字段
    parts = [
        "你是 LaTeX 编辑助手。仅返回完整 LaTeX 源，不要解释或输出额外文本。",
        "要求：生成的 LaTeX 必须可编译，不添加外部文件；保留原文语言和已有联系人信息，不要杜撰或更改。",
        f"指令：{user_instruction}",
    ]
    if last_error:
        parts.append(f"上次编译错误：{last_error}")
    if commands:
        parts.append(f"额外约束：{commands}")
    parts.append("当前 LaTeX：\n\n" + current_latex)
    return '\n\n'.join(parts)


def build_regenerate_prompt(extracted_text: str, original_name: str = None, commands: str = None) -> str:
    """Prompt to ask the LLM to generate a complete, compilable LaTeX document from plain extracted text.
    The model should return only valid LaTeX source, no commentary or markdown fences.
    """
    # 简洁中文提示：从纯文本生成完整 LaTeX，保留语言与联系人
    parts = [
        "你是 LaTeX 专家。将下列纯文本生成完整可编译的 LaTeX，仅返回 LaTeX 源。",
        "要求：不要翻译原文；若含中文请使用 UTF-8 并在导言区加入\\usepackage[UTF8]{ctex}；保留已有联系人信息，不要杜撰。",
    ]
    if original_name:
        parts.append(f"原始文件名：{original_name}")
    if commands:
        parts.append(f"额外约束：{commands}")
    parts.append("纯文本（可能含 OCR 错误）：\n\n" + extracted_text)
    return '\n\n'.join(parts)


def build_qwen_doc_prompt(original_name: str = None) -> str:
    parts = [
        "请读取用户上传的 PDF 简历，并输出一份完整可编译的 LaTeX 源文件。",
        "必须严格忠实于 PDF 原文，严禁编造/虚构/补全任何未在 PDF 出现的姓名、联系方式、经历、技能、项目、证书等信息。",
        "如果某段或字段识别不清晰，请进行标注或留空，不要猜测填充。",
        "只返回 LaTeX 源代码本身（以 \\documentclass 开头，以 \\end{document} 结束），不要输出解释、Markdown 代码块或其他文本。",
        "保持原文语言与格式；若含中文请使用 UTF-8，并在导言区加入 \\usepackage[UTF8]{ctex}。",
    ]
    if original_name:
        parts.append(f"原始文件名：{original_name}")
    return '\n'.join(parts)


def try_pdftotext_cli_to_latex(pdf_path: str, title: str = None) -> str:
    """尽量利用命令行 pdftotext (-layout) 提取文本，再包装成参考 LaTeX。

    仅作为 qwen 提示的辅助参考；若 pdftotext 不存在或失败则返回空字符串。
    """
    try:
        exe = shutil.which('pdftotext')
        if not exe:
            return ''
        result = subprocess.run([exe, '-layout', pdf_path, '-'], capture_output=True, text=True, timeout=25)
        if result.returncode != 0:
            return ''
        txt = result.stdout or ''
        if not txt.strip():
            return ''
        return create_latex_from_text(txt, title=title or os.path.basename(pdf_path))
    except Exception:
        return ''


def prepare_pdf_tool_refs(pdf_path: str, original_name: str = None):
    """使用本地工具生成参考 LaTeX 与纯文本，供 qwen-max 对照。

    返回 (cli_latex, text_latex, extracted_text)
    - cli_latex: 来自 pdftotext -layout 包装的 LaTeX（若不可用则空字符串）
    - text_latex: 用 pdf_to_text 提取文本后包装的 LaTeX（若失败则空字符串）
    - extracted_text: 纯文本提取结果（若失败则空字符串）
    """
    cli_latex = try_pdftotext_cli_to_latex(pdf_path, title=original_name)
    extracted_text = ''
    text_latex = ''
    try:
        with open(pdf_path, 'rb') as f:
            data = f.read()
        extracted_text = pdf_to_text(io.BytesIO(data)) or ''
        if extracted_text.strip():
            text_latex = create_latex_from_text(extracted_text, title=original_name or os.path.basename(pdf_path))
    except Exception:
        extracted_text = ''
        text_latex = ''
    return cli_latex, text_latex, extracted_text


def generate_latex_from_pdf_via_qwen_doc(pdf_path: str, original_name: str = None) -> str:
    """使用本地工具提取内容并交给 qwen-max 生成 LaTeX（不再上传 PDF）。"""
    if not _OPENAI_SDK_AVAILABLE:
        raise RuntimeError('openai SDK not available')
    api_key = DASHSCOPE_API_KEY or os.getenv('DASHSCOPE_API_KEY')
    api_base = DASHSCOPE_API_BASE or os.getenv('DASHSCOPE_API_BASE') or "https://dashscope.aliyuncs.com/compatible-mode/v1"
    if not api_key:
        raise RuntimeError('DASHSCOPE_API_KEY 未设置，无法调用 qwen-max')
    client = OpenAI(api_key=api_key, base_url=api_base)

    cli_latex, text_latex, extracted_text = prepare_pdf_tool_refs(pdf_path, original_name)

    def _trim(s: str, limit: int = 8000):
        if not s:
            return ''
        s = s.strip()
        return s[:limit] if len(s) > limit else s

    cli_ref = _trim(cli_latex)
    txt_ref = _trim(text_latex)
    extracted_trim = _trim(extracted_text, limit=8000)

    prompt = build_qwen_doc_prompt(original_name=original_name)
    user_parts = [prompt]
    if cli_ref:
        user_parts.append("[参考] 命令行 pdftotext->LaTeX（可能有误，仅供对照，禁止编造未出现信息）：\n" + cli_ref)
    if txt_ref:
        user_parts.append("[参考] 文本提取->LaTeX（可能有误，仅供对照，禁止编造未出现信息）：\n" + txt_ref)
    if extracted_trim:
        user_parts.append("[参考] 纯文本提取（可能有 OCR/布局误差，请勿填补缺失字段）：\n" + extracted_trim)

    user_msg = '\n\n'.join(user_parts)

    completion = client.chat.completions.create(
        model="qwen-max",
        messages=[
            {"role": "system", "content": "你是严格的 LaTeX 转换助手。必须完全忠实原文，若参考内容有遗漏/不清晰，请留空或删除，不要编造。仅返回 LaTeX 源，不要代码块/解释。"},
            {"role": "user", "content": user_msg},
        ],
    )
    try:
        return completion.choices[0].message.content
    except Exception:
        return str(completion)


def build_autofix_prompt(latex_source: str, original_name: str = None) -> str:
    """构建用于自动修复 LaTeX 的提示：
    - 若 LaTeX 无需修改即可编译，模型**必须仅**返回字符 `1`（ASCII 数字一），且不得返回任何额外文本。
    - 若存在任何会导致编译失败的语法/环境/转义/包/未闭合等问题，模型应仅返回完整、可编译的 LaTeX 源（以 \documentclass 开始，以 \end{document} 结束），不要返回解释、注释或其它文本。
    - 不要添加或伪造用户联系人信息；仅为修复语法做最小必要改动。
    """
    parts = [
        "你是严格的 LaTeX 修复助手。请严格遵守下列要求：",
        "1) 如果输入的 LaTeX 在原样下可直接编译且不需任何修改，模型必须仅返回单个字符 1（ASCII 数字一），不要额外任何文字、注释或换行。",
        "2) 如果需要任何修改以保证可编译，模型必须仅返回完整、可编译的 LaTeX 源（以 \\documentclass 开头，以 \\end{document} 结束），不要解释、不要注释、不要多余空行或其他文本。",
        "3) 严禁修改或伪造任何用户的个人信息（姓名、联系方式、日期、经历等）；仅做最小必要的语法/环境/转义修复。",
        "4) 返回内容不得包含代码块标记（```）、引号包裹、消息头或任何多余格式；仅返回上述两种形式之一（单字符 1 或完整 LaTeX 源）。",
        "5) 若无法生成可编译的 LaTeX，请仅返回：ERROR: cannot generate LaTeX 。不要添加其它说明。",
    ]
    if original_name:
        parts.append(f"原始文件名：{original_name}")
    parts.append("下面是要检查的 LaTeX 源：\n\n" + latex_source)
    return '\n\n'.join(parts)


def send_autofix_deepseek(llm, latex_source: str, original_name: str = None):
    """Send the autofix prompt to the LLM using the generic fallback caller."""
    prompt = build_autofix_prompt(latex_source, original_name=original_name)
    # Prefer calling with message objects if the adapter supports them
    try:
        from langchain.schema import SystemMessage, HumanMessage
        msgs = [SystemMessage(content=prompt), HumanMessage(content='请按上面要求返回。')]
        if hasattr(llm, 'generate'):
            try:
                return llm.generate(msgs)
            except Exception:
                pass
        if hasattr(llm, 'chat'):
            try:
                return llm.chat(msgs)
            except Exception:
                pass
        if callable(llm):
            try:
                return llm(msgs)
            except Exception:
                pass
    except Exception:
        pass

    # Fallback to generic single-string prompt
    return call_llm_with_fallback(llm, prompt)


def call_llm_with_fallback(llm, prompt):
    """Call LLM with several possible invocation signatures to maximize compatibility.
    Returns the raw response object from the first successful call.
    Raises the last exception if all forms fail.
    """
    last_exc = None
    # If DASHSCOPE_API_KEY is set and OpenAI SDK is available, attempt qwen-compatible endpoint first.
    try:
        api_key = os.getenv('DASHSCOPE_API_KEY')
        if api_key and _OPENAI_SDK_AVAILABLE:
            try:
                client = OpenAI(api_key=api_key, base_url="https://dashscope.aliyuncs.com/compatible-mode/v1")
                # Normalize prompt into messages list for chat completion
                if isinstance(prompt, str):
                    messages = [{"role": "user", "content": prompt}]
                else:
                    messages = prompt
                resp = client.chat.completions.create(model="qwen-max", messages=messages)
                return resp
            except Exception as e:
                last_exc = e
    except Exception:
        pass

    # Try safer, plain-text first approaches as many adapters accept a raw string.
    call_forms = []
    # 1) Prefer .generate(prompt) with a plain string (if available)
    if hasattr(llm, 'generate'):
        call_forms.append(lambda: llm.generate(prompt))
    # 2) If object is callable, try calling with a plain string
    if callable(llm):
        call_forms.append(lambda: llm(prompt))
    # 3) If LangChain message classes are available, construct HumanMessage objects
    try:
        from langchain.schema import HumanMessage
        langchain_msgs = [HumanMessage(content=prompt)]
        if hasattr(llm, 'generate'):
            call_forms.append(lambda: llm.generate(langchain_msgs))
        if hasattr(llm, 'chat'):
            call_forms.append(lambda: llm.chat(langchain_msgs))
        # Also allow calling the wrapper directly with message objects
        if callable(llm):
            call_forms.append(lambda: llm(langchain_msgs))
    except Exception:
        pass
    # 4) Some SDKs (OpenAI-like) accept list-of-dict messages; try as a last resort
    if hasattr(llm, 'generate'):
        call_forms.append(lambda: llm.generate([{"role": "user", "content": prompt}]))
    if hasattr(llm, 'chat'):
        call_forms.append(lambda: llm.chat([{"role": "user", "content": prompt}]))

    for fn in call_forms:
        try:
            res = fn()
            return res
        except Exception as e:
            # If the adapter complains about unknown message types, continue trying other shapes.
            # Record last exception for final raise.
            last_exc = e
            # If LangChain-specific TypeError mentioning 'Got unknown type' appears, continue
            try:
                if isinstance(e, TypeError) and 'Got unknown type' in str(e):
                    # try next form
                    continue
            except Exception:
                pass
            continue
    # If we get here, all attempts failed
    raise last_exc


def extract_text_from_llm_response(resp) -> str:
    """Try to extract a textual answer from various LLM response shapes."""
    # 1) LangChain-like Generation container
    try:
        g = getattr(resp, 'generations', None)
        if g:
            try:
                return g[0][0].text
            except Exception:
                try:
                    return g[0].text
                except Exception:
                    pass
    except Exception:
        pass

    # 2) LangChain/other message objects that expose `content` (e.g., AIMessage)
    try:
        if hasattr(resp, 'content'):
            c = getattr(resp, 'content')
            if callable(c):
                try:
                    return c()
                except Exception:
                    pass
            else:
                return c
    except Exception:
        pass

    # 3) OpenAI-like response with choices/message
    try:
        if hasattr(resp, 'choices'):
            ch = getattr(resp, 'choices')
            if ch and len(ch) > 0:
                first = ch[0]
                # dict shape
                if isinstance(first, dict):
                    if 'message' in first and isinstance(first['message'], dict) and 'content' in first['message']:
                        return first['message']['content']
                    if 'text' in first:
                        return first['text']
                # object shape
                if hasattr(first, 'message') and hasattr(first.message, 'content'):
                    return first.message.content
                if hasattr(first, 'text'):
                    return first.text
    except Exception:
        pass

    # 4) If it's a mapping/dict-like top-level response
    try:
        if isinstance(resp, dict):
            # try common keys
            for k in ('text', 'content', 'message'):
                if k in resp:
                    v = resp[k]
                    if isinstance(v, str):
                        return v
                    if isinstance(v, dict) and 'content' in v:
                        return v['content']
    except Exception:
        pass

    # 5) Fallback to string conversion
    try:
        return str(resp)
    except Exception:
        return ''


def format_llm_debug(resp_or_exc) -> str:
    """Return a concise debug string for a model response or exception."""
    try:
        # If it's an exception, show its repr
        if isinstance(resp_or_exc, Exception):
            return f"Exception: {repr(resp_or_exc)}"
        # Try common structured attributes
        parts = []
        parts.append(f"type={type(resp_or_exc)}")
        try:
            # Some SDKs have .generations or .choices
            if hasattr(resp_or_exc, 'generations'):
                parts.append(f"generations_len={len(getattr(resp_or_exc, 'generations'))}")
        except Exception:
            pass
        try:
            if hasattr(resp_or_exc, 'choices'):
                parts.append(f"choices_len={len(getattr(resp_or_exc, 'choices'))}")
        except Exception:
            pass
        # Fallback to repr (may be large)
        parts.append('repr=' + repr(resp_or_exc))
        return '\n'.join(parts)
    except Exception as e:
        return f"(failed to format resp) {repr(e)}"


def create_latex_from_text(text: str, title: str = 'Resume') -> str:
    body = text
    # If Chinese detected, prefer xeLaTeX + ctex
    if contains_chinese(text) or contains_chinese(title):
        body_escaped = escape_latex(text)
        latex = f"""\\documentclass{{article}}
\\usepackage[UTF8]{{ctex}}
\\usepackage{{geometry}}
\\usepackage{{hyperref}}
\\title{{{escape_latex(title)}}}
\\begin{{document}}
\\maketitle

{body_escaped}

\\end{{document}}"""
    else:
        body_escaped = escape_latex(text)
        latex = f"""\\documentclass{{article}}
\\usepackage[utf8]{{inputenc}}
\\usepackage[T1]{{fontenc}}
\\usepackage{{lmodern}}
\\usepackage{{hyperref}}
\\title{{{escape_latex(title)}}}
\\begin{{document}}
\\maketitle

{body_escaped}

\\end{{document}}"""
    return latex


def show_pdf_inline(pdf_path: str, height: int = 800):
    """Attempt to render a PDF inline. If the browser blocks embedded PDFs, show a download fallback.

    Many browsers (Chrome) block rendering PDFs from data URLs; we therefore render an <object>
    embed and always show a download button as a reliable fallback.
    """
    try:
        with open(pdf_path, 'rb') as f:
            data = f.read()
        b64 = base64.b64encode(data).decode('ascii')
        html = f"""
        <div>
          <object data="data:application/pdf;base64,{b64}" type="application/pdf" width="100%" height="{height}px">
            <p>PDF 预览不可用或被浏览器阻止。请使用下方的下载按钮查看。 If you see this message, click Download.</p>
          </object>
        </div>
        """
        try:
            st.components.v1.html(html, height=height)
        except Exception:
            # Last resort: render as iframe
            iframe = f"<iframe src='data:application/pdf;base64,{b64}' width='100%' height='{height}px' ></iframe>"
            try:
                st.components.v1.html(iframe, height=height)
            except Exception:
                st.error('浏览器阻止内嵌 PDF 预览。请使用下载按钮查看。')
        # Always provide a download button (reliable fallback)
        try:
            st.download_button('Download PDF', data, file_name=os.path.basename(pdf_path))
        except Exception:
            pass
    except Exception as e:
        st.error(f'无法预览 PDF：{e}')


def open_pdf_locally(pdf_path: str):
    """Open a PDF using the server's OS default application.

    Tries several platform-appropriate methods and logs results.
    Returns True on success, False on failure.
    """
    logpath = os.path.join(SELF_INTRO_DIR, 'open_attempt.log')
    # Minimal runtime logging kept: open_attempt.log is used to record results.
    try:
        # ensure session flags exist so UI can reflect invocation
        try:
            st.session_state.setdefault('_last_local_open_path', None)
            st.session_state.setdefault('_last_local_open_error', None)
        except Exception:
            pass
        if not pdf_path or not os.path.exists(pdf_path):
            try:
                st.error('无法在本地打开：文件不存在')
            except Exception:
                pass
            st.session_state['_last_local_open_error'] = 'file_not_found'
            return False

        abs_path = os.path.abspath(pdf_path)
        tried = None

        # 1) Windows: os.startfile
        try:
            if os.name == 'nt':
                os.startfile(abs_path)
                tried = 'os.startfile'
        except Exception:
            tried = None

        # 2) Windows: ShellExecuteW via ctypes
        if not tried and os.name == 'nt':
            try:
                import ctypes
                r = ctypes.windll.shell32.ShellExecuteW(None, 'open', abs_path, None, None, 1)
                if isinstance(r, int) and r > 32:
                    tried = 'ShellExecuteW'
            except Exception:
                tried = None

        # 3) macOS: open
        if not tried and sys.platform == 'darwin':
            try:
                subprocess.Popen(['open', abs_path])
                tried = 'open'
            except Exception:
                tried = None

        # 4) Linux: xdg-open
        if not tried and sys.platform.startswith('linux'):
            try:
                subprocess.Popen(['xdg-open', abs_path])
                tried = 'xdg-open'
            except Exception:
                tried = None

        # 5) Windows fallback: start via shell
        if not tried and os.name == 'nt':
            try:
                subprocess.Popen(f'start "" "{abs_path}"', shell=True)
                tried = 'cmd_start'
            except Exception:
                tried = None

        if tried:
            st.session_state['_last_local_open_path'] = abs_path
            st.session_state['_last_local_open_error'] = ''
            try:
                with open(logpath, 'a', encoding='utf-8') as _log:
                    _log.write(f"{datetime.utcnow().isoformat()} - OK - {abs_path} - method={tried}\n")
            except Exception:
                pass
            return True

        # If direct opens failed, optionally try triggering the helper local-open server if available
        try:
            fname = os.path.basename(abs_path)
            if 'ensure_local_open_server_and_get_url' in globals():
                url = ensure_local_open_server_and_get_url(fname)
                if url:
                    try:
                        import urllib.request
                        urllib.request.urlopen(url, timeout=5)
                        try:
                            st.success(f'已请求本地服务器打开：{fname} (via {url})')
                        except Exception:
                            pass
                        try:
                            with open(logpath, 'a', encoding='utf-8') as _log:
                                _log.write(f"{datetime.utcnow().isoformat()} - TRIGGERED - {abs_path} - via {url}\n")
                        except Exception:
                            pass
                        st.session_state['_last_local_open_path'] = abs_path
                        st.session_state['_last_local_open_error'] = ''
                        return True
                    except Exception as e2:
                        try:
                            st.error(f'通过本地服务器打开失败：{e2}')
                        except Exception:
                            pass
                        try:
                            with open(logpath, 'a', encoding='utf-8') as _log:
                                _log.write(f"{datetime.utcnow().isoformat()} - TRIGGER_FAIL - {abs_path} - {repr(e2)}\n")
                                _log.write(str(e2) + '\n')
                        except Exception:
                            pass
                        return False
        except Exception:
            pass

        try:
            st.error('无法在本地打开文件：所有尝试均失败。')
        except Exception:
            pass
        st.session_state['_last_local_open_error'] = 'all_attempts_failed'
        try:
            with open(logpath, 'a', encoding='utf-8') as _log:
                _log.write(f"{datetime.utcnow().isoformat()} - FAIL - {abs_path} - all_attempts_failed\n")
        except Exception:
            pass
        return False
    except Exception as e:
        try:
            st.error(f'内部错误：{e}')
        except Exception:
            pass
        st.session_state['_last_local_open_error'] = str(e)
        try:
            with open(logpath, 'a', encoding='utf-8') as _log:
                _log.write(f"{datetime.utcnow().isoformat()} - EXCEPTION - {pdf_path} - {repr(e)}\n")
        except Exception:
            pass
        return False


def open_pdf_from_history(path: str, filename: str = None):
    """Callback helper for history 'open' buttons. Writes a trigger log, calls open_pdf_locally,
    and sets session_state flags for UI feedback."""
    # Minimal callback: call open_pdf_locally and record result in session_state.
    ok = open_pdf_locally(path)
    # store last result for UI or later inspection
    try:
        st.session_state['_last_history_open_path'] = path
        st.session_state['_last_history_open_ok'] = bool(ok)
        if not ok:
            st.session_state['_last_history_open_error'] = st.session_state.get('_last_local_open_error', '')
        else:
            st.session_state['_last_history_open_error'] = ''
    except Exception:
        pass


def open_pdf_in_new_tab(pdf_path: str):
    # Deprecated: use local open instead. Delegate to open_pdf_locally for simplicity.
    try:
        return open_pdf_locally(pdf_path)
    except Exception as e:
        try:
            st.error(f'无法在本地打开 PDF：{e}')
        except Exception:
            pass
        st.session_state['_last_local_open_error'] = str(e)
        return False


def prepare_pdf_open_link(pdf_path: str, max_inline_size: int = 2 * 1024 * 1024):
    """Prepare session state keys to render a user-clickable link to open the PDF.

    For small files (default <2MB) stores a base64 data URL in `_pdf_open_b64` for a direct anchor.
    For larger files stores the path in `_pdf_open_path` and shows a download prompt instead.
    """
    # Simplified: record the absolute path so callers can provide a local-open button.
    try:
        st.session_state.pop('_pdf_open_error', None)
    except Exception:
        pass
    try:
        if not pdf_path or not os.path.exists(pdf_path):
            st.session_state['_pdf_open_error'] = 'file_not_found'
            return
        st.session_state['_pdf_open_path'] = os.path.abspath(pdf_path)
        st.session_state['_pdf_open_name'] = os.path.basename(pdf_path)
    except Exception as e:
        try:
            st.session_state['_pdf_open_error'] = str(e)
        except Exception:
            pass


def render_open_pdf_button(pdf_path: str, label: str = 'Open in new tab'):
    """Render a visible anchor styled as a button that opens the PDF in a new tab.

    This attempts to prepare a usable URL (local server preferred, then data: URL),
    shows diagnostic info, and renders either a clickable anchor or a download fallback.
    """
    # Simplified UX: provide a server-side local-open button instead of attempting new-tab links.
    if not pdf_path or not os.path.exists(pdf_path):
        st.warning('文件不存在，无法打开。')
        return
    st.write(f'准备在本地打开: `{pdf_path}`')
    btn_key = f'open_local_btn_{ensure_filename_safe(os.path.basename(pdf_path))}'
    if st.button(label.replace('Open in new tab', 'Open locally'), key=btn_key):
        try:
            open_pdf_locally(pdf_path)
        except Exception as e:
            try:
                st.error(f'无法在本地打开文件：{e}')
            except Exception:
                pass


def preview_pdf_as_images(pdf_path: str, max_pages: int = 50, dpi: int = 150):
    """Fallback preview: convert PDF pages to images and display with simple pagination.

    Uses `pdf2image.convert_from_bytes` when available. This avoids browser PDF plugin sandboxing
    because images are rendered directly inside the Streamlit app.
    """
    if not PDF2IMAGE_AVAILABLE:
        st.warning('pdf2image 未安装或不可用：无法以图片方式预览 PDF。')
        return
    try:
        if not pdf_path or not os.path.exists(pdf_path):
            st.error('要预览的 PDF 不存在。')
            return
        with open(pdf_path, 'rb') as f:
            data = f.read()
        # Convert pages (may be memory/time heavy for many pages)
        images = convert_from_bytes(data, dpi=dpi)
        total = len(images)
        if total == 0:
            st.info('PDF 无可用页面以预览。')
            return

        # Store an index per-file so multiple previews don't clash
        key_idx = f'_pdf_preview_idx_{os.path.basename(pdf_path)}'
        idx = st.session_state.get(key_idx, 0)
        if idx < 0:
            idx = 0
        if idx >= total:
            idx = total - 1

        nav_col1, nav_col2, nav_col3 = st.columns([1,1,6])
        with nav_col1:
            if st.button('上一页', key=key_idx + '_prev') and idx > 0:
                st.session_state[key_idx] = idx - 1
                perform_rerun()
        with nav_col2:
            if st.button('下一页', key=key_idx + '_next') and idx < total - 1:
                st.session_state[key_idx] = idx + 1
                perform_rerun()
        with nav_col3:
            st.write(f'Page {idx+1} / {total} — {os.path.basename(pdf_path)}')

        # Display the selected page image
        img = images[idx]
        try:
            st.image(img, use_column_width=True)
        except Exception:
            # If direct PIL image fails, convert to bytes
            from io import BytesIO
            buf = BytesIO()
            img.save(buf, format='PNG')
            buf.seek(0)
            st.image(buf.read())

        # show small thumbnails for quick navigation if doc is short
        try:
            if total <= 8:
                thumbs = []
                from io import BytesIO
                for i, p in enumerate(images):
                    b = BytesIO()
                    p.thumbnail((160, 160))
                    p.save(b, format='PNG')
                    thumbs.append(b.getvalue())
                cols = st.columns(len(thumbs))
                for i, t in enumerate(thumbs):
                    with cols[i]:
                        if st.button(f'{i+1}', key=f'{key_idx}_thumb_{i}'):
                            st.session_state[key_idx] = i
                            perform_rerun()
                        st.image(t)
        except Exception:
            pass

    except Exception as e:
        st.error(f'以图片方式预览失败：{e}')
def ensure_local_file_server_and_get_url(filename: str) -> str:
    """Ensure a local HTTP server is running serving SELF_INTRO_DIR and return URL for filename.

    This implementation attempts to bind a ThreadingHTTPServer in the main thread so that
    port-binding errors surface immediately. It starts the server in a daemon thread and
    stores the server object in globals for later inspection.
    """
    global _local_server_thread, _local_server_port, _local_server_httpd
    # If session already knows the URL/port, reuse it
    try:
        if st.session_state.get('_local_file_server_url') and st.session_state.get('_local_file_server_port'):
            base = st.session_state['_local_file_server_url']
            return base.rstrip('/') + '/' + urllib.parse.quote(filename)
    except Exception:
        pass

    # Try preferred fixed port first (changed to 3040 per user request), then fallback to an ephemeral port
    candidates = [3040]
    try:
        candidates.append(_find_free_port())
    except Exception:
        pass

    last_exc = None
    for port in candidates:
        try:
            handler = lambda *args, **kwargs: SimpleHTTPRequestHandler(*args, directory=SELF_INTRO_DIR, **kwargs)
            # Create server object in this thread to detect port binding errors
            httpd = ThreadingHTTPServer(('127.0.0.1', port), handler)
            # Start serve_forever in a background daemon thread
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            _local_server_httpd = httpd
            _local_server_thread = thread
            _local_server_port = port
            url = f'http://127.0.0.1:{port}'
            try:
                st.session_state['_local_file_server_url'] = url
                st.session_state['_local_file_server_port'] = port
            except Exception:
                pass
            return url.rstrip('/') + '/' + urllib.parse.quote(filename)
        except Exception as e:
            last_exc = e
            # try next candidate
            continue

    # If we couldn't start any server, surface an error and return empty string
    try:
        st.error(f'无法启动本地静态文件服务器：{last_exc}')
    except Exception:
        pass
    return ''


def latex_to_plaintext(latex: str) -> str:
    """Rudimentary LaTeX -> plain text converter for sending to LLMs.

    This strips common macros/environments and math to produce readable plain text.
    Not perfect, but much better than sending raw LaTeX tokens which some adapters mishandle.
    """
    if not latex:
        return ''
    # Remove LaTeX comments
    text = re.sub(r'%.*', '', latex)
    # Remove common math environments
    text = re.sub(r'\\\[.*?\\\]', ' ', text, flags=re.S)
    text = re.sub(r'\\\(.*?\\\)', ' ', text, flags=re.S)
    text = re.sub(r'\$.*?\$', ' ', text, flags=re.S)
    # Remove environments \begin{...}...\end{...}
    text = re.sub(r'\\begin\{[^}]+\}.*?\\end\{[^}]+\}', ' ', text, flags=re.S)
    # Replace commands like \command[...]{...} -> keep the braced content if present
    text = re.sub(r'\\[A-Za-z@]+\*?(?:\[[^\]]*\])?\{([^}]*)\}', lambda m: m.group(1), text)
    # Remove remaining commands like \command
    text = re.sub(r'\\[A-Za-z@]+', ' ', text)
    # Remove braces
    text = text.replace('{', ' ').replace('}', ' ')
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def normalize_llm_output(s: str) -> str:
    if s is None:
        return ''
    s = s.strip()

    # Remove code fences
    if s.startswith('```') and s.rstrip().endswith('```'):
        parts = s.splitlines()
        if parts[0].startswith('```'):
            parts = parts[1:]
        if parts and parts[-1].startswith('```'):
            parts = parts[:-1]
        s = '\n'.join(parts).strip()

    # Try to un-quote python-style string literals
    try:
        if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
            s = ast.literal_eval(s)
    except Exception:
        if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
            s = s[1:-1]

    # Extract content='...'
    m = re.search(r"content\s*=\s*(['\"])(.*)\1\s*$", s, flags=re.S)
    if m:
        s = m.group(2)

    s = s.strip()
    # Validate: must start with \documentclass and end with \end{document}
    if not s.startswith('\\documentclass') or not s.rstrip().endswith('\\end{document}'):
        return ''
    return s


def extract_personal_fields_from_text(text: str) -> dict:
    """从已提取的纯文本中尝试识别并返回用户个人字段的字典。
    返回字段可能包含: name, phone, email, address
    这是启发式的：优先识别 email 和 phone，再尝试把第一行作为姓名。
    """
    fields = {'name': None, 'phone': None, 'email': None, 'address': None}
    if not text:
        return fields
    try:
        import re
        txt = text.strip()
        lines = [l.strip() for l in txt.splitlines() if l.strip()]

        # email
        m = re.search(r'[\w\.-]+@[\w\.-]+\.[A-Za-z]{2,}', txt)
        if m:
            fields['email'] = m.group(0)

        # phone: try Chinese 11-digit or common international formats
        m = re.search(r'(?:(?:\+?86[-\s]?)?1\d{10})|(?:\+?\d[\d\-\s]{6,}\d)', txt)
        if m:
            fields['phone'] = m.group(0)

        # address: look for line containing 市 or 省 or multiple commas
        for ln in lines[:6]:
            if '市' in ln or '省' in ln or (',' in ln and len(ln) > 10):
                fields['address'] = ln
                break

        # name: prefer first non-header line that is not a known section header
        if lines:
            candidate = lines[0]
            if not re.search(r'(教育背景|工作经历|经验|联系方式|Contact|Education|Experience)', candidate, flags=re.I):
                # shortish line likely a name
                if 1 <= len(candidate) <= 60:
                    fields['name'] = candidate

    except Exception:
        pass
    return fields


def inject_personal_fields_into_latex(latex: str, fields: dict, original_name: str = None) -> str:
    """在 AI 生成的 LaTeX 源中注入/恢复识别到的个人字段。

    仅在模板中存在常见占位符或空白条目时进行替换，以避免覆盖本就存在的真实信息。
    """
    if not latex or not fields:
        return latex
    try:
        import re
        out = latex

        # Name: replace common placeholder '姓名' or 'NAME' if present
        name = fields.get('name')
        if name:
            # If latex contains literal '姓名' as visible text, replace it
            out = re.sub(r'(?<=\\textbf\{)姓名(?=\})', name, out)
            out = re.sub(r'\b姓名\b', name, out)
            out = re.sub(r'\bNAME\b', name, out)
            # also replace a centered header placeholder
            out = re.sub(r'(\\begin\{center\}\\s*\{\\Huge[^}]*\})\s*姓名', lambda m: m.group(1) + name, out)

        # Email: replace common placeholder emails
        email = fields.get('email')
        if email:
            out = re.sub(r'name@example\.com|email@example\.com|name@example\.com', email, out, flags=re.I)
            # replace lines like '邮箱: ...' with detected email if existing value looks generic
            out = re.sub(r'(邮箱\s*:\s*)([\w\.-]+@[\w\.-]+\.[A-Za-z]{2,}|name@example\.com|email@example\.com)?', lambda m: m.group(1) + email if m.group(2) in (None, '', 'name@example.com', 'email@example.com') else m.group(0), out)

        # Phone: replace common placeholder phone string
        phone = fields.get('phone')
        if phone:
            out = re.sub(r'\(123\) 456-7890|\(123\) 456\-7890', phone, out)
            out = re.sub(r'(电话\s*:\s*)([\d\+\-\s\(\)]{3,30})?', lambda m: m.group(1) + phone if m.group(2) in (None, '', '(123) 456-7890') else m.group(0), out)

        # Address
        addr = fields.get('address')
        if addr:
            out = re.sub(r'城市, 省份, 国家', addr, out)
            out = re.sub(r'(地址\s*:\s*)([^\\\\\n]*)', lambda m: m.group(1) + addr if not m.group(2) or len(m.group(2).strip()) < 5 else m.group(0), out)

        return out
    except Exception:
        return latex


def build_strict_system_user(plain_text: str, original_name: str = None, commands: str = None):
    system = (
        "你是 LaTeX 专家。你现在的任务是，将纯文本简历转换为完整可编译的 LaTeX 源文件，要求如下："
        "必须仅返回一份完整的 LaTeX 源文件（以 \\documentclass 开始，以 \\end{document} 结束）。"
        "不要输出任何解释或额外文本。"
        "若含中文请使用 UTF-8 并在导言区加入 \\usepackage[UTF8]{ctex}。"
        "不要翻译原文；保留原语言。保留已有联系人信息（姓名/电话/邮箱/地址），不要杜撰或更改这些值。"
        "如果无法生成有效 LaTeX，请返回：ERROR: cannot generate LaTeX"
    )
    user_parts = [
        "将下列纯文本生成完整可编译的 LaTeX（仅返回 LaTeX 源）。",
        "要求：不要翻译原文；保留原语言与已有联系人信息；保持教育/经历/技能等部分。",
    ]
    if original_name:
        user_parts.append(f"原始文件名：{original_name}")
    if commands:
        user_parts.append(f"额外约束：{commands}")
    user_parts.append("纯文本如下（可能含 OCR 错误）：\n\n" + plain_text)
    user = '\n\n'.join(user_parts)
    return system, user


def send_strict_deepseek(llm, plain_text: str, original_name: str = None, commands: str = None):
    system, user = build_strict_system_user(plain_text, original_name=original_name, commands=commands)
    # Ensure LLM is explicitly instructed to preserve any detected personal/contact fields
    try:
        fields = extract_personal_fields_from_text(plain_text or '')
        preserve_lines = []
        if fields.get('name'):
            preserve_lines.append(f"姓名: {fields.get('name')}")
        if fields.get('email'):
            preserve_lines.append(f"邮箱: {fields.get('email')}")
        if fields.get('phone'):
            preserve_lines.append(f"电话: {fields.get('phone')}")
        if fields.get('address'):
            preserve_lines.append(f"地址: {fields.get('address')}")
        if preserve_lines:
            # 简洁中文保留说明：列出检测到的字段，要求模型保留原值
            preserve_note = (
                "\n\n请保留下列已检测到的联系人信息，勿删除、修改或虚构：\n"
                + "\n".join(preserve_lines)
            )
            user = user + preserve_note
    except Exception:
        pass
    # Try to build LangChain message objects if available
    msgs = None
    try:
        from langchain.schema import SystemMessage, HumanMessage
        msgs = [SystemMessage(content=system), HumanMessage(content=user)]
    except Exception:
        # fallback to simple dicts
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    # Attempt direct calls that accept message lists first (more reliable than passing through the generic wrapper)
    last_exc = None
    try:
        if hasattr(llm, 'generate'):
            try:
                return llm.generate(msgs)
            except Exception as e:
                last_exc = e
        if hasattr(llm, 'chat'):
            try:
                return llm.chat(msgs)
            except Exception as e:
                last_exc = e
        if callable(llm):
            try:
                return llm(msgs)
            except Exception as e:
                last_exc = e
    except Exception as e:
        last_exc = e

    # Fallback: use the generic wrapper with plain text prompt
    try:
        return call_llm_with_fallback(llm, plain_text)
    except Exception:
        # raise the most informative exception
        if last_exc:
            raise last_exc
        raise


def send_deepseek_modify(llm, user_instruction: str, current_latex: str, last_error: str = None, commands: str = None):
    """Ask the model to modify existing LaTeX according to a short instruction.
    This keeps the instruction separate from the LaTeX content so the model does
    not accidentally insert the instruction text into the generated document.
    """
    prompt = build_deepseek_prompt(user_instruction=user_instruction, current_latex=current_latex, last_error=last_error, commands=commands)
    msgs = None
    try:
        from langchain.schema import SystemMessage, HumanMessage
        msgs = [SystemMessage(content=prompt), HumanMessage(content='请按上面要求返回修改后的 LaTeX 源')]
    except Exception:
        msgs = [{"role": "system", "content": prompt}, {"role": "user", "content": '请按上面要求返回修改后的 LaTeX 源'}]

    last_exc = None
    try:
        if hasattr(llm, 'generate'):
            try:
                return llm.generate(msgs)
            except Exception as e:
                last_exc = e
        if hasattr(llm, 'chat'):
            try:
                return llm.chat(msgs)
            except Exception as e:
                last_exc = e
        if callable(llm):
            try:
                return llm(msgs)
            except Exception as e:
                last_exc = e
    except Exception as e:
        last_exc = e

    # Fallback to calling with the plain prompt string
    try:
        return call_llm_with_fallback(llm, prompt)
    except Exception:
        if last_exc:
            raise last_exc
        raise


    def build_format_preserve_system_user(latex_source: str, original_name: str = None, commands: str = None):
        system = (
            "你是 LaTeX 格式化器。仅修复语法与格式问题，保留文本内容不变。"
            "不要替换、增加或删除任何用户内容（姓名、日期、要点、句子等）。"
            "仅返回完整 LaTeX 源（以 \\documentclass 开始，以 \\end{document} 结束）。"
            "如果无法生成有效 LaTeX，请返回：ERROR: cannot generate LaTeX"
        )
        user_parts = [
            "请格式化以下 LaTeX，仅做语法/格式修复（空格、转义、环境闭合、包建议），不要更改文本内容。",
        ]
        if original_name:
            user_parts.append(f"原始文件名：{original_name}")
        if commands:
            user_parts.append(f"额外约束：{commands}")
        user_parts.append("下面是 LaTeX 源：\n\n" + latex_source)
        user = '\n\n'.join(user_parts)
        return system, user


    def send_format_preserve(llm, latex_source: str, original_name: str = None, commands: str = None):
        system, user = build_format_preserve_system_user(latex_source, original_name=original_name, commands=commands)
        msgs = None
        try:
            from langchain.schema import SystemMessage, HumanMessage
            msgs = [SystemMessage(content=system), HumanMessage(content=user)]
        except Exception:
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]

        last_exc = None
        try:
            if hasattr(llm, 'generate'):
                try:
                    return llm.generate(msgs)
                except Exception as e:
                    last_exc = e
            if hasattr(llm, 'chat'):
                try:
                    return llm.chat(msgs)
                except Exception as e:
                    last_exc = e
            if callable(llm):
                try:
                    return llm(msgs)
                except Exception as e:
                    last_exc = e
        except Exception as e:
            last_exc = e

        # fallback to generic wrapper with the user text only
        try:
            return call_llm_with_fallback(llm, user)
        except Exception:
            if last_exc:
                raise last_exc
            raise


def save_version(content: str, original_name: str, ext: str, note: str = ''):
    records = load_history()
    ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    uid = uuid4().hex[:8]
    filename, filepath = generate_copy_name(original_name, ext)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    record = {
        'id': uid,
        'filename': filename,
        'original_name': original_name,
        'ext': ext,
        'timestamp': ts,
        'note': note,
        'path': filepath
    }
    records.insert(0, record)
    save_history(records)
    return record


def delete_version(record_id: str):
    records = load_history()
    new = [r for r in records if r['id'] != record_id]
    to_delete = [r for r in records if r['id'] == record_id]
    for r in to_delete:
        try:
            os.remove(r['path'])
        except Exception:
            pass
    save_history(new)


def delete_record_action(record_id: str = None, path: str = None, detected: bool = False):
    """Callback to delete either a recorded history entry or a detected-on-disk file.

    This is intended to be used with `st.button(..., on_click=delete_record_action, args=(...))`
    so we can perform deletion logic in a single callback and record diagnostics.
    """
    logpath = os.path.join(SELF_INTRO_DIR, 'delete_attempt.log')
    try:
        result_key = f'_last_delete_result_{record_id}'
        error_key = f'_last_delete_error_{record_id}'
        # clear previous per-record keys
        st.session_state.pop(result_key, None)
        st.session_state.pop(error_key, None)
        if detected:
            # delete file directly
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                    st.session_state[result_key] = f'deleted_file:{path}'
                    try:
                        with open(logpath, 'a', encoding='utf-8') as _log:
                            _log.write(f"{datetime.utcnow().isoformat()} - DELETED_FILE - {path}\n")
                    except Exception:
                        pass
                except Exception as e:
                    st.session_state[error_key] = str(e)
                    try:
                        with open(logpath, 'a', encoding='utf-8') as _log:
                            _log.write(f"{datetime.utcnow().isoformat()} - ERROR_REMOVE - {path} - {repr(e)}\n")
                    except Exception:
                        pass
            else:
                st.session_state[error_key] = 'file_not_found'
                try:
                    with open(logpath, 'a', encoding='utf-8') as _log:
                        _log.write(f"{datetime.utcnow().isoformat()} - NOT_FOUND - {path}\n")
                except Exception:
                    pass
        else:
            # recorded entry: use existing delete_version to remove history and file
            try:
                delete_version(record_id)
                st.session_state[result_key] = f'deleted_record:{record_id}'
                try:
                    with open(logpath, 'a', encoding='utf-8') as _log:
                        _log.write(f"{datetime.utcnow().isoformat()} - DELETED_RECORD - {record_id}\n")
                except Exception:
                    pass
            except Exception as e:
                st.session_state[error_key] = str(e)
                try:
                    with open(logpath, 'a', encoding='utf-8') as _log:
                        _log.write(f"{datetime.utcnow().isoformat()} - ERROR_DELETE_RECORD - {record_id} - {repr(e)}\n")
                except Exception:
                    pass
    except Exception as e:
        # last-resort logging
        try:
            with open(logpath, 'a', encoding='utf-8') as _log:
                _log.write(f"{datetime.utcnow().isoformat()} - UNCAUGHT - {record_id} - {path} - {repr(e)}\n")
        except Exception:
            pass
        st.session_state['_last_delete_error'] = str(e)
    # trigger a UI refresh
    try:
        perform_rerun()
    except Exception:
        st.session_state['_refresh_needed'] = not st.session_state.get('_refresh_needed', False)


# UI
st.set_page_config(page_title='Profile', layout='wide')
# Shrink side paddings to use more horizontal space
st.markdown(
    """
    <style>
    .block-container {padding-left: 1rem; padding-right: 1rem;}
    </style>
    """,
    unsafe_allow_html=True,
)
if language == '中文':
    st.title('个人资料与简历')
    upload_label = '上传简历 (支持 pdf, docx)'
    convert_btn = '将 PDF 转为 LaTeX'
    polish_btn = '优化 LaTeX (自动格式化)'
    ai_polish_cb = '使用 AI 润色 LaTeX (可选，需要 DeepSeek 配置)'
    save_btn = '保存当前版本'
    view_history = '历史记录'
    kb_placeholder = '个人知识库（占位）'
    note_placeholder = '保存说明（可选）'
else:
    st.title('Profile & Resume')
    upload_label = 'Upload resume (pdf, docx)'
    convert_btn = 'Convert PDF to LaTeX'
    polish_btn = 'Auto-format LaTeX'
    ai_polish_cb = 'Polish LaTeX with AI (optional)'
    save_btn = 'Save current version'
    view_history = 'History'
    kb_placeholder = 'Personal Knowledge Base (placeholder)'
    note_placeholder = 'Save note (optional)'

# Welcome animation (reuse shared asset from images/welcome.json)
welcome_path = os.path.join(BASE_DIR, 'images', 'welcome.json')
welcome_anim = load_lottiefile(welcome_path)
if welcome_anim:
    st_lottie(welcome_anim, speed=1, reverse=False, loop=True, quality='high', height=300)
else:
    st.info('欢迎动画资源未找到，如需动画请确保 images/welcome.json 存在。')

uploaded = st.file_uploader(upload_label, type=['pdf', 'docx'])

# If a PDF path is present in session state, offer a server-side local-open button.
pdf_to_open = st.session_state.get('_pdf_open_path') or st.session_state.get('_profile_last_compiled_pdf')
if pdf_to_open:
    try:
        if pdf_to_open and os.path.exists(pdf_to_open):
            name = os.path.basename(pdf_to_open)
            if st.button(f'在本地打开：{name}', key='open_local_top'):
                try:
                    open_pdf_locally(pdf_to_open)
                    st.success(f'已在本地打开：{name}')
                except Exception as e:
                    try:
                        st.error(f'无法在本地打开文件：{e}')
                    except Exception:
                        pass
            st.info('使用服务器端本地打开（在同一台机器上运行 Streamlit 时有效）。')
        else:
            st.info('无可用的本地 PDF 文件以打开。')
    except Exception:
        pass

# Note: debug-only file list UI removed. The history panel provides open/download/preview controls.

latex_content = None
orig_name = None
is_pdf = False

if uploaded is not None:
    orig_name = uploaded.name
    ext = os.path.splitext(orig_name)[1].lower()
    if ext == '.pdf':
        is_pdf = True
        st.info('PDF 已上传。你可以将 PDF 转为 LaTeX 并编辑。')
        # Option: allow user to always force OCR for PDFs (helpful for scanned/Chinese PDFs)
        auto_ocr_default = False
        try:
            auto_ocr_default = st.session_state.get('_profile_auto_ocr', False)
        except Exception:
            auto_ocr_default = False
        auto_ocr = st.checkbox('默认对 PDF 使用 OCR （针对扫描版或中文 PDF 更稳妥）', value=auto_ocr_default, key='__profile_auto_ocr')
        # persist choice
        st.session_state['_profile_auto_ocr'] = auto_ocr

        col1, col2 = st.columns([1,1])
        with col1:
            if st.button(convert_btn):
                try:
                    with st.spinner('Converting PDF...'):
                        uploaded.seek(0)
                        text = pdf_to_text(uploaded, force_ocr=auto_ocr)
                        # 保存提取的原始文本，供 AI 重生成使用
                        st.session_state['_profile_extracted_text'] = text
                        latex_content = create_latex_from_text(text, title=orig_name)
                        st.session_state['_profile_latex'] = latex_content
                except Exception as e:
                    st.error(f'PDF 转换失败：{e}')
        with col2:
            if PDF2IMAGE_AVAILABLE and PYTESSERACT_AVAILABLE:
                if st.button('强制 OCR (可能更好地恢复中文)'):
                    try:
                        with st.spinner('Running OCR...'):
                            uploaded.seek(0)
                            text = pdf_to_text(uploaded, force_ocr=True)
                            latex_content = create_latex_from_text(text, title=orig_name)
                            st.session_state['_profile_latex'] = latex_content
                    except Exception as e:
                        st.error(f'OCR 失败：{e}')
            else:
                st.warning('未检测到 OCR 支持 (需要安装 poppler + tesseract)。若出现中文乱码或内容缺失，请按文档安装依赖后重试。')
                if st.button('查看安装说明'):
                    st.markdown('''
                    **Windows 安装参考**:
                    - 安装 Poppler: https://blog.alivate.com.au/poppler-windows/ ，并将 `bin` 加入 PATH
                    - 安装 Tesseract: https://github.com/UB-Mannheim/tesseract/wiki ，并将安装目录加入 PATH；安装中文语言包 `chi_sim`。
                    - 安装 python 包: `pip install pdf2image pytesseract pillow`
                    ''')
    elif ext == '.docx':
        if not DOCX_AVAILABLE:
            st.error('python-docx 未安装，无法解析 docx。请安装依赖后重试。')
        else:
            st.info('DOCX 已上传。将提取文本以供查看与保存。')
            try:
                # Need to reset file pointer
                uploaded.seek(0)
                text = docx_to_text(uploaded)
                st.session_state['_profile_docx_text'] = text
            except Exception as e:
                st.error(f'解析 docx 出错: {e}')

# Show editor for LaTeX or docx text
if st.session_state.get('_profile_latex') or st.session_state.get('_editor_open'):
    # anchor for scrolling when user clicks Edit in history
    st.markdown("<div id='profile-latex-editor'></div>", unsafe_allow_html=True)
    st.subheader('LaTeX Editor')
    # Maintain a swappable editor key to force widget refresh when applying AI results
    if '_profile_editor_key' not in st.session_state:
        st.session_state['_profile_editor_key'] = 'profile_latex_editor'
    editor_key = st.session_state.get('_profile_editor_key', 'profile_latex_editor')
    # Ensure editor content follows the active edit file on disk (e.g., profile_editing.tex)
    try:
        edit_path = st.session_state.get('_profile_current_edit_path')
        if not st.session_state.get('_pending_editor_value') and edit_path and os.path.exists(edit_path):
            with open(edit_path, 'r', encoding='utf-8') as _f:
                disk_content = _f.read()
            if disk_content:
                st.session_state['_profile_latex'] = disk_content
                st.session_state['_pending_editor_value'] = disk_content
                st.session_state['_force_editor_reload'] = True
    except Exception:
        pass
    # 若上一轮操作要求刷新编辑器内容，或有待应用的新内容，优先消费 pending 值
    pending = st.session_state.get('_pending_editor_value')
    if pending is not None:
        st.session_state['_profile_latex'] = pending
        st.session_state.pop(editor_key, None)
        st.session_state.pop('_pending_editor_value', None)
        st.session_state.pop('_force_editor_reload', None)
        initial_editor_value = pending
    else:
        if st.session_state.get('_force_editor_reload'):
            st.session_state.pop(editor_key, None)
            st.session_state.pop('_force_editor_reload', None)
        # 优先使用会话中显式的编辑器值（`profile_latex_editor`），否则回退到主 LaTeX 内容
        initial_editor_value = st.session_state.get(editor_key, st.session_state.get('_profile_latex', ''))
    col_editor, col_chat = st.columns([1, 1], gap="medium")
    with col_editor:
        editor = st.text_area('LaTeX', value=initial_editor_value, height=1400, key=editor_key)

    with col_chat:
        st.markdown('**Qwen Copilot**')
        st.caption('在旁边与 Qwen 对话式修改 LaTeX，返回结果会同步到 Editor。')
        st.markdown(
            """
            <style>
            /* 聊天区域：固定高度 1000px，内部滚动，避免整体变长 */
            .profile-qwen-chat {height: 800px; overflow-y: auto; padding: 0.35rem; border: 1px solid #d9d9d9; border-radius: 8px; background: rgba(255,255,255,0); box-shadow: none;}
            .qwen-bubble {display: flex; gap: 8px; padding: 10px 12px; margin-bottom: 10px; border-radius: 10px; border: 1px solid #e5e5e5; background: rgba(255,255,255,0.04); max-height: 260px; overflow-y: auto;}
            .qwen-bubble.user {border-color: #f87171;}
            .qwen-bubble.assistant {border-color: #60a5fa;}
            .qwen-bubble-icon {flex: 0 0 20px; font-size: 18px; line-height: 1.2;}
            .qwen-bubble-body {flex: 1 1 auto; font-size: clamp(13px, 1.6vw, 16px); line-height: 1.6; word-break: break-word;}
            </style>
            """,
            unsafe_allow_html=True,
        )
        chat_history = st.session_state.setdefault('_profile_qwen_chat', [])
        visible_history = chat_history[-20:]
        if visible_history:
            bubbles = []
            for msg in visible_history:
                role = 'user' if msg.get('role') == 'user' else 'assistant'
                icon = '🧑' if role == 'user' else '🤖'
                content_html = html.escape(msg.get('content', '') or '').replace('\n', '<br>')
                bubbles.append(f"<div class='qwen-bubble {role}'><div class='qwen-bubble-icon'>{icon}</div><div class='qwen-bubble-body'>{content_html}</div></div>")
            st.markdown(f"<div class='profile-qwen-chat'>{''.join(bubbles)}</div>", unsafe_allow_html=True)
        col_clear, _ = st.columns([1, 1])
        with col_clear:
            if st.button('清空对话', key='clear_profile_qwen_chat'):
                st.session_state['_profile_qwen_chat'] = []
                st.session_state['_editor_status_msg'] = '聊天记录已清空。'
                st.session_state['_editor_status_level'] = 'info'
                st.session_state['_editor_status_source'] = 'chat'
                perform_rerun()
        with st.form('profile_qwen_chat_form', clear_on_submit=True):
            user_prompt = st.text_area('告诉 Qwen 你想改什么', height=120)
            include_log_default = bool(st.session_state.get('_profile_last_compile_log'))
            include_log = st.checkbox('附带最近编译日志', value=include_log_default)
            chat_submit = st.form_submit_button('发送到 Qwen')
        if chat_submit:
            current_latex_for_chat = st.session_state.get('_profile_latex', editor)
            prompt_text = (user_prompt or '').strip()
            if not prompt_text:
                st.warning('请输入修改指令再发送。')
            elif not current_latex_for_chat:
                st.warning('当前没有可供修改的 LaTeX 内容。')
            else:
                chat_history = st.session_state.setdefault('_profile_qwen_chat', [])
                chat_history.append({'role': 'user', 'content': prompt_text})
                st.session_state['_profile_qwen_chat'] = chat_history[-30:]
                compile_log = st.session_state.get('_profile_last_compile_log') if include_log else None
                try:
                    llm = get_llm(temperature=0.2)
                    with st.spinner('Qwen 正在根据指令修改 LaTeX...'):
                        resp = send_deepseek_modify(
                            llm,
                            user_instruction=prompt_text,
                            current_latex=current_latex_for_chat,
                            last_error=compile_log,
                            commands='仅返回完整 LaTeX 源，不要 Markdown 代码块或解释。',
                        )
                    raw_out = extract_text_from_llm_response(resp)
                    assistant_text = (raw_out or '').strip() or '(Qwen 未返回内容)'
                    st.session_state['_profile_qwen_last_raw'] = assistant_text
                    chat_history = st.session_state.setdefault('_profile_qwen_chat', [])
                    chat_history.append({'role': 'assistant', 'content': assistant_text})
                    st.session_state['_profile_qwen_chat'] = chat_history[-30:]
                    norm = normalize_llm_output(raw_out or '')
                    st.session_state['_profile_qwen_last_norm'] = norm
                    # Do not auto-apply or save; wait for user to click the apply button
                    if norm:
                        st.session_state['_editor_status_msg'] = 'Qwen 已返回结果，请检查无误后，点击“将最新回复写入 Editor”以应用。'
                        st.session_state['_editor_status_level'] = 'info'
                        st.session_state['_editor_status_source'] = 'chat'
                    else:
                        st.session_state['_editor_status_msg'] = 'Qwen 返回的内容未能解析为完整 LaTeX，请检查后再手动应用。'
                        st.session_state['_editor_status_level'] = 'warning'
                        st.session_state['_editor_status_source'] = 'chat'
                    perform_rerun()
                except Exception as e:
                    err_msg = f'调用 Qwen 失败：{e}'
                    chat_history = st.session_state.setdefault('_profile_qwen_chat', [])
                    chat_history.append({'role': 'assistant', 'content': err_msg})
                    st.session_state['_profile_qwen_chat'] = chat_history[-30:]
                    st.session_state['_editor_status_msg'] = err_msg
                    st.session_state['_editor_status_level'] = 'error'
                    st.session_state['_editor_status_source'] = 'chat'
                    st.error(err_msg)
        if st.button('将最新回复写入 Editor', key='apply_qwen_reply'):
            latest_norm = st.session_state.get('_profile_qwen_last_norm')
            latest_raw = st.session_state.get('_profile_qwen_last_raw')
            to_apply = latest_norm or latest_raw
            if not to_apply:
                st.warning('暂无可写入的 Qwen 回复。')
            else:
                st.session_state['_profile_latex'] = to_apply
                st.session_state['_pending_editor_value'] = to_apply
                prev_key = st.session_state.get('_profile_editor_key', 'profile_latex_editor')
                st.session_state.pop(prev_key, None)
                # force a new editor widget key so Streamlit rebuilds with the new value
                st.session_state['_profile_editor_key'] = f"profile_latex_editor_{uuid4().hex[:8]}"
                st.session_state['_profile_last_autosaved_latex'] = to_apply
                st.session_state['_force_editor_reload'] = True
                st.session_state['_editor_open'] = True
                st.session_state['_scroll_to_latex'] = True
                st.session_state['_editor_status_msg'] = '已将最新 Qwen 回复写入 Editor。'
                st.session_state['_editor_status_level'] = 'success'
                st.session_state['_editor_status_source'] = 'chat'
                # Immediately write to the active edit file (same resolution as autosave logic)
                autosave_path = st.session_state.get('_profile_current_edit_path')
                if not autosave_path:
                    hid = st.session_state.get('_profile_current_history_id')
                    if hid:
                        try:
                            recs = load_history()
                            for rr in recs:
                                if rr.get('id') == hid and rr.get('path'):
                                    autosave_path = rr.get('path')
                                    break
                        except Exception:
                            autosave_path = None
                if not autosave_path:
                    autosave_path = os.path.join(SELF_INTRO_DIR, 'profile_editing.tex')
                try:
                    with open(autosave_path, 'w', encoding='utf-8') as _f:
                        _f.write(to_apply)
                    st.session_state['_profile_current_edit_path'] = autosave_path
                    st.session_state['_profile_last_autosaved_latex'] = to_apply
                except Exception as e:
                    try:
                        st.warning(f'写入文件失败：{e}')
                    except Exception:
                        pass
                perform_rerun()
        # Show chat-related status just below the apply button
        if st.session_state.get('_editor_status_msg') and st.session_state.get('_editor_status_source') == 'chat':
            try:
                level = st.session_state.get('_editor_status_level', 'info')
                msg = st.session_state.get('_editor_status_msg')
                if level == 'success':
                    st.success(msg)
                elif level == 'warning':
                    st.warning(msg)
                elif level == 'error':
                    st.error(msg)
                else:
                    st.info(msg)
            except Exception:
                pass
    temp_path = os.path.join(SELF_INTRO_DIR, 'profile_editing.tex')
    # 自动保存：当编辑器内容在一次 rerun 后发生变化（例如按下 Ctrl+Enter 导致 rerun）
    # 将当前编辑内容写入磁盘文件以保证 DeepSeek 使用最新内容。
    try:
        # 初始化上次自动保存内容，避免首次渲染时立即写入
        if '_profile_last_autosaved_latex' not in st.session_state:
            st.session_state['_profile_last_autosaved_latex'] = st.session_state.get('_profile_latex', '')
        current_editor = st.session_state.get(editor_key, '')
        last_autosaved = st.session_state.get('_profile_last_autosaved_latex', '')
        # 仅在内容变更时执行自动保存（这通常发生在用户编辑并按 Ctrl+Enter 后触发 rerun）
        if current_editor is not None and current_editor != last_autosaved:
            # Prefer writing back to the original history file if user opened a historical record for editing
            autosave_path = st.session_state.get('_profile_current_edit_path')
            # If not set, but we have a history id for the opened record, try to resolve its path
            if not autosave_path:
                hid = st.session_state.get('_profile_current_history_id')
                if hid:
                    try:
                        recs = load_history()
                        for rr in recs:
                            if rr.get('id') == hid and rr.get('path'):
                                autosave_path = rr.get('path')
                                break
                    except Exception:
                        autosave_path = None
            # Fall back to editing-specific temp file if no target path found
            if not autosave_path:
                autosave_path = os.path.join(SELF_INTRO_DIR, 'profile_editing.tex')
            try:
                with open(autosave_path, 'w', encoding='utf-8') as _f:
                    _f.write(current_editor)
                st.session_state['_profile_last_autosaved_latex'] = current_editor
                st.session_state['_profile_current_edit_path'] = autosave_path
                # 更新主 LaTeX 内容以确保后续逻辑（如发送给 DeepSeek）使用最新文本
                st.session_state['_profile_latex'] = current_editor
                try:
                    st.info(f'已自动保存编辑到: {os.path.basename(autosave_path)}')
                except Exception:
                    pass
            except Exception as e:
                try:
                    st.error(f'自动保存失败：{e}')
                except Exception:
                    pass
    except Exception:
        pass
    # Manual compile with xelatex to capture concrete errors
    if st.button('Compile LaTeX (xelatex)'):
        try:
            current = st.session_state.get('_profile_latex', editor)
            ok, clog, pdf_path = compile_latex(current, force_xelatex=True)
            st.session_state['_profile_last_compile_log'] = clog
            st.session_state['_profile_last_compile_ok'] = ok
            if ok and pdf_path and os.path.exists(pdf_path):
                try:
                    base_name = orig_name or 'editor_compile'
                    out_name, dest = generate_copy_name(base_name, 'pdf')
                    shutil.copyfile(pdf_path, dest)
                    st.session_state['_profile_last_compiled_pdf'] = dest
                    st.success(f'编译成功，已生成：{out_name}')
                except Exception as e:
                    st.warning(f'编译成功但保存 PDF 失败：{e}')
            else:
                st.error('编译失败，已记录日志。')
                try:
                    st.text_area('编译日志', value=clog or '', height=200, key='editor_compile_log')
                except Exception:
                    pass
        except Exception as e:
            st.error(f'编译出错：{e}')

    # AI fix using last compile log for better accuracy
    if st.button('AI 修复（携带编译日志）'):
        try:
            current = st.session_state.get('_profile_latex', editor)
            compile_log = st.session_state.get('_profile_last_compile_log') or ''
            if not compile_log:
                st.warning('请先点击编译以生成编译日志，再尝试 AI 修复。')
            else:
                llm = get_llm(temperature=0.2)
                resp = send_deepseek_modify(
                    llm,
                    user_instruction='修复编译错误，保证可以通过 xelatex 编译，保持内容含义不变。',
                    current_latex=current,
                    last_error=compile_log[:4000],
                    commands=None,
                )
                raw_out = extract_text_from_llm_response(resp)
                debug_lines = [
                    f"TIME: {datetime.utcnow().isoformat()}",
                    f"ORIGINAL_NAME: {orig_name}",
                    "PROMPT_TYPE: compile_fix",
                    "RAW_RESPONSE_REPR:\n" + repr(resp),
                    "EXTRACTED_TEXT:\n" + (raw_out or ''),
                ]
                if raw_out is None:
                    st.error('模型未返回内容')
                    debug_lines.append('ERROR: no extracted text')
                else:
                    txt = raw_out.strip()
                    if txt == '1':
                        st.session_state['_editor_status_msg'] = '模型认为无需修改，但请依据编译日志手动检查。'
                        st.session_state['_editor_status_level'] = 'warning'
                        st.warning('模型返回无需修改，请根据编译日志手动检查。')
                        debug_lines.append('RESULT: Returned 1')
                    else:
                        norm = normalize_llm_output(raw_out)
                        debug_lines.append('NORMALIZED_LEN: ' + str(len(norm or '')))
                        if norm:
                            st.session_state['_profile_latex'] = norm
                            st.session_state['_pending_editor_value'] = norm
                            st.session_state['_force_editor_reload'] = True
                            st.session_state['_editor_open'] = True
                            st.session_state['_scroll_to_latex'] = True
                            st.session_state['_editor_status_msg'] = '已根据编译日志修复并更新编辑器。'
                            st.session_state['_editor_status_level'] = 'success'
                            # autosave to temp file for consistency
                            try:
                                temp_edit_path = os.path.join(SELF_INTRO_DIR, 'profile_editing.tex')
                                with open(temp_edit_path, 'w', encoding='utf-8') as _f:
                                    _f.write(norm)
                                st.session_state['_profile_current_edit_path'] = temp_edit_path
                                st.session_state['_profile_last_autosaved_latex'] = norm
                            except Exception:
                                pass
                            try:
                                st.success('已根据编译日志修复，并刷新编辑器。')
                            except Exception:
                                pass
                            try:
                                logpath = os.path.join(SELF_INTRO_DIR, 'llm_debug.log')
                                with open(logpath, 'a', encoding='utf-8') as _log:
                                    _log.write('\n==== COMPILE-FIX ====' + '\n')
                                    _log.write('\n'.join(debug_lines) + '\n')
                            except Exception:
                                pass
                            perform_rerun()
                        else:
                            dbg = format_llm_debug(resp)
                            st.error('模型返回内容无法解析为完整 LaTeX（未替换编辑器）。已记录调试信息。')
                            try:
                                st.text_area('LLM Raw Response', value=raw_out, height=200, key='compilefix_raw')
                                st.text_area('LLM Debug Info', value=dbg, height=200, key='compilefix_dbg')
                            except Exception:
                                pass
                            debug_lines.append('NORMALIZE_FAILED')
                            debug_lines.append('FORMAT_DEBUG:\n' + dbg)
                # always persist debug info
                try:
                    logpath = os.path.join(SELF_INTRO_DIR, 'llm_debug.log')
                    with open(logpath, 'a', encoding='utf-8') as _log:
                        _log.write('\n'.join(debug_lines) + '\n')
                except Exception:
                    pass
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            st.error(f'AI 修复失败：{e}')
            try:
                st.text_area('Compile-fix exception traceback', value=tb, height=300, key='compilefix_exc_tb')
            except Exception:
                pass
    # show last autofix/status message if any, with stored level (placed below the Auto-fix button)
    # skip chat-sourced status which is shown in the chat panel
    if st.session_state.get('_editor_status_msg') and st.session_state.get('_editor_status_source') != 'chat':
        try:
            level = st.session_state.get('_editor_status_level', 'info')
            msg = st.session_state.get('_editor_status_msg')
            if level == 'success':
                st.success(msg)
            elif level == 'warning':
                st.warning(msg)
            elif level == 'error':
                st.error(msg)
            else:
                st.info(msg)
        except Exception:
            pass

    # If requested, scroll the browser to the editor anchor and clear the flag
    # end of AI buttons replacement

    # Save directly back to the active file (or the original file if currently editing temp)
    current_edit_path = st.session_state.get('_profile_current_edit_path')
    original_edit_path = st.session_state.get('_profile_original_edit_path')
    target_label = None
    target_path = None
    if current_edit_path:
        if original_edit_path and os.path.abspath(current_edit_path) == os.path.abspath(temp_path):
            target_label = '保存到原始文件（覆盖）'
            target_path = original_edit_path
        else:
            target_label = '保存到当前文件（覆盖）'
            target_path = current_edit_path

    if target_path and st.button(target_label):
        try:
            content = st.session_state.get('_profile_latex', editor)
            with open(target_path, 'w', encoding='utf-8') as _f:
                _f.write(content)
            st.session_state['_profile_current_edit_path'] = target_path
            st.session_state['_profile_latex'] = content
            # 标记下次渲染刷新编辑器内容
            st.session_state['_pending_editor_value'] = content
            st.session_state['_force_editor_reload'] = True
            try:
                st.success(f'已保存到：{os.path.basename(target_path)}')
            except Exception:
                pass
            perform_rerun()
        except Exception as e:
            st.error(f'保存到文件失败：{e}')

    # Rename current edit file
    if target_path:
        rename_default = os.path.basename(target_path)
        base_default, suffix_default = os.path.splitext(rename_default)
        cols_ren_cur = st.columns([1.6, 0.4])
        with cols_ren_cur[0]:
            new_base_cur = st.text_input('重命名当前文件（不含后缀）', value=base_default, key='rename_current_file')
        with cols_ren_cur[1]:
            st.markdown(f"<div style='padding-top:30px;font-weight:600'>{suffix_default}</div>", unsafe_allow_html=True)
        if st.button('Rename current file', key='rename_current_file_btn'):
            try:
                base = (new_base_cur or '').strip()
                ext = suffix_default or os.path.splitext(target_path)[1]
                illegal_chars = set('<>:"/\\|?*')
                if any(ch in illegal_chars for ch in base):
                    st.error('文件名包含非法字符：\\ / : * ? " < > |')
                    raise RuntimeError('illegal_chars')
                safe_base = ensure_filename_safe(base) or 'renamed'
                target_name = safe_base + ext
                new_path = os.path.join(os.path.dirname(target_path), target_name)
                if os.path.abspath(new_path) != os.path.abspath(target_path) and os.path.exists(new_path):
                    st.error('目标文件已存在，请换一个文件名。')
                else:
                    os.rename(target_path, new_path)
                    # Update session state paths
                    st.session_state['_profile_current_edit_path'] = new_path
                    st.session_state['_profile_last_autosaved_latex'] = st.session_state.get('_profile_latex', editor)
                    # Update history record if present
                    try:
                        recs = load_history()
                        updated = False
                        for rr in recs:
                            if rr.get('path') and os.path.abspath(rr.get('path')) == os.path.abspath(target_path):
                                rr['filename'] = target_name
                                rr['path'] = new_path
                                updated = True
                                break
                        if updated:
                            save_history(recs)
                    except Exception:
                        pass
                    st.success(f'已重命名当前文件为：{target_name}')
                    perform_rerun()
            except Exception as e:
                st.error(f'重命名失败：{e}')

    # Explicit manual reload to sync editor with the current edit file
    reload_path = st.session_state.get('_profile_current_edit_path') or target_path
    if reload_path and os.path.exists(reload_path):
        if st.button('从文件刷新编辑器内容', key='reload_editor_from_file'):
            try:
                with open(reload_path, 'r', encoding='utf-8') as _f:
                    refreshed = _f.read()
                st.session_state['_profile_latex'] = refreshed
                st.session_state['_pending_editor_value'] = refreshed
                st.session_state['_force_editor_reload'] = True
                st.session_state['_editor_open'] = True
                st.session_state['_scroll_to_latex'] = True
                st.session_state['_editor_status_msg'] = f'已从文件刷新编辑器：{os.path.basename(reload_path)}'
                st.session_state['_editor_status_level'] = 'success'
                perform_rerun()
            except Exception as e:
                st.error(f'刷新失败：{e}')

    note = st.text_input(note_placeholder)
    if st.button(save_btn):
        # If a compiled PDF exists from this session, prefer saving/previewing that PDF
        pdfpath = st.session_state.get('_profile_last_compiled_pdf')
        if pdfpath and os.path.exists(pdfpath):
            # add history record for the pdf if not present
            records = load_history()
            filename = os.path.basename(pdfpath)
            # avoid duplicating entries by path
            exists = any(r.get('path') == pdfpath for r in records)
            if not exists:
                ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
                uid = uuid4().hex[:8]
                record = {'id': uid, 'filename': filename, 'original_name': orig_name or 'compiled', 'ext': 'pdf', 'timestamp': ts, 'note': note or '', 'path': pdfpath}
                records.insert(0, record)
                save_history(records)
            st.success(f"已保存 PDF：{filename}")
            # preview inline
            try:
                show_pdf_inline(pdfpath, height=800)
            except Exception:
                pass
            # Offer to open saved PDF locally
            try:
                if st.button('在本地打开 已保存的 PDF'):
                    try:
                        open_pdf_locally(pdfpath)
                    except Exception as e:
                        try:
                            st.error(f'无法在本地打开：{e}')
                        except Exception:
                            pass
                try:
                    if st.button('以图片方式预览 已保存的 PDF'):
                        try:
                            preview_pdf_as_images(pdfpath)
                        except Exception as e:
                            st.error(f'预览失败：{e}')
                except Exception:
                    pass
            except Exception:
                pass
            perform_rerun()
        else:
            content = st.session_state.get('_profile_latex', editor)
            record = save_version(content, orig_name or 'converted', 'tex', note)
            st.success(f"已保存：{record['filename']}")
            perform_rerun()

    # If we are currently editing the temp file `profile_editing.tex` and we previously recorded
    # an original file path, offer a button to apply the temp edits back to the original file.
    try:
        cur_edit = st.session_state.get('_profile_current_edit_path')
        orig_path = st.session_state.get('_profile_original_edit_path')
    except Exception:
        cur_edit = None
        orig_path = None

    # 已移除临时编辑相关的额外保存/回写按钮，避免与主保存操作重复
        


if '_profile_docx_text' in st.session_state:
    st.subheader('DOCX Editor')
    mode = 'plain'
    if MAMMOTH_AVAILABLE:
        mode = st.radio('编辑模式', ('Plain text', 'HTML (editable)'), index=0)
    else:
        st.info('HTML 编辑需要 mammoth 库，可选升级来获得更好体验。')
    if mode == 'Plain text':
        txt = st.text_area('Text', value=st.session_state.get('_profile_docx_text', ''), height=400, key='profile_docx_text')
        note = st.text_input(note_placeholder + ' (DOCX)')
        if st.button(save_btn + ' (DOCX)'):
            content = st.session_state.get('_profile_docx_text', txt)
            # Save as plain text and also offer to convert back to docx
            record = save_version(content, orig_name or 'docx_upload', 'txt', note)
            st.success(f"已保存：{record['filename']}")
            perform_rerun()
        if DOCX_AVAILABLE and st.button('Save as .docx'):
            try:
                rec = save_text_to_docx(st.session_state.get('_profile_docx_text', txt), orig_name or 'docx_upload')
                st.success(f"已保存 DOCX：{rec['filename']}")
                perform_rerun()
            except Exception as e:
                st.error(f"保存为 docx 失败：{e}")
    else:
        # HTML mode
        uploaded_html = st.session_state.get('_profile_docx_html') if st.session_state.get('_profile_docx_html') else None
        if not uploaded_html:
            # convert using mammoth
            try:
                uploaded.seek(0)
                html = docx_to_html(uploaded)
            except Exception:
                html = ''
            st.session_state['_profile_docx_html'] = html
        html_editor = st.text_area('HTML', value=st.session_state.get('_profile_docx_html', ''), height=400, key='profile_docx_html')
        note = st.text_input(note_placeholder + ' (DOCX-HTML)')
        if st.button(save_btn + ' (HTML)'):
            content = st.session_state.get('_profile_docx_html', html_editor)
            fname, outpath = generate_copy_name(orig_name or 'docx_upload', 'html')
            with open(outpath, 'w', encoding='utf-8') as f:
                f.write(content)
            records = load_history()
            ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
            uid = uuid4().hex[:8]
            record = {'id': uid, 'filename': fname, 'original_name': orig_name or 'docx_upload', 'ext': 'html', 'timestamp': ts, 'note': note or '', 'path': outpath}
            records.insert(0, record)
            save_history(records)
            st.success(f"已保存 HTML：{fname}")
            perform_rerun()


# Debug UI removed; minimal runtime logging retained (open_attempt.log)

st.markdown('---')
# History panel
st.subheader(view_history)
pdf_edit_status = st.session_state.get('_profile_pdf_edit_status')
pdf_edit_status_detail = st.session_state.get('_profile_pdf_edit_status_detail')
if pdf_edit_status == 'processing':
    st.info(pdf_edit_status_detail or '正在将 PDF 交给 qwen 处理，请稍候...')
elif pdf_edit_status == 'success':
    st.success(pdf_edit_status_detail or 'PDF 转换完成，已加载到编辑器，请在 Editor 里查看。')
elif pdf_edit_status == 'error':
    st.error(pdf_edit_status_detail or 'PDF 转换失败，请重试。')
per_record_pdf_status = st.session_state.setdefault('_profile_pdf_edit_record_status', {})
records = load_history()
# Detect any PDF files saved in SELF_INTRO_DIR that are not present in history.json
detected_pdfs = []
try:
    for fn in os.listdir(SELF_INTRO_DIR):
        if fn.lower().endswith('.pdf'):
            fpath = os.path.join(SELF_INTRO_DIR, fn)
            # skip if already in records by exact path
            if not any(r.get('path') == fpath for r in records):
                try:
                    mtime = os.path.getmtime(fpath)
                    ts = datetime.utcfromtimestamp(mtime).strftime('%Y%m%dT%H%M%SZ')
                except Exception:
                    ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
                # 为检测到的 PDF 生成稳定 ID（基于路径哈希），避免每次刷新 ID 变化导致状态丢失
                stable_id = 'det_' + hashlib.md5(fpath.encode('utf-8')).hexdigest()[:10]
                detected_pdfs.append({'id': stable_id, 'filename': fn, 'original_name': fn, 'ext': 'pdf', 'timestamp': ts, 'note': 'detected in folder', 'path': fpath, 'detected': True})
except Exception:
    detected_pdfs = []

# Combine recorded entries (from history.json) with detected-but-unrecorded PDFs for display
display_records = records + detected_pdfs

if not display_records:
    st.info('No saved versions yet.')
else:
    def render_history_record(r):
        with st.expander(f"{r['filename']}  — {r['timestamp']}"):
            st.write(f"**Original:** {r['original_name']}")
            st.write(f"**Note:** {r.get('note','')}")
            data = ''
            data_bytes = None
            try:
                if r.get('ext') == 'pdf' and os.path.exists(r.get('path','')):
                    try:
                        with open(r['path'], 'rb') as _fb:
                            data_bytes = _fb.read()
                    except Exception:
                        data_bytes = None
                    st.info('This is a PDF file. Use the buttons below to download, open, or edit.')
                else:
                    try:
                        with open(r['path'], 'r', encoding='utf-8') as f:
                            data = f.read()
                    except Exception:
                        data = ''
                    st.code(data[:2000], language='latex')
            except Exception:
                data = ''
                data_bytes = None

            col1, col2, col3, col4, col5, col6 = st.columns([1,1,1,1,1,1.2])
            with col1:
                try:
                    if r.get('ext') == 'pdf' and data_bytes is not None:
                        st.download_button('Download', data_bytes, file_name=r['filename'])
                    else:
                        st.download_button('Download', data, file_name=r['filename'])
                except Exception:
                    st.warning('无法生成下载按钮')

            try:
                filesize = os.path.getsize(r['path']) if os.path.exists(r.get('path','')) else 0
            except Exception:
                filesize = 0

            with col2:
                if r.get('ext') == 'pdf' and os.path.exists(r.get('path','')):
                    try:
                        st.button('在本地打开', key=f"open_{r['id']}", on_click=open_pdf_from_history, args=(r.get('path'), r.get('filename')))
                    except Exception:
                        if st.button('在本地打开', key=f"open_fallback_{r['id']}"):
                            try:
                                open_pdf_locally(r['path'])
                            except Exception as e:
                                try:
                                    st.error(f'无法在本地打开：{e}')
                                except Exception:
                                    pass
                    try:
                        last_path = st.session_state.get('_last_history_open_path')
                        last_ok = st.session_state.get('_last_history_open_ok')
                        last_err = st.session_state.get('_last_history_open_error')
                        if last_path and os.path.abspath(last_path) == os.path.abspath(r.get('path','')):
                            if last_ok:
                                st.success(f"已在本地打开：{os.path.basename(last_path)}")
                            elif last_err:
                                st.error(f"本地打开失败：{last_err}")
                    except Exception:
                        pass
                else:
                    st.info('非 PDF 文件：请使用下载按钮在本地打开。')

            with col3:
                rec_status = per_record_pdf_status.get(r['id']) if isinstance(per_record_pdf_status, dict) else None
                btn_disabled = bool(rec_status and rec_status[0] == 'processing')
                if st.button('Edit', key=f"edit_{r['id']}", disabled=btn_disabled):
                    if r.get('ext') == 'pdf' and os.path.exists(r.get('path','')):
                        per_record_pdf_status[r['id']] = ('processing', f"正在将 {r.get('filename','PDF')} 交给 qwen 处理，请稍候...")
                        st.session_state['_profile_pdf_edit_record_status'] = per_record_pdf_status
                        st.session_state['_profile_pdf_edit_status'] = 'processing'
                        st.session_state['_profile_pdf_edit_status_detail'] = f"正在将 {r.get('filename','PDF')} 交给 qwen 处理，请稍候..."
                        st.session_state['_profile_pdf_edit_record'] = r.get('id')
                        try:
                            st.info('正在转换为LaTeX以供编辑...')
                        except Exception:
                            pass
                        try:
                            if not _OPENAI_SDK_AVAILABLE:
                                raise RuntimeError('openai SDK 未安装，无法调用 qwen-doc-turbo。请先安装 openai 包。')
                            if not (DASHSCOPE_API_KEY or os.getenv('DASHSCOPE_API_KEY')):
                                raise RuntimeError('DASHSCOPE_API_KEY 未设置，无法调用 qwen-doc-turbo。请在环境变量或 initialization.py 中配置。')

                            with st.spinner('正在转换...'):
                                raw = generate_latex_from_pdf_via_qwen_doc(r.get('path'), r.get('original_name',''))
                                norm = normalize_llm_output(raw)
                                if not norm:
                                    per_record_pdf_status[r['id']] = ('error', 'AI 返回内容无法解析为完整 LaTeX（未载入编辑器）。')
                                    st.session_state['_profile_pdf_edit_record_status'] = per_record_pdf_status
                                    st.session_state['_profile_pdf_edit_status'] = 'error'
                                    st.session_state['_profile_pdf_edit_status_detail'] = 'AI 返回内容无法解析为完整 LaTeX（未载入编辑器）。'
                                    st.error('AI 返回内容无法解析为完整 LaTeX（未载入编辑器）。')
                                    try:
                                        st.text_area('AI 原始输出', value=raw or '', height=240, key=f"pdf_ai_raw_{r['id']}")
                                    except Exception:
                                        pass
                                else:
                                    try:
                                        temp_edit_path = os.path.join(SELF_INTRO_DIR, 'profile_editing.tex')
                                        with open(temp_edit_path, 'w', encoding='utf-8') as _f:
                                            _f.write(norm)
                                        st.session_state['_profile_current_edit_path'] = temp_edit_path
                                        st.session_state['_profile_last_autosaved_latex'] = norm
                                    except Exception:
                                        pass
                                    st.session_state['_profile_latex'] = norm
                                    st.session_state['_pending_editor_value'] = norm
                                    st.session_state['_force_editor_reload'] = True
                                    st.session_state['_editor_open'] = True
                                    st.session_state['_scroll_to_latex'] = True
                                    st.session_state['_editor_status_msg'] = '已提取 PDF 并转换为 LaTeX，内容已载入编辑器，请在 Editor 中查看。'
                                    st.session_state['_editor_status_level'] = 'success'
                                    per_record_pdf_status[r['id']] = ('success', '已载入从 PDF 转换的 LaTeX，请前往编辑器查看。')
                                    st.session_state['_profile_pdf_edit_record_status'] = per_record_pdf_status
                                    st.session_state['_profile_pdf_edit_status'] = 'success'
                                    st.session_state['_profile_pdf_edit_status_detail'] = 'PDF 转换完成（工具参考 + qwen-max 整理），已加载到编辑器，请在 Editor 里查看。'
                                    st.success('已载入转换结果（工具参考 + qwen-max），请前往编辑器查看。')
                                    perform_rerun()
                        except Exception as e:
                            per_record_pdf_status[r['id']] = ('error', f'提取 PDF 失败：{e}')
                            st.session_state['_profile_pdf_edit_record_status'] = per_record_pdf_status
                            st.session_state['_profile_pdf_edit_status'] = 'error'
                            st.session_state['_profile_pdf_edit_status_detail'] = f'提取 PDF 失败：{e}'
                            st.error(f'提取 PDF 失败：{e}')
                        finally:
                            st.session_state.pop('_profile_pdf_edit_record', None)
                    else:
                        per_record_pdf_status.pop(r['id'], None)
                        st.session_state['_profile_pdf_edit_record_status'] = per_record_pdf_status
                        st.session_state.pop('_profile_pdf_edit_status', None)
                        st.session_state.pop('_profile_pdf_edit_status_detail', None)
                        st.session_state['_profile_latex'] = data
                        st.session_state['_profile_editing_original'] = r.get('original_name', '')
                        st.session_state['_profile_current_history_id'] = r['id']
                        st.session_state['_editor_open'] = True
                        st.session_state['_scroll_to_latex'] = True
                        st.success('已将历史记录载入编辑器，可进行修改并保存；正在跳转到编辑器...')
                        perform_rerun()
                try:
                    if rec_status:
                        stat, detail = rec_status
                        if stat == 'processing':
                            st.info(detail)
                        elif stat == 'success':
                            st.success(detail)
                        elif stat == 'error':
                            st.error(detail)
                except Exception:
                    pass

            with col4:
                if r.get('ext') != 'pdf' and data:
                    if st.button('Compile (xelatex)', key=f"compile_{r['id']}"):
                        try:
                            ok, clog, pdf_path = compile_latex(data, force_xelatex=True)
                            if ok and pdf_path and os.path.exists(pdf_path):
                                try:
                                    base_name = r.get('filename','compiled')
                                    out_name, dest = generate_copy_name(base_name, 'pdf')
                                    shutil.copyfile(pdf_path, dest)
                                    ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
                                    recs_now = load_history()
                                    recs_now.insert(0, {'id': uuid4().hex[:8], 'filename': out_name, 'original_name': r.get('original_name',''), 'ext': 'pdf', 'timestamp': ts, 'note': f'compiled from {r.get("filename","")}', 'path': dest})
                                    save_history(recs_now)
                                    st.success(f'编译成功，已保存：{out_name}')
                                    perform_rerun()
                                except Exception as e:
                                    st.error(f'编译生成的 PDF 保存失败：{e}')
                            else:
                                st.error('编译失败，请点击 Edit 进入编辑模式修正错误。')
                                try:
                                    st.text_area('编译日志', value=clog, height=200, key=f"compile_log_{r['id']}")
                                except Exception:
                                    pass
                        except Exception as e:
                            st.error(f'编译出错：{e}')
                else:
                    st.info('PDF 无需编译。')

            with col5:
                try:
                    st.button('Delete', key=f"del_{r['id']}", on_click=delete_record_action, args=(r['id'], r.get('path',''), r.get('detected', False)))
                except Exception:
                    if st.button('Delete', key=f"del_fallback_{r['id']}"):
                        try:
                            delete_record_action(r['id'], r.get('path',''), r.get('detected', False))
                        except Exception as e:
                            st.error(f'删除失败：{e}')
                last_key = f'_last_delete_result_{r.get("id")}'
                err_key = f'_last_delete_error_{r.get("id")}'
                last = st.session_state.get(last_key)
                err = st.session_state.get(err_key)
                if last:
                    try:
                        st.info(last)
                    except Exception:
                        pass
                if err:
                    try:
                        st.error(err)
                    except Exception:
                        pass

            with col6:
                ext_hint = r.get('ext') or os.path.splitext(r.get('filename',''))[1].lstrip('.')
                rename_default = r.get('filename','')
                base_default, suffix_default = os.path.splitext(rename_default)
                cols_ren = st.columns([1.6, 0.4])
                with cols_ren[0]:
                    new_base = st.text_input('重命名文件（不含后缀）', value=base_default, key=f"rename_input_{r['id']}")
                with cols_ren[1]:
                    st.markdown(f"<div style='padding-top:30px;font-weight:600'>{suffix_default or ('.' + ext_hint if ext_hint else '')}</div>", unsafe_allow_html=True)
                if st.button('Rename', key=f"rename_btn_{r['id']}"):
                    try:
                        orig_ext = suffix_default or ('.' + ext_hint if ext_hint else '')
                        base = (new_base or '').strip()
                        illegal_chars = set('<>:"/\\|?*')
                        if any(ch in illegal_chars for ch in base):
                            st.error('文件名包含非法字符：\\ / : * ? " < > |')
                            raise RuntimeError('illegal_chars')
                        safe_base = ensure_filename_safe(base) or 'renamed'
                        target_name = safe_base + orig_ext
                        old_path = r.get('path')
                        if not old_path or not os.path.exists(old_path):
                            st.error('原文件不存在，无法重命名。')
                        else:
                            target_path = os.path.join(os.path.dirname(old_path), target_name)
                            if os.path.abspath(target_path) != os.path.abspath(old_path) and os.path.exists(target_path):
                                st.error('目标文件已存在，请换一个文件名。')
                            else:
                                os.rename(old_path, target_path)
                                try:
                                    recs = load_history()
                                    changed = False
                                    for rr in recs:
                                        if rr.get('id') == r.get('id') or os.path.abspath(rr.get('path','')) == os.path.abspath(old_path):
                                            rr['filename'] = target_name
                                            rr['path'] = target_path
                                            changed = True
                                            break
                                    if changed:
                                        save_history(recs)
                                except Exception:
                                    pass
                                try:
                                    if os.path.abspath(st.session_state.get('_profile_current_edit_path','')) == os.path.abspath(old_path):
                                        st.session_state['_profile_current_edit_path'] = target_path
                                except Exception:
                                    pass
                                st.success(f'已重命名为：{target_name}')
                                perform_rerun()
                    except Exception as e:
                        st.error(f'重命名失败：{e}')

    base_order = []
    grouped = {}
    for r in display_records:
        base = os.path.splitext(r.get('filename',''))[0]
        if base not in grouped:
            grouped[base] = []
            base_order.append(base)
        grouped[base].append(r)

    paired_rows = []
    leftovers = []
    for base in base_order:
        items = grouped[base]
        pdfs = [x for x in items if (x.get('ext') or os.path.splitext(x.get('filename',''))[1].lstrip('.')).lower() == 'pdf']
        others = [x for x in items if x not in pdfs]
        while pdfs and others:
            paired_rows.append((others.pop(0), pdfs.pop(0), True))
        leftovers.extend(pdfs + others)

    idx = 0
    while idx < len(leftovers):
        left = leftovers[idx]
        right = leftovers[idx + 1] if idx + 1 < len(leftovers) else None
        paired_rows.append((left, right, False))
        idx += 2

    for left, right, show_line in paired_rows:
        cols = st.columns([1,1])
        with cols[0]:
            if left:
                render_history_record(left)
        with cols[1]:
            if right:
                render_history_record(right)
        if show_line:
            st.markdown("<hr style='margin:6px 0;border:0;border-top:1px dashed #e5e5e5;'>", unsafe_allow_html=True)
        else:
            st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

st.markdown('---')
# Placeholder for Personal Knowledge Base
st.subheader(kb_placeholder)
st.info('This section is reserved for the Personal Knowledge Base. 功能稍后添加。')


# Footer note about doc support
if not DOCX_AVAILABLE:
    st.warning('python-docx 未检测到：DOCX 功能将受到限制。如需完整支持，请 pip install python-docx')


# End of file
