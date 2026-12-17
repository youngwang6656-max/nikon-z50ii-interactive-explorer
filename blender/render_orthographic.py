"""Produce scale-matched, transparent orthographic views of the saved body."""
from pathlib import Path
import sys
import os

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'blender'))
from build_master import render_silhouette_views

if __name__ == "__main__":
    render_silhouette_views(root / os.environ.get("Z50II_ORTHO_PATH", "artifacts/renders/silhouette"))
