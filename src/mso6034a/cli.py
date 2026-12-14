"""Command-line interface for Agilent MSO6034A automation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .decoders.sd_bus import (
    analyze_sclk,
    decode_sd_4bit_blocks,
    decode_sd_4bit_nibbles,
    decode_sd_commands,
)
from .instrument import MSO6034A, PodWaveform
from .profiles import ScopeProfile, load_profile
from .transport import TcpSocketTransport


def _connect(args: argparse.Namespace, profile: ScopeProfile | None) -> MSO6034A:
    host = args.host or (profile.host if profile else None)
    if not host:
        raise SystemExit("Error: --host or --profile with 'host' is required")
    port = args.port if args.port is not None else (profile.port if profile else 5025)
    return MSO6034A(TcpSocketTransport(host=host, port=port, timeout=args.timeout))


def _cmd_status(args: argparse.Namespace, profile: ScopeProfile | None) -> int:
    scope = _connect(args, profile)
    try:
        print(json.dumps(scope.status_summary(), indent=2))
    finally:
        scope.transport.close()
    return 0


def _cmd_screenshot(args: argparse.Namespace, profile: ScopeProfile | None) -> int:
    scope = _connect(args, profile)
    try:
        png = scope.capture_screenshot(args.output, invert=args.invert)
        print(json.dumps({"screenshot": str(args.output), "bytes": len(png)}, indent=2))
    finally:
        scope.transport.close()
    return 0


def _cmd_capture_pod(args: argparse.Namespace, profile: ScopeProfile | None) -> int:
    pod = args.pod if args.pod is not None else (profile.pod if profile else 1)
    scope = _connect(args, profile)
    try:
        if args.timebase_scale is not None:
            pos = args.timebase_pos if args.timebase_pos is not None else 0.0
            scope.configure_timebase(scale=args.timebase_scale, position=pos)
        if args.arm:
            if args.trigger_src:
                scope.configure_edge_trigger(source=args.trigger_src, slope=args.slope)
            scope.single()
            scope.wait_stopped(timeout=args.wait_timeout)
        wf = scope.fetch_pod_waveform(pod=pod, mode=args.mode, points=args.points)
        result: dict[str, object] = {
            "pod": wf.pod,
            "points": int(len(wf.raw)),
            "x_increment_s": wf.preamble.x_increment,
            "x_origin_s": wf.preamble.x_origin,
        }
        if args.output:
            saved = wf.save_npz(args.output)
            result["npz"] = str(saved)
        if args.screenshot:
            png = scope.capture_screenshot(args.screenshot)
            result["screenshot"] = str(args.screenshot)
            result["screenshot_bytes"] = len(png)
        print(json.dumps(result, indent=2))
    finally:
        scope.transport.close()
    return 0


def _cmd_decode_sd(args: argparse.Namespace, profile: ScopeProfile | None) -> int:
    signals = profile.signals if profile else {"CMD": 4, "SCLK": 5}
    pod = profile.pod if profile else 1

    if args.input:
        wf = PodWaveform.load_npz(args.input)
    elif args.live:
        scope = _connect(args, profile)
        try:
            if args.timebase_scale is not None:
                pos = args.timebase_pos if args.timebase_pos is not None else 0.0
                scope.configure_timebase(scale=args.timebase_scale, position=pos)
            if args.arm:
                if args.trigger_src:
                    scope.configure_edge_trigger(source=args.trigger_src, slope=args.slope)
                scope.single()
                scope.wait_stopped(timeout=args.wait_timeout)
            wf = scope.fetch_pod_waveform(pod=pod, mode=args.mode, points="MAX")
            if args.save_npz:
                wf.save_npz(args.save_npz)
            if args.screenshot:
                scope.capture_screenshot(args.screenshot)
        finally:
            scope.transport.close()
    else:
        raise SystemExit("Error: specify either --input <file.npz> or --live")

    sclk = wf.channel(signals["SCLK"])
    cmd = wf.channel(signals["CMD"])
    sclk_stats = analyze_sclk(wf.timestamps, sclk)
    frames = decode_sd_commands(wf.timestamps, sclk, cmd)
    out = {
        "points": int(len(wf.raw)),
        "sample_rate_hz": (1.0 / wf.preamble.x_increment) if wf.preamble.x_increment > 0 else None,
        "sclk": sclk_stats,
        "frames": [f.to_dict() for f in frames],
    }
    if all(k in signals for k in ("DAT0", "DAT1", "DAT2", "DAT3")):
        nibbles = decode_sd_4bit_nibbles(
            wf.timestamps,
            sclk,
            wf.channel(signals["DAT0"]),
            wf.channel(signals["DAT1"]),
            wf.channel(signals["DAT2"]),
            wf.channel(signals["DAT3"]),
        )
        out["dat4_nibble_count"] = int(len(nibbles))
        out["dat4_nibbles_hex"] = "".join(f"{int(n):X}" for n in nibbles[:128])
        blocks = decode_sd_4bit_blocks(
            wf.timestamps,
            sclk,
            wf.channel(signals["DAT0"]),
            wf.channel(signals["DAT1"]),
            wf.channel(signals["DAT2"]),
            wf.channel(signals["DAT3"]),
        )
        out["data_blocks"] = [b.to_dict() for b in blocks]
    print(json.dumps(out, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mso6034a", description="Agilent MSO6034A SCPI CLI")
    parser.add_argument("--host", help="Oscilloscope IP or hostname")
    parser.add_argument("--port", type=int, default=None, help="SCPI TCP port (default: 5025)")
    parser.add_argument("--timeout", type=float, default=5.0, help="Socket timeout in seconds")
    parser.add_argument("--profile", type=Path, help="Path to JSON probe profile")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Query oscilloscope status as JSON")

    p_scr = sub.add_parser("screenshot", help="Capture PNG screenshot")
    p_scr.add_argument("-o", "--output", type=Path, required=True, help="Output PNG path")
    p_scr.add_argument("--invert", action="store_true", help="Enable inksaver white background")

    p_cap = sub.add_parser("capture-pod", help="Capture digital pod waveform")
    p_cap.add_argument("--pod", type=int, default=None, help="Pod number (1 or 2)")
    p_cap.add_argument("--mode", default="RAW", choices=["RAW", "NORM", "MAX"], help="Points mode")
    p_cap.add_argument("--points", default="MAX", help="Points count or MAX")
    p_cap.add_argument("--timebase-scale", type=float, default=None, help="Timebase scale (s/div)")
    p_cap.add_argument("--timebase-pos", type=float, default=None, help="Timebase position (s)")
    p_cap.add_argument("--arm", action="store_true", help="Arm :SINGle and wait for trigger")
    p_cap.add_argument("--trigger-src", help="Edge trigger source (e.g. DIG4)")
    p_cap.add_argument("--slope", default="POS", choices=["POS", "NEG", "EITH"], help="Edge slope")
    p_cap.add_argument("--wait-timeout", type=float, default=5.0, help="Trigger wait timeout (s)")
    p_cap.add_argument("-o", "--output", type=Path, help="Save waveform to .npz")
    p_cap.add_argument("--screenshot", type=Path, help="Also save PNG screenshot")

    p_sd = sub.add_parser("decode-sd", help="Decode 1-bit SD commands from POD1")
    p_sd.add_argument("--input", type=Path, help="Offline .npz capture")
    p_sd.add_argument("--live", action="store_true", help="Fetch current POD memory from scope")
    p_sd.add_argument("--mode", default="RAW", choices=["RAW", "NORM", "MAX"], help="Points mode")
    p_sd.add_argument("--timebase-scale", type=float, default=None, help="Timebase scale (s/div)")
    p_sd.add_argument("--timebase-pos", type=float, default=None, help="Timebase position (s)")
    p_sd.add_argument("--arm", action="store_true", help="Arm :SINGle and wait for trigger")
    p_sd.add_argument("--trigger-src", help="Edge trigger source (e.g. DIG4)")
    p_sd.add_argument("--slope", default="POS", choices=["POS", "NEG", "EITH"], help="Edge slope")
    p_sd.add_argument("--wait-timeout", type=float, default=5.0, help="Trigger wait timeout (s)")
    p_sd.add_argument("--save-npz", type=Path, help="Save fetched waveform to .npz")
    p_sd.add_argument("--screenshot", type=Path, help="Also save PNG screenshot")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    profile = load_profile(args.profile) if args.profile else None

    if args.command == "status":
        return _cmd_status(args, profile)
    if args.command == "screenshot":
        return _cmd_screenshot(args, profile)
    if args.command == "capture-pod":
        return _cmd_capture_pod(args, profile)
    if args.command == "decode-sd":
        return _cmd_decode_sd(args, profile)
    return 1


if __name__ == "__main__":
    sys.exit(main())
