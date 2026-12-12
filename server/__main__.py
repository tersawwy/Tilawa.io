import argparse
import os
import threading
import webbrowser

import uvicorn


def main():
    ap = argparse.ArgumentParser(description="Tilawa local server")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--host", default=os.environ.get("TILAWA_HOST", "127.0.0.1"),
                    help="Address to listen on. Default 127.0.0.1 (this machine only). The app has no login: "
                         "only use 0.0.0.0 inside Docker, and publish the port on 127.0.0.1 only.")
    args = ap.parse_args()
    if not (args.no_browser or os.environ.get("TILAWA_NO_BROWSER")):
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    uvicorn.run("server.app:app", host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
