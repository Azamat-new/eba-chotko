import os
import random
from flask import Flask, render_template_string, request, jsonify
import osmnx as ox
import networkx as nx
import folium

app = Flask(__name__)

# Загружаем граф Бишкека один раз при старте
print("Загрузка карты Бишкека...")
G = ox.graph_from_place("Bishkek, Kyrgyzstan", network_type="drive")
G = ox.distance.add_edge_lengths(G)

for u, v, k, data in G.edges(keys=True, data=True):
    speed = 50 * random.uniform(0.3, 1.0)
    length_km = data['length'] / 1000
    data['time'] = length_km / speed

print("Карта загружена!")

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Google Maps Mini — Бишкек</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', sans-serif; background: #0f0f23; color: #fff; min-height: 100vh; }
        .header { background: #1a1a3e; padding: 20px; text-align: center; }
        .header h1 { font-size: 28px; }
        .header p { color: #aaa; margin-top: 5px; }
        .form-container { max-width: 600px; margin: 30px auto; padding: 0 20px; }
        .input-group { margin-bottom: 15px; }
        .input-group label { display: block; margin-bottom: 5px; color: #ccc; }
        .input-group input {
            width: 100%; padding: 12px; border: 2px solid #333;
            border-radius: 8px; background: #1a1a3e; color: #fff;
            font-size: 16px; outline: none;
        }
        .input-group input:focus { border-color: #4a90d9; }
        .btn {
            width: 100%; padding: 14px; background: #4a90d9;
            color: #fff; border: none; border-radius: 8px;
            font-size: 18px; cursor: pointer; margin-top: 10px;
        }
        .btn:hover { background: #3a7bc8; }
        .btn:disabled { background: #555; cursor: wait; }
        .map-container { max-width: 900px; margin: 20px auto; padding: 0 20px; }
        .map-container iframe { width: 100%; height: 500px; border: 2px solid #333; border-radius: 10px; }
        .status { text-align: center; margin: 15px; color: #4a90d9; font-size: 16px; }
        .error { color: #e74c3c; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🗺️ Google Maps Mini — Бишкек</h1>
        <p>Построй маршрут по городу с учётом трафика</p>
    </div>

    <div class="form-container">
        <div class="input-group">
            <label>Откуда:</label>
            <input type="text" id="start" placeholder="например: Бишкек, ул. Киевская 100">
        </div>
        <div class="input-group">
            <label>Куда:</label>
            <input type="text" id="end" placeholder="например: Бишкек, ул. Абдрахманова 150">
        </div>
        <button class="btn" id="buildBtn" onclick="buildRoute()">🚗 Построить маршрут</button>
    </div>

    <div id="status" class="status"></div>
    <div id="mapContainer" class="map-container"></div>

    <script>
        async function buildRoute() {
            const start = document.getElementById('start').value;
            const end = document.getElementById('end').value;
            if (!start || !end) { alert('Введите оба адреса!'); return; }

            const btn = document.getElementById('buildBtn');
            const status = document.getElementById('status');
            btn.disabled = true;
            btn.textContent = '⏳ Строю маршрут...';
            status.textContent = 'Вычисляю оптимальный путь...';
            status.className = 'status';

            try {
                const resp = await fetch('/route', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({start, end})
                });
                const data = await resp.json();
                if (data.error) {
                    status.textContent = 'Ошибка: ' + data.error;
                    status.className = 'status error';
                } else {
                    status.textContent = 'Маршрут построен!';
                    document.getElementById('mapContainer').innerHTML =
                        '<iframe srcdoc="' + data.map_html.replace(/"/g, '&quot;') + '"></iframe>';
                }
            } catch (e) {
                status.textContent = 'Ошибка соединения';
                status.className = 'status error';
            }
            btn.disabled = false;
            btn.textContent = '🚗 Построить маршрут';
        }
    </script>
</body>
</html>
'''


@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route('/route', methods=['POST'])
def route():
    try:
        data = request.get_json()
        start = data.get('start', '')
        end = data.get('end', '')

        orig_point = ox.geocode(start)
        dest_point = ox.geocode(end)

        orig = ox.distance.nearest_nodes(G, orig_point[1], orig_point[0])
        dest = ox.distance.nearest_nodes(G, dest_point[1], dest_point[0])

        path = nx.astar_path(G, orig, dest, weight='time')
        coords = [(G.nodes[n]['y'], G.nodes[n]['x']) for n in path]

        m = folium.Map(location=coords[0], zoom_start=13)
        folium.Marker(coords[0], tooltip="Старт", icon=folium.Icon(color="green")).add_to(m)
        folium.Marker(coords[-1], tooltip="Финиш", icon=folium.Icon(color="red")).add_to(m)
        folium.PolyLine(coords, color="blue", weight=5).add_to(m)

        # Фейковые автобусы
        bus_colors = ["purple", "orange", "darkred", "cadetblue", "pink",
                      "darkgreen", "black", "lightblue", "gray", "beige"]
        for i in range(min(10, len(coords) - 1)):
            si = random.randint(0, len(coords) - 2)
            ei = min(si + random.randint(3, 10), len(coords))
            folium.PolyLine(
                coords[si:ei], color=bus_colors[i], weight=3,
                dash_array="5,10", tooltip=f"Автобус №{i+1}"
            ).add_to(m)

        return jsonify({"map_html": m._repr_html_()})

    except Exception as e:
        return jsonify({"error": str(e)})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
