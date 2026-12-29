import argparse
import asyncio
import json
from pathlib import Path

from google.adk.runners import InMemoryRunner
from google.genai import types

from pr_council.workflow import build_pr_council_workflow


async def _run_review(repo: Path, ref_range: str | None) -> None:
    wf = build_pr_council_workflow(repo, ref_range=ref_range)
    runner = InMemoryRunner(agent=wf, app_name="pr_council")
    try:
        session = await runner.session_service.create_session(
            app_name="pr_council",
            user_id="cli_user",
        )
        async for event in runner.run_async(
            user_id="cli_user",
            session_id=session.id,
            new_message=types.Content(
                role="user",
                parts=[types.Part(text="Review the repository changes.")],
            ),
        ):
            if event.actions.route:
                print(f"[route] {event.author} -> {event.actions.route}")
            for call in event.get_function_calls():
                tag = (
                    "skill"
                    if call.name in {"list_skills", "load_skill", "load_skill_resource"}
                    else "mcp-tool"
                )
                print(f"[{tag}] {event.author} called {call.name}({call.args})")

        final = await runner.session_service.get_session(
            app_name="pr_council",
            user_id="cli_user",
            session_id=session.id,
        )
        print("\n=== FINAL REPORT ===")
        report = final.state.get("final_report") if final else None
        if isinstance(report, dict):
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(report or "No session state.")
    finally:
        await runner.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PR Council review workflow.")
    parser.add_argument("--repo", default=".", help="Path to target Git repository.")
    parser.add_argument("--ref-range", default=None, 
                        help="Optional git ref range, e.g. main..HEAD.")
    args = parser.parse_args()
    asyncio.run(_run_review(Path(args.repo), args.ref_range))


if __name__ == "__main__":
    main()