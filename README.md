## PROJETO

Projeto de monitoramento ambiental desenvolvido para a disciplina de **Projeto e Desenvolvimento - Ciências da Computação** (Grupo 13). 

A ideia do sistema é coletar dados climáticos e de qualidade do ar em tempo real usando um microcontrolador ESP32. Em áreas urbanas, a temperatura e a qualidade do ar variam bastante de um bairro para outro (por conta de ilhas de calor, falta de vegetação, etc.). Com essa estação, conseguimos registrar essas medições localmente e exibi-las em um painel web para facilitar a análise desses dados.

## Como funciona

O fluxo do projeto é dividido em três partes principais:

1. **Coleta (Hardware):** O ESP32 roda um script em MicroPython (`main.py`, gravado na placa) que lê os sensores, monta um JSON com o nome do sensor e o valor coletado e envia por HTTP para a API Flask (rota `POST /sensor/insert`).
2. **Processamento e Banco de Dados (Backend):** A API em Python com Flask (`app.py`) valida cada leitura e grava no banco SQLite. Em seguida, busca a leitura gravada no banco e **publica via MQTT** no broker público `broker.hivemq.com` (classe `ClienteMQTT` no `app.py`), para o dashboard público. Os logs de execução e erros ficam só no SQLite e nunca são enviados pelo MQTT.
3. **Visualização (Frontend):** Um dashboard web construído com HTML, CSS e Bootstrap consome os dados do banco e mostra gráficos com a média dos últimos dias e uma tabela com as leituras mais recentes de cada sensor.

## Hardware Utilizado

* **Microcontrolador:** ESP32 (alimentado via USB e conectado via Wi-Fi na rede local)
* **BMP280:** Pressão atmosférica e temperatura
* **DHT22:** Temperatura e umidade do ar
* **MQ135:** Qualidade do ar / gases
* **LDR:** Intensidade de luminosidade

## Estrutura do Projeto

```text
├── .github/workflows/
│   └── pages.yml           # Publica o dashboard público no GitHub Pages
├── static/                 # CSS, imagens e scripts (gráfico, tempo real, mapa e página pública)
├── templates/              # Páginas HTML do dashboard (Bootstrap), do log e a página pública (publico.html)
├── app.py                  # Servidor Flask, rotas, endpoint /sensor/insert e publicação MQTT
├── Connection.py           # Gerenciamento do SQLite e criação automática das tabelas
├── Funcoes.py              # Funções auxiliares, gravação de logs e localização pelo Windows
├── Sensor.py               # Classes dos dados dos sensores
├── SensorRepositorio.py    # Regras de negócio: validação, processamento (calibração do MQ-135) e gravação
└── unipBD                  # Banco de dados SQLite (gerado automaticamente)
```

## Validação, logs e alertas

Toda leitura recebida pela rota HTTP `/sensor/insert` passa pela validação (`ValidarLeitura`, no `SensorRepositorio.py`) antes de ser gravada (RNF03):

| Regra | Exemplo rejeitado |
|-------|-------------------|
| Faixa física do sensor | `LDRTEMP = 150` (aceito: -40 a 85 °C) |
| Variação brusca em até 60 s | Temperatura subir mais de 5 °C, umidade mais de 20 % ou pressão mais de 10 hPa entre duas leituras |
| Sensor desconhecido | `{"Sensor": "XYZ"}` |

Leituras salvas são registradas na tabela `tb_log` com tipo `INFO` e o código do pacote; leituras rejeitadas, com tipo `REJEITADO` e o motivo. Pela rota HTTP, a resposta de uma leitura rejeitada tem status 400. O log fica só no SQLite e pode ser consultado no dashboard do Flask pelo link **Log** no canto inferior direito (rota `/log`), com filtro por tipo (INFO e ERRO; as rejeitadas aparecem em TODOS). O link só aparece para quem acessa pelo próprio computador (`localhost`) e quando existe algum registro; de outros computadores, a rota `/log` responde 404.

Ao lado do título da tabela de últimos resultados, um indicador mostra o valor atual do sensor da página. Junto do valor aparece uma classificação, sem cores: no MQ-135, Bom (abaixo de 1000 ppm), Ruim (de 1000 a 2000 ppm) ou Péssimo (a partir de 2000 ppm); na luz, Escuro (abaixo de 50 %) ou Claro (a partir de 50 %); na temperatura, Frio (abaixo de 18 °C), Normal (de 18 a 28 °C) ou Quente (a partir de 28 °C). Os dois dashboards exibem alertas visuais (RF04) quando a qualidade do ar passa de 1000 ppm, a umidade fica abaixo de 30 % ou a temperatura passa de 35 °C. O gráfico mostra a média de cada dia; o backend também calcula a mínima e a máxima diárias (pré-processamento estatístico), que vão junto nas respostas da API e no histórico publicado no MQTT. O dashboard do Flask se atualiza sozinho a cada 5 segundos (RNF02) pelas rotas `/api/atual` e `/api/novos/<SENSOR>`.

## Qualidade do ar (MQ-135) em ppm

O ESP32 envia o valor bruto do ADC (0 a 4095). O backend converte para ppm na função `ProcessarSensor` (método `ConverterMQ135`, no `SensorRepositorio.py`), e o valor já convertido é o que vai para o banco e para o MQTT:

1. **Tensão do sensor:** `V = bruto / 4095 × 3,3 × fator do divisor` (fator 1,0 sem divisor; 2,0 com dois resistores iguais).
2. **Resistência do sensor (relativa):** `Rs = (Vcc − V) / V`, com `Vcc = 5 V`.
3. **Correção por temperatura e umidade** (leituras mais recentes do DHT22): `Rs corrigido = Rs / f(T, UR)`.
4. **Concentração:** `ppm = 116,602 × (Rs / R0) ^ −2,769`, curva do MQ-135 para CO₂ equivalente.

**Calibração (R0):** feita com a estação em ar limpo, onde o sensor marcou ~0,165 V (valor bruto ~205) a 28,8 °C e 69 % UR, considerando 420 ppm como concentração de referência do ar. Se o sensor, a alimentação ou o divisor mudarem, ajuste `MQ135_TENSAO_AR_LIMPO` e `MQ135_FATOR_DIVISOR` no final do `SensorRepositorio.py`.

O alerta de qualidade do ar dispara a partir de 1000 ppm. Os valores são uma estimativa: o MQ-135 reage a vários gases (álcool, amônia, fumaça), e a curva é válida para concentrações até alguns milhares de ppm.

## Localização da estação (RF03)

O ESP32 não tem GPS, então a posição oficial da estação vem do serviço de localização do Windows, no computador que roda a API. Ao iniciar, o `app.py` pede a posição ao Windows (pelo PowerShell, função `ObterLocalizacaoWindows` no `Funcoes.py`), grava com origem `WINDOWS` e publica no MQTT. Para funcionar, ative em Configurações → Privacidade e segurança → Localização os **Serviços de localização** e a opção **Permitir que aplicativos da área de trabalho acessem sua localização**. Com o Wi-Fi ligado, a precisão costuma ficar entre 10 e 100 m.

A API grava a posição na tabela `tb_estacao` e publica a localização no tópico `unip/grupo13/localizacao` (com *retain*). Quando existe uma posição salva, os dashboards mostram um botão **Mapa** no canto inferior direito (ao lado do **Log**, no localhost). Ao clicar, abre o mapa (OpenStreetMap) com a posição da estação, um círculo do tamanho da precisão e um rótulo com a latitude e a longitude (CT04). Sem posição, o botão e o mapa ficam ocultos. Ao abrir o mapa, o navegador pede a posição de quem está acessando; se a pessoa permitir, o mapa mostra a posição dela, uma linha até a estação, a distância (fórmula de Haversine) e o vetor de deslocamento em metros para leste/oeste e norte/sul (Geometria Analítica). Essa posição é usada só no navegador e não é enviada para a API. Se o Windows não responder, vale a última posição salva.

## Comunicação MQTT

MQTT é um protocolo leve de mensagens do tipo *publicar/assinar*, muito usado em IoT. A API publica no **broker**, e qualquer programa que assine o tópico recebe os dados, de qualquer lugar do mundo.

```text
[Sensores] -> [ESP32] --HTTP--> [API Flask] -> [SQLite]
                                     |
                                     +--publica--> [Broker MQTT: broker.hivemq.com] --entrega--> [Dashboard público]
```

| Item | Valor |
|------|-------|
| Broker | `broker.hivemq.com` (público, porta 1883) |
| Tópico de cada sensor | `unip/grupo13/estacao/<SENSOR>` (ex.: `unip/grupo13/estacao/DHT22`) |
| Payload enviado pela placa (HTTP) | `{"Sensor": "MQ135", "VALORCOLETADO": 224}` (valor bruto) |
| Payload publicado pela API (MQTT) | `{"Sensor": "MQ135", "VALOR": 431.2}` (valor já processado, lido do banco) |

A API descarta leituras fora da faixa física de cada sensor (RNF03) antes de publicar e registra o motivo no log.

### Como rodar

```bash
pip install -r requirements.txt
python app.py              # sobe a API, o dashboard e a publicação MQTT
```

No ESP32: ajuste o Wi-Fi e o `API_URL` (IP do computador que roda a API) no código da placa e grave como `main.py` (Thonny).

### Dashboard público (acesso de qualquer lugar do mundo)

A página `templates/publico.html` (com `static/publico.js`) é uma versão estática do dashboard publicada no **GitHub Pages** e também servida pelo Flask em `/publico`. Ela se conecta diretamente ao broker MQTT pelo navegador (`wss://broker.hivemq.com:8884/mqtt`) e mostra as leituras da estação em tempo real, com gráfico, tabela e alertas visuais (RF04). As leituras chegam ao vivo enquanto a API estiver rodando; com ela desligada, a página mostra as últimas leituras e o último histórico publicados.

A API publica com a opção *retain*, então quem abre a página já vê imediatamente a última leitura de cada sensor.

O histórico também aparece para qualquer visitante: a cada leitura salva, o backend publica no tópico `unip/grupo13/historico/<SENSOR>` (com *retain*) as últimas 60 leituras e as médias diárias dos últimos 30 dias, tiradas do banco. A página carrega esse histórico ao abrir e acrescenta as leituras novas ao vivo.

| Versão | Onde roda | O que mostra |
|--------|-----------|--------------|
| Dashboard público (`publico.html`) | GitHub Pages e `/publico` | Leituras ao vivo, últimas 60 leituras e médias diárias, para qualquer pessoa no mundo |
| Dashboard completo (`app.py`) | PC/servidor com Flask | Histórico, médias diárias e banco de dados |

Para publicar: no repositório do GitHub, vá em **Settings → Pages** e, em **Source**, escolha **GitHub Actions**. A cada push na `main`, o arquivo `.github/workflows/pages.yml` monta o site com `templates/publico.html` e os arquivos de `static/` e publica. O link fica no formato `https://<usuario>.github.io/<repositorio>/`.
