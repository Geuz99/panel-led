"""Servidor local del Panel LED. Solo usa la libreria estandar de Python 3.

Uso:   python server.py            (puerto 8080)
       python server.py 9000       (otro puerto)

Sirve index.html a la iPad y consulta el clima por ella. Pensado para la red
de tu casa: no abras este puerto hacia internet.
"""
import base64
import json
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PUERTO = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
CLIMA = "https://api.open-meteo.com/v1/forecast?"
CIUDAD = "https://geocoding-api.open-meteo.com/v1/search?"
MEMORIA = {}  # url -> (hora, respuesta)
ICONO = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAIAAADdvvtQAAADqklEQVR42u3bsWpUTRzG4dOIEFGRZE3iZhtFFEmhYJogpLHUQlgLQcFACosgFvEeLKytvAjvQa9BL8KLSOYGMvsnzAxzzj7wnu5XrHOe71jM53C4f5bfrRsLjeayZnBAGoA0AGkA0gDkgDQAaQDSAKQByAFpANLUBZQesytveP38S36bN/c0bZrzv5/zOzqYR5qWvxkggAACCCANQBqAvFSAAAIIIIAA0gDkpQIEEECVAaXHOll690XW8jcPxy9O89u5Pde0aUp9gVr+ZoAAAggggDQAaQDyUgECCCCAAAJIA5CXChBAAFUGlB7rZKXuwlr+5uHry0/5Le7cm2rzY/k9v4ezB+t8PpEGIIAAAggggAACCCCAAAIIIIAAAggggAACCCCAKgNKz9ou+Vi5dT6fyIZvr07yu7+5O8Ym8nUp1Uz1DCMNQAABBBBAAAEEEEAAAQQQQAABBBBAAAEEEEAAVQaUnkkucs9ValM9w8iGn8vj/B7NdnprWn5dIs3yycf8Zhs7YzznSAMQQAABBBBAAAEEEEAAAQQQQAABBBBAAAEEEECVAaVndGt5zxVZ8rFyYzznyIZf7z/kt7+93bIZ49elVNPbu4g0AAEEEEAAAQQQQAABBBBAAAEEEEAAAQQQQAABVBlQerraGO+5Sq23dxHZ8PvkXX5Pd++Wanr7uvT2BYo0Ld9XpAEIIIAAAggggAACCCCAAAIIIIAAAggggAACCKDKgNLTbL3dc/V2FxZZy/cV2fDv9G1+B/NZpBnj12WMX6BIU+qdRhqAAAIIIIAAAggggAACCCCAAAIIIIAAAggggACqDCg9RTbGe64x3oVFVuqdRjb8P3uT3+Fia6pfl6l+gSJN5L1HGoAAAggggAACCCCAAAIIIIAAAggggAACCCCAAKoMKD0rN9V7rqnehUUWee+RDVt7j/O7dn1Do7msAUgDkAYgDUAagByQBiANQBqANAA5IA1AmsqA0mN25TX9Ap3/WeZ39Gw21f9Se/uzl/o9AAEEEEAAAQQQQAABBBBAAAEEEEAAAQQQQAABVBlQy3uT9JtWbqp3Rr392Uv9HrfxGv87hwYgDUAagByQBiANQBqANAA5IA1AGoA0/l2Y+XdhGo2/wjQAaQDSAKTRAKQBSAOQBiANQA5IA5DGXZi5C9P4K8wBaQDSAKQBSAOQRgOQBiANQBqANBqANO7CzF2Yxl9hGoAckAYgDUAagDQAOSANQBqANABpAHKIGndhVm8XkBsMxYpE/ZEAAAAASUVORK5CYII=")


def traer(url, segundos):
    """Pide una URL y recuerda la respuesta para no repetir consultas."""
    guardado = MEMORIA.get(url)
    if guardado and time.time() - guardado[0] < segundos:
        return guardado[1]
    pedido = urllib.request.Request(url, headers={"User-Agent": "panel-led-casa"})
    with urllib.request.urlopen(pedido, timeout=10) as r:
        cuerpo = r.read()
    json.loads(cuerpo)
    if len(MEMORIA) > 100:
        MEMORIA.clear()
    MEMORIA[url] = (time.time(), cuerpo)
    return cuerpo


class Panel(BaseHTTPRequestHandler):
    def responder(self, codigo, tipo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        ruta = urllib.parse.urlparse(self.path)
        datos = {k: v[0] for k, v in urllib.parse.parse_qs(ruta.query).items()}
        try:
            if ruta.path in ("/", "/index.html"):
                self.responder(200, "text/html; charset=utf-8", (AQUI / "index.html").read_bytes())
            elif ruta.path == "/icon.png":
                self.responder(200, "image/png", ICONO)
            elif ruta.path == "/api/clima":
                lat, lon = float(datos["latitude"]), float(datos["longitude"])
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError
                self.responder(200, "application/json", traer(CLIMA + urllib.parse.urlencode({
                    "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 2,
                    "current": "temperature_2m,weather_code",
                    "hourly": "temperature_2m,precipitation_probability,weather_code",
                    "daily": "temperature_2m_max,temperature_2m_min,sunrise,sunset",
                }, safe=","), 600))
            elif ruta.path == "/api/ciudad":
                self.responder(200, "application/json", traer(CIUDAD + urllib.parse.urlencode({
                    "name": datos["name"][:80], "count": 5, "language": "es", "format": "json"}), 86400))
            else:
                self.responder(404, "text/plain; charset=utf-8", "No existe".encode())
        except (KeyError, ValueError):
            self.responder(400, "application/json", b'{"error": "datos no validos"}')
        except (urllib.error.URLError, OSError) as e:
            print("Aviso: no se pudo consultar el clima:", e)
            self.responder(502, "application/json", b'{"error": "sin conexion"}')

    def log_message(self, *args):
        pass


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 80))  # no envia nada: solo revela la IP de salida
        return s.getsockname()[0]
    except OSError:
        return "localhost"
    finally:
        s.close()


if __name__ == "__main__":
    servidor = ThreadingHTTPServer(("0.0.0.0", PUERTO), Panel)
    print("Panel LED encendido.")
    print("  En esta computadora:  http://localhost:%d" % PUERTO)
    print("  En la iPad:           http://%s:%d" % (ip_local(), PUERTO))
    print("Para apagarlo: Ctrl + C")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nApagado.")
