"""macOS launcher; checks P3 before starting the local web app."""

import json
import subprocess
import sys
import time
import urllib.request
import webbrowser

from .storage import REPO, Storage


def main():
    try:
        storage = Storage()
        storage.activate()
        port = storage.config.get("port", 8787)
        url = f"http://127.0.0.1:{port}"

        def healthy():
            try:
                with urllib.request.urlopen(url + "/api/status", timeout=1) as response:
                    result = json.load(response)
                    return result.get("name") == "PhotoMind AI" and result.get("storage") == str(storage.root)
            except Exception:
                return False

        if healthy():
            webbrowser.open(url)
            return
        with storage.path("logs/server.log").open("a") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "photomind", "serve"], cwd=REPO, stdout=log, stderr=log, start_new_session=True
            )
        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError("Il servizio non è partito. Consulta PhotoMind/logs/server.log sul P3.")
            if healthy():
                storage.path("data/server.pid").write_text(str(process.pid))
                webbrowser.open(url)
                return
            time.sleep(0.25)
        process.terminate()
        raise RuntimeError(f"Avvio non completato. Verifica P3 e la disponibilità della porta {port}.")
    except Exception as exc:
        # Fixed script, error text passed as an argument, never interpolated into AppleScript.
        subprocess.run(
            [
                "/usr/bin/osascript",
                "-e",
                'on run argv\ndisplay dialog (item 1 of argv) with title "PhotoMind AI" buttons {"OK"} default button "OK" with icon caution\nend run',
                str(exc),
            ],
            check=False,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
