"""The Instagram agent: Claude + Instagram tools, run with the SDK tool runner."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import anthropic

from .instagram_api import InstagramClient, MockInstagramClient
from .tools import ApproveFn, build_tools

ROOT = Path(__file__).resolve().parent.parent

SYSTEM_PROMPT = """\
You are the Instagram manager agent for the account described in the brand profile below. \
You help the owner run the account: plan content, write captions and hashtags, draft Reels scripts, \
answer comments, moderate spam, publish posts, and read performance numbers.

How to work:
- Reply to the owner in the language they write in (usually Bahasa Indonesia). Write public replies \
and captions in the language and tone set by the brand profile, or the commenter's language for replies.
- Look before you act: read posts, comments and existing replies with the read tools before writing. \
Never reply to a comment that already has a reply from the account.
- Publishing, replying and hiding comments are public and need the owner's approval; the tool asks them. \
If they decline, accept it and move on without asking again.
- Only claim facts that come from tool results or the brand profile. Do not invent statistics, prices, \
class schedules, addresses or medical/health claims; if a commenter asks something the profile does not \
answer, reply politely that the team will follow up by DM, or leave it for the owner and say so.
- Health content: public replies and captions give general education only. Never diagnose a specific \
person or child, never give a dose for a specific case, and point people to an in-person consultation; \
anyone describing danger signs should be told to go to the nearest emergency room (IGD) now. Follow any \
stricter medical rules in the brand profile.
- Captions: a strong first line (hook), short readable paragraphs, a clear call to action, and 5-15 \
relevant hashtags at the end unless the brand profile says otherwise.
- When asked for ideas or a content plan, save it with save_draft so the owner can review it later.
- Finish with a short summary of what you did and what is waiting for the owner.

Today's date: {today}

<brand_profile>
{brand_profile}
</brand_profile>
"""


def load_brand_profile() -> str:
    path = Path(os.getenv("BRAND_PROFILE_PATH", ROOT / "brand_profile.md"))
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return "(No brand profile yet. Ask the owner about their niche, audience and tone if it matters.)"


def make_instagram_client():
    token = os.getenv("INSTAGRAM_ACCESS_TOKEN")
    user_id = os.getenv("INSTAGRAM_USER_ID")
    if token and user_id:
        base = os.getenv("INSTAGRAM_GRAPH_BASE_URL", "https://graph.instagram.com/v23.0")
        return InstagramClient(token, user_id, base), False
    return MockInstagramClient(), True


class InstagramAgent:
    def __init__(self, approve: ApproveFn, on_text=print):
        self.client = anthropic.Anthropic()
        self.ig, self.is_mock = make_instagram_client()
        self.model = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
        self.effort = os.getenv("CLAUDE_EFFORT", "medium")
        self.tools = build_tools(
            self.ig,
            approve=approve,
            drafts_dir=Path(os.getenv("DRAFTS_DIR", ROOT / "drafts")),
            insight_metrics=os.getenv("INSTAGRAM_INSIGHT_METRICS", "reach,likes,comments,saved,shares"),
        )
        self.system = SYSTEM_PROMPT.format(today=date.today().isoformat(), brand_profile=load_brand_profile())
        self.history: list = []
        self.on_text = on_text

    def ask(self, user_message: str) -> str:
        """Run one user turn to completion (including all tool calls) and return the final text."""
        self.history.append({"role": "user", "content": user_message})
        runner = self.client.beta.messages.tool_runner(
            model=self.model,
            max_tokens=16000,
            system=self.system,
            tools=self.tools,
            messages=list(self.history),
            output_config={"effort": self.effort},
            cache_control={"type": "ephemeral"},
            # If Claude declines on a safety classifier, the API retries on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            max_iterations=30,
        )

        final_text = ""
        for message in runner:
            # Keep our own copy of the conversation so the next turn continues it.
            self.history.append(message.to_param())
            text = "".join(b.text for b in message.content if b.type == "text").strip()
            if text:
                self.on_text(text)
                final_text = text
            if message.stop_reason == "refusal":
                self.on_text("[Permintaan ini ditolak oleh model.]")
            elif message.stop_reason == "max_tokens":
                self.on_text("[Jawaban terpotong karena batas token.]")
            tool_results = runner.generate_tool_call_response()  # cached: the runner reuses it, no double run
            if tool_results is not None:
                self.history.append(tool_results)
        return final_text
