import datetime
import json
import threading
import time
import uuid

import paho.mqtt.client as mqtt

from Connection import Conexao
from Funcoes import ExibeErro, ExibeInformacao
from SensorRepositorio import SensorRepositorio

MQTT_BROKER = "broker.hivemq.com"
MQTT_PORTA = 1883
MQTT_TOPICO_BASE = "unip/grupo13/estacao"
MQTT_TOPICO_ASSINATURA = MQTT_TOPICO_BASE + "/#"
MQTT_TOPICO_HISTORICO = "unip/grupo13/historico"

QTD_LEITURAS_HISTORICO = 60
QTD_DIAS_HISTORICO = 30
INTERVALO_HISTORICO_SEGUNDOS = 10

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
        self.ultimo_historico = {}
        self.historico_pendente = set()
        self.trava_historico = threading.Lock()


    def _ao_conectar(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            ExibeInformacao(self.con, f"MQTT conectado em {MQTT_BROKER}:{MQTT_PORTA}")
            client.subscribe(MQTT_TOPICO_ASSINATURA, qos=1)
            ExibeInformacao(self.con, f"MQTT assinando o tópico '{MQTT_TOPICO_ASSINATURA}'")
            threading.Thread(target=self.publicar_todos_historicos, daemon=True).start()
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
            self.publicar_historico(sensor)

        except Exception as ex:
            ExibeErro(ex, self.con, f"Erro ao processar mensagem MQTT do tópico {msg.topic}")


    def montar_historico(self, sensor: str):
        fuso = datetime.datetime.now().astimezone().strftime("%z")
        fuso = f"{fuso[:3]}:{fuso[3:]}"

        registros = self.con.BuscaTodos("""
            SELECT
                strftime('%Y-%m-%dT%H:%M:%S', p.data_hora_registro) AS hora,
                r.valor AS valor
            FROM tb_pacotesRecebidos p
            INNER JOIN tb_sensores s ON p.sensor_codigo = s.codigo
            INNER JOIN tb_resultadosProcessados r ON r.pacoteRecebido_codigo = p.codigo
            WHERE s.nome = ?
            ORDER BY p.codigo DESC
            LIMIT ?
        """, (sensor, QTD_LEITURAS_HISTORICO))

        leituras = [
            {"hora": registro["hora"] + fuso, "valor": registro["valor"]}
            for registro in reversed(registros)
        ]

        medias = SensorRepositorio.SensorMediaDiaria(self.con, sensor)[-QTD_DIAS_HISTORICO:]

        return {"Sensor": sensor, "leituras": leituras, "medias": medias}

    def publicar_historico(self, sensor: str, forcar: bool = False):
        agora = time.monotonic()

        with self.trava_historico:
            espera = INTERVALO_HISTORICO_SEGUNDOS - (agora - self.ultimo_historico.get(sensor, 0))

            if not forcar and espera > 0:
                if sensor not in self.historico_pendente:
                    self.historico_pendente.add(sensor)
                    threading.Timer(espera, self._publicar_pendente, args=(sensor,)).start()
                return

            self.ultimo_historico[sensor] = agora

        try:
            historico = self.montar_historico(sensor)
            self.client.publish(
                f"{MQTT_TOPICO_HISTORICO}/{sensor}",
                json.dumps(historico),
                qos=1,
                retain=True,
            )
            ExibeInformacao(self.con, f"MQTT histórico publicado: {sensor} ({len(historico['leituras'])} leituras)")
        except Exception as ex:
            ExibeErro(ex, self.con, f"Erro ao publicar histórico do sensor {sensor}")

    def _publicar_pendente(self, sensor: str):
        with self.trava_historico:
            self.historico_pendente.discard(sensor)
        self.publicar_historico(sensor, forcar=True)

    def publicar_todos_historicos(self):
        for sensor in FAIXAS_VALIDAS:
            self.publicar_historico(sensor, forcar=True)

    def iniciar(self):
        def _rodar():
            self.client.connect_async(MQTT_BROKER, MQTT_PORTA, keepalive=60)
            self.client.loop_forever(retry_first_connection=True)

        threading.Thread(target=_rodar, name="mqtt-subscriber", daemon=True).start()
