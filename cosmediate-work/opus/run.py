"""Start the Cosmediate MVP: creates/seeds the SQLite DB and runs the dev server."""
import os

from cosmediate import create_app
from cosmediate.db import connect
from cosmediate.seed import seed

app = create_app()

if __name__ == "__main__":
    conn = connect(app.config["DATABASE"])
    if seed(conn):
        print("Seeded demo data into", app.config["DATABASE"])
    conn.close()
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=bool(os.environ.get("DEBUG")))
