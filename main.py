from src.extractor import load_issues
from src.graph_builder import build_graph
from src.deduplicator import deduplicate_edges
from src.query import query_issue
from src.visualizer import visualize_graph

print("Loading dataset...")

issues = load_issues("data/github_issues.json")

print("Building memory graph...")

graph = build_graph(issues)

graph = deduplicate_edges(graph)

print("Nodes:", graph.number_of_nodes())
print("Edges:", graph.number_of_edges())

query_issue(graph, "Issue_1")

visualize_graph(graph)