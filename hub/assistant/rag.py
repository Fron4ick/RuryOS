"""Local offline documentation index for §15.3 (RAG without network)."""

from pathlib import Path
import re
import math


STOP_WORDS = {"как", "что", "для", "или", "при", "это", "мне", "меня", "где", "чем", "если", "есть",
              "какие", "какой", "какая", "какое", "почему", "можно", "нужно", "надо", "после", "когда",
              "the", "and", "for", "with", "how", "why", "what", "is", "are", "to", "of", "in", "on"}

DOC_CATEGORIES = {
    "spec": ("SPECIFICATION.md", "README.md", "PROJECT_STATE.md", "HANDOFF.md", "ROADMAP.md", "SECURITY.md"),
    "docs": ("installer/", "cli/", "templates/", "migration/"),
    "wiki": ("installer/wiki/",),
    "sessions": ("development/sessions/",),
    "decisions": ("development/decisions/",),
}

WEIGHTS = {"docs": 1.25, "spec": 1.0, "decisions": 0.9, "wiki": 1.1, "sessions": 0.6}

RU_ENDINGS = ("ениями", "ениях", "ением", "ении", "ения", "ением", "овать", "евать", "ировать",
              "овать", "аться", "яться", "иться", "еться", "утся", "ются", "ется", "ается",
              "ами", "ями", "ого", "его", "ому", "ему", "ыми", "ими", "ией", "иях", "ение",
              "ание", "ение", "ать", "ять", "ить", "еть", "уть", "ает", "яет", "ует", "оть",
              "ах", "ях", "ов", "ев", "ей", "ой", "ий", "ый", "ая", "яя", "ое", "ее", "ые", "ие",
              "ую", "юю", "ом", "ем", "и", "ы", "а", "я", "о", "е", "у", "ю", "ь", "й")


def _stem(token):
    """Very light suffix stripping; good enough for keyword RAG without external deps."""
    word = token.casefold()
    if len(word) >= 7:
        for ending in RU_ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= 4:
                return word[: -len(ending)]
    if len(word) > 4 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text):
    words = [t for t in re.findall(r"[\w\-]+", text.casefold()) if len(t) >= 3 and t not in STOP_WORDS]
    return [_stem(w) for w in words]


def _prefix(term):
    return term[:5] if len(term) >= 5 else term


def _match(term, tokens):
    prefix = _prefix(term)
    if len(term) >= 5:
        return sum(1 for t in tokens if t.startswith(prefix) or prefix.startswith(t[:5]) and len(t) >= 5)
    return sum(1 for t in tokens if t == term)


class LocalIndex:
    """Chunks of local project documentation with provenance (path and line)."""

    def __init__(self, root):
        self.root = Path(root)
        self.chunks = []
        self._build()

    def _files(self):
        seen = set()
        for prefix, paths in DOC_CATEGORIES.items():
            for item in paths:
                target = self.root / item
                candidates = [target] if target.is_file() else sorted(target.rglob("*.md")) if target.is_dir() else []
                for path in candidates:
                    rel = Path(item) if target.is_file() else path.relative_to(self.root)
                    if rel in seen or ".agents" in rel.parts:
                        continue
                    seen.add(rel)
                    yield prefix, rel

    def _build(self):
        for category, rel in self._files():
            path = self.root / rel
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            lines = text.splitlines()
            chunk, start = [], 1
            heading = ""
            for number, line in enumerate(lines, 1):
                if line.startswith("#"):
                    heading = line.lstrip("# ").strip()
                if not line.strip():
                    if chunk:
                        self.chunks.append(self._chunk(category, rel, start, heading, chunk))
                        chunk, start = [], number + 1
                    continue
                if not chunk:
                    start = number
                chunk.append(line)
                if len(chunk) >= 12:
                    self.chunks.append(self._chunk(category, rel, start, heading, chunk))
                    chunk, start = [], number + 1
            if chunk:
                self.chunks.append(self._chunk(category, rel, start, heading, chunk))

    @staticmethod
    def _chunk(category, rel, start, heading, lines):
        body = "\n".join(lines)
        return {"path": rel.as_posix(), "line": start, "heading": heading, "text": body,
                "category": category, "tokens": _tokens(heading + " " + body),
                "heading_tokens": _tokens(heading)}

    def search(self, query, limit=4):
        """Keyword search returning the best chunks with sources, best first."""
        terms = list(dict.fromkeys(_tokens(query)))
        if not terms:
            return []
        total = max(len(self.chunks), 1)
        df = {term: sum(1 for c in self.chunks if _match(term, c["tokens"])) for term in terms}
        idf = {term: 1.0 + math.log((total + 1) / (df[term] + 1)) for term in terms}
        scored = []
        for chunk in self.chunks:
            score = 0.0
            for term in terms:
                in_body = _match(term, chunk["tokens"])
                if not in_body:
                    continue
                weight = 3 if _match(term, chunk["heading_tokens"]) else 1
                score += in_body * weight * idf[term]
            if score:
                score *= WEIGHTS.get(chunk["category"], 1.0)
                scored.append((score, chunk))
        scored.sort(key=lambda item: (-item[0], item[1]["path"], item[1]["line"]))
        return [{"score": round(score, 2), **chunk} for score, chunk in scored[:limit]]


def format_sources(results):
    """Build a deterministic list of source references for an answer."""
    seen, out = set(), []
    for item in results:
        key = (item["path"], item["line"])
        if key in seen:
            continue
        seen.add(key)
        out.append(f"[{len(out) + 1}] {item['path']}:{item['line']} — {item.get('heading', '')}")
    return out
