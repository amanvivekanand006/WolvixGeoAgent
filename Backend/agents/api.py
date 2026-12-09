from fastapi import APIRouter, HTTPException

from agents.graph import geo_graph
from agents.schemas import GEOAgentRequest

router = APIRouter(tags=["GEO AI Agent"])


@router.post("/api/agent/analyze")
async def run_geo_agent(request: GEOAgentRequest):
    """Run the LangGraph GEO agent workflow for a website and search prompts."""
    initial_state = {
        "url": str(request.url),
        "prompts": request.prompts,
        "goal": request.goal,
        "country": request.country.upper(),
        "brand_names": request.brand_names,
        "ai_answer_runs": request.ai_answer_runs,
        "competitor_prompts": request.competitor_prompts,
        "max_competitors": request.max_competitors,
        "agent_results": {},
        "execution_log": [],
    }
    try:
        print("[API] Request received")

        result = await geo_graph.ainvoke(initial_state)

        print("[API] Graph execution completed")
        return {
            "success": True,
            "url": result.get("url", str(request.url)),
            "goal": request.goal,
            "selected_agents": result.get("selected_agents", []),
            "planning_reason": result.get("planning_reason"),
            "supervisor_review": result.get("supervisor_review", {}),
            "execution_log": result.get("execution_log", []),
            "agent_results": result.get("agent_results", {}),
            "report": result.get("final_report", {}),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        # Keep internal exception details out of the public response.
        raise HTTPException(status_code=500, detail=f"GEO agent execution failed ({type(exc).__name__}).") from exc
