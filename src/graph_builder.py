import networkx as nx

def build_graph(issues):

    G = nx.DiGraph()

    for issue in issues:

        issue_id = f"Issue_{issue['issue_id']}"

        opened_by = issue["opened_by"]
        assigned_to = issue["assigned_to"]

        # evidence
        title = issue["title"]

        G.add_edge(opened_by, issue_id,
                   relation="opened_issue",
                   evidence=title)

        G.add_edge(assigned_to, issue_id,
                   relation="assigned_to",
                   evidence=title)

        for comment in issue["comments"]:

            user = comment["user"]
            text = comment["text"]

            G.add_edge(user, issue_id,
                       relation="commented_on",
                       evidence=text)

    return G