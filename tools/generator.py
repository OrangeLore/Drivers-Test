#!/usr/bin/env python3
"""
generator.py — the ONE generic pipeline that turns ANY driver's-handbook PDF (or text)
into a complete test set for the app. Used by both the in-app import server (app_server.py)
and the CLI (generate_dataset.py). Offline: local Ollama model only.

Stages: identify reviewed source pictures -> extract/chunk -> grounded text generation ->
dedupe (including picture identity) -> dataset. No guessed or AI-drawn sign attachments.
"""
import base64, io, json, math, os, re, urllib.request, urllib.parse

LLM_URL = os.environ.get("AC7_LLM_URL", "http://localhost:1234/v1")  # LM Studio (OpenAI-compatible)
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)

PROMPT = """You are writing a multiple-choice practice test for a driver's licence knowledge exam.
You are given ONE passage from an official handbook. Derive questions ONLY from THIS passage.
Do NOT use any outside knowledge. If the passage does not clearly support a question, do not write it.

Write up to {n} clear multiple-choice questions that a new driver must know.
For EACH question:
- Exactly 4 options; exactly ONE correct; wrong options plausible but clearly wrong per the passage.
- Include a "quote": a SHORT word-for-word snippet copied verbatim from the passage that proves the
  correct answer (5-20 words, copied exactly, no paraphrasing). If you cannot copy such a quote from
  THIS passage, do not include that question.
- Write text-only questions that stand on their own. Do not refer to "this sign", a picture,
  a diagram or an illustration; do not invent or supply image URLs or sign artwork.
- "section":"signs" for sign-identification questions, else "section":"rules".
Return STRICT JSON only — a JSON array; each element:
  {{"q":"...","options":["A","B","C","D"],"answer":<0-3>,"topic":"short topic","difficulty":"easy|standard|hard","section":"signs|rules","quote":"verbatim snippet from the passage"}}
No prose, no markdown fences — JSON array only.

PASSAGE:
\"\"\"
{chunk}
\"\"\"
"""

# ---------- extraction ----------
def extract_text_from_bytes(pdf_bytes):
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(pdf_bytes))
    pages = []
    for i, p in enumerate(r.pages):
        t = p.extract_text() or ""
        if t.strip():
            pages.append((i + 1, t))
    return pages

def extract_text_from_pdf(path):
    return extract_text_from_bytes(open(path, "rb").read())

def pages_from_plaintext(text):
    # split long text into pseudo-pages of ~3000 chars
    out, i, n = [], 0, 0
    while i < len(text):
        n += 1
        out.append((n, text[i:i + 3000]))
        i += 3000
    return out

def chunk_pages(pages, target_chars=6000):
    chunks, buf, start = [], "", None
    for pn, t in pages:
        if start is None:
            start = pn
        buf += "\n[page %s]\n%s" % (pn, t)
        if len(buf) >= target_chars:
            chunks.append((start, pn, buf)); buf, start = "", None
    if buf.strip():
        chunks.append((start, pages[-1][0] if pages else 0, buf))
    return chunks

# ---------- format auto-detect ----------
class UserGenerationError(ValueError):
    """A bounded, actionable format/completeness failure safe to display to the user."""


def detect_format(full_text):
    # Do not infer a passing score from unrelated numbers or a generic 80% default.
    t = re.sub(r"\s+", " ", full_text.lower())
    unknown = {"testSize": None, "passMark": None, "sections": None, "confidence": "unverified"}
    # An Ontario-style two-section format needs BOTH counts and an explicit per-section threshold.
    signs = re.search(r"20\s+(?:(?:multiple[- ]choice\s+)?questions\s+(?:on\s+)?|road\s+)?(?:road\s+)?signs", t)
    rules = re.search(r"20\s+(?:(?:multiple[- ]choice\s+)?questions\s+(?:on\s+)?|road\s+)?(?:the\s+)?(?:road\s+)?rules", t)
    each = re.search(r"(?:16\s*(?:correct(?:\s+answers?)?|out\s+of\s+20)|80\s*%)\s+(?:correct\s+)?(?:in|on|for)\s+each\s+section", t)
    if signs and rules:
        if not each or max(signs.start(), rules.start(), each.start())-min(signs.start(), rules.start(), each.start()) > 600:
            return unknown
        return {"testSize":40,"passMark":32,
                "sections":[{"key":"signs","name":"Signs","size":20,"pass":16},
                            {"key":"rules","name":"Rules of the Road","size":20,"pass":16}],"confidence":"explicit_text"}
    # A question count and an explicit pass requirement must occur close together in an exam context.
    candidates = set()
    for m in re.finditer(r"\b(\d{1,3})\s+(?:multiple[- ]choice\s+)?questions\b", t):
        n = int(m.group(1))
        if not 1 <= n <= 500: continue
        # A phrase like "25 questions correctly" is the passing mark, not another test size.
        if re.match(r"\s+correct(?:ly)?\b",t[m.end():]) or re.search(r"\b(?:answer|at least|minimum)\s+$",t[max(0,m.start()-30):m.start()]): continue
        context = t[max(0,m.start()-100):m.end()+240]
        if not re.search(r"\b(?:knowledge test|exam(?:ination)?|test)\b",context): continue
        scores = set()
        for pattern in (
            r"\b(\d{1,3})\s*(?:out\s+of|of)\s*(\d{1,3})\b",
            r"\b(\d{1,3})\s+(?:correct(?:\s+(?:answers?|questions?))?|questions?\s+correct(?:ly)?)\b",
            r"\b(?:correctly\s+answer|answer\s+correctly|answer\s+at\s+least|must\s+answer|need\s+to\s+answer)\s+(?:at\s+least\s+)?(\d{1,3})\b",
        ):
            for mark in re.finditer(pattern,context):
                nearby=context[max(0,mark.start()-45):mark.end()+50]
                if not re.search(r"\b(?:pass(?:ing)?|correct(?:ly)?|must|need|required|minimum|at least)\b",nearby): continue
                if mark.lastindex==2 and int(mark.group(2))!=n: continue
                value=int(mark.group(1))
                if 1<=value<=n: scores.add(value)
        for mark in re.finditer(r"\b(\d{1,3})\s*%",context):
            nearby=context[max(0,mark.start()-35):mark.end()+35]
            if re.search(r"\b(?:pass(?:ing)?|minimum|required)\b",nearby) and 1<=int(mark.group(1))<=100:
                scores.add(math.ceil(n*int(mark.group(1))/100))
        if len(scores)==1: candidates.add((n,next(iter(scores))))
    if len(candidates)!=1: return unknown
    n,mark=next(iter(candidates))
    return {"testSize":n,"passMark":mark,"sections":None,"confidence":"explicit_text"}


def resolve_format(meta, fmt, reviewed=False):
    # A manual single-section choice overrides ALL automatic section metadata.
    explicit = any(k in meta for k in ("testSize","passMark","sections"))
    if explicit:
        if "testSize" not in meta or "passMark" not in meta:
            raise UserGenerationError("Set both the test size and passing mark explicitly.")
        chosen = {"testSize":meta["testSize"],"passMark":meta["passMark"],"sections":meta.get("sections"),"confidence":"user_selected"}
    else:
        if fmt.get("testSize") is None or fmt.get("passMark") is None:
            raise UserGenerationError("Exam format is unverified. Choose a test format, size and passing mark from the official handbook before generating.")
        chosen=dict(fmt);chosen["confidence"]="reviewed_source" if reviewed else fmt.get("confidence","explicit_text")
    n,mark,sections=chosen["testSize"],chosen["passMark"],chosen["sections"]
    if type(n) is not int or type(mark) is not int or not 1<=mark<=n<=500:
        raise UserGenerationError("Invalid test size or passing mark.")
    if sections is not None:
        if not isinstance(sections,list) or not 1<=len(sections)<=2:
            raise UserGenerationError("Invalid section format; choose Signs and/or Rules.")
        keys=set();total=passes=0; clean=[]
        for section in sections:
            if not isinstance(section,dict): raise UserGenerationError("Invalid section format.")
            key,name,size,pas=(section.get(k) for k in ("key","name","size","pass"))
            if key not in ("signs","rules") or key in keys or not isinstance(name,str) or not 1<=len(name)<=150 or type(size) is not int or type(pas) is not int or not 1<=pas<=size<=500:
                raise UserGenerationError("Invalid section size or passing mark.")
            keys.add(key);total+=size;passes+=pas;clean.append({"key":key,"name":name,"size":size,"pass":pas})
        if total!=n or passes!=mark: raise UserGenerationError("Section sizes and passing marks must match the complete test.")
        chosen["sections"]=clean
    return chosen


# ---------- LLM ----------
def llm_chat(model, content, timeout=90):
    # Any local OpenAI-compatible server (LM Studio, Ollama /v1, etc.) via AC7_LLM_URL.
    endpoint = urllib.parse.urlsplit(LLM_URL)
    if endpoint.scheme != 'http' or endpoint.hostname not in ('127.0.0.1', 'localhost', '::1') or endpoint.username or endpoint.password:
        raise ValueError('Only local HTTP model endpoints are supported')
    body = {"model": model or "local-model", "messages": [{"role": "user", "content": content}], "temperature": 0.2, "stream": False, "max_tokens": 4096}
    req = urllib.request.Request(LLM_URL.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise ValueError('Model redirects are disabled')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError('Model response exceeds limit')
        return json.loads(raw.decode())["choices"][0]["message"]["content"]

def parse_json_array(text):
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        return []
    for attempt in (m.group(0), re.sub(r",\s*([\]}])", r"\1", m.group(0))):
        try:
            return json.loads(attempt)
        except Exception:
            continue
    return []

def valid_q(q):
    return (isinstance(q,dict) and isinstance(q.get("q"),str) and 0<len(q["q"])<=10000 and q["q"].strip()
            and isinstance(q.get("options"),list) and len(q["options"])==4
            and all(isinstance(o,str) and 0<len(o)<=5000 and o.strip() for o in q["options"])
            and len(set(o.strip().lower() for o in q["options"]))==4
            and type(q.get("answer")) is int and 0<=q["answer"]<4)

def _norm_text(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()

def grounded(quote, chunk_norm):
    """True only if the model's verbatim quote really appears in the source passage."""
    if not isinstance(quote,str) or len(quote)>2000: return False
    qn = _norm_text(quote)
    words = qn.split()
    if len(words) < 3 or len(qn) < 12:
        return False
    return " "+qn+" " in " "+chunk_norm+" "

def needs_picture(text):
    return bool(re.search(r'\b(?:this|that|pictured|shown|following|the)\s+(?:road\s+)?sign\b|\bsign\s+(?:shown|pictured|illustrated|above|below)\b|\b(?:picture|diagram|illustration|image)\b',text,re.I))

def ingest_samples(full_text):
    """Ingest official 'Test yourself / Answer Key' sample questions verbatim, if present.
    Conservative: only returns questions that parse cleanly with a matching answer key."""
    t = full_text
    mkey = re.search(r"answer\s*key\s*[:\-]?\s*(.+)", t, re.I)
    if not mkey:
        return []
    keymap = {}
    for num, lett in re.findall(r"(\d+)\s*[-.\s]\s*([a-dA-D])", mkey.group(1)[:400]):
        keymap[int(num)] = "abcd".index(lett.lower())
    if not keymap:
        return []
    body = t[:mkey.start()]
    blocks = re.split(r"(?m)^\s*(\d+)\.\s+", body)
    out = []
    for i in range(1, len(blocks) - 1, 2):
        num = int(blocks[i]); seg = blocks[i + 1]
        if num not in keymap:
            continue
        opts = re.findall(r"(?m)^\s*(?:[1-4]\.|[a-dA-D]\)|[a-dA-D]\.)\s*(.+)$", seg)
        qtext = seg.strip().split("\n")[0].strip()
        if len(opts) >= 4 and qtext and keymap[num] < 4 and not needs_picture(qtext):
            out.append({"q": qtext, "options": [o.strip() for o in opts[:4]],
                        "answer": keymap[num], "topic": "Sample question",
                        "diff": "standard", "section": "rules",
                        "source": "official sample questions", "grounding": "official sample question (verbatim)"})
    return out

# ---------- images ----------
def attach_images(questions, unit="km/h"):
    """Legacy compatibility: never attach a name-matched or parametric sign.

    A graded picture is only added by handbook_images.reviewed_questions after
    exact source PDF / asset / teaching-mapping validation. A synonym, even an
    exact name, proves neither province, image variant nor correct answer.
    """
    for q in questions:
        q.pop('sign', None)
    return 0

# ---------- dedupe / build ----------
def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()

def dedupe(questions):
    seen, out = set(), []
    for q in questions:
        k = (_norm(q["q"]), q.get('image') or '')
        if k in seen:
            continue
        seen.add(k); out.append(q)
    return out

def generate(model, chunks, target, per_chunk=6, progress=None):
    questions, rejected = [], 0
    for ci, (p0, p1, chunk) in enumerate(chunks):
        if len(questions) >= target:
            break
        chunk_norm = _norm_text(chunk)
        try:
            out = llm_chat(model, PROMPT.format(n=per_chunk, chunk=chunk[:12000]))
        except Exception as e:
            if progress: progress(ci, len(chunks), len(questions), "model error: %s" % e)
            continue
        for q in parse_json_array(out):
            if not valid_q(q):
                rejected += 1; continue
            if not grounded(q.get("quote", ""), chunk_norm):   # REJECT ungrounded (not in source)
                rejected += 1; continue
            # Text generation cannot supply or invent the source picture.
            if needs_picture(q['q']):
                rejected += 1; continue
            # Untrusted model extras (including identifiers, explanations, image/provenance,
            # source claims and objects) never become portable dataset fields.
            topic=q.get("topic","General");difficulty=q.get("difficulty","standard");section=q.get("section","rules")
            if not isinstance(topic,str) or not topic.strip() or len(topic)>200: topic="General"
            if difficulty not in ("easy","standard","hard"): difficulty="standard"
            if section not in ("signs","rules"):
                rejected+=1;continue
            questions.append({"q":q["q"].strip(),"options":[o.strip() for o in q["options"]],"answer":q["answer"],
                "topic":topic.strip(),"diff":difficulty,"section":section,"source":"pp. %s-%s" %(p0,p1),
                "grounding":"pp. %s-%s — \"%s\"" %(p0,p1,q["quote"].strip()[:120])})
        if progress:
            progress(ci + 1, len(chunks), len(questions),
                     "generated %d grounded (rejected %d ungrounded)" % (len(questions), rejected))
    return questions[:target]

def build_dataset(meta, questions, unit="km/h"):
    questions = dedupe(questions)
    # Reviewed visual questions already contain their actual source picture.
    # Never attach a library look-alike to LLM text from an unidentified handbook.
    for question in questions:
        question.pop('sign', None)
    for i, q in enumerate(questions):
        q["id"] = i + 1
    ds = {
        "key": meta["key"], "name": meta["name"], "jurisdiction": meta.get("jurisdiction", ""),
        "testSize": meta.get("testSize"), "passMark": meta.get("passMark"),
        "formatConfidence": meta.get("formatConfidence", "unverified"),
        "sections": meta.get("sections"),
        "source": meta.get("source", "Generated from handbook via local LLM"),
        "builtin": False, "generated": True, "questions": questions,
    }
    return ds

def require_complete_dataset(ds):
    """Do not label an incomplete or browser-unplayable exam as generated successfully."""
    questions=ds.get("questions",[]);n=ds.get("testSize");mark=ds.get("passMark")
    if type(n) is not int or type(mark) is not int or not 1<=mark<=n<=500:
        raise UserGenerationError("Exam format is unverified. Select test size and passing mark.")
    if not isinstance(questions,list) or len(questions)<n:
        raise UserGenerationError("No complete test set: %d unique grounded questions, %d required." %(len(questions) if isinstance(questions,list) else 0,n))
    if not all(valid_q(q) for q in questions):
        raise UserGenerationError("No complete test set: one or more generated questions are invalid.")
    sections=ds.get("sections")
    if sections:
        for section in sections:
            count=sum(q.get("section")==section["key"] for q in questions)
            if count<section["size"]:
                raise UserGenerationError("No complete test set: section %s has %d questions, %d required." %(section["key"],count,section["size"]))
    return ds


def run_full(pdf_bytes=None, text=None, meta=None, model=None, target=330, progress=None):
    """One call: bytes/text -> full validated dataset with images and format."""
    meta = dict(meta or {})
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,39}', meta.get('key', '')):
        raise ValueError('Invalid jurisdiction key')
    if type(target) is not int or not 1 <= target <= 500:
        raise ValueError('Target must be between 1 and 500')
    model = model or os.environ.get('AC7_MODEL', 'local-model')
    pages = extract_text_from_bytes(pdf_bytes) if pdf_bytes else pages_from_plaintext(text or "")
    if not pages:
        raise RuntimeError("No extractable text (scanned PDF? needs OCR).")
    full = " ".join(t for _, t in pages)
    visual = []
    image_audit = {'status':'no_pdf','images_count':0,'message':'No source PDF was supplied; no sign pictures were guessed.'}
    if pdf_bytes:
        from handbook_images import reviewed_questions
        try:
            visual,image_audit=reviewed_questions(pdf_bytes,limit=target)
        except (OSError, ValueError, KeyError):
            image_audit={'status':'image_error','images_count':0,'message':'Reviewed picture assets are unavailable or failed validation. No substitute pictures were used.'}
    fmt = resolve_format(meta,image_audit.get('test_format') or detect_format(full),reviewed=bool(image_audit.get('test_format')))
    if image_audit.get('source_title'):
        meta.setdefault('source',image_audit['source_title'])
    for k in ("testSize", "passMark", "sections"):
        meta[k]=fmt[k]
    meta["formatConfidence"]=fmt["confidence"]
    if target<fmt["testSize"]:
        raise UserGenerationError("Question target is smaller than the required test size.")
    samples = ingest_samples(full)       # official sample questions, verbatim (if any)
    if progress: progress(0,1,len(visual),image_audit['message'])
    chunks = chunk_pages(pages)
    if progress: progress(0, len(chunks), len(samples) + len(visual), "%d pages, %d chunks, %d samples, %d real-image signs; format: %s" % (len(pages), len(chunks), len(samples), len(visual), fmt))
    remaining=max(0,target-len(samples)-len(visual))
    qs=generate(model,chunks,remaining,progress=progress) if remaining else []
    ds = build_dataset(meta, (visual + samples + qs)[:target], unit=meta.get("unit", "km/h"))
    image_audit['images_count']=sum(bool(q.get('image')) for q in ds['questions'])
    ds['imageAudit']=image_audit
    require_complete_dataset(ds)
    if progress: progress(len(chunks), len(chunks), len(ds["questions"]), "done")
    return ds
