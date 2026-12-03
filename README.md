## PROJETO

Projeto de monitoramento ambiental desenvolvido para a disciplina de **Projeto e Desenvolvimento - Ciências da Computação** (Grupo 13). 

A ideia do sistema é coletar dados climáticos e de qualidade do ar em tempo real usando um microcontrolador ESP32. Em áreas urbanas, a temperatura e a qualidade do ar variam bastante de um bairro para outro (por conta de ilhas de calor, falta de vegetação, etc.). Com essa estação, conseguimos registrar essas medições localmente e exibi-las em um painel web para facilitar a análise desses dados.

## Como funciona

O fluxo do projeto é dividido em três partes principais:

1. **Coleta (Hardware):** O ESP32 roda um script em MicroPython (`esp32/main.py`) que lê os sensores, monta um JSON com o nome do sensor e o valor coletado e **publica via MQTT** no broker público `broker.hivemq.com` (tópico `unip/grupo13/estacao/<SENSOR>`).
2. **Processamento e Banco de Dados (Backend):** Uma API feita em Python com Flask (`app.py`) **assina o tópico MQTT** `unip/grupo13/estacao/#` (módulo `MqttCliente.py`), valida cada leitura e grava no banco. A rota HTTP `/sensor/insert` continua funcionando como alternativa. Os dados são tratados e salvos em um banco de dados SQLite (`banco.db`), junto com logs de execução e erros.
3. **Visualização (Frontend):** Um dashboard web construído com HTML, CSS e Bootstrap consome os dados do banco e mostra gráficos com a média dos últimos dias e uma tabela com as leituras mais recentes de cada sensor.

## Hardware Utilizado

* **Microcontrolador:** ESP32 (alimentado via USB e conectado via Wi-Fi na rede local)
* **BMP280:** Pressão atmosférica e temperatura
* **DHT22:** Temperatura e umidade do ar
* **MQ135:** Qualidade do ar / gases
* **LDR:** Intensidade de luminosidade

## Estrutura do Projeto

```text
├── static/                 # Arquivos estáticos (CSS, imagens, etc.)
├── templates/              # Páginas HTML do dashboard (Bootstrap)
├── app.py                  # Servidor Flask, rotas do dashboard e endpoint /sensor/insert
├── MqttCliente.py          # Assinante MQTT: recebe as leituras do ESP32 pelo broker
├── testar_mqtt.py          # Simulador do ESP32 para testes
├── Conexao.py              # Gerenciamento do SQLite e criação automática das tabelas
├── funcoes.py              # Funções auxiliares e gravação de logs no banco
├── SensorRepository.py     # Regras de negócio para processar e salvar os dados dos sensores
├── banco.db                # Banco de dados SQLite (gerado automaticamente)
└── esp32/
    └── main.py             # Código em MicroPython que roda no ESP32 (publica via MQTT)
```

## Comunicação MQTT

MQTT é um protocolo leve de mensagens do tipo *publicar/assinar*, muito usado em IoT. O ESP32 não precisa saber o IP do servidor: ele só publica no **broker**, e qualquer programa que assine o tópico recebe os dados.

```text
[Sensores] -> [ESP32] --publica--> [Broker MQTT: broker.hivemq.com:1883] --entrega--> [Backend Flask] -> [SQLite] -> [Dashboard]
```

| Item | Valor |
|------|-------|
| Broker | `broker.hivemq.com` (público, porta 1883) |
| Tópico de cada sensor | `unip/grupo13/estacao/<SENSOR>` (ex.: `unip/grupo13/estacao/DHT22`) |
| Tópico assinado pelo backend | `unip/grupo13/estacao/#` |
| Payload (JSON) | `{"Sensor": "DHT22", "VALORCOLETADO": 65.3}` |

O backend descarta leituras fora da faixa física de cada sensor (RNF03) e registra o erro no log.

### Como rodar

```bash
pip install -r requirements.txt
python app.py              # sobe o dashboard e o assinante MQTT
python testar_mqtt.py      # (opcional) simula o ESP32 enviando leituras
```

No ESP32: ajuste `WIFI_SSID`, `WIFI_SENHA` e os pinos em `esp32/main.py` e grave o arquivo na placa (Thonny).

### Dashboard público (acesso de qualquer lugar do mundo)

A pasta `docs/` contém uma versão estática do dashboard publicada no **GitHub Pages**. Ela se conecta diretamente ao broker MQTT pelo navegador (`wss://broker.hivemq.com:8884/mqtt`) e mostra as leituras da estação em tempo real, com gráfico, tabela e alertas visuais (RF04). Não depende do PC do grupo estar ligado: basta o ESP32 estar ligado e com internet.

O ESP32 publica com a opção *retain*, então quem abre a página já vê imediatamente a última leitura de cada sensor.

O histórico também aparece para qualquer visitante: a cada leitura salva, o backend publica no tópico `unip/grupo13/historico/<SENSOR>` (com *retain*) as últimas 60 leituras e as médias diárias dos últimos 30 dias, tiradas do banco. A página carrega esse histórico ao abrir e acrescenta as leituras novas ao vivo. Se o backend estiver desligado, a página mostra o último histórico publicado mais as leituras ao vivo do ESP32.

| Versão | Onde roda | O que mostra |
|--------|-----------|--------------|
| Dashboard público (`docs/`) | GitHub Pages | Leituras ao vivo, últimas 60 leituras e médias diárias, para qualquer pessoa no mundo |
| Dashboard completo (`app.py`) | PC/servidor com Flask | Histórico, médias diárias e banco de dados |

Para publicar: no repositório do GitHub, vá em **Settings → Pages**, escolha a branch `main` e a pasta `/docs`, e salve. O link fica no formato `https://<usuario>.github.io/<repositorio>/`.
