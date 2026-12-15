import hashlib
import json
import os
import re
import threading
from functools import lru_cache
from pathlib import Path
from uuid import uuid4
from pypdf import PdfReader
from .config import DATA, ROOT, FREE_HOST

UPLOADS = DATA / "documents"
INDEX = DATA / "index"
LOCK = threading.RLock()
MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


def sources():
    return sorted(
        [
            *(ROOT / "data" / "playbooks").glob("*.txt"),
            *UPLOADS.glob("*.txt"),
            *UPLOADS.glob("*.pdf"),
        ]
    )


def fingerprint():
    digest = hashlib.sha256(MODEL.encode())
    for p in sources():
        digest.update(p.name.encode())
        digest.update(p.read_bytes())
    return digest.hexdigest()


def content(path):
    if path.suffix == ".pdf":
        reader = PdfReader(path)
        if len(reader.pages) > 60:
            raise ValueError("Maximum 60 PDF pages")
        return "\n".join((p.extract_text() or "")[:40000] for p in reader.pages)
    return path.read_text(encoding="utf-8-sig")


def upload(name, raw):
    if (
        not re.fullmatch(r"[\w -]{1,90}\.(txt|pdf)", name or "", re.I)
        or len(raw) > 2_000_000
    ):
        raise ValueError("Upload a TXT or PDF under 2 MB with a simple filename")
    UPLOADS.mkdir(exist_ok=True)
    path = UPLOADS / (
        uuid4().hex[:8] + "-" + Path(name).stem + Path(name).suffix.lower()
    )
    path.write_bytes(raw)
    try:
        if not content(path).strip():
            raise ValueError("Document has no extractable text")
    except Exception as exc:
        path.unlink()
        raise ValueError("Unreadable document") from exc
    return path.name


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer

    cache = Path(
        os.getenv(
            "EVAL_MODEL_CACHE", os.getenv("EMBEDDING_CACHE", str(DATA / "models"))
        )
    )
    snapshots = cache / ("models--" + MODEL.replace("/", "--")) / "snapshots"
    cached = next(
        (p for p in sorted(snapshots.glob("*")) if (p / "model.safetensors").exists()),
        None,
    )
    return SentenceTransformer(
        str(cached or MODEL), cache_folder=str(cache), trust_remote_code=False
    )


def build(force=False):
    import faiss

    with LOCK:
        INDEX.mkdir(exist_ok=True)
        key = fingerprint()
        target = INDEX / (key + ".faiss")
        metadata = INDEX / (key + ".json")
        if target.exists() and metadata.exists() and not force:
            return {"status": "Ready", "fingerprint": key}
        chunks = []
        for p in sources():
            words = content(p).split()
            for i in range(0, len(words), 110):
                chunks.append(
                    dict(
                        title=p.stem,
                        chunk=f"{p.stem}#{i // 110 + 1}",
                        text=" ".join(words[i : i + 140]),
                    )
                )
        if not chunks:
            raise ValueError("No documents to index")
        vectors = encoder().encode(
            [c["text"] for c in chunks], normalize_embeddings=True
        )
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        temporary = str(INDEX / (uuid4().hex + ".tmp"))
        faiss.write_index(index, temporary)
        os.replace(temporary, target)
        metadata_temp = INDEX / (uuid4().hex + ".json.tmp")
        metadata_temp.write_text(json.dumps(chunks), encoding="utf8")
        os.replace(metadata_temp, metadata)
        return {"status": "Ready", "chunks": len(chunks), "fingerprint": key}


def search(query):
    if FREE_HOST:
        terms = set(re.findall(r"[a-z]{4,}", query.lower())) - {
            "find",
            "show",
            "playbook",
            "policy",
            "what",
            "with",
            "should",
            "from",
            "about",
            "customer",
        }
        matches = []
        for path in sorted((ROOT / "data" / "playbooks").glob("*.txt")):
            passage = content(path)
            overlap = terms.intersection(re.findall(r"[a-z]+", passage.lower()))
            if overlap:
                matches.append(
                    dict(
                        title=path.stem,
                        chunk=path.stem + "#1",
                        text=passage,
                        matched_terms=sorted(overlap),
                        method="keyword",
                    )
                )
        return sorted(matches, key=lambda hit: -len(hit["matched_terms"]))[:3]
    import faiss

    with LOCK:
        key = fingerprint()
        if not (INDEX / (key + ".json")).exists():
            raise ValueError("Index the knowledge base before searching")
        index = faiss.read_index(str(INDEX / (key + ".faiss")))
        meta = json.loads((INDEX / (key + ".json")).read_text(encoding="utf8"))
        scores, ids = index.search(
            encoder().encode([query], normalize_embeddings=True), 3
        )
        return [
            dict(**meta[i], similarity=round(float(s), 4))
            for s, i in zip(scores[0], ids[0])
            if i >= 0 and s >= 0.25
        ]


if __name__ == "__main__":
    print(build())
