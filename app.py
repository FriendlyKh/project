from flask import Flask, render_template, request, jsonify
import json, os, urllib.request, urllib.parse
import openpyxl

app = Flask(__name__)
PINS_FILE = "pins.json"
EXCEL_FILE = "locations.xlsx"

def load_pins():
    if os.path.exists(PINS_FILE):
        with open(PINS_FILE, "r") as f:
            return json.load(f)
    return []

def save_pins(pins):
    with open(PINS_FILE, "w") as f:
        json.dump(pins, f, indent=2)

@app.route("/")
def map():
    return render_template("map.html")

@app.route("/admin")
def admin():
    return render_template("admin.html")

@app.route("/api/pins", methods=["GET"])
def get_pins():
    return jsonify(load_pins())

@app.route("/api/pins", methods=["POST"])
def add_pin():
    data = request.json
    pins = load_pins()
    pins.append({
        "lat": data["lat"],
        "lng": data["lng"],
        "address": data["address"],
        "description": data["description"],
        "open_time": data.get("open_time", ""),
        "close_time": data.get("close_time", ""),
        "ratings": []
    })
    save_pins(pins)
    return jsonify({"success": True})

@app.route("/api/pins/<int:index>", methods=["DELETE"])
def delete_pin(index):
    pins = load_pins()
    if 0 <= index < len(pins):
        pins.pop(index)
        save_pins(pins)
        return jsonify({"success": True})
    return jsonify({"success": False}), 404

@app.route("/api/pins/<int:index>/rate", methods=["POST"])
def rate_pin(index):
    data = request.json
    rating = int(data.get("rating", 0))
    if not 1 <= rating <= 5:
        return jsonify({"success": False, "error": "Invalid rating"}), 400
    pins = load_pins()
    if 0 <= index < len(pins):
        if "ratings" not in pins[index]:
            pins[index]["ratings"] = []
        pins[index]["ratings"].append(rating)
        save_pins(pins)
        ratings = pins[index]["ratings"]
        avg = round(sum(ratings) / len(ratings), 1)
        return jsonify({"success": True, "avg": avg, "count": len(ratings)})
    return jsonify({"success": False}), 404

@app.route("/api/geocode")
def geocode():
    address = request.args.get("address", "")
    encoded = urllib.parse.quote(address)
    url = f"https://nominatim.openstreetmap.org/search?q={encoded}&format=json&limit=1"
    req = urllib.request.Request(url, headers={"User-Agent": "FlaskMapApp/1.0"})
    with urllib.request.urlopen(req) as response:
        results = json.loads(response.read().decode())
    if results:
        return jsonify({
            "lat": float(results[0]["lat"]),
            "lng": float(results[0]["lon"]),
            "display_name": results[0]["display_name"]
        })
    return jsonify({"error": "Address not found"}), 404

@app.route("/api/import-excel", methods=["POST"])
def import_excel():
    if not os.path.exists(EXCEL_FILE):
        return jsonify({"error": "locations.xlsx not found in project folder"}), 404

    wb = openpyxl.load_workbook(EXCEL_FILE)
    ws = wb.active
    results = {"success": [], "failed": []}
    pins = load_pins()
    existing = {p["address"].lower() for p in pins}

    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0] or not row[2]:
            continue
        name, description, address = str(row[0]), str(row[1] or ""), str(row[2])
        open_time  = str(row[3]) if len(row) > 3 and row[3] else ""
        close_time = str(row[4]) if len(row) > 4 and row[4] else ""

        if address.lower() in existing:
            results["failed"].append({"name": name, "reason": "Already exists"})
            continue

        try:
            encoded = urllib.parse.quote(address)
            url = f"https://nominatim.openstreetmap.org/search?q={encoded}&format=json&limit=1"
            req = urllib.request.Request(url, headers={"User-Agent": "FlaskMapApp/1.0"})
            with urllib.request.urlopen(req, timeout=10) as response:
                geo = json.loads(response.read().decode())

            if not geo:
                results["failed"].append({"name": name, "reason": "Address not found"})
                continue

            pins.append({
                "lat": float(geo[0]["lat"]),
                "lng": float(geo[0]["lon"]),
                "address": name,
                "description": description,
                "open_time": open_time,
                "close_time": close_time,
                "ratings": []
            })
            existing.add(address.lower())
            results["success"].append(name)

        except Exception as e:
            results["failed"].append({"name": name, "reason": str(e)})

    save_pins(pins)
    return jsonify(results)

if __name__ == "__main__":
    app.run(debug=True)