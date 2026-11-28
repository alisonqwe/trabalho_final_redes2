import subprocess
import json
import csv
import time
import statistics
import os

SERVER_TCP = "server_tcp_cc"
SERVER_HTTP3 = "server_http3_quic"
CLIENT_IPERF = "client_iperf"
CLIENT_BENCH = "client_bench"

IP_TCP = "172.25.0.10"
IP_HTTP3 = "172.25.0.30"

REPETICOES = 5
DURACAO_IPERF = 15

def run_cmd(cmd, ignore_error=False):
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if res.returncode != 0 and not ignore_error:
        raise RuntimeError(f"Erro ao executar '{cmd}':\n{res.stderr}")
    return res.stdout.strip()

def run_cmd(f"docker exec --privileged {CLIENT_IPERF} tc qdisc del dev eth0 root", ignore_error=True); run_cmd(f"docker exec --privileged {SERVER_HTTP3} tc qdisc del dev eth0 root", ignore_error=True):
    run_cmd(f"docker exec --privileged {SERVER_TCP} tc qdisc del dev eth0 root", ignore_error=True)
    run_cmd(f"docker exec --privileged {SERVER_HTTP3} tc qdisc del dev eth0 root", ignore_error=True)

def configurar_tc(container, regra):
    run_cmd(f"docker exec --privileged {container} tc qdisc del dev eth0 root", ignore_error=True)
    run_cmd(f"docker exec --privileged {container} tc qdisc add dev eth0 root netem {regra}")

def set_tcp_cc(algo):
    run_cmd(f"sudo sysctl -w net.ipv4.tcp_congestion_control={algo}")

def executar_iperf(cenario_id, algo, regra_tc):
    print(f"\n[{cenario_id}] Iniciando TCP {algo.upper()} | netem: {regra_tc}")
    set_tcp_cc(algo)
    configurar_tc(CLIENT_IPERF, regra_tc)
    amostras = []

    for i in range(1, REPETICOES + 1):
        print(f"  -> Amostra {i}/{REPETICOES} ({DURACAO_IPERF}s)...", end=" ", flush=True)
        saida = run_cmd(f"docker exec {CLIENT_IPERF} iperf3 -c {IP_TCP} -t {DURACAO_IPERF} -J")
        dados = json.loads(saida)
        mbps = dados["end"]["sum_received"]["bits_per_second"] / 1e6
        retrans = dados["end"]["sum_sent"]["retransmits"]
        print(f"{mbps:.2f} Mbps | Retrans: {retrans}")
        amostras.append({
            "repeticao": i,
            "vazao_mbps": round(mbps, 4),
            "retransmissoes": retrans
        })
        time.sleep(1)

    return amostras

def executar_http(cenario_id, modo):
    print(f"\n[{cenario_id}] Iniciando {modo} | netem: delay 25ms (0% perda)")
    amostras = []

    for i in range(1, REPETICOES + 1):
        if modo == "HTTP/2":
            cmd = f'docker exec {CLIENT_BENCH} curl -k --http2 -o /dev/null -s -w "%{{time_starttransfer}}\\n" https://{IP_HTTP3}/1kb.bin'
            saida = run_cmd(cmd).replace("\x00", "").strip()
            ttfb_ms = float(saida) * 1000.0
        elif modo == "HTTP/3 Cold (1-RTT)":
            cmd = f'docker exec {CLIENT_BENCH} curl -k --http3-only -o /dev/null -s -w "%{{time_starttransfer}}\\n" https://{IP_HTTP3}/1kb.bin'
            saida = run_cmd(cmd).replace("\x00", "").strip()
            ttfb_ms = float(saida) * 1000.0
        elif modo == "HTTP/3 Warm (Resumed)":
            cmd = f'docker exec {CLIENT_BENCH} curl -k --http3-only -o /dev/null -o /dev/null -s -w "%{{time_starttransfer}}\\n" https://{IP_HTTP3}/1kb.bin https://{IP_HTTP3}/1kb.bin'
            linhas = run_cmd(cmd).replace("\x00", "").strip().splitlines()
            ttfb_ms = float(linhas[-1].strip()) * 1000.0

        print(f"  -> Amostra {i}/{REPETICOES}: TTFB = {ttfb_ms:.2f} ms")
        amostras.append({
            "repeticao": i,
            "ttfb_ms": round(ttfb_ms, 4)
        })
        time.sleep(0.5)

    return amostras

def main():
    os.makedirs("results", exist_ok=True)
    run_cmd(f"docker exec --privileged {CLIENT_IPERF} tc qdisc del dev eth0 root", ignore_error=True); run_cmd(f"docker exec --privileged {SERVER_HTTP3} tc qdisc del dev eth0 root", ignore_error=True)

    resultados_brutos = {
        "bloco_a": {},
        "bloco_b": {}
    }

    try:
        # Bloco A: Controle de Congestionamento (WAN limitada a 100 Mbit/s para evidenciar BDP vs Perda)
        resultados_brutos["bloco_a"]["E01_CUBIC_LAN"] = executar_iperf("E01", "cubic", "delay 0.5ms")
        resultados_brutos["bloco_a"]["E02_CUBIC_WAN"] = executar_iperf("E02", "cubic", "delay 25ms loss 2%")
        resultados_brutos["bloco_a"]["E03_BBR_WAN"] = executar_iperf("E03", "bbr", "delay 25ms loss 2%")

        # Bloco B: Handshake & Session Resumption
        run_cmd(f"docker exec --privileged {CLIENT_IPERF} tc qdisc del dev eth0 root", ignore_error=True); run_cmd(f"docker exec --privileged {SERVER_HTTP3} tc qdisc del dev eth0 root", ignore_error=True)
        configurar_tc(SERVER_HTTP3, "delay 25ms")
        resultados_brutos["bloco_b"]["E04_HTTP2"] = executar_http("E04", "HTTP/2")
        resultados_brutos["bloco_b"]["E05_HTTP3_Cold"] = executar_http("E05", "HTTP/3 Cold (1-RTT)")
        resultados_brutos["bloco_b"]["E06_HTTP3_Warm"] = executar_http("E06", "HTTP/3 Warm (Resumed)")

    finally:
        print("\nLimpando regras tc netem e restaurando TCP CUBIC...")
        run_cmd(f"docker exec --privileged {CLIENT_IPERF} tc qdisc del dev eth0 root", ignore_error=True); run_cmd(f"docker exec --privileged {SERVER_HTTP3} tc qdisc del dev eth0 root", ignore_error=True)
        set_tcp_cc("cubic")

    with open("results/dados_brutos_n3.json", "w", encoding="utf-8") as f:
        json.dump(resultados_brutos, f, indent=2, ensure_ascii=False)

    with open("results/resumo_n3.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ID", "Cenario", "Metrica", "Media", "Desvio_Padrao", "Total_Retransmissoes"])

        for k, lista in resultados_brutos["bloco_a"].items():
            vals = [x["vazao_mbps"] for x in lista]
            retrs = sum(x["retransmissoes"] for x in lista)
            writer.writerow([k.split("_")[0], k, "Vazao (Mbps)", round(statistics.mean(vals), 2), round(statistics.stdev(vals), 2), retrs])

        for k, lista in resultados_brutos["bloco_b"].items():
            vals = [x["ttfb_ms"] for x in lista]
            writer.writerow([k.split("_")[0], k, "TTFB (ms)", round(statistics.mean(vals), 2), round(statistics.stdev(vals), 2), "-"])

    print("\nColeta concluida com sucesso! Arquivos salvos em results/dados_brutos_n3.json e results/resumo_n3.csv.")

if __name__ == "__main__":
    main()
