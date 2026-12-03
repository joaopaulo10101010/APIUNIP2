const parametros = new URLSearchParams(window.location.search);

const BROKER_URL = parametros.get("broker") || "wss://broker.hivemq.com:8884/mqtt";
const TOPICO = "unip/grupo13/estacao/#";
const TOPICO_HISTORICO = "unip/grupo13/historico/#";
const MAX_LEITURAS = 200;

const SENSORES = {
    LDR: {
        titulo: "INTENSIDADE MEDIA DE LUZ NOS ULTIMOS DIAS",
        unidade: "%",
        sufixo: "%",
        faixa: [0, 4095],
        converter: valor => (valor / 4095) * 100
    },
    MQ135: {
        titulo: "QUALIDADE DO AR NOS ULTIMOS DIAS",
        unidade: "V",
        sufixo: " V",
        faixa: [0, 4095],
        converter: valor => (valor / 4095) * 3.3
    },
    BMP280: {
        titulo: "PRESSÃO MEDIA NOS ULTIMOS DIAS",
        unidade: "hPa",
        sufixo: " hPa",
        faixa: [300, 1100],
        converter: valor => valor
    },
    DHT22: {
        titulo: "UMIDADE NOS ÚLTIMOS DIAS",
        unidade: "%",
        sufixo: "%",
        faixa: [0, 100],
        converter: valor => valor
    },
    LDRTEMP: {
        titulo: "TEMPERATURA NOS ULTIMOS DIAS",
        unidade: "°C",
        sufixo: " Cº",
        faixa: [-40, 85],
        converter: valor => valor
    }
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
}

function carregarHistorico(sensor, dados) {
    const anteriores = (dados.leituras || [])
        .map(item => ({ hora: new Date(item.hora), valor: arredondar(Number(item.valor)) }))
        .filter(item => !isNaN(item.hora) && Number.isFinite(item.valor));

    const ultimaHora = anteriores.length > 0 ? anteriores[anteriores.length - 1].hora : null;
    const recentes = leituras[sensor].filter(item => !item.retida && (!ultimaHora || item.hora > ultimaHora));

    leituras[sensor] = anteriores.concat(recentes).slice(-MAX_LEITURAS);
    medias[sensor] = dados.medias || [];

    if (sensor === sensorAtual) {
        atualizarGrafico();
        atualizarTabela();
    }
}

function registrarLeitura(sensor, valorBruto, retida) {
    if (retida && leituras[sensor].length > 0) {
        return;
    }

    const valor = arredondar(SENSORES[sensor].converter(valorBruto));

    leituras[sensor].push({ hora: new Date(), valor, retida });

    if (leituras[sensor].length > MAX_LEITURAS) {
        leituras[sensor].shift();
    }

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
        cliente.subscribe([TOPICO, TOPICO_HISTORICO]);
    });

    cliente.on("message", (topico, mensagem, pacote) => {
        try {
            const dados = JSON.parse(mensagem.toString());
            const nomeTopico = topico.split("/").pop().toUpperCase();

            if (topico.startsWith("unip/grupo13/historico/")) {
                if (SENSORES[nomeTopico]) {
                    carregarHistorico(nomeTopico, dados);
                }
                return;
            }

            const sensor = String(dados.Sensor || nomeTopico).toUpperCase();
            const valor = Number(dados.VALORCOLETADO);

            if (!SENSORES[sensor] || !Number.isFinite(valor)) {
                return;
            }

            const [minimo, maximo] = SENSORES[sensor].faixa;

            if (valor >= minimo && valor <= maximo) {
                registrarLeitura(sensor, valor, Boolean(pacote.retain));
            }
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
