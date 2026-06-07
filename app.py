"""Entry point — run: python app.py"""

from labelapp.core.paths import OUTPUT_DIR
from labelapp.core.settings import settings
from labelapp.web.factory import create_app

app = create_app()

if __name__ == "__main__":
    OUTPUT_DIR.mkdir(exist_ok=True)
    print(f"http://{settings.host}:{settings.port}")
    app.run(debug=True, host=settings.host, port=settings.port, use_reloader=True)
