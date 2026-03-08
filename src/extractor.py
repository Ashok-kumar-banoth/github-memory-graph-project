import json

def load_issues(path):

    with open(path) as f:
        issues = json.load(f)

    return issues