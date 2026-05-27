from flask import Flask, request, jsonify, render_template_string
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os

app = Flask(__name__)

DB_DIR = os.getenv("AGROSENSE_DB_DIR", "/var/data")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "agrosense.db")

app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class SensorReading(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    received_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    temperature = db.Column(db.Float)
    humidity = db.Column(db.Float)
    light_lux = db.Column(db.Float)
    soil_raw = db.Column(db.Integer)
    rain_raw = db.Column(db.Integer)
    water_level_raw = db.Column(db.Integer)
    pump_on = db.Column(db.Boolean, default=False)
    raining = db.Column(db.Boolean, default=False)
    soil_dry = db.Column(db.Boolean, default=False)
    ai_action = db.Column(db.String(64))
    predicted_soil_raw_after = db.Column(db.Float)
    predicted_water_in_min = db.Column(db.Integer)
    water_required_after_min = db.Column(db.Integer)

with app.app_context():
    db.create_all()

HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AgroSense AI Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.30.0.min.js"></script>
  <style>
    body{font-family:Arial,sans-serif;background:#f5f7fb;margin:0;color:#123}
    .wrap{max-width:1200px;margin:0 auto;padding:16px}
    .grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
    .card{background:#fff;border-radius:14px;padding:14px;box-shadow:0 6px 18px rgba(0,0,0,.07)}
    .big{font-size:28px;font-weight:700}
    .muted{color:#667}
    .two{display:grid;grid-template-columns:1.2fr .8fr;gap:12px;margin-top:12px}
    .chart{height:360px}
    .smallchart{height:260px}
    @media (max-width:900px){.grid,.two{grid-template-columns:1fr}}
    .pill{display:inline-block;padding:4px 10px;border-radius:999px;background:#e8f2ff;color:#135}
  </style>
</head>
<body>
<div class="wrap">
  <h1>AgroSense AI Dashboard <span class="pill">Live</span></h1>

  <div class="grid">
    <div class="card"><div class="muted">Temperature</div><div class="big" id="temp">--</div></div>
    <div class="card"><div class="muted">Humidity</div><div class="big" id="hum">--</div></div>
    <div class="card"><div class="muted">Soil Raw</div><div class="big" id="soil">--</div></div>
    <div class="card"><div class="muted">Pump</div><div class="big" id="pump">--</div></div>
  </div>

  <div class="grid" style="margin-top:12px">
    <div class="card"><div class="muted">AI Decision</div><div class="big" id="ai_decision">--</div></div>
    <div class="card"><div class="muted">Water In</div><div class="big" id="water_in">--</div></div>
    <div class="card"><div class="muted">Moisture After</div><div class="big" id="after">--</div></div>
    <div class="card"><div class="muted">Irrigation After</div><div class="big" id="when">--</div></div>
  </div>

  <div class="two">
    <div class="card"><div id="gauges" class="chart"></div></div>
    <div class="card"><div id="health" class="smallchart"></div></div>
  </div>

  <div class="card" style="margin-top:12px"><div id="trend" class="chart"></div></div>
</div>

<script>
async function fetchData(){
  const r = await fetch('/api/latest');
  return await r.json();
}

function cropHealth(d){
  let s = 100;
  if(d.soil_dry) s -= 35;
  if(d.raining) s += 5;
  if((d.temperature ?? 0) > 34) s -= 10;
  if((d.humidity ?? 100) < 35) s -= 8;
  return Math.max(0, Math.min(100, s));
}

async function update(){
  const d = await fetchData();
  if(!d || Object.keys(d).length === 0) return;

  document.getElementById('temp').innerText = (d.temperature ?? '--') + ' °C';
  document.getElementById('hum').innerText = (d.humidity ?? '--') + ' %';
  document.getElementById('soil').innerText = d.soil_raw ?? '--';
  document.getElementById('pump').innerText = d.pump_on ? 'ON' : 'OFF';

  document.getElementById('ai_decision').innerText = d.ai_action ?? '--';
  document.getElementById('water_in').innerText = (d.predicted_water_in_min ?? '--') + ' min';
  document.getElementById('after').innerText = (d.predicted_soil_raw_after ?? '--');
  document.getElementById('when').innerText = (d.water_required_after_min ?? '--') + ' min';

  const health = cropHealth(d);

  Plotly.newPlot('gauges', [
    {type:'indicator', mode:'gauge+number', value:d.temperature ?? 0, title:{text:'Temp °C'}, gauge:{axis:{range:[null,50]}}},
    {type:'indicator', mode:'gauge+number', value:d.humidity ?? 0, title:{text:'Humidity %'}, gauge:{axis:{range:[0,100]}}},
    {type:'indicator', mode:'gauge+number', value:health, title:{text:'Health Score'}, gauge:{axis:{range:[0,100]}}}
  ], {margin:{t:30,b:10,l:10,r:10}, grid:{rows:1, columns:3, pattern:'independent'}});

  Plotly.newPlot('health', [{
      values:[health, 100-health],
      labels:['Healthy', 'Risk'],
      type:'pie',
      hole:.55,
      textinfo:'label+percent'
  }], {title:'Crop Health'});

  const hist = await (await fetch('/api/history')).json();
  Plotly.newPlot('trend', [
    {x:hist.map(v=>v.received_at), y:hist.map(v=>v.soil_raw), type:'scatter', mode:'lines+markers', name:'Soil Raw'},
    {x:hist.map(v=>v.received_at), y:hist.map(v=>v.predicted_soil_raw_after), type:'scatter', mode:'lines+markers', name:'Predicted'},
    {x:hist.map(v=>v.received_at), y:hist.map(v=>v.temperature), type:'scatter', mode:'lines+markers', name:'Temp'}
  ], {title:'Sensor Trend', xaxis:{title:'Time'}, yaxis:{title:'Value'}});
}

setInterval(update, 5000);
update();
</script>
</body>
</html>
"""

def predict_irrigation(data):
    soil = float(data.get("soil_raw", 0) or 0)
    temp = float(data.get("temperature", 0) or 0)
    hum = float(data.get("humidity", 0) or 0)
    rain = bool(data.get("raining", False))

    drying_rate = 0.0
    drying_rate += max(0, temp - 25) * 12
    drying_rate += max(0, 60 - hum) * 4
    drying_rate += 18 if not rain else -15

    predicted_soil_after = soil + drying_rate
    threshold = 1800

    if rain:
        ai_action = "NO IRRIGATION"
        predicted_water_in_min = 999
        water_required_after_min = 999
    else:
        if predicted_soil_after > threshold:
            ai_action = "IRRIGATION NEEDED"
            deficit = predicted_soil_after - threshold
            predicted_water_in_min = max(5, int(deficit / 25))
            water_required_after_min = predicted_water_in_min
        else:
            ai_action = "NO IRRIGATION"
            predicted_water_in_min = max(5, int((threshold - predicted_soil_after) / 25))
            water_required_after_min = predicted_water_in_min

    return {
        "ai_action": ai_action,
        "predicted_soil_raw_after": round(predicted_soil_after, 2),
        "predicted_water_in_min": int(predicted_water_in_min),
        "water_required_after_min": int(water_required_after_min),
    }

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/sensor-data", methods=["POST"])
def sensor_data():
    data = request.get_json(force=True)
    prediction = predict_irrigation(data)

    rain = bool(data.get("raining", False))
    soil = int(data.get("soil_raw", 0) or 0)
    soil_dry = soil > 1800

    row = SensorReading(
        temperature=data.get("temperature"),
        humidity=data.get("humidity"),
        light_lux=data.get("light_lux"),
        soil_raw=data.get("soil_raw"),
        rain_raw=data.get("rain_raw"),
        water_level_raw=data.get("water_level_raw"),
        pump_on=(data.get("pump_on", False) if not rain else False),
        raining=rain,
        soil_dry=soil_dry,
        ai_action=prediction["ai_action"],
        predicted_soil_raw_after=prediction["predicted_soil_raw_after"],
        predicted_water_in_min=prediction["predicted_water_in_min"],
        water_required_after_min=prediction["water_required_after_min"]
    )

    db.session.add(row)
    db.session.commit()
    return jsonify({"status": "ok", "prediction": prediction})

@app.route("/api/latest")
def api_latest():
    row = SensorReading.query.order_by(SensorReading.id.desc()).first()
    if not row:
        return jsonify({})
    return jsonify({
        "received_at": row.received_at.isoformat(),
        "temperature": row.temperature,
        "humidity": row.humidity,
        "light_lux": row.light_lux,
        "soil_raw": row.soil_raw,
        "rain_raw": row.rain_raw,
        "water_level_raw": row.water_level_raw,
        "pump_on": row.pump_on,
        "raining": row.raining,
        "soil_dry": row.soil_dry,
        "ai_action": row.ai_action,
        "predicted_soil_raw_after": row.predicted_soil_raw_after,
        "predicted_water_in_min": row.predicted_water_in_min,
        "water_required_after_min": row.water_required_after_min
    })

@app.route("/api/history")
def api_history():
    rows = SensorReading.query.order_by(SensorReading.id.desc()).limit(200).all()
    rows.reverse()
    return jsonify([
        {
            "received_at": r.received_at.isoformat(),
            "temperature": r.temperature,
            "humidity": r.humidity,
            "soil_raw": r.soil_raw,
            "predicted_soil_raw_after": r.predicted_soil_raw_after,
            "ai_action": r.ai_action
        }
        for r in rows
    ])

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)