"""Compatibility entry point: show the original fixture's issue-1 neighborhood."""
from kg import main
import sys
if __name__ == "__main__":
    if len(sys.argv)==1:
        sys.argv.extend(["query","--issue","1"])
    main()
