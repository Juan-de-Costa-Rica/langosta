"""`python -m langosta` runs the server."""
from .app import App
from .config import Config
from .log import log
from .server import make_server


def main():
    config = Config.from_env()
    app = App(config)
    app.start()
    log(f"{config.name} on port {config.port}, redlib at {config.redlib_url}, voice {config.kokoro_url or 'off'}")
    make_server(app, ("", config.port)).serve_forever()


if __name__ == "__main__":
    main()
