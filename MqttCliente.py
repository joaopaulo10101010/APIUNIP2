import datetime
import json
import threading
import uuid

import paho.mqtt.client as mqtt

from Connection import Conexao
from Funcoes import ExibeErro, ExibeInformacao
from SensorRepositorio import SensorRepositorio

MQTT_BROKER = "broker.hivemq.com"
MQTT_PORTA = 1883
MQTT_TOPICO_BASE = "unip/grupo13/estacao"
MQTT_TOPICO_ASSINATURA = MQTT_TOPICO_BASE + "/#"

FAIXAS_VALIDAS = {
    "LDR": (0, 4095),
    "MQ135": (0, 4095),
    "BMP280": (300, 1100),
    "DHT22": (0, 100),
    "LDRTEMP": (-40, 85),
}


def ValidarLeitura(sensor: str, valor) -> bool:
    if sensor not in FAIXAS_VALIDAS:
        return False
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return False
    minimo, maximo = FAIXAS_VALIDAS[sensor]
    return minimo <= valor <= maximo


class ClienteMQTT:

    def __init__(self, con: Conexao):
        self.con = con
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"apiunip2-backend-{uuid.uuid4().hex[:8]}",
        )
        self.client.on_connect = self._ao_conectar
        self.client.on_disconnect = self._ao_desconectar
        self.client.on_message = self._ao_receber
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)


    def _ao_conectar(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            ExibeInformacao(self.con, f"MQTT conectado em {MQTT_BROKER}:{MQTT_PORTA}")
            client.subscribe(MQTT_TOPICO_ASSINATURA, qos=1)
            ExibeInformacao(self.con, f"MQTT assinando o tópico '{MQTT_TOPICO_ASSINATURA}'")
        else:
            ExibeInformacao(self.con, f"MQTT falhou ao conectar: {reason_code}")

    def _ao_desconectar(self, client, userdata, flags, reason_code, properties):
        ExibeInformacao(self.con, f"MQTT desconectado ({reason_code}). Tentando reconectar...")

    def _ao_receber(self, client, userdata, msg):
        if msg.retain:
            return

        try:
            dados = json.loads(msg.payload.decode("utf-8"))

            sensor = str(dados.get("Sensor") or msg.topic.split("/")[-1]).upper()
            valor = dados.get("VALORCOLETADO")

            if not ValidarLeitura(sensor, valor):
                ExibeErro(
                    ValueError(f"Leitura rejeitada: {sensor} = {valor}"),
                    self.con,
                    f"MQTT tópico {msg.topic}",
                )
                return

            horadoregistro = datetime.datetime.now()
            SensorRepositorio.ConsumirDadosJson(self.con, sensor, horadoregistro, float(valor))
            ExibeInformacao(self.con, f"MQTT recebido e salvo: {sensor} = {valor} ({msg.topic})")

        except Exception as ex:
            ExibeErro(ex, self.con, f"Erro ao processar mensagem MQTT do tópico {msg.topic}")


    def iniciar(self):
        def _rodar():
            self.client.connect_async(MQTT_BROKER, MQTT_PORTA, keepalive=60)
            self.client.loop_forever(retry_first_connection=True)

        threading.Thread(target=_rodar, name="mqtt-subscriber", daemon=True).start()
