import json
import math
import os
import re
import unicodedata
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

API_KEY = os.environ.get("GEOAPIFY_API_KEY", "").strip()
ROOT = Path(__file__).resolve().parent
STATIC_FILES = {"/", "/index.html", "/config.js", "/app.js", "/styles.css"}
DEMO_ADDRESSES = (
    {"label": "San Martín 500, Morón, Buenos Aires · Ejemplo", "lat": -34.65, "lon": -58.62},
    {"label": "San Martín 500, Pilar, Buenos Aires · Ejemplo", "lat": -34.46, "lon": -58.91},
    {"label": "Rivadavia 6300, Flores, CABA · Ejemplo", "lat": -34.63, "lon": -58.46},
)
DEMO_STREETS = (
    ("Zelarrayán", "Flores, CABA"),
    ("Zelarrayán", "Bahía Blanca, Buenos Aires"),
    ("Soldado Zelarrayán", "Ingeniero Budge, Buenos Aires"),
    ("San Martín", "Morón, Buenos Aires"),
    ("San Martín", "Pilar, Buenos Aires"),
    ("Rivadavia", "Flores, CABA"),
    ("Rafael Obligado", "Morón, Buenos Aires"),
    ("Rafael Obligado", "Pilar, Buenos Aires"),
)
DEMO_ADDRESSES += (
    {"label": "Zelarrayán 1375, Flores, CABA · Ejemplo", "lat": -34.64, "lon": -58.45},
)
DEMO_ADDRESSES += (
    {"label": "Rafael Obligado 500, Morón, Buenos Aires · Ejemplo", "lat": -34.66, "lon": -58.63},
    {"label": "Rafael Obligado 500, Pilar, Buenos Aires · Ejemplo", "lat": -34.47, "lon": -58.92},
)
DEMO_DISTANCES = {
    (0, 1): 43, (0, 2): 19, (1, 2): 56, (0, 3): 18, (1, 3): 55, (2, 3): 4,
    (0, 4): 3, (1, 4): 45, (2, 4): 22, (3, 4): 24,
    (0, 5): 45, (1, 5): 3, (2, 5): 58, (3, 5): 57, (4, 5): 46,
}


def normalize(text):
    return "".join(
        char for char in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(char)
    )


def geoapify(path, **params):
    query = urlencode({**params, "apiKey": API_KEY})
    with urlopen(f"https://api.geoapify.com/v1/{path}?{query}", timeout=8) as response:
        return json.load(response)


def in_coverage(item):
    state = normalize(item.get("state") or "")
    code = (item.get("state_code") or "").upper()
    return item.get("country_code") == "ar" and (
        code in {"B", "C", "AR-B", "AR-C"}
        or state in {"buenos aires", "buenos aires province", "provincia de buenos aires",
                     "ciudad autonoma de buenos aires", "autonomous city of buenos aires",
                     "buenos aires autonomous city", "capital federal", "caba"}
    )


def street_suggestion(street, area):
    return {"label": f"{street}, {area}", "street": street, "area": area, "kind": "street"}


def addresses(query):
    if len(query) < 3:
        return []
    typed_street = normalize(query.split(",", 1)[0]).strip()
    number_match = re.search(r"\s(\d+[a-z]?)$", typed_street)
    number = number_match.group(1) if number_match else None

    if not API_KEY:
        streets = [street_suggestion(street, area) for street, area in DEMO_STREETS]
        candidates = (
            [{**address, "kind": "address"} for address in DEMO_ADDRESSES]
            if number else streets
        )
        words = re.findall(r"\w+", normalize(query))
        return [option for option in candidates if all(
            (word in re.findall(r"\w+", normalize(option["label"])) if word == number
             else word in normalize(option["label"])) for word in words
        )]

    params = {"text": query, "filter": "countrycode:ar", "lang": "es", "format": "json", "limit": 15}
    options = address_options(geoapify("geocode/autocomplete", **params), number)
    if number and not options:
        options = address_options(geoapify("geocode/search", **params), number)
    return options


def address_options(data, number):
    options = {}
    for item in data.get("results", []):
        street = item.get("street") or (item.get("name") if item.get("result_type") == "street" else None)
        if not in_coverage(item) or not street:
            continue
        if item.get("housenumber"):
            if number and normalize(str(item["housenumber"])) != number:
                continue
            if item.get("formatted") and item.get("lat") is not None and item.get("lon") is not None:
                options[item["formatted"]] = {
                    "label": item["formatted"], "lat": item["lat"], "lon": item["lon"], "kind": "address",
                }
        elif not number and item.get("result_type") == "street":
            area = item.get("address_line2") or item.get("city") or item.get("state")
            if area:
                option = street_suggestion(street, area)
                options[option["label"]] = option
    return list(options.values())[:8]


def route(params):
    points = []
    for field in ("origin", "destination"):
        lat, lon = map(float, params.get(field, [""])[0].split(","))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
        points.append((lat, lon))
    if points[0] == points[1]:
        raise ValueError
    if not API_KEY:
        indexed = [(entry["lat"], entry["lon"]) for entry in DEMO_ADDRESSES]
        return DEMO_DISTANCES[tuple(sorted(indexed.index(point) for point in points))]
    data = geoapify("routing", waypoints="|".join(f"{lat},{lon}" for lat, lon in points), mode="drive")
    distance = data["features"][0]["properties"]["distance"]
    if not isinstance(distance, (int, float)) or not math.isfinite(distance) or distance <= 0:
        raise ValueError
    return distance / 1000


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_request(self, code="-", size="-"):
        # Do not write searched addresses or routing coordinates to the console.
        self.log_message("%s %s %s", self.command, urlsplit(self.path).path, code)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in STATIC_FILES:
            super().do_GET()
            return
        params = parse_qs(url.query)
        demo = not API_KEY
        try:
            if url.path == "/api/mode":
                self.send_json({"demo": demo})
            elif url.path == "/api/addresses":
                query = params.get("q", [""])[0].strip()
                if len(query) > 160:
                    self.send_json({"error": "La dirección es demasiado larga."}, 400)
                    return
                self.send_json({"addresses": addresses(query), "demo": demo})
            elif url.path == "/api/route":
                self.send_json({"km": route(params), "demo": demo})
            else:
                self.send_json({"error": "Página inexistente."}, 404)
        except (ValueError, KeyError, IndexError):
            self.send_json({"error": "No pudimos encontrar un recorrido válido para esos puntos."}, 422)
        except HTTPError as error:
            message = {
                401: "Geoapify rechazó la clave configurada.",
                403: "Geoapify rechazó la clave o sus permisos.",
                429: "Geoapify alcanzó su límite de consultas. Probá más tarde.",
            }.get(error.code, "El servicio de direcciones o rutas no está disponible.")
            self.send_json({"error": message}, 502)
        except (URLError, TimeoutError):
            self.send_json({"error": "El servicio de direcciones o rutas no está disponible. Probá de nuevo."}, 502)

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8000), Handler) as server:
        print("Rapidd: http://localhost:8000")
        server.serve_forever()
