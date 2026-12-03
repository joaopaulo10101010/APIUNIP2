const elemento = document.querySelector("#dadosGrafico");

const mediasSensor = JSON.parse(elemento.dataset.medias);
const unidadeSensor = elemento.dataset.unidade;
const canvas = document.querySelector("#graficoSensor");

let graficoSensor = null;

function formatarDatasGrafico(medias) {
    return medias.map(item => {
        const [ano, mes, dia] = item.data.split("-");
        return `${dia}/${mes}/${ano}`;
    });
}

function criarGraficoSensor(medias) {

    graficoSensor = new Chart(canvas, {
        type: "line",

        data: {
            labels: formatarDatasGrafico(medias),

            datasets: [
                {
                    label: `Média diária (${unidadeSensor})`,
                    data: medias.map(item => item.media),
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
                        text: `Média (${unidadeSensor})`
                    }
                }
            }
        }
    });
}

function atualizarGraficoSensor(medias) {

    if (!canvas || medias.length === 0) {
        return;
    }

    if (!graficoSensor) {
        const aviso = canvas.parentElement.querySelector(".aviso-sem-dados");

        if (aviso) {
            aviso.remove();
        }

        canvas.style.display = "";
        criarGraficoSensor(medias);
        return;
    }

    graficoSensor.data.labels = formatarDatasGrafico(medias);
    graficoSensor.data.datasets[0].data = medias.map(item => item.media);
    graficoSensor.update();
}

if (canvas && mediasSensor.length > 0) {

    criarGraficoSensor(mediasSensor);

} else if (canvas) {

    canvas.style.display = "none";
    canvas.insertAdjacentHTML("afterend",
        "<p class=\"aviso-sem-dados\">Não existem dados suficientes para gerar o gráfico.</p>");

}
