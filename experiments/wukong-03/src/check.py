"""Review the contact against its source without building audio or encoding."""
from cuts import CONTACT, plan
from render_cut import compare

if __name__ == "__main__":
    compare(plan(), CONTACT, "")
