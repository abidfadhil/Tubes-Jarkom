import socket
import time
import datetime
import argparse
import math

PROXY_HOST = "127.0.0.1"   # ganti IP proxy kalau beda laptop
PROXY_PORT = 8080

SERVER_HOST = "127.0.0.1"  # ganti IP webserver kalau beda laptop
UDP_PORT = 9000

BUFFER = 65536

def log(tag, msg):
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] [{tag}] {msg}")

def mode_tcp(path="/index.html"):
    print(f"\n[TCP] Kirim request ke {PROXY_HOST}:{PROXY_PORT} | path: {path}")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(10)
        s.connect((PROXY_HOST, PROXY_PORT))

        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {PROXY_HOST}:{PROXY_PORT}\r\n"
            f"Connection: close\r\n\r\n"
        )
        t_kirim = time.time()
        s.sendall(req.encode())

        resp = b""
        while True:
            chunk = s.recv(BUFFER)
            if not chunk: break
            resp += chunk
        s.close()

        durasi = (time.time() - t_kirim) * 1000

        if b"\r\n\r\n" in resp:
            header, body = resp.split(b"\r\n\r\n", 1)
            status = header.decode("utf-8", errors="ignore").split("\r\n")[0]
        else:
            status, body = "???", resp

        print(f"\nStatus  : {status}")
        print(f"Ukuran  : {len(resp)} bytes")
        print(f"Durasi  : {durasi:.2f} ms")
        print(f"\n--- ISI RESPONSE ---")
        print(body.decode("utf-8", errors="ignore")[:1000])

    except ConnectionRefusedError:
        log("ERROR", f"Proxy tidak bisa dihubungi di {PROXY_HOST}:{PROXY_PORT}")
    except socket.timeout:
        log("ERROR", "Timeout, proxy tidak merespons")
    except Exception as e:
        log("ERROR", e)

def mode_udp(n=10):
    print(f"\n[UDP] Ping ke {SERVER_HOST}:{UDP_PORT} | {n} paket\n")

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.0)

    rtts = []
    loss = 0
    total_bytes = 0
    t_start = time.time()

    print(f"  {'Seq':<5} {'RTT (ms)':<12} Status")
    print("  " + "-" * 30)

    for i in range(1, n + 1):
        payload = f"Ping {i} {time.time():.6f}".encode()
        t_send = time.time()

        try:
            s.sendto(payload, (SERVER_HOST, UDP_PORT))
            data, _ = s.recvfrom(BUFFER)
            rtt = (time.time() - t_send) * 1000
            rtts.append(rtt)
            total_bytes += len(payload) + len(data)
            print(f"  {i:<5} {rtt:<12.3f} OK")
        except socket.timeout:
            loss += 1
            print(f"  {i:<5} {'*':<12} Timeout")

        time.sleep(0.5)

    s.close()
    durasi = time.time() - t_start

    if rtts:
        rtt_min = min(rtts)
        rtt_max = max(rtts)
        rtt_avg = sum(rtts) / len(rtts)
        if len(rtts) > 1:
            delta = [abs(rtts[i] - rtts[i-1]) for i in range(1, len(rtts))]
            jitter = math.sqrt(sum((x - sum(delta)/len(delta))**2 for x in delta) / len(delta))
        else:
            jitter = 0.0
        throughput = (total_bytes * 8) / (durasi * 1000)
    else:
        rtt_min = rtt_max = rtt_avg = jitter = throughput = 0.0

    print(f"""
==================== STATISTIK QoS ====================
  Dikirim   : {n}  |  Diterima : {len(rtts)}  |  Loss : {loss} ({loss/n*100:.1f}%)
  RTT Min   : {rtt_min:.3f} ms
  RTT Avg   : {rtt_avg:.3f} ms
  RTT Max   : {rtt_max:.3f} ms
  Jitter    : {jitter:.3f} ms
  Throughput: {throughput:.3f} kbps
  Durasi    : {durasi:.2f} detik
========================================================""")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["tcp", "udp"], default="tcp")
    parser.add_argument("--path", default="/index.html")
    parser.add_argument("--count", type=int, default=10)
    args = parser.parse_args()

    if args.mode == "tcp":
        mode_tcp(args.path)
    else:
        mode_udp(max(10, args.count))