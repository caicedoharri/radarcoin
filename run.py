import os
from argparse import ArgumentParser
from pathlib import Path
from threading import Thread
from webbrowser import open as open_browser

from werkzeug.serving import make_server

from app import create_app
from app.config import DEFAULT_RPC, ConfigError, load_env_file


def main():
    parser = ArgumentParser(description="Inicia MEME RADAR AI en el equipo local.")
    parser.add_argument("--open-wallets", action="store_true", help="Abre la consulta de billeteras en el navegador.")
    parser.add_argument("--solana-public-rpc", action="store_true", help="Usa el RPC público de Solana en este arranque.")
    arguments = parser.parse_args()
    try:
        load_env_file(Path(__file__).resolve().with_name(".env"))
        if arguments.solana_public_rpc:
            os.environ["SOLANA_RPC_URL"] = DEFAULT_RPC
        app = create_app()
    except (ConfigError, UnicodeError) as error:
        raise SystemExit(f"Revisa la configuración de MEME RADAR AI. {error}") from None
    port = app.config["PORT"]
    if arguments.open_wallets:
        with make_server("127.0.0.1", port, app, threaded=True) as server:
            address = f"http://127.0.0.1:{port}/billeteras"
            print(f"MEME RADAR AI · {address} · Ctrl+C para cerrar", flush=True)
            Thread(target=open_browser, args=(address,), daemon=True).start()
            server.serve_forever()
        return

    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False,
            threaded=True, load_dotenv=False)


if __name__ == "__main__":
    main()
