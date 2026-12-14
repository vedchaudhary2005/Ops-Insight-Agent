from google.adk.agents import LlmAgent

from app.agents.answer_pipeline import create_answer_pipeline
from app.agents.preferences_agent import create_preferences_agent
from app.agents.report_pipeline import create_report_pipeline
from app.callbacks.model_router import build_adk_model, resolve_user_model
from app.callbacks.tracing import (
    on_after_model,
    on_after_root_agent,
    on_before_agent,
)


def create_root_agent() -> LlmAgent:
    answer_pipeline = create_answer_pipeline()
    report_pipeline = create_report_pipeline()
    preferences_agent = create_preferences_agent()

    return LlmAgent(
        name="ops_insight_root_agent",
        model=build_adk_model(),
        description="Top-level router for Ops Insight Agent.",
        instruction=(
            "You are ONLY a router. You have NO database tools and MUST NEVER answer questions yourself.\n"
            "Always transfer the user immediately to one of these sub-agents:\n"
            "- `preferences_agent`: when the user wants to save, view/list, or delete preferences.\n"
            "- `weekly_report_pipeline`: when the user wants to draft, review, approve, reject, or send the weekly report.\n"
            "- `answer_pipeline`: for ALL data questions, revenue/artist/genre/country queries, charts, or SQL requests."
        ),
        sub_agents=[answer_pipeline, report_pipeline, preferences_agent],
        before_agent_callback=on_before_agent,
        before_model_callback=resolve_user_model,
        after_model_callback=on_after_model,
        after_agent_callback=on_after_root_agent,
    )