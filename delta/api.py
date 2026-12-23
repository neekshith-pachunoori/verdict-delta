"""Loopback-only, stateless UI for trusted local documents."""

import json
import os
from pathlib import Path
from time import monotonic
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from bench.cases import CASES, EXAMPLES

from .checks import checked
from .judge import audit, model_name
from .retrieve import Search, index, read_file

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="VerdictDelta", version="1.0")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.get("/api/start")
def start():
    installed = bool(os.getenv("DELTA_GGUF"))
    return {
        "engine": "gguf" if installed else "ollama",
        "models": {m: model_name(m) for m in ("ollama", "gguf", "baseline")},
        "corpus": "\f".join(
            (EXAMPLES / (stem + ".txt")).read_text(encoding="utf-8")
            for stem in ("storm", "audio", "search")
        ),
        "text": (EXAMPLES / "storm.txt").read_text(encoding="utf-8"),
        "claims": [a[0] for a in CASES[0][1:]],
    }


@app.get("/api/replay")
def replay(method: Literal["fusion", "bm25", "small"] = "fusion"):
    name = {
        "fusion": "qwen.json",
        "bm25": "qwen-bm25.json",
        "small": "qwen-small.json",
    }[method]
    path = ROOT / "bench" / name
    if not path.exists():
        raise HTTPException(404, "Saved run unavailable.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"model": data["model"], "cases": [checked(c) for c in data["cases"]]}


@app.post("/api/audit")
def run(
    claim: Annotated[str, Form(max_length=500)],
    variant: Annotated[str, Form(max_length=500)] = "",
    text: Annotated[str, Form(max_length=150000)] = "",
    files: Annotated[list[UploadFile] | None, File()] = None,
    engine: Annotated[Literal["ollama", "gguf", "baseline"], Form()] = "ollama",
    method: Annotated[Literal["bm25", "char", "fusion"], Form()] = "bm25",
    checks: Annotated[bool, Form()] = True,
):
    began = monotonic()
    if not claim.strip() or (variant.strip() and variant.strip() == claim.strip()):
        raise HTTPException(
            422, "Enter a claim and leave the second field blank or make an edit."
        )
    if len(files or []) > 5:
        raise HTTPException(413, "Select at most five files.")
    try:
        docs = []
        if text.strip():
            docs.append(("Pasted text", text.split("\f")))
        for f in files or []:
            name = Path(f.filename or "file").name
            docs.append((name, read_file(name, f.file.read(8_000_001))))
        search = Search(index(docs))
        claims = [c.strip() for c in (claim, variant) if c.strip()]
        report = audit(search, claims, engine, method)
        if checks and engine != "baseline":
            report = checked(report)
        return {**report, "seconds": round(monotonic() - began, 2)}
    except httpx.HTTPError as exc:
        raise HTTPException(
            503,
            "Start Ollama locally and pull the selected model, or try the saved run.",
        ) from exc
    except ImportError as exc:
        raise HTTPException(
            503, "Install llama-cpp-python to run GGUF inference."
        ) from exc
    except UnicodeDecodeError as exc:
        raise HTTPException(422, "Text documents must be UTF-8.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
