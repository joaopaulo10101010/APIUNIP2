const parametros = new URLSearchParams(window.location.search);

const BROKER_URL = parametros.get("broker") || "wss://broker.hivemq.com:8884/mqtt";
const TOPICO = "unip/grupo13/estacao/#";
const TOPICO_HISTORICO = "unip/grupo13/historico/#";
const MAX_PONTOS = 60;

const SENSORES = {
    LDR: {
        faixa: [0, 4095],
        titulo: "LUMINOSIDADE",
        unidade: "%",
        converter: valor => (valor / 4095) * 100
    },
    MQ135: {
        faixa: [0, 4095],
        titulo: "QUALIDADE DO AR",
        unidade: "V",
        converter: valor => (valor / 4095) * 3.3,
        alerta: valor => valor >= 2.0,
        mensagemAlerta: "Qualidade do ar ruim: concentração de gases acima do normal."
    },
    BMP280: {
        faixa: [300, 1100],
        titulo: "PRESSÃO",
        unidade: "hPa",
        converter: valor => valor
    },
    DHT22: {
        faixa: [0, 100],
        titulo: "UMIDADE",
        unidade: "%",
        converter: valor => valor,
        alerta: valor => valor <= 30,
        mensagemAlerta: "Umidade do ar baixa: beba água e evite exercícios ao ar livre."
    },
    LDRTEMP: {
        faixa: [-40, 85],
        titulo: "TEMPERATURA",
        unidade: "°C",
        converter: valor => valor,
        alerta: valor => valor >= 35,
        mensagemAlerta: "Temperatura muito alta: risco de desconforto térmico."
    }
};

const historico = {};
const mediasDiarias = {};
let sensorSelecionado = "LDRTEMP";
let grafico = null;
let graficoMedias = null;

function formatarHora(data) {
    return data.toLocaleTimeString("pt-BR");
}

function formatarValor(sensor, valor) {
    return `${valor.toFixed(2)} ${SENSORES[sensor].unidade}`;
}

function montarCartoes() {
    const painel = document.querySelector("#painelCartoes");
    painel.innerHTML = "";

    Object.entries(SENSORES).forEach(([nome, config]) => {
        const cartao = document.createElement("div");
        cartao.className = "cartao-sensor";
        cartao.id = `cartao-${nome}`;
        cartao.innerHTML = `
            <div class="cartao-titulo">${config.titulo}</div>
            <div class="cartao-valor">--</div>
            <div class="cartao-hora">sem leitura</div>
        `;
        cartao.addEventListener("click", () => selecionarSensor(nome));
        painel.appendChild(cartao);
        historico[nome] = [];
        mediasDiarias[nome] = [];
    });
}

function selecionarSensor(nome) {
    sensorSelecionado = nome;

    document.querySelectorAll(".cartao-sensor").forEach(cartao => {
        cartao.classList.toggle("selecionado", cartao.id === `cartao-${nome}`);
    });

    document.querySelector("#tituloGrafico").textContent =
        `${SENSORES[nome].titulo} EM TEMPO REAL (${SENSORES[nome].unidade})`;

    document.querySelector("#tituloMedias").textContent =
        `${SENSORES[nome].titulo} - MÉDIA NOS ÚLTIMOS DIAS (${SENSORES[nome].unidade})`;

    atualizarGrafico();
    atualizarGraficoMedias();
    atualizarTabela();
}

function criarGrafico() {
    grafico = new Chart(document.querySelector("#graficoSensor"), {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                label: "",
                data: [],
                borderWidth: 2,
                tension: 0.3,
                fill: false
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            scales: {
                x: { title: { display: true, text: "Hora" } },
                y: { title: { display: true, text: "Valor" } }
            }
        }
    });
}

function criarGraficoMedias() {
    graficoMedias = new Chart(document.querySelector("#graficoMedias"), {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                label: "",
                data: [],
                borderWidth: 2,
                tension: 0.3,
                fill: false
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            scales: {
                x: { title: { display: true, text: "Data" } },
                y: { title: { display: true, text: "Média" } }
            }
        }
    });
}

function atualizarGraficoMedias() {
    const medias = mediasDiarias[sensorSelecionado];
    const config = SENSORES[sensorSelecionado];

    graficoMedias.data.labels = medias.map(item => {
        const [ano, mes, dia] = item.data.split("-");
        return `${dia}/${mes}/${ano}`;
    });
    graficoMedias.data.datasets[0].data = medias.map(item => item.media);
    graficoMedias.data.datasets[0].label = `Média diária (${config.unidade})`;
    graficoMedias.options.scales.y.title.text = config.unidade;
    graficoMedias.update();
}

function atualizarCartao(sensor, valor, textoHora) {
    const config = SENSORES[sensor];
    const cartao = document.querySelector(`#cartao-${sensor}`);
    cartao.querySelector(".cartao-valor").textContent = formatarValor(sensor, valor);
    cartao.querySelector(".cartao-hora").textContent = textoHora;
    cartao.classList.toggle("alerta", Boolean(config.alerta && config.alerta(valor)));
}

function carregarHistorico(sensor, dados) {
    const anteriores = (dados.leituras || [])
        .map(item => ({ hora: new Date(item.hora), valor: Number(item.valor) }))
        .filter(item => !isNaN(item.hora) && Number.isFinite(item.valor));

    const ultimaHora = anteriores.length > 0 ? anteriores[anteriores.length - 1].hora : null;
    const recentes = historico[sensor].filter(item => !item.retido && (!ultimaHora || item.hora > ultimaHora));

    historico[sensor] = anteriores.concat(recentes).slice(-MAX_PONTOS);
    mediasDiarias[sensor] = dados.medias || [];

    const ultima = historico[sensor][historico[sensor].length - 1];
    if (ultima) {
        atualizarCartao(sensor, ultima.valor, `leitura de ${ultima.hora.toLocaleString("pt-BR")}`);
    }

    atualizarAlertas();

    if (sensor === sensorSelecionado) {
        atualizarGrafico();
        atualizarGraficoMedias();
        atualizarTabela();
    }
}

function atualizarGrafico() {
    const leituras = historico[sensorSelecionado];
    const config = SENSORES[sensorSelecionado];

    grafico.data.labels = leituras.map(item => formatarHora(item.hora));
    grafico.data.datasets[0].data = leituras.map(item => item.valor);
    grafico.data.datasets[0].label = `${config.titulo} (${config.unidade})`;
    grafico.options.scales.y.title.text = config.unidade;
    grafico.update();
}

function atualizarTabela() {
    const corpo = document.querySelector("#corpoTabela");
    const leituras = historico[sensorSelecionado];

    if (leituras.length === 0) {
        corpo.innerHTML = `<tr><td colspan="2">Aguardando leituras da estação...</td></tr>`;
        return;
    }

    corpo.innerHTML = leituras
        .slice()
        .reverse()
        .map(item => `<tr><td>${item.hora.toLocaleString("pt-BR")}</td><td>${formatarValor(sensorSelecionado, item.valor)}</td></tr>`)
        .join("");
}

function atualizarAlertas() {
    const ativos = Object.entries(SENSORES)
        .filter(([nome, config]) => {
            const leituras = historico[nome];
            return config.alerta && leituras.length > 0 && config.alerta(leituras[leituras.length - 1].valor);
        })
        .map(([, config]) => `<div class="alert alert-danger">${config.mensagemAlerta}</div>`);

    document.querySelector("#alertas").innerHTML = ativos.join("");
}

function registrarLeitura(sensor, valorBruto, retido) {
    const config = SENSORES[sensor];
    const valor = Math.round(config.converter(valorBruto) * 100) / 100;
    const hora = new Date();

    historico[sensor].push({ hora, valor, retido: Boolean(retido) });
    if (historico[sensor].length > MAX_PONTOS) {
        historico[sensor].shift();
    }

    atualizarCartao(sensor, valor, retido ? "última leitura enviada" : `atualizado às ${formatarHora(hora)}`);

    atualizarAlertas();

    if (sensor === sensorSelecionado) {
        atualizarGrafico();
        atualizarTabela();
    }
}

function definirStatus(texto, classe) {
    document.querySelector("#statusTexto").textContent = texto;
    document.querySelector("#statusBolinha").className = `status-bolinha ${classe}`;
}

function conectarMQTT() {
    const cliente = mqtt.connect(BROKER_URL, {
        clientId: `dashboard-${Math.random().toString(16).slice(2, 10)}`,
        reconnectPeriod: 3000
    });

    cliente.on("connect", () => {
        definirStatus("Ao vivo", "online");
        cliente.subscribe([TOPICO, TOPICO_HISTORICO]);
    });

    cliente.on("reconnect", () => definirStatus("Reconectando...", ""));
    cliente.on("offline", () => definirStatus("Sem conexão", "offline"));
    cliente.on("error", () => definirStatus("Erro de conexão", "offline"));

    cliente.on("message", (topico, mensagem, pacote) => {
        try {
            const dados = JSON.parse(mensagem.toString());

            if (topico.startsWith("unip/grupo13/historico/")) {
                const sensorHistorico = topico.split("/").pop().toUpperCase();
                if (SENSORES[sensorHistorico]) {
                    carregarHistorico(sensorHistorico, dados);
                }
                return;
            }
            const sensor = String(dados.Sensor || topico.split("/").pop()).toUpperCase();
            const valor = Number(dados.VALORCOLETADO);

            if (!SENSORES[sensor] || !Number.isFinite(valor)) {
                return;
            }

            if (pacote.retain && historico[sensor].length > 0) {
                return;
            }

            const [minimo, maximo] = SENSORES[sensor].faixa;

            if (valor >= minimo && valor <= maximo) {
                registrarLeitura(sensor, valor, pacote.retain);
            }
        } catch (erro) {
            console.warn("Mensagem inválida recebida:", topico);
        }
    });
}

montarCartoes();
criarGrafico();
criarGraficoMedias();
selecionarSensor(sensorSelecionado);
conectarMQTT();
