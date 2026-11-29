"""Personal Voice expressiveness experiment: the same five lines with several base models.

Natural rate only: no duration matching, prosody, style cues, normalization or text changes.
Reuses the production config and synthesis code unchanged; writes only to output/expressiveness-eval/.

    .venv\\Scripts\\python.exe experiments\\expressiveness_eval.py
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import sys
import wave
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from voice_polish.config import ConfigError, load_config, load_dotenv_file  # noqa: E402
from voice_polish.ssml import build_personal_voice_ssml  # noqa: E402
from voice_polish.synthesis import SynthesisError, create_synthesizer, synthesize_to_wav  # noqa: E402

OUTPUT_DIR = PROJECT_DIR / "output"
EVAL_DIR = OUTPUT_DIR / "expressiveness-eval"
BASELINE_MODEL = "DragonLatestNeural"
MODELS = ("DragonLatestNeural", "DragonHDOmniLatestNeural", "MAI-Voice-2")

LINES = (
    ("E01", "customer empathy", "natural, empathetic and conversational; not dramatic",
     "Their flight tomorrow is canceled, they're traveling with family, and they simply want help."),
    ("E02", "demo transition", "confident with slight anticipation; not promotional",
     "Let's see it in action."),
    ("E03", "recommendation explanation", "clear, confident and explanatory",
     "The agent selected CT226 because it keeps all four travelers together in Economy Plus and avoids a connection."),
    ("E04", "key takeaway", "deliberate and thoughtful, with the first sentence setting up the second",
     "What's interesting isn't that AI can speak. It's that the agent brings together customer context, "
     "company policy, and live business systems in a natural, real-time conversation."),
    ("E05", "closing", "warm, relaxed and natural",
     "Thanks for watching."),
)  # fmt: skip

SSML_NS = {"s": "http://www.w3.org/2001/10/synthesis", "mstts": "http://www.w3.org/2001/mstts"}


def snapshot_production() -> dict[str, str]:
    """SHA-256 of every file under output/ outside this experiment (production artifacts)."""
    hashes = {}
    for path in sorted(OUTPUT_DIR.rglob("*")):
        if path.is_file() and EVAL_DIR not in path.parents:
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
            hashes[path.relative_to(OUTPUT_DIR).as_posix()] = digest.hexdigest()
    return hashes


def inspect_ssml(ssml: str) -> dict:
    """What the request actually asks for: voice name, speaker profile, spoken text, extra markup."""
    root = ET.fromstring(ssml)
    voice = root.find("s:voice", SSML_NS)
    embedding = voice.find("mstts:ttsembedding", SSML_NS)
    return {
        "voice_name": voice.get("name"),
        "speaker_profile_id": embedding.get("speakerProfileId"),
        "spoken_text": embedding.text,
        "extra_elements": [child.tag for child in embedding],  # prosody/style/break would appear here
    }


def inspect_wav(path: Path) -> dict:
    with wave.open(str(path), "rb") as handle:
        frames = handle.getnframes()
        rate = handle.getframerate()
        info = {
            "duration_seconds": round(frames / rate, 3),
            "sample_rate": rate,
            "channels": handle.getnchannels(),
            "bits_per_sample": handle.getsampwidth() * 8,
            "frames": frames,
        }
        data = handle.readframes(frames)
    width = info["bits_per_sample"] // 8
    peak = max(
        (abs(int.from_bytes(data[i : i + width], "little", signed=True)) for i in range(0, len(data), width)),
        default=0,
    )
    info["peak_sample"] = peak
    info["non_empty_audio"] = frames > 0 and peak > 0
    return info


def main() -> int:
    load_dotenv_file(PROJECT_DIR / ".env")
    try:
        base_config = load_config()
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return 2

    before = snapshot_production()
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    synthesizer = create_synthesizer(base_config)  # one Entra-authenticated synthesizer; voice comes from SSML
    results, model_status = [], {}

    for model in MODELS:
        config = dataclasses.replace(base_config, base_model=model)
        model_errors = []
        for test_id, purpose, delivery, text in LINES:
            filename = f"{test_id}_{model}.wav"
            path = EVAL_DIR / filename
            ssml = build_personal_voice_ssml(text, config.speaker_profile_id, model)  # rate=None: natural
            request = inspect_ssml(ssml)
            entry = {
                "test_id": test_id,
                "purpose": purpose,
                "desired_delivery": delivery,
                "model": model,
                "text": text,
                "output": filename,
                "request": {**request, "rate": None, "style": None},
                "text_unchanged": request["spoken_text"] == text,
            }
            print(f"{test_id} {model:<26}", end=" ", flush=True)
            tmp = path.with_suffix(".wav.part")
            try:
                synthesize_to_wav(text, tmp, config, synthesizer=synthesizer, rate=None)
                tmp.replace(path)
                entry.update(status="SUCCEEDED", **inspect_wav(path))
                print(f"OK {entry['duration_seconds']:.3f}s")
            except SynthesisError as exc:
                tmp.unlink(missing_ok=True)
                path.unlink(missing_ok=True)  # never leave a stale take from an earlier run
                entry.update(status="FAILED", error=str(exc), output=None)
                model_errors.append(str(exc))
                print(f"FAILED: {exc}")
            results.append(entry)
        ok = sum(1 for r in results if r["model"] == model and r["status"] == "SUCCEEDED")
        model_status[model] = {
            "succeeded": ok,
            "failed": len(LINES) - ok,
            "status": "SUPPORTED" if ok == len(LINES) else ("UNSUPPORTED" if ok == 0 else "PARTIAL"),
            "errors": sorted(set(model_errors)),
        }

    after = snapshot_production()
    succeeded = [r for r in results if r["status"] == "SUCCEEDED"]
    validation = {
        "successful_wavs_readable": all(r.get("frames") is not None for r in succeeded),
        "successful_wavs_non_empty": all(r.get("non_empty_audio") for r in succeeded),
        "personal_voice_speaker_profile_used": all(
            r["request"]["speaker_profile_id"] == base_config.speaker_profile_id for r in results
        ),
        "requested_voice_is_the_evaluated_base_model": all(r["request"]["voice_name"] == r["model"] for r in results),
        "no_fallback_voice": "Each request names only the evaluated base model with the speaker profile; failures "
        "raise an error and produce no WAV, and nothing is retried with another voice.",
        "text_unchanged": all(r["text_unchanged"] for r in results),
        "no_duration_matching_or_markup": all(
            r["request"]["rate"] is None and not r["request"]["extra_elements"] for r in results
        ),
        "production_artifacts_unchanged": before == after,
        "production_files_checked": len(before),
    }
    report = {
        "experiment": "personal-voice-expressiveness",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "baseline_model": BASELINE_MODEL,
        "speaker_profile_id": base_config.speaker_profile_id,
        "endpoint": base_config.endpoint,
        "region": base_config.region,
        "output_format": "Riff24Khz16BitMonoPcm",
        "method": "natural rate; no duration matching, speed change, text rewrite, normalization, pitch, volume, "
        "pauses or style cues",
        "scoring": "none; requires human listening",
        "models": model_status,
        "results": results,
        "validation": validation,
    }
    (EVAL_DIR / "comparison.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (EVAL_DIR / "comparison.md").write_text(render_markdown(report), encoding="utf-8")
    print(f"\nReport: {EVAL_DIR / 'comparison.md'}")
    for model, status in model_status.items():
        print(f"  {model:<26} {status['status']} ({status['succeeded']}/{len(LINES)})")
    print("Validation: " + ", ".join(f"{k}={v}" for k, v in validation.items() if isinstance(v, (bool, int))))
    return 0 if succeeded and validation["production_artifacts_unchanged"] else 1


def render_markdown(report: dict) -> str:
    models = list(report["models"])
    lines = [
        "# Personal Voice expressiveness comparison",
        "",
        f"Generated {report['generated_at']}. Speaker profile `{report['speaker_profile_id']}`, "
        f"{report['output_format']}. Baseline (production) model: `{report['baseline_model']}`.",
        "",
        f"Method: {report['method']}. No model is scored or ranked; choose by listening.",
        "",
        "## Models",
        "",
        "| Model | Status | Generated | Error |",
        "|---|---|---|---|",
    ]
    for model, status in report["models"].items():
        error = "<br>".join(e.replace("|", "&#124;") for e in status["errors"]) or "—"
        total = status["succeeded"] + status["failed"]
        lines.append(f"| `{model}` | {status['status']} | {status['succeeded']}/{total} | {error} |")
    lines += [
        "",
        "## Durations (seconds, natural rate)",
        "",
        "| Test | " + " | ".join(f"`{m}`" for m in models) + " |",
        "|---|" + "---|" * len(models),
    ]
    by_key = {(r["test_id"], r["model"]): r for r in report["results"]}
    for test_id, *_ in LINES:
        cells = []
        for m in models:
            r = by_key[(test_id, m)]
            cells.append(f"{r['duration_seconds']:.3f}" if r["status"] == "SUCCEEDED" else "FAILED")
        lines.append(f"| {test_id} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Files",
        "",
        "| Test | Model | Status | Duration | Sample rate | Channels | File |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in report["results"]:
        if r["status"] == "SUCCEEDED":
            detail = f"{r['duration_seconds']:.3f}s | {r['sample_rate']} Hz | {r['channels']} | {r['output']}"
        else:
            detail = "— | — | — | —"
        lines.append(f"| {r['test_id']} | `{r['model']}` | {r['status']} | {detail} |")
    lines += ["", "## Test lines", ""]
    for test_id, purpose, delivery, text in LINES:
        lines += [f"**{test_id} — {purpose}.** Desired delivery: {delivery}.", "", f"> {text}", ""]
    lines += ["## Validation", ""]
    for key, value in report["validation"].items():
        mark = ("PASS " if value else "FAIL ") if isinstance(value, bool) else ""
        lines.append(f"- {mark}{key.replace('_', ' ')}: {value}")
    lines += ["", "## Listening notes", "", "_To be filled in by a human listener._", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse

    # No options; parsing makes --help (or a typo) print usage instead of re-synthesizing everything.
    argparse.ArgumentParser(
        description="Synthesize the five evaluation lines with each Personal Voice base model "
        f"into {EVAL_DIR.relative_to(PROJECT_DIR)} (overwrites the previous takes). See experiments/README.md."
    ).parse_args()
    raise SystemExit(main())
