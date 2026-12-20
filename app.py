"""Local replacement for the original Streamlit explorer."""
from kg import main
import sys
if __name__ == "__main__":
    sys.argv.insert(1,"serve")
    main()
