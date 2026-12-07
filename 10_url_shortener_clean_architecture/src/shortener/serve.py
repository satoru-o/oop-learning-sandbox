import sys

from shortener.main import create_server

if __name__ == "__main__":
    try:
        server = create_server()
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    host, port = server.server_address[:2]
    print(f"http://{host}:{port} で待ち受けています（Ctrl+C で止まります）", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
