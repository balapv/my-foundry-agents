"""Command line: Personal Voice synthesis with measure-only or duration-matching modes."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .artifacts import ArtifactIndex, adopt_from_report, describe_style, style_fields, voice_fingerprint
from .assembly import DEFAULT_AUDIO_BITRATE, READY, REVIEW_STATUS, assemble, default_output_path
from .audio import AudioError, analyze_speech, wav_duration_seconds
from .batch import DEFAULT_BATCH_MAX_ATTEMPTS, DEFAULT_BATCH_TOLERANCE, OverallStatus, SegmentStatus, run_batch
from .config import (
    ENV_SPEAKER_PROFILE_ID,
    MODEL_SOURCE_DEFAULT,
    MODEL_SOURCE_MANIFEST,
    ConfigError,
    VoiceConfig,
    load_config,
    load_dotenv_file,
    resolve_base_model,
    validate_style,
)
from .ffmpeg import ENV_FFMPEG
from .manifest import Manifest, ManifestError, load_manifest
from .matching import (
    DEFAULT_HARD_MAX_RATE,
    DEFAULT_MAX_ATTEMPTS,
    DEFAULT_QUALITY_MAX_RATE,
    Attempt,
    RateLimits,
    Status,
    SynthesizeFn,
    default_tolerance,
    match_duration,
)
from .report import JSON_REPORT, write_reports
from .synthesis import SynthesisError, create_synthesizer, synthesize_to_wav
from .timing import DEFAULT_TOLERANCE_SECONDS, compare_duration
from .trim import DEFAULT_CRF, DEFAULT_PRESET, TrimError, load_cut_list, trim

PROJECT_DIR = Path(__file__).resolve().parent.parent

BASELINE_TEXT = "This is a native voice agent in Microsoft Foundry."
BASELINE_TARGET_SECONDS = 4.0
DEFAULT_OUTPUT = PROJECT_DIR / "output" / "baseline.wav"
DEFAULT_MATCH_OUTPUT = PROJECT_DIR / "output" / "matched.wav"

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CONFIG = 2
EXIT_REWRITE_REQUIRED = 3
EXIT_NOT_CONVERGED = 4

EXIT_CODES = {
    Status.ACCEPTED: EXIT_OK,
    Status.SYNTHESIS_FAILED: EXIT_FAILED,
    Status.REWRITE_REQUIRED: EXIT_REWRITE_REQUIRED,
    Status.NOT_CONVERGED: EXIT_NOT_CONVERGED,
}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m voice_polish",
        description="Synthesize text with your Azure Speech Personal Voice. With --target-duration, fit the "
        "narration into that speaking window (never slowing it, speeding it up only within the quality limit). "
        "Without it, synthesize once and compare with --target (defaults run the Phase 1 baseline test).",
    )
    p.add_argument("--text", default=BASELINE_TEXT, help="Text to speak.")
    p.add_argument(
        "--target",
        type=float,
        default=None,
        help=f"Measure-only mode: synthesize once and compare with this target (default {BASELINE_TARGET_SECONDS}).",
    )
    p.add_argument(
        "--target-duration",
        type=float,
        default=None,
        help="Duration-matching mode: the maximum speaking window in seconds. Narration that fits is kept at "
        "1.0x (the rest is silence); longer narration is sped up to at most --max-rate.",
    )
    p.add_argument(
        "--tolerance",
        type=float,
        default=None,
        help=f"Measure-only mode: allowed +/- seconds (default {DEFAULT_TOLERANCE_SECONDS}). Duration matching: "
        "allowed overrun beyond the window (default max(0.25, 5%% of window)).",
    )
    p.add_argument("--out", type=Path, default=None, help="Output WAV path.")
    p.add_argument(
        "--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS, help="Duration matching: max synthesis attempts."
    )
    p.add_argument(
        "--max-rate",
        type=float,
        default=DEFAULT_QUALITY_MAX_RATE,
        help="Duration matching: automatic quality limit; needing a faster rate returns REWRITE_REQUIRED.",
    )
    p.add_argument(
        "--hard-max-rate",
        type=float,
        default=DEFAULT_HARD_MAX_RATE,
        help="Duration matching: safety ceiling that --max-rate may not exceed.",
    )
    p.add_argument(
        "--debug", action="store_true", help="Duration matching: keep every attempt WAV in <out>_attempts/."
    )
    return p


def _make_synthesize(config: VoiceConfig) -> SynthesizeFn:
    """Return a rate-aware synthesize callable that reuses one authenticated synthesizer."""
    synthesizer = None

    def synthesize(text: str, path: Path, rate: float | None) -> Path:
        nonlocal synthesizer
        if synthesizer is None:
            try:
                synthesizer = create_synthesizer(config)
            except Exception as exc:
                raise SynthesisError(f"Could not create the Personal Voice synthesizer: {exc}") from exc
        return synthesize_to_wav(text, path, config, synthesizer=synthesizer, rate=rate)

    return synthesize


def _profile_label(env_name: str | None = None) -> str:
    """Console label for the speaker profile; the ID itself is never printed."""
    return f"configured (from {env_name or ENV_SPEAKER_PROFILE_ID})"


def _print_config(config: VoiceConfig, text: str) -> None:
    print(f"  Endpoint:        {config.endpoint}")
    print(f"  Region:          {config.region}")
    print(f"  Base model:      {config.base_model}")
    print(f"  Speaker profile: {_profile_label()}")
    print(f"  Text:            {text}")


def _rate_label(rate: float) -> str:
    return f"{rate:.2f}x"


def _run_matching(args: argparse.Namespace, config: VoiceConfig) -> int:
    window = args.target_duration
    tolerance = default_tolerance(window) if args.tolerance is None else args.tolerance
    out = args.out or DEFAULT_MATCH_OUTPUT
    limits = RateLimits(args.max_rate, args.hard_max_rate)
    debug_dir = out.with_name(f"{out.stem}_attempts") if args.debug else None

    print("Personal Voice duration matching")
    _print_config(config, args.text)
    print(
        f"  Available window: {window:.2f}s  Overrun tolerance: +{tolerance:.2f}s  "
        f"Max rate: {limits.max_rate:.2f}x (hard limit {limits.hard_max_rate:.2f}x)  Max attempts: {args.max_attempts}"
    )

    def report(attempt: Attempt) -> None:
        spare = attempt.spare_seconds
        if spare >= 0:
            verdict = f"speech fits ({spare:.2f}s spare)"
        elif spare >= -tolerance:
            verdict = f"speech fits (overruns by {-spare:.2f}s, within tolerance)"
        else:
            verdict = f"too long (speech overruns by {-spare:.2f}s)"
        if attempt.padding_beyond_window:
            verdict += f"; trailing WAV silence {attempt.padding_beyond_window:.2f}s past the window"
        print(
            f"  Attempt {attempt.number}  Rate: {_rate_label(attempt.rate)}  "
            f"WAV: {attempt.duration_seconds:.2f}s  Speech: {attempt.speech_duration:.2f}s  Result: {verdict}"
        )

    result = match_duration(
        args.text,
        window,
        out,
        _make_synthesize(config),
        tolerance_seconds=tolerance,
        limits=limits,
        max_attempts=args.max_attempts,
        debug_dir=debug_dir,
        on_attempt=report,
    )

    def secs(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.2f}s"

    print(f"Status:             {result.status.value}")
    print(f"  Natural duration: {secs(result.natural_duration)}")
    print(f"  Available window: {window:.2f}s")
    if result.final_attempt:
        print(f"  Audio duration:   {secs(result.final_duration)} (full WAV)")
        print(f"  Speech duration:  {secs(result.speech_duration)}")
        print(f"  Leading silence:  {secs(result.leading_silence)}")
        print(f"  Trailing silence: {secs(result.trailing_silence)} (inside the WAV, after the speech)")
        print(f"  Final rate:       {_rate_label(result.final_rate)}")
    if result.status is Status.ACCEPTED:
        print(f"  Unused window:    {secs(result.unused_window)}")
        if result.padding_beyond_window:
            print(f"  Padding beyond window: {secs(result.padding_beyond_window)} (silence only; speech fits)")
        if result.overrun:
            print(f"  Speech overrun:   {secs(result.overrun)}")
    elif result.required_rate is not None:
        print(f"  Required rate:    approximately {_rate_label(result.required_rate)}")
    print(f"  Reason:           {result.reason}")
    print(f"  Attempts:         {len(result.attempts)}")
    print(f"  Output:           {result.output_path or 'none (no accepted audio; existing output left untouched)'}")
    if debug_dir is not None:
        print(f"  Attempt files:    {debug_dir}")

    if result.status is Status.SYNTHESIS_FAILED:
        print(f"SYNTHESIS FAILED: {result.reason}", file=sys.stderr)
    return EXIT_CODES[result.status]


BATCH_EXIT_CODES = {
    OverallStatus.READY: EXIT_OK,
    OverallStatus.FAILED: EXIT_FAILED,
    OverallStatus.REWRITE_REQUIRED: EXIT_REWRITE_REQUIRED,
}


def _batch_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m voice_polish batch",
        description="Synthesize every narration segment of a manifest with your Personal Voice, fitting each "
        "into its max_duration window, and write audio/<id>.wav plus synthesis-report.json/.md.",
    )
    p.add_argument("manifest", type=Path, help="Narration manifest JSON.")
    p.add_argument(
        "--out-dir", type=Path, default=None, help="Output folder (default output/<project> in the project folder)."
    )
    p.add_argument(
        "--tolerance",
        type=float,
        default=DEFAULT_BATCH_TOLERANCE,
        help="Allowed overrun beyond each window in seconds (default 0: segments abut on the timeline).",
    )
    p.add_argument(
        "--max-attempts",
        type=int,
        default=DEFAULT_BATCH_MAX_ATTEMPTS,
        help=f"Max synthesis attempts per segment (default {DEFAULT_BATCH_MAX_ATTEMPTS}).",
    )
    p.add_argument("--max-rate", type=float, default=DEFAULT_QUALITY_MAX_RATE, help="Automatic quality limit.")
    p.add_argument("--hard-max-rate", type=float, default=DEFAULT_HARD_MAX_RATE, help="Safety ceiling for --max-rate.")
    p.add_argument("--debug", action="store_true", help="Keep every attempt WAV in <out-dir>/attempts/<id>/.")
    p.add_argument(
        "--regenerate",
        action="store_true",
        help="Re-synthesize every segment instead of reusing previously accepted audio whose text and voice "
        "are unchanged.",
    )
    _add_style_arguments(p)
    return p


def _add_style_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--style",
        default=None,
        help="EXPERIMENTAL mstts:express-as style (e.g. happiness). Not documented for Personal Voice; "
        "defaults to the manifest's voice.style, else neutral synthesis. Part of the artifact fingerprint, "
        "so use a separate --out-dir.",
    )
    p.add_argument("--style-degree", type=float, default=None, help="EXPERIMENTAL styledegree (0.01-2) for --style.")


def _style_label(style: str | None, style_degree: float | None) -> str:
    return describe_style(style_fields(style, style_degree)) + (" (EXPERIMENTAL)" if style else "")


def _resolve_style(manifest: Manifest, cli_style: str | None, cli_degree: float | None) -> tuple[str | None, float | None, str]:
    """Style from --style/--style-degree or the manifest pin; a conflicting override is a ConfigError."""
    pinned = (manifest.style, manifest.style_degree)
    if cli_style is None and cli_degree is None:
        return (*pinned, "pinned by the manifest" if manifest.style else "default")
    requested = validate_style(cli_style, cli_degree)
    if manifest.style and requested != pinned:
        raise ConfigError(
            f"The manifest pins style {_style_label(*pinned)}, but {_style_label(*requested)} was requested. "
            "Edit voice.style/voice.style_degree in the manifest (or use a copy) to change it."
        )
    return (*requested, "pinned by the manifest" if manifest.style else "from --style")


def _model_source_label(source: str) -> str:
    if source == MODEL_SOURCE_MANIFEST:
        return "pinned by the manifest"
    if source == MODEL_SOURCE_DEFAULT:
        return "default"
    return f"from {source}"


def _batch_environ(manifest: Manifest) -> dict[str, str]:
    """Environment for ``load_config``, honouring the manifest's speaker-profile variable name."""
    environ = dict(os.environ)
    name = manifest.speaker_profile_id_env
    if name and name != ENV_SPEAKER_PROFILE_ID:
        value = environ.get(name, "").strip()
        if not value:
            raise ConfigError(f"The manifest reads the speaker profile ID from {name}, which is not set.")
        environ[ENV_SPEAKER_PROFILE_ID] = value
    return environ


def _run_batch_command(argv: list[str]) -> int:
    args = _batch_parser().parse_args(argv)
    if args.tolerance < 0 or args.max_attempts < 1:
        print("ERROR: --tolerance must be >= 0 and --max-attempts must be at least 1.", file=sys.stderr)
        return EXIT_CONFIG
    try:
        limits = RateLimits(args.max_rate, args.hard_max_rate)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    try:
        manifest = load_manifest(args.manifest)
    except ManifestError as exc:
        print(f"MANIFEST ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    load_dotenv_file(PROJECT_DIR / ".env")
    try:
        environ = _batch_environ(manifest)
        style, style_degree, style_source = _resolve_style(manifest, args.style, args.style_degree)
        config = load_config(environ, base_model=manifest.base_model, style=style, style_degree=style_degree)
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    _, model_source = resolve_base_model(manifest.base_model, environ)

    out_dir = args.out_dir or PROJECT_DIR / "output" / manifest.project
    print(f"Personal Voice batch synthesis: {manifest.project}")
    print(f"  Manifest:        {args.manifest}")
    print(f"  Base model:      {config.base_model} ({_model_source_label(model_source)})")
    print(f"  Style:           {_style_label(config.style, config.style_degree)} ({style_source})")
    print(f"  Speaker profile: {_profile_label(manifest.speaker_profile_id_env)}")
    print(
        f"  Segments:        {len(manifest.narration)} narration, {len(manifest.preserve)} preserve-original"
    )
    print(
        f"  Policy:          windows are maximums; 1.00x natural, speed-up to {limits.max_rate:.2f}x, "
        f"overrun +{args.tolerance:.2f}s, max {args.max_attempts} attempts"
    )
    print(f"  Output:          {out_dir}")

    voice = voice_fingerprint(config)
    artifacts, warning = ArtifactIndex.load(out_dir)
    if warning:
        print(f"  WARNING: {warning}")
    elif not artifacts.path.exists():
        adopted = adopt_from_report(out_dir, voice, JSON_REPORT)
        if adopted:
            artifacts = adopted
            print(f"  Artifacts:       adopted {len(adopted.records)} accepted WAV(s) from the previous {JSON_REPORT}")
    print(
        "  Reuse:           off (--regenerate)"
        if args.regenerate
        else f"  Reuse:           {len(artifacts.records)} recorded accepted WAV(s) eligible if unchanged"
    )

    result = run_batch(
        manifest,
        _make_synthesize(config),
        out_dir,
        limits=limits,
        tolerance_seconds=args.tolerance,
        max_attempts=args.max_attempts,
        debug=args.debug,
        log=print,
        artifacts=artifacts,
        voice=voice,
        reuse=not args.regenerate,
    )
    json_path, md_path = write_reports(result, config)

    overall = result.overall_status
    print(f"Overall status:    {overall.value}")
    print(
        f"  Accepted {result.count(SegmentStatus.ACCEPTED)} ({result.reused_count} reused), rewrite required "
        f"{result.count(SegmentStatus.REWRITE_REQUIRED) + result.count(SegmentStatus.NOT_CONVERGED)}, failed "
        f"{result.count(SegmentStatus.SYNTHESIS_FAILED)}, not processed {result.count(SegmentStatus.NOT_PROCESSED)} "
        f"of {len(result.narration)}; {result.synthesis_calls} synthesis calls"
    )
    print(f"  Report:          {md_path}")
    print(f"  Report (JSON):   {json_path}")
    if overall is OverallStatus.FAILED:
        print("BATCH FAILED: see the report's Failures section.", file=sys.stderr)
    return BATCH_EXIT_CODES[overall]


def _assemble_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m voice_polish assemble",
        description="Build the polished video: stream-copy the original video and replace its audio with the "
        "accepted Personal Voice narration (placed at each segment start), the original audio inside preserve "
        "segments, and silence elsewhere. Requires a READY Phase 3 batch; never synthesizes.",
    )
    p.add_argument("--manifest", type=Path, required=True, help="READY narration manifest JSON.")
    p.add_argument("--video", type=Path, required=True, help="Original demo MP4 (never modified).")
    p.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Phase 3 output folder with the accepted WAVs; reports are written here (default output/<project>).",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output MP4 (default <out-dir>/<manifest output_video>, or <video name>_PersonalVoice.mp4).",
    )
    p.add_argument("--ffmpeg", default=None, help=f"ffmpeg executable or its folder (else ${ENV_FFMPEG}, else PATH).")
    p.add_argument("--audio-bitrate", default=DEFAULT_AUDIO_BITRATE, help="AAC bitrate for the new audio track.")
    p.add_argument("--debug", action="store_true", help="Keep the temporary folder with intermediate audio.")
    _add_style_arguments(p)
    return p


def _run_assemble_command(argv: list[str]) -> int:
    args = _assemble_parser().parse_args(argv)
    try:
        manifest = load_manifest(args.manifest)
    except ManifestError as exc:
        print(f"MANIFEST ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    try:
        style, style_degree, style_source = _resolve_style(manifest, args.style, args.style_degree)
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    load_dotenv_file(PROJECT_DIR / ".env")
    profile = os.environ.get(manifest.speaker_profile_id_env or ENV_SPEAKER_PROFILE_ID, "").strip() or None
    model, model_source = resolve_base_model(manifest.base_model)
    out_dir = args.out_dir or PROJECT_DIR / "output" / manifest.project
    output = args.output or default_output_path(manifest, args.video, out_dir)
    print(f"Assembling {manifest.project}")
    print(f"  Manifest:      {args.manifest}")
    print(f"  Base model:    {model} ({_model_source_label(model_source)})")
    print(f"  Style:         {_style_label(style, style_degree)} ({style_source})")
    print(f"  Source video:  {args.video}")
    print(f"  Narration:     {out_dir}")
    print(f"  Output video:  {output}")

    result = assemble(
        manifest,
        args.video,
        out_dir,
        output=output,
        ffmpeg=args.ffmpeg,
        expected_speaker_profile=profile,
        expected_base_model=model,
        expected_style=style_fields(style, style_degree) or None,
        audio_bitrate=args.audio_bitrate,
        debug=args.debug,
        log=print,
    )
    report = result.report
    print(f"Status:          {result.status}" + (f" ({REVIEW_STATUS})" if result.status == READY else ""))
    for warning in report["warnings"]:
        print(f"  WARNING: {warning}")
    for error in report["errors"]:
        print(f"  ERROR: {error}", file=sys.stderr)
    if result.output:
        s = report["summary"]
        print(f"  Output:        {result.output}")
        print(
            f"  Timeline:      {s['personal_voice_clips_used']} Personal Voice clips "
            f"({s['personal_voice_narration_seconds']:.3f}s), preserved original {s['preserved_original_audio_seconds']:.3f}s, "
            f"silence {s['silence_seconds']:.3f}s"
        )
        print("  Listen and review before treating this as final (checklist in the report).")
    print(f"  Report:        {result.md_report}")
    print(f"  Report (JSON): {result.json_report}")
    return EXIT_OK if result.status == READY else EXIT_FAILED


def _trim_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m voice_polish trim",
        description="Remove frame-aligned dead/static intervals from an assembled review video (non-destructive). "
        "Video and audio are cut at the same frame boundaries; the retained frames are re-encoded once. Cuts may "
        "never touch a placed narration clip or a protected range. Never synthesizes or edits the input.",
    )
    p.add_argument("--cut-list", type=Path, required=True, help="Cut-list JSON (paths inside are relative to the project folder).")
    p.add_argument("--out-dir", type=Path, default=None, help="Folder for trim-report.json/.md (default: the output video's folder).")
    p.add_argument("--ffmpeg", default=None, help=f"ffmpeg executable or its folder (else ${ENV_FFMPEG}, else PATH).")
    p.add_argument("--crf", type=int, default=DEFAULT_CRF, help="libx264 CRF for the re-encoded video.")
    p.add_argument("--preset", default=DEFAULT_PRESET, help="libx264 preset.")
    p.add_argument("--audio-bitrate", default=DEFAULT_AUDIO_BITRATE, help="AAC bitrate for the trimmed audio track.")
    p.add_argument("--debug", action="store_true", help="Keep the temporary folder.")
    return p


def _run_trim_command(argv: list[str]) -> int:
    args = _trim_parser().parse_args(argv)
    try:
        cut_list = load_cut_list(args.cut_list)
    except TrimError as exc:
        print(f"CUT LIST ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    def resolve(value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else PROJECT_DIR / path

    input_video, output = resolve(cut_list.input_video), resolve(cut_list.output_video)
    out_dir = args.out_dir or output.parent
    print(f"Trimming {cut_list.project}")
    print(f"  Cut list:      {args.cut_list}")
    print(f"  Input video:   {input_video}")
    print(f"  Output video:  {output}")
    result = trim(
        cut_list,
        input_video=input_video,
        output=output,
        assembly_report=resolve(cut_list.assembly_report),
        out_dir=out_dir,
        ffmpeg=args.ffmpeg,
        crf=args.crf,
        preset=args.preset,
        audio_bitrate=args.audio_bitrate,
        debug=args.debug,
        log=lambda m: print(f"  {m}"),
    )
    report = result.report
    s = report["summary"]
    print(f"Status:          {result.status}" + (f" ({REVIEW_STATUS})" if result.status == READY else ""))
    for check in report["validation"]:
        print(f"  {'PASS' if check['passed'] else 'FAIL'}: {check['name']}" + (f" — {check['detail']}" if check["detail"] else ""))
    for warning in report["warnings"]:
        print(f"  WARNING: {warning}")
    for error in report["errors"]:
        print(f"  ERROR: {error}", file=sys.stderr)
    if result.output:
        print(f"  Output:        {result.output}")
        print(f"  Duration:      {s['input_duration']}s -> {s['output_duration']}s (removed {s['removed_seconds']}s)")
    print(f"  Report:        {result.md_report}")
    print(f"  Report (JSON): {result.json_report}")
    return EXIT_OK if result.status == READY else EXIT_FAILED


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] == "batch":
        return _run_batch_command(argv[1:])
    if argv and argv[0] == "assemble":
        return _run_assemble_command(argv[1:])
    if argv and argv[0] == "trim":
        return _run_trim_command(argv[1:])
    args = _parser().parse_args(argv)
    if args.target is not None and args.target_duration is not None:
        print("ERROR: use either --target (measure only) or --target-duration (matching), not both.", file=sys.stderr)
        return EXIT_CONFIG
    target = args.target_duration if args.target_duration is not None else args.target
    if (target is not None and target <= 0) or (args.tolerance is not None and args.tolerance < 0):
        print("ERROR: target duration must be > 0 and --tolerance must be >= 0.", file=sys.stderr)
        return EXIT_CONFIG
    if args.max_attempts < 1:
        print("ERROR: --max-attempts must be at least 1.", file=sys.stderr)
        return EXIT_CONFIG
    try:
        RateLimits(args.max_rate, args.hard_max_rate)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    load_dotenv_file(PROJECT_DIR / ".env")
    try:
        config = load_config()
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    if args.target_duration is not None:
        return _run_matching(args, config)

    args.target = BASELINE_TARGET_SECONDS if args.target is None else args.target
    args.tolerance = DEFAULT_TOLERANCE_SECONDS if args.tolerance is None else args.tolerance
    args.out = args.out or DEFAULT_OUTPUT

    print("Personal Voice synthesis")
    _print_config(config, args.text)

    try:
        wav_path = synthesize_to_wav(args.text, args.out, config)
        actual = wav_duration_seconds(wav_path)
    except (SynthesisError, AudioError, ValueError) as exc:
        print(f"SYNTHESIS FAILED: {exc}", file=sys.stderr)
        return EXIT_FAILED

    result = compare_duration(actual, args.target, args.tolerance)
    print(f"  Output WAV:      {wav_path}")
    print("Timing")
    print(f"  Target:          {result.target_seconds:.3f} s")
    print(f"  Actual:          {result.actual_seconds:.3f} s")
    print(f"  Delta:           {result.delta_seconds:+.3f} s ({result.delta_percent:+.1f}%)")
    print(f"  Result:          {result.verdict} (tolerance +/-{result.tolerance_seconds:.3f} s)")
    try:
        speech = analyze_speech(wav_path)
    except (AudioError, OSError):
        speech = None
    if speech is not None:
        print(
            f"  Speech:          {speech.speech_duration:.3f} s (leading silence {speech.leading_silence:.3f} s, "
            f"trailing silence {speech.trailing_silence:.3f} s; Actual is the full WAV)"
        )
    return EXIT_OK
