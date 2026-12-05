"""Local dev server: `python -m app`.

psycopg's async driver cannot run on Windows' default Proactor event loop, so the
selector loop is requested explicitly. Production (Linux on Render) runs uvicorn directly.
"""

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "8000")),
        reload=True,
        loop="asyncio:SelectorEventLoop",
    )


if __name__ == "__main__":
    main()
