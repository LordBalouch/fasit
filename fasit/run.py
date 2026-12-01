"""Ask local models every task in every variant, and keep every answer.

    python -m fasit.run                     all models, one round
    python -m fasit.run qwen3:4b            one model
    python -m fasit.run --rounds 3          three rounds (seeds 1, 2, 3)
    python -m fasit.run qwen3:4b --limit 10 a quick test

Models run through Ollama on this machine (http://localhost:11434), so nothing leaves it and
nothing costs money. Answers go to `resultater/svar/<model>.jsonl`, one line per answer. A run
that stops can be started again: answers already there are skipped.

Settings that change the answers are fixed here and stored with every answer:
- qwen3 runs without its thinking mode, so every size is asked the same way and the run
  takes hours, not days. gpt-oss cannot turn reasoning off; it runs at its lowest level.
- Answers are capped at MAX_TOKENS; a capped answer is marked `cut_off`.
- The seed is the round number, and each model's own default temperature is kept, so a
  round can be repeated exactly and different rounds show how much answers vary.
"""

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .build import load
from .prompts import KEYS, render

OLLAMA = "http://localhost:11434"
RESULTS = Path(__file__).resolve().parent.parent / "resultater" / "svar"
NUM_CTX = 8192
# A cap on answer length. Small models sometimes repeat themselves forever, and without a cap
# the request never ends. No answer before the cap was set was longer than 1331 tokens.
MAX_TOKENS = 2048
TIMEOUT = 240  # the longest normal answer (2048 tokens) takes about 150 s


@dataclass(frozen=True)
class Model:
    name: str
    family: str
    size_b: float  # billions of parameters
    think: bool | str


MODELS = [
    Model("qwen3:1.7b", "qwen3", 1.7, False),
    # Not "qwen3:4b": in Ollama that tag is now the newer thinking-only 2507 model, which writes
    # its reasoning into the answer whatever `think` says. "4b-q4_K_M" is the same generation
    # as 1.7b, 8b and 14b (context length 40960; "8b" and "8b-q4_K_M" are the same file).
    Model("qwen3:4b-q4_K_M", "qwen3", 4, False),
    Model("qwen3:8b", "qwen3", 8, False),
    Model("qwen3:14b", "qwen3", 14, False),
    Model("gpt-oss:20b", "gpt-oss", 20, "low"),
]


def model(name: str) -> Model:
    for m in MODELS:
        if m.name == name:
            return m
    raise SystemExit(f"Ukjent modell {name!r}. Velg en av: {', '.join(m.name for m in MODELS)}")


def answers_path(name: str) -> Path:
    return RESULTS / (name.replace(":", "_").replace("/", "_") + ".jsonl")


def test_set_version() -> str:
    """A short hash of every prompt a model is given, stored with each answer.

    It changes only when what the model sees changes (a document, a question, an
    instruction), not when the answer key or the code around it is edited.
    """
    test_set = load()
    h = hashlib.sha256()
    for task in test_set.tasks:
        for variant in KEYS:
            h.update(render(task, test_set.document(task), variant).encode())
    return h.hexdigest()[:12]


def ask(m: Model, prompt: str, seed: int) -> dict:
    body = {
        "model": m.name,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": m.think,
        "keep_alive": "10m",
        "options": {"seed": seed, "num_ctx": NUM_CTX, "num_predict": MAX_TOKENS},
    }
    request = urllib.request.Request(
        f"{OLLAMA}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def done(path: Path) -> set[tuple[str, str, int]]:
    if not path.exists():
        return set()
    keys = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if not r.get("error"):
                keys.add((r["task_id"], r["variant"], r["round"]))
    return keys


def run(m: Model, rounds: int, limit: int | None = None) -> int:
    test_set = load()
    path = answers_path(m.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    skip = done(path)
    version = test_set_version()
    todo = [(r, task, v) for r in range(1, rounds + 1) for task in test_set.tasks for v in KEYS
            if (task.id, v, r) not in skip]  # fmt: skip
    if limit:
        todo = todo[:limit]
    print(f"{m.name}: {len(todo)} svar igjen ({len(skip)} ferdige)", flush=True)
    started = time.time()
    with path.open("a", encoding="utf-8") as out:
        for i, (rnd, task, variant) in enumerate(todo, start=1):
            prompt = render(task, test_set.document(task), variant)
            record = {"model": m.name, "task_id": task.id, "variant": variant, "round": rnd,
                      "seed": rnd, "think": m.think, "num_ctx": NUM_CTX, "max_tokens": MAX_TOKENS,
                      "test_set": version}  # fmt: skip
            t0 = time.time()
            for attempt in (1, 2):
                try:
                    reply = ask(m, prompt, rnd)
                    message = reply.get("message", {})
                    record |= {
                        "answer": message.get("content", ""),
                        "thinking_chars": len(message.get("thinking") or ""),
                        "prompt_tokens": reply.get("prompt_eval_count"),
                        "answer_tokens": reply.get("eval_count"),
                        "cut_off": reply.get("done_reason") == "length",
                        "error": None,
                    }
                    break
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                    record |= {"answer": "", "error": f"{type(e).__name__}: {e}"}
                    if attempt == 1:
                        time.sleep(5)
            record["seconds"] = round(time.time() - t0, 2)
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            if i % 50 == 0 or i == len(todo):
                rate = (time.time() - started) / i
                print(f"  {m.name}: {i}/{len(todo)}, {rate:.1f} s per svar, "
                      f"ca. {rate * (len(todo) - i) / 60:.0f} min igjen", flush=True)  # fmt: skip
    return len(todo)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("models", nargs="*", help="modeller (standard: alle)")
    parser.add_argument("--rounds", type=int, default=1)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args(argv)
    chosen = [model(n) for n in args.models] or MODELS
    for m in chosen:
        run(m, args.rounds, args.limit)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
