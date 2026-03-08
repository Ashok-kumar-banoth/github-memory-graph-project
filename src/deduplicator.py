def deduplicate_edges(graph):

    unique_edges = set()

    edges_to_remove = []

    for u, v, data in graph.edges(data=True):

        key = (u, v, data["relation"])

        if key in unique_edges:
            edges_to_remove.append((u, v))
        else:
            unique_edges.add(key)

    for edge in edges_to_remove:
        graph.remove_edge(*edge)

    return graph