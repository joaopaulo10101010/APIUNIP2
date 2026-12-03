from machine import Pin, SoftI2C, ADC
import dht
import time
import network
import json
import machine
import ubinascii

try:
    from umqtt.simple import MQTTClient
except ImportError:
    raise ImportError("Biblioteca umqtt nao encontrada. Instale com: import mip; mip.install('umqtt.simple')")


WIFI_SSID = "Luiz_"
WIFI_PASSWORD = "t1t2t3t4t5"

MQTT_BROKER = "broker.hivemq.com"
MQTT_PORTA = 1883
MQTT_TOPICO_BASE = "unip/grupo13/estacao"
MQTT_CLIENT_ID = b"esp32-" + ubinascii.hexlify(machine.unique_id())

INTERVALO_SEGUNDOS = 2

# ---------- WI-FI ----------
wifi = network.WLAN(network.STA_IF)
wifi.active(True)

def conectar_wifi():
    if wifi.isconnected():
        print("Wi-Fi conectado:", wifi.ifconfig()[0])
        return True

    print("Conectando ao Wi-Fi...")
    try:
        wifi.connect(WIFI_SSID, WIFI_PASSWORD)
    except Exception as erro:
        print("Erro Wi-Fi:", erro)
        return False

    for _ in range(20):
        if wifi.isconnected():
            print("Wi-Fi conectado:", wifi.ifconfig()[0])
            return True
        time.sleep(1)

    print("Falha na conexao Wi-Fi.")
    return False

cliente_mqtt = None

def conectar_mqtt():
    global cliente_mqtt

    if cliente_mqtt is not None:
        return True

    if not wifi.isconnected() and not conectar_wifi():
        return False

    try:
        cliente_mqtt = MQTTClient(MQTT_CLIENT_ID, MQTT_BROKER, port=MQTT_PORTA, keepalive=60)
        cliente_mqtt.connect()
        print("MQTT conectado em", MQTT_BROKER)
        return True
    except Exception as erro:
        print("Erro ao conectar no MQTT:", erro)
        cliente_mqtt = None
        return False


def enviar_sensor(sensor, valor):
    global cliente_mqtt

    if valor is None:
        print("Valor indisponivel:", sensor)
        return

    if not conectar_mqtt():
        print("Envio cancelado:", sensor)
        return

    try:
        dados = {
            "Sensor": sensor,
            "VALORCOLETADO": valor
        }

        topico = MQTT_TOPICO_BASE + "/" + sensor
        cliente_mqtt.publish(topico.encode(), json.dumps(dados), retain=True)

        print("MQTT publicado em", topico, "->", dados)

    except Exception as erro:
        print("Erro no envio", sensor, ":", erro)
        try:
            cliente_mqtt.disconnect()
        except Exception:
            pass
        cliente_mqtt = None

# METODOS DHT22

sensor_dht = dht.DHT22(Pin(4))

def lerDHT22():
    try:
        sensor_dht.measure()
        temperatura = sensor_dht.temperature()
        umidade = sensor_dht.humidity()
        print(f"DHT22: Temperatura: {temperatura} °C | Umidade: {umidade:.1f} %")
        enviar_sensor("DHT22",umidade)
        enviar_sensor("LDRTEMP",temperatura)
    except OSError as erro:
        print("Erro na leitura do DHT22:", erro)

# METODOS DO MQ135

mq135 = ADC(Pin(35))
mq135.atten(ADC.ATTN_11DB)

def LerMQ135():
    valor_gas = mq135.read()
    print(f"MQ135: Qualidade do Ar (MQ135) - Valor Bruto: {valor_gas}")
    enviar_sensor("MQ135",valor_gas)

# FIM DOS METODOS ----------------

# METODOS DO LDR

ldr_modulo = ADC(Pin(34))
ldr_modulo.atten(ADC.ATTN_11DB)

def LerLuz():
    luminosidade = ldr_modulo.read()
    luminosidade = 4095 - luminosidade
    print(f"LDR: Leitura do LDR: {luminosidade}")
    enviar_sensor("LDR",luminosidade)

#----------------FIM------------

# METODOS DO BPM280
def u16(reg):
    d = i2c_BPM280.readfrom_mem(BMP_ADDR, reg, 2)
    return d[0] | (d[1] << 8)
#-----------
def s16(reg):
    v = u16(reg)
    return v - 65536 if v >= 32768 else v
#-----------
def iniciar_bmp280():
    global BMP_ADDR, cal

    dispositivos = i2c_BPM280.scan()
    if 0x76 in dispositivos:
        BMP_ADDR = 0x76
    elif 0x77 in dispositivos:
        BMP_ADDR = 0x77
    else:
        raise OSError("BMP280 nao encontrado! Verifique as conexoes.")

    cal = {
        "T1": u16(0x88), "T2": s16(0x8A), "T3": s16(0x8C),
        "P1": u16(0x8E), "P2": s16(0x90), "P3": s16(0x92),
        "P4": s16(0x94), "P5": s16(0x96), "P6": s16(0x98),
        "P7": s16(0x9A), "P8": s16(0x9C), "P9": s16(0x9E)
    }

    i2c_BPM280.writeto_mem(BMP_ADDR, 0xF4, b'\x27')
    i2c_BPM280.writeto_mem(BMP_ADDR, 0xF5, b'\x00')
    time.sleep_ms(100)
#-----------
def ler_e_mostrar_bmp280():
    try:

        d = i2c_BPM280.readfrom_mem(BMP_ADDR, 0xF7, 6)
        adc_p = (d[0] << 12) | (d[1] << 4) | (d[2] >> 4)
        adc_t = (d[3] << 12) | (d[4] << 4) | (d[5] >> 4)

        v1 = (adc_t / 16384.0 - cal["T1"] / 1024.0) * cal["T2"]
        v2 = ((adc_t / 131072.0 - cal["T1"] / 8192.0) ** 2) * cal["T3"]
        fine = v1 + v2
        temperatura = fine / 5120.0

        v1 = fine / 2.0 - 64000.0
        v2 = v1 * v1 * cal["P6"] / 32768.0
        v2 += v1 * cal["P5"] * 2.0
        v2 = v2 / 4.0 + cal["P4"] * 65536.0
        v1 = (cal["P3"] * v1 * v1 / 524288.0 + cal["P2"] * v1) / 524288.0
        v1 = (1.0 + v1 / 32768.0) * cal["P1"]

        if v1 == 0:
            print("Erro no calculo da pressao")
            return

        pressao = 1048576.0 - adc_p
        pressao = (pressao - v2 / 4096.0) * 6250.0 / v1
        v1 = cal["P9"] * pressao * pressao / 2147483648.0
        v2 = pressao * cal["P8"] / 32768.0
        pressao += (v1 + v2 + cal["P7"]) / 16.0

        # Mostra o resultado formatado no console
        print(f"BMP280: Temperatura: {temperatura:.2f} °C | Pressão: {pressao / 100.0:.2f} hPa")
        enviar_sensor("BMP280",round(pressao/100, 2))

    except Exception as erro:
        print("Erro na leitura:", erro)

#-----------FIM------------------


# ---------- INSTANCIANDO BPM I2C ----------
conectar_wifi()
conectar_mqtt()

i2c_BPM280 = SoftI2C(scl=Pin(22), sda=Pin(21), freq=100000)

BMP_ADDR = None
cal = {}

# ---------- INICIALIZACAO E LOOP ----------
iniciar_bmp280()
print("BMP280 pronto! Iniciando leituras...")

while True:
    print("=============================================")
    ler_e_mostrar_bmp280()
    LerLuz()
    LerMQ135()
    lerDHT22()
    print("=============================================")
    time.sleep(INTERVALO_SEGUNDOS)
