import streamlit as st
from src.extractor import load_issues
from src.graph_builder import build_graph

st.title("GitHub Memory Graph Explorer")

issues = load_issues("data/github_issues.json")

graph = build_graph(issues)

issue = st.text_input("Enter Issue ID (example: Issue_1)")

if issue:

    if issue in graph.nodes:

        st.write("People related to this issue:")

        for node in graph.predecessors(issue):

            relation = graph[node][issue]["relation"]
            evidence = graph[node][issue]["evidence"]

            st.write(f"{node} → {relation} → {issue}")
            st.write(f"Evidence: {evidence}")