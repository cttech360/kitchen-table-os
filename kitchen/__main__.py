"""python -m kitchen: start the server. In Docker this is the container's only program."""
import os

import uvicorn

from . import config, demo, vault

if __name__ == "__main__":
    if os.environ.get("KT_DEMO"):
        demo.fill()
    print(f"Notes: {vault.root()} ({'found' if vault.exists() else 'empty; the page offers to fill it'}). Settings: {config.DATA}", flush=True)
    uvicorn.run("kitchen.server:app", host=os.environ.get("KT_BIND", "127.0.0.1"), port=int(os.environ.get("KT_PORT", "7940")), log_level="warning", server_header=False, ws_max_size=1 << 20)
