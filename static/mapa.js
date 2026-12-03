let mapa = null;
let marcadorEstacao = null;
let circuloPrecisao = null;
let rotuloCoordenadas = null;
let estacaoAtual = null;
let usuarioAtual = null;
let marcadorUsuario = null;
let linhaDistancia = null;
let localizacaoUsuarioPedida = false;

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

    atualizarDistancia();

    if (mudou && mapaVisivel()) {
        enquadrarMapa();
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
    enquadrarMapa();
    secaoMapa.scrollIntoView({ behavior: "smooth" });
    pedirLocalizacaoUsuario();
}

function enquadrarMapa() {
    if (usuarioAtual) {
        mapa.fitBounds([
            [estacaoAtual.latitude, estacaoAtual.longitude],
            [usuarioAtual.latitude, usuarioAtual.longitude]
        ], { padding: [40, 40], maxZoom: 16 });
        return;
    }

    mapa.setView([estacaoAtual.latitude, estacaoAtual.longitude], 16);
}

function pedirLocalizacaoUsuario() {
    if (localizacaoUsuarioPedida || !window.isSecureContext || !navigator.geolocation) {
        return;
    }

    localizacaoUsuarioPedida = true;

    navigator.geolocation.getCurrentPosition(posicao => {
        usuarioAtual = {
            latitude: posicao.coords.latitude,
            longitude: posicao.coords.longitude
        };
        atualizarDistancia();
        enquadrarMapa();
    }, () => {}, { enableHighAccuracy: true, timeout: 20000, maximumAge: 60000 });
}

function calcularVetor(origem, destino) {
    const raioTerra = 6371000;
    const paraRadianos = graus => graus * Math.PI / 180;

    const latitudeOrigem = paraRadianos(origem.latitude);
    const latitudeDestino = paraRadianos(destino.latitude);
    const deltaLatitude = latitudeDestino - latitudeOrigem;
    const deltaLongitude = paraRadianos(destino.longitude - origem.longitude);

    const a = Math.sin(deltaLatitude / 2) ** 2 +
        Math.cos(latitudeOrigem) * Math.cos(latitudeDestino) * Math.sin(deltaLongitude / 2) ** 2;

    return {
        distancia: 2 * raioTerra * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)),
        leste: raioTerra * deltaLongitude * Math.cos((latitudeOrigem + latitudeDestino) / 2),
        norte: raioTerra * deltaLatitude
    };
}

function formatarDistancia(metros) {
    const absoluto = Math.abs(metros);
    return absoluto >= 1000 ? `${(absoluto / 1000).toFixed(2)} km` : `${Math.round(absoluto)} m`;
}

function atualizarDistancia() {
    if (!estacaoAtual) {
        return;
    }

    const linhas = [`Lat ${estacaoAtual.latitude.toFixed(5)}, Lon ${estacaoAtual.longitude.toFixed(5)}`];

    if (usuarioAtual) {
        const vetor = calcularVetor(usuarioAtual, estacaoAtual);
        const pontos = [
            [usuarioAtual.latitude, usuarioAtual.longitude],
            [estacaoAtual.latitude, estacaoAtual.longitude]
        ];

        linhas.push(`Distância até você: ${formatarDistancia(vetor.distancia)}`);
        linhas.push(`Vetor: ${formatarDistancia(vetor.leste)} ${vetor.leste >= 0 ? "L" : "O"}, ${formatarDistancia(vetor.norte)} ${vetor.norte >= 0 ? "N" : "S"}`);

        if (!marcadorUsuario) {
            marcadorUsuario = L.circleMarker(pontos[0], {
                radius: 7,
                color: "#0b5ed7",
                fillColor: "#0d6efd",
                fillOpacity: 0.9,
                weight: 2
            }).addTo(mapa).bindPopup("Você");
            linhaDistancia = L.polyline(pontos, { color: "#0d6efd", weight: 2, dashArray: "6 6" }).addTo(mapa);
        } else {
            marcadorUsuario.setLatLng(pontos[0]);
            linhaDistancia.setLatLngs(pontos);
        }
    }

    rotuloCoordenadas.innerHTML = linhas.join("<br>");
}

document.querySelector("#botaoMapa").addEventListener("click", alternarMapa);

iniciarMapa();
