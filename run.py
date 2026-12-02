"""Dasturni ishga tushirish: python run.py  ->  http://127.0.0.1:8080"""
from app.server import serve

if __name__ == "__main__":
    server = serve()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nTo'xtatildi")
