"""Companion motion reference. Lock onto the retreating fighter instead of the palm."""
from render import render

if __name__ == "__main__":
    render(540, "alternate", list(range(48, 144)), alternate=True)
