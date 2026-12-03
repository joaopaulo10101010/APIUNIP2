from Connection import Conexao
import datetime
import json
import math
import os
import subprocess

def ExibeErro(ex:Exception,con:Conexao,texto="",codigoLog:int = 0):

    msg = ""

    if texto == "":
        msg = str(ex)
    else:
        msg = f"{texto} | Exception: {str(ex)}" 

    ExibeMsg("ERRO",f"{msg}")

    GravarLogBanco(con,"ERRO",msg)

def ExibeInformacao(con:Conexao,texto="",codigoLog:int = 0):

    ExibeMsg("INFO",f"{texto}")

    if codigoLog > 0:
        GravarLogBanco(con,"INFO",texto)


def ExibeMsg(tipo:str,msg:str):

    datahora = datetime.datetime.now()

    print(f"[{datahora.strftime("%d/%m/%Y %H:%M:%S")}] [{tipo}] - {msg}")

def GravarLogBanco(con:Conexao,tipo:str,descricao:str,codigo:int = 0):

    if codigo == 0:
        query = "INSERT INTO tb_log(tipo,descricao) VALUES (?, ?)"
        parametros = (tipo, descricao)
    else:
        query = "INSERT INTO tb_log(tipo,descricao,pacoteRecebido_codigo) VALUES (?, ?, ?)"
        parametros = (tipo, descricao,codigo)
        
    con.Comando(query,parametros)

TEMPO_LIMITE_WINDOWS_SEGUNDOS = 30

SCRIPT_POWERSHELL = r"""
Add-Type -AssemblyName System.Device
$observador = New-Object System.Device.Location.GeoCoordinateWatcher([System.Device.Location.GeoPositionAccuracy]::High)
$null = $observador.TryStart($false, [TimeSpan]::FromSeconds(20))
$fim = (Get-Date).AddSeconds(20)
while ((Get-Date) -lt $fim -and $observador.Permission -ne 'Denied' -and ($observador.Status -ne 'Ready' -or $observador.Position.Location.IsUnknown)) {
    Start-Sleep -Milliseconds 250
}
$local = $observador.Position.Location
$observador.Stop()
if ($observador.Permission -eq 'Denied') { Write-Output '{"erro":"permissao negada"}'; exit }
if ($local.IsUnknown) { Write-Output '{"erro":"posicao desconhecida"}'; exit }
@{ latitude = $local.Latitude; longitude = $local.Longitude; precisao_metros = $local.HorizontalAccuracy } | ConvertTo-Json -Compress
"""


def ObterLocalizacaoWindows():

    if os.name != "nt":
        return None, "o computador não é Windows"

    try:
        resultado = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", SCRIPT_POWERSHELL],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TEMPO_LIMITE_WINDOWS_SEGUNDOS,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return None, "o Windows demorou demais para responder"
    except Exception as ex:
        return None, f"não foi possível executar o PowerShell ({ex})"

    linhas = [linha for linha in resultado.stdout.strip().splitlines() if linha.strip().startswith("{")]

    if not linhas:
        return None, f"resposta inválida do Windows ({resultado.stderr.strip()[:200]})"

    dados = json.loads(linhas[-1])

    if "erro" in dados:
        if dados["erro"] == "permissao negada":
            return None, "permissão negada; ative a localização do Windows e o acesso para aplicativos da área de trabalho"
        return None, "o Windows não conseguiu determinar a posição; verifique se a localização está ativada"

    try:
        precisao = float(dados.get("precisao_metros"))
        dados["precisao_metros"] = precisao if math.isfinite(precisao) and precisao > 0 else None
    except (TypeError, ValueError):
        dados["precisao_metros"] = None

    return dados, ""
