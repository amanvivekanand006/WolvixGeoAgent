from langgraph.graph import END, START, StateGraph

from agents.nodes import (
    answers_node,
    audit_node,
    competitor_node,
    crawl_node,
    judge_node,
    planner_node,
    readiness_node,
    strategy_node,
    supervisor_node,
    visibility_node,
)
from agents.state import GEOState


PARALLEL_SPECIALISTS = [
    "audit_agent",
    "readiness_agent",
    "visibility_agent",
    "judge_agent",
    "answers_agent",
]


def route_after_supervisor(state: GEOState) -> str:
    if "competitors" in state.get("selected_agents", []):
        return "competitors"
    return "strategy"


def build_geo_graph():
    graph = StateGraph(GEOState)
    graph.add_node("planner", planner_node)
    graph.add_node("crawl", crawl_node)
    graph.add_node("audit_agent", audit_node)
    graph.add_node("readiness_agent", readiness_node)
    graph.add_node("visibility_agent", visibility_node)
    graph.add_node("judge_agent", judge_node)
    graph.add_node("answers_agent", answers_node)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("competitors", competitor_node)
    graph.add_node("strategy", strategy_node)



    graph.add_edge(START, "planner")
    graph.add_edge("planner", "crawl")

    # The five independent specialists run in parallel. Each one checks the
    # planner's selection and returns a skipped result if it was not selected.
    # graph.add_edge("crawl", PARALLEL_SPECIALISTS)
    # Fan out: execute specialist agents in parallel
    for agent in PARALLEL_SPECIALISTS:
       graph.add_edge("crawl", agent)
       
    graph.add_edge(PARALLEL_SPECIALISTS, "supervisor")

    # Competitor analysis depends on Google visibility, so it runs after the join.
    graph.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        {"competitors": "competitors", "strategy": "strategy"},
    )
    graph.add_edge("competitors", "strategy")
    graph.add_edge("strategy", END)
    return graph.compile()


geo_graph = build_geo_graph()
