"""Local entry point: `python run.py` serves the app on http://127.0.0.1:8000."""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), debug=False)
