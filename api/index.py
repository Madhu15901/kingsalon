import sys
import os

# Add the project root to the path so Flask app can be imported
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app

# Vercel expects a callable named 'app' or 'handler'
handler = app
