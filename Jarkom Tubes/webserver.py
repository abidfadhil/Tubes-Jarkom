import socket
import threading
import os
import datetime

HOST = "0.0.0.0"
TCP_PORT = 8000
UDP_PORT = 9000
BUFFER = 65536
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def log(tag, msg):
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] [{tag}] {msg}")

def mime(path):
    ext = os.path.splitext(path)[1].lower()
    types = {
        ".html": "text/html; charset=utf-8",
        ".css": "text/css",
        ".js": "application/javascript",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".ico": "image/x-icon",
    }
    return types.get(ext, "application/octet-stream")

def send_response(conn, code, status, ctype, body):
    header = (
        f"HTTP/1.1 {code} {status}\r\n"
        f"Content-Type: {ctype}\r\n"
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
            send_response(conn, 400, "Bad Request", "text/plain", b"Bad Request")
            return

        path = line[1]
        if path == "/":
            path = "/index.html"

        path = path.split("?")[0].lstrip("/")
        filepath = os.path.join(BASE_DIR, path)

        if not os.path.isfile(filepath):
            body = f"<h1>404 Not Found</h1>".encode()
            send_response(conn, 404, "Not Found", "text/html", body)
            log("HTTP", f"{addr[0]} | {path} | 404")
            return

        with open(filepath, "rb") as f:
            body = f.read()

        send_response(conn, 200, "OK", mime(filepath), body)
        log("HTTP", f"{addr[0]} | {path} | 200 OK | {len(body)} bytes")

    except Exception as e:
        log("ERROR", e)
    finally:
        conn.close()

def tcp_server():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((HOST, TCP_PORT))
    s.listen(50)
    log("TCP", f"HTTP Server jalan di port {TCP_PORT}")
    while True:
        conn, addr = s.accept()
        threading.Thread(target=handle, args=(conn, addr), daemon=True).start()

def udp_server():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((HOST, UDP_PORT))
    log("UDP", f"UDP Echo Server jalan di port {UDP_PORT}")
    while True:
        data, addr = s.recvfrom(BUFFER)
        s.sendto(data, addr)
        log("UDP", f"Echo -> {addr[0]} | {data.decode('utf-8', errors='ignore')}")

if __name__ == "__main__":
    print(f"[SERVER] TCP:{TCP_PORT} | UDP:{UDP_PORT}")
    threading.Thread(target=tcp_server, daemon=True).start()
    threading.Thread(target=udp_server, daemon=True).start()
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\n[SERVER] Dihentikan.")