import socket
import threading
import os
import datetime
import hashlib

HOST = "0.0.0.0"
PORT = 8080

SERVER_HOST = "127.0.0.1"  # ganti IP webserver kalau beda laptop
SERVER_PORT = 8000

BUFFER = 65536
TIMEOUT = 10
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

lock = threading.Lock()

def log(tag, msg):
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] [{tag}] {msg}")

def cache_path(url):
    nama = url.lstrip("/").replace("/", "_") or "root"
    h = hashlib.md5(url.encode()).hexdigest()[:8]
    return os.path.join(CACHE_DIR, f"{nama}_{h}.cache")

def read_cache(url):
    p = cache_path(url)
    with lock:
        if os.path.isfile(p):
            with open(p, "rb") as f:
                return f.read()
    return None

def write_cache(url, data):
    with lock:
        with open(cache_path(url), "wb") as f:
            f.write(data)

def error_response(conn, code, msg):
    body = f"<h1>{code} {msg}</h1>".encode()
    header = (
        f"HTTP/1.1 {code} {msg}\r\n"
        f"Content-Type: text/html\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Connection: close\r\n\r\n"
    )
    conn.sendall(header.encode() + body)

def handle(conn, addr):
    try:
        data = b""
        while True:
            chunk = conn.recv(BUFFER)
            if not chunk: break
            data += chunk
            if b"\r\n\r\n" in data: break

        if not data:
            return

        line = data.decode("utf-8", errors="ignore").split("\r\n")[0].split()
        if len(line) < 2:
            return

        method, url = line[0], line[1]
        log("REQ", f"{addr[0]} | {method} {url}")

        cached = read_cache(url)
        if cached:
            conn.sendall(cached)
            log("CACHE", f"HIT | {url}")
            return

        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.settimeout(TIMEOUT)
            srv.connect((SERVER_HOST, SERVER_PORT))
        except socket.timeout:
            error_response(conn, 504, "Gateway Timeout")
            return
        except ConnectionRefusedError:
            error_response(conn, 502, "Bad Gateway")
            return

        srv.sendall(data)

        response = b""
        try:
            while True:
                chunk = srv.recv(BUFFER)
                if not chunk: break
                response += chunk
        except socket.timeout:
            pass
        finally:
            srv.close()

        if not response:
            error_response(conn, 502, "Bad Gateway")
            return

        status = response.split(b"\r\n")[0].decode("utf-8", errors="ignore")
        if "200" in status:
            write_cache(url, response)

        conn.sendall(response)
        log("CACHE", f"MISS | {url}")

    except Exception as e:
        log("ERROR", e)
    finally:
        conn.close()

if __name__ == "__main__":
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((HOST, PORT))
    s.listen(100)
    print(f"[PROXY] Jalan di port {PORT} | Forward ke {SERVER_HOST}:{SERVER_PORT}")
    try:
        while True:
            conn, addr = s.accept()
            threading.Thread(target=handle, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        print("\n[PROXY] Dihentikan.")