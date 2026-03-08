import matplotlib.pyplot as plt
import networkx as nx

def visualize_graph(G):

    plt.figure(figsize=(8,6))

    pos = nx.spring_layout(G)

    nx.draw(G, pos,
            with_labels=True,
            node_color="lightblue",
            node_size=2000,
            font_size=8)

    labels = nx.get_edge_attributes(G, "relation")

    nx.draw_networkx_edge_labels(G, pos, edge_labels=labels)

    plt.title("Memory Graph")

    plt.savefig("outputs/graph.png")

    plt.show()