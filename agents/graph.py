from langgraph.graph import StateGraph, END
from agents.state import CyberGuardState
from agents.nodes import observe_node, think_node, act_node

def build_graph():
    g = StateGraph(CyberGuardState)

    g.add_node("observe", observe_node)
    g.add_node("think", think_node)
    g.add_node("act", act_node)

    g.set_entry_point("observe")
    g.add_edge("observe", "think")
    g.add_edge("think", "act")
    g.add_edge("act", END)

    return g.compile()
