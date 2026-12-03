const parametros = new URLSearchParams(window.location.search);

const BROKER_URL = parametros.get("broker") || "wss://broker.hivemq.com:8884/mqtt";
const TOPICO = "unip/grupo13/estacao/#";
const TOPICO_HISTORICO = "unip/grupo13/historico/#";
const TOPICO_LOCALIZACAO = "unip/grupo13/localizacao";

const MAX_LEITURAS = 200;

const SENSORES = {
    LDR: {
        titulo: "INTENSIDADE MEDIA DE LUZ NOS ULTIMOS DIAS",
        unidade: "%",
        sufixo: "%"
    },
    MQ135: {
        titulo: "QUALIDADE DO AR NOS ULTIMOS DIAS",
        unidade: "ppm",
        sufixo: " ppm"
    },
    BMP280: {
        titulo: "PRESSÃO MEDIA NOS ULTIMOS DIAS",
        unidade: "hPa",
        sufixo: " hPa"
    },
    DHT22: {
        titulo: "UMIDADE NOS ÚLTIMOS DIAS",
        unidade: "%",
        sufixo: "%"
    },
    LDRTEMP: {
        titulo: "TEMPERATURA NOS ULTIMOS DIAS",
        unidade: "°C",
        sufixo: " °C"
    }
};

const ALERTAS = {
    MQ135: {
        condicao: valor => valor >= 1000,
        mensagem: "Qualidade do ar ruim: concentração de gases acima de 1000 ppm."
    },
    DHT22: {
        condicao: valor => valor <= 30,
        mensagem: "Umidade do ar baixa: beba água e evite exercícios ao ar livre."
    },
    LDRTEMP: {
        condicao: valor => valor >= 35,
        mensagem: "Temperatura muito alta: risco de desconforto térmico."
    }
};

const CLASSIFICACOES = {
    MQ135: [
        { limite: 1000, texto: "Bom" },
        { limite: 2000, texto: "Ruim" },
        { limite: Infinity, texto: "Péssimo" }
    ],
    LDR: [
        { limite: 50, texto: "Escuro" },
        { limite: Infinity, texto: "Claro" }
    ],
    LDRTEMP: [
        { limite: 18, texto: "Frio" },
        { limite: 28, texto: "Normal" },
        { limite: Infinity, texto: "Quente" }
    ]
};

const leituras = {};
const medias = {};
let sensorAtual = "LDR";
let grafico = null;

Object.keys(SENSORES).forEach(nome => {
    leituras[nome] = [];
    medias[nome] = [];
});

function doisDigitos(numero) {
    return String(numero).padStart(2, "0");
}

function formatarDataHora(data) {
    return `${doisDigitos(data.getDate())}/${doisDigitos(data.getMonth() + 1)}/${data.getFullYear()} ` +
        `${doisDigitos(data.getHours())}:${doisDigitos(data.getMinutes())}:${doisDigitos(data.getSeconds())}`;
}

function arredondar(valor) {
    return Math.round(valor * 100) / 100;
}

function criarGrafico() {
    grafico = new Chart(document.querySelector("#graficoSensor"), {
        type: "line",

        data: {
            labels: [],

            datasets: [
                {
                    label: "",
                    data: [],
                    borderWidth: 2,
                    tension: 0.3,
                    fill: false
                }
            ]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            scales: {
                x: {
                    title: {
                        display: true,
                        text: "Data"
                    }
                },

                y: {
                    title: {
                        display: true,
                        text: ""
                    }
                }
            }
        }
    });
}

function atualizarGrafico() {
    const config = SENSORES[sensorAtual];
    const lista = medias[sensorAtual];
    const canvas = document.querySelector("#graficoSensor");
    const aviso = document.querySelector("#semDadosGrafico");

    canvas.style.display = lista.length > 0 ? "" : "none";
    aviso.style.display = lista.length > 0 ? "none" : "";

    grafico.data.labels = lista.map(item => {
        const [ano, mes, dia] = item.data.split("-");
        return `${dia}/${mes}/${ano}`;
    });
    grafico.data.datasets[0].data = lista.map(item => item.media);
    grafico.data.datasets[0].label = `Média diária (${config.unidade})`;
    grafico.options.scales.y.title.text = `Média (${config.unidade})`;
    grafico.update();
}

function ultimaLeitura(sensor) {
    const lista = leituras[sensor];
    return lista.length > 0 ? lista[lista.length - 1] : null;
}

function atualizarIndicadores() {
    const mensagens = Object.entries(ALERTAS)
        .filter(([sensor, alerta]) => {
            const ultima = ultimaLeitura(sensor);
            return ultima && alerta.condicao(ultima.valor);
        })
        .map(([, alerta]) => `<div class="alert alert-danger" role="alert">${alerta.mensagem}</div>`);

    document.querySelector("#alertas").innerHTML = mensagens.join("");

    mostrarIndicador();
}

function mostrarIndicador() {
    const indicador = document.querySelector("#indicadorAtual");
    const atual = ultimaLeitura(sensorAtual);

    if (!atual) {
        indicador.style.display = "none";
        return;
    }

    let texto = `${atual.valor}${SENSORES[sensorAtual].sufixo}`;

    if (CLASSIFICACOES[sensorAtual]) {
        const nivel = CLASSIFICACOES[sensorAtual].find(item => atual.valor < item.limite);

        texto += ` · ${nivel.texto}`;
    }

    indicador.textContent = texto;
    indicador.title = `Valor atual, leitura de ${formatarDataHora(atual.hora)}`;
    indicador.style.display = "";
}

function atualizarTabela() {
    const config = SENSORES[sensorAtual];
    const lista = leituras[sensorAtual];
    const corpo = document.querySelector("#corpoTabela");

    if (lista.length === 0) {
        corpo.innerHTML = `<tr><td colspan="2">Nenhum resultado encontrado.</td></tr>`;
        return;
    }

    corpo.innerHTML = lista
        .slice()
        .reverse()
        .map(item => `<tr><td>${formatarDataHora(item.hora)}</td><td>${item.valor}${config.sufixo}</td></tr>`)
        .join("");
}

function selecionarSensor(nome) {
    if (!SENSORES[nome]) {
        nome = "LDR";
    }

    sensorAtual = nome;

    document.querySelectorAll(".navbar-nav .nav-link").forEach(link => {
        link.classList.toggle("active", link.dataset.sensor === nome);
    });

    document.querySelector("#tituloGrafico").textContent = SENSORES[nome].titulo;

    atualizarGrafico();
    atualizarTabela();
    atualizarIndicadores();
}

function carregarHistorico(sensor, dados) {
    const anteriores = (dados.leituras || [])
        .map(item => ({ hora: new Date(item.hora), valor: arredondar(Number(item.valor)) }))
        .filter(item => !isNaN(item.hora) && Number.isFinite(item.valor));

    const ultimaHora = anteriores.length > 0 ? anteriores[anteriores.length - 1].hora : null;
    const recentes = leituras[sensor].filter(item => !item.retida && (!ultimaHora || item.hora > ultimaHora));

    leituras[sensor] = anteriores.concat(recentes).slice(-MAX_LEITURAS);
    medias[sensor] = dados.medias || [];

    atualizarIndicadores();

    if (sensor === sensorAtual) {
        atualizarGrafico();
        atualizarTabela();
    }
}

function registrarLeitura(sensor, valorRecebido, retida) {
    if (retida && leituras[sensor].length > 0) {
        return;
    }

    const valor = arredondar(valorRecebido);

    leituras[sensor].push({ hora: new Date(), valor, retida });

    if (leituras[sensor].length > MAX_LEITURAS) {
        leituras[sensor].shift();
    }

    atualizarIndicadores();

    if (sensor === sensorAtual) {
        atualizarTabela();
    }
}

function conectarMQTT() {
    const cliente = mqtt.connect(BROKER_URL, {
        clientId: `dashboard-${Math.random().toString(16).slice(2, 10)}`,
        reconnectPeriod: 3000
    });

    cliente.on("connect", () => {
        cliente.subscribe([TOPICO, TOPICO_HISTORICO, TOPICO_LOCALIZACAO]);
    });

    cliente.on("message", (topico, mensagem, pacote) => {
        try {
            const dados = JSON.parse(mensagem.toString());

            if (topico === TOPICO_LOCALIZACAO) {
                atualizarEstacao(dados);
                return;
            }

            const nomeTopico = topico.split("/").pop().toUpperCase();

            if (topico.startsWith("unip/grupo13/historico/")) {
                if (SENSORES[nomeTopico]) {
                    carregarHistorico(nomeTopico, dados);
                }
                return;
            }

            const sensor = String(dados.Sensor || nomeTopico).toUpperCase();
            const valor = Number(dados.VALOR);

            if (!SENSORES[sensor] || !Number.isFinite(valor)) {
                return;
            }

            registrarLeitura(sensor, valor, Boolean(pacote.retain));
        } catch (erro) {
            console.warn("Mensagem inválida recebida:", topico);
        }
    });
}

document.querySelectorAll(".navbar-nav .nav-link").forEach(link => {
    link.addEventListener("click", evento => {
        evento.preventDefault();
        history.replaceState(null, "", `#${link.dataset.sensor}`);
        selecionarSensor(link.dataset.sensor);

        const menu = document.querySelector("#navbarNavAltMarkup");

        if (menu.classList.contains("show")) {
            bootstrap.Collapse.getOrCreateInstance(menu).hide();
        }
    });
});

criarGrafico();
selecionarSensor(window.location.hash.replace("#", ""));
conectarMQTT();
