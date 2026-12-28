import os

from waitress import serve

from . import create_app


def main() -> None:
    app = create_app()
    if os.environ.get("FLASK_DEBUG", "0") == "1":
        app.run(debug=True, port=8008)
        return
    # Only this computer can reach it, unless HOST says otherwise (the container does)
    serve(app, host=os.environ.get("HOST", "127.0.0.1"), port=8008)


if __name__ == "__main__":
    main()
