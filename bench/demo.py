"""Generate a single read-only offline replay from the same UI and real model traces."""

import json

from delta.api import ROOT, replay


def build():
    web = ROOT / "web"
    html = (web / "index.html").read_text(encoding="utf-8")
    styles = (web / "styles.css").read_text(encoding="utf-8")
    script = (web / "app.js").read_text(encoding="utf-8")
    datasets = {m: replay(m) for m in ("fusion", "small", "bm25")}
    data = json.dumps(datasets, ensure_ascii=False).replace("<", r"\u003c")
    stub = """
    const recordings = DATA;
    async function request(path) {
      return path === 'start' ? {models:{}} : recordings[path.split('=')[1]];
    }
    """
    script = (
        script[: script.index("async function request")]
        + stub.replace("DATA", data)
        + script[script.index("function mode") :]
    )
    html = html.replace(
        '<link rel="stylesheet" href="/styles.css">',
        "<style>" + styles + " nav,header a,#edit{display:none!important}</style>",
    )
    html = html.replace(
        "RESEARCH EVIDENCE LAB", "OFFLINE REPLAY · RECORDED MODEL OUTPUTS"
    )
    html = html.replace(
        '<script src="/app.js"></script>', "<script>" + script + "</script>"
    )
    return html


if __name__ == "__main__":
    (ROOT / "docs" / "demo.html").write_text(build(), encoding="utf-8")
