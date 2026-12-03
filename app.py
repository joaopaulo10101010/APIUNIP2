from flask import Flask, render_template, request, redirect, url_for, jsonify, abort
#from flask import flash
#from Sensor import *
from SensorRepositorio import *
from Funcoes import *
from Connection import Conexao
import datetime
import json
import os
import threading
import time
import uuid

import paho.mqtt.client as mqtt

app = Flask(__name__)
app.secret_key = "chave123"

con = Conexao()
sensor = SensorRepositorio()


@app.route("/lista/<string:componente>", methods=["GET"])
def lista(componente):

    if componente == "":
        componente = "LDR"

    ExibeInformacao(con, f"Carregando página {componente}")

    lista = sensor.SensorLista(con, componente)

    medias = SensorRepositorio.SensorMediaDiaria(
        con,
        componente
    )

    unidades = {
        "LDR": "%",
        "MQ135": "ppm",
        "BMP280": "hPa",
        "DHT22": "%",
        "LDRTEMP": "°C"
    }

    if componente == "LDR":
        pagina = f"index.html"
    else:
        pagina = f"{componente}.html"

    return render_template(
        pagina,
        lista=lista,
        medias=medias,
        unidade=unidades.get(componente, ""),
        componente=componente
    )

@app.route("/", methods=["GET"])
def inicio():
    return redirect(url_for("lista",componente="LDR"))

@app.route("/sensor/insert", methods=["POST"])
def receber_sensor():

    try:

        ExibeInformacao(con,"Recebendo pacotes externos...")

        dados = request.get_json()

        sensore = str(dados["Sensor"]).upper()
        valorcoletado = dados["VALORCOLETADO"]

        codigo, motivo = SensorRepositorio.ReceberLeitura(con, sensore, valorcoletado, "HTTP")

        if not codigo:
            return jsonify({"mensagem": f"Leitura rejeitada: {motivo}"}), 400

        clienteMqtt.publicar_leitura(codigo)

        return jsonify({"mensagem": "Dados recebidos com sucesso!"})

    except Exception as ex:

        ExibeErro(ex,con,"Erro no EndPoint receber sensor")
        return jsonify({"mensagem": "Erro no envio"}), 500

    finally:

        ExibeInformacao(con,"Encerrando rotina recebimento...")

def acesso_local():
    return request.remote_addr in ("127.0.0.1", "::1")

@app.context_processor
def dados_log():
    return {"mostrar_log": acesso_local() and SensorRepositorio.ExisteLog(con)}

@app.route("/log", methods=["GET"])
def pagina_log():

    if not acesso_local():
        abort(404)

    tipo = request.args.get("tipo", default="TODOS").upper()

    if tipo not in ["TODOS", "INFO", "ERRO"]:
        tipo = "TODOS"

    limite = 500

    return render_template(
        "log.html",
        registros=SensorRepositorio.ListarLog(con, tipo, limite),
        tipo=tipo,
        limite=limite
    )

@app.route("/api/atual", methods=["GET"])
def valores_atuais():
    return jsonify(SensorRepositorio.UltimosValores(con))

@app.route("/api/estacao", methods=["GET"])
def dados_estacao():
    return jsonify(SensorRepositorio.BuscarEstacao(con))

@app.route("/api/novos/<string:componente>", methods=["GET"])
def novas_leituras(componente):

    depoisDe = request.args.get("depois", default=0, type=int)

    return jsonify({
        "leituras": SensorRepositorio.NovasLeituras(con, componente, depoisDe),
        "medias": SensorRepositorio.SensorMediaDiaria(con, componente)
    })

@app.route("/publico", methods=["GET"])
def pagina_publica():
    return render_template("publico.html")


MQTT_BROKER = "broker.hivemq.com"
MQTT_PORTA = 1883
MQTT_TOPICO_BASE = "unip/grupo13/estacao"
MQTT_TOPICO_HISTORICO = "unip/grupo13/historico"
MQTT_TOPICO_LOCALIZACAO = "unip/grupo13/localizacao"

QTD_LEITURAS_HISTORICO = 60
QTD_DIAS_HISTORICO = 30
INTERVALO_HISTORICO_SEGUNDOS = 10


class ClienteMQTT:

    def __init__(self, con: Conexao):
        self.con = con
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"apiunip2-backend-{uuid.uuid4().hex[:8]}",
        )
        self.client.on_connect = self._ao_conectar
        self.client.on_disconnect = self._ao_desconectar
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.ultimo_historico = {}
        self.historico_pendente = set()
        self.trava_historico = threading.Lock()


    def _ao_conectar(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            ExibeInformacao(self.con, f"MQTT conectado em {MQTT_BROKER}:{MQTT_PORTA}")
            self.publicar_localizacao()
            threading.Thread(target=self.publicar_todos_historicos, daemon=True).start()
        else:
            ExibeInformacao(self.con, f"MQTT falhou ao conectar: {reason_code}")

    def _ao_desconectar(self, client, userdata, flags, reason_code, properties):
        ExibeInformacao(self.con, f"MQTT desconectado ({reason_code}). Tentando reconectar...")

    def publicar_leitura(self, codigo: int):
        try:
            leitura = SensorRepositorio.BuscarLeitura(self.con, codigo)

            if not leitura:
                return

            dados = {"Sensor": leitura["sensor"], "VALOR": leitura["valor"]}
            self.client.publish(f"{MQTT_TOPICO_BASE}/{leitura['sensor']}", json.dumps(dados), qos=1, retain=True)
            self.publicar_historico(leitura["sensor"])

        except Exception as ex:
            ExibeErro(ex, self.con, f"Erro ao publicar no MQTT a leitura {codigo} do banco")

    def buscar_localizacao_windows(self):
        ExibeInformacao(self.con, "Windows: buscando a localização da estação...")

        dados, motivo = ObterLocalizacaoWindows()

        if not dados:
            ExibeInformacao(self.con, f"Windows: localização indisponível ({motivo}).")
            return

        try:
            SensorRepositorio.GravarLocalizacao(self.con, dados, "WINDOWS")
            self.publicar_localizacao()

        except Exception as ex:
            ExibeErro(ex, self.con, "Erro ao gravar a localização obtida pelo Windows")

    def publicar_localizacao(self):
        try:
            estacao = SensorRepositorio.BuscarEstacao(self.con)

            if not estacao:
                return

            self.client.publish(MQTT_TOPICO_LOCALIZACAO, json.dumps(estacao), qos=1, retain=True)
            ExibeInformacao(self.con, f"MQTT: localização da estação publicada: {estacao['latitude']}, {estacao['longitude']}")

        except Exception as ex:
            ExibeErro(ex, self.con, "Erro ao publicar a localização da estação")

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
        threading.Thread(target=self.buscar_localizacao_windows, name="localizacao-windows", daemon=True).start()

        def _rodar():
            self.client.connect_async(MQTT_BROKER, MQTT_PORTA, keepalive=60)
            self.client.loop_forever(retry_first_connection=True)

        threading.Thread(target=_rodar, name="mqtt-subscriber", daemon=True).start()


clienteMqtt = ClienteMQTT(con)

if __name__ == "__main__":

    MODO_DEBUG = True

    if not MODO_DEBUG or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        clienteMqtt.iniciar()

    app.run(host="0.0.0.0", port=5000, debug=MODO_DEBUG)