from __future__ import annotations

import argparse
import json
import time

from .settings import load_ragas_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe configured RAGAS APIs without business data")
    parser.add_argument("--target", choices=("judge", "dataset", "embedding"), required=True)
    parser.add_argument("--max-tokens", type=int, default=256)
    args = parser.parse_args(argv)
    settings = load_ragas_settings()
    settings.validate_remote(require_embedding=args.target == "embedding")
    configured = {
        "judge": settings.judge,
        "dataset": settings.dataset_generator,
        "embedding": settings.embedding,
    }[args.target]
    configured.validate(f"RAGAS {args.target}")
    from openai import OpenAI

    client = OpenAI(
        api_key=configured.api_key,
        base_url=configured.base_url,
        timeout=60,
        max_retries=0,
    )
    started = time.perf_counter()
    if args.target == "embedding":
        response = client.embeddings.create(model=configured.model, input=["RAGAS API probe"])
        payload = {
            "target": args.target,
            "model": configured.model,
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "dimensions": len(response.data[0].embedding),
        }
    else:
        response = client.chat.completions.create(
            model=configured.model,
            temperature=0,
            max_tokens=args.max_tokens,
            messages=[{
                "role": "user",
                "content": 'Return JSON only: {"status":"ok","items":[1,2,3]}',
            }],
        )
        content = response.choices[0].message.content or ""
        payload = {
            "target": args.target,
            "model": configured.model,
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "finish_reason": response.choices[0].finish_reason,
            "content_length": len(content),
            "nonempty": bool(content.strip()),
        }
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
