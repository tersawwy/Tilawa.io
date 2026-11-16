import argparse
import os
import threading
import webbrowser

import uvicorn


def main():
    ap = argparse.ArgumentParser(description="Tilawa local server")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    if not (args.no_browser or os.environ.get("TILAWA_NO_BROWSER")):
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    # bind to this Mac only
    uvicorn.run("server.app:app", host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
