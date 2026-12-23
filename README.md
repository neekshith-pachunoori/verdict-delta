# VerdictDelta

VerdictDelta checks a claim against a research paper. You can edit the claim and see how a local language model judges both versions using the same passages.

In one of the examples, reranking helped a search system find a larger share of relevant legal documents but a smaller share of relevant news articles. Swapping *news* for *legal* changes whether the paper supports the claim.

![Qwen marks the claim about news as contradicted and the claim about legal documents as supported.](docs/verdict-delta.svg)

Now try *medical* instead. The study says nothing about medical documents. Qwen still called the claim false. That gap between “the paper disagrees” and “the paper doesn’t say” is one of the main things this project tests.

## Try it without installing anything

Download the repository using **Code → Download ZIP**, unzip it, and open [docs/demo.html](docs/demo.html) in your browser. Start with **Scope**, then switch to **Missing dataset** to see the example above. **Paraphrase** shows what happens when the wording changes but the meaning stays the same.

The demo replays 45 recorded comparisons. It uses 15 hand-written pairs of claims about three fictional studies, each run through three model and retrieval setups. To check your own paper, [run the app locally](#run-locally).

## Why use the same passages?

If you search separately for each version, changing a word can bring back a different paragraph. Then it’s hard to tell why the verdict changed.

VerdictDelta [searches for both versions](delta/retrieve.py) and combines the rankings into one list of up to five passages. It keeps the page numbers so you can read the surrounding text. BM25 is the default. You can also try character trigrams or combine the two methods with reciprocal rank fusion.

The model gets [two separate requests](delta/judge.py). Each contains one claim and the same passages in the same order. Neither request includes the other answer. The model can return **supported**, **contradicted**, or **insufficient evidence**.

You can inspect the cited sentence and the original model output side by side. For example, if the model says a paper supports a 12% improvement but the cited sentence never mentions 12%, the app flags the answer as insufficient. [Optional checks](delta/checks.py) also catch exact matches and some cases where only the reported value differs.

## What the tests showed

On the [15 claim pairs](bench/cases.py), Qwen2.5 1.5B with rank fusion and checks got **21 of 30 claims right**. A tougher way to score the same run is to count a pair only when both answers are right.

| Method | Pairs correct out of 15 |
|---|---:|
| Exact sentence matching | 4 |
| Exact matching with numeric checks | 6 |
| Qwen2.5 1.5B with citation and number validation | 6 |
| Qwen2.5 1.5B with the optional checks enabled | 9 |

The last setup missed all eight claims where the right answer was *insufficient evidence*. It called every one of them a contradiction. You can inspect the [model predictions](bench/qwen.json) and [baseline results](bench/baseline.json) for each pair.

The [SciFact](https://github.com/allenai/scifact) experiments look at two separate tasks.

- **Finding the paper.** BM25 searched 5,183 abstracts. For 165 of the 188 development claims with annotated evidence (87.8%), at least one relevant paper appeared in the [top five results](docs/scifact.json).
- **Reading the evidence.** In a [12-claim pilot](docs/pilot.json), Qwen received the annotated sentence directly. After validation, it reached **66.7% accuracy (8/12)** and **83.3% contradiction recall (5/6)**. With just six claims per class, one answer makes a big difference.

The [evaluation notes](docs/evaluation.md) explain how the claims were selected and walk through a citation error. The [research notes](docs/research.md) cover the papers behind the design.

## Run locally

Use Python 3.12 and run the commands from the project folder. On Windows, you can double-click `start.cmd` to set up the environment and start the server.

<details>
<summary>Windows PowerShell setup</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

</details>

<details>
<summary>Linux or macOS setup</summary>

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

</details>

Open http://127.0.0.1:8000 and select **New audit**. Upload a paper, paste a passage, or load the example. If you don’t have a model installed yet, choose **Exact sentence baseline** to try the search. The [API docs](http://127.0.0.1:8000/docs) are available while the server is running.

### Use a local model

For **Ollama**, [install and start Ollama](https://ollama.com/download), run `ollama pull qwen2.5:7b`, then select Ollama in the app. To use a different model, set `DELTA_MODEL` before starting the app. The [adapter](delta/judge.py) connects to the local [structured output API](https://docs.ollama.com/capabilities/structured-outputs) on port 11434.

<details>
<summary>Use the same GGUF model as the recorded 1.5B runs</summary>

Download [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf). After setting up the virtual environment, stop the server with Ctrl+C. In PowerShell, adjust the download path if needed and restart the app.

```powershell
.\.venv\Scripts\python.exe -m pip install llama-cpp-python==0.3.38 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary=llama-cpp-python
$env:DELTA_GGUF = "$HOME\Downloads\qwen2.5-1.5b-instruct-q4_k_m.gguf"
.\.venv\Scripts\python.exe -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

The GGUF adapter expects Qwen2.5 Instruct with ChatML. If a compatible CPU wheel is unavailable, follow the [llama-cpp-python installation instructions](https://github.com/abetlen/llama-cpp-python).

</details>

## Reproduce the results

Run these commands with the virtual environment’s Python. On Windows, use `.\.venv\Scripts\python.exe` in place of `python` if the environment isn’t active.

```bash
python -m unittest discover -v
python -m bench.run --engine baseline
python -m bench.compare
python -m bench.demo
```

The commands above work offline. To rerun the retrieval benchmark, use the first command below. It downloads SciFact. The second runs the paired tests with your local GGUF model.

```bash
python -m bench.scifact --out runs/scifact.json
python -m bench.run --engine gguf --method bm25 --out runs/my-report.json
```

See the [pilot instructions](docs/evaluation.md#4-can-the-model-judge-a-claim-when-the-relevant-sentence-is-supplied) to rerun the 12 SciFact claims.

## Before you upload a paper

Use trusted documents with selectable text. The app accepts up to five files of 8 MB each, with a limit of 80 pages per PDF and 600,000 extracted characters in total. It can’t read scanned pages or charts, and tables sometimes get split into fragments.

Check the cited page before relying on a verdict. The model has to justify its answer with a single passage, so it can miss a qualification in another paragraph. The number check doesn’t convert units.

For private papers, keep the server on localhost and use a locally installed model. The app has no database, though the web framework may temporarily store uploads on disk. Exported reports include filenames and excerpts.
