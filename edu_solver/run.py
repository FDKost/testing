#!/usr/bin/env python3
"""
EduSolver — CLI entrypoint

Usage:
    python run.py --task-url "https://brojs.ru/assignments/123"
    python run.py --task-url "https://brojs.ru/assignments/123" --verbose
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

# Ensure project root is on sys.path when running directly
sys.path.insert(0, str(Path(__file__).parent))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="EduSolver autonomous task runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--task-url",
        required=True,
        help="Full URL of the assignment page",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )
    parser.add_argument(
        "--save",
        default=None,
        help="Path to write final state JSON (optional)",
    )
    return parser.parse_args()


async def main() -> int:
    args = parse_args()

    if args.verbose:
        import logging
        logging.basicConfig(level=logging.DEBUG)

    print(f"\n🚀 EduSolver starting...")
    print(f"📌 Task URL: {args.task_url}\n")

    from pipeline.graph import run_pipeline

    try:
        final_state = await run_pipeline(args.task_url)
    except Exception as e:
        print(f"\n❌ Solver failed with exception: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1

    # ── Print summary ──────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("📊 EXECUTION SUMMARY")
    print("=" * 60)
    print(f"Status         : {final_state.status}")
    print(f"Task           : {final_state.task_title or 'N/A'}")
    print(f"Task type      : {final_state.task_type}")
    print(f"Files generated: {len(final_state.generated_code)}")
    print(f"Validation     : {'✅ PASSED' if final_state.validation_results and final_state.validation_results.passed else '⚠️ check logs'}")
    print(f"Repository URL : {final_state.repository_url or 'N/A'}")
    print(f"Submission     : {final_state.submission_status}")
    print(f"Fix attempts   : {final_state.fix_attempts}")
    print(f"Total logs     : {len(final_state.logs)}")

    if final_state.last_error:
        print(f"\n❌ Last error: {final_state.last_error}")

    # ── Optionally write JSON ──────────────────────────────────────
    if args.save:
        out_path = Path(args.save)
        out_path.write_text(
            json.dumps(final_state.dict(), indent=2, default=str),
            encoding="utf-8",
        )
        print(f"\n📁 Full state written to: {out_path}")

    print("=" * 60)
    return 0 if final_state.is_complete else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
