import sys
from pathlib import Path

import uvicorn


def main():

    sys.path.insert(0, str(Path.cwd()))
    uvicorn.run("shopassist.app:app")
