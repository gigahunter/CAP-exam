from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

from transcode_listening import (
    MAX_AUDIO_BYTES,
    ffprobe_duration_sec,
    resolve_safe_output_path,
    sha256_bytes_and_digest,
    validate_audio_size,
    verify_ffmpeg_available,
)
from validate_qbank import parse_audio_path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_QUESTIONS_DIR = REPO_ROOT / "data" / "questions" / "english"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / ".staging_tts"

DEFAULT_GOOGLE_VOICE_MALE = "en-US-Chirp3-HD-Charon"
DEFAULT_GOOGLE_VOICE_FEMALE = "en-US-Chirp3-HD-Kore"
DEFAULT_GOOGLE_VOICE_NARRATOR = "en-US-Chirp3-HD-Leda"
DEFAULT_AZURE_VOICE_MALE = "en-US-GuyNeural"
DEFAULT_AZURE_VOICE_FEMALE = "en-US-JennyNeural"
DEFAULT_AZURE_VOICE_NARRATOR = "en-US-AriaNeural"

DEFAULT_SPEAKING_RATE = 0.95
DEFAULT_TURN_GAP_SEC = 0.4
DEFAULT_QUESTION_GAP_SEC = 1.0
DEFAULT_REPEAT_GAP_SEC = 2.0
DEFAULT_TAIL_SILENCE_P12_SEC = 5.0
DEFAULT_TAIL_SILENCE_P3_SEC = 6.0

GOOGLE_TTS_ENDPOINT = "https://texttospeech.googleapis.com/v1/text:synthesize"
AZURE_REGION_RE = re.compile(r"^[a-z0-9-]+$")
BUNDLE_VERSION_RE = re.compile(r"^[a-z0-9.\-_]+$")
QUESTION_ID_RE = re.compile(r"^english-(\d{3})-(1(?:0[1-9]|1[0-9]|2[01]))$")
SPEAKER_LINE_RE = re.compile(
    r"^(Boy|Girl|Host|Man 1|Man 2|Man|Woman|Question):\s*(.+)$"
)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
SCRIPT_MARKER = "【播放內容】"

SPEAKER_ROLE_MAP = {
    "Boy": "male",
    "Host": "male",
    "Man": "male",
    "Man 1": "male",
    "Girl": "female",
    "Woman": "female",
    "Man 2": "narrator",
    "Question": "question",
}


def validate_source(source: str) -> str:
    if source != "synthetic":
        raise ValueError(
            f"tts_listening.py 僅允許產出 source='synthetic'（收到：{source!r}）"
        )
    return source


def validate_bundle_version(bundle_version: str) -> str:
    if (
        not bundle_version
        or ".." in bundle_version
        or "/" in bundle_version
        or "\\" in bundle_version
    ):
        raise ValueError(f"不安全的 bundleVersion：{bundle_version!r}")
    if not BUNDLE_VERSION_RE.match(bundle_version):
        raise ValueError(f"bundleVersion 格式不符：{bundle_version!r}")
    if "official" in bundle_version:
        raise ValueError(f"TTS bundleVersion 禁止包含 official：{bundle_version!r}")
    if bundle_version.startswith("cap-audio-") or bundle_version.startswith("synthetic-"):
        raise ValueError(
            f"請傳入純版本號（例如 2026.12.30.1），工具會自動加上 cap-audio-synthetic- 前綴：{bundle_version!r}"
        )
    return bundle_version


def validate_question_id(question_id: str, year: int) -> int:
    if "official" in question_id:
        raise ValueError(f"非法的聽力題號：{question_id!r}")
    match = QUESTION_ID_RE.match(question_id)
    if not match:
        raise ValueError(
            f"question_id 格式須為 english-{{year}}-101..121（收到：{question_id!r}）"
        )
    parsed_year = int(match.group(1))
    if parsed_year != year:
        raise ValueError(
            f"question_id 年度 ({parsed_year}) 與 --year ({year}) 不符：{question_id}"
        )
    return int(match.group(2))


def build_release_tag(bundle_version: str) -> str:
    return f"cap-audio-synthetic-{validate_bundle_version(bundle_version)}"


def build_output_filename(question_id: str) -> str:
    if "official" in question_id or not QUESTION_ID_RE.match(question_id):
        raise ValueError(f"無法建立 synthetic 輸出檔名：{question_id!r}")
    return f"audio-synthetic-{question_id}.m4a"


def build_manifest_path(bundle_version: str, question_id: str) -> str:
    release_tag = build_release_tag(bundle_version)
    filename = build_output_filename(question_id)
    manifest_path = f"{release_tag}/{filename}"
    validate_synthetic_output_guard(
        manifest_path,
        {
            "source": "synthetic",
            "subject": "english",
            "year": int(question_id.split("-")[1]),
        },
    )
    return manifest_path


def validate_synthetic_output_guard(manifest_path: str, entry: dict[str, Any]) -> None:
    if "audio-official-" in manifest_path:
        raise ValueError(f"TTS 產線嚴禁輸出 audio-official- 路徑：{manifest_path}")
    if entry.get("source") != "synthetic":
        raise ValueError(
            f"TTS 產線強制 source='synthetic'（收到：{entry.get('source')!r}）"
        )
    parsed = parse_audio_path(manifest_path)
    if parsed is None:
        raise ValueError(f"validate_qbank.parse_audio_path 拒收路徑：{manifest_path}")
    release_tag = parsed.get("releaseTag") or ""
    if not release_tag.startswith("cap-audio-synthetic-"):
        raise ValueError(
            f"TTS 產線強制使用 cap-audio-synthetic- tag（收到：{manifest_path}）"
        )
    if parsed["source"] != "synthetic":
        raise ValueError(
            f"路徑前綴與 synthetic 不一致：{manifest_path} (parsed={parsed['source']!r})"
        )
    if entry.get("subject") != parsed["subject"] or entry.get("year") != parsed["year"]:
        raise ValueError(
            f"metadata subject/year 與路徑不符：{manifest_path} ({entry.get('subject')}, {entry.get('year')})"
        )


def normalize_text(text: str) -> str:
    normalized = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2014", " - ")
    )
    return re.sub(r"[ \t]+", " ", normalized).strip()


def escape_ssml_text(text: str) -> str:
    return escape(normalize_text(text))


def _is_chinese_prompt_block(block: str) -> bool:
    if not CJK_RE.search(block):
        return False
    return (
        block.startswith("（請")
        or block.startswith("請選出")
        or (block.startswith("（") and block.endswith("）"))
    )


def extract_listening_script(stem_md: str) -> list[dict[str, str]]:
    if SCRIPT_MARKER not in stem_md:
        raise ValueError(f"stemMd 缺少 {SCRIPT_MARKER} 標記")
    raw_body = stem_md.split(SCRIPT_MARKER, 1)[1].replace("\r\n", "\n").lstrip("\n")
    blocks = [b.strip() for b in re.split(r"\n\s*\n", raw_body) if b.strip()]
    script_blocks = [b for b in blocks if not _is_chinese_prompt_block(b)]

    turns: list[dict[str, str]] = []
    for block in script_blocks:
        for raw_line in block.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            match = SPEAKER_LINE_RE.match(line)
            if match:
                speaker = match.group(1)
                text = normalize_text(match.group(2))
                role = SPEAKER_ROLE_MAP[speaker]
            else:
                speaker = ""
                text = normalize_text(line)
                role = "narrator"
            if text:
                turns.append({"speaker": speaker, "role": role, "text": text})

    if not turns:
        raise ValueError(f"{SCRIPT_MARKER} 區段清洗後無可合成內容")
    return turns


def resolve_voice(role: str, voices: dict[str, str]) -> str:
    if role == "male":
        return voices["male"]
    if role == "female":
        return voices["female"]
    return voices["narrator"]


def build_turn_ssml(
    text: str,
    *,
    provider: str,
    voice: str,
    speaking_rate: float,
) -> str:
    if speaking_rate <= 0 or speaking_rate > 4.0:
        raise ValueError(f"speaking_rate 超出合理範圍：{speaking_rate}")
    escaped = escape_ssml_text(text)
    if provider == "google":
        return f"<speak>{escaped}</speak>"
    if provider == "azure":
        delta_pct = int(round((speaking_rate - 1.0) * 100))
        safe_voice = escape_ssml_text(voice)
        return (
            "<speak version='1.0' xml:lang='en-US'>"
            f"<voice name='{safe_voice}'>"
            f"<prosody rate='{delta_pct:+d}%'>{escaped}</prosody>"
            "</voice></speak>"
        )
    raise ValueError(f"不支援的 provider：{provider!r}")


def _scrub_secret(message: str, secret: str) -> str:
    if secret and secret in message:
        return message.replace(secret, "[REDACTED]")
    return message


def _require_env(var_name: str, provider_label: str) -> str:
    value = os.environ.get(var_name, "").strip()
    if not value:
        raise RuntimeError(
            f"缺少環境變數 {var_name}（{provider_label}）。"
            f"請於本地終端設定後重試（嚴禁寫入程式碼或 CI Secrets）。"
        )
    return value


def synthesize_turn_google(
    ssml: str,
    *,
    voice: str,
    speaking_rate: float,
    api_key: str,
    opener: Callable[..., Any] = urlopen,
) -> bytes:
    if not api_key:
        raise ValueError("Google TTS API key 不可為空")
    payload = json.dumps(
        {
            "input": {"ssml": ssml},
            "voice": {"languageCode": "en-US", "name": voice},
            "audioConfig": {
                "audioEncoding": "LINEAR16",
                "speakingRate": speaking_rate,
            },
        }
    ).encode("utf-8")
    req = Request(
        GOOGLE_TTS_ENDPOINT,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
        },
        method="POST",
    )
    try:
        with opener(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        raise RuntimeError(
            f"Google TTS HTTP {exc.code}：{_scrub_secret(str(exc.reason), api_key)}"
        ) from None
    except URLError as exc:
        raise RuntimeError(
            f"Google TTS 連線失敗：{_scrub_secret(str(exc.reason), api_key)}"
        ) from None

    audio_b64 = data.get("audioContent")
    if not isinstance(audio_b64, str) or not audio_b64:
        raise RuntimeError("Google TTS 回應缺少 audioContent")
    return base64.b64decode(audio_b64)


def synthesize_turn_azure(
    ssml: str,
    *,
    speech_key: str,
    region: str,
    opener: Callable[..., Any] = urlopen,
) -> bytes:
    if not speech_key:
        raise ValueError("Azure Speech key 不可為空")
    if not AZURE_REGION_RE.match(region):
        raise ValueError(f"非法的 Azure Speech region：{region!r}")
    endpoint = f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
    req = Request(
        endpoint,
        data=ssml.encode("utf-8"),
        headers={
            "Ocp-Apim-Subscription-Key": speech_key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm",
            "User-Agent": "cap-exam-tts",
        },
        method="POST",
    )
    try:
        with opener(req, timeout=60) as resp:
            audio_bytes = resp.read()
    except HTTPError as exc:
        raise RuntimeError(
            f"Azure Speech HTTP {exc.code}：{_scrub_secret(str(exc.reason), speech_key)}"
        ) from None
    except URLError as exc:
        raise RuntimeError(
            f"Azure Speech 連線失敗：{_scrub_secret(str(exc.reason), speech_key)}"
        ) from None

    if not audio_bytes:
        raise RuntimeError("Azure Speech 回應為空")
    return audio_bytes


def tail_silence_for_question(qnum: int, p12_sec: float, p3_sec: float) -> float:
    return p12_sec if 101 <= qnum <= 111 else p3_sec


def build_concat_sequence(
    turn_files: list[Path],
    turn_roles: list[str],
    *,
    turn_gap_sec: float,
    question_gap_sec: float,
    repeat_gap_sec: float,
    tail_silence_sec: float,
) -> list[tuple[str, Any]]:
    if len(turn_files) != len(turn_roles) or not turn_files:
        raise ValueError("turn_files 與 turn_roles 長度須一致且非空")

    single_pass: list[tuple[str, Any]] = []
    for idx, turn_file in enumerate(turn_files):
        single_pass.append(("turn", turn_file))
        if idx + 1 < len(turn_files):
            gap = question_gap_sec if turn_roles[idx + 1] == "question" else turn_gap_sec
            if gap > 0:
                single_pass.append(("silence", gap))

    sequence: list[tuple[str, Any]] = list(single_pass)
    if repeat_gap_sec > 0:
        sequence.append(("silence", repeat_gap_sec))
    sequence.extend(single_pass)
    if tail_silence_sec > 0:
        sequence.append(("silence", tail_silence_sec))
    return sequence


def build_ffmpeg_filtergraph(
    sequence: list[tuple[str, Any]],
) -> tuple[list[Path], str]:
    unique_files: list[Path] = []
    file_index: dict[Path, int] = {}
    usage_counts: dict[int, int] = {}

    for kind, value in sequence:
        if kind == "turn":
            p = Path(value)
            if p not in file_index:
                file_index[p] = len(unique_files)
                unique_files.append(p)
            idx = file_index[p]
            usage_counts[idx] = usage_counts.get(idx, 0) + 1

    filter_parts: list[str] = []
    next_label: dict[int, int] = {i: 0 for i in range(len(unique_files))}
    for i in range(len(unique_files)):
        count = usage_counts[i]
        norm = f"[{i}:a]aresample=24000,aformat=sample_fmts=fltp:channel_layouts=mono,asetpts=N/SR/TB"
        if count == 1:
            filter_parts.append(f"{norm}[t{i}_0]")
        else:
            split_labels = "".join(f"[t{i}_{j}]" for j in range(count))
            filter_parts.append(f"{norm},asplit={count}{split_labels}")

    concat_labels: list[str] = []
    silence_idx = 0
    for kind, value in sequence:
        if kind == "turn":
            i = file_index[Path(value)]
            j = next_label[i]
            next_label[i] = j + 1
            concat_labels.append(f"[t{i}_{j}]")
        else:
            duration = float(value)
            label = f"[s{silence_idx}]"
            silence_idx += 1
            filter_parts.append(
                f"anullsrc=r=24000:cl=mono,atrim=duration={duration:.3f},asetpts=N/SR/TB{label}"
            )
            concat_labels.append(label)

    filter_parts.append(
        f"{''.join(concat_labels)}concat=n={len(concat_labels)}:v=0:a=1[out]"
    )
    return unique_files, ";".join(filter_parts)


def stitch_turns_with_ffmpeg(sequence: list[tuple[str, Any]], dst_path: Path) -> float:
    unique_files, filter_complex = build_ffmpeg_filtergraph(sequence)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y"]
    for file_path in unique_files:
        cmd.extend(["-i", str(file_path)])
    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-ac",
            "1",
            "-ar",
            "44100",
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            "-movflags",
            "+faststart",
            str(dst_path),
        ]
    )
    subprocess.run(cmd, check=True, capture_output=True)
    return ffprobe_duration_sec(dst_path)


def load_questions_by_id(year: int, questions_dir: Path = DEFAULT_QUESTIONS_DIR) -> dict[str, dict[str, Any]]:
    json_path = questions_dir / f"{year}.json"
    if not json_path.is_file():
        raise FileNotFoundError(f"找不到題庫檔：{json_path}")
    doc = json.loads(json_path.read_text(encoding="utf-8"))
    return {q["id"]: q for q in doc.get("questions", [])}


def _default_voices(provider: str, args: argparse.Namespace | None = None) -> dict[str, str]:
    if provider == "google":
        return {
            "male": getattr(args, "google_voice_male", DEFAULT_GOOGLE_VOICE_MALE),
            "female": getattr(args, "google_voice_female", DEFAULT_GOOGLE_VOICE_FEMALE),
            "narrator": getattr(args, "google_voice_narrator", DEFAULT_GOOGLE_VOICE_NARRATOR),
        }
    if provider == "azure":
        return {
            "male": getattr(args, "azure_voice_male", DEFAULT_AZURE_VOICE_MALE),
            "female": getattr(args, "azure_voice_female", DEFAULT_AZURE_VOICE_FEMALE),
            "narrator": getattr(args, "azure_voice_narrator", DEFAULT_AZURE_VOICE_NARRATOR),
        }
    raise ValueError(f"不支援的 provider：{provider!r}")


def _build_env_turn_synthesizer(provider: str, speaking_rate: float) -> Callable[[str, str, str], bytes]:
    if provider == "google":
        api_key = _require_env("GOOGLE_TTS_API_KEY", "Google Cloud TTS")

        def _synth(text: str, role: str, voice: str) -> bytes:
            ssml = build_turn_ssml(text, provider="google", voice=voice, speaking_rate=speaking_rate)
            return synthesize_turn_google(ssml, voice=voice, speaking_rate=speaking_rate, api_key=api_key)

        return _synth

    if provider == "azure":
        speech_key = _require_env("AZURE_SPEECH_KEY", "Azure AI Speech")
        region = _require_env("AZURE_SPEECH_REGION", "Azure AI Speech")
        if not AZURE_REGION_RE.match(region):
            raise ValueError(f"非法的 Azure Speech region：{region!r}")

        def _synth(text: str, role: str, voice: str) -> bytes:
            ssml = build_turn_ssml(text, provider="azure", voice=voice, speaking_rate=speaking_rate)
            return synthesize_turn_azure(ssml, speech_key=speech_key, region=region)

        return _synth

    raise ValueError(f"不支援的 provider：{provider!r}")


def synthesize_questions(
    *,
    year: int,
    question_ids: list[str],
    provider: str,
    bundle_version: str,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    manifest_out: Path | None = None,
    questions_dir: Path = DEFAULT_QUESTIONS_DIR,
    voices: dict[str, str] | None = None,
    speaking_rate: float = DEFAULT_SPEAKING_RATE,
    turn_gap_sec: float = DEFAULT_TURN_GAP_SEC,
    question_gap_sec: float = DEFAULT_QUESTION_GAP_SEC,
    repeat_gap_sec: float = DEFAULT_REPEAT_GAP_SEC,
    tail_silence_p12_sec: float = DEFAULT_TAIL_SILENCE_P12_SEC,
    tail_silence_p3_sec: float = DEFAULT_TAIL_SILENCE_P3_SEC,
    turn_synthesizer: Callable[[str, str, str], bytes] | None = None,
    stitcher: Callable[[list[tuple[str, Any]], Path], float] = stitch_turns_with_ffmpeg,
) -> dict[str, dict[str, Any]]:
    validate_bundle_version(bundle_version)
    if not question_ids:
        raise ValueError("question_ids 不可為空")
    resolved_voices = voices if voices is not None else _default_voices(provider)
    q_map = load_questions_by_id(year, questions_dir=questions_dir)
    synth = (
        turn_synthesizer
        if turn_synthesizer is not None
        else _build_env_turn_synthesizer(provider, speaking_rate)
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_entries: dict[str, dict[str, Any]] = {}

    for qid in question_ids:
        qnum = validate_question_id(qid, year)
        if qid not in q_map:
            raise KeyError(f"題庫中找不到題目：{qid}")
        question = q_map[qid]
        if question.get("sectionNumber") != 2:
            raise ValueError(f"非聽力題（sectionNumber != 2）：{qid}")

        turns = extract_listening_script(question["stemMd"])
        filename = build_output_filename(qid)
        dst_path = resolve_safe_output_path(output_dir, filename)
        manifest_path = build_manifest_path(bundle_version, qid)

        with tempfile.TemporaryDirectory() as tmp_dir:
            turn_files: list[Path] = []
            turn_roles: list[str] = []
            for idx, turn in enumerate(turns):
                voice = resolve_voice(turn["role"], resolved_voices)
                wav_bytes = synth(turn["text"], turn["role"], voice)
                wav_path = Path(tmp_dir) / f"turn_{idx:02d}.wav"
                wav_path.write_bytes(wav_bytes)
                turn_files.append(wav_path)
                turn_roles.append(turn["role"])

            tail_sec = tail_silence_for_question(qnum, tail_silence_p12_sec, tail_silence_p3_sec)
            sequence = build_concat_sequence(
                turn_files,
                turn_roles,
                turn_gap_sec=turn_gap_sec,
                question_gap_sec=question_gap_sec,
                repeat_gap_sec=repeat_gap_sec,
                tail_silence_sec=tail_sec,
            )
            duration_sec = stitcher(sequence, dst_path)

        sha256_hex, size_bytes = sha256_bytes_and_digest(dst_path)
        try:
            validate_audio_size(size_bytes, dst_path)
        except ValueError:
            if dst_path.exists():
                dst_path.unlink()
            raise

        entry = {
            "id": f"audio-synthetic-{qid}",
            "path": manifest_path,
            "ownerType": "question",
            "ownerId": qid,
            "kind": "audio",
            "source": "synthetic",
            "subject": "english",
            "year": year,
            "sha256": sha256_hex,
            "bytes": size_bytes,
            "durationSec": round(duration_sec, 2),
        }
        validate_synthetic_output_guard(manifest_path, entry)
        manifest_entries[manifest_path] = entry

    if manifest_out is not None:
        manifest_out.parent.mkdir(parents=True, exist_ok=True)
        with manifest_out.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest_entries, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")

    return manifest_entries


def _parse_question_ids(raw: str) -> list[str]:
    ids = [token.strip() for token in raw.split(",") if token.strip()]
    if not ids:
        raise ValueError("--question-ids 不可為空")
    return ids


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="會考英語聽力 TTS synthetic 備援合成 CLI（Google Cloud TTS 主 + Azure Speech 後備）"
    )
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--question-ids", required=True)
    parser.add_argument("--provider", choices=("google", "azure"), default="google")
    parser.add_argument("--source", default="synthetic")
    parser.add_argument("--google-voice-male", default=DEFAULT_GOOGLE_VOICE_MALE)
    parser.add_argument("--google-voice-female", default=DEFAULT_GOOGLE_VOICE_FEMALE)
    parser.add_argument("--google-voice-narrator", default=DEFAULT_GOOGLE_VOICE_NARRATOR)
    parser.add_argument("--azure-voice-male", default=DEFAULT_AZURE_VOICE_MALE)
    parser.add_argument("--azure-voice-female", default=DEFAULT_AZURE_VOICE_FEMALE)
    parser.add_argument("--azure-voice-narrator", default=DEFAULT_AZURE_VOICE_NARRATOR)
    parser.add_argument("--speaking-rate", type=float, default=DEFAULT_SPEAKING_RATE)
    parser.add_argument("--turn-gap-sec", type=float, default=DEFAULT_TURN_GAP_SEC)
    parser.add_argument("--question-gap-sec", type=float, default=DEFAULT_QUESTION_GAP_SEC)
    parser.add_argument("--repeat-gap-sec", type=float, default=DEFAULT_REPEAT_GAP_SEC)
    parser.add_argument("--tail-silence-p12-sec", type=float, default=DEFAULT_TAIL_SILENCE_P12_SEC)
    parser.add_argument("--tail-silence-p3-sec", type=float, default=DEFAULT_TAIL_SILENCE_P3_SEC)
    parser.add_argument("--bundle-version", required=True)
    parser.add_argument("--questions-dir", type=Path, default=DEFAULT_QUESTIONS_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--manifest-out", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        validate_source(args.source)
        validate_bundle_version(args.bundle_version)
        question_ids = _parse_question_ids(args.question_ids)
        voices = _default_voices(args.provider, args)

        if args.dry_run:
            q_map = load_questions_by_id(args.year, questions_dir=args.questions_dir)
            for qid in question_ids:
                validate_question_id(qid, args.year)
                if qid not in q_map:
                    raise KeyError(f"題庫中找不到題目：{qid}")
                turns = extract_listening_script(q_map[qid]["stemMd"])
                manifest_path = build_manifest_path(args.bundle_version, qid)
                print(f"DRY RUN: {qid} -> {manifest_path} (source=synthetic, turns={len(turns)})")
                for idx, turn in enumerate(turns):
                    voice = resolve_voice(turn["role"], voices)
                    ssml = build_turn_ssml(
                        turn["text"],
                        provider=args.provider,
                        voice=voice,
                        speaking_rate=args.speaking_rate,
                    )
                    print(f"  [{idx:02d}] role={turn['role']} voice={voice} ssml={ssml}")
            return 0

        synth = _build_env_turn_synthesizer(args.provider, args.speaking_rate)
        verify_ffmpeg_available()
        entries = synthesize_questions(
            year=args.year,
            question_ids=question_ids,
            provider=args.provider,
            bundle_version=args.bundle_version,
            output_dir=args.output_dir,
            manifest_out=args.manifest_out,
            questions_dir=args.questions_dir,
            voices=voices,
            speaking_rate=args.speaking_rate,
            turn_gap_sec=args.turn_gap_sec,
            question_gap_sec=args.question_gap_sec,
            repeat_gap_sec=args.repeat_gap_sec,
            tail_silence_p12_sec=args.tail_silence_p12_sec,
            tail_silence_p3_sec=args.tail_silence_p3_sec,
            turn_synthesizer=synth,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"TTS COMPLETE: {len(entries)} synthetic files written to {args.output_dir}")
    for manifest_path, entry in sorted(entries.items()):
        print(
            f"  {manifest_path} bytes={entry['bytes']} duration={entry['durationSec']}s sha256={entry['sha256']}"
        )
    if args.manifest_out is not None:
        print(f"SYNTHETIC MANIFEST: {args.manifest_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
