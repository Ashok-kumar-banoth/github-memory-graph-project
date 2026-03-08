def query_issue(graph, issue):

    print(f"\nPeople related to {issue}:")

    for node in graph.predecessors(issue):

        relation = graph[node][issue]["relation"]

        print(f"{node} -> {relation} -> {issue}")