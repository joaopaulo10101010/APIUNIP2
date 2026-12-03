from Connection import Conexao
from Sensor import *
from Funcoes import *
import datetime

class SensorRepositorio:

    @staticmethod
    def GravarSensores(con:Conexao, sensor:Sensores):

        valida = con.BuscaValor("codigo","nome","tb_sensores",sensor.nome,"")

        if valida is not None:
            if valida > 0:
                return valida

        query = "INSERT INTO tb_sensores(nome,tipo_valor) VALUES (?, ?)"
        parametros = (sensor.nome, sensor.tipo_valor)

        codigo = con.Comando(query,parametros)

        return codigo

    @staticmethod
    def GravarResultadoProcessado(con:Conexao, ResultP:ResultadosProcessados):

        query = "INSERT INTO tb_resultadosProcessados(pacoteRecebido_codigo,valor) VALUES (?, ?)"
        parametros = (ResultP.pacoteRecebido_codigo , ResultP.valor)
        
        return con.Comando(query,parametros)

    @staticmethod
    def GravarPacoteRecebido(con:Conexao, PacoteR:PacotesRecebidos):

        query = "INSERT INTO tb_pacotesRecebidos(data_hora_registro,sensor_codigo,valor) VALUES (?, ?, ?)"
        parametros = (PacoteR.data_hora_registro, PacoteR.sensor_codigo, PacoteR.valor)
        
        return con.Comando(query,parametros)

    @staticmethod
    def GravarSensor(con:Conexao, Sensor:Sensor):

        try:

            con.IniciarTransacao()

            SensorRepositorio.GravarSensores(con,Sensor.sensor)
            codigo = SensorRepositorio.GravarPacoteRecebido(con,Sensor.pacotesRecebidos)
            Sensor.resultadosProcessados.pacoteRecebido_codigo = codigo
            SensorRepositorio.GravarResultadoProcessado(con,Sensor.resultadosProcessados)

            con.CommitTransacao()

            return codigo

        except Exception as ex:
            
            con.VoltarTransacao()
            raise ex

    @staticmethod
    def SensorLista(con:Conexao,sensornome:str):

        try:

            registros = con.BuscaTodos("""
                SELECT
                    p.codigo AS pacote_codigo,
                    strftime('%d/%m/%Y %H:%M:%S', p.data_hora_registro) AS data_hora_registro,
                    s.codigo AS sensor_codigo,
                    s.nome AS sensor_nome,
                    s.tipo_valor AS tipo_valor,
                    p.valor AS valor_original,
                    r.codigo AS resultado_codigo,
                    r.valor AS valor_processado
                FROM tb_pacotesRecebidos p
                INNER JOIN tb_sensores s ON p.sensor_codigo = s.codigo
                INNER JOIN tb_resultadosProcessados r ON r.pacoteRecebido_codigo = p.codigo
                WHERE s.nome = ?
                ORDER BY p.codigo DESC
            """, (sensornome,))

            lista: list[Sensor] = []

            ExibeInformacao(con,"Query Executada")

            for registro in registros:
                
                sensor = Sensores()
                sensor.codigo = registro["sensor_codigo"]
                sensor.nome = registro["sensor_nome"]
                sensor.tipo_valor = registro["tipo_valor"]

                pacote = PacotesRecebidos()
                pacote.codigo = registro["pacote_codigo"]
                pacote.valor = registro["valor_original"]
                pacote.data_hora_registro = registro["data_hora_registro"]

                resultado = ResultadosProcessados()
                resultado.codigo = registro["resultado_codigo"]
                resultado.valor = registro["valor_processado"]

                obj = Sensor()
                obj.sensor = sensor
                obj.pacotesRecebidos = pacote
                obj.resultadosProcessados = resultado

                lista.append(obj)

            return lista
        
        except Exception as ex:
            ExibeErro(ex,con,"Não foi possivel obter a lista de dados referente ao sensor no metodo SensorLista, classe SensorRepositorio.py")

    @staticmethod
    def TipoDeSensor(sensor: str):

        if sensor.upper() == "LDR":
            return "%"
        if sensor.upper() == "BMP280":
            return "hPa"
        if sensor.upper() == "MQ135":
            return "ppm"
        if sensor.upper() == "LDRTEMP":
            return "°C"
        if sensor.upper() == "DHT22":
            return "%"

    @staticmethod
    def ConsumirDadosJson(con:Conexao,sensor,data,valor):

        objsensor = Sensores()
        objsensor.nome = sensor
        objsensor.tipo_valor = SensorRepositorio.TipoDeSensor(sensor)
        codigo = SensorRepositorio.GravarSensores(con,objsensor)
        objsensor.codigo = codigo

        objpacoteRecebido = PacotesRecebidos()
        objpacoteRecebido.data_hora_registro = data
        objpacoteRecebido.valor = valor
        objpacoteRecebido.sensor_codigo = objsensor.codigo

        objresultPross = ResultadosProcessados()
        objresultPross.valor = SensorRepositorio.ProcessarSensor(con,objsensor.nome,objpacoteRecebido.valor)
        objSensorCompleto = Sensor()

        objSensorCompleto.sensor = objsensor
        objSensorCompleto.pacotesRecebidos = objpacoteRecebido
        objSensorCompleto.resultadosProcessados = objresultPross 

        return SensorRepositorio.GravarSensor(con,objSensorCompleto)

    @staticmethod
    def ProcessarSensor(con: Conexao, sensor: str, valor: float) -> float:

        match sensor:
            case "BMP280":
                return SensorRepositorio.ConverterBMP280(valor)

            case "DHT22":
                return SensorRepositorio.ConverterDHT22(valor)

            case "LDR":
                return SensorRepositorio.ConverterLDR(valor)

            case "MQ135":
                return SensorRepositorio.ConverterMQ135(con, valor)

            case "LDRTEMP":
                return round(valor, 2)

            case _:
                return valor

    @staticmethod
    def ConverterLDR(valor: float):
        porcentagem = (valor / 4095.0) * 100.0
        return round(porcentagem, 2)

    @staticmethod
    def ConverterMQ135(con: Conexao, valor: float):
        atuais = SensorRepositorio.UltimosValores(con)

        temperatura = atuais.get("LDRTEMP", {}).get("valor")
        umidade = atuais.get("DHT22", {}).get("valor")

        return round(SensorRepositorio.CalcularPPMMQ135(valor, temperatura, umidade), 1)

    @staticmethod
    def ConverterBMP280(valor: float):
        return round(valor, 2)

    @staticmethod
    def ConverterDHT22(valor: float):
        return round(valor, 2)

    @staticmethod
    def SensorMediaDiaria(con: Conexao, sensornome: str):
        try:
            query = """
                SELECT
                    date(p.data_hora_registro) AS data,
                    ROUND(AVG(r.valor), 2) AS media,
                    ROUND(MIN(r.valor), 2) AS minima,
                    ROUND(MAX(r.valor), 2) AS maxima
                FROM tb_pacotesRecebidos p
                INNER JOIN tb_sensores s
                    ON p.sensor_codigo = s.codigo
                INNER JOIN tb_resultadosProcessados r
                    ON r.pacoteRecebido_codigo = p.codigo
                WHERE s.nome = ?
                GROUP BY date(p.data_hora_registro)
                ORDER BY date(p.data_hora_registro) ASC
            """

            registros = con.BuscaTodos(query, (sensornome,))

            return [
                {
                    "data": registro["data"],
                    "media": registro["media"],
                    "minima": registro["minima"],
                    "maxima": registro["maxima"]
                }
                for registro in registros
            ]

        except Exception as ex:
            ExibeErro(
                ex,
                con,
                "Erro ao buscar médias diárias do sensor"
            )
            return []

    @staticmethod
    def ReceberLeitura(con:Conexao, sensor, valor, origem:str):

        valido, motivo = SensorRepositorio.ValidarLeitura(con, sensor, valor)

        if not valido:
            GravarLogBanco(con, "REJEITADO", f"{origem}: {motivo}")
            ExibeMsg("REJEITADO", f"{origem}: {motivo}")
            return 0, motivo

        sensor = str(sensor).upper()
        codigo = SensorRepositorio.ConsumirDadosJson(con, sensor, datetime.datetime.now(), float(valor))

        GravarLogBanco(con, "INFO", f"{origem}: leitura recebida e salva ({sensor} = {valor})", codigo)
        ExibeMsg("INFO", f"{origem}: leitura recebida e salva ({sensor} = {valor})")

        return codigo, ""

    @staticmethod
    def BuscarLeitura(con:Conexao, codigo:int):

        registros = con.BuscaTodos("""
            SELECT s.nome AS sensor, r.valor AS valor
            FROM tb_pacotesRecebidos p
            INNER JOIN tb_sensores s ON p.sensor_codigo = s.codigo
            INNER JOIN tb_resultadosProcessados r ON r.pacoteRecebido_codigo = p.codigo
            WHERE p.codigo = ?
        """, (codigo,))

        if not registros:
            return None

        return dict(registros[0])

    @staticmethod
    def ValidarCoordenadas(dados:dict):

        latitude = float(dados["latitude"])
        longitude = float(dados["longitude"])

        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError(f"Coordenadas inválidas: {latitude}, {longitude}")

        precisao = dados.get("precisao_metros")
        precisao = float(precisao) if precisao is not None else None

        return latitude, longitude, precisao

    @staticmethod
    def GravarLocalizacao(con:Conexao, dados:dict, origem:str):

        latitude, longitude, precisao = SensorRepositorio.ValidarCoordenadas(dados)

        con.Comando("""
            INSERT OR REPLACE INTO tb_estacao
                (codigo, latitude, longitude, precisao_metros, origem, data_hora_atualizacao)
            VALUES (1, ?, ?, ?, ?, ?)
        """, (latitude, longitude, precisao, origem, datetime.datetime.now()))

        mensagem = f"Localização da estação definida ({origem}): {latitude}, {longitude}"
        if precisao is not None:
            mensagem += f", precisão de {precisao:.0f} m"
        GravarLogBanco(con, "INFO", mensagem)
        ExibeMsg("INFO", mensagem)

    @staticmethod
    def BuscarEstacao(con:Conexao):

        registros = con.BuscaTodos("""
            SELECT
                nome, latitude, longitude, precisao_metros, origem,
                strftime('%d/%m/%Y %H:%M:%S', data_hora_atualizacao) AS atualizacao
            FROM tb_estacao
            WHERE codigo = 1
        """)

        if not registros:
            return None

        return dict(registros[0])

    @staticmethod
    def ExisteLog(con:Conexao):
        return len(con.BuscaTodos("SELECT 1 FROM tb_log LIMIT 1")) > 0

    @staticmethod
    def ListarLog(con:Conexao, tipo:str, limite:int):

        query = """
            SELECT
                strftime('%d/%m/%Y %H:%M:%S', data_hora_log, 'localtime') AS data_hora,
                tipo,
                descricao,
                pacoteRecebido_codigo AS pacote
            FROM tb_log
        """
        parametros = ()

        if tipo != "TODOS":
            query += " WHERE tipo = ?"
            parametros = (tipo,)

        query += " ORDER BY codigo DESC LIMIT ?"
        parametros += (limite,)

        return [dict(registro) for registro in con.BuscaTodos(query, parametros)]

    @staticmethod
    def UltimosValores(con:Conexao):

        registros = con.BuscaTodos("""
            SELECT
                s.nome AS sensor,
                r.valor AS valor,
                strftime('%d/%m/%Y %H:%M:%S', p.data_hora_registro) AS hora
            FROM tb_pacotesRecebidos p
            INNER JOIN tb_sensores s ON p.sensor_codigo = s.codigo
            INNER JOIN tb_resultadosProcessados r ON r.pacoteRecebido_codigo = p.codigo
            WHERE p.codigo IN (
                SELECT MAX(p2.codigo)
                FROM tb_pacotesRecebidos p2
                INNER JOIN tb_sensores s2 ON p2.sensor_codigo = s2.codigo
                GROUP BY s2.nome
            )
        """)

        return {
            registro["sensor"]: {"valor": registro["valor"], "hora": registro["hora"]}
            for registro in registros
        }

    @staticmethod
    def NovasLeituras(con:Conexao, sensornome:str, depoisDe:int):

        registros = con.BuscaTodos("""
            SELECT
                p.codigo AS codigo,
                strftime('%d/%m/%Y %H:%M:%S', p.data_hora_registro) AS hora,
                r.valor AS valor
            FROM tb_pacotesRecebidos p
            INNER JOIN tb_sensores s ON p.sensor_codigo = s.codigo
            INNER JOIN tb_resultadosProcessados r ON r.pacoteRecebido_codigo = p.codigo
            WHERE s.nome = ? AND p.codigo > ?
            ORDER BY p.codigo ASC
        """, (sensornome, depoisDe))

        return [
            {"codigo": registro["codigo"], "hora": registro["hora"], "valor": registro["valor"]}
            for registro in registros
        ]

    @staticmethod
    def UltimaLeitura(con:Conexao, sensor:str):

        registros = con.BuscaTodos("""
            SELECT p.valor AS valor, p.data_hora_registro AS hora
            FROM tb_pacotesRecebidos p
            INNER JOIN tb_sensores s ON p.sensor_codigo = s.codigo
            WHERE s.nome = ?
            ORDER BY p.codigo DESC
            LIMIT 1
        """, (sensor,))

        if not registros:
            return None

        try:
            hora = datetime.datetime.fromisoformat(str(registros[0]["hora"]))
        except ValueError:
            return None

        return float(registros[0]["valor"]), hora

    @staticmethod
    def ValidarLeitura(con:Conexao, sensor, valor):

        sensor = str(sensor or "").upper()

        if sensor not in FAIXAS_VALIDAS:
            return False, f"Sensor desconhecido: {sensor}"

        try:
            valor = float(valor)
        except (TypeError, ValueError):
            return False, f"Valor não numérico para {sensor}: {valor}"

        minimo, maximo = FAIXAS_VALIDAS[sensor]

        if not minimo <= valor <= maximo:
            return False, f"{sensor} = {valor} fora da faixa física ({minimo} a {maximo})"

        if sensor in VARIACAO_MAXIMA:
            ultima = SensorRepositorio.UltimaLeitura(con, sensor)

            if ultima is not None:
                valor_anterior, hora_anterior = ultima
                segundos = (datetime.datetime.now() - hora_anterior).total_seconds()
                variacao = abs(valor - valor_anterior)

                if segundos <= JANELA_VARIACAO_SEGUNDOS and variacao > VARIACAO_MAXIMA[sensor]:
                    return False, (
                        f"{sensor} = {valor} variou {variacao:.2f} em {segundos:.0f} s "
                        f"(máximo permitido: {VARIACAO_MAXIMA[sensor]})"
                    )

        return True, ""

    @staticmethod
    def TensaoMQ135(valor_bruto: float) -> float:
        return (valor_bruto / MQ135_RESOLUCAO_ADC) * MQ135_TENSAO_REFERENCIA_ADC * MQ135_FATOR_DIVISOR

    @staticmethod
    def ResistenciaRelativaMQ135(tensao: float) -> float:
        tensao = min(max(tensao, 0.001), MQ135_VCC - 0.001)
        return (MQ135_VCC - tensao) / tensao

    @staticmethod
    def FatorCorrecaoMQ135(temperatura: float, umidade: float) -> float:
        if temperatura < 20:
            return MQ135_CORA * temperatura ** 2 - MQ135_CORB * temperatura + MQ135_CORC - (umidade - 33.0) * MQ135_CORD
        return MQ135_CORE * temperatura + MQ135_CORF * umidade + MQ135_CORG

    @staticmethod
    def ResistenciaCorrigidaMQ135(tensao: float, temperatura: float, umidade: float) -> float:
        return SensorRepositorio.ResistenciaRelativaMQ135(tensao) / SensorRepositorio.FatorCorrecaoMQ135(temperatura, umidade)

    @staticmethod
    def R0MQ135() -> float:
        rs_ar_limpo = SensorRepositorio.ResistenciaCorrigidaMQ135(MQ135_TENSAO_AR_LIMPO, MQ135_TEMPERATURA_CALIBRACAO, MQ135_UMIDADE_CALIBRACAO)
        return rs_ar_limpo * (MQ135_PPM_AR_LIMPO / MQ135_PARA) ** (1.0 / MQ135_PARB)

    @staticmethod
    def CalcularPPMMQ135(valor_bruto: float, temperatura: float = None, umidade: float = None) -> float:

        if temperatura is None:
            temperatura = MQ135_TEMPERATURA_CALIBRACAO
        if umidade is None:
            umidade = MQ135_UMIDADE_CALIBRACAO

        rs = SensorRepositorio.ResistenciaCorrigidaMQ135(SensorRepositorio.TensaoMQ135(valor_bruto), temperatura, umidade)

        return MQ135_PARA * (rs / SensorRepositorio.R0MQ135()) ** (-MQ135_PARB)


FAIXAS_VALIDAS = {
    "LDR": (0, 4095),
    "MQ135": (0, 4095),
    "BMP280": (300, 1100),
    "DHT22": (0, 100),
    "LDRTEMP": (-40, 85),
}

VARIACAO_MAXIMA = {
    "BMP280": 10,
    "DHT22": 20,
    "LDRTEMP": 5,
}

JANELA_VARIACAO_SEGUNDOS = 60

MQ135_VCC = 5.0
MQ135_FATOR_DIVISOR = 1.0
MQ135_TENSAO_REFERENCIA_ADC = 3.3
MQ135_RESOLUCAO_ADC = 4095.0

MQ135_TENSAO_AR_LIMPO = 0.165
MQ135_PPM_AR_LIMPO = 420.0
MQ135_TEMPERATURA_CALIBRACAO = 28.8
MQ135_UMIDADE_CALIBRACAO = 69.0

MQ135_PARA = 116.6020682
MQ135_PARB = 2.769034857

MQ135_CORA = 0.00035
MQ135_CORB = 0.02718
MQ135_CORC = 1.39538
MQ135_CORD = 0.0018
MQ135_CORE = -0.003333333
MQ135_CORF = -0.001923077
MQ135_CORG = 1.130128205
