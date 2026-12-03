"""
Simula o ESP32 publicando leituras no broker MQTT.
Use para testar o backend sem a placa:

    1) Em um terminal:  python app.py
    2) Em outro:        python testar_mqtt.py

As leituras devem aparecer no terminal do Flask e no dashboard.
"""

import json
import random
import time

import paho.mqtt.client as mqtt

from MqttCliente import MQTT_BROKER, MQTT_PORTA, MQTT_TOPICO_BASE

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"simulador-{random.randint(0, 99999)}")
client.connect(MQTT_BROKER, MQTT_PORTA, keepalive=60)
client.loop_start()

for _ in range(5):
    leituras = {
        "LDR": random.randint(0, 4095),
        "MQ135": random.randint(200, 1800),
        "BMP280": round(random.uniform(920, 1015), 2),
        "DHT22": round(random.uniform(40, 90), 1),
        "LDRTEMP": round(random.uniform(18, 32), 1),
    }
    for sensor, valor in leituras.items():
        topico = f"{MQTT_TOPICO_BASE}/{sensor}"
        payload = json.dumps({"Sensor": sensor, "VALORCOLETADO": valor})
        client.publish(topico, payload, qos=1).wait_for_publish()
        print("Publicado", topico, payload)
    time.sleep(2)

client.loop_stop()
client.disconnect()
