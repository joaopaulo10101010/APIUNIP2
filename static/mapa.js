let mapa = null;
let marcadorEstacao = null;
let circuloPrecisao = null;
let rotuloCoordenadas = null;
let estacaoAtual = null;

function iniciarMapa() {
    mapa = L.map("mapaEstacao").setView([-14.235, -51.925], 4);

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap</a>"
    }).addTo(mapa);

    const Rotulo = L.Control.extend({
        options: { position: "bottomright" },
        onAdd: () => {
            rotuloCoordenadas = L.DomUtil.create("div", "rotulo-coordenadas");
            return rotuloCoordenadas;
        }
    });

    new Rotulo().addTo(mapa);
}

function atualizarEstacao(dados) {
    if (!dados || !Number.isFinite(Number(dados.latitude)) || !Number.isFinite(Number(dados.longitude))) {
        return;
    }

    document.querySelector("#botaoMapa").style.display = "";

    const novaEstacao = {
        latitude: Number(dados.latitude),
        longitude: Number(dados.longitude)
    };

    const mudou = !estacaoAtual ||
        estacaoAtual.latitude !== novaEstacao.latitude ||
        estacaoAtual.longitude !== novaEstacao.longitude;

    estacaoAtual = novaEstacao;

    const precisao = Number(dados.precisao_metros);
    const raio = Number.isFinite(precisao) && precisao > 0 ? precisao : 30;
    const posicao = [novaEstacao.latitude, novaEstacao.longitude];

    rotuloCoordenadas.textContent = `Lat ${novaEstacao.latitude.toFixed(5)}, Lon ${novaEstacao.longitude.toFixed(5)}`;

    if (!marcadorEstacao) {
        marcadorEstacao = L.circleMarker(posicao, {
            radius: 9,
            color: "#b02a37",
            fillColor: "#dc3545",
            fillOpacity: 0.9,
            weight: 2
        }).addTo(mapa).bindPopup("Estação Meteorológica");
        circuloPrecisao = L.circle(posicao, { radius: raio, weight: 1, fillOpacity: 0.12 }).addTo(mapa);
    } else {
        marcadorEstacao.setLatLng(posicao);
        circuloPrecisao.setLatLng(posicao);
        circuloPrecisao.setRadius(raio);
    }

    if (mudou && mapaVisivel()) {
        mapa.setView(posicao, 16);
    }
}

function mapaVisivel() {
    return document.querySelector("#secaoMapa").style.display !== "none";
}

function alternarMapa() {
    const secaoMapa = document.querySelector("#secaoMapa");

    if (mapaVisivel()) {
        secaoMapa.style.display = "none";
        return;
    }

    secaoMapa.style.display = "";
    mapa.invalidateSize();
    mapa.setView([estacaoAtual.latitude, estacaoAtual.longitude], 16);
    secaoMapa.scrollIntoView({ behavior: "smooth" });
}

document.querySelector("#botaoMapa").addEventListener("click", alternarMapa);

iniciarMapa();
