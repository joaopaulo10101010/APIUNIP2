const INTERVALO_ATUALIZACAO = 5000;

const dadosPagina = document.querySelector("#dadosGrafico");
const sensorPagina = dadosPagina.dataset.sensor;
const sufixoPagina = dadosPagina.dataset.sufixo;
let ultimoCodigo = Number(dadosPagina.dataset.ultimo) || 0;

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

function formatarValor(valor) {
    return Number.isInteger(valor) ? valor.toFixed(1) : String(valor);
}

function mostrarAlertas(valores) {
    const mensagens = Object.entries(ALERTAS)
        .filter(([sensor, alerta]) => valores[sensor] && alerta.condicao(valores[sensor].valor))
        .map(([, alerta]) => `<div class="alert alert-danger" role="alert">${alerta.mensagem}</div>`);

    document.querySelector("#alertas").innerHTML = mensagens.join("");
}

function adicionarLinhas(leituras) {
    const corpo = document.querySelector("#corpoTabela");

    if (leituras.length === 0) {
        return;
    }

    if (ultimoCodigo === 0) {
        corpo.innerHTML = "";
    }

    leituras.forEach(leitura => {
        corpo.insertAdjacentHTML("afterbegin",
            `<tr><td>${leitura.hora}</td><td>${formatarValor(leitura.valor)}${sufixoPagina}</td></tr>`);
        ultimoCodigo = Math.max(ultimoCodigo, leitura.codigo);
    });
}

async function atualizarPagina() {
    try {
        const [respostaAtual, respostaNovos, respostaEstacao] = await Promise.all([
            fetch("/api/atual"),
            fetch(`/api/novos/${sensorPagina}?depois=${ultimoCodigo}`),
            fetch("/api/estacao")
        ]);

        const valores = await respostaAtual.json();
        const novos = await respostaNovos.json();

        atualizarEstacao(await respostaEstacao.json());

        mostrarAlertas(valores);
        adicionarLinhas(novos.leituras);

        if (novos.leituras.length > 0) {
            atualizarGraficoSensor(novos.medias);
        }
    } catch (erro) {
        console.warn("Não foi possível atualizar os dados:", erro);
    }
}

atualizarPagina();
setInterval(atualizarPagina, INTERVALO_ATUALIZACAO);
